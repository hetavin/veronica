"""Only on a Mac: makes build/out/Veronica-<version>-build<number>-<processor>.dmg and its SHA256, and tries the finished app. Nothing is uploaded.
It has no paid signature of Apple: macOS warns at the first start, and the user must allow the app in System Settings, Privacy & Security.
python make_mac.py        needs: pip install -r requirements_mac.txt pyinstaller==6.22.3"""
import hashlib, os, platform, plistlib, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from log import BUILD as COUNT, NUMBER
from home import HERE

BUILD = HERE / "build"
APP = BUILD / "dist/Veronica.app"
run = lambda *a, **k: subprocess.run([str(x) for x in a], check=True, **k)


def icon():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    folder = BUILD / "veronica.iconset"
    folder.mkdir(parents=True, exist_ok=True)
    flower = QSvgRenderer(str(HERE / "veronica.svg"))
    for size in (16, 32, 128, 256, 512):
        for scale in (1, 2):
            n = size * scale
            x = QImage(n, n, QImage.Format.Format_ARGB32)
            x.fill(0)
            p = QPainter(x)
            flower.render(p, QRectF(n * .06, n * .06, n * .88, n * .88))
            p.end()
            x.save(str(folder / f"icon_{size}x{size}{'@2x' if scale == 2 else ''}.png"))
    run("/usr/bin/iconutil", "-c", "icns", folder, "-o", BUILD / "veronica.icns")


def children(pid):
    rows = [x.split(None, 2) for x in subprocess.run(["/bin/ps", "-axo", "pid=,ppid=,command="], capture_output=True, text=True).stdout.splitlines()]
    return [r[2] for r in rows if r[1] == str(pid)]


def try_app(app):
    """Starts the finished app with a throwaway folder and looks if it stays alive, with the helper of the file index"""
    folder = Path(tempfile.mkdtemp(prefix="veronica_app_"))
    out = open(folder / "said.txt", "w+")
    p = subprocess.Popen([str(app / "Contents/MacOS/Veronica"), "--hidden", "--folder", str(folder)], stdout=out, stderr=out, stdin=subprocess.DEVNULL)
    try:
        end = time.monotonic() + 40
        while p.poll() is None and not any("--file_index" in c for c in children(p.pid)) and time.monotonic() < end:
            time.sleep(0.5)
        helper = any("--file_index" in c for c in children(p.pid))
        time.sleep(5)
        alive = p.poll() is None
    finally:
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
        out.seek(0)
        said = out.read()
        out.close()
        log = folder / "log.txt"
        said += log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
        print("   the app wrote:", sorted(x.name for x in folder.iterdir()), said[-1500:])
        shutil.rmtree(folder, ignore_errors=True)
    return alive and helper and "Traceback" not in said


def main():
    start = time.time()
    icon()
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN", "--distpath", BUILD / "dist", "--workpath", BUILD / "work", HERE / "installer/Veronica_mac.spec", cwd=HERE)
    run("/usr/bin/codesign", "--verify", "--deep", "--strict", APP)
    info = plistlib.loads((APP / "Contents/Info.plist").read_bytes())
    assert info["CFBundleShortVersionString"] == NUMBER and info["CFBundleVersion"] == str(COUNT), info
    print(f"app: {sum(f.stat().st_size for f in APP.rglob('*') if f.is_file() and not f.is_symlink()) / 1e6:.0f} MB, {time.time() - start:.0f} s")
    dmg = BUILD / f"out/Veronica-{NUMBER}-build{COUNT}-{platform.machine()}.dmg"
    dmg.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        run("/usr/bin/ditto", APP, Path(t, "Veronica.app"))
        os.symlink("/Applications", Path(t, "Applications"))
        run("/usr/bin/hdiutil", "create", "-quiet", "-ov", "-volname", "Veronica", "-srcfolder", t, "-format", "UDZO", dmg)
    # the app out of the finished dmg, as a user gets it
    with tempfile.TemporaryDirectory() as t:
        run("/usr/bin/hdiutil", "attach", "-quiet", "-nobrowse", "-readonly", "-mountpoint", t, dmg)
        try:
            good = try_app(Path(t, "Veronica.app"))
        finally:
            run("/usr/bin/hdiutil", "detach", "-quiet", "-force", t)
    number = hashlib.sha256(dmg.read_bytes()).hexdigest()
    dmg.with_suffix(".sha256").write_text(f"{number}  {dmg.name}\n", encoding="ascii")
    print(f"   {dmg.name}: {dmg.stat().st_size / 1e6:.0f} MB, {time.time() - start:.0f} s, SHA256 {number}")
    print("mac app: 1 checks, 1 passed" if good else "   WRONG: the finished app does not stay open")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
