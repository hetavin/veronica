"""The functions of macOS, with the same names as in win.py. Only for a Mac.
No terminal ever: the small programs of macOS are started directly with a list, and only with fixed words, numbers and real paths that begin with "/".
Nothing here writes over an existing file: rename() and copy_file() let macOS itself refuse it."""
import sys
if sys.platform != "darwin":
    sys.exit("This part is only for macOS.")
import functools, ctypes, errno, hashlib, json, os, plistlib, re, shutil, stat, subprocess, threading, time, uuid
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


def in_main(fn, seconds=3):
    """Some functions of macOS are only allowed in the main thread. None: it did not answer in time"""
    if threading.current_thread() is threading.main_thread():
        return fn()
    from Foundation import NSOperationQueue
    box, over = [], threading.Event()

    def work():
        try:
            box.append(fn())
        finally:
            over.set()
    NSOperationQueue.mainQueue().addOperationWithBlock_(work)
    over.wait(seconds)
    return box[0] if box else None


# ---- the app in front, and the window of Veronica ----
class Before:
    """The app that the user worked with before the Veronica window. Call note() often. As front= of the Runner it gives this app, never Veronica itself"""
    PASS = ()

    def __init__(self):
        self.pid = None

    def note(self):
        """Returns True if a window of this program is in front"""
        pid = front_pid()
        if pid == os.getpid():
            return True
        if pid:
            self.pid = pid
        return False

    def window(self):
        """The front window of this app, or None: it was closed, has no window, or macOS does not allow to look"""
        import mac_ui
        pid = self.app()
        return mac_ui.front_window(pid) if pid and mac_ui.allowed() else None

    def app(self):
        """In the thread of the tools the exact way, see mac_ui.front_pid(). The window itself must not ask macOS about itself: it would wait for its own answer"""
        import mac_ui
        self.note()
        if threading.current_thread() is not threading.main_thread() and mac_ui.allowed():
            pid = mac_ui.front_pid()
            if pid and pid != os.getpid():
                self.pid = pid
        return self.pid if self.pid and alive(self.pid) else None

    def __call__(self):
        import mac_safety
        pid = self.app()
        return mac_safety.front_app(pid) if pid else None


class Hand:
    """On Windows it helps to take the keyboard back after a command. On a Mac Veronica never takes it back from another app, so this does nothing"""

    def __init__(self):
        self.active, self.mouse, self.keys = threading.Event(), -99.0, -99.0

    def on(self, hwnd):
        pass

    def off(self):
        pass

    def left(self):
        return True


class TabKeys:
    """macOS switches the apps itself: nothing to do"""

    def __init__(self, call):
        pass

    def on(self):
        pass

    def off(self):
        pass


class Behind:
    """What is behind the window. A Mac would need the right to record the screen for it, so there is no such picture: the box has its plain look"""

    def __init__(self, number):
        pass

    def take(self):
        return None


def front_pid():
    from AppKit import NSWorkspace
    app = NSWorkspace.sharedWorkspace().frontmostApplication()
    return app.processIdentifier() if app else None


def front():
    """The number of the window of Veronica if it has the keyboard, else minus the process id of the app in front: never the same as a window number"""
    import objc
    from AppKit import NSApplication
    app = NSApplication.sharedApplication()
    window = app.keyWindow() if app.isActive() else None
    if window:
        return objc.pyobjc_id(window.contentView())
    return -(front_pid() or 0)


def kind(hwnd):
    return ""


def tick():
    """The clock of the key messages, in ms: since the Mac was started"""
    from Foundation import NSProcessInfo
    return round(NSProcessInfo.processInfo().systemUptime() * 1000)


def later(a, b):
    return a - b


def key_event(pointer):
    """A message of macOS -> {"time" in ms, "code", "real"} if a key goes down, else None.
    real: only if macOS says that it comes from a keyboard. A key that another program makes has the number of this program in it, or no origin at all: False"""
    import objc
    from Quartz import CGEventGetIntegerValueField, kCGEventSourceStateID, kCGEventSourceUnixProcessID
    e = objc.objc_object(c_void_p=pointer)
    if e.type() != 10:                                       # NSEventTypeKeyDown
        return None
    try:
        raw = e.CGEvent()
        real = raw is not None and CGEventGetIntegerValueField(raw, kCGEventSourceUnixProcessID) == 0 and CGEventGetIntegerValueField(raw, kCGEventSourceStateID) == 1
    except (AttributeError, TypeError, ValueError):          # not knowing means no
        real = False
    return {"time": round(e.timestamp() * 1000), "code": e.keyCode(), "real": bool(real)}


