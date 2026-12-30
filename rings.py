"""What rings and what stays when the window is hidden: tray icon with real Windows notifications, sounds, the login item, and locked texts.
    Tray(name, open, quit)      .message(title, text) -> True if Windows took it      .remove()
    sound(kind)  quiet()        alarm and timer ring again and again until quiet()
    signs_in() / sign_in(on)    "Start MindSync when I sign in": one value in the Run list of this user. Never a service
    lock(text) / unlock(text)   only this Windows user on this PC can read it again"""
import base64, ctypes, struct, sys, threading, time, winreg, winsound
from ctypes import wintypes as w
from pathlib import Path
import home, log, win

HERE, MEDIA = Path(__file__).resolve().parent, Path(win.os.environ.get("SystemRoot", r"C:\Windows"), "Media")
RUN, APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Run", r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
TITLE = {"alarm": "Alarm", "timer": "Timer", "reminder": "Reminder", "notify": "Veronica"}
LOUD = ("alarm", "timer")                                   # they ring again and again
shell32, user32, kernel32 = ctypes.WinDLL("shell32", use_last_error=True), ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)


# ---- sounds ----
def sound(kind):
    file = MEDIA / ("Alarm01.wav" if kind in LOUD else "Windows Notify System Generic.wav")
    try:
        winsound.PlaySound(str(file), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT | (winsound.SND_LOOP if kind in LOUD else 0))
        return True
    except RuntimeError as e:
        log.error("a sound", e)
        return False


def quiet():
    winsound.PlaySound(None, 0)


# ---- texts that only this user can read ----
class Blob(ctypes.Structure):
    _fields_ = [("n", w.DWORD), ("p", ctypes.POINTER(ctypes.c_char))]


def _crypt(name, data):
    fn, out = getattr(ctypes.WinDLL("crypt32", use_last_error=True), name), Blob()
    fn.argtypes = [ctypes.c_void_p] * 5 + [w.DWORD, ctypes.c_void_p]
    into = Blob(len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_char)))
    if not fn(ctypes.byref(into), None, None, None, None, 1, ctypes.byref(out)):
        raise OSError(ctypes.get_last_error(), "Windows can't lock or unlock this text")
    try:
        return ctypes.string_at(out.p, out.n)
    finally:
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        kernel32.LocalFree(out.p)


def lock(text):
    return base64.b64encode(_crypt("CryptProtectData", text.encode("utf-8"))).decode("ascii")


def unlock(text):
    return _crypt("CryptUnprotectData", base64.b64decode(text)).decode("utf-8")


# ---- the login item ----
def start_command(folder=None):
    """MindSync without its window, only the tray icon"""
    program = f'"{sys.executable}"' if home.FROZEN else f'"{Path(sys.executable).with_name("pythonw.exe")}" "{HERE / "window.py"}"'
    return program + " --hidden" + (f' --folder "{folder}"' if folder and Path(folder) != home.DATA else "")


def signs_in(command, key=RUN, name="MindSync", approved=APPROVED):
    """True, False, or "off in Windows": it is there, but the user has switched it off in the Task Manager"""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            if winreg.QueryValueEx(k, name)[0] != command:
                return False
    except OSError:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, approved) as k:
            value = winreg.QueryValueEx(k, name)[0]
            return "off in Windows" if value and value[0] & 1 else True
    except OSError:
        return True


def sign_in(on, command, key=RUN, name="MindSync"):
    if on:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, command)
        return
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, name)
    except FileNotFoundError:
        pass


# ---- the tray icon ----
class Icon(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("hwnd", w.HWND), ("id", w.UINT), ("flags", w.UINT), ("message", w.UINT), ("icon", w.HANDLE), ("tip", w.WCHAR * 128), ("state", w.DWORD), ("mask", w.DWORD), ("info", w.WCHAR * 256),
                ("version", w.UINT), ("title", w.WCHAR * 64), ("info_flags", w.DWORD), ("guid", ctypes.c_byte * 16), ("big", w.HANDLE)]


PROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)


class Class(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("proc", PROC), ("a", ctypes.c_int), ("b", ctypes.c_int), ("module", w.HANDLE), ("icon", w.HANDLE), ("cursor", w.HANDLE), ("back", w.HANDLE), ("menu", w.LPCWSTR), ("name", w.LPCWSTR)]


def draw_icon(file):
    """A green disc with a white clock hand, 32 x 32"""
    pixels = b""
    for y in range(32):                                      # from the bottom up
        for x in range(32):
            d = ((x - 15.5) ** 2 + (y - 15.5) ** 2) ** 0.5
            hand = 14 <= x <= 17 and 14 <= y <= 26 or 14 <= y <= 17 and 14 <= x <= 23
            pixels += bytes((255, 255, 255, 255) if hand else (61, 122, 31, 255) if d < 15.5 else (0, 0, 0, 0))
    image = struct.pack("<IiiHHIIiiII", 40, 32, 64, 1, 32, 0, 0, 0, 0, 0, 0) + pixels + b"\0" * 128
    file.write_bytes(struct.pack("<HHH", 0, 1, 1) + struct.pack("<BBBBHHII", 32, 32, 0, 0, 1, 32, len(image), 22) + image)


