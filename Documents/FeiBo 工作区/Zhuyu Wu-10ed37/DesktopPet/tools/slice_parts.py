import os
from pathlib import Path
from PIL import Image, ImageFilter
import numpy as np

# 建立輸出目錄
out_dir = Path("DesktopPet/assets/spine/parts")
out_dir.mkdir(parents=True, exist_ok=True)

base_path = r"C:\Users\User\AppData\Local\Temp\feibo\289b0856-07d0-42d5-a7ee-f1e88b633632\goldie_perfect_base.png"
base_im = Image.open(base_path).convert("RGBA")
W, H = base_im.size # 155 x 245
arr = np.array(base_im)

print(f"Base size: {W}x{H}")

# 輔助函式：平滑延伸邊緣 (Inpainting dilation)，避免關節旋轉或網格拉伸時穿幫漏底
def expand_and_pad(part_arr, pad=4):
    h, w, c = part_arr.shape
    alpha = part_arr[:, :, 3] > 0
    res = np.copy(part_arr)
    # 取邊緣平均顏色向外蔓延
    for _ in range(pad):
        curr_alpha = res[:, :, 3] > 0
        diff = np.zeros_like(curr_alpha)
        for dy, dx in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            shifted = np.roll(np.roll(curr_alpha, dy, axis=0), dx, axis=1)
            diff |= (shifted & ~curr_alpha)
        # 將 diff 區域賦予相鄰顏色，透明度適度降低或設為全彩
        for y, x in np.argwhere(diff):
            # 取周圍 3x3 有顏色的平均
            y0, y1 = max(0, y-1), min(h, y+2)
            x0, x1 = max(0, x-1), min(w, x+2)
            nbr_mask = curr_alpha[y0:y1, x0:x1]
            if np.any(nbr_mask):
                nbr_colors = res[y0:y1, x0:x1][nbr_mask]
                mean_c = np.mean(nbr_colors, axis=0)
                res[y, x, :3] = mean_c[:3]
                res[y, x, 3] = 220 # 稍微羽化
    return res

# 依據精確幾何區間分割部位（基準尺寸 155 x 245）
# 1. 左右耳朵 (Ears)
# 左耳（畫面左側，角色的右耳）：約 x: 0~48, y: 35~145
ear_l_mask = np.zeros((H, W), dtype=bool)
ear_l_mask[35:145, 0:48] = True
ear_l_arr = np.zeros_like(arr)
ear_l_arr[ear_l_mask & (arr[:, :, 3] > 10)] = arr[ear_l_mask & (arr[:, :, 3] > 10)]
ear_l_arr = expand_and_pad(ear_l_arr, pad=3)
Image.fromarray(ear_l_arr).save(out_dir / "ear_l.png")

# 右耳（畫面右側，角色的左耳）：約 x: 107~155, y: 35~145
ear_r_mask = np.zeros((H, W), dtype=bool)
ear_r_mask[35:145, 107:155] = True
ear_r_arr = np.zeros_like(arr)
ear_r_arr[ear_r_mask & (arr[:, :, 3] > 10)] = arr[ear_r_mask & (arr[:, :, 3] > 10)]
ear_r_arr = expand_and_pad(ear_r_arr, pad=3)
Image.fromarray(ear_r_arr).save(out_dir / "ear_r.png")

# 2. 頭部臉部底層 (Head base without ears and body)
head_mask = np.zeros((H, W), dtype=bool)
head_mask[10:135, 30:125] = True
head_arr = np.zeros_like(arr)
head_arr[head_mask & (arr[:, :, 3] > 10)] = arr[head_mask & (arr[:, :, 3] > 10)]
head_arr = expand_and_pad(head_arr, pad=4)
Image.fromarray(head_arr).save(out_dir / "head_base.png")

# 3. 雙眼 (Eyes)、眉毛 (Brows)、腮紅 (Blush)、鼻子 (Nose)、嘴巴 (Mouth)
# 左眼 (畫面左側): x: 52~68, y: 65~82
eye_l_mask = np.zeros((H, W), dtype=bool)
eye_l_mask[65:82, 52:68] = True
eye_l_arr = np.zeros_like(arr)
eye_l_arr[eye_l_mask & (arr[:, :, 3] > 10)] = arr[eye_l_mask & (arr[:, :, 3] > 10)]
Image.fromarray(eye_l_arr).save(out_dir / "eye_l.png")

# 右眼 (畫面右側): x: 88~104, y: 65~82
eye_r_mask = np.zeros((H, W), dtype=bool)
eye_r_mask[65:82, 88:104] = True
eye_r_arr = np.zeros_like(arr)
eye_r_arr[eye_r_mask & (arr[:, :, 3] > 10)] = arr[eye_r_mask & (arr[:, :, 3] > 10)]
Image.fromarray(eye_r_arr).save(out_dir / "eye_r.png")

