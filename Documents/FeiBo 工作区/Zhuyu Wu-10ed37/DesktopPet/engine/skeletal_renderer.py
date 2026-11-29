"""
原生 2D 分層骨骼動畫渲染器 (2D Hierarchical Skeletal Renderer)
使用 PySide6 QPainter 進行 60 FPS 硬體加速連續骨骼與物理渲染
無需 WebEngine，純原生、零依賴、超低 CPU/記憶體佔用
"""
import math
import json
from pathlib import Path
from typing import Dict, Any, Tuple
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPixmap, QTransform, QColor

class BoneNode:
    def __init__(self, name: str, parent=None, pivot_x: float = 0.0, pivot_y: float = 0.0):
        self.name = name
        self.parent = parent
        self.children = []
        if parent:
            parent.children.append(self)
        
        # 初始骨骼在角色畫布 (153 x 285) 上的局部座標與樞紐點
        self.local_x = pivot_x
        self.local_y = pivot_y
        self.pivot_x = pivot_x
        self.pivot_y = pivot_y

        # 動態變形參數
        self.offset_x = 0.0
        self.offset_y = 0.0
        self.rotation = 0.0  # 弧度
        self.scale_x = 1.0
        self.scale_y = 1.0

        # 部件貼圖資訊 (Pixmaps)
        self.pixmap: QPixmap = None
        self.tight_box = None  # (xmin, ymin, xmax, ymax)

