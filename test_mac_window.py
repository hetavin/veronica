"""python test_mac_window.py      The window on a Mac, with pretend tools: the box, a question, who may answer it, the keys, the lock for one Veronica, start at sign-in, sounds. For the Macs of GitHub.
It sends keys only to itself. What it can't test: a person who presses a real key. That needs a real Mac."""
import faulthandler, os, shutil, subprocess, sys, tempfile, threading, time, uuid
from pathlib import Path
import mac, mac_rings
from pretend import Pretend
from runner import Runner
from test_count import Count
from test_translate import Script, ready, says
from window import App

count = Count("mac window")
ok = count.ok
BOX = Path(tempfile.mkdtemp(prefix="test_mac_window_", dir=Path(__file__).resolve().parent))
DELETE = lambda: says(ready(("fs.pick", {"query": "old"}), ("fs.delete", {"path": "{{steps.s1.output.path}}"})))


class Hands:
    def __init__(self, app):
        self.app = app

    def do(self, fn):
        """In the thread of the window"""
        out, over = [], threading.Event()

        def work():
            try:
                out.append(fn())
            except Exception as e:
                out.append(e)
            over.set()
        self.app.news.put(("call", work))
        if not over.wait(15):
            raise RuntimeError("the window does not answer")
        if isinstance(out[0], Exception):
            raise out[0]
        return out[0]

    def until(self, what, seconds=8):
        end = time.time() + seconds
        while time.time() < end:
            if self.do(what):
                return True
            time.sleep(0.05)
        return False

    def command(self, text):
        self.do(lambda: (self.app.box.setText(text), self.app.enter()))


def keys(text, how="pid"):
    """Keys that a program makes. text: letters, "\\r" is Enter"""
    import Quartz as Q
    from AppKit import NSApplication, NSEvent
    for c in text:
        for down in (True, False):
            if how == "own":                                 # an event that never was a key of macOS
                e = NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(10 if down else 11, (0, 0), 0, mac.tick() / 1000, NSApplication.sharedApplication().keyWindow().windowNumber() if NSApplication.sharedApplication().keyWindow() else 0, None, c, c, False, 36 if c == "\r" else 0)
                NSApplication.sharedApplication().postEvent_atStart_(e, False)
                continue
            e = Q.CGEventCreateKeyboardEvent(Q.CGEventSourceCreate(Q.kCGEventSourceStateHIDSystemState), 36 if c == "\r" else 0, down)
            if c != "\r":
                Q.CGEventKeyboardSetUnicodeString(e, 1, c)
            Q.CGEventPostToPid(os.getpid(), e) if how == "pid" else Q.CGEventPost(Q.kCGHIDEventTap, e)
        time.sleep(0.02)


def window(app, h):
    old = app.p.box / "old.txt"
    ok(h.until(lambda: app.ready and not app.busy, 30), "ready")
    ok(h.do(app.is_shown) and h.until(lambda: mac.front() == app.hwnd()), "the box is in front and has the keyboard")
    ok(h.do(lambda: app.root.width() > 200 and app.root.height() > 40), "it has a size")
    # control: do keys of a program arrive at all? Else the checks below would say nothing
    arrives = {}
    for how in ("pid", "own", "tap"):
        h.do(lambda: app.box.setText(""))
        h.do(lambda: keys("ab", how)) if how == "own" else keys("ab", how)
        arrives[how] = h.until(lambda: app.typed() == "ab", 2)
    print("   keys of a program arrive in the box without a question:", arrives)
    ok(any(arrives.values()), "at least one way must arrive, or the next checks are worth nothing")

    def asked():
        h.command("delete old")
        good = h.until(lambda: app.question and app.seen is not None)
        time.sleep(1.3)
        return good
    ok(asked() and h.do(lambda: app.question.full and app.card_text.startswith("Delete")), "it asks, with the full yes")
    ok(h.do(lambda: "Trash" in app.hint.text()), "the grey line")
    for how in ("pid", "own", "tap"):
        h.do(lambda: keys("yes\r", how)) if how == "own" else keys("yes\r", how)
        time.sleep(0.5)
        ok(h.do(lambda: bool(app.question)) and old.exists() and h.do(app.typed) == "", f"keys of a program ({how}) are no answer: {h.do(app.typed)!r}")
    h.do(lambda: app.box.setText("yes"))
    ok(h.do(app.typed) == "" and old.exists(), "a text that a program puts in is thrown away")
    from PySide6.QtGui import QInputMethodEvent, QKeySequence, QGuiApplication
    def ime():
        e = QInputMethodEvent()
        e.setCommitString("yes")
        app.box.inputMethodEvent(e)
    h.do(ime)
    ok(h.do(app.typed) == "", "dictation is no answer")
    h.do(lambda: app.type_answer("no"))
    ok(h.until(lambda: not app.question and not app.busy) and old.exists(), "no means no")
    # the way of a real key: what macOS would say about a keyboard is put in here
    real = mac.key_event
    for name, change, want in (("a real key", {"real": True}, True), ("a real key that is too old", {"real": True, "time": 0}, False), ("no origin", {"real": False}, False)):
        ok(asked(), "asks again")
        mac.key_event = lambda p: (k := real(p)) and {**k, **change}
        h.do(lambda: keys("yes\r", "own"))
        gone = h.until(lambda: not app.question and not app.busy, 3)
        mac.key_event = real
        ok(gone == want and old.exists() != want, f"{name}: done {gone}")
        if not gone:
            h.do(lambda: app.type_answer("no"))
            h.until(lambda: not app.question and not app.busy)
        elif not old.exists():
            old.write_text("again")

    def broken(p):
        raise ValueError("x")
    ok(asked(), "asks again")
    mac.key_event = broken
    h.do(lambda: keys("yes\r", "own"))
    time.sleep(0.5)
    mac.key_event = real
    ok(h.do(lambda: bool(app.question)) and old.exists(), "a key that can't be checked is no answer")
    h.do(lambda: app.type_answer("no"))
    h.until(lambda: not app.question and not app.busy)
    # opened again in the Finder: macOS tells it with an Apple event (H13 of BUGS.md)
    def again():
        from Foundation import NSAppleEventDescriptor
        me = NSAppleEventDescriptor.currentProcessDescriptor()
        NSAppleEventDescriptor.appleEventWithEventClass_eventID_targetDescriptor_returnID_transactionID_(0x61657674, 0x72617070, me, -1, 0).sendEventWithOptions_timeout_error_(1, 5, None)
    count_before = len(app.shown)
    h.do(again)
    ok(h.until(lambda: len(app.shown) == count_before + 1), f"opened again: it is told {len(app.shown) - count_before} times")
    # hide, come back without the keyboard, the settings page
    h.do(app.hide)
    ok(not h.do(app.is_shown) and h.until(lambda: mac.front_pid() != os.getpid(), 4), "closed: another app has the keyboard")
    h.do(lambda: app._on_ring(("alarm", "Your alarm is ringing.")))
    time.sleep(0.7)
    ok(h.do(app.is_shown) and h.do(lambda: mac.front_pid()) != os.getpid(), "an alarm shows the box and does not take the keyboard")
    h.do(app.stop_ringing)
    h.do(app.show)
    h.do(app.show_settings)
    ok(h.do(lambda: app.settings_window is not None and app.office_button.isHidden()), "the settings, without the Office rule")
    h.do(lambda: app._page_end())
    h.do(lambda: app.root.grab().save(str(BOX / "box.png")))


