"""Makes the installer: build/out/Veronica-Setup-<version>-build<number>.exe and its SHA256. Nothing is uploaded.
python make_installer.py            needs: pip install -r requirements_build.txt, and Inno Setup in build/inno
python make_installer.py --test     also build/test/MindSyncTest.exe: test_installed.py as a program
python make_installer.py --pack     only the installer, from the program folder that is there
python make_installer.py --program  only the program folder build/dist/MindSync"""
import hashlib, shutil, subprocess, sys, time
from log import BUILD as COUNT, NUMBER, VERSION
from home import HERE

BUILD = HERE / "build"


def main():
    start = time.time()
    BUILD.mkdir(exist_ok=True)
    four = tuple(map(int, NUMBER.split("."))) + (COUNT,)
    (BUILD / "version.txt").write_text(f"VSVersionInfo(ffi=FixedFileInfo(filevers={four}, prodvers={four}), kids=[StringFileInfo([StringTable('040904B0', [StringStruct('FileDescription', 'Veronica'), StringStruct('ProductName', 'Veronica'), "
                                       f"StringStruct('FileVersion', '{VERSION}'), StringStruct('ProductVersion', '{VERSION}'), StringStruct('OriginalFilename', 'MindSync.exe')])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])])", encoding="utf-8")
    if "--pack" in sys.argv:                                 # only the installer, from the program that is there
        return pack(start)
    shutil.rmtree(BUILD / "dist", ignore_errors=True)
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN", "--distpath", str(BUILD / "dist"), "--workpath", str(BUILD / "work"), str(HERE / "installer/MindSync.spec")], check=True, cwd=HERE)
    folder = BUILD / "dist/MindSync"
    size = lambda p: sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) / 1e6
    print(f"program: {size(folder):.0f} MB, {sum(f.is_file() for f in folder.rglob('*'))} files, {time.time() - start:.0f} s")
    if "--test" in sys.argv:                                 # test_installed.py as a program, for a PC without Python
        subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--log-level", "WARN", "--onefile", "--console", "--name", "MindSyncTest", "--exclude-module", "PySide6", "--exclude-module", "numpy", "--exclude-module", "tkinter",
                        "--distpath", str(BUILD / "test"), "--workpath", str(BUILD / "work"), "--specpath", str(BUILD), "--paths", str(HERE), str(HERE / "test_installed.py")], check=True, cwd=HERE)
    if "--program" in sys.argv:
        return
    pack(start)


def pack(start):
    for i in range(3):                                       # the virus scanner may hold the new file for a moment
        if subprocess.run([str(BUILD / "inno/ISCC.exe"), "/Qp", f"/DVersion={NUMBER}", f"/DBuild={COUNT}", str(HERE / "installer/MindSync.iss")], check=i == 2).returncode == 0:
            break
        time.sleep(5)
    setup = BUILD / f"out/Veronica-Setup-{NUMBER}-build{COUNT}.exe"
    number = hashlib.sha256(setup.read_bytes()).hexdigest()
    setup.with_suffix(".sha256").write_text(f"{number}  {setup.name}\n", encoding="ascii")
    print(f"installer: {setup.stat().st_size / 1e6:.0f} MB, {time.time() - start:.0f} s\nSHA256 {number}")


if __name__ == "__main__":
    main()
