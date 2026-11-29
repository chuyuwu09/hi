import os
from pathlib import Path
from PIL import Image
import numpy as np

# 建立輸出目錄
out_dir = Path("DesktopPet/assets/spine/parts")
out_dir.mkdir(parents=True, exist_ok=True)

src_path = r"D:\下載\current-thinking-source.png"
im = Image.open(src_path).convert("RGBA")

# 提取第一格標準正面立繪 (X: [20, 172], Y: [15, 299], 尺寸: 153x285)
master_im = im.crop((20, 15, 173, 300))
W, H = master_im.size # 153 x 285
arr = np.array(master_im)
print(f"Master canvas: {W}x{H}")

# 遮擋補繪擴展算法 (Inpainting Dilation)
def inpaint_expand(part_arr, pad=6):
    h, w, c = part_arr.shape
    res = np.copy(part_arr)
    for _ in range(pad):
        curr_alpha = res[:, :, 3] > 0
        diff = np.zeros_like(curr_alpha)
        for dy, dx in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            shifted = np.roll(np.roll(curr_alpha, dy, axis=0), dx, axis=1)
            diff |= (shifted & ~curr_alpha)
        for y, x in np.argwhere(diff):
            y0, y1 = max(0, y-1), min(h, y+2)
            x0, x1 = max(0, x-1), min(w, x+2)
            nbr_mask = curr_alpha[y0:y1, x0:x1]
            if np.any(nbr_mask):
                nbr_colors = res[y0:y1, x0:x1][nbr_mask]
                mean_c = np.mean(nbr_colors, axis=0)
                res[y, x, :3] = mean_c[:3]
                res[y, x, 3] = int(mean_c[3] * 0.95)
    return res

# 1. 左右耳朵 (Ears)
ear_l_mask = np.zeros((H, W), dtype=bool)
ear_l_mask[35:165, 0:48] = True
ear_l_arr = np.zeros_like(arr)
ear_l_arr[ear_l_mask & (arr[:, :, 3] > 10)] = arr[ear_l_mask & (arr[:, :, 3] > 10)]
ear_l_arr = inpaint_expand(ear_l_arr, pad=4)
Image.fromarray(ear_l_arr).save(out_dir / "ear_l.png")

ear_r_mask = np.zeros((H, W), dtype=bool)
ear_r_mask[35:165, 105:153] = True
ear_r_arr = np.zeros_like(arr)
ear_r_arr[ear_r_mask & (arr[:, :, 3] > 10)] = arr[ear_r_mask & (arr[:, :, 3] > 10)]
ear_r_arr = inpaint_expand(ear_r_arr, pad=4)
Image.fromarray(ear_r_arr).save(out_dir / "ear_r.png")

# 2. 頭部底層 (Head Base)
head_mask = np.zeros((H, W), dtype=bool)
head_mask[10:155, 25:128] = True
head_arr = np.zeros_like(arr)
head_arr[head_mask & (arr[:, :, 3] > 10)] = arr[head_mask & (arr[:, :, 3] > 10)]
head_arr = inpaint_expand(head_arr, pad=6)
Image.fromarray(head_arr).save(out_dir / "head_base.png")

# 3. 五官細節 (Eyes, Brows, Nose, Blush)
eye_l_mask = np.zeros((H, W), dtype=bool)
eye_l_mask[75:98, 50:68] = True
eye_l_arr = np.zeros_like(arr)
eye_l_arr[eye_l_mask & (arr[:, :, 3] > 10)] = arr[eye_l_mask & (arr[:, :, 3] > 10)]
Image.fromarray(eye_l_arr).save(out_dir / "eye_l.png")

eye_r_mask = np.zeros((H, W), dtype=bool)
eye_r_mask[75:98, 85:103] = True
eye_r_arr = np.zeros_like(arr)
eye_r_arr[eye_r_mask & (arr[:, :, 3] > 10)] = arr[eye_r_mask & (arr[:, :, 3] > 10)]
Image.fromarray(eye_r_arr).save(out_dir / "eye_r.png")

brows_mask = np.zeros((H, W), dtype=bool)
brows_mask[60:76, 45:108] = True
brows_arr = np.zeros_like(arr)
brows_arr[brows_mask & (arr[:, :, 3] > 10)] = arr[brows_mask & (arr[:, :, 3] > 10)]
Image.fromarray(brows_arr).save(out_dir / "brows.png")

