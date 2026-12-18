# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

publisher_dir = Path(SPECPATH).resolve()
root_dir = publisher_dir.parent
shared_dir = root_dir / "shared"

a = Analysis(
    [str(publisher_dir / "main.py")],
    pathex=[str(root_dir)],
    datas=[
        (str(shared_dir / "zones.json"), "shared"),
        (str(shared_dir / "sample_data" / "zones"), "shared/sample_data/zones"),
    ],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    name="MicroClimatePublisher",
    console=False,
)
