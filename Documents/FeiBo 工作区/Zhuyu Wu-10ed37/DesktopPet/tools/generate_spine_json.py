import json
from pathlib import Path

# 定義 Spine 3.8 / 4.0 相容骨骼結構資料
# 基準尺寸 155 x 245，原點設於雙腳地面中心 (x: 77.5, y: 0)
spine_data = {
    "skeleton": {
        "hash": "goldie_pet_v1",
        "spine": "3.8.99",
        "x": -77.5,
        "y": 0,
        "width": 155,
        "height": 245,
        "images": "./parts/"
    },
    "bones": [
        {"name": "root"},
        {"name": "hip", "parent": "root", "x": 0, "y": 60},
        {"name": "torso", "parent": "hip", "x": 0, "y": 35},
        {"name": "head", "parent": "torso", "x": 0, "y": 55},
        # 耳朵（掛載於頭部，由頂端向下擺動）
        {"name": "ear_l", "parent": "head", "x": -45, "y": 30, "length": 70, "rotation": -85},
        {"name": "ear_r", "parent": "head", "x": 45, "y": 30, "length": 70, "rotation": -95},
        # 臉部五官（掛載於頭部）
        {"name": "eye_l", "parent": "head", "x": -18, "y": 15},
        {"name": "eye_r", "parent": "head", "x": 18, "y": 15},
        {"name": "brows", "parent": "head", "x": 0, "y": 28},
        {"name": "nose", "parent": "head", "x": 0, "y": 3},
        {"name": "mouth", "parent": "head", "x": 0, "y": -12},
        # 上肢手臂
        {"name": "arm_l", "parent": "torso", "x": -35, "y": 20, "length": 40, "rotation": -80},
        {"name": "arm_r", "parent": "torso", "x": 35, "y": 20, "length": 40, "rotation": -100},
        # 下肢腿部
        {"name": "leg_l", "parent": "hip", "x": -20, "y": -10, "length": 45, "rotation": -90},
        {"name": "leg_r", "parent": "hip", "x": 20, "y": -10, "length": 45, "rotation": -90},
        # 尾巴
        {"name": "tail", "parent": "hip", "x": -28, "y": 5, "length": 30, "rotation": 160}
    ],
    "slots": [
        {"name": "tail", "bone": "tail", "attachment": "tail"},
        {"name": "leg_l", "bone": "leg_l", "attachment": "leg_l"},
        {"name": "leg_r", "bone": "leg_r", "attachment": "leg_r"},
        {"name": "torso", "bone": "torso", "attachment": "torso"},
        {"name": "collar", "bone": "torso", "attachment": "collar"},
        {"name": "arm_l", "bone": "arm_l", "attachment": "arm_l"},
        {"name": "arm_r", "bone": "arm_r", "attachment": "arm_r"},
        {"name": "ear_l", "bone": "ear_l", "attachment": "ear_l"},
        {"name": "ear_r", "bone": "ear_r", "attachment": "ear_r"},
        {"name": "head_base", "bone": "head", "attachment": "head_base"},
        {"name": "blush", "bone": "head", "attachment": "blush"},
        {"name": "eye_l", "bone": "eye_l", "attachment": "eye_l"},
        {"name": "eye_r", "bone": "eye_r", "attachment": "eye_r"},
        {"name": "eyelid_l", "bone": "eye_l", "attachment": None},
        {"name": "eyelid_r", "bone": "eye_r", "attachment": None},
        {"name": "brows", "bone": "brows", "attachment": "brows"},
        {"name": "nose_mouth", "bone": "nose", "attachment": "nose_mouth"}
    ],
    "skins": {
        "default": {
            "tail": {"tail": {"x": 15, "y": 0, "rotation": -160, "width": 40, "height": 30}},
            "leg_l": {"leg_l": {"x": 22, "y": 0, "rotation": 90, "width": 35, "height": 55}},
            "leg_r": {"leg_r": {"x": 22, "y": 0, "rotation": 90, "width": 35, "height": 55}},
            "torso": {"torso": {"x": 0, "y": -10, "width": 80, "height": 75}},
            "collar": {"collar": {"x": 0, "y": 15, "width": 40, "height": 20}},
            "arm_l": {"arm_l": {"x": 20, "y": 0, "rotation": 80, "width": 30, "height": 50}},
            "arm_r": {"arm_r": {"x": 20, "y": 0, "rotation": 100, "width": 30, "height": 50}},
            "ear_l": {"ear_l": {"x": 40, "y": 0, "rotation": 85, "width": 50, "height": 110}},
            "ear_r": {"ear_r": {"x": 40, "y": 0, "rotation": 95, "width": 50, "height": 110}},
            "head_base": {"head_base": {"x": 0, "y": 10, "width": 110, "height": 115}},
            "blush": {"blush": {"x": 0, "y": -15, "width": 85, "height": 20}},
            "eye_l": {"eye_l": {"x": 0, "y": 0, "width": 18, "height": 20}},
            "eye_r": {"eye_r": {"x": 0, "y": 0, "width": 18, "height": 20}},
            "eyelid_l": {"eyelid_l": {"x": 0, "y": 0, "width": 18, "height": 10}},
            "eyelid_r": {"eyelid_r": {"x": 0, "y": 0, "width": 18, "height": 10}},
            "brows": {"brows": {"x": 0, "y": 0, "width": 60, "height": 15}},
            "nose_mouth": {"nose_mouth": {"x": 0, "y": -8, "width": 25, "height": 25}}
        }
    },
    "animations": {
        "idle": {
            "bones": {
                "hip": {
                    "translate": [
                        {"time": 0, "x": 0, "y": 0, "curve": [0.25, 0, 0.75, 1]},
                        {"time": 1.6, "x": 0, "y": -2.5, "curve": [0.25, 0, 0.75, 1]},
                        {"time": 3.2, "x": 0, "y": 0}
                    ]
                },
                "torso": {
                    "scale": [
                        {"time": 0, "x": 1.0, "y": 1.0, "curve": [0.25, 0, 0.75, 1]},
                        {"time": 1.6, "x": 1.025, "y": 0.98, "curve": [0.25, 0, 0.75, 1]},
                        {"time": 3.2, "x": 1.0, "y": 1.0}
                    ]
                },
                "head": {
                    "translate": [
                        {"time": 0, "x": 0, "y": 0, "curve": [0.25, 0, 0.75, 1]},
                        {"time": 1.6, "x": 0, "y": -1.5, "curve": [0.25, 0, 0.75, 1]},
                        {"time": 3.2, "x": 0, "y": 0}
                    ],
                    "rotate": [
                        {"time": 0, "angle": 0, "curve": [0.25, 0, 0.75, 1]},
                        {"time": 1.6, "angle": 1.2, "curve": [0.25, 0, 0.75, 1]},
                        {"time": 3.2, "angle": 0}
                    ]
                },
                "ear_l": {
                    "rotate": [
                        {"time": 0, "angle": 0, "curve": [0.25, 0, 0.75, 1]},
                        {"time": 1.6, "angle": -3.5, "curve": [0.25, 0, 0.75, 1]},
                        {"time": 3.2, "angle": 0}
                    ]
                },
                "ear_r": {
                    "rotate": [
                        {"time": 0, "angle": 0, "curve": [0.25, 0, 0.75, 1]},
                        {"time": 1.6, "angle": 3.5, "curve": [0.25, 0, 0.75, 1]},
                        {"time": 3.2, "angle": 0}
                    ]
                }
            }
        }
    }
}

out_file = Path("DesktopPet/assets/spine/goldie.json")
with out_file.open("w", encoding="utf-8") as f:
    json.dump(spine_data, f, indent=2, ensure_ascii=False)

print(f"Spine JSON written to {out_file}")
