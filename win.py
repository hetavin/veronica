"""Direct Windows functions for windows_tools.py: windows, apps, sound, Recycle Bin. Only ctypes, no extra package."""
import sys
if sys.platform != "win32":                               # rule j of ENGINE_RULES.md
    sys.exit("Veronica works only on Windows.")
import ctypes, json, os, struct, subprocess, threading, time, winreg
from contextlib import contextmanager
from ctypes import wintypes as w
from pathlib import Path

user32, kernel32, shell32, ole32, dwmapi = (ctypes.WinDLL(n, use_last_error=True) for n in ("user32", "kernel32", "shell32", "ole32", "dwmapi"))
kernel32.OpenProcess.restype = kernel32.CreateToolhelp32Snapshot.restype = w.HANDLE
kernel32.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
kernel32.GetCurrentProcess.restype = w.HANDLE
kernel32.SetProcessInformation.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
kernel32.CloseHandle.argtypes = [w.HANDLE]
kernel32.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
kernel32.GetApplicationUserModelId.argtypes = [w.HANDLE, ctypes.POINTER(w.UINT), w.LPWSTR]
user32.GetForegroundWindow.restype = user32.FindWindowExW.restype = w.HWND
user32.FindWindowExW.argtypes = [w.HWND, w.HWND, w.LPCWSTR, w.LPCWSTR]
user32.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
user32.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
user32.CreateWindowExW.restype = w.HWND
user32.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [ctypes.c_int] * 4 + [w.HWND, w.HANDLE, w.HANDLE, ctypes.c_void_p]
user32.DefWindowProcW.argtypes, user32.DefWindowProcW.restype = [w.HWND, w.UINT, w.WPARAM, w.LPARAM], ctypes.c_ssize_t
for f in ("IsWindow", "IsWindowVisible", "IsWindowEnabled", "IsIconic", "SetForegroundWindow", "BringWindowToTop"):
    getattr(user32, f).argtypes = [w.HWND]
for f in ("GetWindowTextW", "GetClassNameW"):
    getattr(user32, f).argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
user32.ShowWindow.argtypes = user32.GetWindowLongW.argtypes = [w.HWND, ctypes.c_int]
dwmapi.DwmGetWindowAttribute.argtypes = [w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD]


# ---- COM: only what is needed ----
class GUID(ctypes.Structure):
    _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]


def guid(text):
    g = GUID()
    ole32.CLSIDFromString(text, ctypes.byref(g))
    return g


def method(obj, number, *types):
    """Function number n of a COM object. A bad result raises OSError"""
    table = ctypes.cast(ctypes.cast(obj, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    return lambda *a: ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *types)(table[number])(obj, *a)


def release(*objects):
    for o in objects:
        if o:
            table = ctypes.cast(ctypes.cast(o, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
            ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[2])(o)


@contextmanager
def com():
    """Every tool runs in its own thread, so COM starts and ends here"""
    ok = ole32.CoInitializeEx(None, 2) >= 0
    try:
        yield
    finally:
        if ok:
            ole32.CoUninitialize()


# ---- sound ----
@contextmanager
def speaker(flow=0, role=1):
    """flow 1: the microphone"""
    with com():
        maker, device, sound = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
        try:
            code = ole32.CoCreateInstance(ctypes.byref(guid("{BCDE0395-E52F-467C-8E3D-C4579291692E}")), None, 1, ctypes.byref(guid("{A95664D2-9614-4F35-A746-DE8DB63617E6}")), ctypes.byref(maker))
            if code:
                raise OSError(f"no sound: {code}")
            method(maker, 4, ctypes.c_int, ctypes.c_int, ctypes.c_void_p)(flow, role, ctypes.byref(device))
            method(device, 3, ctypes.c_void_p, w.DWORD, ctypes.c_void_p, ctypes.c_void_p)(ctypes.byref(guid("{5CDF2C82-841E-4546-9722-0CF74078229A}")), 1, None, ctypes.byref(sound))
            yield sound
        finally:
            release(sound, device, maker)


def get_volume():
    """(0.0 to 1.0, muted)"""
    level, mute = ctypes.c_float(), w.BOOL()
    with speaker() as s:
        method(s, 9, ctypes.c_void_p)(ctypes.byref(level))
        method(s, 15, ctypes.c_void_p)(ctypes.byref(mute))
    return level.value, bool(mute.value)


def set_volume(level, mute):
    with speaker() as s:
        method(s, 7, ctypes.c_float, ctypes.c_void_p)(max(0.0, min(1.0, level)), None)
        method(s, 14, w.BOOL, ctypes.c_void_p)(mute, None)


# ---- windows ----
def pid_of(hwnd):
    """The program of a window"""
    pid = w.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def process(pid):
    """(the full path of the program, its Windows app id or None)"""
    h = kernel32.OpenProcess(0x1000, False, pid)
    if not h:
        return "", None
    try:
        path, n = ctypes.create_unicode_buffer(1000), w.DWORD(1000)
        kernel32.QueryFullProcessImageNameW(h, 0, path, ctypes.byref(n))
        name, n = ctypes.create_unicode_buffer(300), w.UINT(300)
        return path.value, name.value if kernel32.GetApplicationUserModelId(h, ctypes.byref(n), name) == 0 else None
    finally:
        kernel32.CloseHandle(h)


class KEY(ctypes.Structure):
    _fields_ = [("g", GUID), ("n", w.DWORD)]


def window_id(hwnd):
    """The app id that a window gives itself, for example a web app inside of a browser"""
    store, value = ctypes.c_void_p(), (ctypes.c_byte * 24)()
    shell32.SHGetPropertyStoreForWindow.argtypes = [w.HWND, ctypes.c_void_p, ctypes.c_void_p]
    if shell32.SHGetPropertyStoreForWindow(hwnd, ctypes.byref(guid("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")), ctypes.byref(store)) or not store:
        return None
    try:
        method(store, 5, ctypes.c_void_p, ctypes.c_void_p)(ctypes.byref(KEY(guid("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}"), 5)), ctypes.byref(value))
        raw = bytes(value)
        return ctypes.wstring_at(struct.unpack("Q", raw[8:16])[0]) if struct.unpack("H", raw[:2])[0] == 31 else None
    except OSError:
        return None
    finally:
        ole32.PropVariantClear(ctypes.byref(value))
        release(store)


def text_of(hwnd, fn):
    b = ctypes.create_unicode_buffer(400)
    fn(hwnd, b, 400)
    return b.value


def windows():
    """All windows that the user can see: [{"hwnd", "pid", "path", "app", "class", "title"}]"""
    found = []

    def add(hwnd, _):
        hidden, title, kind = w.DWORD(), text_of(hwnd, user32.GetWindowTextW), text_of(hwnd, user32.GetClassNameW)
        dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(hidden), 4)
        if user32.IsWindowVisible(hwnd) and title and not hidden.value and not user32.GetWindowLongW(hwnd, -20) & 0x80 and kind not in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
            found.append((hwnd, title, kind))
        return True
    user32.EnumWindows(ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)(add), 0)
    out = []
    with com():
        for hwnd, title, kind in found:
            inner = user32.FindWindowExW(hwnd, None, "Windows.UI.Core.CoreWindow", None) if kind == "ApplicationFrameWindow" else None
            pid = pid_of(inner or hwnd)
            path, app = process(pid)
            out.append({"hwnd": hwnd, "pid": pid, "path": path, "app": window_id(hwnd) or app, "class": kind, "title": title})
    return out


