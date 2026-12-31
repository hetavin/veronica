"""Buttons, keys and the mouse wheel for windows_tools.py. UI Automation finds buttons by their names. Never a picture of the screen.
    names(hwnd)            everything that can be clicked in a window: [{"name", "kind", "id", "on"}]. id: the number of UI Automation for exactly this thing
    texts(hwnd)            the texts of a small window
    press_it(hwnd, id)     clicks it without the mouse
    focus(hwnd)            {"kind", "name", "password"} of the thing that gets the keys now, or None if it is in another program
    type_text(text, ok)    ok() is asked before every letter: is the right window still in front? It looks after every letter if it has arrived
    press_keys(keys, ok)   scroll(hwnd, by)"""
import ctypes, re, threading, time
from ctypes import wintypes as w
import win
from win import com, guid, method, release, user32

KIND = {50000: "button", 50002: "box to tick", 50003: "list to open", 50004: "text box", 50005: "link", 50007: "entry", 50011: "menu", 50013: "choice", 50019: "tab", 50024: "entry", 50031: "button", 50029: "entry"}
PRESSED = {50000, 50002, 50005, 50011, 50013, 50019, 50031}                        # a space or enter would press these
WRITE = {50003, 50004, 50016, 50025, 50029, 50030}            # combo, edit, spinner, custom, data item, document
KNOWN = PRESSED | WRITE - {50025} | {50007, 50008, 50015, 50018, 50023, 50024, 50028, 50036}         # lists, trees, tables too. Not here: a pane, a window, a "custom" thing. Behind these a button can hide that nobody can read
AUTOMATION, OLEAUT = "{ff48dba4-60ef-4201-aa87-54103eef594e}", ctypes.WinDLL("oleaut32")
OLEAUT.SysFreeString.argtypes = OLEAUT.SafeArrayDestroy.argtypes = [ctypes.c_void_p]
OLEAUT.SafeArrayGetUBound.argtypes, OLEAUT.SafeArrayGetElement.argtypes = [ctypes.c_void_p, w.UINT, ctypes.c_void_p], [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
user32.GetWindow.restype = user32.GetAncestor.restype = user32.GetLastActivePopup.restype = user32.WindowFromPoint.restype = w.HWND
user32.GetWindow.argtypes = user32.GetAncestor.argtypes = [w.HWND, w.UINT]
user32.GetLastActivePopup.argtypes, user32.WindowFromPoint.argtypes = [w.HWND], [w.POINT]


def _out(obj, number, kind=ctypes.c_void_p, *given):
    out = kind()
    method(obj, number, *([ctypes.c_void_p] if not given else [type(g) for g in given] + [ctypes.c_void_p]))(*given, ctypes.byref(out))
    return out


def _text(obj, number):
    b = _out(obj, number)
    try:
        return ctypes.wstring_at(b.value) if b.value else ""
    finally:
        OLEAUT.SysFreeString(b)


def _number(obj):
    """The runtime id as a list of numbers"""
    a = _out(obj, 4)
    if not a.value:
        return []
    try:
        top, one, out = w.LONG(), ctypes.c_int(), []
        OLEAUT.SafeArrayGetUBound(a, 1, ctypes.byref(top))
        for i in range(top.value + 1):
            OLEAUT.SafeArrayGetElement(a, ctypes.byref(w.LONG(i)), ctypes.byref(one))
            out.append(one.value)
        return out
    finally:
        OLEAUT.SafeArrayDestroy(a)


class _Tree:
    """with _Tree(hwnd) as things: [(element, kind number, name, enabled, off the screen)]"""

    def __init__(self, hwnd):
        self.hwnd, self.keep = hwnd, []

    def __enter__(self):
        self.com = win.ole32.CoInitializeEx(None, 0) >= 0
        try:
            a = ctypes.c_void_p()
            code = win.ole32.CoCreateInstance(ctypes.byref(guid(AUTOMATION)), None, 1, ctypes.byref(guid("{30cbe57d-d9d0-452a-ab13-7ac5ac4825ee}")), ctypes.byref(a))
            if code:
                raise OSError(f"no UI Automation: {code}")
            self.keep.append(a)
            top, ask, every = _out(a, 6, ctypes.c_void_p, w.HWND(self.hwnd)), _out(a, 20), _out(a, 18)
            self.keep += [top, ask, every]
            for p in (30001, 30003, 30005, 30010, 30022):
                method(ask, 3, ctypes.c_int)(p)
            found = ctypes.c_void_p()
            method(top, 8, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(4, every, ask, ctypes.byref(found))
            self.keep.append(found)
            out = []
            for i in range(min(5000, _out(found, 3, ctypes.c_int).value) if found.value else 0):
                x = _out(found, 4, ctypes.c_void_p, ctypes.c_int(i))
                self.keep.append(x)
                out.append((x, _out(x, 53, ctypes.c_int).value, _text(x, 55), bool(_out(x, 60, w.BOOL).value), bool(_out(x, 70, w.BOOL).value)))
            return out
        except BaseException:
            self.__exit__()
            raise

    def __exit__(self, *_):
        release(*reversed(self.keep))
        self.keep = []
        if self.com:
            win.ole32.CoUninitialize()


def _where(x, hwnd):
    """"top left": helps the user if two buttons have the same name"""
    r, a = _out(x, 75, w.RECT), w.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(a))
    part = lambda v, low, high, words: words[min(2, max(0, int(3 * (v - low) / max(1, high - low))))]
    return " ".join(dict.fromkeys((part((r.top + r.bottom) / 2, a.top, a.bottom, ("top", "middle", "bottom")), part((r.left + r.right) / 2, a.left, a.right, ("left", "middle", "right")))))


def names(hwnd):
    with _Tree(hwnd) as things:
        return [{"name": " ".join(name.split()), "kind": KIND[kind], "id": _number(x), "on": on, "where": _where(x, hwnd)} for x, kind, name, on, off in things if kind in KIND and name.strip() and not off]


def texts(hwnd):
    with _Tree(hwnd) as things:
        return " ".join([win.text_of(hwnd, user32.GetWindowTextW)] + [name for _, kind, name, _, off in things if name and not off][:60])


def _pattern(x, number):
    p = ctypes.c_void_p()
    try:
        method(x, 16, ctypes.c_int, ctypes.c_void_p)(number, ctypes.byref(p))
    except OSError:
        return None
    return p if p.value else None


def press_it(hwnd, number, name):
    """False: it is gone or has another name now. A click that opens a window may only come back when that window is closed: after 2 seconds it counts as done"""
    box, over, gate, late = [], threading.Event(), threading.Lock(), []

    def go():
        """Directly before the click: False if press_it() has already said that nothing was pressed"""
        with gate:
            if not late:
                box.append(True)
            return not late

    def work():
        try:
            with _Tree(hwnd) as things:
                for x, kind, title, on, off in things:
                    if kind in KIND and " ".join(title.split()) == name and _number(x) == number:
                        own = _out(x, 36, ctypes.c_void_p).value
                        if kind in (50000, 50002, 50013) and own and "button" in win.text_of(own, user32.GetClassNameW).lower():
                            if not go():                     # a button of an old Windows program: a message that does not wait. Else nobody could read the question window that it opens
                                return
                            user32.PostMessageW(w.HWND(own), 0xF5, 0, 0)
                            return
                        if kind in (50004, 50003, 50029) and not _pattern(x, 10000):
                            if go():
                                method(x, 3)()
                            return
                        for pattern, call in ((10000, 3), (10010, 3), (10015, 3), (10005, 3), (10018, 4)):
                            p = _pattern(x, pattern)
                            if p:
                                if not go():
                                    release(p)
                                    return
                                over.set()
                                try:
                                    method(p, call)()
                                finally:
                                    release(p)
                                return
                        return
        except OSError as e:
            box.append(e)
        finally:
            over.set()
    t = threading.Thread(target=work, daemon=True)
    t.start()
    over.wait(10)
    t.join(2)
    with gate:                                               # from here on the old thread clicks nothing any more
        late.append(True)
    error = next((x for x in box if isinstance(x, OSError)), None)
    if error and True not in box:
        raise error
    return True in box


def _filled(x):
    """Is there already text in it? Only yes or no, the text is not kept"""
    own, n = _out(x, 36, ctypes.c_void_p).value, ctypes.c_size_t()
    if own and user32.SendMessageTimeoutW(w.HWND(own), 0x0E, w.WPARAM(0), w.LPARAM(0), 2, 500, ctypes.byref(n)) and n.value:
        return True
    for number, call in ((10002, 4), (10014, 7)):            # the value, or the whole document
        p = _pattern(x, number)
        if not p:
            continue
        r = None
        try:
            if number == 10002:
                return bool(_text(p, call).strip())
            r, b = _out(p, call), ctypes.c_void_p()
            method(r, 12, ctypes.c_int, ctypes.c_void_p)(50, ctypes.byref(b))
            try:
                return bool(b.value and ctypes.wstring_at(b.value).strip())
            finally:
                OLEAUT.SysFreeString(b)
        except OSError:
            pass
        finally:
            release(*[y for y in (r, p) if y])
    return False


def _before(x, n):
    """The text before the cursor in this thing, at most n letters. None: it does not tell it"""
    p = _pattern(x, 10014)
    if not p:
        return None
    keep, b, moved = [p], ctypes.c_void_p(), ctypes.c_int()
    try:
        keep.append(_out(p, 5))                              # GetSelection: the cursor is an empty selection
        if not keep[-1].value or not _out(keep[-1], 3, ctypes.c_int).value:
            return None
        keep.append(_out(keep[-1], 4, ctypes.c_void_p, ctypes.c_int(0)))
        r = keep[-1]
        method(r, 15, ctypes.c_int, ctypes.c_void_p, ctypes.c_int)(1, r, 0)            # what is marked goes away with the first letter: only the text before it
        method(r, 14, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p)(0, 0, -n, ctypes.byref(moved))
        method(r, 12, ctypes.c_int, ctypes.c_void_p)(-1, ctypes.byref(b))
        return ctypes.wstring_at(b.value) if b.value else ""
    except OSError:
        return None
    finally:
        OLEAUT.SysFreeString(b)
        release(*[y for y in reversed(keep) if y])


class _Gui(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("flags", w.DWORD), ("active", w.HWND), ("focus", w.HWND), ("capture", w.HWND), ("menu", w.HWND), ("move", w.HWND), ("caret", w.HWND), ("rect", w.RECT)]


def _sheet(hwnd):
    """The sheet of Excel and the page of Word take letters, but old Office does not say so"""
    g = _Gui()
    g.size = ctypes.sizeof(g)
    if user32.GetGUIThreadInfo(user32.GetWindowThreadProcessId(w.HWND(hwnd), None), ctypes.byref(g)) and g.focus:
        name = win.text_of(g.focus, user32.GetClassNameW)
        return name if name in ("EXCEL7", "EXCEL6", "_WwG") else None


def focus(hwnd):
    """The thing that gets the keys. None if it does not belong to the program of this window"""
    with com():
        a, x = ctypes.c_void_p(), None
        win.ole32.CoCreateInstance(ctypes.byref(guid(AUTOMATION)), None, 1, ctypes.byref(guid("{30cbe57d-d9d0-452a-ab13-7ac5ac4825ee}")), ctypes.byref(a))
        try:
            x = _out(a, 8)
            kind = _out(x, 21, ctypes.c_int).value
            sheet = _sheet(hwnd)
            old = not re.match(r"Book\d+ - ", win.text_of(hwnd, user32.GetWindowTextW)) if sheet and sheet != "_WwG" else _filled(x)       # Excel does not tell it: a new workbook is called Book1
            return {"kind": kind, "name": _text(x, 23), "password": bool(_out(x, 35, w.BOOL).value), "writes": kind in WRITE or bool(sheet), "known": kind in KNOWN or bool(sheet), "id": _number(x), "button": kind in PRESSED and not sheet, "filled": old, "same": _out(x, 20, ctypes.c_int).value == win.pid_of(hwnd)}
        except OSError:
            return None
        finally:
            release(x, a)


# ---- which window -------------------------------------------------------------------------------------
def waiting(hwnd):
    """The small window that must be answered first, if this window or its app has one, or None"""
    owner = user32.GetWindow(hwnd, 4)
    if owner and not user32.IsWindowEnabled(owner) and user32.IsWindowVisible(owner):
        return hwnd
    if not user32.IsWindowEnabled(hwnd):
        small = user32.GetLastActivePopup(hwnd)
        return small if small and small != hwnd and user32.IsWindowVisible(small) else hwnd
    return None


def tells(hwnd):
    """Has this small window a text that can be read, more than only its buttons?"""
    with _Tree(hwnd) as things:
        return any(kind in (50004, 50020, 50030) and name.strip() and not off for _, kind, name, _, off in things)


def keys_go_to(hwnd):
    """The Windows number of the part that has the keyboard. Much faster than focus(), for the last look before a key"""
    g = _Gui()
    g.size = ctypes.sizeof(g)
    return g.focus if user32.GetGUIThreadInfo(user32.GetWindowThreadProcessId(w.HWND(hwnd), None), ctypes.byref(g)) else None


def is_front(hwnd):
    return user32.GetForegroundWindow() == hwnd


def bring(hwnd, seconds=1.5):
    """In front, and still there a moment later?"""
    end = time.monotonic() + seconds
    while True:
        if is_front(hwnd):
            time.sleep(0.05)
            if is_front(hwnd):
                return True
        elif time.monotonic() > end or not user32.IsWindow(hwnd):
            return False
        else:
            win.to_front(hwnd)
            time.sleep(0.04)


def admin(pid):
    """Does the program have more rights than Veronica? Then Windows throws our keys away"""
    adv, k = ctypes.WinDLL("advapi32"), win.kernel32
    adv.OpenProcessToken.argtypes, adv.GetTokenInformation.argtypes = [w.HANDLE, w.DWORD, ctypes.c_void_p], [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD, ctypes.c_void_p]
    adv.GetSidSubAuthorityCount.restype, adv.GetSidSubAuthorityCount.argtypes = ctypes.POINTER(ctypes.c_ubyte), [ctypes.c_void_p]
    adv.GetSidSubAuthority.restype, adv.GetSidSubAuthority.argtypes = ctypes.POINTER(w.DWORD), [ctypes.c_void_p, w.DWORD]

    def level(process):
        token, data, n = w.HANDLE(), (ctypes.c_void_p * 32)(), w.DWORD()
        if not process or not adv.OpenProcessToken(process, 8, ctypes.byref(token)):
            return 1 << 20                                   # Windows does not even tell it
        ok = adv.GetTokenInformation(token, 25, data, ctypes.sizeof(data), ctypes.byref(n))
        k.CloseHandle(token)
        return adv.GetSidSubAuthority(data[0], adv.GetSidSubAuthorityCount(data[0])[0] - 1)[0] if ok else 1 << 20
    h = k.OpenProcess(0x1000, False, pid)
    try:
        return level(h) > level(k.GetCurrentProcess())
    finally:
        if h:
            k.CloseHandle(h)


# ---- keys and mouse wheel ---------------------------------------------------------------------------
class _Key(ctypes.Structure):
    _fields_ = [("vk", w.WORD), ("scan", w.WORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", ctypes.c_size_t)]


class _Mouse(ctypes.Structure):
    _fields_ = [("x", w.LONG), ("y", w.LONG), ("data", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", ctypes.c_size_t)]


class _Input(ctypes.Structure):
    class _Both(ctypes.Union):
        _fields_ = [("key", _Key), ("mouse", _Mouse)]
    _fields_ = [("kind", w.DWORD), ("u", _Both)]


VK = {"enter": 13, "esc": 27, "tab": 9, "space": 32, "backspace": 8, "delete": 46, "home": 36, "end": 35, "left": 37, "up": 38, "right": 39, "down": 40, "page up": 33, "page down": 34, "plus": 0xBB, "minus": 0xBD, **{f"f{i}": 111 + i for i in range(1, 13)}, **{c: ord(c.upper()) for c in "abcdefghijklmnopqrstuvwxyz0123456789"}}
HOLD = {"ctrl": 0x11, "mod": 0x11, "cmd": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B}
FAR = {46, 36, 35, 37, 38, 39, 40, 33, 34, 0x5B}              # these keys need the "extended" mark


def _send(items):
    a = (_Input * len(items))(*items)
    return user32.SendInput(len(items), a, ctypes.sizeof(_Input)) == len(items)


def _vk(code, up=False):
    x = _Input(1)
    x.u.key = _Key(code, user32.MapVirtualKeyW(code, 0), (2 if up else 0) | (1 if code in FAR else 0), 0, 0)
    return x


def hands_off(seconds=2):
    """Waits until the user holds no key: a held Ctrl would turn letters into commands"""
    end = time.monotonic() + seconds
    while any(user32.GetAsyncKeyState(k) & 0x8000 for k in (0x10, 0x11, 0x12, 0x5B, 0x5C, 0x0D, 1, 2)):
        if time.monotonic() > end:
            return False
        time.sleep(0.01)
    return True


def _letter(c):
    """One letter as a Unicode key, down and up together in one call: it can't stay pressed, no letter has a special meaning, and the keyboard layout and Caps Lock change nothing"""
    items = []
    for unit in memoryview(c.encode("utf-16-le")).cast("H"):
        for up in (0, 2):
            x = _Input(1)
            x.u.key = _Key(0, unit, 4 | up, 0, 0)
            items.append(x)
    return _send(items)


def _plain(text):
    """Line ends and hard spaces look different in each app"""
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\x0b", "\n").replace("\xa0", " ")


class _Reader:
    """Reads the text before the cursor of the thing that gets the keys"""

    def __init__(self, hwnd):
        self.hwnd, self.a, self.x = hwnd, ctypes.c_void_p(), None

    def __enter__(self):
        self.com = win.ole32.CoInitializeEx(None, 0) >= 0
        win.ole32.CoCreateInstance(ctypes.byref(guid(AUTOMATION)), None, 1, ctypes.byref(guid("{30cbe57d-d9d0-452a-ab13-7ac5ac4825ee}")), ctypes.byref(self.a))
        return self

    def __exit__(self, *_):
        release(*[y for y in (self.x, self.a) if y])
        if self.com:
            win.ole32.CoUninitialize()

    def _keys(self):
        """The window that gets the keys"""
        g = _Gui()
        g.size = ctypes.sizeof(g)
        return g.focus if user32.GetGUIThreadInfo(user32.GetWindowThreadProcessId(w.HWND(self.hwnd), None), ctypes.byref(g)) else None

    def _message(self, hwnd, number, a, b):
        """None: it does not answer in half a second"""
        out = ctypes.c_size_t()
        return out.value if user32.SendMessageTimeoutW(w.HWND(hwnd), number, ctypes.c_void_p(a), ctypes.c_void_p(b), 2, 500, ctypes.byref(out)) else None

    def _old(self, hwnd, n):
        """An old text box of Windows does not tell its cursor to UI Automation, but it answers messages"""
        first, last = w.DWORD(), w.DWORD()
        size = self._message(hwnd, 0x0E, None, None)
        if size is None or self._message(hwnd, 0xB0, ctypes.addressof(first), ctypes.addressof(last)) is None:
            return None
        b = ctypes.create_unicode_buffer(size + 1)
        self._message(hwnd, 0x0D, size + 1, ctypes.addressof(b))
        return _plain(b.value[max(0, first.value - n):first.value])

    def read(self, n):
        own = self._keys()
        if own and re.search(r"(?i)(^|\.)edit(\.|$)|^T(Edit|Memo)$", win.text_of(own, user32.GetClassNameW)):
            return self._old(own, n)
        for _ in range(2):                                   # the app may have made a new thing for its text
            try:
                if not self.x:
                    self.x = _out(self.a, 8)
                    if _out(self.x, 20, ctypes.c_int).value != win.pid_of(self.hwnd):
                        return None
                text = _before(self.x, n)
                if text is not None:
                    return _plain(text)
            except OSError:
                pass
            release(*[y for y in (self.x,) if y])
            self.x = None
        return None

    def settle(self):
        """Waits until the app has looked at its messages, at most half a second. False: it is busy"""
        own = self._keys()
        return bool(own) and self._message(own, 0, None, None) is not None


TAIL, SLOW = 40, 0.035                                       # so many letters before the cursor are compared after each letter. SLOW: the pause in an app that can't be read
GAP, WORD = 0.02, 0.045                                      # pauses after a letter, and after a space: then the new Notepad is busy with the word and loses the next letter


def _same(got, want):
    """Does the text before the cursor end like this? got: at most TAIL letters and a few more"""
    return got is not None and (got[-TAIL:] == want[-TAIL:] if len(got) >= TAIL else got == want)


def type_text(text, ok, wait=1.0):
    """Types letter by letter. ok() is asked before every letter: is the right window still in front? The next letter only comes when the one before has arrived.
    (The new Notepad of Windows 11 reads all Unicode keys that wait in its queue as the newest one: "is B" became "BBBB" when it was busy for a moment, and just after a space it can lose a letter. A lost one is sent again.)
    -> (letters sent, "right" | "unknown": this app does not tell its text | what it shows instead)"""
    text, n = text.replace("\r\n", "\n"), 0
    with _Reader(win.user32.GetForegroundWindow()) as r:
        base = r.read(TAIL + 20)
        can, seen = base is not None, False                  # seen: a letter was seen to arrive, so this app can be read
        old = base or ""
        for n, c in enumerate(text):
            if not ok():
                return n, "unknown"
            if not _letter(c):
                return n, "unknown"
            want, got = _plain(old + text[:n + 1]), None
            time.sleep(WORD if c.isspace() else GAP)
            if not can:
                time.sleep(SLOW - GAP)
                r.settle()
                continue
            end, undone = time.monotonic() + wait, False
            before, again = _plain(old + text[:n]), 0
            while True:
                got = r.read(TAIL + 20)
                if _same(got, want):
                    seen = True
                    break
                if not ok() or time.monotonic() > end + 4:
                    break
                if time.monotonic() > end:
                    if not seen or got is None or not _same(got, before) or again == 2:
                        break
                    if r.settle() and _same(r.read(TAIL + 20), before) and ok():          # the app answers and has not got it: lost
                        _letter(c)
                        again, end = again + 1, time.monotonic() + wait
                if seen and not undone and got and len(got) >= min(len(want), TAIL) and _sheet(r.hwnd) == "_WwG" and _corrected(r, got):
                    undone = True                            # Word has changed the text by itself (a big first letter, other quotes): its own Undo takes only that back
                    press_keys("ctrl z", ok)
                time.sleep(0.004)
            if not ok():
                return n + _same(got, want), "unknown"
            if not _same(got, want):
                if seen:
                    break                                    # no more letters into a text that is wrong
                can = False                                  # it does not tell what is typed, for example VS Code
        n += 1 if text else 0
        if not text:
            return 0, "right"
        time.sleep(0.05)
        want, end = _plain(old + text), time.monotonic() + 0.5
        while True:                                          # at the end all of it once more: an app may change a word a moment later
            got = r.read(len(text) + TAIL + 20)
            if got is not None and (got == want or len(got) > len(text) and got.endswith(want[-(len(text) + min(TAIL, len(old))):])):
                return n, "right"
            if time.monotonic() > end:
                break
            time.sleep(0.03)
        base = _plain(old)
        if got is None or not seen and not (got != base and (got.endswith(text[-3:]) or len(base) < TAIL + 20 and got.startswith(base + text[:2]))):          # no typed letter in it: it only tells the names of its parts, like VS Code
            return n, "unknown"
        got = got or ""
        shown = got[len(_plain(old)):] if got.startswith(_plain(old)) else got[-n:]
        return n, "shows " + shown


def _corrected(r, got):
    """Stays it like this for a moment? Then it is not just a letter on its way"""
    time.sleep(0.08)
    return r.read(TAIL + 20) == got


def split_keys(keys):
    """"ctrl shift s" -> ([ctrl, shift], [s]). "page up" is one key"""
    ws = re.sub(r"\bpage (up|down)\b", r"page_\1", keys).split()
    return [x for x in dict.fromkeys(HOLD[k] for k in ws if k in HOLD)], [VK[k.replace("_", " ")] for k in ws if k not in HOLD]


def press_keys(keys, ok):
    hold, rest = split_keys(keys)
    if not ok():
        return False
    items = [_vk(k) for k in hold] + [_vk(k, up) for k in rest for up in (False, True)] + [_vk(k, True) for k in reversed(hold)]
    return _send(items)


def free_place(hwnd):
    """A point of the window that no other window covers, best in the middle"""
    r = w.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    wide, high = r.right - r.left, r.bottom - r.top
    for fy in (0.5, 0.65, 0.35, 0.8):
        for fx in (0.5, 0.3, 0.7, 0.15, 0.85):
            p = w.POINT(int(r.left + wide * fx), int(r.top + high * fy))
            if user32.GetAncestor(user32.WindowFromPoint(p), 2) == hwnd:
                return p
    return None


def scroll(hwnd, by):
    """by: plus is up. 10 is 3 clicks of the mouse wheel. The mouse goes back to its place"""
    p, old = free_place(hwnd), w.POINT()
    if not p:
        return False
    user32.GetCursorPos(ctypes.byref(old))
    user32.SetCursorPos(p.x, p.y)
    try:
        time.sleep(0.02)
        for _ in range(max(1, round(abs(by) * 0.3))):
            if not is_front(hwnd) or user32.GetAncestor(user32.WindowFromPoint(p), 2) != hwnd:
                return False
            x = _Input(0)
            x.u.mouse = _Mouse(0, 0, (120 if by > 0 else -120) & 0xFFFFFFFF, 0x0800, 0, 0)
            _send([x])
            time.sleep(0.01)
        time.sleep(0.05)
    finally:
        user32.SetCursorPos(old.x, old.y)
    return True
