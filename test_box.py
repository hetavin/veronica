"""The search box (opens and closes with Ctrl + Alt + Space, closes after a click elsewhere, top right corner, not in the taskbar), and "open a file in an app".
No key is sent, no app is opened: what would start is only noted. The box comes for a few seconds at the top right.     python test_box.py
python test_box.py --keys      REAL Alt + Tab with two own test windows, 15 s. Waits until nobody has used the PC for 10 seconds"""
import ctypes, os, shutil, sys, tempfile, time
from pathlib import Path
os.environ.setdefault("VERONICA_TEST", "_box")
import test_copies, water, win, window
from test_count import Count
from test_glass import make, pause, until
from windows_tools import ToolError, Windows

test_copies.guard()
count = Count("box")
ok = count.ok


def box(folder):
    app = make(folder)
    try:
        # ---- where and what it is ----
        app._visible()
        pause(app, 0.2)
        room, at = app.root.screen().availableGeometry(), app.root.geometry().adjusted(*[water.EDGE] * 2, *[-water.EDGE] * 2)
        ok((room.right() - at.right(), at.top() - room.top()) == (10, 10), f"top right corner, 10 points from the edges: {at.getRect()} in {room.getRect()}")
        style = win.user32.GetWindowLongW(win.w.HWND(app.hwnd()), -20)
        ok(style & 0x80 and not style & 0x40000, "no button in the taskbar and not in Alt + Tab")
        ok(not app.stop_button.isVisible() and not app.undo_button.isVisible() and not app.report.isVisible(), "only the search box, nothing else")
        app.root.move(200, 300)
        app.hide()
        ok(not app.is_shown() and not app.clock.isActive(), "closed: the glass does not look at the screen any more")
        app._visible()
        back = app.root.geometry().adjusted(*[water.EDGE] * 2, *[-water.EDGE] * 2)
        ok((back.right(), back.top()) == (at.right(), at.top()), "it comes back in the corner")
        app.hide()
        # ---- a click elsewhere: the clock is given by the test ----
        real, old_out = win.user32.GetForegroundWindow, app.outside
        app.outside = lambda *a: None                        # only the test calls it

        def play(name, closes, change=lambda: None, back=lambda: None, told=-99.0):
            app._visible()
            app.active, app.been, app.gone, app.told_at = True, False, None, told
            change()
            for mine, now in ((True, 100.0), (True, 101.0), (False, 101.1), (False, 101.2), (False, 101.5)):
                old_out(mine, now)
            ok(app.is_shown() != closes, f"{name}: {'closed' if not app.is_shown() else 'stays'}")
            back()
            app.hide()
        put = lambda **v: lambda: [setattr(app, k, x) for k, x in v.items()]
        play("a click into another app", True)
        play("a new answer, 3 seconds old", False, told=98.0)
        play("while Veronica works", False, put(busy=True, quiet=False), put(busy=False))
        play("a question is open", False, put(card_text="Delete?"), put(card_text=""))
        play("an alarm rings", False, put(ringing=["x"]), put(ringing=[]))
        app._visible()
        app.active, app.been, app.gone = True, False, None
        for now in (100.0, 100.5, 101.6):
            old_out(False, now)
        app._parts()
        ok(app.is_shown() and not app.active and app.close_button.isVisible(), "Windows gave it no keyboard: it stays and has the X")
        app.outside = old_out
        app.hide()
        # ---- the shortcut: open, close ----
        shown, fronts = [], win.to_front
        win.to_front = lambda hwnd: True                     # the test takes the keyboard from nobody
        win.user32.GetForegroundWindow = lambda: app.hwnd() if app.is_shown() else real()
        app.outside = lambda *a: None
        try:
            for i in range(6):
                app._on_keys(None)
                pause(app, 0.05)
                shown.append(app.is_shown())
            app._on_keys(None)
            app.busy, app.quiet = True, False                # quiet: work that the user has not asked for just now
            app._on_keys(None)
            ok(app.is_shown(), "the keys do not close it while Veronica works")
            app.busy = False
            app.escape()
            ok(not app.is_shown(), "Escape closes it")
        finally:
            win.to_front, win.user32.GetForegroundWindow, app.outside = fronts, real, old_out
        ok(shown == [True, False] * 3, f"the keys open and close the box in turn: {shown}")
        ok(app.went == [], f"no error in the window: {app.went}")
    finally:
        app.end()
        app.draw()


