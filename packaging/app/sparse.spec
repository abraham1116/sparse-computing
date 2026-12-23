# PyInstaller recipe for the downloadable app. Run from the repository root:  pyinstaller --noconfirm packaging/app/sparse.spec
# The package's own .py files are shipped as plain files next to the program (include_py_files): numba compiles kernels
# from their source text, and a frozen archive has no source text ("could not get source code").
import os
from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

datas = collect_data_files("sparse_computing", include_py_files=True)
binaries, hidden = [], collect_submodules("sparse_computing")
for pkg in ("numba", "llvmlite"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hidden += h

a = Analysis([os.path.join(SPECPATH, "launcher.py")], binaries=binaries, datas=datas, hiddenimports=hidden)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="sparse", console=True)
coll = COLLECT(exe, a.binaries, a.datas, name="sparse")