def quiet_program():
    """No picture in the Dock, like the search of macOS: only the icon in the menu bar"""
    from AppKit import NSApplication
    NSApplication.sharedApplication().setActivationPolicy_(1)


def to_front(hwnd):
    """Only for the own window, after the user has asked for it"""
    from AppKit import NSApplication
    NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
    return True


def give_back():
    """The box is closed: the app before gets the keyboard again"""
    from AppKit import NSApplication
    NSApplication.sharedApplication().hide_(None)


def without_keyboard():
    """Before the box comes by itself, for example for an alarm: it becomes visible, but the keyboard stays where it is"""
    from AppKit import NSApplication
    NSApplication.sharedApplication().unhideWithoutActivation()


def flash(hwnd):
    from AppKit import NSApplication
    NSApplication.sharedApplication().requestUserAttention_(10)


def box(text, question=False):
    """A window with a sentence. question: True only after OK"""
    from AppKit import NSAlert, NSApplication
    NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
    x = NSAlert.alloc().init()
    x.setMessageText_("Veronica")
    x.setInformativeText_(text)
    x.addButtonWithTitle_("OK")
    if question:
        x.addButtonWithTitle_("Cancel")
    return x.runModal() == 1000


# ---- only one Veronica for each data folder ----
SHOW = "io.github.hetavin.veronica.show"


