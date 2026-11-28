"""
將 Live2D/Spine 規格桌面寵物打包為單一 EXE 的腳本
"""
import subprocess
import sys
from pathlib import Path

def build():
    root = Path(__file__).resolve().parent
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconsole",
        "--onefile",
        "--name=GOLDIE_Pet",
        f"--add-data={root / 'config.json'};.",
        f"--add-data={root / 'assets'};assets",
        f"--add-data={root / 'spine_engine'};spine_engine",
        str(root / "main.py")
    ]
    print("開始打包 GOLDIE Spine 桌面寵物...")
    subprocess.check_call(cmd, cwd=str(root))
    print("\n打包完成！獨立執行檔位置：DesktopPet/dist/GOLDIE_Pet.exe")

if __name__ == '__main__':
    build()
