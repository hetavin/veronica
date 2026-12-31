"""The parts of safety.py that are different on a Mac: paths, folders, disks, programs and the app in front. safety.py takes them from here, only on a Mac.
Everything that is not surely allowed is refused. The three things that are special on a Mac:
    a program is often a folder (Notes.app), or any file with the right to run     may_open()
    a photo library is a folder that looks like one file: never change what is in it     no_system(), own()
    an alias looks like a document and can start a program     may_open()"""
import os, re, stat, unicodedata
from pathlib import Path
import safety
from mac_files import LIBRARIES, PACKAGES

HOME = Path(os.path.realpath(Path.home()))
MAIN = {n: HOME / {"Videos": "Movies"}.get(n, n) for n in ("Desktop", "Documents", "Downloads", "Pictures", "Music", "Videos")}
SYSTEM = {"system", "library", "applications", "bin", "sbin", "usr", "private", "etc", "var", "tmp", "dev", "cores", "opt", "network", "nix", "home", "net"}
PROGRAMS = {".app", ".command", ".tool", ".terminal", ".term", ".pkg", ".mpkg", ".dmg", ".sparseimage", ".sparsebundle", ".cdr", ".toast", ".scpt", ".scptd", ".applescript", ".osax", ".workflow", ".action", ".shortcut", ".prefpane",
            ".kext", ".dext", ".systemextension", ".appex", ".xpc", ".plugin", ".bundle", ".framework", ".dylib", ".so", ".saver", ".qlgenerator", ".mdimporter", ".mobileconfig", ".provisionprofile", ".webloc", ".inetloc", ".fileloc", ".afploc", ".ftploc",
            ".zsh", ".bash", ".csh", ".tcsh", ".ksh", ".fish", ".pl", ".rb", ".php", ".tcl", ".lua", ".jnlp", ".safariextz", ".ipa", ".xip", ".wdgt", ".service", ".plist", ".swift", ".ipynb", ".mjs"}
TERMINALS = {"com.apple.terminal", "com.googlecode.iterm2", "com.apple.scripteditor2", "com.apple.automator", "com.apple.shortcuts", "dev.warp.warp-stable", "co.zeit.hyper", "net.kovidgoyal.kitty", "org.alacritty", "io.alacritty", "com.github.wez.wezterm",
             "com.mitchellh.ghostty", "org.tabby", "com.termius-dmg.mac", "com.termius.mac", "org.python.python", "org.python.idle", "org.python.pythonlauncher", "com.apple.installer", "com.apple.dt.xcode", "com.apple.diskutility", "com.apple.console"}
TERMINAL_NAMES = {"terminal", "iterm", "iterm2", "warp", "hyper", "kitty", "alacritty", "wezterm", "wezterm-gui", "ghostty", "tabby", "termius", "python", "python launcher", "idle", "script editor", "automator", "shortcuts", "xterm", "xquartz", "x11.bin", "rio", "wave", "console"}
ITSELF = {"finder", "dock", "loginwindow", "windowserver", "launchd", "systemuiserver", "control center", "control centre", "controlcenter", "notification center", "notification centre", "spotlight", "window manager", "windowmanager", "kernel task", "launchpad", "mission control",
          "mac", "macos", "mac os", "menu bar"}              # app.close never touches them
ITSELF_IDS = {"com.apple.finder", "com.apple.dock", "com.apple.loginwindow", "com.apple.windowserver", "com.apple.systemuiserver", "com.apple.controlcenter", "com.apple.notificationcenterui", "com.apple.spotlight", "com.apple.windowmanager", "com.apple.launchpad.launcher", "com.apple.exposelauncher",
              "com.apple.securityagent", "com.apple.coreservices.uiagent"}
HIDDEN = stat.UF_HIDDEN | getattr(stat, "SF_RESTRICTED", 0x80000)        # hidden from the Finder, or protected by macOS itself


def _no(key):
    return safety.Refused(safety.SAY[key])


def same(text):
    """A Mac calls "É" and "é", and the two ways to write "é", the same file"""
    return unicodedata.normalize("NFC", str(text)).casefold()


def inside(path, folder):
    p, f = [same(x) for x in Path(path).parts], [same(x) for x in Path(folder).parts]
    return p[:len(f)] == f


def drive_type(path):
    """3 = the disk with the user's own folder, 2 = another disk (a pen drive), 4 = network, or nobody knows"""
    from Foundation import NSURL, NSURLVolumeIsLocalKey
    p = Path(path)
    while not os.path.lexists(p) and p != p.parent:
        p = p.parent
    try:
        good, local, _ = NSURL.fileURLWithPath_(str(p)).getResourceValue_forKey_error_(None, NSURLVolumeIsLocalKey, None)
        if not good or not local:
            return 4
        return 3 if os.stat(p).st_dev == os.stat(HOME).st_dev else 2
    except (OSError, ValueError, TypeError):
        return 4


def real_path(path):
    """The real place after links and "..", or Refused"""
    if not isinstance(path, str) or not path.strip():
        raise _no("not_full")
    if path == "~" or path.startswith("~/"):                 # "~anna" is the folder of another person
        path = str(HOME) + path[1:]
    if re.search(r"[*?]", path):
        raise _no("many")
    if not path.startswith("/") or re.search(r"[\x00-\x1f\x7f]", path):
        raise _no("not_full")
    return Path(os.path.realpath("/" + path.lstrip("/")))


