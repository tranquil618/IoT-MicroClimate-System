# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build spec for Module C (Data Processor executable).

Usage (from inside processor/):
    pyinstaller build.spec
"""

from pathlib import Path

block_cipher = None
PROCESSOR_DIR = Path(SPECPATH)
ROOT_DIR = PROCESSOR_DIR.parent

a = Analysis(
    [str(PROCESSOR_DIR / "main.py")],
    pathex=[str(PROCESSOR_DIR), str(ROOT_DIR)],
    binaries=[],
    datas=[
        (str(ROOT_DIR / "shared" / "zones.json"), "shared"),
        (str(ROOT_DIR / "shared" / "sample_data" / "zones"), "shared/sample_data/zones"),
    ],
    hiddenimports=[
        "uvicorn.logging",
        "uvicorn.loops",
        "uvicorn.loops.auto",
        "uvicorn.protocols",
        "uvicorn.protocols.http",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan",
        "uvicorn.lifespan.on",
        "sklearn.ensemble._forest",
        "sklearn.tree._utils",
        "statsmodels.tsa.holtwinters",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="microclimate-processor",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="microclimate-processor",
)