class SkeletalCharacter:
    def __init__(self, assets_dir: Path):
        self.assets_dir = assets_dir
        self.canvas_width = 153.0
        self.canvas_height = 285.0

        # 讀取切好的 tight_parts 及其 meta.json
        meta_file = assets_dir / "spine" / "tight_parts" / "meta.json"
        with open(meta_file, "r", encoding="utf-8") as f:
            self.meta = json.load(f)

        self.parts_pixmaps: Dict[str, QPixmap] = {}
        for name, data in self.meta.items():
            img_path = assets_dir / "spine" / "tight_parts" / data["file"]
            self.parts_pixmaps[name] = QPixmap(str(img_path))

        # 建立骨骼樹
        # 基準錨點：角色腳底置中為 (76.5, 285.0)
        self.root = BoneNode("root", pivot_x=76.5, pivot_y=285.0)
        
        # 骨盆與臀部
        self.hip = BoneNode("hip", parent=self.root, pivot_x=76.5, pivot_y=220.0)
        self.tail = BoneNode("tail", parent=self.hip, pivot_x=44.0, pivot_y=227.0)
        self.leg_l = BoneNode("leg_l", parent=self.hip, pivot_x=55.0, pivot_y=220.0)
        self.leg_r = BoneNode("leg_r", parent=self.hip, pivot_x=98.0, pivot_y=220.0)

        # 軀幹與衣服
        self.torso = BoneNode("torso", parent=self.hip, pivot_x=77.0, pivot_y=180.0)
        self.collar = BoneNode("collar", parent=self.torso, pivot_x=76.5, pivot_y=146.5)

        # 上手臂 (肩關節樞紐)
        self.arm_l = BoneNode("arm_l", parent=self.torso, pivot_x=42.0, pivot_y=155.0)
        self.arm_r = BoneNode("arm_r", parent=self.torso, pivot_x=109.5, pivot_y=155.0)

        # 頭部與五官 (頸椎關節樞紐)
        self.head = BoneNode("head", parent=self.torso, pivot_x=76.5, pivot_y=140.0)
        
        # 耳朵 (耳根樞紐)
        self.ear_l = BoneNode("ear_l", parent=self.head, pivot_x=38.0, pivot_y=55.0)
        self.ear_r = BoneNode("ear_r", parent=self.head, pivot_x=115.0, pivot_y=55.0)

        # 臉部器官
        self.brows = BoneNode("brows", parent=self.head, pivot_x=76.5, pivot_y=68.0)
        self.eye_l = BoneNode("eye_l", parent=self.head, pivot_x=59.0, pivot_y=86.5)
        self.eye_r = BoneNode("eye_r", parent=self.head, pivot_x=94.0, pivot_y=86.5)
        self.eyelid_l = BoneNode("eyelid_l", parent=self.head, pivot_x=59.0, pivot_y=84.5)
        self.eyelid_r = BoneNode("eyelid_r", parent=self.head, pivot_x=94.0, pivot_y=84.5)
        self.nose_mouth = BoneNode("nose_mouth", parent=self.head, pivot_x=77.0, pivot_y=97.0)
        self.mouth_open = BoneNode("mouth_open", parent=self.head, pivot_x=77.5, pivot_y=103.5)
        self.blush = BoneNode("blush", parent=self.head, pivot_x=77.0, pivot_y=100.0)

        # 動畫狀態控制
        self.time = 0.0
        self.blink_timer = 0.0
        self.blink_progress = 0.0  # 0.0 = 睜開, 1.0 = 閉合
        self.cursor_norm_x = 0.0
        self.cursor_norm_y = 0.0

        # 耳朵二階彈簧物理系統
        self.ear_angle_l = 0.0
        self.ear_angle_r = 0.0
        self.ear_vel_l = 0.0
        self.ear_vel_r = 0.0

    def update(self, dt: float, is_dragging: bool, current_action: str = "idle"):
        self.time += dt

        # 1. 平滑連續呼吸起伏 (Continuous Respiration FK)
        # 軀幹高度與寬度微幅正弦起伏，頭部隨之輕微上下點動
        breath_freq = 2.0 if current_action != "sleep" else 1.2
        breath = math.sin(self.time * breath_freq)
        self.torso.scale_y = 1.0 + breath * 0.025
        self.torso.scale_x = 1.0 - breath * 0.012
        self.head.offset_y = -breath * 1.8

        # 2. 視線平滑追蹤游標 (LookAt IK Interpolation)
        target_head_rot = self.cursor_norm_x * 0.12  # 頭部轉向與微歪頭
        self.head.rotation += (target_head_rot - self.head.rotation) * min(1.0, 10.0 * dt)

        eye_offset_x = self.cursor_norm_x * 3.5
        eye_offset_y = self.cursor_norm_y * 2.2
        self.eye_l.offset_x += (eye_offset_x - self.eye_l.offset_x) * min(1.0, 15.0 * dt)
        self.eye_l.offset_y += (eye_offset_y - self.eye_l.offset_y) * min(1.0, 15.0 * dt)
        self.eye_r.offset_x += (eye_offset_x - self.eye_r.offset_x) * min(1.0, 15.0 * dt)
        self.eye_r.offset_y += (eye_offset_y - self.eye_r.offset_y) * min(1.0, 15.0 * dt)

        # 3. 連續眨眼插值 (Smooth Eyelid Animation)
        self.blink_timer += dt
        if current_action == "sleep":
            self.blink_progress = 1.0
        else:
            if self.blink_timer > 3.6:
                if self.blink_progress < 1.0:
                    self.blink_progress = min(1.0, self.blink_progress + 8.0 * dt)
                else:
                    self.blink_timer = 0.0
            else:
                if self.blink_progress > 0.0:
                    self.blink_progress = max(0.0, self.blink_progress - 8.0 * dt)

        # 4. 耳朵次級彈簧物理 (Ear Spring Physics)
        target_ear_l = math.sin(self.time * (6.0 if is_dragging else 2.5)) * (0.35 if is_dragging else 0.08)
        target_ear_r = -math.sin(self.time * (6.0 if is_dragging else 2.5)) * (0.35 if is_dragging else 0.08)
        
        # 疊加頭部轉動慣性反作用力
        head_vel = (target_head_rot - self.head.rotation)
        target_ear_l -= head_vel * 1.5
        target_ear_r -= head_vel * 1.5

        spring_k = 180.0
        damp = 12.0
        force_l = (target_ear_l - self.ear_angle_l) * spring_k - self.ear_vel_l * damp
        self.ear_vel_l += force_l * dt
        self.ear_angle_l += self.ear_vel_l * dt
        self.ear_l.rotation = self.ear_angle_l

        force_r = (target_ear_r - self.ear_angle_r) * spring_k - self.ear_vel_r * damp
        self.ear_vel_r += force_r * dt
        self.ear_angle_r += self.ear_vel_r * dt
        self.ear_r.rotation = self.ear_angle_r

        # 5. 肢體動力學 (四肢與尾巴)
        if is_dragging:
            # 被抓起時四肢懸空掙扎踢動、尾巴快速搖擺
            struggle = math.sin(self.time * 14.0)
            self.arm_l.rotation = -0.4 + struggle * 0.45
            self.arm_r.rotation = 0.4 - struggle * 0.45
            self.leg_l.rotation = struggle * 0.35
            self.leg_r.rotation = -struggle * 0.35
            self.tail.rotation = math.sin(self.time * 20.0) * 0.5
        else:
            # 待機自然輕擺
            arm_swing = math.sin(self.time * 2.0) * 0.05
            self.arm_l.rotation = arm_swing
            self.arm_r.rotation = -arm_swing
            self.leg_l.rotation = 0.0
            self.leg_r.rotation = 0.0
            self.tail.rotation = math.sin(self.time * 2.5) * 0.15

    def draw(self, painter: QPainter, base_x: float, base_y: float, scale: float):
        """
        在 QPainter 上以指定的腳底中心座標 (base_x, base_y) 與縮放比例繪製完整骨骼角色
        圖層渲染順序嚴格遵循人體深度 (後景 -> 前景)
        """
        painter.save()
        painter.translate(base_x, base_y)
        painter.scale(scale, scale)
        painter.translate(-self.root.pivot_x, -self.root.pivot_y)

        # 渲染順序清單：
        # 1. tail (尾巴最底層)
        # 2. leg_l, leg_r (雙腿)
        # 3. torso (軀幹衣服)
        # 4. collar (領巾)
        # 5. arm_l, arm_r (雙臂)
        # 6. head_base (頭部底層)
        # 7. ear_l, ear_r (雙耳)
        # 8. eye_l, eye_r (雙眼)
        # 9. blush (腮紅)
        # 10. brows (眉毛)
        # 11. nose_mouth (鼻子微笑嘴)
        # 12. eyelid_l, eyelid_r (眨眼眼皮層)

        self._draw_part(painter, "tail", self.tail)
        self._draw_part(painter, "leg_l", self.leg_l)
        self._draw_part(painter, "leg_r", self.leg_r)
        self._draw_part(painter, "torso", self.torso)
        self._draw_part(painter, "collar", self.collar)
        self._draw_part(painter, "arm_l", self.arm_l)
        self._draw_part(painter, "arm_r", self.arm_r)
        self._draw_part(painter, "head_base", self.head)
        self._draw_part(painter, "ear_l", self.ear_l)
        self._draw_part(painter, "ear_r", self.ear_r)

        # 雙眼
        self._draw_part(painter, "eye_l", self.eye_l)
        self._draw_part(painter, "eye_r", self.eye_r)

        self._draw_part(painter, "blush", self.head)
        self._draw_part(painter, "brows", self.head)
        self._draw_part(painter, "nose_mouth", self.head)

        # 平滑眨眼遮蓋層 (閉合插值)
        if self.blink_progress > 0.05:
            self._draw_eyelids(painter)

        painter.restore()

    def _draw_part(self, painter: QPainter, part_name: str, bone: BoneNode):
        if part_name not in self.parts_pixmaps or part_name not in self.meta:
            return
        pix = self.parts_pixmaps[part_name]
        meta = self.meta[part_name]
        xmin, ymin, xmax, ymax = meta["orig_box"]

        # 計算骨骼在畫布的全局世界變換 (World Transform)
        painter.save()
        
        # 沿著骨骼父鏈遞迴計算變換
        nodes = []
        curr = bone
        while curr:
            nodes.append(curr)
            curr = curr.parent
        nodes.reverse()

        for n in nodes:
            painter.translate(n.pivot_x + n.offset_x, n.pivot_y + n.offset_y)
            painter.rotate(math.degrees(n.rotation))
            painter.scale(n.scale_x, n.scale_y)
            painter.translate(-n.pivot_x, -n.pivot_y)

        # 繪製貼圖 (將 tight_crop 的左上角貼回原始 xmin, ymin)
        painter.drawPixmap(int(xmin), int(ymin), pix)
        painter.restore()

    def _draw_eyelids(self, painter: QPainter):
        """以平滑色塊與微笑閉眼弧線覆蓋眼睛"""
        skin_color = QColor(252, 226, 186)
        line_color = QColor(60, 36, 21)

        painter.save()
        # 跟隨頭部變換
        nodes = []
        curr = self.head
        while curr:
            nodes.append(curr)
            curr = curr.parent
        nodes.reverse()
        for n in nodes:
            painter.translate(n.pivot_x + n.offset_x, n.pivot_y + n.offset_y)
            painter.rotate(math.degrees(n.rotation))
            painter.scale(n.scale_x, n.scale_y)
            painter.translate(-n.pivot_x, -n.pivot_y)

        p = self.blink_progress
        # 左眼遮罩
        el_x = 59.0 + self.eye_l.offset_x
        el_y = 86.5 + self.eye_l.offset_y
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(skin_color)
        painter.drawRect(QRectF(el_x - 10, el_y - 12, 20, 24 * p))
        
        # 閉眼弧線
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(line_color)
        painter.drawArc(int(el_x - 8), int(el_y - 4 + 3 * p), 16, 10, 0, 180 * 16)

        # 右眼遮罩
        er_x = 94.0 + self.eye_r.offset_x
        er_y = 86.5 + self.eye_r.offset_y
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(skin_color)
        painter.drawRect(QRectF(er_x - 10, er_y - 12, 20, 24 * p))
        
        # 閉眼弧線
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(line_color)
        painter.drawArc(int(er_x - 8), int(er_y - 4 + 3 * p), 16, 10, 0, 180 * 16)

        painter.restore()
