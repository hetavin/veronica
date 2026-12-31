"""rings.py for a Mac. Sounds, texts that only this user can read, the icon in the menu bar, and "start when I sign in".
lock(text): encrypted with a key that is only in the Keychain of this user. Without the Keychain there is an error, never an open text."""
import os, plistlib, subprocess, sys, threading
from pathlib import Path
import home, log

TITLE = {"alarm": "Alarm", "timer": "Timer", "reminder": "Reminder", "notify": "Veronica"}
LOUD = ("alarm", "timer")
HERE = Path(__file__).resolve().parent
AGENT = Path.home() / "Library/LaunchAgents/io.github.hetavin.veronica.plist"          # macOS starts what is written here when this user signs in. Never for all users, never with more rights
SERVICE, ACCOUNT = "Veronica", "key for saved commands"      # tests use another SERVICE
one, keys, ring, refused = threading.Lock(), {}, [], {}     # refused: the user has said Deny. It is asked again only after a new start of Veronica, not for every reminder
NO_KEY = "macOS did not give me the key of your saved data, so your alarms, reminders and history don't work now. Please quit Veronica, open it again, and click Always Allow."


def _find():
    import Security as S
    code, data = S.SecItemCopyMatching({S.kSecClass: S.kSecClassGenericPassword, S.kSecAttrService: SERVICE, S.kSecAttrAccount: ACCOUNT, S.kSecReturnData: True, S.kSecMatchLimit: S.kSecMatchLimitOne}, None)
    if code == S.errSecItemNotFound:
        return None
    if code in (-128, -25293):                               # the user pressed Deny, or the password was wrong
        refused[SERVICE] = code
    if code or not data:
        raise OSError(code, "the Keychain does not give the key")
    return bytes(data)


def _key(make):
    import Security as S
    from cryptography.fernet import Fernet
    with one:
        if SERVICE in refused:
            raise OSError(refused[SERVICE], "the user did not allow the key")
        if SERVICE not in keys:
            found = _find()
            if not found:
                if not make:                                 # a new key can't open an old text
                    raise OSError("the key is not in the Keychain")
                new = Fernet.generate_key()
                code, _ = S.SecItemAdd({S.kSecClass: S.kSecClassGenericPassword, S.kSecAttrService: SERVICE, S.kSecAttrAccount: ACCOUNT, S.kSecValueData: new}, None)
                if code and code != S.errSecDuplicateItem:
                    raise OSError(code, "the Keychain does not take the key")
                found = _find()                              # read it again: another Veronica may have made it in the same moment
                if not found:
                    raise OSError("the key was not saved")
            keys[SERVICE] = Fernet(found)
        return keys[SERVICE]


def lock(text):
    return _key(True).encrypt(text.encode("utf-8")).decode("ascii")


def unlock(text):
    from cryptography.fernet import InvalidToken
    try:
        return _key(False).decrypt(text.encode("ascii")).decode("utf-8")
    except InvalidToken:
        raise ValueError("this text can't be opened")


# ---- sounds ----
def sound(kind):
    quiet()
    end, loud = threading.Event(), kind in LOUD
    ring.append(end)

    def play():
        while not end.is_set():
            try:
                p = subprocess.Popen(["/usr/bin/afplay", "/System/Library/Sounds/" + ("Sosumi.aiff" if loud else "Glass.aiff")], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError as e:
                return log.error("a sound", e)
            while p.poll() is None and not end.wait(0.05):
                pass
            if p.poll() is None:
                p.terminate()
            if not loud:
                return
    threading.Thread(target=play, daemon=True).start()
    return True


def quiet():
    while ring:
        ring.pop().set()


# ---- start when I sign in ----
def start_command(folder=None):
    """Veronica without its window, only the icon in the menu bar: a list, no command line"""
    return [sys.executable, *([] if home.FROZEN else [str(HERE / "window.py")]), "--hidden", *(["--folder", str(folder)] if folder and Path(folder) != home.DATA else [])]


def not_installed(program=None):
    """Was the app started from the window of the .dmg, or does macOS run it from a hidden place because it was never moved? Both are places that nobody can write to and that are gone later"""
    try:
        return "/AppTranslocation/" in str(program or sys.executable) or bool(os.statvfs(program or sys.executable).f_flag & os.ST_RDONLY)
    except OSError:
        return False


def _saved(file):
    try:
        return plistlib.loads(Path(file).read_bytes()).get("ProgramArguments")
    except (OSError, ValueError, plistlib.InvalidFileException):
        return None


def repair(command, file=AGENT):
    """The start at sign-in points to a place where Veronica is not any more: it gets the new place. Switched off stays off"""
    old = _saved(file)
    if old and old != command and (not os.path.exists(old[0]) or not_installed(old[0])):
        sign_in(True, command, file)
        return True
    return False


def signs_in(command, file=AGENT, approved=None):
    if _saved(file) != command:
        return False
    if Path(file) == AGENT:                                  # from macOS 13 on the user can switch it off in the System Settings
        try:
            import objc
            from Foundation import NSURL
            objc.loadBundle("ServiceManagement", {}, "/System/Library/Frameworks/ServiceManagement.framework")
            if objc.lookUpClass("SMAppService").statusForLegacyURL_(NSURL.fileURLWithPath_(str(file))) == 2:       # it needs the ok of the user
                return "off in macOS"
        except (ImportError, AttributeError, objc.error):    # macOS 12
            pass
    return True


def sign_in(on, command, file=AGENT):
    file = Path(file)
    if not on:
        return file.unlink(missing_ok=True)
    file.parent.mkdir(parents=True, exist_ok=True)
    tmp = file.with_suffix(".tmp")
    tmp.write_bytes(plistlib.dumps({"Label": file.stem, "ProgramArguments": command, "RunAtLoad": True, "ProcessType": "Interactive"}))
    os.replace(tmp, file)


# ---- the icon in the menu bar ----
class Tray:
    """open() and quit() are called in the main thread. Make it there too"""

    def __init__(self, name, open, quit):
        from PySide6.QtGui import QIcon
        from PySide6.QtWidgets import QMenu, QSystemTrayIcon
        self.menu, self.icon = QMenu(), QSystemTrayIcon(QIcon(str(HERE / "veronica.ico")))
        self.menu.addAction("Open").triggered.connect(lambda *_: open())
        self.menu.addAction("Quit").triggered.connect(lambda *_: quit())
        self.icon.setToolTip(name + " is running")
        self.icon.setContextMenu(self.menu)
        self.icon.show()
        self.ok = self.icon.isVisible()

    def message(self, title, text):
        """False: a real notification of macOS needs an installed app with a signature. Then the window of Veronica shows the text itself, see core.py"""
        return False

    def remove(self):
        self.icon.hide()
        self.ok = False
