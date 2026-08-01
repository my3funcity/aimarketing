# PyInstaller spec for AI Marketing OS desktop app.
# Build with:  pyinstaller desktop_app.spec
#
# Run this ON the target OS — a Windows .exe must be built on Windows, a
# macOS .app must be built on macOS, a Linux binary on Linux. PyInstaller
# does not cross-compile.

# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_submodules

hiddenimports = (
    collect_submodules("flask_admin")
    + collect_submodules("sqlalchemy")
    + collect_submodules("apscheduler")
    + [
        "email_validator",
    ]
)

a = Analysis(
    ["desktop_app.py"],
    pathex=[],
    binaries=[],
    datas=[
        ("templates", "templates"),
        ("static", "static"),
    ],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="AI Marketing OS",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,       # no terminal window — pywebview provides the UI
    windowed=True,
    icon=None,            # put an .ico (Windows) / .icns (Mac) path here if you have one
)
