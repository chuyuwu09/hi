import os
import sys
import time
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
pet_dir = Path("DesktopPet").resolve()
sys.path.insert(0, str(pet_dir))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QMouseEvent

app = QApplication.instance() or QApplication(sys.argv)
from main import GoldiePetWidget

print("=== Starting Full Action & Revised Interactions Test ===")
pet = GoldiePetWidget()

# 1. 檢查所有新加入與既有的核心動作
key_actions = [
    # 游標互動
    "idle", "chase_cursor", "hug_cursor", "dodge_cursor", "review", "pet_head", "poke_cheek", "click_confused", "drag_struggle",
    # 視窗互動
    "sit_window", "sit_swing_legs", "peek_window", "lie_window", "hang_window", "climb_window", "pull_up_window", "descend_window",
    # 生活與過渡
    "read_book", "roll", "stretch", "sit_down", "stand_up", "lie_down", "stand_up_from_lie",
    # 睡眠與情境
    "waiting", "failed", "sleep", "wake", "remind_rest", "farewell", "waving"
]

print(f"Total animations in cache: {len(pet.frames_cache)}")
missing = []
for act in key_actions:
    frames = pet.frames_cache.get(act, [])
    if len(frames) == 0:
        missing.append(act)
    else:
        print(f" - {act:20s}: {len(frames):2d} frames (OK)")

if missing:
    print(f"FAILED: Missing actions: {missing}")
    sys.exit(1)
print("\n>>> All key & revised actions loaded successfully!")

# 2. 測試手動觸發各類動作
test_targets = ["chase_cursor", "sit_window", "peek_window", "pull_up_window", "descend_window", "hug_cursor", "dodge_cursor"]
for tgt in test_targets:
    pet.play_manual_action(tgt)
    assert pet.current_state == tgt
    print(f"Manual trigger '{tgt}' OK!")

# 3. 測試 descend_window 結束後脫離視窗並接 jumping 下落
pet.move(500, 300)
pet.physics.x = 500.0
pet.physics.y = 300.0
pet.physics.is_grounded = False
pet.attached_hwnd = 12345
pet.play_manual_action("descend_window")
num_f = len(pet.frames_cache["descend_window"])
# 單步推進直到動畫剛好放完
while pet.current_state == "descend_window":
    pet.game_loop()

print(f"After descend_window completed: {pet.current_state} (is_falling={pet.physics.is_falling}, attached_hwnd={pet.attached_hwnd})")
assert pet.current_state == "jumping"
assert pet.physics.is_falling == True
assert pet.attached_hwnd is None

# 4. 測試 pull_up_window 結束後接 sit_swing_legs
pet.physics.is_falling = False
pet.physics.is_grounded = True
pet.physics.y = pet.physics.ground_y
pet.move(int(pet.physics.x), int(pet.physics.ground_y))
pet.play_manual_action("pull_up_window")
while pet.current_state == "pull_up_window":
    pet.game_loop()
print(f"After pull_up_window completed: {pet.current_state} (expected sit_swing_legs)")
assert pet.current_state == "sit_swing_legs"

print("\n=== ALL REVISED INTERACTIONS VERIFIED PASS ===")
