"""The cursor stays in the command box after every command. REAL keys and mouse clicks, the real model, real tools, a copy of Notepad and an own test window in test_real.
python test_cursor.py            10 rounds: open notepad, type hello, press enter (asks), all typed one after another without touching the window. Then: a click into another app, a question of a later plan, Esc, X, a late window, Windows refuses
Waits until nobody has used the PC for 20 seconds (at most 60 s, or --wait 600)"""
import ctypes, statistics, sys, threading, time
from test_count import Count
import test_apps, test_copies, test_look as look, test_windows, try_folder, ui, win
from test_window import Hands, nobody, with_app

count = Count("cursor")
ok = count.ok
u = win.user32


class Typist(Hands):
    """Types only where the keyboard is now. It never brings a window to the front"""

    def mine(self):
        return u.GetForegroundWindow() == self.app.hwnd()

    def raw(self, text, hwnd):
        for c in text:
            if u.GetForegroundWindow() != hwnd:
                raise RuntimeError(f"another window is in front, no key is sent: {win.text_of(u.GetForegroundWindow(), u.GetWindowTextW)!r}")
            k = {" ": 0x20, "\n": 0x0D, "\x1b": 0x1B}.get(c, ord(c.upper()))
            u.keybd_event(k, 0, 0, 0), u.keybd_event(k, 0, 2, 0)
            time.sleep(0.03)
        time.sleep(0.1)

    def say(self, text):
        self.raw(text + "\n", self.app.hwnd())

    def back(self, seconds=4):
        """ms until the cursor is in the command box again, then it must stay there. None: it did not"""
        begin = time.perf_counter()
        if not self.until(lambda: self.mine() and self.app.focus() == "box", seconds):
            return None
        ms = round((time.perf_counter() - begin) * 1000)
        end = time.time() + 0.8
        while time.time() < end:
            if not self.mine():                              # a window came a moment later: also then it comes back
                time.sleep(0.15)
                if not self.mine():
                    return None
            time.sleep(0.02)
        return ms if self.do(self.app.focus) == "box" else None

    def click_on(self, hwnd, ms=50):
        old, p = win.w.POINT(), ui.free_place(hwnd)
        u.GetCursorPos(ctypes.byref(old))
        u.SetCursorPos(p.x, p.y)
        u.mouse_event(2, 0, 0, 0, 0), time.sleep(ms / 1000), u.mouse_event(4, 0, 0, 0, 0)
        time.sleep(0.3)
        u.SetCursorPos(old.x, old.y)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    home = test_copies.BOX
    if home.exists():
        sys.exit("test_real exists already")
    home.mkdir()

    def make(a):
        try_folder.make(home / "files")
        a.starts = [str(home / "files")]
        r = a._make(a)
        a.windows.roots = [home / "files"]
        test_copies.use_copy(a.windows)
        return r
    app, times, forms = look.App(home, make=make, name="Veronica test"), [], []
    nobody()

    def test(old):
        h = Typist(app)
        note = lambda: "".join(t for x in test_copies.notepads() for _, t in test_copies.note_text(x["hwnd"]))
        in_time = lambda what: (lambda ms: (times.append(ms) if ms is not None else None, ok(ms is not None, f"{what}: the cursor is back in the box ({ms} ms), in front: {win.text_of(u.GetForegroundWindow(), u.GetWindowTextW)!r}"))[0])(h.back())
        for i in range(10):
            h.say("open notepad")
            h.free()
            in_time(f"round {i + 1}, open notepad")
            h.say("type hello")
            h.free()
            in_time(f"round {i + 1}, type hello")
            ok(note() == "hello" and h.do(app.typed) == "", f"round {i + 1}: all letters are in Notepad and none in the box: {note()!r} {h.do(app.typed)!r}, {h.shown()[-2:]}")
            h.say("press enter")
            ok(h.until(lambda: app.question) and h.back(2) is not None, f"round {i + 1}, press enter asks, and I can type the answer at once")
            h.raw("yes\n", app.hwnd())                       # back() has waited 0.8 s
            if h.do(lambda: app.question is not None):       # typed in the first second: does not count
                time.sleep(0.4), h.raw("yes\n", app.hwnd())
            h.free()
            in_time(f"round {i + 1}, press enter")
            ok(note() == "hello\r\n", f"round {i + 1}: Enter came into Notepad: {note()!r}, {h.shown()[-2:]}")
            test_copies.end_notepad()
            in_time(f"round {i + 1}, Notepad has closed")
        # the user clicks another app
        h.say("open notepad")
        h.free(), h.back()
        pad = test_copies.notepads()[0]["hwnd"]
        h.click_on(pad)
        time.sleep(1.5)
        ok(u.GetForegroundWindow() == pad and not app.stay, "after a click into Notepad the keyboard stays there")
        good = 0
        for ms in (0, 10, 50, 120) * 5:                      # also very short clicks, like a touchpad makes them
            h.do(app.show)
            time.sleep(0.15)
            h.do(app.here)
            h.click_on(pad, ms)
            time.sleep(0.3)
            good += u.GetForegroundWindow() == pad and not app.stay
        ok(good == 20, f"clicks of 0 to 120 ms into Notepad: it stays there {good} of 20 times")
        # a question of a later plan never takes it
        answer = []
        threading.Thread(target=lambda: answer.append(app._ask({"question": "Delete the folder Test?", "tool": "fs.delete"})), daemon=True).start()
        h.until(lambda: app.question)
        time.sleep(1.2)
        h.raw("yes\nabc", pad)
        ok(u.GetForegroundWindow() == pad and h.do(lambda: app.question is not None) and not answer and note().endswith("yes\r\nabc"), f"a question of a later plan: my typing goes on in Notepad and approves nothing: {note()!r} {answer}")
        h.do(lambda: app.answer(app.question, False))
        # back with the hotkey or a click, a command, then Esc
        for how, leave in (("Esc", lambda: h.raw("\x1b", app.hwnd())), ("the X", lambda: h.do(app.close_window))):
            h.do(app.show)
            h.say("set volume to 30")
            h.free(), in_time("volume")
            leave()
            time.sleep(0.2)
            ui.bring(pad)
            time.sleep(1.2)
            ok(u.GetForegroundWindow() == pad and not app.stay, f"after {how} the keyboard is not taken back")
        # a window that comes by itself, later than the command
        h.do(app.show)
        h.say("set volume to 40")
        h.free(), h.back()
        forms.append(test_apps.Form("Form A"))
        in_time("a window that came later")
        win.to_front(forms[0].hwnd)
        in_time("another program takes the front once")
        # Windows refuses
        real, flashed, front, admin = win.to_front, [], win.flash, ui.admin
        for what in ("Windows refuses", "an administrator window is in front"):
            h.do(app.show)
            h.say("set volume to 50")
            h.free(), h.back()
            flashed.clear()
            win.flash = lambda hwnd: flashed.append(hwnd)
            if what == "Windows refuses":
                app_front, win.to_front = real, lambda hwnd: False
                real(forms[0].hwnd)
            else:
                ui.admin = lambda pid: pid == forms[0].program.pid
                real(forms[0].hwnd)
            time.sleep(0.8)
            win.to_front, win.flash, ui.admin = real, front, admin
            ok(flashed == [app.hwnd()] and not app.stay and not h.mine(), f"{what}: the taskbar button blinks once and there is no fight: {flashed}")
        h.do(app.show)
        h.do(lambda: win.flash(app.hwnd()))                  # the real function: no error
    try:
        volume = win.get_volume()
    except OSError:                                          # a computer of GitHub
        volume = None
        print("   NOT TESTED: the volume, there is no sound device")
    try:
        with_app(app, test)
    finally:
        for f in forms:
            f.close()
        if app.helper:
            app.helper.stop()
        if app.windows and app.windows.index:
            app.windows.index.close()
        test_copies.end_notepad()
        if volume:
            win.set_volume(*volume)
        time.sleep(0.3)
        test_windows.tidy()
    if times:
        print(f"   back in the box: {len(times)} times, middle {statistics.median(times):.0f} ms, slowest {max(times)} ms after the check began")
    return count.end()


if __name__ == "__main__":
    sys.exit(bool(main()))
