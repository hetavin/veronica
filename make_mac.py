"""Only on a Mac: makes build/out/Veronica-<version>-build<number>-<processor>.dmg and its SHA256, and tries the finished app. Nothing is uploaded.
It has no paid signature of Apple: macOS warns at the first start, and the user must allow the app in the settings of macOS.
python make_mac.py        needs the Python of .github/mac_env.sh. It makes the app for the processor of this Mac: Intel and Apple are two files"""
import hashlib, os, platform, plistlib, shutil, struct, subprocess, sys, tempfile, time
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


def needs(file):
    """[(processor, oldest macOS)] of one program file, read from the file itself"""
    b = file.read_bytes()
    if b[:4] == b"\xca\xfe\xba\xbe":
        parts = [struct.unpack(">5I", b[8 + 20 * i:28 + 20 * i]) for i in range(struct.unpack(">I", b[4:8])[0])]
        blocks = [b[p[2]:p[2] + p[3]] for p in parts]
    else:
        blocks = [b] if b[:4] == b"\xcf\xfa\xed\xfe" else []
    out = []
    for b in blocks:
        at, oldest = 32, None
        for _ in range(struct.unpack("<I", b[16:20])[0]):
            kind, size = struct.unpack("<II", b[at:at + 8])
            if kind in (0x24, 0x32):                         # the two ways in which a file tells it
                v = struct.unpack("<I", b[at + 8:at + 12] if kind == 0x24 else b[at + 12:at + 16])[0]
                oldest = (v >> 16, v >> 8 & 255)
            at += size
        out.append(("arm64" if struct.unpack("<I", b[4:8])[0] & 255 == 12 else "x86_64", oldest))
    return out


def too_new(app, most=(12, 0)):
    """Files in the app that macOS 12 or this processor could not load"""
    bad, n, newest = [], 0, (0, 0)
    for f in app.rglob("*"):
        if f.is_file() and not f.is_symlink():
            found = dict(needs(f))
            if found:
                n += 1
                mine = found.get(platform.machine())
                newest = max(newest, mine or (0, 0))
                if mine is None or mine > most:
                    bad.append((str(f.relative_to(app)), found))
    print(f"   {n} program files, the newest needs macOS {newest[0]}.{newest[1]}")
    return bad if n else ["no program files found"]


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
        model, end = False, time.monotonic() + 40            # is the command model loaded?
        while p.poll() is None and not model and time.monotonic() < end:
            time.sleep(1)
            model = "onnxruntime" in subprocess.run(["/usr/sbin/lsof", "-p", str(p.pid)], capture_output=True, text=True).stdout
        time.sleep(5)
        alive = p.poll() is None
        print("   stays open:", alive, " helper:", helper, " model:", model)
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
    return alive and helper and model and "Traceback" not in said


def main():
    start = time.time()
    icon()
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN", "--distpath", BUILD / "dist", "--workpath", BUILD / "work", HERE / "installer/Veronica_mac.spec", cwd=HERE)
    run("/usr/bin/codesign", "--verify", "--deep", "--strict", APP)
    info = plistlib.loads((APP / "Contents/Info.plist").read_bytes())
    assert info["CFBundleShortVersionString"] == NUMBER and info["CFBundleVersion"] == str(COUNT), info
    print(f"app: {sum(f.stat().st_size for f in APP.rglob('*') if f.is_file() and not f.is_symlink()) / 1e6:.0f} MB, {time.time() - start:.0f} s")
    bad = too_new(APP)
    for x in bad:
        print("   WRONG: too new or for another processor:", x)
    dmg = BUILD / f"out/Veronica-{NUMBER}-build{COUNT}-{platform.machine()}.dmg"
    dmg.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        run("/usr/bin/ditto", APP, Path(t, "Veronica.app"))
        os.symlink("/Applications", Path(t, "Applications"))
        for i in range(5):                                   # "Resource busy": macOS still looks at the new files
            r = subprocess.run(["/usr/bin/hdiutil", "create", "-ov", "-volname", "Veronica", "-srcfolder", t, "-format", "UDZO", str(dmg)], capture_output=True, text=True)
            if r.returncode == 0:
                break
            print("   hdiutil, try", i + 1, r.stderr.strip()[-300:], flush=True)
            time.sleep(5)
        r.check_returncode()
        run("/usr/bin/hdiutil", "verify", "-quiet", dmg)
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
    print(f"mac app: 2 checks, {bool(good) + (not bad)} passed")
    return 0 if good and not bad else 1


if __name__ == "__main__":
    sys.exit(main())
