"""The rule of the user (prompt 11): tests never use the real apps of the user or their files, only test copies.
guard() is switched on by test_windows.py and test_window.py, so by every test with real tools:
    win.windows()   shows only windows of programs in the folder test_real, and of programs that a test has started itself (PIDS)
    win.start()     starts only programs in test_real, and "notepad" as a copy of the classic Notepad. Every other start is only noted in BLOCKED
    win.reveal()    only noted
    switches.switch(), win.sleep_now(), pages of ms-settings: only what a test puts into ALLOW. win.power_off(): never, only noted
    Windows._aim()  the window for keys and clicks: only a test window
Not guarded: volume, brightness, screenshots into test_real, and the Recycle Bin (only own test things)"""
import ctypes, os, shutil, time
from pathlib import Path
import win

BOX = Path(__file__).resolve().parent / ("test_real" + os.environ.get("MINDSYNC_TEST", ""))          # MINDSYNC_TEST: another name, so that two tests can run at the same time
COPY, PIDS, BLOCKED, real = BOX / "notepad" / "notepad.exe", set(), [], {}
ALLOW = set()                                               # what one test may really do: "wifi", "microphone", ... "settings" (pages of Windows), "sleep", "excel". Restart and shut down: never


def links_blocked():
    """VS Code protects its programs against folder links (redirection trust), and a test that starts from there inherits it. Then every link gives error 448, so nothing about links can be tested. MindSync itself, started by the user, has no such protection"""
    k, v = ctypes.WinDLL("kernel32"), ctypes.c_uint32()
    k.GetCurrentProcess.restype, k.GetProcessMitigationPolicy.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_size_t]
    if k.GetProcessMitigationPolicy(k.GetCurrentProcess(), 16, ctypes.byref(v), 4) and v.value & 1:
        print("   NOT TESTED HERE: folder links, this test was started from VS Code. Start it with a double click on test_all.bat")
        return True
    return False


def mine(path, pid):
    if "notepad" in ALLOW and Path(str(path or "")).name.lower() == "notepad.exe":     # the real one: test_full.py --notepad opens it and never types
        return True
    return "excel" in ALLOW and str(path or "").lower().endswith("\\excel.exe") or pid == os.getpid() or pid in PIDS or str(path or "").lower().startswith(str(BOX).lower() + os.sep)


def guard():
    if real:
        return
    import switches, windows_tools
    real.update(switch=switches.switch, sleep=win.sleep_now, power=win.power_off, windows=win.windows, start=win.start, reveal=win.reveal, aim=windows_tools.Windows._aim)

    def start(target, args=None):
        target = str(COPY) if target.endswith("MindSyncTestNotepad") else target
        if target.startswith("ms-settings:") and "settings" in ALLOW or "excel" in ALLOW and "excel.exe" in target.lower():
            return real["start"](target, args)
        if "notepad" in ALLOW and "notepad" in target.lower():
            return real["start"](target, args)
        if mine(target, 0) and Path(target).suffix.lower() == ".exe":
            return real["start"](target, args)
        BLOCKED.append(target)
        return 1 if target.startswith("shell:") else 0       # an app: "not installed". A file: as if it was opened

    def aim(self):
        hwnd = real["aim"](self)
        pid = windows_tools.pid_of(hwnd) if hwnd else 0
        run = hwnd and win.text_of(hwnd, win.user32.GetClassNameW) == "#32770" and Path(win.process(pid)[0] or "").name.lower() == "explorer.exe"            # the Run box: the engine must refuse it
        return hwnd if hwnd and (run or mine(win.process(pid)[0], pid)) else None
    switches.switch = lambda name, on: real["switch"](name, on) if name in ALLOW else BLOCKED.append(f"{name} {on}") or False
    win.sleep_now = lambda kind: real["sleep"](kind) if "sleep" in ALLOW else BLOCKED.append(f"sleep {kind}")
    win.power_off = lambda to: BLOCKED.append(to) or True
    win.windows = lambda *a, **k: [x for x in real["windows"](*a, **k) if mine(x["path"], x["pid"])]
    win.open_with = lambda app, path: BLOCKED.append(f"{app} {path}") or 1
    win.start, win.reveal, windows_tools.Windows._aim = start, lambda path: BLOCKED.append(str(path)) or True, aim


def use_copy(w):
    """"notepad" is the copy of the classic Notepad for these real tools"""
    if not COPY.exists():
        for part in ("notepad.exe", "en-US/notepad.exe.mui"):
            (COPY.parent / part).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(Path(r"C:\Windows") / part, COPY.parent / part)
    for a in w._list():
        if a["name"] == "Notepad":
            a["id"], a["target"] = "MindSyncTestNotepad", str(COPY)


def notepads():
    return [x for x in win.windows() if x["path"].lower() == str(COPY).lower()]


def note_text(hwnd):
    """The real text in a Notepad, asked from its text boxes"""
    found, out = [], []

    def one(h, _):
        if win.text_of(h, win.user32.GetClassNameW) == "Edit":
            found.append(h)
        return True
    win.user32.EnumChildWindows(win.w.HWND(hwnd), ctypes.WINFUNCTYPE(win.w.BOOL, win.w.HWND, win.w.LPARAM)(one), 0)
    win.user32.SendMessageW.argtypes = [win.w.HWND, win.w.UINT, win.w.WPARAM, ctypes.c_void_p]
    for h in found:
        b = ctypes.create_unicode_buffer(100000)
        win.user32.SendMessageW(h, 0x0D, 100000, ctypes.cast(b, ctypes.c_void_p))
        out.append((h, b.value))
    return out


def end_notepad():
    """Closes the copy without saving. True: it is gone"""
    for x in notepads():
        for h, _ in note_text(x["hwnd"]):
            win.user32.SendMessageW(h, 0xB9, 0, None)        # "nothing has changed"
        win.user32.PostMessageW(win.w.HWND(x["hwnd"]), 0x10, 0, 0)
        end = time.time() + 3
        while time.time() < end and win.user32.IsWindow(x["hwnd"]):
            time.sleep(0.05)
        if win.user32.IsWindow(x["hwnd"]):                   # a question window is open in it. It is the copy of this test
            os.kill(x["pid"], 9)
            time.sleep(0.3)
    return not notepads()