def real_key():
    """Call it while a key message is handled. True only if Windows says that the key comes from a keyboard. A key that another program made (SendInput, keybd_event) or posted: False.
    Documented: GetCurrentInputMessageSource. Its limit: a program with the special right UIAccess, for example the on-screen keyboard of Windows, counts as a keyboard"""
    source = (ctypes.c_int * 2)()                            # INPUT_MESSAGE_SOURCE: the kind of device, where it comes from
    try:
        return bool(user32.GetCurrentInputMessageSource(ctypes.byref(source))) and source[1] == 1              # IMO_HARDWARE
    except AttributeError:
        return False


def tick():
    """The clock of the key messages, in ms"""
    return kernel32.GetTickCount() & 0xFFFFFFFF


def later(a, b):
    """How many ms is a later than b? The clock starts again at 0 after 49 days"""
    return (a - b + 2 ** 31) % 2 ** 32 - 2 ** 31


def front():
    return user32.GetForegroundWindow()


def is_window(hwnd):
    return user32.IsWindow(hwnd)


def is_visible(hwnd):
    return user32.IsWindowVisible(hwnd)


def owner(hwnd):
    return user32.GetWindow(hwnd, 4)


def title(hwnd):
    return text_of(hwnd, user32.GetWindowTextW)


def kind(hwnd):
    """The class of a window"""
    return text_of(hwnd, user32.GetClassNameW)


def box(text, question=False):
    """A window with a sentence. question: True only after OK"""
    return user32.MessageBoxW(None, text, "Veronica", 0x1 | 0x40 | 0x40000 if question else 0x10) == 1


def close(hwnd):
    """The same as the X button. False = Windows does not allow it, or a small window of the app is open and waits for an answer: then the X does nothing either"""
    return bool(user32.IsWindowEnabled(hwnd)) and bool(user32.PostMessageW(hwnd, 0x10, 0, 0))


def to_front(hwnd):
    """Windows only allows this for the program that the user works with, so this thread joins the front window for a moment"""
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)
    me, other = kernel32.GetCurrentThreadId(), user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None)
    user32.AttachThreadInput(me, other, True)
    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)
    user32.AttachThreadInput(me, other, False)
    return user32.GetForegroundWindow() == hwnd


class Before:
    """The app that the user worked with before the Veronica window. Call note() often. As front= of the Runner it gives this app, never Veronica itself"""
    PASS = ("Shell_TrayWnd", "Shell_SecondaryTrayWnd", "NotifyIconOverflowWindow", "TopLevelWindowForOverflowXamlIsland", "XamlExplorerHostIslandWindow", "MultitaskingViewFrame", "ForegroundStaging", "Windows.UI.Core.CoreWindow")        # taskbar, alt + tab, Start menu and search

    def __init__(self):
        self.hwnd, self.pid = None, None

    def note(self):
        """Returns True if a window of this program is in front"""
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return False
        pid = pid_of(hwnd)
        if pid == os.getpid():
            return True
        if text_of(hwnd, user32.GetClassNameW) not in self.PASS:
            self.hwnd, self.pid = hwnd, pid
        return False

    def window(self):
        """Its number, or None if it was closed"""
        self.note()
        return self.hwnd if self.hwnd and user32.IsWindow(self.hwnd) and pid_of(self.hwnd) == self.pid else None

    def __call__(self):
        import safety
        hwnd = self.window()
        return safety.front_window(hwnd) if hwnd else None


class Hand:
    """Has the user just gone to another app? A click outside of the Veronica window, or Alt or the Windows key. Only the mouse buttons and these keys are looked at, never letters, and only between on() and off().
    Its own thread. Windows reports every click to it (Raw Input): just asking for the state of a button now and then misses short clicks"""

    def __init__(self):
        self.active, self.thread, self.hwnd = threading.Event(), None, None
        self.forget()

    def forget(self):
        self.mouse = self.keys = -99.0

    def on(self, hwnd):
        self.hwnd = hwnd
        self.forget()
        self.active.set()
        if not self.thread:
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()

    def off(self):
        self.active.clear()

    def left(self):
        return time.monotonic() - self.mouse < 0.7 or time.monotonic() - self.keys < 1.5

    def _click(self):
        p = w.POINT()
        if user32.GetCursorPos(ctypes.byref(p)) and user32.GetAncestor(w.HWND(user32.WindowFromPoint(p)), 2) != self.hwnd:
            self.mouse = time.monotonic()

    def _run(self):
        class Device(ctypes.Structure):
            _fields_ = [("page", w.USHORT), ("usage", w.USHORT), ("flags", w.DWORD), ("hwnd", w.HWND)]
        user32.WindowFromPoint.argtypes, user32.WindowFromPoint.restype, user32.GetAncestor.restype = [w.POINT], w.HWND, w.HWND
        user32.CreateWindowExW.restype = w.HWND
        user32.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [ctypes.c_int] * 4 + [w.HWND, w.HANDLE, w.HANDLE, ctypes.c_void_p]
        user32.GetRawInputData.argtypes = [ctypes.c_void_p, w.UINT, ctypes.c_void_p, ctypes.POINTER(w.UINT), w.UINT]
        own = user32.CreateWindowExW(0, "Static", None, 0, 0, 0, 0, 0, w.HWND(-3), None, None, None)          # only for messages, never on the screen
        mouse = lambda flags, hwnd: user32.RegisterRawInputDevices(ctypes.byref(Device(1, 2, flags, hwnd)), 1, ctypes.sizeof(Device))
        head, m, data, size = 8 + 2 * ctypes.sizeof(ctypes.c_void_p), w.MSG(), ctypes.create_string_buffer(256), w.UINT()
        while self.active.wait():
            mouse(0x100, own)                                # also while another app is in front
            while self.active.is_set():
                user32.MsgWaitForMultipleObjects(0, None, False, 10, 0x04FF)
                while user32.PeekMessageW(ctypes.byref(m), None, 0, 0, 1):
                    if m.message == 0xFF:
                        size.value = len(data)
                        if user32.GetRawInputData(m.lParam, 0x10000003, data, ctypes.byref(size), head) < 256 and struct.unpack_from("<H", data, head + 4)[0] & 0x155:           # a button goes down
                            self._click()
                    user32.DispatchMessageW(ctypes.byref(m))
                if any([user32.GetAsyncKeyState(k) & 0x8000 for k in (1, 2, 4)]):
                    self._click()
                if any([user32.GetAsyncKeyState(k) & 0x8000 for k in (0x12, 0x5B, 0x5C)]):
                    self.keys = time.monotonic()
            mouse(1, None)                                   # no more reports


