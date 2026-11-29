"""
GOLDIE 桌面寵物主程式 (Windows Desktop Pet)
採用標準 Codex v2 逐格動畫圖集 + 60 FPS 程序化物理 (Procedural Physics)
支援可見連續待機動畫 (呼吸/眨眼)、滑鼠拖曳、重力自由落體、落地果凍緩衝、透明區域100%穿透與三重退出保護
"""
import os
import sys
import json
import time
import math
import logging
import ctypes
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

def get_windows_idle_seconds() -> float:
    """透過 Windows API 取得系統閒置時間 (秒)，不侵犯隱私、無鍵盤鉤子"""
    try:
        lii = LASTINPUTINFO()
        lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
        if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
            millis = ctypes.windll.kernel32.GetTickCount() - lii.dwTime
            return max(0.0, float(millis) / 1000.0)
    except Exception:
        pass
    return 0.0

from PySide6.QtCore import Qt, QPoint, QRect, QTimer, QPointF
from PySide6.QtGui import (
    QPainter, QColor, QIcon, QAction, QKeyEvent, QMouseEvent,
    QCursor, QScreen, QGuiApplication, QImage, QPixmap, QTransform
)
from PySide6.QtWidgets import (
    QApplication, QWidget, QMenu, QSystemTrayIcon
)

# 模組搜尋路徑
_script_dir = Path(__file__).resolve().parent
if str(_script_dir) not in sys.path:
    sys.path.insert(0, str(_script_dir))

from engine.physics import PhysicsSystem
from engine.window_tracker import find_window_under_point, get_window_bounds, is_window_valid

