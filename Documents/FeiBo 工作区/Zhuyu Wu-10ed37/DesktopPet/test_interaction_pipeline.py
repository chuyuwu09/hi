import os
import sys
import time
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
pet_dir = Path("DesktopPet").resolve()
sys.path.insert(0, str(pet_dir))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QMouseEvent, QCursor

app = QApplication.instance() or QApplication(sys.argv)
from main import GoldiePetWidget

print("=== Starting Real-World Interaction & Transition Test ===")
pet = GoldiePetWidget()

# 測試 1: 游標懸停抱住游標 (hug_cursor)
print("\n--- Test 1: Hug Cursor Trigger ---")
center_pos = QPoint(int(pet.x() + pet.win_width / 2), int(pet.y() + pet.win_height / 2))
QCursor.setPos(center_pos)
pet.current_state = "idle"
pet.cursor_hover_timer = 0.0

# 模擬 0.6 秒的游標懸停
for _ in range(40):
    pet.game_loop()

print(f"State after cursor hover: {pet.current_state} (expected hug_cursor)")
assert pet.current_state == "hug_cursor"

# 游標移開，恢復 idle
QCursor.setPos(center_pos + QPoint(400, 400))
for _ in range(5):
    pet.game_loop()
print(f"State after cursor moved away: {pet.current_state} (expected idle)")
assert pet.current_state == "idle"

# 測試 2: 追逐游標 (chase_cursor)
print("\n--- Test 2: Chase Cursor Trigger ---")
pet.current_state = "idle"
pet.is_looking_cursor = False
# 游標在小狗右方 160 px 處，平緩移動 (每步 3 px = 約 180 px/s)
pet._last_cursor_pos = center_pos + QPoint(157, 0)
pet._last_dist = 157.0
QCursor.setPos(center_pos + QPoint(160, 0))
pet.game_loop()
print(f"State during cursor movement: {pet.current_state} (expected chase_cursor)")
assert pet.current_state == "chase_cursor"
assert pet.chase_timer > 0.0

# 測試 3: 閃避游標 (dodge_cursor)
print("\n--- Test 3: Dodge Cursor Trigger ---")
pet.current_state = "idle"
# 模擬游標原本在遠處 300 px，突然以 > 1000 px/s 衝到小狗身邊 80 px
pet._last_cursor_pos = center_pos + QPoint(300, 0)
pet._last_dist = 300.0
QCursor.setPos(center_pos + QPoint(80, 0))
pet.game_loop()
print(f"State after fast cursor rush: {pet.current_state} (expected dodge_cursor)")
assert pet.current_state == "dodge_cursor"

# 測試 4: 視窗邊緣懸掛 -> 翻身爬上 -> 晃腳 (hang_window -> pull_up_window -> sit_swing_legs)
print("\n--- Test 4: Hang Window -> Pull Up -> Sit Swing Legs ---")
pet.is_dragging = False
pet.attached_hwnd = 9999
pet.attached_offset_x = 20
pet.current_state = "hang_window"
pet.hang_timer = 0.0

print(f"Initial window attached state: {pet.current_state} on hwnd=9999")
assert pet.current_state == "hang_window"

# 推進時間超過 2.5 秒，確認自動切換至 pull_up_window
for _ in range(int(2.8 / 0.016)):
    pet.game_loop()

print(f"State after 2.5s hang: {pet.current_state} (expected pull_up_window)")
assert pet.current_state == "pull_up_window"

# 推進 pull_up_window 影格直到播放完成
while pet.current_state == "pull_up_window":
    pet.game_loop()

print(f"State after pull_up_window completes: {pet.current_state} (expected sit_swing_legs)")
assert pet.current_state == "sit_swing_legs"

# 測試 5: 在窗框上點擊身體 -> 滑落下落 (descend_window -> jumping)
print("\n--- Test 5: Click Body on Window -> Descend Window -> Jumping ---")
body_pos = QPoint(int(pet.win_width / 2), int(pet.win_height * 0.7))
# 模擬在窗框上短按身體
pet.is_mouse_down = True
release_event = QMouseEvent(
    QMouseEvent.Type.MouseButtonRelease,
    body_pos, body_pos,
    Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier
)
pet.mouseReleaseEvent(release_event)
print(f"State after clicking body on window: {pet.current_state} (expected descend_window)")
assert pet.current_state == "descend_window"

# 推進 descend_window 完成
while pet.current_state == "descend_window":
    pet.game_loop()

print(f"State after descend completes: {pet.current_state} (expected jumping, falling to ground)")
assert pet.current_state == "jumping"
assert pet.attached_hwnd is None
assert pet.physics.is_falling == True

# 測試 6: 地面點擊坐姿身體起立 (stand_up -> idle)
print("\n--- Test 6: Ground Click Sitting Body -> Stand Up -> Idle ---")
pet.attached_hwnd = None
pet.physics.is_falling = False
pet.physics.is_grounded = True
pet.current_state = "sit_swing_legs"

pet.is_mouse_down = True
pet.mouseReleaseEvent(release_event)
print(f"State after clicking sitting body: {pet.current_state} (expected stand_up)")
assert pet.current_state == "stand_up"

while pet.current_state == "stand_up":
    pet.game_loop()

print(f"State after stand_up completes: {pet.current_state} (expected idle)")
assert pet.current_state == "idle"

# 測試 7: 地面自然生活過渡 (sit_down -> sit_swing_legs)
print("\n--- Test 7: Posture Transition (sit_down -> sit_swing_legs) ---")
pet.current_state = "sit_down"
while pet.current_state == "sit_down":
    pet.game_loop()

print(f"State after sit_down completes: {pet.current_state} (expected sit_swing_legs)")
assert pet.current_state == "sit_swing_legs"

# 測試 8: 打滾過渡 (roll -> stand_up_from_lie -> idle)
print("\n--- Test 8: Roll Transition (roll -> stand_up_from_lie -> idle) ---")
pet.current_state = "roll"
while pet.current_state == "roll":
    pet.game_loop()
print(f"State after roll completes: {pet.current_state} (expected stand_up_from_lie)")
assert pet.current_state == "stand_up_from_lie"

while pet.current_state == "stand_up_from_lie":
    pet.game_loop()
print(f"State after stand_up_from_lie completes: {pet.current_state} (expected natural autonomous state)")
assert pet.current_state in ["idle", "running-right", "running-left", "sit_down", "sit_swing_legs", "read_book", "roll", "stretch"]

print("\n=== ALL COMPREHENSIVE INTERACTION TESTS PASSED! ===")
