from PIL import Image
import numpy as np
from pathlib import Path

parts_dir = Path("DesktopPet/assets/spine/parts")

# 1. 製作閉眼弧線眼皮 (Eyelids)
# 依據 head_base 的膚色 #FCE2BA 與眼線深色 #3C2415
head_arr = np.array(Image.open(parts_dir / "head_base.png"))
H, W, _ = head_arr.shape

eyelid_l = np.zeros((H, W, 4), dtype=np.uint8)
eyelid_r = np.zeros((H, W, 4), dtype=np.uint8)

# 左眼皮閉眼微笑弧線
for y in range(71, 75):
    for x in range(53, 67):
        eyelid_l[y, x] = [60, 36, 21, 255]
# 右眼皮閉眼微笑弧線
for y in range(71, 75):
    for x in range(89, 103):
        eyelid_r[y, x] = [60, 36, 21, 255]

Image.fromarray(eyelid_l).save(parts_dir / "eyelid_l.png")
Image.fromarray(eyelid_r).save(parts_dir / "eyelid_r.png")

# 2. 製作開口笑嘴巴 (Mouth Open)
mouth_open = np.zeros((H, W, 4), dtype=np.uint8)
# 紅色口腔 #D84A4A 與黑色外唇線
for y in range(84, 94):
    for x in range(73, 83):
        # 橢圓形開口
        dx = (x - 78) / 4.5
        dy = (y - 89) / 4.5
        if dx*dx + dy*dy <= 1.0:
            mouth_open[y, x] = [216, 74, 74, 255]
            if dx*dx + dy*dy > 0.65:
                mouth_open[y, x] = [60, 36, 21, 255]

Image.fromarray(mouth_open).save(parts_dir / "mouth_open.png")
print("Eyelids and mouth_open created successfully!")
