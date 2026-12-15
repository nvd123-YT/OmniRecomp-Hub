# -*- mode: python ; coding: utf-8 -*-

# Dynamically executed toolkit scripts are not visible to PyInstaller's import graph.
# Explicitly collect each third-party toolkit dependency, including extension modules
# and package data/native libraries (not just Python bytecode).
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

package_manifest = Path("packaging/pyinstaller-collect.txt")
toolkit_packages = tuple(
    line.strip()
    for line in package_manifest.read_text(encoding="utf-8").splitlines()
    if line.strip() and not line.lstrip().startswith("#")
)
if not toolkit_packages:
    raise RuntimeError(f"No third-party modules listed in {package_manifest}")
toolkit_datas = []
toolkit_binaries = []
toolkit_hiddenimports = ["_tkinter", "tkinter.ttk", "Crypto.Cipher.AES", "Crypto.Util.Counter"]

for package in toolkit_packages:
    package_datas, package_binaries, package_hiddenimports = collect_all(package)
    toolkit_datas += package_datas
    toolkit_binaries += package_binaries
    toolkit_hiddenimports += package_hiddenimports

# Build an onedir runtime. The macOS app wrapper stores this complete directory
# inside Contents/Resources, keeping Python, Tcl/Tk, and all toolkits together.

a = Analysis(
    ['omni_recomp.py'],
    pathex=[],
    binaries=toolkit_binaries,
    datas=[
        ('toolkits', 'toolkits'),
        ('emit_user_bundle.py', '.'),
        ('build_environment.py', '.'),
    ] + toolkit_datas,
    hiddenimports=toolkit_hiddenimports,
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
    [],
    exclude_binaries=True,
    name='OmniRecompRuntime',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='OmniRecompRuntime',
)
