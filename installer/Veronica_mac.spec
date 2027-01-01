# PyInstaller on a Mac: Veronica.app. Use make_mac.py
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files

HERE = Path(SPECPATH).parent
sys.path.insert(0, str(HERE))
from log import COUNT, NUMBER

files = [(str(HERE / f), ".") for f in ("tools.json", "check.svg", "veronica.ico", "zones.json")]
a = Analysis([str(HERE / "window.py")], pathex=[str(HERE)], datas=files + collect_data_files("viper_nlu") + collect_data_files("tzdata"),
             hiddenimports=["mac_tools", "mac_rings", "mac_ui", "mac_files", "mac_switches", "windows_tools", "runner", "file_index", "try_folder", "pretend", "tzdata"],
             excludes=["old_window", "tkinter", "sympy", "mpmath", "huggingface_hub", "hf_xet", "httpx", "httpcore2", "anyio", "PIL", "pytest", "setuptools", "pip", "unittest", "pydoc", "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick"])
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="Veronica", console=False, upx=False)
all_files = COLLECT(exe, a.binaries, a.datas, name="Veronica", upx=False)
why = "Veronica needs this for the commands that you type, for example "
BUNDLE(all_files, name="Veronica.app", icon=str(HERE / "build/veronica.icns"), bundle_identifier="io.github.hetavin.veronica", version=NUMBER, info_plist={
    "CFBundleVersion": str(COUNT), "LSUIElement": True, "CFBundleAllowMixedLocalizations": True, "LSMinimumSystemVersion": "12.0", "NSHighResolutionCapable": True,
    "NSAppleEventsUsageDescription": why + '"pause the music" or "restart the Mac".',
    "NSDesktopFolderUsageDescription": why + '"open the budget file".', "NSDocumentsFolderUsageDescription": why + '"open the budget file".', "NSDownloadsFolderUsageDescription": why + '"open the budget file".',
    "NSRemovableVolumesUsageDescription": why + '"open the budget file".'})
