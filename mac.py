"""The functions of macOS, with the same names as in win.py. Only for a Mac.
No terminal ever: the small programs of macOS are started directly with a list, and only with fixed words, numbers and real paths that begin with "/".
Nothing here writes over an existing file: rename() and copy_file() let macOS itself refuse it."""
import sys
if sys.platform != "darwin":
    sys.exit("This part is only for macOS.")
import ctypes, errno, hashlib, json, os, plistlib, re, shutil, subprocess, time, uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
libc = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
APP_FOLDERS = ("/Applications", "/System/Applications", str(Path.home() / "Applications"))
FINDER = "/System/Library/CoreServices/Finder.app"


def tool(*args, seconds=20):
    """The text that a small program of macOS prints. args[0] is its full path"""
    r = subprocess.run(list(args), capture_output=True, timeout=seconds, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise OSError(r.returncode, "macOS said no")
    return r.stdout.decode("utf-8", "replace")


class Before:
    """The app in front of the user. Comes with the stage "click and type", nothing uses it before"""

    def note(self):
        pass

    def window(self):
        return None


# ---- files: never write over anything ----
def _raise(path):
    e = ctypes.get_errno()
    raise OSError(e, os.strerror(e), str(path))


def rename(old, new):
    """Fails if the new name is taken, also if another program makes it in the same moment. os.rename of a Mac would write over it"""
    old, new = str(old), str(new)
    if os.path.lexists(new) and os.path.samefile(old, new) and os.path.dirname(old) == os.path.dirname(new) and old != new:
        return os.rename(old, new)                           # only other capital letters: the same file
    if libc.renamex_np(os.fsencode(old), os.fsencode(new), ctypes.c_uint(4)):          # RENAME_EXCL
        _raise(new)


move_file = rename


def _copy_new(old, new, follow_symlinks=True):
    """All of a file, also the mark "from the internet", so macOS still warns about it"""
    if libc.copyfile(os.fsencode(str(old)), os.fsencode(str(new)), None, ctypes.c_uint(15 | 1 << 17 | 1 << 18 | 1 << 19)):          # ALL, EXCL, NOFOLLOW
        _raise(new)
    return str(new)


def copy_file(old, new):
    """Fails if the new name is taken. Half a copy never gets the name"""
    half = Path(new).with_name(f"Veronica copies {uuid.uuid4().hex}")
    try:
        _copy_new(old, half)
        rename(half, new)
    except OSError:
        half.unlink(missing_ok=True)                         # only what was made here just now
        raise


def copy_tree(old, new):
    return shutil.copytree(old, new, symlinks=True, copy_function=_copy_new)


def recycle(path):
    """Into the Trash. Returns the new place. Never deletes for good: what can't go there stays"""
    from Foundation import NSFileManager, NSURL
    good, place, error = NSFileManager.defaultManager().trashItemAtURL_resultingItemURL_error_(NSURL.fileURLWithPath_(str(path)), None, None)
    if not good:
        raise OSError(errno.EPERM, "macOS did not move it to the Trash")
    return Path(str(place.path())) if place else None


def is_trash(folder):
    """Is this the Trash of this user?"""
    folder = Path(folder)
    return folder == Path(os.path.realpath(Path.home())) / ".Trash" or len(folder.parts) == 5 and folder.parts[1] == "Volumes" and folder.parts[3:] == (".Trashes", str(os.getuid()))


def reveal(path):
    try:
        tool("/usr/bin/open", "-R", _full(path))
        return True
    except (OSError, subprocess.TimeoutExpired):
        return False


def _full(path):
    path = str(path)
    if not path.startswith("/"):                             # else "open" could take it as an option or a web address
        raise OSError(errno.EINVAL, "not a full path")
    return path


# ---- apps ----
def _bundles():
    for top in APP_FOLDERS:
        for at in (Path(top), *(Path(top, x) for x in ("Utilities",))):
            try:
                inner = sorted(at.iterdir())
            except OSError:
                continue
            for f in inner:
                if f.suffix.lower() == ".app" and not f.name.startswith("."):
                    yield f
                elif f.is_dir() and not f.is_symlink() and f.name != "Utilities" and at == Path(top):        # "Microsoft Office/Word.app"
                    try:
                        yield from sorted(x for x in f.iterdir() if x.suffix.lower() == ".app")
                    except OSError:
                        pass
    yield Path(FINDER)


def installed():
    """A short text that changes when an app is installed or removed"""
    return hashlib.sha1("\n".join(sorted(map(str, _bundles()))).encode("utf-8", "replace")).hexdigest()


def list_apps():
    out = []
    for f in _bundles():
        try:
            about = plistlib.loads((f / "Contents/Info.plist").read_bytes())
        except (OSError, ValueError, plistlib.InvalidFileException):
            continue                                         # an app for the iPhone, or a broken one
        if isinstance(about.get("CFBundleIdentifier"), str) and about["CFBundleIdentifier"]:
            out.append({"name": f.stem, "id": about["CFBundleIdentifier"], "target": str(f)})
    return out


def _app_of(pid):
    from AppKit import NSRunningApplication
    return NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)


