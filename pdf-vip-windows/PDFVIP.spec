a = Analysis(["app.py"], hiddenimports=["tests_interface", "tests_moteur", "PySide6.QtTest"],
             excludes=["pkg_resources", "setuptools", "pandas", "matplotlib", "fontTools", "numpy", "onnxruntime", "networkx", "PIL", "tkinter", "pymupdf.layout", "pymupdf4llm", "PySide6.QtQml", "PySide6.QtQuick"])
a.datas = [d for d in a.datas if "translations" not in d[0] or "_fr" in d[0]]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="PDF VIP", console=False, icon="logo.ico", version="version.txt")
coll = COLLECT(exe, a.binaries, a.datas, name="PDF VIP")