# 眉毛 (Brows): 左 50~68, 52~62 / 右 88~106, 52~62
brows_mask = np.zeros((H, W), dtype=bool)
brows_mask[52:64, 48:108] = True
brows_arr = np.zeros_like(arr)
brows_arr[brows_mask & (arr[:, :, 3] > 10)] = arr[brows_mask & (arr[:, :, 3] > 10)]
Image.fromarray(brows_arr).save(out_dir / "brows.png")

# 鼻子與嘴巴 (Nose & Mouth): x: 70~86, y: 72~96
nose_mouth_mask = np.zeros((H, W), dtype=bool)
nose_mouth_mask[72:96, 70:86] = True
nose_arr = np.zeros_like(arr)
nose_arr[nose_mouth_mask & (arr[:, :, 3] > 10)] = arr[nose_mouth_mask & (arr[:, :, 3] > 10)]
Image.fromarray(nose_arr).save(out_dir / "nose_mouth.png")

# 左右腮紅 (Blush): 左 42~56, 78~90 / 右 100~114, 78~90
blush_mask = np.zeros((H, W), dtype=bool)
blush_mask[78:90, 42:56] = True
blush_mask[78:90, 100:114] = True
blush_arr = np.zeros_like(arr)
blush_arr[blush_mask & (arr[:, :, 3] > 10)] = arr[blush_mask & (arr[:, :, 3] > 10)]
Image.fromarray(blush_arr).save(out_dir / "blush.png")

# 4. 軀幹與紅色上衣 (Body & Red Shirt)
torso_mask = np.zeros((H, W), dtype=bool)
torso_mask[120:195, 38:118] = True
torso_arr = np.zeros_like(arr)
torso_arr[torso_mask & (arr[:, :, 3] > 10)] = arr[torso_mask & (arr[:, :, 3] > 10)]
torso_arr = expand_and_pad(torso_arr, pad=4)
Image.fromarray(torso_arr).save(out_dir / "torso.png")

# 白色領口 (Collar): x: 60~96, y: 118~135
collar_mask = np.zeros((H, W), dtype=bool)
collar_mask[118:135, 60:96] = True
collar_arr = np.zeros_like(arr)
collar_arr[collar_mask & (arr[:, :, 3] > 10)] = arr[collar_mask & (arr[:, :, 3] > 10)]
Image.fromarray(collar_arr).save(out_dir / "collar.png")

# 5. 上肢 (Arms & Hands)
# 左手 (畫面左側): x: 26~52, y: 130~180
arm_l_mask = np.zeros((H, W), dtype=bool)
arm_l_mask[130:180, 26:52] = True
arm_l_arr = np.zeros_like(arr)
arm_l_arr[arm_l_mask & (arr[:, :, 3] > 10)] = arr[arm_l_mask & (arr[:, :, 3] > 10)]
arm_l_arr = expand_and_pad(arm_l_arr, pad=3)
Image.fromarray(arm_l_arr).save(out_dir / "arm_l.png")

# 右手 (畫面右側): x: 104~130, y: 130~180
arm_r_mask = np.zeros((H, W), dtype=bool)
arm_r_mask[130:180, 104:130] = True
arm_r_arr = np.zeros_like(arr)
arm_r_arr[arm_r_mask & (arr[:, :, 3] > 10)] = arr[arm_r_mask & (arr[:, :, 3] > 10)]
arm_r_arr = expand_and_pad(arm_r_arr, pad=3)
Image.fromarray(arm_r_arr).save(out_dir / "arm_r.png")

# 6. 下肢與腳掌 (Legs & Feet)
# 左腿與腳 (畫面左側): x: 44~74, y: 185~245
leg_l_mask = np.zeros((H, W), dtype=bool)
leg_l_mask[185:245, 44:74] = True
leg_l_arr = np.zeros_like(arr)
leg_l_arr[leg_l_mask & (arr[:, :, 3] > 10)] = arr[leg_l_mask & (arr[:, :, 3] > 10)]
leg_l_arr = expand_and_pad(leg_l_arr, pad=3)
Image.fromarray(leg_l_arr).save(out_dir / "leg_l.png")

# 右腿與腳 (畫面右側): x: 82~112, y: 185~245
leg_r_mask = np.zeros((H, W), dtype=bool)
leg_r_mask[185:245, 82:112] = True
leg_r_arr = np.zeros_like(arr)
leg_r_arr[leg_r_mask & (arr[:, :, 3] > 10)] = arr[leg_r_mask & (arr[:, :, 3] > 10)]
leg_r_arr = expand_and_pad(leg_r_arr, pad=3)
Image.fromarray(leg_r_arr).save(out_dir / "leg_r.png")

# 7. 尾巴 (Tail): x: 30~55, y: 165~195 (側身微露)
tail_mask = np.zeros((H, W), dtype=bool)
tail_mask[165:195, 30:55] = True
tail_arr = np.zeros_like(arr)
tail_arr[tail_mask & (arr[:, :, 3] > 10)] = arr[tail_mask & (arr[:, :, 3] > 10)]
tail_arr = expand_and_pad(tail_arr, pad=3)
Image.fromarray(tail_arr).save(out_dir / "tail.png")

print("All skeletal parts extracted and padded successfully!")