def running():
    """The apps with a place in the Dock: [{"pid", "id", "name"}]. Read from the list of programs, because NSWorkspace only knows news while a window is being drawn"""
    out = []
    for line in tool("/bin/ps", "-axo", "pid=,comm=").splitlines():
        m = re.fullmatch(r"\s*(\d+)\s+(.*\.app/Contents/MacOS/[^/]+)", line)
        app = _app_of(int(m[1])) if m and int(m[1]) != os.getpid() else None
        if app and app.activationPolicy() == 0 and app.bundleIdentifier():
            out.append({"pid": int(m[1]), "id": str(app.bundleIdentifier()), "name": str(app.localizedName() or "")})
    return out


def quit_app(pid):
    """Asks the app to quit, like cmd + Q: it can still ask "Save?". Never by force"""
    app = _app_of(pid)
    return bool(app and app.terminate())


def alive(pid):
    try:
        os.kill(pid, 0)                                      # 0 = only look
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def own_programs():
    """The process ids of the engine and of everything that started it"""
    parent = {int(a): int(b) for a, b in (line.split() for line in tool("/bin/ps", "-axo", "pid=,ppid=").splitlines())}
    out, pid = set(), os.getpid()
    while pid > 1 and pid in parent and pid not in out:
        out.add(pid)
        pid = parent[pid]
    return out


def open_app(bundle, file=None):
    """True = it did not work"""
    try:
        tool("/usr/bin/open", "-a", _full(bundle), *([_full(file)] if file else []))
        return False
    except (OSError, subprocess.TimeoutExpired):
        return True


def opener(what):
    """"https" -> the id of the default browser. A path -> the app that opens exactly this file, None = no app"""
    from AppKit import NSBundle, NSWorkspace
    from Foundation import NSURL
    url = NSURL.URLWithString_("https://example.com") if what == "https" else NSURL.fileURLWithPath_(_full(what))
    app = NSWorkspace.sharedWorkspace().URLForApplicationToOpenURL_(url)
    if not app:
        return None
    if what != "https":
        return str(app.path())
    bundle = NSBundle.bundleWithURL_(app)
    return bundle and str(bundle.bundleIdentifier() or "")


def bundle_id(app):
    try:
        return str(plistlib.loads((Path(app) / "Contents/Info.plist").read_bytes())["CFBundleIdentifier"])
    except (OSError, ValueError, KeyError, plistlib.InvalidFileException):
        return ""


# ---- sound, screen, information: only fixed texts and whole numbers ----
def _script(text):
    return tool("/usr/bin/osascript", "-e", text).strip()


def get_volume():
    """(0.0 to 1.0, is it muted)"""
    level, muted = _script("output volume of (get volume settings)"), _script("output muted of (get volume settings)")
    if not level.isdigit() or muted not in ("true", "false"):              # "missing value": this sound output has no volume
        raise OSError("no volume")
    return int(level) / 100, muted == "true"


def set_volume(level, mute):
    _script(f"set volume output volume {max(0, min(100, round(level * 100))):d}")
    _script(f"set volume output muted {'true' if mute else 'false'}")


def may_picture():
    """Has the user allowed "Screen Recording"?"""
    from Quartz import CGPreflightScreenCaptureAccess
    return bool(CGPreflightScreenCaptureAccess())


def ask_picture():
    """macOS shows its own question for this permission, only once"""
    from Quartz import CGRequestScreenCaptureAccess
    return bool(CGRequestScreenCaptureAccess())


def picture(path):
    tool("/usr/sbin/screencapture", "-x", "-t", "png", _full(path))
    if not Path(path).exists():
        raise OSError("no picture")


def read_battery(text):
    """The answer of pmset -> {"level", "charging", "plug"}"""
    m = re.search(r"InternalBattery[^\t\n]*\t(\d+)%;\s*([^;\n]+)", text)
    return {"level": int(m[1]) if m else None, "charging": bool(m) and m[2].strip() in ("charging", "finishing charge"), "plug": "'AC Power'" in text}


def battery():
    return read_battery(tool("/usr/bin/pmset", "-g", "batt"))


def cpu_use():
    found = re.findall(r"CPU usage:.*?([\d.]+)% idle", tool("/usr/bin/top", "-l", "2", "-n", "0", "-s", "1"))
    if len(found) < 2:                                       # the first number is since the start of the Mac
        raise OSError("no number")
    return max(0, min(100, round(100 - float(found[-1]))))


def memory():
    """(bytes, how much is in use in %, bytes)"""
    total = int(tool("/usr/sbin/sysctl", "-n", "hw.memsize"))
    m = re.search(r"free percentage:\s*(\d+)%", tool("/usr/bin/memory_pressure", "-Q"))
    if not m:
        raise OSError("no number")
    return total, 100 - int(m[1]), total


def about(what):
    if what == "processor":
        return tool("/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string").strip()
    return f"macOS {tool('/usr/bin/sw_vers', '-productVersion').strip()}, build {tool('/usr/bin/sw_vers', '-buildVersion').strip()}"


def zones():
    """The names of cities that Windows knows, saved in zones.json: a Mac has no such list"""
    return [tuple(x) for x in json.loads((HERE / "zones.json").read_text(encoding="utf-8"))]


def local_zone():
    where = os.path.realpath("/etc/localtime")
    if "zoneinfo" not in where:
        raise OSError("macOS does not tell the time zone")
    return re.sub(r"^.*?/zoneinfo[^/]*/", "", where)