def cut(text, n):
    """At most n letters as Windows counts them (an emoji counts as two)"""
    raw = text.encode("utf-16-le")
    return text if len(raw) // 2 <= n else raw[:2 * (n - 1)].decode("utf-16-le", "ignore") + "…"


class Tray:
    """Its own thread with an own hidden window. open() and quit() are called in that thread"""

    def __init__(self, name, open, quit):
        self.name, self.open, self.quit, self.hwnd, self.ok, self.ready = name, open, quit, None, False, threading.Event()
        self.one, self.last = threading.Lock(), []
        threading.Thread(target=self._run, daemon=True).start()
        self.ready.wait(5)

    def _data(self, flags=0):
        d = Icon(hwnd=self.hwnd, id=1, flags=flags, message=0x8001, icon=self.icon, tip=self.name + " is running")
        d.size = ctypes.sizeof(d)
        return d

    def _tell(self, what, d):
        shell32.Shell_NotifyIconW.argtypes = [w.DWORD, ctypes.c_void_p]
        return bool(shell32.Shell_NotifyIconW(what, ctypes.byref(d)))

    def _run(self):
        file = HERE / "mindsync.ico"
        if not file.exists():
            draw_icon(file)
        user32.LoadImageW.restype, user32.LoadImageW.argtypes = w.HANDLE, [w.HANDLE, w.LPCWSTR, w.UINT, ctypes.c_int, ctypes.c_int, w.UINT]
        user32.CreateWindowExW.restype = w.HWND
        user32.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [ctypes.c_int] * 4 + [w.HWND, w.HANDLE, w.HANDLE, ctypes.c_void_p]
        user32.DefWindowProcW.restype, user32.DefWindowProcW.argtypes = ctypes.c_ssize_t, [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
        kernel32.GetModuleHandleW.restype, kernel32.GetModuleHandleW.argtypes = w.HANDLE, [w.LPCWSTR]
        self.icon, module = user32.LoadImageW(None, str(file), 1, 0, 0, 0x10), kernel32.GetModuleHandleW(None)
        again = user32.RegisterWindowMessageW("TaskbarCreated")

        def proc(hwnd, message, a, b):
            if message == 0x8001:
                if b in (0x202, 0x405):                      # a left click, or a click on the notification
                    self.open()
                elif b == 0x205:
                    self._menu()
            elif message == again:                           # the taskbar was started again
                self.ok = self._tell(0, self._data(7))
            elif message == 0x10:
                self._tell(2, self._data())
                self.ok = False
                user32.DestroyWindow(hwnd)
                user32.PostQuitMessage(0)
                return 0
            return user32.DefWindowProcW(hwnd, message, a, b)
        self.proc = PROC(proc)
        c = Class(proc=self.proc, module=module, name=f"MindSyncTray{id(self)}")
        user32.RegisterClassW(ctypes.byref(c))
        self.hwnd = user32.CreateWindowExW(0x80, c.name, self.name, 0x80000000, 0, 0, 0, 0, None, None, module, None)
        for _ in range(20):                                  # just after signing in there may be no taskbar yet
            self.ok = bool(self.hwnd) and self._tell(0, self._data(7))
            self.ready.set()
            if self.ok or not self.hwnd:
                break
            time.sleep(0.5)
        message = w.MSG()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(message))
            user32.DispatchMessageW(ctypes.byref(message))

    def _menu(self):
        user32.CreatePopupMenu.restype = w.HANDLE
        user32.AppendMenuW.argtypes = [w.HANDLE, w.UINT, ctypes.c_size_t, w.LPCWSTR]
        user32.TrackPopupMenu.argtypes = [w.HANDLE, w.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, ctypes.c_void_p]
        user32.DestroyMenu.argtypes = [w.HANDLE]
        menu, p = user32.CreatePopupMenu(), w.POINT()
        user32.AppendMenuW(menu, 0, 1, "Open")
        user32.AppendMenuW(menu, 0, 2, "Quit")
        user32.GetCursorPos(ctypes.byref(p))
        user32.SetForegroundWindow(self.hwnd)                # else the menu does not close by a click beside it
        choice = user32.TrackPopupMenu(menu, 0x100 | 0x80, p.x, p.y, 0, self.hwnd, None)
        user32.DestroyMenu(menu)
        if choice:
            (self.open if choice == 1 else self.quit)()

    def message(self, title, text):
        """A real Windows notification. Its own sound is off: MindSync plays it, also if Windows is set to "do not disturb" """
        if not self.ok:
            return False
        with self.one:
            now = time.monotonic()
            self.last = [x for x in self.last if now - x[0] < 5] + [(now, title, text)]
            d = self._data(0x10)                             # an empty one first. Without it Windows showed only 1 of 6 quick notifications
            self._tell(1, d)
            time.sleep(0.15)
            if len(self.last) > 1:                           # several in 5 seconds: together, so the new one does not hide the old one
                title, text = "Veronica", "\n".join(f"{a}: {b}" if a != "Veronica" else b for _, a, b in self.last[-4:])
            d.title, d.info, d.info_flags, d.big = cut(title, 63), cut(text or " ", 255), 0x4 | 0x10 | 0x20, self.icon
            return self._tell(1, d)

    def remove(self):
        if self.hwnd:
            user32.SendMessageTimeoutW(self.hwnd, 0x10, 0, 0, 2, 1000, None)