nose_mask = np.zeros((H, W), dtype=bool)
nose_mask[82:112, 68:86] = True
nose_arr = np.zeros_like(arr)
nose_arr[nose_mask & (arr[:, :, 3] > 10)] = arr[nose_mask & (arr[:, :, 3] > 10)]
Image.fromarray(nose_arr).save(out_dir / "nose_mouth.png")

blush_mask = np.zeros((H, W), dtype=bool)
blush_mask[92:108, 40:56] = True
blush_mask[92:108, 98:114] = True
blush_arr = np.zeros_like(arr)
blush_arr[blush_mask & (arr[:, :, 3] > 10)] = arr[blush_mask & (arr[:, :, 3] > 10)]
Image.fromarray(blush_arr).save(out_dir / "blush.png")

# 4. 軀幹與衣服 (Torso & Collar)
torso_mask = np.zeros((H, W), dtype=bool)
torso_mask[135:225, 32:122] = True
torso_arr = np.zeros_like(arr)
torso_arr[torso_mask & (arr[:, :, 3] > 10)] = arr[torso_mask & (arr[:, :, 3] > 10)]
torso_arr = inpaint_expand(torso_arr, pad=6)
Image.fromarray(torso_arr).save(out_dir / "torso.png")

collar_mask = np.zeros((H, W), dtype=bool)
collar_mask[135:158, 55:98] = True
collar_arr = np.zeros_like(arr)
collar_arr[collar_mask & (arr[:, :, 3] > 10)] = arr[collar_mask & (arr[:, :, 3] > 10)]
Image.fromarray(collar_arr).save(out_dir / "collar.png")

# 5. 上肢 (Arms)
arm_l_mask = np.zeros((H, W), dtype=bool)
arm_l_mask[150:210, 20:52] = True
arm_l_arr = np.zeros_like(arr)
arm_l_arr[arm_l_mask & (arr[:, :, 3] > 10)] = arr[arm_l_mask & (arr[:, :, 3] > 10)]
arm_l_arr = inpaint_expand(arm_l_arr, pad=5)
Image.fromarray(arm_l_arr).save(out_dir / "arm_l.png")

arm_r_mask = np.zeros((H, W), dtype=bool)
arm_r_mask[150:210, 101:133] = True
arm_r_arr = np.zeros_like(arr)
arm_r_arr[arm_r_mask & (arr[:, :, 3] > 10)] = arr[arm_r_mask & (arr[:, :, 3] > 10)]
arm_r_arr = inpaint_expand(arm_r_arr, pad=5)
Image.fromarray(arm_r_arr).save(out_dir / "arm_r.png")

# 6. 下肢 (Legs)
leg_l_mask = np.zeros((H, W), dtype=bool)
leg_l_mask[215:285, 38:72] = True
leg_l_arr = np.zeros_like(arr)
leg_l_arr[leg_l_mask & (arr[:, :, 3] > 10)] = arr[leg_l_mask & (arr[:, :, 3] > 10)]
leg_l_arr = inpaint_expand(leg_l_arr, pad=5)
Image.fromarray(leg_l_arr).save(out_dir / "leg_l.png")

leg_r_mask = np.zeros((H, W), dtype=bool)
leg_r_mask[215:285, 81:115] = True
leg_r_arr = np.zeros_like(arr)
leg_r_arr[leg_r_mask & (arr[:, :, 3] > 10)] = arr[leg_r_mask & (arr[:, :, 3] > 10)]
leg_r_arr = inpaint_expand(leg_r_arr, pad=5)
Image.fromarray(leg_r_arr).save(out_dir / "leg_r.png")

# 7. 尾巴 (Tail)
tail_mask = np.zeros((H, W), dtype=bool)
tail_mask[190:230, 24:48] = True
tail_arr = np.zeros_like(arr)
tail_arr[tail_mask & (arr[:, :, 3] > 10)] = arr[tail_mask & (arr[:, :, 3] > 10)]
tail_arr = inpaint_expand(tail_arr, pad=4)
Image.fromarray(tail_arr).save(out_dir / "tail.png")

print("All skeletal parts extracted and padded successfully!")