def flash(hwnd):
    """The button in the taskbar blinks until the window is in front"""
    class Info(ctypes.Structure):
        _fields_ = [("size", w.UINT), ("hwnd", w.HWND), ("flags", w.DWORD), ("count", w.UINT), ("ms", w.DWORD)]
    user32.FlashWindowEx(ctypes.byref(Info(ctypes.sizeof(Info), hwnd, 2 | 12, 0, 0)))


def only_one(name, folder=None):
    """An event for this name, or None if Veronica runs already: then that one shows its window"""
    kernel32.CreateEventW.restype, kernel32.CreateEventW.argtypes = w.HANDLE, [ctypes.c_void_p, w.BOOL, w.BOOL, w.LPCWSTR]
    event = kernel32.CreateEventW(None, False, False, "Local\\" + name)
    if ctypes.get_last_error() == 183:                       # it exists already
        kernel32.SetEvent(w.HANDLE(event))
        return None
    return event


def is_running(name):
    """Is there a Veronica with this name (only_one)? It is not told anything"""
    kernel32.OpenEventW.restype, kernel32.OpenEventW.argtypes = w.HANDLE, [w.DWORD, w.BOOL, w.LPCWSTR]
    h = kernel32.OpenEventW(0x100000, False, "Local\\" + name)
    if h:
        kernel32.CloseHandle(w.HANDLE(h))
    return bool(h)


def name_program(name):
    """A mutex that lives as long as the program"""
    kernel32.CreateMutexW.restype, kernel32.CreateMutexW.argtypes = w.HANDLE, [ctypes.c_void_p, w.BOOL, w.LPCWSTR]
    kernel32.CreateMutexW(None, False, name)


def listen(event, call, taken, keys=None):
    """Its own thread: call() when Veronica is started again, keys() when Ctrl + Alt + Space is pressed. taken(): another program has these keys"""
    if not user32.RegisterHotKey(None, 1, 0x4000 | 0x2 | 0x1, 0x20):
        taken()
    message, handles = w.MSG(), (w.HANDLE * 1)(event)
    while True:
        if user32.MsgWaitForMultipleObjects(1, handles, False, 0xFFFFFFFF, 0x1CFF) == 0:
            call()
        while user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 1):
            if message.message == 0x312:
                (keys or call)()


class TabKeys:
    """Notices Alt + Tab, only while on() is active: the box is in front and has the keyboard. Windows gives this key to no window and lets nobody register it, so this is a keyboard hook.
    It looks only for Tab while Alt is held. All other keys go on untouched, nothing is kept. After one Alt + Tab it lets everything through"""

    def __init__(self, call):
        self.call, self.active, self.fired, self.thread = call, threading.Event(), False, None

    def on(self):
        self.fired = False
        self.active.set()
        if not self.thread:
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()

    def off(self):
        self.active.clear()

    def _run(self):
        class Key(ctypes.Structure):
            _fields_ = [("code", w.DWORD), ("scan", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("more", ctypes.c_void_p)]
        u, kind = ctypes.WinDLL("user32"), ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, w.WPARAM, w.LPARAM)              # an own copy, so these argtypes meet no others
        u.SetWindowsHookExW.restype, u.SetWindowsHookExW.argtypes = ctypes.c_void_p, [ctypes.c_int, kind, ctypes.c_void_p, w.DWORD]
        u.CallNextHookEx.restype, u.CallNextHookEx.argtypes = ctypes.c_ssize_t, [ctypes.c_void_p, ctypes.c_int, w.WPARAM, w.LPARAM]
        u.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]

        def look(n, what, where):
            if n == 0 and what == 0x104 and not self.fired and self.active.is_set():              # WM_SYSKEYDOWN
                k = Key.from_address(where)
                if k.code == 0x09 and k.flags & 0x20:
                    self.fired = True
                    self.call()
                    return 1
            return u.CallNextHookEx(None, n, what, where)
        keep, m = kind(look), w.MSG()
        while self.active.wait():
            hook = u.SetWindowsHookExW(13, keep, None, 0)
            while self.active.is_set():
                u.MsgWaitForMultipleObjects(0, None, False, 50, 0x04FF)
                while u.PeekMessageW(ctypes.byref(m), None, 0, 0, 1):
                    pass
            if hook:
                u.UnhookWindowsHookEx(hook)


def own_programs():
    """The process ids of the engine and of everything that started it, up to the desktop"""
    class ENTRY(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("a", w.DWORD), ("pid", w.DWORD), ("b", ctypes.c_size_t), ("c", w.DWORD), ("d", w.DWORD), ("parent", w.DWORD), ("e", w.LONG), ("f", w.DWORD), ("exe", w.WCHAR * 260)]
    snap, e, parent = kernel32.CreateToolhelp32Snapshot(2, 0), ENTRY(), {}
    e.size = ctypes.sizeof(e)
    kernel32.Process32FirstW.argtypes = kernel32.Process32NextW.argtypes = [w.HANDLE, ctypes.c_void_p]
    more = kernel32.Process32FirstW(snap, ctypes.byref(e))
    while more:
        parent[e.pid] = (e.parent, e.exe.lower())
        more = kernel32.Process32NextW(snap, ctypes.byref(e))
    kernel32.CloseHandle(snap)
    out, pid = set(), os.getpid()
    while pid in parent and pid not in out and parent[pid][1] != "explorer.exe":
        out.add(pid)
        pid = parent[pid][0]
    return out


# ---- apps and files ----
# Fixed text. No word of the user is ever in it
LIST_APPS = ("$ErrorActionPreference='Stop'; [Console]::OutputEncoding=[Text.Encoding]::UTF8; "
             "$a = foreach ($i in (New-Object -ComObject Shell.Application).NameSpace('shell:AppsFolder').Items()) { [pscustomobject]@{name=$i.Name; id=$i.Path; target=$i.ExtendedProperty('System.Link.TargetParsingPath')} }; ConvertTo-Json -Compress @($a)")


def installed():
    """A short text that changes when an app is installed or removed: the start menu, and the list of Store apps"""
    import hashlib
    parts = []
    for root in (os.environ.get("ProgramData", ""), os.environ.get("APPDATA", "")):
        for top, _, files in os.walk(Path(root, "Microsoft/Windows/Start Menu")):
            parts += [os.path.join(top, f) for f in files if f.lower().endswith((".lnk", ".url", ".appref-ms"))]
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages") as k:
            parts += [winreg.EnumKey(k, i).split("_")[0] for i in range(winreg.QueryInfoKey(k)[0])]                # without the version: an update is no new app
    except OSError:
        pass
    return hashlib.sha1("\n".join(sorted(parts)).encode("utf-8", "replace")).hexdigest()


def list_apps():
    exe = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    r = subprocess.run([str(exe), "-NoProfile", "-NonInteractive", "-Command", LIST_APPS], capture_output=True, timeout=25, creationflags=0x08000000, stdin=subprocess.DEVNULL)
    return json.loads(r.stdout.decode("utf-8"))


