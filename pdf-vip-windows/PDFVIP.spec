from PyInstaller.utils.hooks import collect_data_files, collect_submodules
a = Analysis(["lancer.py"], hiddenimports=["app", "travail", "certificats", "tests_interface", "tests_moteur", "tests_outils", "PySide6.QtTest", "fitz"] + collect_submodules("pyhanko.sign"),
             datas=[("tessdata", "tessdata")] + collect_data_files("pptx") + collect_data_files("docx") + collect_data_files("pyhanko") + collect_data_files("pyhanko_certvalidator"),
             excludes=["pkg_resources", "setuptools", "pandas", "matplotlib", "onnxruntime", "networkx", "tkinter", "PySide6.QtQml", "PySide6.QtQuick"])
a.datas = [d for d in a.datas if "translations" not in d[0] or "_fr" in d[0]]
a.binaries = [b for b in a.binaries if "opencv_videoio" not in b[0]]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="PDF VIP", console=False, icon="logo.ico", version="version.txt")
coll = COLLECT(exe, a.binaries, a.datas, name="PDF VIP")