def files():
    here = test_copies.BOX
    here.mkdir()
    try:
        page, folder = here / "my page & notes.txt", here / "my project"
        page.write_text("x"), folder.mkdir()
        tools, started = Windows(here / "engine", [here], lambda text: None), []
        tools._windows = lambda app, name: [{"hwnd": 1, "path": "C:/x/app.exe", "pid": 1}] if started else []
        tools._show = lambda *a: None
        tools._starts = lambda *a: None
        code = r"C:\Programs\Microsoft VS Code\Code.exe"

        def go(target, file, app_id="id!App"):
            started.clear()
            tools.want = {}
            tools._app = lambda name, start: {"name": name, "target": target, "id": app_id}
            try:
                tools.app_open("VS Code", str(file) if file else None)
                return started[-1]
            except ToolError as e:
                return str(e)
        start, withs = win.start, win.open_with
        win.start = lambda t, a=None: started.append((t, a)) or 0
        win.open_with = lambda i, p: started.append(("store", i, p)) or 0
        try:
            ok(go(code, page) == (code, f'"{page}"'), f"a file goes to the program: {go(code, page)}")
            ok(go(code, folder) == (code, f'"{folder}"'), f"a folder too: {go(code, folder)}")
            ok(go(code, "D:\\") == (code, '"D:\\\\"'), f"a whole drive: {go(code, chr(68) + ':' + chr(92))}")
            ok(go("", page) == ("store", "id!App", str(page)), "an app from the Store gets the file too")
            ok(go(code, None) == ("shell:AppsFolder\\id!App", None), "without a file it only opens the app")
            for x in ("cmd.exe", "powershell.exe", "python.exe", "wscript.exe"):
                said = go("C:\\Windows\\" + x, page)
                ok(isinstance(said, str) and not started, f"{x} gets no file, it could run it: {said}")
        finally:
            win.start, win.open_with = start, withs
    finally:
        shutil.rmtree(here, ignore_errors=True)


def alt_tab(folder):
    """Alt + Tab with the box open: it closes, and the next window comes, with one press"""
    import test_apps, ui
    from test_window import nobody
    test_copies.BOX.mkdir()
    app, forms, start = None, [], None
    try:
        a, b = (forms.append(test_apps.Form(f"Form {x}")) or forms[-1] for x in "AB")
        app = make(folder)
        nobody(10)
        start = win.user32.GetForegroundWindow()
        front = win.user32.GetForegroundWindow
        ours = lambda: front() in (a.hwnd, b.hwnd, app.hwnd())

        def press(hold):
            if not ours():
                raise RuntimeError("another window is in front, no key is sent")
            ui._send([ui._vk(0x12), ui._vk(0x09), ui._vk(0x09, True)])
            pause(app, hold)
            ui._send([ui._vk(0x12, True)])
            pause(app, 0.7)

        def ready():
            """B is behind A, A is in front"""
            for x in (b, a):
                win.to_front(x.hwnd)
                until(app, lambda: front() == x.hwnd, 2)
                pause(app, 0.15)
        name = lambda: win.text_of(front(), win.user32.GetWindowTextW) if ours() or not front() else "another window"
        ready(), press(0.05)
        ok(front() == b.hwnd, f"without the box, Windows alone: {name()}")
        for hold in (0.0, 0.05, 0.3, 0.9) * 3:
            ready()
            app.show()
            if not until(app, lambda: front() == app.hwnd() and app.tab_on, 3):
                ok(False, "the box did not come to the front")
                continue
            press(hold)
            ok(front() == b.hwnd and not app.is_shown() and not app.tab_on, f"Alt held {hold} s: {name()}, box open {app.is_shown()}")
            if not ours():
                break
        ready()
        app.show()
        until(app, lambda: front() == app.hwnd(), 3)
        app._own("Delete?", lambda: None)                    # a real question. A text without one is cleared when the clock of the later plans has looked
        app.idle = 0                                         # that clock looks just now
        pause(app, 0.5)
        ok(app.question and app.card_text == "Delete?" and not app.tab_on, f"while a question is open Alt + Tab is not ours: {app.card_text!r} {app.tab_on}")
        app._close()
        app.hide()
        ready(), press(0.05)
        ok(front() == b.hwnd, f"with the box closed Windows works as before: {name()}")
        ok(app.went == [], f"no error in the window: {app.went}")
    finally:
        ui._send([ui._vk(0x12, True)])
        if app:
            app.end()
            app.draw()
        for x in forms:
            x.close()
        if start:
            win.to_front(start)
        time.sleep(0.3)
        shutil.rmtree(test_copies.BOX, ignore_errors=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    folder = Path(tempfile.mkdtemp(prefix="test_", dir=window.HERE))
    try:
        if "--keys" in sys.argv:
            alt_tab(folder)
        else:
            files()
            box(folder)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    return count.end()


if __name__ == "__main__":
    sys.exit(bool(main()))
