# PyInstaller recipe for the downloadable app. Run from the repository root:  pyinstaller --noconfirm packaging/app/sparse.spec
# The package's own .py files are shipped as plain files next to the program (include_py_files): numba compiles kernels
# from their source text, and a frozen archive has no source text ("could not get source code").
import os
import sys
from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

datas = collect_data_files("sparse_computing", include_py_files=True)
binaries, hidden = [], collect_submodules("sparse_computing")
for pkg in ("numba", "llvmlite"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hidden += h

ICON = os.path.join(SPECPATH, "icon.icns" if sys.platform == "darwin" else "icon.ico")   # icon.ico is made from icon.png by the workflow
VERSION = open(os.path.join(SPECPATH, "..", "..", "sparse_computing", "__init__.py")).read().split('__version__ = "')[1].split('"')[0]

a = Analysis([os.path.join(SPECPATH, "launcher.py")], binaries=binaries, datas=datas, hiddenimports=hidden)
pyz = PYZ(a.pure)
# On macOS the app is windowed (a double-click must not open a Terminal); on Windows it keeps a console so `sparse mcp` can talk over stdio
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="sparse", console=(sys.platform != "darwin"), icon=ICON if os.path.exists(ICON) else None)
coll = COLLECT(exe, a.binaries, a.datas, name="sparse")
if sys.platform == "darwin":
    app = BUNDLE(coll, name="Sparse Computing.app", icon=ICON, bundle_identifier="dev.sparse-computing.app",
                 info_plist={"CFBundleName": "Sparse Computing", "CFBundleDisplayName": "Sparse Computing", "CFBundleShortVersionString": VERSION,
                             "CFBundleVersion": VERSION, "NSHighResolutionCapable": True, "LSMinimumSystemVersion": "10.15"})