class EXECUTE(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("mask", w.ULONG), ("hwnd", w.HWND), ("verb", w.LPCWSTR), ("file", w.LPCWSTR), ("args", w.LPCWSTR), ("folder", w.LPCWSTR), ("show", ctypes.c_int), ("inst", w.HINSTANCE), ("ids", ctypes.c_void_p), ("cls", w.LPCWSTR),
                ("key", w.HKEY), ("hot", w.DWORD), ("icon", w.HANDLE), ("process", w.HANDLE)]


def start(target, args=None):
    """Opens something like a double click. No window with an error comes. Returns 0 or the error number"""
    e = EXECUTE(mask=0x400 | 0x100, verb="open", file=target, args=args, show=1)
    e.size = ctypes.sizeof(e)
    shell32.ShellExecuteExW.argtypes = [ctypes.c_void_p]
    own = getattr(sys, "_MEIPASS", None)                     # the installed program: its folder with DLL files must not go on to the app that it starts, else that app holds them and no update is possible
    with com():
        if own:
            kernel32.SetDllDirectoryW(None)
        try:
            return 0 if shell32.ShellExecuteExW(ctypes.byref(e)) else ctypes.get_last_error() or 1
        finally:
            if own:
                kernel32.SetDllDirectoryW(w.LPCWSTR(own))


def open_with(app_id, path):
    """Opens a file with an app from the Store. These have no program file that takes a name. Returns 0 or the error number"""
    shell32.SHCreateItemFromParsingName.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    shell32.SHCreateShellItemArrayFromShellItem.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    item, items, manager, pid = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p(), w.DWORD()
    with com():
        try:
            for code in (lambda: shell32.SHCreateItemFromParsingName(str(path), None, ctypes.byref(guid("{43826d1e-e718-42ee-bc55-a1e261c37bfe}")), ctypes.byref(item)),
                         lambda: shell32.SHCreateShellItemArrayFromShellItem(item, ctypes.byref(guid("{b63ea76d-1f85-456f-a19c-48159efa858b}")), ctypes.byref(items)),
                         lambda: ole32.CoCreateInstance(ctypes.byref(guid("{45BA127D-10A8-46EA-8AB7-56EA9078943C}")), None, 4, ctypes.byref(guid("{2e941141-7f97-4756-ba1d-9decde894a3d}")), ctypes.byref(manager))):
                bad = code()
                if bad:
                    return bad
            method(manager, 4, ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_void_p)(app_id, items, "open", ctypes.byref(pid))          # ActivateForFile
            return 0
        except OSError as e:
            return e.winerror or 1
        finally:
            release(manager, items, item)


def opener(ending):
    """The program that opens files with this ending, or None"""
    shlwapi, out, n = ctypes.WinDLL("shlwapi"), ctypes.create_unicode_buffer(1000), w.DWORD(1000)
    for what in (2, 21):                                     # a program, or the id of a Store app
        n.value = 1000
        if shlwapi.AssocQueryStringW(0, what, w.LPCWSTR(ending), None, out, ctypes.byref(n)) == 0 and out.value:
            return None if out.value.lower().endswith("openwith.exe") else out.value
    return None


# ---- Recycle Bin ----
def bin_room(path):
    """How many bytes the Recycle Bin of this drive takes. 0 = it is switched off"""
    name = ctypes.create_unicode_buffer(100)
    if not kernel32.GetVolumeNameForVolumeMountPointW(str(path)[:3], name, 100):
        return 0
    base = r"Software\Microsoft\Windows\CurrentVersion"

    def read(root, key, value):
        try:
            with winreg.OpenKey(root, key) as k:
                return winreg.QueryValueEx(k, value)[0]
        except OSError:
            return None
    if any(read(r, base + r"\Policies\Explorer", "NoRecycleFiles") for r in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE)):
        return 0
    key = base + r"\Explorer\BitBucket\Volume" + "\\" + name.value[name.value.index("{"):].rstrip("\\")
    room = read(winreg.HKEY_CURRENT_USER, key, "MaxCapacity")
    return 0 if read(winreg.HKEY_CURRENT_USER, key, "NukeOnDelete") else 500 * 2 ** 20 if room is None else room * 2 ** 20


class FILEOP(ctypes.Structure):
    _fields_ = [("hwnd", w.HWND), ("what", w.UINT), ("source", w.LPCWSTR), ("to", w.LPCWSTR), ("flags", ctypes.c_ushort), ("stopped", w.BOOL), ("map", ctypes.c_void_p), ("title", w.LPCWSTR)]


@contextmanager
def full_speed():
    """Windows 11 slows down programs in the background to save power. Not while the user waits for a step. Afterwards Windows decides again"""
    def switch(mask):
        kernel32.SetProcessInformation(kernel32.GetCurrentProcess(), 4, (w.ULONG * 3)(1, mask, 0), 12)
    switch(1)
    try:
        yield
    finally:
        switch(0)


def recycle(path):
    """Moves one thing to the Recycle Bin. Returns 0 or an error number. Flags: undo possible, warn before deleting for good, no other windows"""
    op = FILEOP(what=3, source=str(path) + "\0", flags=0x40 | 0x10 | 0x4 | 0x400 | 0x4000)
    with com(), full_speed():
        code = shell32.SHFileOperationW(ctypes.byref(op))
    return code or (1223 if op.stopped else 0)


def _bin_info(info):
    """An information file of the Recycle Bin -> (where the thing was, its size, its time as Windows counts it, the thing itself)"""
    raw = info.read_bytes()
    old = raw[28 if raw[:1] == b"\x02" else 24:].decode("utf-16-le", "replace").split("\0")[0]
    return old, *struct.unpack("<QQ", raw[8:24]), info.with_name("$R" + info.name[2:])


def bin_items(roots):
    """Everything in the Recycle Bins of this user: [{"item", "info", "path", "name", "size", "date"}], path: where it was"""
    out = []
    for root in roots:
        try:
            owners = list(Path(root, "$Recycle.Bin").iterdir())
        except OSError:
            continue
        for own in owners:
            try:
                infos = [x for x in own.iterdir() if x.name.upper().startswith("$I")]
            except OSError:                                  # the bin of another user
                continue
            for info in infos:
                try:
                    old, size, date, item = _bin_info(info)
                    if old and item.exists():
                        out.append({"item": str(item), "info": str(info), "path": old, "name": Path(old).name, "size": size, "date": date / 1e7 - 11644473600})
                except (OSError, struct.error):
                    continue
    return out


def changed(folder):
    """Tells Explorer that something in this folder is different"""
    shell32.SHChangeNotify.argtypes = [ctypes.c_long, w.UINT, w.LPCWSTR, ctypes.c_void_p]
    shell32.SHChangeNotify(0x1000, 5, str(folder), None)


