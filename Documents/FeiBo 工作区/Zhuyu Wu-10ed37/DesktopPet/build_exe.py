"""
將 GOLDIE 桌面寵物打包為單一 EXE 執行檔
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
        "--clean",
        "--name=GOLDIE_Pet",
        f"--add-data={root / 'config.json'};.",
        f"--add-data={root / 'assets'};assets",
        f"--add-data={root / 'engine'};engine",
        f"--add-data={root / 'spine_engine'};spine_engine",
        str(root / "main.py")
    ]
    print("開始打包最新版 GOLDIE 桌面寵物...")
    subprocess.check_call(cmd, cwd=str(root))
    dist_exe = root / "dist" / "GOLDIE_Pet.exe"
    if dist_exe.exists():
        print(f"\n打包完成！獨立執行檔位置：{dist_exe} (大小: {dist_exe.stat().st_size / 1024 / 1024:.2f} MB)")
    else:
        print("\n打包失敗，未找到生成的 EXE。")

if __name__ == '__main__':
    build()
