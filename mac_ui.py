"""Windows, buttons and keys on a Mac, with the same functions as ui.py. macOS calls this "Accessibility": the user must allow it once. Never a picture of the screen.
Every key goes with the process id of ONE app (CGEventPostToPid): it can't land in another app, and it can't open Spotlight or another function of macOS itself.
A window has a number here that is only good while Veronica runs. It is never used again for another window."""
import os, re, subprocess, threading, time
import ApplicationServices as A
import Quartz as Q

BUTTONS = {"AXButton": "button", "AXCheckBox": "box to tick", "AXRadioButton": "choice", "AXLink": "link", "AXMenuButton": "menu", "AXDisclosureTriangle": "button", "AXTab": "tab"}
WRITE = {"AXTextField": "text box", "AXTextArea": "text box", "AXSearchField": "text box", "AXComboBox": "list to open"}
KIND = {**BUTTONS, **WRITE, "AXPopUpButton": "list to open"}
KNOWN = {*KIND, "AXList", "AXOutline", "AXTable", "AXRow", "AXCell", "AXStaticText", "AXScrollArea", "AXSlider", "AXBrowser"}         # behind other things a button can hide that nobody can read
CODE = {"enter": 36, "esc": 53, "tab": 48, "space": 49, "backspace": 51, "delete": 51, "home": 115, "end": 119, "left": 123, "right": 124, "down": 125, "up": 126, "page up": 116, "page down": 121, "f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96, "f6": 97, "f7": 98, "f8": 100, "f9": 101, "f10": 109, "f11": 103, "f12": 111}
HOLD = {"cmd": Q.kCGEventFlagMaskCommand, "mod": Q.kCGEventFlagMaskCommand, "ctrl": Q.kCGEventFlagMaskControl, "shift": Q.kCGEventFlagMaskShift, "alt": Q.kCGEventFlagMaskAlternate}
SIGN = {"plus": "+", "minus": "-"}
one, things, windows, numbers = threading.RLock(), {}, set(), [time.time_ns() // 1000]                    # things: {number: the thing of macOS}


def allowed():
    """Has the user allowed "Accessibility" for Veronica?"""
    return bool(A.AXIsProcessTrusted())


def ask_allowed():
    """macOS shows its own window for this permission"""
    return bool(A.AXIsProcessTrustedWithOptions({A.kAXTrustedCheckOptionPrompt: True}))


def allowed_for_a_new_start():
    """A program that runs may still get the old answer. True: a new start of Veronica would have the permission"""
    import home, mac
    try:
        mac.tool(*home.command("window.py", "--may-control"), seconds=60)
        return True
    except (OSError, subprocess.TimeoutExpired):
        return False


def forget_old():
    """Takes Veronica's own entry out of the list "Accessibility". Without a paid signature macOS keeps the entry of the version before, it looks switched on and does not count. Only for the installed app"""
    import home, mac
    if home.FROZEN:
        try:
            mac.tool("/usr/bin/tccutil", "reset", "Accessibility", "io.github.hetavin.veronica")
        except (OSError, subprocess.TimeoutExpired):
            pass


# ---- the things of macOS ----
def number(x):
    """The same thing always gets the same number"""
    with one:
        for n, y in things.items():
            if y == x:
                return n
        if len(things) > 4000:                               # old ones. A number that is gone counts as "not there"
            for n in [n for n in list(things)[:2000] if n not in windows]:
                del things[n]
        numbers[0] += 1
        things[numbers[0]] = x
        return numbers[0]


def keep(some):
    """The windows that were looked at last are never thrown out: a step may use one just now"""
    with one:
        windows.difference_update([n for n in list(windows) if n not in things])
        windows.update(some)
        for n in sorted(windows)[:-500]:
            windows.discard(n)


def get(x, name):
    if x is None:
        return None
    code, value = A.AXUIElementCopyAttributeValue(x, name, None)
    return value if code == 0 else None


def _pid(x):
    code, pid = A.AXUIElementGetPid(x, None) if x is not None else (1, None)
    return pid if code == 0 else None


def front_pid():
    """The app that has the keyboard at this moment, asked from macOS itself. NSWorkspace learns it only a moment later, so after a switch it still names the old app. None: can't say"""
    every = A.AXUIElementCreateSystemWide()
    A.AXUIElementSetMessagingTimeout(every, 0.5)
    return _pid(get(every, "AXFocusedApplication"))


def _app(pid):
    x = A.AXUIElementCreateApplication(pid)
    A.AXUIElementSetMessagingTimeout(x, 1.5)                 # an app that hangs must not stop Veronica
    return x


def _words(value):
    return " ".join(value.split()) if isinstance(value, str) else ""


def is_window(n):
    x = things.get(n)
    return x is not None and A.AXUIElementCopyAttributeValue(x, "AXRole", None)[0] == 0


def is_visible(n):
    return is_window(n) and not get(things[n], "AXMinimized")


def pid_of(n):
    return _pid(things.get(n))


def title(n):
    return _words(get(things.get(n), "AXTitle"))


def owner(n):
    """The window to which a sheet belongs"""
    up = get(things.get(n), "AXParent")
    return number(up) if up is not None and get(up, "AXRole") in ("AXWindow", "AXSheet") else None


def windows_of(pid):
    """The numbers of the windows of one app, the front one first"""
    app = _app(pid)
    first, every = get(app, "AXFocusedWindow"), list(get(app, "AXWindows") or [])
    every = [x for x in [first] if x is not None] + [x for x in every if x != first]
    out = [number(x) for x in every if get(x, "AXRole") in ("AXWindow", "AXSheet")]
    keep(out)
    return out


def front_window(pid):
    x = get(_app(pid), "AXFocusedWindow") if pid else None
    if x is not None:
        keep([number(x)])
    return number(x) if x is not None else (windows_of(pid) or [None])[0] if pid else None


def _name(x):
    """What a person reads on it, and everything else that the app says about it"""
    parts = [_words(get(x, a)) for a in ("AXTitle", "AXDescription")]
    label = get(x, "AXTitleUIElement")
    if label is not None:
        parts.append(_words(get(label, "AXValue")) or _words(get(label, "AXTitle")))
    if get(x, "AXRole") in WRITE:
        parts.append(_words(get(x, "AXPlaceholderValue")))
    return next((p for p in parts if p), ""), " ".join(dict.fromkeys(p for p in [*parts, _words(get(x, "AXHelp"))] if p))


def _tree(n, most=4000, seconds=3):
    """Everything in a window"""
    x = things.get(n)
    stack, end, count = [x] if x is not None else [], time.monotonic() + seconds, 0
    while stack and count < most and time.monotonic() < end:
        x = stack.pop(0)
        count += 1
        yield x, get(x, "AXRole") or ""
        stack += list(get(x, "AXVisibleChildren") if get(x, "AXRole") in ("AXList", "AXTable", "AXOutline") and get(x, "AXVisibleChildren") else get(x, "AXChildren") or [])


def _box(x):
    """(x, y, width, height) on the screen, from the top left"""
    p, s = get(x, "AXPosition"), get(x, "AXSize")
    if p is None or s is None:
        return None
    a, p = A.AXValueGetValue(p, A.kAXValueCGPointType, None)
    b, s = A.AXValueGetValue(s, A.kAXValueCGSizeType, None)
    return (p.x, p.y, s.width, s.height) if a and b else None


def _where(x, n):
    r, a = _box(x), _box(things.get(n))
    if not r or not a:
        return "somewhere"
    part = lambda v, low, size, words: words[min(2, max(0, int(3 * (v - low) / max(1, size))))]
    return " ".join(dict.fromkeys((part(r[1] + r[3] / 2, a[1], a[3], ("top", "middle", "bottom")), part(r[0] + r[2] / 2, a[0], a[2], ("left", "middle", "right")))))


def names(n):
    A.AXUIElementSetAttributeValue(_app(pid_of(n)), "AXManualAccessibility", True)            # a program like VS Code tells its buttons only after this
    out = []
    for x, role in _tree(n):
        if role in KIND and (_box(x) or (0, 0, 0, 0))[2] > 0:
            name, more = _name(x)
            if name:
                out.append({"name": name, "kind": KIND[role], "id": number(x), "on": get(x, "AXEnabled") is not False, "where": _where(x, n), "more": more})
    return out


def texts(n):
    out = [title(n)]
    for x, role in _tree(n, 600, 2):
        out += [t for t in (_words(get(x, "AXValue")) if role == "AXStaticText" else "", _name(x)[1]) if t]
    return " ".join(out[:80])


def press_it(n, which, name):
    """False: it is gone, switched off or has another name now. A click that opens a question may only come back later: after 2 seconds it counts as done"""
    x, out = things.get(which), []
    if x is None or not is_window(which) or get(x, "AXEnabled") is False or _name(x)[0] != name or _pid(x) != pid_of(n):
        return False
    if get(x, "AXRole") in WRITE:
        return A.AXUIElementSetAttributeValue(x, "AXFocused", True) == 0
    t = threading.Thread(target=lambda: out.append(A.AXUIElementPerformAction(x, "AXPress")), daemon=True)
    t.start()
    t.join(2)
    if out and out[0] not in (0, A.kAXErrorCannotComplete):          # CannotComplete: the app has not answered in time, maybe because it shows a question now
        raise OSError(f"the click did not work: {out[0]}")
    return True


# ---- what has the keyboard ----
def cancel(n):
    """Presses the Cancel button of a small window, as the key esc does. A "Save" window belongs partly to macOS itself and does not get our key. False: it has no such button"""
    top = things.get(n)
    x = get(top, "AXCancelButton")
    if x is None:                                            # a "Save" window tells it only by this mark, in every language. macOS 26 has it one level deeper
        inside = get(top, "AXChildren") or []
        x = next((y for y in [*inside, *(z for y in inside for z in get(y, "AXChildren") or [])] if get(y, "AXIdentifier") == "CancelButton" and get(y, "AXRole") == "AXButton"), None)
    return x is not None and get(x, "AXEnabled") is not False and press_it(n, number(x), _name(x)[0])


def _focused(n):
    return get(_app(pid_of(n)), "AXFocusedUIElement")


def _value(x):
    v = get(x, "AXValue")
    return v if isinstance(v, str) else None


def focus(n):
    """The thing that gets the keys. None: it can't be read, or it is not in this window"""
    x = _focused(n)
    if x is None:
        return None
    role, window = get(x, "AXRole") or "", get(x, "AXWindow")
    if window is not None and number(window) not in (n, owner(n)) and number(x) != n:
        return None
    secret = get(x, "AXSubrole") == "AXSecureTextField"
    writes = role in WRITE or role == "AXWebArea" and A.AXUIElementIsAttributeSettable(x, "AXValue", None)[1] is True
    return {"kind": role, "name": _name(x)[0], "password": secret, "writes": writes, "known": role in KNOWN, "id": number(x), "button": role in BUTTONS or role == "AXPopUpButton", "filled": bool((_value(x) or "").strip()), "same": True}


def default_button(n):
    """Enter presses this button, also if the cursor is in a text field: "Delete", "Send". None: there is none"""
    x = get(things.get(n), "AXDefaultButton")
    return {"kind": "AXButton", "name": _name(x)[1], "password": False, "writes": False, "known": True, "id": number(x), "button": True, "filled": False, "same": True} if x is not None and get(x, "AXEnabled") is not False else None


def keys_go_to(n):
    x = _focused(n)
    return number(x) if x is not None else None


def waiting(n):
    """The small window that must be answered first: a sheet, or a dialog of the same app. Or None"""
    x = things.get(n)
    if x is None:
        return None
    if get(x, "AXRole") == "AXSheet" or get(x, "AXModal") is True:
        return n
    for y in get(x, "AXChildren") or []:
        if get(y, "AXRole") == "AXSheet":
            return number(y)
    front = get(_app(pid_of(n)), "AXFocusedWindow")
    return number(front) if front is not None and front != x and get(front, "AXModal") is True else None


def tells(n):
    """Has this small window a text that can be read, more than only its buttons?"""
    return any(role in ("AXStaticText", "AXTextArea") and _words(get(x, "AXValue")) for x, role in _tree(n, 600, 2))


# ---- in front ----
def is_front(n):
    pid = pid_of(n)
    app = _app(pid) if pid else None
    if app is None or get(app, "AXFrontmost") is not True:
        return False
    x = get(app, "AXFocusedWindow")
    return x is not None and (number(x) == n or number(x) == owner(n) or owner(number(x)) == n)


def bring(n, seconds=2.0):
    end = time.monotonic() + seconds
    while True:
        if is_front(n):
            time.sleep(0.05)
            if is_front(n):
                return True
        elif time.monotonic() > end or not is_window(n):
            return False
        else:
            x = things[n]
            if get(x, "AXMinimized"):
                A.AXUIElementSetAttributeValue(x, "AXMinimized", False)
            A.AXUIElementPerformAction(things.get(owner(n), x), "AXRaise")
            A.AXUIElementSetAttributeValue(_app(pid_of(n)), "AXFrontmost", True)
            time.sleep(0.08)


def hide(pid, yes):
    """Like cmd + H. False: it was so already, or it does not work"""
    app = _app(pid)
    return bool(get(app, "AXHidden")) != yes and A.AXUIElementSetAttributeValue(app, "AXHidden", yes) == 0


def admin(pid):
    """Does the program belong to another user, for example root?"""
    try:
        os.kill(pid, 0)
        return False
    except PermissionError:
        return True
    except OSError:
        return False


# ---- keys ----
def hands_off(seconds=2):
    """Waits until the user holds no special key and no mouse button"""
    end, held = time.monotonic() + seconds, sum(set(HOLD.values()))
    while Q.CGEventSourceFlagsState(Q.kCGEventSourceStateHIDSystemState) & held or any(Q.CGEventSourceButtonState(Q.kCGEventSourceStateHIDSystemState, b) for b in (0, 1)):
        if time.monotonic() > end:
            return False
        time.sleep(0.01)
    return True


def _event(code, down, flags, text=None):
    e = Q.CGEventCreateKeyboardEvent(None, code, down)
    if text is not None:
        Q.CGEventKeyboardSetUnicodeString(e, len(text.encode("utf-16-le")) // 2, text)
    Q.CGEventSetFlags(e, flags)                              # exactly these: a key that the user holds changes nothing
    return e


def _letter(pid, c):
    for down in (True, False):
        Q.CGEventPostToPid(pid, _event(0, down, 0, c))


US = {c: i for i, c in enumerate("asdfhgzxcv\0bqweryt123465=97-80]ou[ip\0lj'k;\\,/nm.") if c != "\0"} | {"`": 50}          # the places of the keys on a keyboard of the USA


def _read_keys():
    """{letter: its key} on the keyboard of this user. ONLY in the main thread: in another one macOS ends the whole program"""
    from AppKit import NSEvent
    out = {}
    for code in range(50):
        e = NSEvent.eventWithCGEvent_(Q.CGEventCreateKeyboardEvent(None, code, True))
        if e is not None and e.charactersIgnoringModifiers():
            out.setdefault(str(e.charactersIgnoringModifiers()), code)
    return out


def _code(c):
    """The key on which this letter is. Asked again each time, because the user can change the keyboard. None: it is not there, or nobody can tell"""
    import mac
    keys = mac.in_main(_read_keys)
    return (US if keys is None else keys).get(c)


def split_keys(keys):
    """"cmd shift s" -> (its flags, [the keys]). A key that a Mac does not have: no keys"""
    ws = [k.replace("_", " ") for k in re.sub(r"\bpage (up|down)\b", r"page_\1", keys).split()]
    flags = 0
    for k in ws:
        flags |= HOLD.get(k, 0)
    rest = []
    for k in ws:
        if k not in HOLD:
            c = SIGN.get(k, k)
            code = CODE[k] if k in CODE else _code(c)
            if code is None and c == "+":                    # on most keyboards it is shift and the key "="
                code, flags = _code("="), flags | HOLD["shift"]
            if code is None and flags & (HOLD["cmd"] | HOLD["ctrl"]):        # a keyboard with other letters, for example Hindi or Russian: macOS takes the place of the key
                code = US.get(c)
            rest.append(code)
    return flags, rest if rest and None not in rest and "win" not in ws else []


def press_keys(n, keys, ok):
    flags, rest = split_keys(keys)
    pid = pid_of(n)
    if not rest or not pid or not ok():
        return False
    for code in rest:
        for down in (True, False):
            Q.CGEventPostToPid(pid, _event(code, down, flags))
    return True


TAIL = 40
SMART = str.maketrans({"\u201c": '"', "\u201d": '"', "\u201e": '"', "\u2018": "'", "\u2019": "'", "\u201a": "'"})


def _alike(got, want):
    """macOS itself makes "hello" to "Hello" and straight quotes to round ones while somebody types. That is no lost letter"""
    return got is not None and got.translate(SMART).casefold() == want.translate(SMART).casefold()


def _before(x, most):
    """The text before the cursor, or None: it does not tell it. macOS counts like UTF-16"""
    value, place = _value(x), get(x, "AXSelectedTextRange")
    if value is None or place is None or get(x, "AXSubrole") == "AXSecureTextField":
        return None
    good, r = A.AXValueGetValue(place, A.kAXValueCFRangeType, None)
    if not good:
        return None
    at = r.location if hasattr(r, "location") else r[0]
    return value.encode("utf-16-le")[:2 * at].decode("utf-16-le", "ignore").replace("\xa0", " ")[-most:]


def type_text(n, text, ok, wait=1.0):
    """Letter by letter, only to the app of this window. ok() is asked before every letter. The next one comes when the one before has arrived
    -> (letters sent, "right" | "unknown": this app does not tell its text | "shows ..." what stands there instead)"""
    pid, x = pid_of(n), _focused(n)
    old, seen = _before(x, TAIL + 20), False
    can, old, got = old is not None, old or "", None
    if not text:
        return 0, "right"
    for i, c in enumerate(text):
        if not ok() or _focused(n) != x:                     # another field has the cursor now
            return i, "unknown"
        _letter(pid, c)
        time.sleep(0.02 if can else 0.035)
        want, end = (old + text[:i + 1])[-TAIL:], time.monotonic() + wait
        while can:
            got = _before(x, TAIL + 20)
            if got is not None and _alike(got[-TAIL:], want):
                seen = True
                break
            if time.monotonic() > end or not ok():
                if seen or not ok():
                    return i + 1, "shows " + ((got or "")[len(old):] if (got or "").startswith(old) else (got or "")[-(i + 1):]) if ok() else "unknown"
                can = False                                  # it does not tell what is typed
            else:
                time.sleep(0.005)
    if not can:
        return len(text), "unknown"
    time.sleep(0.15)                                         # an app may change a word a moment later
    got = _before(x, len(text) + TAIL + 20)
    return len(text), "right" if got is not None and _alike(got[-(len(text) + min(TAIL, len(old))):], (old + text)[-(len(text) + min(TAIL, len(old))):]) else "shows " + (got or "")[-len(text):]


def scroll(n, by):
    """by: plus is up. The mouse goes back to its place"""
    a = _box(things.get(n))
    if not a:
        return False
    old, every, spot = Q.CGEventGetLocation(Q.CGEventCreate(None)), A.AXUIElementCreateSystemWide(), None
    for fy in (0.5, 0.65, 0.35, 0.8):
        for fx in (0.5, 0.3, 0.7):
            p = (a[0] + a[2] * fx, a[1] + a[3] * fy)
            if spot is None and _pid(A.AXUIElementCopyElementAtPosition(every, *p, None)[1]) == pid_of(n):
                spot = p
    if spot is None:
        return False
    Q.CGWarpMouseCursorPosition(spot)
    try:
        time.sleep(0.03)
        for _ in range(max(1, round(abs(by) * 0.3))):
            if not is_front(n) or _pid(A.AXUIElementCopyElementAtPosition(every, *spot, None)[1]) != pid_of(n):
                return False
            Q.CGEventPost(Q.kCGHIDEventTap, Q.CGEventCreateScrollWheelEvent(None, Q.kCGScrollEventUnitLine, 1, 3 if by > 0 else -3))
            time.sleep(0.01)
        time.sleep(0.05)
    finally:
        Q.CGWarpMouseCursorPosition(old)
    return True


# ---- place and size ----
def _set(x, name, kind, value):
    return A.AXUIElementSetAttributeValue(x, name, A.AXValueCreate(kind, value)) == 0


def _room(x):
    """The part of the screen without the menu bar and the Dock, from the top left"""
    from AppKit import NSScreen
    screens, r = NSScreen.screens(), _box(x) or (0, 0, 0, 0)
    high, middle = screens[0].frame().size.height, (r[0] + r[2] / 2, r[1] + r[3] / 2)
    out = []
    for s in screens:
        f, v = s.frame(), s.visibleFrame()
        top = high - f.origin.y - f.size.height
        out.append((not (f.origin.x <= middle[0] < f.origin.x + f.size.width and top <= middle[1] < top + f.size.height), (v.origin.x, high - v.origin.y - v.size.height, v.size.width, v.size.height)))
    return min(out)[1]


def placement(n):
    x = things.get(n)
    return [bool(get(x, "AXMinimized")), list(_box(x) or ())]


def put_back(n, old):
    x, (small, r) = things[n], old
    _small(x, bool(small))
    if len(r) == 4:
        _move(x, r)


def _small(x, yes):
    """Into the Dock or back, and waits until the window is there"""
    if bool(get(x, "AXMinimized")) == yes:
        return True
    good, end = A.AXUIElementSetAttributeValue(x, "AXMinimized", yes) == 0, time.monotonic() + 3
    while good and bool(get(x, "AXMinimized")) != yes and time.monotonic() < end:
        time.sleep(0.05)
    time.sleep(0.3)                                          # the picture still moves
    return good


def _move(x, r):
    for _ in range(2):                                       # a window near the edge first takes a smaller size
        _set(x, "AXPosition", A.kAXValueCGPointType, Q.CGPointMake(r[0], r[1]))
        _set(x, "AXSize", A.kAXValueCGSizeType, Q.CGSizeMake(r[2], r[3]))
        time.sleep(0.05)


def _goal(x, side):
    a = _room(x)
    return a if side == "maximize" else (a[0] + (a[2] / 2 if side == "right" else 0), a[1], a[2] / 2, a[3])


def arrange(n, side):
    """False: this window has a fixed size"""
    x = things[n]
    if side == "minimize":
        return _small(x, True)
    if A.AXUIElementIsAttributeSettable(x, "AXSize", None)[1] is not True:
        return False
    _small(x, False)
    _move(x, _goal(x, side))
    end = time.monotonic() + 1.5
    while time.monotonic() < end and not is_arranged(n, side):
        time.sleep(0.05)
    return True


def is_arranged(n, side):
    x = things.get(n)
    if side == "minimize":
        return bool(get(x, "AXMinimized"))
    r, g = _box(x), _goal(x, side)
    return bool(r) and abs(r[0] - g[0]) < 25 and abs(r[1] - g[1]) < 25 and abs(r[2] - g[2]) < 60