def copy_file(old, new):
    """Fails if the new name is taken. Half a copy never stays"""
    kernel32.CopyFileExW.argtypes = [w.LPCWSTR, w.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, w.DWORD]
    if not kernel32.CopyFileExW(str(old), str(new), None, None, None, 1):
        raise ctypes.WinError(ctypes.get_last_error())


def language():
    """The language of Windows: "en", "de", "hi" ..."""
    import locale
    return locale.windows_locale.get(kernel32.GetUserDefaultUILanguage(), "?")[:2].lower()


rename = os.rename                                          # Windows itself refuses a name that is taken. A Mac does not: see mac.py


def copy_tree(old, new, go=lambda: True):
    """Each file as Windows copies it: with its mark "from the internet", and hidden files stay hidden. go(): False ends it between two files"""
    import shutil
    from common import Stopped

    def one(a, b):
        if not go():
            raise Stopped()
        copy_file(a, b)
        return b
    shutil.copytree(old, new, copy_function=one)
    for top, folders, _ in os.walk(old):
        for f in folders:
            marks = os.lstat(os.path.join(top, f)).st_file_attributes & 7             # read only, hidden, system
            if marks:
                kernel32.SetFileAttributesW(os.path.join(new, os.path.relpath(os.path.join(top, f), old)), marks)
    return new


def move_file(old, new):
    """Fails if the new name is taken. To another drive: Windows copies it first, then takes the old one away. Not for a folder to another drive"""
    kernel32.MoveFileExW.argtypes = [w.LPCWSTR, w.LPCWSTR, w.DWORD]
    if not kernel32.MoveFileExW(str(old), str(new), 2 | 8):
        raise ctypes.WinError(ctypes.get_last_error())


def reveal(path):
    """Opens the folder in Explorer and marks the file. No command line"""
    shell32.ILCreateFromPathW.restype, shell32.ILCreateFromPathW.argtypes = ctypes.c_void_p, [w.LPCWSTR]
    shell32.SHOpenFolderAndSelectItems.argtypes, shell32.ILFree.argtypes = [ctypes.c_void_p, w.UINT, ctypes.c_void_p, w.DWORD], [ctypes.c_void_p]
    with com():
        item = shell32.ILCreateFromPathW(str(path))
        if not item:
            return False
        try:
            return shell32.SHOpenFolderAndSelectItems(item, 0, None, 0) == 0
        finally:
            shell32.ILFree(item)


def in_bin(path, since=0):
    """The newest thing in the Recycle Bin that came from this place: [the thing, its information file], or None"""
    best = None
    for own in Path(str(path)[:3], "$Recycle.Bin").iterdir():
        try:
            infos = [(x.stat().st_mtime, x) for x in own.iterdir() if x.name.upper().startswith("$I")]
        except OSError:                                      # the bin of another user
            continue
        for t, info in infos:
            if t >= since - 3 and (best is None or t > best[0]):
                try:
                    old, _, _, thing = _bin_info(info)
                except (OSError, struct.error):
                    continue
                if old.lower() == str(path).lower() and thing.exists():
                    best = (t, thing, info)
    return [str(best[1]), str(best[2])] if best else None


def lock():
    return bool(user32.LockWorkStation())


# ---- music: the media control of Windows (WinRT), the same that the media keys use ----
PLAYING, PAUSED = 4, 5


def _finish(op, kind, seconds=5):
    """Waits for an async operation of Windows and gives its result"""
    info = ctypes.c_void_p()
    method(op, 0, ctypes.c_void_p, ctypes.c_void_p)(ctypes.byref(guid("{00000036-0000-0000-C000-000000000046}")), ctypes.byref(info))
    try:
        status, end = ctypes.c_int(), time.monotonic() + seconds
        while True:
            method(info, 7, ctypes.c_void_p)(ctypes.byref(status))
            if status.value:
                break
            if time.monotonic() > end:
                raise OSError("Windows does not answer")
            time.sleep(0.005)
        if status.value != 1:
            raise OSError("the media control failed")
        out = kind()
        method(op, 8, ctypes.c_void_p)(ctypes.byref(out))
        return out
    finally:
        release(info, op)


def _get(obj, number, kind=ctypes.c_void_p):
    out = kind()
    method(obj, number, ctypes.c_void_p)(ctypes.byref(out))
    return out


class NoMedia(OSError):
    """Windows without its media part, for example Windows N"""


class Media:
    """with Media() as apps: every app that shows itself to the media control, the one that Windows prefers first.
    [{"session", "app", "status", "next", "previous"}]. do(x, "play" | "pause" | "next" | "previous") -> did the app say yes?"""
    CALL = {"play": 10, "pause": 11, "next": 16, "previous": 17}

    def __enter__(self):
        self.base, self.keep = ctypes.WinDLL("combase"), []
        Media.current = self
        self.com = ole32.CoInitializeEx(None, 0) >= 0
        self.base.WindowsGetStringRawBuffer.restype = ctypes.c_wchar_p
        self.base.WindowsGetStringRawBuffer.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        self.base.WindowsDeleteString.argtypes = [ctypes.c_void_p]
        self.base.RoGetActivationFactory.argtypes = [ctypes.c_void_p] * 3
        try:
            name, text, maker = ctypes.c_void_p(), "Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager", ctypes.c_void_p()
            self.base.WindowsCreateString(text, len(text), ctypes.byref(name))
            code = self.base.RoGetActivationFactory(name, ctypes.byref(guid("{2050c4ee-11a0-57de-aed7-c97c70338245}")), ctypes.byref(maker))
            self.base.WindowsDeleteString(name)
            if code:
                raise NoMedia(f"no media control: {code}")
            self.keep.append(maker)
            manager = _finish(_get(maker, 6), ctypes.c_void_p)
            self.keep.append(manager)
            first, every = _get(manager, 6), _get(manager, 7)
            self.keep += [first, every]
            first, out = self._app(first) if first else None, []
            for i in range(_get(every, 7, w.UINT).value):
                x = ctypes.c_void_p()
                method(every, 6, w.UINT, ctypes.c_void_p)(i, ctypes.byref(x))
                self.keep.append(x)
                out.append({"session": x, "app": self._app(x), **self.now(x)})
            return sorted(out, key=lambda x: x["app"] != first)
        except BaseException:
            self.__exit__()
            raise

    def _app(self, session):
        text = _get(session, 6)
        name = self.base.WindowsGetStringRawBuffer(text, None)
        self.base.WindowsDeleteString(text)
        return name or ""

    def now(self, session):
        info = _get(session, 9)
        can = _get(info, 6)
        try:
            return {"status": _get(info, 7, ctypes.c_int).value, "next": bool(_get(can, 12, ctypes.c_ubyte).value), "previous": bool(_get(can, 13, ctypes.c_ubyte).value)}
        finally:
            release(can, info)

    def do(self, x, what):
        return bool(_finish(_get(x["session"], self.CALL[what]), ctypes.c_ubyte).value)

    def __exit__(self, *_):
        release(*self.keep)
        self.keep = []
        if self.com:
            ole32.CoUninitialize()


