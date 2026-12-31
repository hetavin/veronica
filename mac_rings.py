"""rings.py for a Mac. Now: sounds, and texts that only this user can read. The menu bar icon, the notifications and "start when I sign in" come with the window.
lock(text): encrypted with a key that is only in the Keychain of this user. Without the Keychain there is an error, never an open text."""
import base64, subprocess, threading
import log

TITLE = {"alarm": "Alarm", "timer": "Timer", "reminder": "Reminder", "notify": "Veronica"}
LOUD = ("alarm", "timer")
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
