# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['C:/Users/User/Documents/FeiBo 工作区/Zhuyu Wu-10ed37/DesktopPet/main.py'],
    pathex=[],
    binaries=[],
    datas=[('C:/Users/User/Documents/FeiBo 工作区/Zhuyu Wu-10ed37/DesktopPet/config.json', '.'), ('C:/Users/User/Documents/FeiBo 工作区/Zhuyu Wu-10ed37/DesktopPet/assets', 'assets'), ('C:/Users/User/Documents/FeiBo 工作区/Zhuyu Wu-10ed37/DesktopPet/engine', 'engine'), ('C:/Users/User/Documents/FeiBo 工作区/Zhuyu Wu-10ed37/DesktopPet/spine_engine', 'spine_engine')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='GOLDIE_Pet',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