# ---- brightness: only the built-in screen of a laptop ----
@contextmanager
def _lcd():
    kernel32.CreateFileW.restype, kernel32.CreateFileW.argtypes = w.HANDLE, [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p, w.DWORD, w.DWORD, w.HANDLE]
    kernel32.DeviceIoControl.argtypes = [w.HANDLE, w.DWORD, ctypes.c_void_p, w.DWORD, ctypes.c_void_p, w.DWORD, ctypes.POINTER(w.DWORD), ctypes.c_void_p]
    h = kernel32.CreateFileW(r"\\.\LCD", 0xC0000000, 3, None, 3, 0, None)
    if h in (None, ctypes.c_void_p(-1).value):
        raise OSError("no built-in screen")
    try:
        yield h
    finally:
        kernel32.CloseHandle(h)


def get_brightness():
    """0 to 100. OSError if the screen can't tell it"""
    with _lcd() as h:
        data, n, plug = (ctypes.c_ubyte * 3)(), w.DWORD(), battery()["plug"]
        if not kernel32.DeviceIoControl(h, 0x230498, None, 0, data, 3, ctypes.byref(n), None):
            raise OSError("this screen has no brightness")
        return data[1] if plug else data[2]


def set_brightness(level):
    """Returns the brightness at the end. Two quick changes can make Windows jump back to the older one: so wait until the new one stays, and set the same value again if not"""
    _write_brightness(level)
    end, since = time.monotonic() + 1.5, None
    while time.monotonic() < end:
        now, t = get_brightness(), time.monotonic()
        if now == level:
            since = since or t
            if t - since > 0.15:
                break
        elif since:                                          # it jumped back
            _write_brightness(level)
            since = None
        time.sleep(0.01)
    return get_brightness()


def _write_brightness(level):
    with _lcd() as h:
        data, n = (ctypes.c_ubyte * 3)(3, level, level), w.DWORD()
        if not kernel32.DeviceIoControl(h, 0x23049C, data, 3, None, 0, ctypes.byref(n), None):
            raise OSError("this screen can't change its brightness")


# ---- information ----
class POWER(ctypes.Structure):
    _fields_ = [("plug", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("level", ctypes.c_ubyte), ("saver", ctypes.c_ubyte), ("left", w.DWORD), ("full", w.DWORD)]


def battery():
    """{"plug": is it on the charger, "level": 0 to 100 or None if there is no battery, "charging"}"""
    p = POWER()
    if not kernel32.GetSystemPowerStatus(ctypes.byref(p)):
        raise ctypes.WinError(ctypes.get_last_error())
    none = p.flag == 255 or p.flag & 128 or p.level > 100
    return {"plug": p.plug == 1, "level": None if none else p.level, "charging": not none and bool(p.flag & 8)}


class MEMORY(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("load", w.DWORD)] + [(x, ctypes.c_uint64) for x in ("total", "free", "a", "b", "c", "d", "e")]


def memory():
    """(bytes in this PC that Windows can use, percent in use, bytes built in)"""
    m, built = MEMORY(), ctypes.c_uint64()
    m.size = ctypes.sizeof(m)
    if not kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        raise ctypes.WinError(ctypes.get_last_error())
    kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(built))
    return m.total, m.load, built.value * 1024 or m.total


def cpu_use(seconds=0.5):
    """Percent of all processors together, measured for a moment"""
    def now():
        t = [ctypes.c_uint64() for _ in range(3)]
        kernel32.GetSystemTimes(*(ctypes.byref(x) for x in t))
        return t[0].value, t[1].value + t[2].value
    a = now()
    time.sleep(seconds)
    b = now()
    return round(100 * (1 - (b[0] - a[0]) / max(1, b[1] - a[1])))


def read_registry(path, name):
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
        return winreg.QueryValueEx(k, name)[0]


def zones():
    """[(the text of Windows with the names of cities, the name of the zone for Python)]"""
    icu, out = ctypes.WinDLL("icu.dll"), []
    root = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Time Zones"
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root) as k:
        for i in range(winreg.QueryInfoKey(k)[0]):
            name = winreg.EnumKey(k, i)
            with winreg.OpenKey(k, name) as z:
                show = winreg.QueryValueEx(z, "Display")[0]
            buffer, error = ctypes.create_unicode_buffer(64), ctypes.c_int(0)
            icu.ucal_getTimeZoneIDForWindowsID(name, len(name), None, buffer, 64, ctypes.byref(error))
            if error.value <= 0 and buffer.value:
                out.append((show, buffer.value))
    return out


def programs():
    """The full paths of all running programs, in small letters"""
    ids, n = (w.DWORD * 4096)(), w.DWORD()
    kernel32.K32EnumProcesses(ids, ctypes.sizeof(ids), ctypes.byref(n))
    out = set()
    for pid in ids[:n.value // 4]:
        h = kernel32.OpenProcess(0x1000, False, pid)
        if h:
            text, size = ctypes.create_unicode_buffer(1024), w.DWORD(1024)
            if kernel32.QueryFullProcessImageNameW(h, 0, text, ctypes.byref(size)):
                out.add(text.value.lower())
            kernel32.CloseHandle(h)
    return out


# ---- the screen ----
def last_input():
    x = (w.UINT * 2)(8)
    user32.GetLastInputInfo(x)
    return x[1]


class _Bitmap(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("wide", w.LONG), ("high", w.LONG), ("planes", w.WORD), ("bits", w.WORD), ("a", w.DWORD * 6)]


def _own_windows():
    """The visible windows of Veronica itself"""
    out = []

    def one(hwnd, _):
        if pid_of(hwnd) == os.getpid() and user32.IsWindowVisible(hwnd):
            out.append(hwnd)
        return True
    user32.EnumWindows(ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)(one), 0)
    return out