def with_app(test):
    home = BOX / "home"
    p = Pretend(home / "files")
    (p.box / "old.txt").write_text("old")
    app = App(home, True, 60, lambda a: Runner(Script(*[DELETE() for _ in range(9)]), home / "engine", a._ask, lambda e: a.news.put(("event", e)), a.wait, tools=p.tools, front=a.before), "Veronica test", tray=True)
    app.p = p
    error = [RuntimeError("the window ended before the test")]

    def work():
        try:
            h = Hands(app)
            h.do(app.show)
            test(app, h)
            error.clear()
        except Exception as e:
            import traceback
            traceback.print_exc()
            error[:] = [e]
        app.news.put(("call", app.end))
    taken, shown = [], []
    app.shown = shown
    lock = mac.only_one("Veronica test " + home.parent.name, home)
    ok(lock, "the first one runs")
    mac.listen(lock, lambda: shown.append(1), lambda: taken.append(1), lambda: shown.append("keys"))
    ok(not taken, "ctrl + option + space is mine")
    r = subprocess.run([sys.executable, "-c", "import sys, mac; sys.exit(mac.only_one(sys.argv[1], sys.argv[2]) is not None)", "Veronica test " + home.parent.name, str(home)])
    ok(r.returncode == 0, "a second one does not start")
    ok(app.tray.ok, "the icon in the menu bar")
    threading.Thread(target=work, daemon=True).start()
    app.run()
    ok(shown[:1] == [1], f"the first one is told: {shown}")
    ok(not error, f"the window: {error}")


def others():
    file = BOX / "agent.plist"
    c = mac_rings.start_command(BOX / "home")
    ok(not mac_rings.signs_in(c, file), "no start at sign-in")
    mac_rings.sign_in(True, c, file)
    ok(mac_rings.signs_in(c, file) and not mac_rings.signs_in(c + ["x"], file) and "--hidden" in c, "start at sign-in")
    ok(subprocess.run(["/usr/bin/plutil", "-lint", str(file)], capture_output=True).returncode == 0, "macOS can read it")
    mac_rings.sign_in(False, c, file), mac_rings.sign_in(False, c, file)
    ok(not file.exists(), "off again")
    before = set(subprocess.run(["/usr/bin/pgrep", "afplay"], capture_output=True, text=True).stdout.split())
    mac_rings.sound("alarm")
    time.sleep(0.5)
    ok(set(subprocess.run(["/usr/bin/pgrep", "afplay"], capture_output=True, text=True).stdout.split()) - before, "the alarm plays")
    mac_rings.quiet()
    time.sleep(0.5)
    ok(not set(subprocess.run(["/usr/bin/pgrep", "afplay"], capture_output=True, text=True).stdout.split()) - before, "and stops")


if __name__ == "__main__":
    faulthandler.dump_traceback_later(180, exit=True)               # it hangs: say where, and end
    mac_rings.SERVICE = f"Veronica test {uuid.uuid4().hex[:8]}"
    try:
        others()
        with_app(window)
    finally:
        from test_mac import forget
        forget()
        shutil.rmtree(BOX, ignore_errors=True)
    sys.exit(bool(count.end()))