def no_system(p):
    """Refused if this is in a system, program or hidden folder, or inside of a package"""
    names = [same(x) for x in p.parts[1:]]
    if names[:1] == ["volumes"]:                             # another disk may have a macOS on it too
        names = names[2:]
    if names[:1] and names[0] in SYSTEM or names[:1] == ["users"] and names[2:3] and names[2] in ("library", "applications") or any(inside(p, HOME / x) for x in ("Library", "Applications")):
        raise _no("system")
    if any(f.suffix.lower() in PACKAGES for f in p.parents):
        raise _no("system")
    for f in [p, *p.parents][:-1]:
        if str(f) == "/Volumes":                             # it is hidden, but the disks in it are not
            continue
        try:
            hidden = os.lstat(f).st_flags & HIDDEN
        except (FileNotFoundError, NotADirectoryError):
            hidden = 0
        except OSError:                                      # macOS does not let us look
            raise _no("system")
        if hidden or f.name.startswith("."):
            raise _no("hidden")


def own(p):
    """Refused if the user's own files are not here"""
    no_system(p)
    if p.suffix.lower() in LIBRARIES:
        raise _no("system")
    kind = drive_type(p)
    if kind == 4:
        raise _no("network")
    if inside(p, HOME) or any(inside(p, os.path.realpath(m)) for m in safety.MAIN.values()):
        return
    disk = Path(*p.parts[:3])
    if kind != 2 or not inside(p, "/Volumes") or len(p.parts) < 3 or not os.path.ismount(disk):
        raise _no("not_yours")


def not_main(p):
    """Refused for Desktop, Documents, a disk, the user's folder and everything above them"""
    keep = [HOME, Path("/Users/Shared"), *(Path(os.path.realpath(m)) for m in [*safety.MAIN.values(), *safety.REAL_MAIN])]
    if p in (Path("/"), Path("/Volumes")) or os.path.ismount(p) or any(inside(k, p) for k in keep):
        raise _no("main")


def good_name(name):
    if safety.BAD_NAME.search(name) or "\x7f" in name or not name.strip(" .") or name.startswith(".") or name != name.rstrip(" .") or len(name) > 200 or len(name.encode("utf-8", "replace")) > 250:
        raise _no("bad_name")


def is_program(name):
    return Path(str(name).rstrip(" .")).suffix.lower() in PROGRAMS | safety.PROGRAMS


def _fat(p):
    """Is this a USB stick with exFAT or FAT? There every file has the right to run, so it says nothing"""
    from Foundation import NSURL, NSURLVolumeLocalizedFormatDescriptionKey
    good, name, _ = NSURL.fileURLWithPath_(str(p)).getResourceValue_forKey_error_(None, NSURLVolumeLocalizedFormatDescriptionKey, None)
    return bool(good and name and "FAT" in str(name).upper())


def _runs(p):
    """Does it begin like a program or a script? Not readable: yes"""
    try:
        with open(p, "rb") as f:
            start = f.read(4)
    except OSError:
        return True
    return start[:2] == b"#!" or start in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xfe\xed\xfa\xce", b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca")


def may_open(p):
    """More ways in which a file can be a program. Refused then"""
    from file_index import KIND_OF
    from Foundation import NSURL, NSURLIsAliasFileKey
    if p.is_dir():
        if (p / "Contents/MacOS").exists() or (p / "Contents/Info.plist").exists():
            raise _no("program")
        return
    good, alias, _ = NSURL.fileURLWithPath_(str(p)).getResourceValue_forKey_error_(None, NSURLIsAliasFileKey, None)
    if not good or alias:                                    # nobody knows where it leads to
        raise _no("program")
    if os.stat(p).st_mode & 0o111 and p.suffix.lower() not in KIND_OF and not (p.suffix and _fat(p) and not _runs(p)):         # it has the right to run, and its ending is unknown
        raise _no("program")


def keys_forbidden(keys):
    """cmd + alt + delete deletes for good in the Finder, cmd + shift + delete empties the Trash"""
    return bool(keys & {"delete", "backspace"} and keys & {"alt", "option", "shift", "cmd", "mod", "win", "ctrl"})


def front_app(pid=None):
    """{"process", "class", "title"} of the app in front, or of the app with this process id, or None. class: its id"""
    from AppKit import NSRunningApplication, NSWorkspace
    app = NSRunningApplication.runningApplicationWithProcessIdentifier_(pid) if pid else NSWorkspace.sharedWorkspace().frontmostApplication()
    return {"process": str(app.localizedName() or "?"), "class": str(app.bundleIdentifier() or ""), "title": ""} if app else None


def front_window(window=None):
    """The same for a window of mac_ui.py, with its title"""
    if window is None:
        return front_app()
    import mac_ui
    pid = mac_ui.pid_of(window)
    out = front_app(pid) if pid else None
    return {**out, "title": mac_ui.title(window)} if out else None


def no_terminal(front):
    """Refused for a terminal and every app that runs commands"""
    if not front or not front.get("process"):
        raise safety.NotThere(safety.SAY["no_window"])
    process = same(front["process"]).removesuffix(".app")
    if process in TERMINAL_NAMES or process in safety.S["terminals"] or same(front.get("class") or "") in TERMINALS:
        raise _no("terminal")