class Behind:
    """What is behind the Veronica window, for its glass. The exception to rule (i) in ENGINE_RULES.md: only the place of this one window, never more, only in memory. water.py draws it"""

    def __init__(self, hwnd):
        self.hwnd, self.size, self.gdi = hwnd, None, ctypes.WinDLL("gdi32", use_last_error=True)
        g = self.gdi
        g.CreateCompatibleDC.restype = g.CreateDIBSection.restype = g.SelectObject.restype = ctypes.c_void_p
        g.CreateCompatibleDC.argtypes = g.DeleteDC.argtypes = g.DeleteObject.argtypes = [ctypes.c_void_p]
        g.SelectObject.argtypes = [ctypes.c_void_p] * 2
        g.CreateDIBSection.argtypes = [ctypes.c_void_p, ctypes.c_void_p, w.UINT, ctypes.c_void_p, ctypes.c_void_p, w.DWORD]
        g.BitBlt.argtypes = [ctypes.c_void_p] + [ctypes.c_int] * 4 + [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, w.DWORD]
        user32.GetDC.restype, user32.GetDC.argtypes, user32.ReleaseDC.argtypes = ctypes.c_void_p, [w.HWND], [w.HWND, ctypes.c_void_p]
        self.dc, self.bitmap, self.bits = g.CreateCompatibleDC(None), None, ctypes.c_void_p()

    def hidden(self):
        """Is the window itself left out of pictures? Else it would see itself, again and again. Not possible before Windows 10 2004"""
        user32.SetWindowDisplayAffinity.argtypes, now = [w.HWND, w.DWORD], w.DWORD()
        user32.GetWindowDisplayAffinity.argtypes = [w.HWND, ctypes.c_void_p]
        if user32.GetWindowDisplayAffinity(self.hwnd, ctypes.byref(now)) and now.value == 0x11:
            return True
        return bool(user32.SetWindowDisplayAffinity(self.hwnd, 0x11))

    def take(self):
        """-> (wide, high, the memory with 4 bytes for each point), or None"""
        r = w.RECT()
        if not self.hidden() or not user32.GetWindowRect(self.hwnd, ctypes.byref(r)):
            return None
        wide, high = r.right - r.left, r.bottom - r.top
        if wide < 1 or high < 1:
            return None
        if self.size != (wide, high):
            info, old = _Bitmap(40, wide, -high, 1, 32), self.bitmap
            self.bitmap = self.gdi.CreateDIBSection(None, ctypes.byref(info), 0, ctypes.byref(self.bits), None, 0)
            if not self.bitmap:
                self.size = None
                return None
            self.gdi.SelectObject(self.dc, self.bitmap)
            self.gdi.DeleteObject(old)
            self.size = (wide, high)
        screen = user32.GetDC(None)
        try:
            if not self.gdi.BitBlt(self.dc, 0, 0, wide, high, screen, r.left, r.top, 0x00CC0020):
                return None
        finally:
            user32.ReleaseDC(None, screen)
        self.gdi.GdiFlush()
        return wide, high, (ctypes.c_uint32 * (wide * high)).from_address(self.bits.value)


def picture(path):
    """All screens as a PNG file. Veronica's own window is not in it. Nobody looks at the picture here. Fails if the file exists"""
    import zlib
    gdi = ctypes.WinDLL("gdi32", use_last_error=True)
    for f in ("CreateCompatibleDC", "CreateCompatibleBitmap", "SelectObject"):
        getattr(gdi, f).restype = ctypes.c_void_p
    gdi.CreateCompatibleDC.argtypes = gdi.DeleteDC.argtypes = gdi.DeleteObject.argtypes = [ctypes.c_void_p]
    gdi.CreateCompatibleBitmap.argtypes, gdi.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int], [ctypes.c_void_p] * 2
    gdi.BitBlt.argtypes = [ctypes.c_void_p] + [ctypes.c_int] * 4 + [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, w.DWORD]
    gdi.GetDIBits.argtypes = [ctypes.c_void_p, ctypes.c_void_p, w.UINT, w.UINT, ctypes.c_void_p, ctypes.c_void_p, w.UINT]
    user32.GetDC.restype, user32.GetDC.argtypes, user32.ReleaseDC.argtypes = ctypes.c_void_p, [w.HWND], [w.HWND, ctypes.c_void_p]
    user32.SetThreadDpiAwarenessContext.restype, user32.SetThreadDpiAwarenessContext.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
    user32.SetWindowDisplayAffinity.argtypes = [w.HWND, w.DWORD]
    old = user32.SetThreadDpiAwarenessContext(-4)            # real pixels, also if Windows shows everything bigger
    before_all = {h: (user32.GetWindowDisplayAffinity(w.HWND(h), ctypes.byref(now := w.DWORD())), now.value)[1] for h in _own_windows()}          # the box itself is always left out, for its glass
    mine = [h for h in before_all if user32.SetWindowDisplayAffinity(h, 0x11)]
    screen = dc = bitmap = None
    try:
        if mine:
            dwmapi.DwmFlush(), dwmapi.DwmFlush()
        x, y, wide, high = (user32.GetSystemMetrics(i) for i in (76, 77, 78, 79))
        screen = user32.GetDC(None)
        dc = gdi.CreateCompatibleDC(screen)
        bitmap = gdi.CreateCompatibleBitmap(screen, wide, high)
        before = gdi.SelectObject(dc, bitmap)
        done = gdi.BitBlt(dc, 0, 0, wide, high, screen, x, y, 0x00CC0020 | 0x40000000)
        gdi.SelectObject(dc, before)
        info, data = _Bitmap(40, wide, -high, 1, 24), ctypes.create_string_buffer((wide * 3 + 3) // 4 * 4 * high)
        if not done or gdi.GetDIBits(dc, bitmap, 0, high, data, ctypes.byref(info), 0) != high:
            raise OSError("Windows gives no picture")
    finally:
        for h in mine:
            user32.SetWindowDisplayAffinity(h, before_all[h])
        gdi.DeleteObject(bitmap), gdi.DeleteDC(dc), user32.ReleaseDC(None, screen)
        user32.SetThreadDpiAwarenessContext(old)
    line, raw = (wide * 3 + 3) // 4 * 4, bytearray(data.raw)
    raw[0::3], raw[2::3] = (raw[2::3], raw[0::3]) if line == wide * 3 else (raw[0::3], raw[2::3])
    rows = bytearray()
    for i in range(high):
        row = raw[i * line:i * line + wide * 3]
        if line != wide * 3:
            row[0::3], row[2::3] = row[2::3], row[0::3]
        rows += b"\0" + row
    part = lambda name, body: struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body))
    with open(path, "xb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", wide, high, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(bytes(rows), 1)) + part(b"IEND", b""))


class Display:
    """with Display() as d: d.state is 0 (off), 1 (on), 2 (dark), d.log all changes [(time, state)]"""

    class _Subscribe(ctypes.Structure):
        _fields_ = [("call", ctypes.c_void_p), ("context", ctypes.c_void_p)]

    def __enter__(self):
        self.state, self.log, self.power, self.handle = None, [], ctypes.WinDLL("powrprof"), ctypes.c_void_p()

        def news(_, kind, setting):
            self.state = ctypes.cast(setting + 20, ctypes.POINTER(w.DWORD))[0]
            self.log.append((time.time(), self.state))
            return 0
        self.call = ctypes.WINFUNCTYPE(w.ULONG, ctypes.c_void_p, w.ULONG, ctypes.c_void_p)(news)
        self.sub = self._Subscribe(ctypes.cast(self.call, ctypes.c_void_p), None)
        self.power.PowerSettingRegisterNotification(ctypes.byref(guid("{6FE69556-704A-47A0-8F24-C28D936FDA47}")), 2, ctypes.byref(self.sub), ctypes.byref(self.handle))
        return self

    def __exit__(self, *_):
        self.power.PowerSettingUnregisterNotification(self.handle)