def only_one(name, folder):
    """An open file that is locked as long as this program lives, or None if Veronica runs already: then that one shows its window"""
    import fcntl
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    f = open(folder / "running.lock", "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        from Foundation import NSDistributedNotificationCenter
        NSDistributedNotificationCenter.defaultCenter().postNotificationName_object_userInfo_deliverImmediately_(SHOW, name, None, True)
        return None
    return f, name


def is_running(name):
    """Only asked for the old name of Veronica: it never was on a Mac"""
    return False


def name_program(name):
    pass


KEEP = []                                                    # what macOS calls later must stay in the memory


@functools.lru_cache
def hot_key():
    """(the key, its name). With two or more keyboard languages, macOS itself takes ctrl + option + space for the next language. Then it is ctrl + option + V"""
    from Foundation import CFPreferencesCopyAppValue
    try:
        languages = [x for x in CFPreferencesCopyAppValue("AppleEnabledInputSources", "com.apple.HIToolbox") or [] if x.get("InputSourceKind") in ("Keyboard Layout", "Input Mode")]
        own = (CFPreferencesCopyAppValue("AppleSymbolicHotKeys", "com.apple.symbolichotkeys") or {}).get("61") or {}
        taken = len(languages) > 1 and bool(own.get("enabled", True))
    except (AttributeError, TypeError):
        taken = False
    return (9, "V") if taken else (49, "Space")


def listen(event, call, taken, keys=None):
    """Call it in the main thread, it comes back at once. call(): Veronica was started again. keys(): ctrl + option + space, from anywhere. macOS gives only these three keys together, no other key is ever seen"""
    import objc
    from Foundation import NSDistributedNotificationCenter, NSObject
    KEEP.append(event)

    class VeronicaShow(NSObject):
        def show_(self, note):
            call()

        def again_reply_(self, event, reply):
            """The user has opened the app again in the Finder, Launchpad or Spotlight: macOS starts no second one, it only tells it"""
            call()

        def late_(self, _):
            """Only now, because macOS puts in its own answer while the app starts"""
            from Foundation import NSAppleEventManager
            NSAppleEventManager.sharedAppleEventManager().setEventHandler_andSelector_forEventClass_andEventID_(me, objc.selector(me.again_reply_, signature=b"v@:@@"), 0x61657674, 0x72617070)          # "aevt", "rapp"
    me = VeronicaShow.alloc().init()
    NSDistributedNotificationCenter.defaultCenter().addObserver_selector_name_object_suspensionBehavior_(me, objc.selector(me.show_, signature=b"v@:@"), SHOW, event[1], 4)
    KEEP.append(me)
    me.performSelector_withObject_afterDelay_("late:", None, 1.0)
    c = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")

    class Kind(ctypes.Structure):
        _fields_ = [("group", ctypes.c_uint32), ("kind", ctypes.c_uint32)]

    class Id(ctypes.Structure):
        _fields_ = [("sign", ctypes.c_uint32), ("id", ctypes.c_uint32)]
    proc = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)

    def pressed(_, __, ___):
        (keys or call)()
        return 0
    c.GetApplicationEventTarget.restype = ctypes.c_void_p
    c.InstallEventHandler.argtypes = [ctypes.c_void_p, proc, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    c.RegisterEventHotKey.argtypes = [ctypes.c_uint32, ctypes.c_uint32, Id, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]
    fn, target, ref = proc(pressed), c.GetApplicationEventTarget(), ctypes.c_void_p()
    KEEP.extend([fn, ref])
    if c.InstallEventHandler(target, fn, 1, ctypes.byref(Kind(0x6B657962, 5)), None, None) or c.RegisterEventHotKey(hot_key()[0], 0x1000 | 0x800, Id(0x5645524F, 1), target, 0, ctypes.byref(ref)):          # "keyb", a hot key goes down. 49 = space
        taken()


# ---- files: never write over anything ----
def _raise(path):
    e = ctypes.get_errno()
    raise OSError(e, os.strerror(e), str(path))


def rename(old, new):
    """Fails if the new name is taken, also if another program makes it in the same moment. os.rename of a Mac would write over it"""
    old, new = str(old), str(new)
    if os.path.lexists(new) and os.path.samestat(os.lstat(old), os.lstat(new)) and os.path.dirname(old) == os.path.dirname(new) and old != new:
        return os.rename(old, new)                           # only other capital letters: the same file
    if libc.renamex_np(os.fsencode(old), os.fsencode(new), ctypes.c_uint(4)):          # RENAME_EXCL
        if ctypes.get_errno() not in (errno.ENOTSUP, errno.EINVAL):
            _raise(new)
        _rename_simple(old, new)


def _rename_simple(old, new):
    """For a USB stick with exFAT or FAT: an empty thing takes the free name first, which fails if the name is taken. Then only this empty thing is replaced"""
    folder = os.path.isdir(old) and not os.path.islink(old)
    if folder:
        os.mkdir(new)
    else:
        os.close(os.open(new, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    mine = os.lstat(new)
    try:
        now = os.lstat(new)
        if not os.path.samestat(mine, now) or not folder and now.st_size:
            raise OSError(errno.EEXIST, "somebody else uses this name", new)
        os.rename(old, new)
    except OSError:
        now = os.path.lexists(new) and os.lstat(new)
        if now and os.path.samestat(mine, now):              # only the own empty thing goes away again
            if folder:
                os.rmdir(new)                                # never takes a folder with something in it
            elif not now.st_size:
                os.unlink(new)
        raise


move_file = rename


def _copy_new(old, new, follow_symlinks=True):
    """All of a file, also the mark "from the internet", so macOS still warns about it"""
    if libc.copyfile(os.fsencode(str(old)), os.fsencode(str(new)), None, ctypes.c_uint(15 | 1 << 17 | 1 << 18 | 1 << 19)):          # ALL, EXCL, NOFOLLOW
        _raise(new)
    _unlock(new)
    return str(new)


def _unlock(path):
    """The lock of the Finder comes along with a copy. Then the copy could get no name and could not be cleaned up"""
    flags = os.lstat(path).st_flags
    if flags & (stat.UF_IMMUTABLE | stat.UF_APPEND):
        os.chflags(path, flags & ~(stat.UF_IMMUTABLE | stat.UF_APPEND), follow_symlinks=False)


def copy_file(old, new):
    """Fails if the new name is taken. Half a copy never gets the name"""
    half = Path(new).with_name(f"Veronica copies {uuid.uuid4().hex}")
    try:
        _copy_new(old, half)
        rename(half, new)
    except OSError:
        half.unlink(missing_ok=True)                         # only what was made here just now
        raise


def copy_tree(old, new, go=lambda: True):
    """go(): False ends it between two files"""
    from common import Stopped

    def one(a, b, follow_symlinks=True):
        if not go():
            raise Stopped()
        return _copy_new(a, b)
    shutil.copytree(old, new, symlinks=True, copy_function=one)
    for top, _, _ in os.walk(new):
        _unlock(top)
    return new


def recycle(path):
    """Into the Trash. Returns the new place. Never deletes for good: what can't go there stays"""
    from Foundation import NSFileManager, NSURL
    good, place, error = NSFileManager.defaultManager().trashItemAtURL_resultingItemURL_error_(NSURL.fileURLWithPath_(str(path)), None, None)
    if not good:
        raise OSError(errno.EPERM, "macOS did not move it to the Trash")
    return Path(str(place.path())) if place else None


def is_trash(folder):
    """Is this the Trash of this user?"""
    folder, home = Path(folder), Path(os.path.realpath(Path.home()))
    cloud = home / "Library/Mobile Documents"                # iCloud Drive has its own one, also for Desktop and Documents in iCloud
    return folder in (home / ".Trash", cloud / ".Trash", cloud / "com~apple~CloudDocs/.Trash") or len(folder.parts) == 5 and folder.parts[1] == "Volumes" and folder.parts[3:] == (".Trashes", str(os.getuid()))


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
    from Foundation import NSLocale
    return hashlib.sha1("\n".join([*sorted(map(str, _bundles())), "names 4", *map(str, (NSLocale.preferredLanguages() or [])[:1])]).encode("utf-8", "replace")).hexdigest()


def list_apps():
    out = []
    for f in _bundles():
        try:
            about = plistlib.loads((f / "Contents/Info.plist").read_bytes())
        except (OSError, ValueError, plistlib.InvalidFileException):
            continue                                         # an app for the iPhone, or a broken one
        if isinstance(about.get("CFBundleIdentifier"), str) and about["CFBundleIdentifier"]:
            out.append({"name": f.stem, "id": about["CFBundleIdentifier"], "target": str(f)})
            here = out[-1]
            for other in {local_name(f), local_name(f, ["en"])}:             # "Notizen" on a German Mac is the file "Notes.app", "Voice Memos" is "VoiceMemos.app"
                if other and other.casefold() != f.stem.casefold():
                    out.append({**here, "name": other})
    return out


def local_name(app, languages=None):
    """The name that the Finder shows, in the language of the user. Read from the files of the app, because macOS answers in the languages of the program that asks"""
    from Foundation import NSDictionary, NSLocale
    inside = Path(app, "Contents/Resources")
    try:
        table = plistlib.loads((inside / "InfoPlist.loctable").read_bytes())
    except (OSError, ValueError, plistlib.InvalidFileException):
        table = {}
    for lang in map(str, languages or NSLocale.preferredLanguages() or []):
        parts = lang.split("-")
        for n in range(len(parts), 0, -1):                   # de-DE, then de
            for key in ("-".join(parts[:n]), "_".join(parts[:n])):
                words = table.get(key) or NSDictionary.dictionaryWithContentsOfFile_(str(inside / f"{key}.lproj/InfoPlist.strings"))
                if words:
                    return str(words.get("CFBundleDisplayName") or words.get("CFBundleName") or "").replace("\u00ad", "").strip()
    return ""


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


def windows():
    """All windows of the apps, the app in front first: [{"hwnd", "pid", "path", "app", "class", "title"}]"""
    import mac_ui
    first, out = front_pid(), []
    for x in sorted(running(), key=lambda x: x["pid"] != first):
        out += [{"hwnd": n, "pid": x["pid"], "path": x["name"], "app": x["id"], "class": "", "title": mac_ui.title(n)} for n in mac_ui.windows_of(x["pid"])]
    return out


def id_of(pid):
    app = _app_of(pid)
    return str(app.bundleIdentifier() or "") if app else ""


def friendly(pid):
    app = _app_of(pid) if pid else None
    return str(app.localizedName() or "") if app else ""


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
    """"" = it is open, "slow" = macOS has not answered yet, for example because it checks a new app first, "no" = it did not work"""
    try:
        tool("/usr/bin/open", "-a", _full(bundle), *([_full(file)] if file else []))
        return ""
    except subprocess.TimeoutExpired:
        return "slow"
    except OSError:
        return "no"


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


def _ticks():
    """What the processor did since the start of the Mac: user, system, idle, nice. Asked from macOS itself, because the program "top" is too slow on a busy Mac"""
    c = ctypes.CDLL(None)
    c.mach_host_self.restype = ctypes.c_uint32
    c.host_statistics.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
    out, n = (ctypes.c_uint32 * 4)(), ctypes.c_uint32(4)
    if c.host_statistics(c.mach_host_self(), 3, out, ctypes.byref(n)) or n.value != 4:
        raise OSError("no number")
    return list(out)


def cpu_use():
    a = _ticks()
    time.sleep(1)
    did = [(y - x) % 2 ** 32 for x, y in zip(a, _ticks())]   # the counters start again at 0 some day
    if not sum(did):
        raise OSError("no number")
    return round(100 * (sum(did) - did[2]) / sum(did))


def language():
    """The first language of this user: "en", "de", "hi" ..."""
    from Foundation import NSLocale
    return str((NSLocale.preferredLanguages() or ["?"])[0])[:2].lower()


@functools.lru_cache
def version():
    """12, 13, 14, 15, 26 ..."""
    return int(tool("/usr/bin/sw_vers", "-productVersion").split(".")[0])


def place(part):
    """Where the user finds a permission. Until macOS 12 the app had another name"""
    return ("System Settings, Privacy & Security, " if version() >= 13 else "System Preferences, Security & Privacy, Privacy, ") + part


def start(address):
    """A page of System Settings, only from the fixed list in mac_switches.py. True = it did not work"""
    if not address.startswith("x-apple.systempreferences:com.apple."):
        return True
    try:
        tool("/usr/bin/open", address)
        return False
    except (OSError, subprocess.TimeoutExpired):
        return True


def lock():
    """Like ctrl + cmd + Q"""
    x = ctypes.CDLL("/System/Library/PrivateFrameworks/login.framework/Versions/Current/login")
    x.SACLockScreenImmediate()
    end = time.monotonic() + 5
    while not locked() and time.monotonic() < end:
        time.sleep(0.05)
    return locked()


def locked():
    from Quartz import CGSessionCopyCurrentDictionary
    return bool((CGSessionCopyCurrentDictionary() or {}).get("CGSSessionScreenIsLocked"))


def screen_off():
    from Quartz import CGDisplayIsAsleep, CGMainDisplayID
    tool("/usr/bin/pmset", "displaysleepnow")
    end = time.monotonic() + 5
    while not CGDisplayIsAsleep(CGMainDisplayID()) and time.monotonic() < end:
        time.sleep(0.05)
    return bool(CGDisplayIsAsleep(CGMainDisplayID()))


def _light():
    from Quartz import CGMainDisplayID
    try:
        x = ctypes.CDLL("/System/Library/PrivateFrameworks/DisplayServices.framework/DisplayServices")
        x.DisplayServicesGetBrightness.argtypes, x.DisplayServicesSetBrightness.argtypes = [ctypes.c_uint32, ctypes.POINTER(ctypes.c_float)], [ctypes.c_uint32, ctypes.c_float]
    except AttributeError:
        raise OSError("no brightness")
    return x, CGMainDisplayID()


def get_brightness():
    (x, screen), level = _light(), ctypes.c_float(-1)
    if x.DisplayServicesGetBrightness(screen, ctypes.byref(level)) or not 0 <= level.value <= 1:
        raise OSError("this screen does not tell its brightness")
    return round(level.value * 100)


def set_brightness(level):
    x, screen = _light()
    if x.DisplayServicesSetBrightness(screen, level / 100):
        raise OSError("this screen does not take a brightness")
    time.sleep(0.2)
    return get_brightness()


def sleep_kind():
    return "sleep"


def sleep_now(kind):
    """One second later, so the engine has saved the step before"""
    threading.Timer(1, lambda: tool("/usr/bin/pmset", "sleepnow")).start()


POWER = {"restart": 'tell application "System Events" to restart', "shut down": 'tell application "System Events" to shut down', "shutdown": 'tell application "System Events" to shut down'}


def power_off(to):
    """The normal way: every app can still ask "Save?". Never by force"""
    try:
        _script(POWER[to])
        return True
    except (OSError, KeyError, subprocess.TimeoutExpired):
        return False


PLAYERS = {"com.apple.Music": "Music", "com.spotify.client": "Spotify"}          # these can be controlled directly
PLAY_KEYS = {"com.apple.safari", "com.google.chrome", "com.brave.browser", "com.microsoft.edgemac", "org.mozilla.firefox", "company.thebrowser.browser", "com.operasoftware.opera", "com.vivaldi.vivaldi", "org.videolan.vlc", "com.apple.podcasts", "com.apple.tv", "com.apple.quicktimeplayerx"}          # these only listen to the play keys of the keyboard


def players():
    """[(id, "playing", "paused" or "stopped")] of the music apps that run now. None is started"""
    out = []
    for x in running():
        if x["id"] in PLAYERS:
            state = _script(f'tell application id "{x["id"]}" to player state as text')
            if state in ("playing", "paused", "stopped"):    # stopped: just opened
                out.append((x["id"], state))
    return out


def may_control(app, ask=False):
    """"yes", "no" (the user said no), "ask" (macOS will ask) or "off" (the app does not run). ask: macOS shows its question now, and this waits for the answer"""
    class Desc(ctypes.Structure):
        _pack_ = 2
        _fields_ = [("kind", ctypes.c_uint32), ("data", ctypes.c_void_p)]
    c, d, name = ctypes.CDLL("/System/Library/Frameworks/CoreServices.framework/CoreServices"), Desc(), app.encode()
    c.AECreateDesc.restype, c.AECreateDesc.argtypes = ctypes.c_int16, [ctypes.c_uint32, ctypes.c_char_p, ctypes.c_long, ctypes.POINTER(Desc)]
    c.AEDeterminePermissionToAutomateTarget.argtypes, c.AEDeterminePermissionToAutomateTarget.restype = [ctypes.POINTER(Desc), ctypes.c_uint32, ctypes.c_uint32, ctypes.c_ubyte], ctypes.c_int32
    if c.AECreateDesc(0x62756E64, name, len(name), ctypes.byref(d)):                   # "bund": the id of an app
        raise OSError("no address")
    try:
        code = c.AEDeterminePermissionToAutomateTarget(ctypes.byref(d), 0x2A2A2A2A, 0x2A2A2A2A, ask)
    finally:
        c.AEDisposeDesc.argtypes = [ctypes.POINTER(Desc)]
        c.AEDisposeDesc(ctypes.byref(d))
    return {0: "yes", -1743: "no", -1744: "ask", -600: "off"}.get(code, "no")


def sounds():
    """Does any program play a sound now? Only yes or no, macOS does not tell which one"""
    c = ctypes.CDLL("/System/Library/Frameworks/CoreAudio.framework/CoreAudio")

    def ask(thing, what):
        where, size, out = (ctypes.c_uint32 * 3)(what, 0x676C6F62, 0), ctypes.c_uint32(4), ctypes.c_uint32(0)          # "glob"
        if c.AudioObjectGetPropertyData(ctypes.c_uint32(thing), where, ctypes.c_uint32(0), None, ctypes.byref(size), ctypes.byref(out)):
            raise OSError("no sound device")
        return out.value
    return bool(ask(ask(1, 0x644F7574), 0x676F6E65))         # "dOut": the device for sounds, "gone": is it used by anybody?


def media_key(what):
    """The keys with the signs for play, next and back. They go to the player that macOS shows as "Now Playing", also in a browser"""
    from AppKit import NSEvent
    from Quartz import CGEventPost, kCGHIDEventTap
    key = {"play": 16, "pause": 16, "next": 17, "previous": 18}[what]

    def press():
        for down in (0xA, 0xB):
            e = NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(14, (0, 0), down << 8, 0, 0, None, 8, key << 16 | down << 8, -1)
            CGEventPost(kCGHIDEventTap, e.CGEvent())
        return True
    if not in_main(press):
        raise OSError("the key was not pressed")


def player_do(app, what):
    _script(f'tell application id "{next(p for p in PLAYERS if p == app)}" to { {"play": "play", "pause": "pause", "next": "next track", "previous": "previous track"}[what]}')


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


# ---- windows: see mac_ui.py ----
def is_window(n):
    import mac_ui
    return mac_ui.is_window(n)


def is_visible(n):
    import mac_ui
    return mac_ui.is_visible(n)


def owner(n):
    import mac_ui
    return mac_ui.owner(n)


def title(n):
    import mac_ui
    return mac_ui.title(n)


def placement(n):
    import mac_ui
    return mac_ui.placement(n)


def put_back(n, old):
    import mac_ui
    mac_ui.put_back(n, old)


def arrange(n, side):
    import mac_ui
    return mac_ui.arrange(n, side)


def is_arranged(n, side):
    import mac_ui
    return mac_ui.is_arranged(n, side)