class GoldiePetWidget(QWidget):
    def __init__(self):
        super().__init__()

        # 1. 專案目錄與設定檔路徑
        self.root_dir = Path(__file__).resolve().parent
        self.app_data_dir = Path(os.environ.get("APPDATA", str(Path.home()))) / "GoldieDesktopPet"
        self.app_data_dir.mkdir(parents=True, exist_ok=True)
        self.config_path = self.app_data_dir / "config.json"
        self.log_path = self.app_data_dir / "pet_diagnostic.log"

        # 設定日誌
        self.init_logger()
        self.logger.info("=== GOLDIE Desktop Pet starting ===")
        self.logger.info(f"Root dir: {self.root_dir}")
        self.logger.info(f"Config path: {self.config_path}")

        # 2. 讀取持久化設定
        self.config = self.load_config()
        self.character_size = self.config.get("size", 96) # 僅 96 (小型) 或 128 (標準)
        if self.character_size not in [96, 128]:
            self.character_size = 96
        self.logger.info(f"Loaded character size: {self.character_size} px")

        # 3. 視窗核心屬性：無邊框、永遠置頂、透明背景、不在工作列顯示個別標籤
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.SubWindow
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        # 4. 載入動畫素材庫 (Codex v2 規格影格)
        self.assets_dir = self.root_dir / "assets"
        self.manifest_actions: Dict[str, Any] = {}
        self.frames_cache: Dict[str, List[QPixmap]] = {}
        self.images_cache: Dict[str, List[QImage]] = {}
        self.load_all_animations()

        # 當前動作狀態 (登場預設揮手打招呼)
        self.current_state = "waving"
        self.frame_index = 0
        self.frame_timer = 0.0
        self.anim_fps = 8.0 # 待機 8 FPS，動作平緩自然
        self.is_exiting = False # 是否正在播放道別退出動畫

        # 5. 尺寸與物理系統初始化
        self.base_cell_w = 192.0
        self.base_cell_h = 208.0
        self.char_ref_height = 198.0 # 站姿角色基準高度
        self.scale = float(self.character_size) / self.char_ref_height

        self.physics = PhysicsSystem(ground_y=800.0)

        # 拖曳與點擊狀態
        self.is_dragging = False
        self.is_mouse_down = False
        self.press_local_pos = QPoint()
        self.drag_start_global = QPoint()
        self.drag_start_window = QPoint()
        self.drag_threshold = 8
        self.drag_direction = "running-right"

        # 游標互動進階計時器
        self.cursor_hover_timer: float = 0.0 # 游標停留計時 (用於抱游標 hug_cursor)
        self.chase_timer: float = 0.0        # 追逐游標維持計時 (避免瞬間中斷)
        self.hang_timer: float = 0.0         # 懸掛窗框計時 (用於接翻身上去)
        self.window_stay_timer: float = 0.0  # 窗框逗留總時間 (時間到滑落)
        self.dodge_cooldown: float = 0.0     # 閃避游標冷卻計時 (避免頻繁抽搐)
        self.facing_direction: int = 1       # 角色面朝方向 (1: 預設/向右, -1: 向左鏡像)

        # 姿勢記憶系統：在摸頭/戳臉/連點後恢復先前姿勢 (窗上或地面坐姿)
        self.pre_reaction_state: Optional[str] = None

        # 真實視窗互動與吸附 (Window Tracking)
        self.attached_hwnd: Optional[int] = None
        self.attached_offset_x: int = 0
        self.window_interaction_enabled: bool = self.config.get("window_interaction", True)
        self.exit_timeout_timer: float = 0.0
        self.quit_timeout_timer: float = 0.0

        # 連續點擊與游標觀察
        self.click_history: List[float] = []
        self.confused_cooldown: float = 0.0
        self.is_looking_cursor: bool = False

        # 累計工作時間與休息提醒 (秒)
        is_test_remind = bool(os.environ.get("GOLDIE_TEST_REMIND", False))
        self.work_time_accumulated: float = 0.0
        self.work_remind_interval: float = 8.0 if is_test_remind else 3600.0 # 60 分鐘
        self.remind_rest_timer: float = 0.0
        self.remind_rest_duration: float = 6.0 # 提醒牌展示 6 秒後收起

        # Windows 系統閒置與睡醒控制 (秒)
        # 測試模式門檻 (若環境變數 GOLDIE_TEST_IDLE 存在則縮短為 3/6/9 秒)
        is_test_idle = bool(os.environ.get("GOLDIE_TEST_IDLE", False))
        self.idle_threshold_sit = 5.0 if is_test_idle else 300.0   # 5 分鐘
        self.idle_threshold_drowse = 10.0 if is_test_idle else 600.0 # 10 分鐘
        self.idle_threshold_sleep = 15.0 if is_test_idle else 900.0  # 15 分鐘
        self.is_sleeping = False
        self.wake_grace_until = 0.0 # 剛醒來時的活動保護期

        # 自主生活與漫遊決策系統
        self.allow_roam = self.config.get("allow_roam", True)
        self.roam_direction = 1 # 1: 向右, -1: 向左
        self.roam_speed = 36.0 # 散步步速 px/s
        self.auto_action_timer = 0.0
        self.auto_action_duration = 4.0

        # 6. 建立常駐系統匣圖示 (System Tray Icon)
        self.setup_system_tray()

        # 7. 套用大小並首次定位貼齊工作列
        self.apply_character_size(self.character_size, snap=True)

        # 8. 啟動 60 FPS 主渲染計時器 (16 ms)
        self.render_timer = QTimer(self)
        self.render_timer.setInterval(16)
        self.render_timer.timeout.connect(self.game_loop)
        self.render_timer.start()
        self.logger.info("60 FPS render timer started successfully.")

        # 啟用滑鼠追蹤
        self.setMouseTracking(True)

    def init_logger(self):
        self.logger = logging.getLogger("GoldiePet")
        self.logger.setLevel(logging.INFO)
        self.logger.handlers.clear()
        fh = logging.FileHandler(str(self.log_path), mode="w", encoding="utf-8")
        fmt = logging.Formatter("[%(asctime)s] %(levelname)s: %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
        fh.setFormatter(fmt)
        self.logger.addHandler(fh)

    def load_config(self) -> dict:
        default_config = {"size": 96}
        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return {**default_config, **data}
            except Exception as e:
                self.logger.error(f"Error reading config: {e}")
        return default_config

    def save_config(self):
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump({
                    "size": self.character_size,
                    "allow_roam": self.allow_roam,
                    "window_interaction": self.window_interaction_enabled
                }, f, indent=2)
            self.logger.info(f"Saved config: size={self.character_size}, allow_roam={self.allow_roam}, window_interaction={self.window_interaction_enabled}")
        except Exception as e:
            self.logger.error(f"Error saving config: {e}")

    def load_all_animations(self):
        """載入 Codex v2 規格動畫序列圖集 (動態載入全部動作目錄) 與 manifest 錨點"""
        # 讀取 manifest_revised.json 錨點設定
        manifest_file = self.assets_dir / "manifest_revised.json"
        if manifest_file.exists():
            try:
                with open(manifest_file, "r", encoding="utf-8") as mf:
                    m_data = json.load(mf)
                    self.manifest_actions = m_data.get("actions", {})
                self.logger.info(f"Loaded manifest with {len(self.manifest_actions)} actions config.")
            except Exception as me:
                self.logger.error(f"Error reading manifest: {me}")

        v2_dir = self.assets_dir / "v2_frames"
        
        # 自動掃描所有子目錄
        action_dirs = [d for d in v2_dir.iterdir() if d.is_dir()]
        
        for st_dir in sorted(action_dirs):
            st = st_dir.name
            pix_list = []
            img_list = []
            png_files = sorted(st_dir.glob("*.png"))
            for p in png_files:
                pix = QPixmap(str(p))
                img = QImage(str(p))
                if not pix.isNull():
                    pix_list.append(pix)
                    img_list.append(img)
            self.frames_cache[st] = pix_list
            self.images_cache[st] = img_list
            self.logger.info(f"Loaded animation '{st}': {len(pix_list)} frames from {st_dir}")

        # 備援待機影格檢查
        if not self.frames_cache.get("idle"):
            stand_file = self.assets_dir / "stand" / "stand_perfect.png"
            if stand_file.exists():
                pix = QPixmap(str(stand_file))
                img = QImage(str(stand_file))
                self.frames_cache["idle"] = [pix]
                self.images_cache["idle"] = [img]
                self.logger.warning(f"Using fallback stand_perfect.png for idle state.")

    def get_window_anchor(self, action: str, frame_idx: int) -> Tuple[int, int]:
        """依據 manifest_revised.json 取得動作對齊視窗頂端的精確 (x, y) 錨點"""
        # 如果是反應型動作 (摸頭/戳臉/連點) 且正吸附在視窗上，保持使用先前姿態的窗框錨點
        if action in ["pet_head", "poke_cheek", "click_confused", "review"] and self.attached_hwnd:
            base_act = self.pre_reaction_state or "sit_swing_legs"
            return self.get_window_anchor(base_act, 0)

        cfg = self.manifest_actions.get(action, {})
        anchor = cfg.get("anchor", {"x": 96, "y": 203})
        per_frame = anchor.get("perFrameY")
        if per_frame and len(per_frame) > 0:
            ay = per_frame[frame_idx % len(per_frame)]
        else:
            if action in ["sit_swing_legs", "sit_window"]:
                ay = 172 # 視窗坐姿晃腳/端坐基準 y=172
            elif action == "lie_window":
                ay = 154 # 趴窗下巴貼沿基準 y=154
            elif action == "peek_window":
                ay = 128 # 探頭前爪趴框基準 y=128
            elif action == "hang_window":
                ay = 47  # 雙手懸掛外沿基準 y=47
            else:
                ay = anchor.get("y", 203)
        ax = anchor.get("x", 96)
        return ax, ay

    def apply_character_size(self, size: int, snap: bool = False):
        """套用 96 px 或 128 px 大小，更新視窗與工作列定位"""
        self.character_size = 96 if size <= 96 else 128
        self.config["size"] = self.character_size
        self.save_config()

        # 計算縮放率
        self.scale = float(self.character_size) / self.char_ref_height

        # 畫布尺寸：保留適度安全邊距
        self.win_width = int(self.base_cell_w * self.scale)
        self.win_height = int(self.base_cell_h * self.scale)
        self.resize(self.win_width, self.win_height)

        # 螢幕工作區定位 (不含工作列)
        screen = QGuiApplication.primaryScreen()
        avail_geo = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1040)

        # 角色腳底對齊工作區邊緣
        self.physics.ground_y = float(avail_geo.bottom() - self.win_height + int(5 * self.scale))

        curr_x = self.x()
        curr_y = self.y()

        if snap or curr_y == 0:
            target_x = avail_geo.right() - self.win_width - 60
            target_y = int(self.physics.ground_y)
            self.physics.x = float(target_x)
            self.physics.y = float(target_y)
            self.move(target_x, target_y)

        self.logger.info(f"Applied size: {self.character_size}px (Window: {self.win_width}x{self.win_height}, scale: {self.scale:.3f})")
        self.update()

    def setup_system_tray(self):
        """建立常駐系統匣圖示，保證任何時候均可直接退出"""
        self.tray_icon = QSystemTrayIcon(self)
        icon_path = self.assets_dir / "stand" / "stand_perfect.png"
        if icon_path.exists():
            self.tray_icon.setIcon(QIcon(str(icon_path)))
        else:
            self.tray_icon.setIcon(QIcon.fromTheme("applications-games"))

        tray_menu = QMenu()
        tray_menu.setTitle("GOLDIE 桌面寵物")

        size_menu = tray_menu.addMenu("寵物大小")
        s96 = size_menu.addAction("小型 (96 px)")
        s96.setCheckable(True)
        s96.setChecked(self.character_size == 96)
        s96.triggered.connect(lambda: self.apply_character_size(96))

        s128 = size_menu.addAction("標準 (128 px)")
        s128.setCheckable(True)
        s128.setChecked(self.character_size == 128)
        s128.triggered.connect(lambda: self.apply_character_size(128))

        tray_menu.addSeparator()
        roam_act = tray_menu.addAction("啟用桌面漫遊 (散步)")
        roam_act.setCheckable(True)
        roam_act.setChecked(self.allow_roam)
        roam_act.triggered.connect(self.toggle_roam)

        win_act = tray_menu.addAction("啟用視窗互動 (吸附窗框)")
        win_act.setCheckable(True)
        win_act.setChecked(self.window_interaction_enabled)
        win_act.triggered.connect(self.toggle_window_interaction)

        tray_menu.addSeparator()
        reset_act = tray_menu.addAction("貼齊右下角工作列")
        reset_act.triggered.connect(lambda: self.apply_character_size(self.character_size, snap=True))

        tray_menu.addSeparator()
        quit_act = tray_menu.addAction("關閉桌面寵物 (Esc)")
        quit_act.triggered.connect(self.quit_pet)

        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.show()
        self.logger.info("System tray icon initialized.")

    def game_loop(self):
        """60 FPS 物理積分與動畫推進"""
        dt = 0.016

        # 0. 退出超時保護：若處於退出狀態超過 2.2 秒強制關閉
        if self.is_exiting:
            self.exit_timeout_timer += dt
            if self.exit_timeout_timer >= 2.2:
                self.logger.info("Exit timeout protection reached (2.2s), forcing immediate shutdown.")
                self.really_quit_pet()
                return

        # 1. 動畫影格切換
        frames = self.frames_cache.get(self.current_state, [])
        num_frames = len(frames)
        if num_frames > 1:
            self.frame_timer += dt
            frame_interval = 1.0 / self.anim_fps
            if self.frame_timer >= frame_interval:
                steps = int(self.frame_timer // frame_interval)
                self.frame_timer %= frame_interval
                next_frame = self.frame_index + steps
                # 單次動畫處理字典 (當前動作: 結束後切換動作)
                single_play_transitions = {
                    "pet_head": "restore_posture",
                    "poke_cheek": "restore_posture",
                    "click_confused": "restore_posture",
                    "waving": "idle",
                    "wake": "stretch",
                    "stretch": "stand_up",
                    "roll": "stand_up_from_lie",
                    "dodge_cursor": "idle",
                    "climb_window": "sit_swing_legs",
                    "pull_up_window": "sit_swing_legs",
                    "descend_window": "jumping",
                    "sit_down": "sit_swing_legs",
                    "stand_up": "idle",
                    "stand_up_from_lie": "idle",
                    "farewell": "exit_now"
                }

                if self.current_state in single_play_transitions:
                    if next_frame >= num_frames:
                        next_act = single_play_transitions[self.current_state]
                        if next_act == "exit_now":
                            self.really_quit_pet()
                            return
                        elif next_act == "restore_posture":
                            # 恢復操作前的姿態 (例如在窗上維持窗上晃腳，坐姿維持坐姿)
                            if self.pre_reaction_state and self.frames_cache.get(self.pre_reaction_state):
                                self.current_state = self.pre_reaction_state
                            elif self.attached_hwnd:
                                self.current_state = "sit_swing_legs"
                            else:
                                self.current_state = "idle"
                            self.pre_reaction_state = None
                        else:
                            if self.current_state == "descend_window":
                                self.attached_hwnd = None
                                self.physics.release_drag()
                            self.current_state = next_act
                        self.frame_index = 0
                        self.frame_timer = 0.0
                    else:
                        self.frame_index = next_frame
                else:
                    self.frame_index = next_frame % num_frames
        else:
            self.frame_index = 0

        # 2. Windows 閒置入睡、工作提醒與睡醒喚醒判定
        now = time.time()
        if not self.is_dragging and not self.physics.is_falling:
            idle_sec = get_windows_idle_seconds()

            # 休息提醒狀態維持計時
            if self.current_state == "remind_rest":
                self.remind_rest_timer += dt
                if self.remind_rest_timer >= self.remind_rest_duration:
                    self.current_state = "idle"
                    self.remind_rest_timer = 0.0
                    self.frame_index = 0
            elif not self.is_sleeping:
                # 只有使用者未處於系統閒置（活躍工作）時才累計工作時間
                if idle_sec < 60.0:
                    self.work_time_accumulated += dt
                    if self.work_time_accumulated >= self.work_remind_interval:
                        self.work_time_accumulated = 0.0
                        self.current_state = "remind_rest"
                        self.remind_rest_timer = 0.0
                        self.frame_index = 0
                        self.logger.info("Continuous work threshold reached: triggered rest reminder.")

            if self.is_sleeping:
                # 處於睡眠狀態，若偵測到使用者恢復操作 (閒置時間歸零或 < 1.0 秒)
                if idle_sec < 1.2:
                    self.is_sleeping = False
                    self.wake_grace_until = now + 15.0 # 給予 15 秒清醒活動期
                    self.current_state = "wake" # 驚醒與伸展
                    self.frame_index = 0
                    self.frame_timer = 0.0
                    self.logger.info("User activity detected: waking up from sleep.")
            else:
                # 常規狀態下依閒置秒數逐步進入休息 (僅在地面待機/漫步且非游標互動或保護期內觸發)
                cursor_near = False
                try:
                    cpos = QCursor.pos()
                    if math.hypot(cpos.x() - (self.x() + self.win_width / 2), cpos.y() - (self.y() + self.win_height / 2)) <= 280.0:
                        cursor_near = True
                except Exception:
                    pass

                if (not self.attached_hwnd and not cursor_near and now > self.wake_grace_until and 
                    self.current_state in ["idle", "running-right", "running-left", "sit_down", "failed"]):
                    if idle_sec >= self.idle_threshold_sleep:
                        if self.current_state != "sleep":
                            self.is_sleeping = True
                            self.current_state = "sleep"
                            self.frame_index = 0
                            self.logger.info("Entering deep sleep due to idle.")
                    elif idle_sec >= self.idle_threshold_drowse:
                        if self.current_state != "failed":
                            self.current_state = "failed" # 打瞌睡
                    elif idle_sec >= self.idle_threshold_sit:
                        if self.current_state in ["idle", "running-right", "running-left"]:
                            self.current_state = "sit_down" # 坐下等待

        # 3. 游標逗弄與互動邏輯 (抱住游標、追逐游標、閃避游標、歪頭觀察)
        if not self.is_dragging and not self.physics.is_falling and not self.is_sleeping and not self.attached_hwnd:
            cursor_pos = QCursor.pos()
            center_x = self.x() + self.win_width / 2.0
            center_y = self.y() + self.win_height / 2.0
            dx = cursor_pos.x() - center_x
            dy = cursor_pos.y() - center_y
            dist = math.hypot(dx, dy)

            # 計算游標速度與相對位移
            if not hasattr(self, '_last_cursor_pos'):
                self._last_cursor_pos = cursor_pos
                self._cursor_speed = 0.0
                last_dist = dist
                self._last_dist = dist
            else:
                c_dx = cursor_pos.x() - self._last_cursor_pos.x()
                c_dy = cursor_pos.y() - self._last_cursor_pos.y()
                self._cursor_speed = math.hypot(c_dx, c_dy) / max(0.001, dt)
                last_dist = getattr(self, '_last_dist', dist)
                self._last_cursor_pos = cursor_pos
                self._last_dist = dist

            # 3.1 抱住游標判定 (hug_cursor)：當游標懸停在小狗身上慢速逗弄超過 0.45 秒
            body_radius = 52.0 * self.scale
            if dist < body_radius and self._cursor_speed < 250.0:
                self.cursor_hover_timer += dt
                if self.cursor_hover_timer >= 0.45 and self.current_state in ["idle", "review", "chase_cursor", "sit_swing_legs"]:
                    if self.current_state != "hug_cursor":
                        self.pre_reaction_state = self.current_state
                        self.current_state = "hug_cursor"
                        self.frame_index = 0
                        self.frame_timer = 0.0
                        self.logger.info("Cursor hovered closely: triggered hug_cursor!")
            elif dist >= body_radius:
                self.cursor_hover_timer = 0.0
                if self.current_state == "hug_cursor" and dist > body_radius + 35.0:
                    # 游標移出小狗範圍，自然放開回到原姿態
                    self.current_state = self.pre_reaction_state or "idle"
                    self.pre_reaction_state = None
                    self.frame_index = 0
                    self.frame_timer = 0.0

            # 3.2 閃避判定 (dodge_cursor)：若游標高速衝向小狗 (speed > 600 px/s)，朝游標反方向小跳躍避開
            if self.current_state != "hug_cursor" and self.cursor_hover_timer == 0.0:
                if dist < 130.0 and last_dist > 140.0 and self._cursor_speed > 600.0 and now > self.dodge_cooldown and self.current_state in ["idle", "review", "chase_cursor", "running-right", "running-left"]:
                    if self.frames_cache.get("dodge_cursor") and self.current_state != "dodge_cursor":
                        self.dodge_cooldown = now + 2.5 # 2.5 秒冷卻避免反覆抽搐
                        self.current_state = "dodge_cursor"
                        self.frame_index = 0
                        self.frame_timer = 0.0
                        self.chase_timer = 0.0
                        
                        # 實際產生向外側躲避位移 (約 40 px)
                        dodge_dir = -1.0 if dx > 0 else 1.0
                        dodge_offset = dodge_dir * 40.0 * self.scale
                        self.physics.x += dodge_offset
                        screen = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
                        if screen:
                            avail = screen.availableGeometry()
                            self.physics.x = max(float(avail.left() + 15), min(float(avail.right() - self.win_width - 15), self.physics.x))
                        self.move(int(round(self.physics.x)), self.y())
                        self.logger.info(f"Cursor rushed: triggered dodge_cursor with physical offset {dodge_offset:.1f}px.")

                # 3.3 追逐游標判定 (chase_cursor)：當游標在 70 ~ 300 px 且移動時，邁步等速追向游標
                elif 70.0 <= dist <= 300.0 and 20.0 <= self._cursor_speed <= 700.0 and self.current_state in ["idle", "review", "chase_cursor", "running-right", "running-left"]:
                    if self.frames_cache.get("chase_cursor"):
                        self.current_state = "chase_cursor"
                        self.chase_timer = 1.8 # 鎖定追逐至少 1.8 秒
                        # 設定面朝游標方向 (dx > 0 游標在右, dx < 0 游標在左)
                        self.facing_direction = 1 if dx > 0 else -1
                        # 浮點數等速位移積分 (42 px/s)
                        move_step = 42.0 * dt * (1.0 if dx > 0 else -1.0)
                        self.physics.x += move_step
                        screen = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
                        if screen:
                            avail = screen.availableGeometry()
                            self.physics.x = max(float(avail.left() + 15), min(float(avail.right() - self.win_width - 15), self.physics.x))
                        self.move(int(round(self.physics.x)), self.y())
                        target_tilt = max(-7.0, min(7.0, (dx / 260.0) * 9.0))
                        self.physics.target_tilt = target_tilt

                # 維持追逐計時 (避免游標稍慢就抽搐打斷)
                elif self.current_state == "chase_cursor":
                    self.chase_timer -= dt
                    if self.chase_timer > 0.0 and dist > 45.0:
                        self.facing_direction = 1 if dx > 0 else -1
                        move_step = 36.0 * dt * (1.0 if dx > 0 else -1.0)
                        self.physics.x += move_step
                        screen = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
                        if screen:
                            avail = screen.availableGeometry()
                            self.physics.x = max(float(avail.left() + 15), min(float(avail.right() - self.win_width - 15), self.physics.x))
                        self.move(int(round(self.physics.x)), self.y())
                        target_tilt = max(-6.0, min(6.0, (dx / 260.0) * 8.0))
                        self.physics.target_tilt = target_tilt
                    else:
                        # 接近游標 (dist <= 45.0) 或時間結束，自然停下
                        self.current_state = "idle"
                        self.physics.target_tilt = 0.0

                # 3.4 游標靠近歪頭端詳 (review)
                elif dist < 240.0 and self.current_state in ["idle", "review"]:
                    self.is_looking_cursor = True
                    target_tilt = max(-8.0, min(8.0, (dx / 240.0) * 10.0))
                    self.physics.target_tilt = target_tilt
                    if dist < 170.0 and self.current_state == "idle":
                        self.current_state = "review" # 專注端詳表情
                elif self.is_looking_cursor:
                    # 游標離開，恢復自然待機
                    self.is_looking_cursor = False
                    self.physics.target_tilt = 0.0
                    if self.current_state == "review":
                        self.current_state = "idle"

        # 4. FSM 自主生活行為決策 (地面散步、坐下、看書、打滾、伸懶腰)
        if not self.is_dragging and not self.physics.is_falling and not self.is_sleeping and not self.is_looking_cursor and not self.attached_hwnd and self.current_state not in ["hug_cursor", "chase_cursor", "dodge_cursor", "poke_cheek", "pet_head", "click_confused", "waving", "remind_rest", "farewell"]:
            self.auto_action_timer += dt

            # 散步中執行位移與邊界碰撞檢測
            if self.current_state in ["running-right", "running-left"]:
                if abs(self.physics.x - float(self.x())) > 2.0:
                    self.physics.x = float(self.x())
                move_dx = self.roam_direction * self.roam_speed * dt
                self.physics.x += move_dx
                new_x = self.physics.x

                # 邊界判定
                screen = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
                if screen:
                    avail = screen.availableGeometry()
                    if new_x <= avail.left() + 15:
                        new_x = float(avail.left() + 15)
                        self.physics.x = new_x
                        self.roam_direction = 1
                        self.current_state = "running-right"
                    elif new_x >= avail.right() - self.win_width - 15:
                        new_x = float(avail.right() - self.win_width - 15)
                        self.physics.x = new_x
                        self.roam_direction = -1
                        self.current_state = "running-left"

                self.move(int(new_x), self.y())

            # 當前自主動作時間到期，隨機決定下一個生活行為
            if self.auto_action_timer >= self.auto_action_duration:
                self.auto_action_timer = 0.0
                import random
                roll = random.random()

                # 如果當前是坐著或看書，時間到了撐地站起來 (stand_up)
                if self.current_state in ["sit_swing_legs", "read_book"]:
                    self.current_state = "stand_up"
                    self.frame_index = 0
                    self.frame_timer = 0.0
                    self.auto_action_duration = 2.0
                elif self.allow_roam and roll < 0.35:
                    # 35% 機率散步 (左右隨機或保持方向)
                    if random.random() < 0.5:
                        self.roam_direction = 1
                        self.current_state = "running-right"
                    else:
                        self.roam_direction = -1
                        self.current_state = "running-left"
                    self.auto_action_duration = random.uniform(3.0, 6.0)
                elif roll < 0.55:
                    # 20% 機率優雅屈膝坐下 (sit_down) -> 坐穩自動晃腳 (sit_swing_legs)
                    self.current_state = "sit_down"
                    self.frame_index = 0
                    self.frame_timer = 0.0
                    self.auto_action_duration = random.uniform(5.0, 9.0)
                elif roll < 0.72:
                    # 17% 機率端坐捧書閱讀 (先坐下再看書)
                    self.current_state = "read_book"
                    self.frame_index = 0
                    self.frame_timer = 0.0
                    self.auto_action_duration = random.uniform(6.0, 10.0)
                elif roll < 0.84:
                    # 12% 機率高興翻滾一圈 (roll)
                    self.current_state = "roll"
                    self.frame_index = 0
                    self.frame_timer = 0.0
                    self.auto_action_duration = 2.5
                elif roll < 0.92:
                    # 8% 機率全身大伸展打哈欠 (stretch)
                    self.current_state = "stretch"
                    self.frame_index = 0
                    self.frame_timer = 0.0
                    self.auto_action_duration = 2.5
                else:
                    # 8% 自然呼吸待機 (idle)
                    self.current_state = "idle"
                    self.auto_action_duration = random.uniform(3.0, 6.0)

        # 5. 真實 Windows 視窗吸附追蹤與特技表演
        if self.attached_hwnd and not self.is_dragging:
            if is_window_valid(self.attached_hwnd):
                bounds = get_window_bounds(self.attached_hwnd)
                if bounds:
                    w_left, w_top, w_right, w_bottom = bounds
                    
                    # 避免視窗縮窄造成小狗懸空或超出右界
                    max_offset = max(20, (w_right - w_left) - int(60 * self.scale))
                    self.attached_offset_x = max(10, min(self.attached_offset_x, max_offset))
                    target_x = w_left + self.attached_offset_x

                    # 逐格精確錨點對齊窗框頂端
                    anchor_x, anchor_y = self.get_window_anchor(self.current_state, self.frame_index)
                    target_y = w_top - int(round(anchor_y * self.scale))

                    self.move(int(target_x), int(target_y))
                    self.physics.x = float(target_x)
                    self.physics.y = float(target_y)

                    # 5.1 懸掛邊緣計時：如果在 hang_window，滿 2.5 秒後翻身上窗框 (pull_up_window)
                    if self.current_state == "hang_window":
                        self.hang_timer += dt
                        if self.hang_timer >= 2.5:
                            self.hang_timer = 0.0
                            self.current_state = "pull_up_window"
                            self.frame_index = 0
                            self.frame_timer = 0.0
                            self.logger.info("Hang time reached: pulling up to window top!")

                    # 5.2 窗框逗留總時間：超過 25 秒自動探身滑落 (descend_window)
                    if self.current_state in ["sit_swing_legs", "sit_window", "peek_window", "lie_window"]:
                        self.window_stay_timer += dt
                        if self.window_stay_timer >= 25.0:
                            self.window_stay_timer = 0.0
                            self.current_state = "descend_window"
                            self.frame_index = 0
                            self.frame_timer = 0.0
                            self.logger.info("Window stay time reached: descending from window.")
                        else:
                            # 5.3 窗框特技自主行為 (在晃腳、端坐、探頭、趴窗之間隨機切換)
                            self.auto_action_timer += dt
                            if self.auto_action_timer >= self.auto_action_duration:
                                self.auto_action_timer = 0.0
                                import random
                                r = random.random()
                                if r < 0.40:
                                    self.current_state = "sit_swing_legs" # 坐著晃腳
                                    self.auto_action_duration = random.uniform(5.0, 9.0)
                                elif r < 0.65:
                                    self.current_state = "sit_window"     # 端坐看風景
                                    self.auto_action_duration = random.uniform(4.0, 7.0)
                                elif r < 0.85:
                                    self.current_state = "peek_window"    # 探頭前爪趴框張望
                                    self.auto_action_duration = random.uniform(3.5, 6.0)
                                else:
                                    self.current_state = "lie_window"     # 下巴貼框小憩
                                    self.auto_action_duration = random.uniform(4.0, 7.0)
            else:
                # 視窗被關閉、最小化或消失：失去支撐，立即掉落！
                self.logger.info(f"Attached window hwnd={self.attached_hwnd} closed/invalid: initiating fall.")
                self.attached_hwnd = None
                self.window_stay_timer = 0.0
                screen = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
                if screen:
                    avail_geo = screen.availableGeometry()
                    self.physics.ground_y = float(avail_geo.bottom() - self.win_height + int(5 * self.scale))
                self.physics.release_drag()
                self.current_state = "jumping"

        # 6. 物理系統更新 (下落與觸地果凍緩衝)
        if not self.is_dragging and not self.attached_hwnd:
            has_motion = self.physics.update(dt)
            if self.physics.is_falling:
                self.move(int(self.physics.x), int(self.physics.y))
                self.current_state = "jumping"
            elif self.physics.is_grounded and self.current_state == "jumping":
                self.current_state = "idle"
                self.wake_grace_until = time.time() + 10.0 # 落地後保護 10 秒自然站立
                self.frame_index = 0
            elif has_motion:
                self.move(int(self.physics.x), int(self.physics.y))

        # 觸發重繪
        self.update()

    def paintEvent(self, event):
        """繪製無黑邊、純透明背景且具備縮放的動畫影格"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        frames = self.frames_cache.get(self.current_state, [])
        if not frames:
            return

        idx = self.frame_index % len(frames)
        pix = frames[idx]

        # 疊加物理變形 (落地果凍緩衝與拖曳傾角)
        ps_x, ps_y, off_y, tilt = self.physics.get_procedural_transform(self.current_state)

        # 繪製中心點 (腳底基準)
        center_x = self.win_width / 2.0
        bottom_y = self.win_height

        # 水平鏡像判定：chase_cursor 原畫朝左，向右追逐時鏡像翻轉
        flip_x = 1.0
        if self.current_state == "chase_cursor":
            flip_x = -1.0 if self.facing_direction > 0 else 1.0

        painter.save()
        painter.translate(center_x, bottom_y + off_y)
        painter.rotate(tilt)
        painter.scale(ps_x * flip_x, ps_y)

        # 縮放繪製 Pixmap
        target_w = self.win_width
        target_h = self.win_height
        dest_rect = QRect(int(-target_w / 2.0), int(-target_h), target_w, target_h)
        painter.drawPixmap(dest_rect, pix)
        painter.restore()

    def is_pixel_opaque(self, pos: QPoint) -> bool:
        """精確 Alpha 命中判定：僅小狗可見身體響應滑鼠，背景 100% 穿透"""
        x, y = pos.x(), pos.y()
        if x < 0 or y < 0 or x >= self.win_width or y >= self.win_height:
            return False

        # 取得當前影格 QImage
        img_list = self.images_cache.get(self.current_state, [])
        if not img_list:
            return False

        idx = self.frame_index % len(img_list)
        img = img_list[idx]

        # 若當前有水平鏡像，轉換對應的 x
        flip_x = -1.0 if (self.current_state == "chase_cursor" and self.facing_direction > 0) else 1.0
        check_x = (self.win_width - 1 - x) if flip_x < 0 else x

        # 轉換座標至原始圖素 (192 x 208)
        orig_x = int(check_x / self.scale)
        orig_y = int(y / self.scale)

        if 0 <= orig_x < img.width() and 0 <= orig_y < img.height():
            # 讀取 Alpha 值
            pixel_color = img.pixelColor(orig_x, orig_y)
            return pixel_color.alpha() >= 30

        return False

    def is_head_top_hit(self, pos: QPoint) -> bool:
        """判定是否點擊頭頂中央區域 (摸頭享受)"""
        if not self.is_pixel_opaque(pos):
            return False
        orig_y = int(pos.y() / self.scale)
        orig_x = int(pos.x() / self.scale)
        return orig_y <= 75 and (65 <= orig_x <= 127)

    def is_cheek_hit(self, pos: QPoint) -> bool:
        """判定是否點擊臉頰側邊 (被戳臉頰不滿反應)"""
        if not self.is_pixel_opaque(pos):
            return False
        orig_y = int(pos.y() / self.scale)
        orig_x = int(pos.x() / self.scale)
        # 臉頰高度在 70 ~ 118 且位於臉部左右兩側
        is_cheek_y = 65 <= orig_y <= 118
        is_cheek_x = (45 <= orig_x <= 84) or (108 <= orig_x <= 147)
        return is_cheek_y and is_cheek_x

    def is_head_hit(self, pos: QPoint) -> bool:
        """判定點擊位置是否命中角色頭部 (y_orig <= 118 且為實體不透明像素)"""
        if not self.is_pixel_opaque(pos):
            return False
        orig_y = int(pos.y() / self.scale)
        return orig_y <= 118

    def mousePressEvent(self, event: QMouseEvent):
        if not self.is_pixel_opaque(event.pos()):
            event.ignore()
            return

        if event.button() == Qt.MouseButton.LeftButton:
            # 點擊睡眠中的角色：完整執行甦醒動畫流程 (wake -> stretch -> stand_up)
            if self.is_sleeping or self.current_state in ["sleep", "failed"]:
                self.is_sleeping = False
                self.wake_grace_until = time.time() + 20.0
                self.current_state = "wake"
                self.frame_index = 0
                self.frame_timer = 0.0
                self.logger.info("Sleeping pet clicked: waking up through full wake->stretch sequence.")
                event.accept()
                return

            self.is_mouse_down = True
            self.is_dragging = False
            self.press_local_pos = event.pos()
            self.drag_start_global = event.globalPosition().toPoint()
            self.drag_start_window = self.pos()
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self.show_context_menu(event.globalPosition().toPoint())
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self.is_mouse_down and not self.is_dragging:
            # 檢查移動距離是否超過拖曳門檻 (8 px)
            dist = (event.globalPosition().toPoint() - self.drag_start_global).manhattanLength()
            if dist >= self.drag_threshold:
                self.is_dragging = True
                self.attached_hwnd = None # 拖動時脫離吸附
                self.physics.start_drag()
                self.current_state = "running-right"
                self.frame_index = 0
                self.grabMouse() # 鎖定滑鼠，確保游標移出視窗也能收到放開事件
                self.logger.info("Drag started: passed threshold.")

        if self.is_dragging:
            delta = event.globalPosition().toPoint() - self.drag_start_global
            new_pos = self.drag_start_window + delta
            self.move(new_pos)
            self.physics.x = float(new_pos.x())
            self.physics.y = float(new_pos.y())

            # 根據拖曳位移與速度切換動作 (劇烈水平移動為跑步，垂直或緩慢時為懸空掙扎)
            dx = delta.x()
            dy = delta.y()
            if abs(dx) > 15:
                self.current_state = "running-right" if dx > 0 else "running-left"
            else:
                self.current_state = "drag_struggle" # 懸空踢腿掙扎

            target_tilt = max(-22.0, min(22.0, float(dx) * 0.35))
            self.physics.target_tilt = target_tilt
            event.accept()
        else:
            if self.is_pixel_opaque(event.pos()):
                self.setCursor(Qt.CursorShape.PointingHandCursor)
                event.accept()
            else:
                self.unsetCursor()
                event.ignore()

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            if self.is_dragging:
                # 拖曳放手流程：下落與觸地緩衝 (絕不誤觸摸頭)
                self.is_dragging = False
                self.is_mouse_down = False
                self.releaseMouse()
                self.physics.target_tilt = 0.0

                # 檢測腳底是否落在真實 Windows 視窗頂部邊框 (需啟用視窗互動)
                pet_bottom_y = self.y() + self.win_height - int(5 * self.scale)
                pet_center_x = self.x() + self.win_width // 2
                found = find_window_under_point(pet_center_x, pet_bottom_y, ignore_hwnd=int(self.winId())) if self.window_interaction_enabled else None
                if found:
                    hwnd, rect = found
                    self.attached_hwnd = hwnd
                    self.attached_offset_x = self.x() - rect[0]
                    self.window_stay_timer = 0.0
                    self.hang_timer = 0.0
                    self.physics.is_falling = False
                    self.physics.is_grounded = True

                    # 視窗邊緣懸掛判定：若靠近視窗左右兩端 (邊界 70 px 內)，觸發懸掛 (hang_window)
                    dist_to_left = abs(pet_center_x - rect[0])
                    dist_to_right = abs(rect[2] - pet_center_x)
                    import random

                    if (dist_to_left < 70 or dist_to_right < 70) and self.frames_cache.get("hang_window"):
                        self.current_state = "hang_window" # 雙手扒住外沿懸掛
                    elif random.random() < 0.5 and self.frames_cache.get("climb_window"):
                        self.current_state = "climb_window" # 翻身上窗框
                    elif random.random() < 0.5 and self.frames_cache.get("pull_up_window"):
                        self.current_state = "pull_up_window" # 奮力拉起爬上
                    else:
                        self.current_state = "sit_swing_legs" # 坐在視窗框上晃腳

                    self.frame_index = 0
                    self.frame_timer = 0.0
                    self.wake_grace_until = time.time() + 15.0

                    # 依據初始動作錨點精確對齊窗框頂端
                    anchor_x, anchor_y = self.get_window_anchor(self.current_state, 0)
                    snap_y = rect[1] - int(round(anchor_y * self.scale))
                    self.move(self.x(), snap_y)
                    self.physics.y = float(snap_y)

                    self.logger.info(f"Attached to window top: hwnd={hwnd}, rect={rect}, state={self.current_state}, snap_y={snap_y}")
                    event.accept()
                    return

                # 若未降落在視窗框，則落向 Windows 工作列
                screen = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
                if screen:
                    avail_geo = screen.availableGeometry()
                    self.physics.ground_y = float(avail_geo.bottom() - self.win_height + int(5 * self.scale))

                self.physics.release_drag()
                self.current_state = "jumping"
                self.logger.info(f"Drag released: falling initiated to ground {self.physics.ground_y}.")
                event.accept()
            elif self.is_mouse_down:
                # 短按放開流程：未超過拖曳門檻，視為點擊
                self.is_mouse_down = False
                now = time.time()

                if self.current_state == "remind_rest":
                    self.current_state = "idle"
                    self.remind_rest_timer = 0.0
                    self.frame_index = 0
                    self.logger.info("Rest reminder dismissed by user click.")
                    event.accept()
                    return

                # 清理 1.2 秒前的過期點擊
                self.click_history = [t for t in self.click_history if now - t <= 1.2]
                self.click_history.append(now)

                # 判斷是否為快速連續點擊 (1.2 秒內 3 次以上且不在冷卻中)
                if len(self.click_history) >= 3 and now > self.confused_cooldown:
                    self.click_history.clear()
                    self.confused_cooldown = now + 3.0 # 進入 3 秒冷卻
                    self.pre_reaction_state = self.current_state
                    self.current_state = "click_confused"
                    self.frame_index = 0
                    self.frame_timer = 0.0
                    self.logger.info("Rapid clicks detected: triggering click_confused animation.")
                else:
                    # 一般單次短按判定
                    release_pos = event.pos()
                    if self.is_cheek_hit(release_pos):
                        # 命中臉頰：觸發戳臉頰反應 (委屈/不滿)
                        self.pre_reaction_state = self.current_state
                        self.current_state = "poke_cheek"
                        self.frame_index = 0
                        self.frame_timer = 0.0
                        self.logger.info("Cheek poked: triggering poke_cheek animation.")
                    elif self.is_head_hit(release_pos):
                        # 命中頭部/頭頂：觸發摸頭享受反應
                        self.pre_reaction_state = self.current_state
                        self.current_state = "pet_head"
                        self.frame_index = 0
                        self.frame_timer = 0.0
                        self.logger.info("Head touched: triggering pet_head animation.")
                    else:
                        # 點擊身體其他部位
                        if self.attached_hwnd and self.frames_cache.get("descend_window"):
                            # 如果在視窗框上，點擊身體主動順勢滑落回桌面
                            self.current_state = "descend_window"
                            self.frame_index = 0
                            self.frame_timer = 0.0
                            self.logger.info("Clicked on window pet: triggering descend_window.")
                        else:
                            # 在地面上點擊身體：若為坐姿或看書，起立 (stand_up)；若為趴姿，起身 (stand_up_from_lie)；若為站姿，打哈欠伸懶腰 (stretch)
                            if self.current_state in ["sit_swing_legs", "read_book", "waiting", "sit_down"]:
                                if self.frames_cache.get("stand_up"):
                                    self.current_state = "stand_up"
                                    self.frame_index = 0
                                    self.frame_timer = 0.0
                                    self.logger.info("Clicked body while sitting: standing up.")
                            elif self.current_state in ["lie_down", "failed"]:
                                if self.frames_cache.get("stand_up_from_lie"):
                                    self.current_state = "stand_up_from_lie"
                                    self.frame_index = 0
                                    self.frame_timer = 0.0
                                    self.logger.info("Clicked body while lying: standing up from lie.")
                            else:
                                if self.frames_cache.get("stretch"):
                                    self.current_state = "stretch"
                                    self.frame_index = 0
                                    self.frame_timer = 0.0
                                    self.logger.info("Body touched: stretching happily.")
                                else:
                                    self.logger.info("Body touched: soft reaction.")
                event.accept()
        else:
            super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        """緊急退出機制：按下 Esc 鍵直接退出"""
        if event.key() == Qt.Key.Key_Escape:
            self.quit_pet()
            event.accept()
        else:
            super().keyPressEvent(event)

    def show_context_menu(self, global_pos: QPoint):
        """彈出原生右鍵選單 (純淨管理功能，無手動動作干擾)"""
        menu = QMenu(self)
        menu.setTitle("GOLDIE 桌面寵物")

        size_menu = menu.addMenu("寵物大小")
        s96 = size_menu.addAction("小型 (96 px)")
        s96.setCheckable(True)
        s96.setChecked(self.character_size == 96)
        s96.triggered.connect(lambda: self.apply_character_size(96))

        s128 = size_menu.addAction("標準 (128 px)")
        s128.setCheckable(True)
        s128.setChecked(self.character_size == 128)
        s128.triggered.connect(lambda: self.apply_character_size(128))

        menu.addSeparator()
        roam_act = menu.addAction("啟用桌面漫遊 (散步)")
        roam_act.setCheckable(True)
        roam_act.setChecked(self.allow_roam)
        roam_act.triggered.connect(self.toggle_roam)

        win_act = menu.addAction("啟用視窗互動 (吸附窗框)")
        win_act.setCheckable(True)
        win_act.setChecked(self.window_interaction_enabled)
        win_act.triggered.connect(self.toggle_window_interaction)

        menu.addSeparator()
        reset_act = menu.addAction("重設位置 (貼齊工作列)")
        reset_act.triggered.connect(self.reset_position)

        menu.addSeparator()
        quit_act = menu.addAction("關閉桌面寵物 (Esc)")
        quit_act.triggered.connect(self.quit_pet)

        menu.exec(global_pos)

    def reset_position(self):
        """將寵物重設並貼齊螢幕右下角工作列"""
        if self.attached_hwnd:
            self.attached_hwnd = None
            self.physics.is_falling = False
            self.physics.is_grounded = True
        self.current_state = "idle"
        self.apply_character_size(self.character_size, snap=True)
        self.logger.info("Reset pet position to taskbar corner.")

    def toggle_roam(self):
        """切換是否允許在工作列上自主漫步"""
        self.allow_roam = not self.allow_roam
        if not self.allow_roam and self.current_state in ["running-right", "running-left"]:
            self.current_state = "idle"
        self.save_config()
        self.logger.info(f"Toggled allow_roam: {self.allow_roam}")

    def toggle_window_interaction(self):
        """切換是否允許吸附與攀爬桌面視窗"""
        self.window_interaction_enabled = not self.window_interaction_enabled
        if not self.window_interaction_enabled and self.attached_hwnd:
            self.logger.info("Window interaction disabled while attached: descending from window.")
            if self.frames_cache.get("descend_window"):
                self.current_state = "descend_window"
                self.frame_index = 0
                self.frame_timer = 0.0
            else:
                self.attached_hwnd = None
                self.physics.release_drag()
                self.current_state = "jumping"
        self.save_config()
        self.logger.info(f"Toggled window_interaction_enabled: {self.window_interaction_enabled}")

    def quit_pet(self):
        """觸發道別動畫後優雅關閉；若再次觸發或超時則立即結束"""
        if self.is_exiting:
            self.really_quit_pet()
            return

        self.logger.info("Executing quit_pet(): playing farewell animation before exit...")
        self.is_exiting = True
        self.exit_timeout_timer = 0.0
        self.is_dragging = False
        self.attached_hwnd = None

        if self.frames_cache.get("farewell") and len(self.frames_cache["farewell"]) > 1:
            self.current_state = "farewell"
            self.frame_index = 0
            self.frame_timer = 0.0
        else:
            self.really_quit_pet()

    def really_quit_pet(self):
        """立即完全終止程序：停止計時器、隱藏托盤、關閉視窗並結束程序"""
        self.logger.info("Executing really_quit_pet()...")
        if hasattr(self, "render_timer") and self.render_timer.isActive():
            self.render_timer.stop()
        if hasattr(self, "tray_icon") and self.tray_icon:
            self.tray_icon.hide()
            self.tray_icon.deleteLater()
        self.close()
        self.logger.info("Pet closed successfully.")
        QApplication.quit()

def main():
    # 支援 Windows 高 DPI 縮放
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    pet = GoldiePetWidget()
    pet.show()

    sys.exit(app.exec())

if __name__ == "__main__":
    main()
