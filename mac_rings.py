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
one, keys, ring = threading.Lock(), {}, []


def _find():
    import Security as S
    code, data = S.SecItemCopyMatching({S.kSecClass: S.kSecClassGenericPassword, S.kSecAttrService: SERVICE, S.kSecAttrAccount: ACCOUNT, S.kSecReturnData: True, S.kSecMatchLimit: S.kSecMatchLimitOne}, None)
    if code == S.errSecItemNotFound:
        return None
    if code or not data:
        raise OSError(code, "the Keychain does not give the key")
    return bytes(data)


def _key(make):
    import Security as S
    from cryptography.fernet import Fernet
    with one:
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


def signs_in(command, file=AGENT, approved=None):
    try:
        return plistlib.loads(Path(file).read_bytes()).get("ProgramArguments") == command
    except (OSError, ValueError, plistlib.InvalidFileException):
        return False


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
