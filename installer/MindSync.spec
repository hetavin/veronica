# PyInstaller: one folder with MindSync.exe. Use make_installer.py
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files

HERE = Path(SPECPATH).parent
files = [(str(HERE / f), ".") for f in ("tools.json", "check.svg", "veronica.ico")]
a = Analysis([str(HERE / "window.py")], pathex=[str(HERE)], datas=files + collect_data_files("viper_nlu") + collect_data_files("tzdata"),
             hiddenimports=["windows_tools", "runner", "file_index", "try_folder", "pretend", "tzdata"],
             excludes=["old_window", "tkinter", "sympy", "mpmath", "huggingface_hub", "hf_xet", "httpx", "httpx2", "httpcore2", "anyio", "PIL", "pytest", "setuptools", "pip", "unittest", "pydoc", "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick"])
# Qt parts that MindSync never uses
NOT = ("opengl32sw", "Qt6Network", "Qt6Qml", "Qt6Quick", "Qt6Pdf", "Qt6OpenGL", "Qt6VirtualKeyboard", "translations", "qtvirtualkeyboard", "tls", "networkinformation")
a.binaries = [x for x in a.binaries if not ("PySide6" in x[0] and any(n in x[0] for n in NOT))]
a.datas = [x for x in a.datas if not ("PySide6" in x[0] and any(n in x[0] for n in NOT))]
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="MindSync", console=False, icon=str(HERE / "veronica.ico"), version=str(HERE / "build/version.txt"), upx=False)
COLLECT(exe, a.binaries, a.datas, name="MindSync", upx=False)
