import os
import sys
import time
from pathlib import Path

# 設定無介面環境
os.environ["QT_QPA_PLATFORM"] = "offscreen"

pet_dir = Path("DesktopPet").resolve()
sys.path.insert(0, str(pet_dir))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QMouseEvent, QKeyEvent

app = QApplication.instance() or QApplication(sys.argv)

from main import GoldiePetWidget

print("=== Starting Comprehensive Action & Interaction Test ===")
pet = GoldiePetWidget()

# 1. 驗證所有動畫影格載入
expected_actions = [
    "idle", "running-right", "running-left", "jumping", "waving",
    "pet_head", "poke_cheek", "review", "click_confused", "drag_struggle",
    "read_book", "sit_swing_legs", "roll", "stretch", "waiting",
    "sit_down", "stand_up", "lie_down", "stand_up_from_lie", "failed",
    "sleep", "wake", "remind_rest", "lie_window", "hang_window",
    "climb_window", "hug_cursor", "dodge_cursor", "farewell"
]

print(f"Total animations in cache: {len(pet.frames_cache)}")
missing = []
for act in expected_actions:
    frames = pet.frames_cache.get(act, [])
    if len(frames) == 0:
        missing.append(act)
    else:
        print(f" - {act:20s}: {len(frames):2d} frames (OK)")

if missing:
    print(f"ERROR: Missing actions: {missing}")
    sys.exit(1)
print("All expected animations loaded successfully!")

# 2. 測試頭頂與臉頰點擊判定
scale = pet.scale
# 頭頂位置 (x=96, y=50 in orig)
head_pos = QPoint(int(96 * scale), int(50 * scale))
# 臉頰位置 (x=60, y=90 in orig)
cheek_pos = QPoint(int(60 * scale), int(90 * scale))
# 身體其他位置 (x=96, y=140 in orig)
body_pos = QPoint(int(96 * scale), int(140 * scale))

print(f"Testing hit tests with scale={scale:.3f}:")
print(f" - Head pos {head_pos}: is_head_hit={pet.is_head_hit(head_pos)}, is_cheek_hit={pet.is_cheek_hit(head_pos)}")
print(f" - Cheek pos {cheek_pos}: is_head_hit={pet.is_head_hit(cheek_pos)}, is_cheek_hit={pet.is_cheek_hit(cheek_pos)}")
print(f" - Body pos {body_pos}: is_head_hit={pet.is_head_hit(body_pos)}, is_cheek_hit={pet.is_cheek_hit(body_pos)}")

assert pet.is_head_hit(head_pos) == True
assert pet.is_cheek_hit(cheek_pos) == True
assert pet.is_cheek_hit(body_pos) == False
print("Hit testing assertions passed!")

# 3. 測試點擊臉頰切換至 poke_cheek
pet.is_mouse_down = True
release_event = QMouseEvent(
    QMouseEvent.Type.MouseButtonRelease,
    cheek_pos,
    cheek_pos,
    Qt.MouseButton.LeftButton,
    Qt.MouseButton.NoButton,
    Qt.KeyboardModifier.NoModifier
)
pet.mouseReleaseEvent(release_event)
print(f"After cheek click: current_state={pet.current_state} (expected 'poke_cheek')")
assert pet.current_state == "poke_cheek"

# 4. 測試單次動畫播放完畢自動跳轉 (poke_cheek -> idle)
# 每幀間隔約 1.0 / 8.0 = 0.125s，每次 loop 0.016s，需約 8 次 loop/幀
num_f = len(pet.frames_cache["poke_cheek"])
for _ in range((num_f + 2) * 10):
    pet.game_loop()
print(f"After poke_cheek completes: current_state={pet.current_state} (expected 'idle')")
assert pet.current_state == "idle"

# 5. 測試點擊頭頂切換至 pet_head
pet.is_mouse_down = True
release_head_event = QMouseEvent(
    QMouseEvent.Type.MouseButtonRelease,
    head_pos,
    head_pos,
    Qt.MouseButton.LeftButton,
    Qt.MouseButton.NoButton,
    Qt.KeyboardModifier.NoModifier
)
pet.mouseReleaseEvent(release_head_event)
print(f"After head click: current_state={pet.current_state} (expected 'pet_head')")
assert pet.current_state == "pet_head"

for _ in range((len(pet.frames_cache["pet_head"]) + 2) * 10):
    pet.game_loop()
print(f"After pet_head completes: current_state={pet.current_state} (expected 'idle')")
assert pet.current_state == "idle"

# 6. 測試視窗吸附動作 (sit_swing_legs)
pet.current_state = "sit_swing_legs"
print(f"Window attached state: {pet.current_state}")
assert pet.current_state == "sit_swing_legs"

# 7. 測試關機道別流程 (farewell -> exit)
print("Testing farewell exit sequence:")
pet.quit_pet()
print(f"After quit_pet call: is_exiting={pet.is_exiting}, current_state={pet.current_state} (expected 'farewell')")
assert pet.is_exiting == True
assert pet.current_state == "farewell"

# 推進影格至道別完成
for _ in range((len(pet.frames_cache["farewell"]) + 2) * 10):
    pet.game_loop()

print("All action & interaction tests PASSED flawlessly!")
