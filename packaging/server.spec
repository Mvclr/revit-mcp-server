# -*- mode: python ; coding: utf-8 -*-

from importlib.util import find_spec

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules


datas = []
binaries = []
hiddenimports = [
    "mcp.server.fastmcp",
    "mcp.server.stdio",
    "uvicorn",
    "starlette",
    "anyio",
    "httpx",
    "pydantic",
]

for package_name in ("mcp", "fastmcp"):
    if find_spec(package_name):
        package_datas, package_binaries, package_hidden = collect_all(package_name)
        datas += package_datas
        binaries += package_binaries
        hiddenimports += package_hidden

hiddenimports += collect_submodules("starlette")
datas += collect_data_files("certifi")

a = Analysis(
    ["../main.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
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
    name="revit-mcp-server",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