def locked():
    """Is the screen locked? Windows tells it for this session"""
    wts, data, n = ctypes.WinDLL("wtsapi32"), ctypes.c_void_p(), w.DWORD()
    wts.WTSFreeMemory.argtypes = [ctypes.c_void_p]
    if not wts.WTSQuerySessionInformationW(None, -1, 25, ctypes.byref(data), ctypes.byref(n)):
        return None
    try:
        return ctypes.cast(data.value + 16, ctypes.POINTER(w.LONG))[0] == 0
    finally:
        wts.WTSFreeMemory(data)


def _display_off():
    """An own hidden window tells Windows to switch the display off. Returns the window"""
    hwnd = user32.CreateWindowExW(0, "STATIC", "", 0, 0, 0, 0, 0, None, None, None, None)
    user32.DefWindowProcW(hwnd, 0x0112, 0xF170, 2)
    return hwnd


def screen_off():
    """Only the display goes off. A PC with Modern Standby would sleep then: it is kept awake until the user touches the PC. Returns True if Windows says that it is off"""
    import threading

    def keep():
        kernel32.SetThreadExecutionState(0x80000001)
        hwnd = _display_off()
        began = kernel32.GetTickCount() & 0xFFFFFFFF
        while (last_input() - began) % 2 ** 32 > 2 ** 31 or last_input() == began:                 # no key and no mouse since
            time.sleep(1)
        user32.DestroyWindow(hwnd)
        kernel32.SetThreadExecutionState(0x80000000)
    time.sleep(0.7)                                          # the Enter key or the mouse button comes up first
    with Display() as d:
        threading.Thread(target=keep, daemon=True).start()
        end = time.monotonic() + 5
        while time.monotonic() < end and d.state != 0:
            time.sleep(0.05)
        return any(state == 0 for _, state in d.log)


# ---- restart, shut down, sleep ----
def sleep_kind():
    """"standby": Modern Standby, "s3": the classic sleep, None: this PC can't sleep. Hibernate never counts"""
    b = (ctypes.c_ubyte * 200)()                             # SYSTEM_POWER_CAPABILITIES: byte 5 = S3, byte 20 = Modern Standby
    if not ctypes.WinDLL("powrprof").GetPwrCapabilities(b):
        return None
    return "standby" if b[20] else "s3" if b[5] else None


def power_off(to):
    """to: "restart" or "shut down". Fixed text only. /t 0 and no /f: Windows closes no app by force. True: Windows took it"""
    program = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "shutdown.exe")
    return subprocess.run([program, {"restart": "/r", "shut down": "/s"}[to], "/t", "0"], creationflags=0x08000000, capture_output=True, timeout=15).returncode == 0


def sleep_now(kind):
    """Sleeps one second later, in an own thread: so the engine has saved the step before. Never hibernates.
    Modern Standby begins when the display goes off, there is no other function for it"""
    import threading

    def work():
        time.sleep(1)
        if kind == "standby":
            user32.DestroyWindow(_display_off())
        elif kind == "s3":
            ctypes.WinDLL("powrprof").SetSuspendState(0, 0, 0)       # the first 0: not hibernate
    threading.Thread(target=work, daemon=True).start()


# ---- place and size of windows ----
class PLACE(ctypes.Structure):
    _fields_ = [("size", w.UINT), ("flags", w.UINT), ("show", w.UINT), ("small", w.POINT), ("big", w.POINT), ("rect", w.RECT)]


class MONITOR(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("all", w.RECT), ("work", w.RECT), ("flags", w.DWORD)]


def placement(hwnd):
    """[show, flags, the normal place, the place now]: numbers that can be saved"""
    p, r = PLACE(), w.RECT()
    p.size = ctypes.sizeof(p)
    user32.GetWindowPlacement(w.HWND(hwnd), ctypes.byref(p))
    user32.GetWindowRect(w.HWND(hwnd), ctypes.byref(r))
    return [p.show, p.flags, [p.rect.left, p.rect.top, p.rect.right, p.rect.bottom], [r.left, r.top, r.right, r.bottom]]


def put_back(hwnd, old):
    show, flags, normal, now = old
    p = PLACE(0, flags, show if show in (2, 3) else 4, w.POINT(-1, -1), w.POINT(-1, -1), w.RECT(*normal))
    p.size = ctypes.sizeof(p)
    user32.SetWindowPlacement(w.HWND(hwnd), ctypes.byref(p))
    if show not in (2, 3):                                   # also a window that Windows had put on one half of the screen
        user32.SetWindowPos(w.HWND(hwnd), None, now[0], now[1], now[2] - now[0], now[3] - now[1], 0x14)


def _work_area(hwnd):
    user32.MonitorFromWindow.restype, user32.MonitorFromWindow.argtypes = w.HANDLE, [w.HWND, w.DWORD]
    m = MONITOR()
    m.size = ctypes.sizeof(m)
    user32.GetMonitorInfoW(w.HANDLE(user32.MonitorFromWindow(hwnd, 2)), ctypes.byref(m))
    return m.work


def _edges(hwnd):
    """The part that the user sees. Windows 10 and 11 have an invisible border around it"""
    r = w.RECT()
    dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r))
    return r


def arrange(hwnd, side):
    """False: this window has a fixed size"""
    style = user32.GetWindowLongW(hwnd, -16)
    if side == "minimize":
        if not style & 0x20000:
            return False
        user32.ShowWindowAsync(w.HWND(hwnd), 6)
    elif side == "maximize":
        if not style & 0x10000:
            return False
        user32.ShowWindowAsync(w.HWND(hwnd), 3)
        to_front(hwnd)
    else:
        if not style & 0x40000:
            return False
        if user32.IsIconic(hwnd) or user32.IsZoomed(w.HWND(hwnd)):
            user32.ShowWindow(hwnd, 9)
            if user32.IsZoomed(w.HWND(hwnd)):
                user32.ShowWindow(hwnd, 9)
        to_front(hwnd)
        a = _work_area(hwnd)
        half = (a.right - a.left) // 2
        x = a.left if side == "left" else a.left + half
        for _ in range(2):                                   # the second time with the border of the new place
            r, e = w.RECT(), _edges(hwnd)
            user32.GetWindowRect(w.HWND(hwnd), ctypes.byref(r))
            user32.SetWindowPos(w.HWND(hwnd), None, x + r.left - e.left, a.top + r.top - e.top, half + (r.right - r.left) - (e.right - e.left), a.bottom - a.top + (r.bottom - r.top) - (e.bottom - e.top), 0x14)
            time.sleep(0.03)
    end = time.monotonic() + 1.5
    while time.monotonic() < end and not is_arranged(hwnd, side):
        time.sleep(0.02)
    return True


def is_arranged(hwnd, side):
    if side == "minimize":
        return bool(user32.IsIconic(hwnd))
    if side == "maximize":
        return bool(user32.IsZoomed(w.HWND(hwnd)))
    a, e = _work_area(hwnd), _edges(hwnd)
    middle = (a.left + a.right) // 2
    return abs((e.left if side == "left" else e.right) - (a.left if side == "left" else a.right)) < 12 and (side == "left" and e.left < middle or side == "right" and e.right > middle) and abs(e.top - a.top) < 12
