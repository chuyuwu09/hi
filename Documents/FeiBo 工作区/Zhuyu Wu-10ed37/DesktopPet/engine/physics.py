"""
程序化物理與動畫驅動 (Procedural Animation & Physics Engine)
負責 60 FPS 物理移動、重力、落地擠壓彈性 (Squash & Stretch)、拖曳傾角與平滑呼吸
"""
import math
from typing import Tuple

class PhysicsSystem:
    def __init__(self, ground_y: float = 800.0):
        # 空間座標與速度
        self.x: float = 0.0
        self.y: float = ground_y
        self.vx: float = 0.0
        self.vy: float = 0.0
        self.ground_y: float = ground_y

        # 重力物理常數
        self.gravity: float = 1400.0  # px / s^2
        self.is_falling: bool = False
        self.is_grounded: bool = True

        # 彈性與擠壓變形 (Squash & Stretch)
        self.squash_scale_x: float = 1.0
        self.squash_scale_y: float = 1.0
        self.spring_vel_x: float = 0.0
        self.spring_vel_y: float = 0.0
        self.spring_k: float = 240.0   # 剛性
        self.spring_damp: float = 14.0 # 阻尼

        # 拖曳與運動傾斜角 (Tilt Angle)
        self.tilt_angle: float = 0.0
        self.target_tilt: float = 0.0

        # 程序化呼吸計時器
        self.breath_time: float = 0.0

    def start_drag(self):
        self.is_falling = False
        self.is_grounded = False
        self.vx = 0.0
        self.vy = 0.0

    def release_drag(self, initial_vy: float = 0.0):
        self.is_falling = True
        self.is_grounded = False
        self.vy = initial_vy

    def trigger_landing_squash(self, impact_strength: float = 1.0):
        """落地時產生果凍緩衝擠壓 (X 擴張, Y 壓縮)"""
        # 限制衝擊力
        strength = min(max(impact_strength, 0.1), 1.5)
        self.squash_scale_y = max(0.65, 1.0 - 0.35 * strength)
        self.squash_scale_x = min(1.35, 1.0 + 0.35 * strength)
        self.spring_vel_x = 0.0
        self.spring_vel_y = 0.0

    def update(self, dt: float) -> bool:
        """60 FPS 物理積分計算，回傳是否仍在進行物理變化"""
        has_motion = False

        # 1. 呼吸律動累計 (約 3.2 秒一次平緩週期)
        self.breath_time += dt
        if self.breath_time > 10000.0:
            self.breath_time = 0.0

        # 2. 自由落體與地面碰撞
        if self.is_falling:
            has_motion = True
            self.vy += self.gravity * dt
            self.y += self.vy * dt

            # 落地判斷
            if self.y >= self.ground_y:
                self.y = self.ground_y
                impact = abs(self.vy) / 800.0
                self.vy = 0.0
                self.is_falling = False
                self.is_grounded = True
                self.trigger_landing_squash(impact)

        # 3. 落地緩衝果凍彈簧物理 (Spring Dynamics)
        # 目標為 (1.0, 1.0)
        diff_y = 1.0 - self.squash_scale_y
        force_y = diff_y * self.spring_k - self.spring_vel_y * self.spring_damp
        self.spring_vel_y += force_y * dt
        self.squash_scale_y += self.spring_vel_y * dt

        diff_x = 1.0 - self.squash_scale_x
        force_x = diff_x * self.spring_k - self.spring_vel_x * self.spring_damp
        self.spring_vel_x += force_x * dt
        self.squash_scale_x += self.spring_vel_x * dt

        # 抑制微小抖動
        if abs(diff_y) < 0.002 and abs(self.spring_vel_y) < 0.02:
            self.squash_scale_y = 1.0
            self.spring_vel_y = 0.0
        else:
            has_motion = True

        if abs(diff_x) < 0.002 and abs(self.spring_vel_x) < 0.02:
            self.squash_scale_x = 1.0
            self.spring_vel_x = 0.0
        else:
            has_motion = True

        # 4. 傾斜角平滑插值 (Sway Lerp)
        tilt_diff = self.target_tilt - self.tilt_angle
        if abs(tilt_diff) > 0.05:
            self.tilt_angle += tilt_diff * min(1.0, 12.0 * dt)
            has_motion = True
        else:
            self.tilt_angle = self.target_tilt

        return has_motion

    def get_procedural_transform(self, state: str) -> Tuple[float, float, float, float]:
        """
        回傳 (scale_x, scale_y, offset_y, rotation_deg)
        在不破壞手繪質感的原則下疊加平滑微動態
        """
        # 基礎呼吸 (正弦波幅度控制在 1.5% 以內，保持手繪比例)
        breath_factor = 0.0
        if state in ['idle', 'read_book', 'sit_swing_legs', 'sleep', 'drowse']:
            freq = 1.5 if state == 'sleep' else 2.2
            amp = 0.015 if state != 'sleep' else 0.025
            breath_factor = math.sin(self.breath_time * freq) * amp

        final_sx = self.squash_scale_x * (1.0 - breath_factor * 0.5)
        final_sy = self.squash_scale_y * (1.0 + breath_factor)
        offset_y = (1.0 - final_sy) * 60.0  # 腳底貼平補償

        return final_sx, final_sy, offset_y, self.tilt_angle
