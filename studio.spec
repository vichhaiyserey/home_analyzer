# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller specification for Home File Analyzer Studio.
Supports both Windows (.exe / installer bundle) and macOS (.app / DMG bundle).
"""

import os
import sys

block_cipher = None
base_dir = os.path.abspath(SPECPATH)

datas = [
    (os.path.join(base_dir, 'templates'), 'templates'),
    (os.path.join(base_dir, 'static'), 'static'),
    (os.path.join(base_dir, 'assets'), 'assets'),
]

hiddenimports = [
    'jinja2',
    'werkzeug',
    'flask',
    'tkinter',
    'tkinter.filedialog',
]

icon_file = None
if sys.platform == 'win32':
    ico = os.path.join(base_dir, 'assets', 'icon.ico')
    if os.path.exists(ico):
        icon_file = ico
elif sys.platform == 'darwin':
    icns = os.path.join(base_dir, 'assets', 'icon.icns')
    if os.path.exists(icns):
        icon_file = icns

a = Analysis(
    ['studio.py'],
    pathex=[base_dir],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pytest', 'unittest'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

app_name = 'Home File Analyzer Studio'

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=app_name,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,  # Windowed: opens browser automatically without console window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon_file,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name=app_name,
)

# macOS Application Bundle (.app)
if sys.platform == 'darwin':
    app = BUNDLE(
        coll,
        name=f'{app_name}.app',
        icon=icon_file,
        bundle_identifier='com.homeanalyzer.studio',
        info_plist={
            'CFBundleName': app_name,
            'CFBundleDisplayName': app_name,
            'CFBundleIdentifier': 'com.homeanalyzer.studio',
            'CFBundleVersion': '1.0.0',
            'CFBundleShortVersionString': '1.0.0',
            'NSHighResolutionCapable': 'True',
            'LSUIElement': '0',
            'NSHumanReadableCopyright': 'Copyright (c) 2026 Home File Analyzer',
        },
    )
