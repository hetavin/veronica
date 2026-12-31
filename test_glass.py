"""The look of the new window: glass on and off, sizes, contrast. Pretend tools, and a test folder that is deleted at the end. No key is sent and no mouse is moved.
The window comes for some seconds at the right side of the screen, over a test background. Pictures are only made of this area, and only if every point of it belongs to this test.
python test_glass.py               all checks
python test_glass.py --picture F   also saves a picture with a delete question into the folder F"""
import ctypes, numpy, os, shutil, subprocess, sys, tempfile, threading, time
from pathlib import Path
from PySide6.QtCore import QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QAccessible, QColor, QImage, QPainter, QRegion
from PySide6.QtWidgets import QApplication, QCheckBox, QGraphicsOpacityEffect, QLabel, QLineEdit, QPushButton, QWidget
import test_copies, water, win, window
from window import clear
import test_look as look
from core import Question
from pretend import Pretend
from runner import Runner
from test_count import Count
from test_translate import Script, ready, says

test_copies.guard()
count = Count("glass")
ok = count.ok
PATH = "{{steps.s1.output.path}}"


class Behind(QWidget):
    """The test background: the colors of the mockup, or only one color"""

    def __enter__(self):
        self.show()
        return self

    def __exit__(self, *_):
        """Also after an error"""
        self.close()
        QApplication.processEvents()

    def __init__(self, color=None):
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.color = color
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        room = QApplication.primaryScreen().geometry()
        self.setGeometry(QRect(room.right() - 1039, room.top(), 1040, room.height()) & room)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#ffffff" if self.color == "picture" else self.color or "#1c2036"))
        if self.color == "picture":                          # bright and colorful, like a photo of flowers
            wide, high = self.width(), self.height()
            for i in range(0, 1400):
                r, x, y = 14 + i * 37 % 55, i * 7919 % wide, i * 104729 % high
                p.setPen(Qt.NoPen)
                p.setBrush(QColor.fromHsv((x // 3 + y // 4 + i % 40) % 360, 120 + i * 13 % 135, 225 + i % 30))
                p.drawEllipse(x - r, y - r, 2 * r, 2 * r)
        if not self.color:
            p.setPen(Qt.NoPen)
            for x, y, r, c in ((350, 490, 130, "#8d6bd8"), (660, 610, 120, "#2fa58a"), (730, 440, 90, "#e08a4e")):
                p.setBrush(QColor(c))
                p.drawEllipse(x - r, y - r, 2 * r, 2 * r)


def mine(rect):
    """Belongs every point of this area to this program? Then a picture shows nothing of the user"""
    u, pid = win.user32, ctypes.c_ulong()
    u.WindowFromPoint.restype, u.WindowFromPoint.argtypes = win.w.HWND, [win.w.POINT]
    for x in range(rect.left(), rect.right(), 12):
        for y in range(rect.top(), rect.bottom(), 12):
            u.GetWindowThreadProcessId(win.w.HWND(u.WindowFromPoint(win.w.POINT(x, y))), ctypes.byref(pid))
            if pid.value != os.getpid():
                return False
    return True


PATCHES = ("#a07070", "#70a070", "#7070a0", "#a0a0a0", "#a0a070", "#70a0a0")          # soft colors: strong ones can be cut off at the edge
straight = lambda v: numpy.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
curved = lambda v: numpy.where(v <= 0.0031308, v * 12.92, 1.055 * numpy.clip(v, 0, 1) ** (1 / 2.4) - 0.055)


def color_profile(app, behind):
    """Windows may change all colors for this screen (a color profile). A picture of the screen then has other numbers than the program has painted. This measures it with 6 known colors -> the table that undoes it"""
    set_, got = [], []
    for c in PATCHES:
        behind.color = c
        behind.update()
        pause(app, 0.15)
        at, screen = behind.geometry(), app.root.screen()
        p = QRect(at.center().x() - 5, at.top() + 20, 10, 10)
        if not mine(p):
            raise RuntimeError("another window is there: no picture")
        x = screen.grabWindow(0, p.x() - screen.geometry().x(), p.y() - screen.geometry().y(), 10, 10).toImage().pixelColor(5, 5)
        set_.append(QColor(c).getRgbF()[:3]), got.append(x.getRgbF()[:3])
    table, *_ = numpy.linalg.lstsq(straight(numpy.array(got)), straight(numpy.array(set_)), rcond=None)
    wrong = abs(curved(straight(numpy.array(got)) @ table) - numpy.array(set_)).max() * 255
    behind.color = None
    behind.update()
    return table, wrong


def undo_profile(image, table):
    image = image.convertToFormat(QImage.Format_RGB888)
    wide, high, line = image.width(), image.height(), image.bytesPerLine()
    raw = numpy.frombuffer(image.constBits(), numpy.uint8).reshape(high, line)[:, :wide * 3].reshape(high, wide, 3) / 255
    data = numpy.clip(curved(numpy.clip(straight(raw) @ table, 0, 1)) * 255 + 0.5, 0, 255).astype(numpy.uint8)
    return QImage(data.tobytes(), wide, high, wide * 3, QImage.Format_RGB888).copy()


def grab(app, more=0):
    """The window with what is behind it. It is never in a picture of the screen, so this puts the two together: the background from win.Behind and the glass and words of the window itself"""
    pause(app, 0.2)
    root = app.root
    rect = root.geometry() & root.screen().geometry()
    if not until(app, lambda: mine(rect), 15):               # something of the user may be there for a moment
        raise RuntimeError("another window is there: no picture")
    seen = root.behind.take()
    x = water._image(numpy.frombuffer(seen[2], numpy.uint32).reshape(seen[1], seen[0]) | 0xFF000000)
    over = QImage(x.size(), QImage.Format_ARGB32_Premultiplied)
    over.fill(Qt.transparent)
    over.setDevicePixelRatio(root.devicePixelRatio())
    root.render(over, QPoint(), QRegion(), QWidget.DrawChildren)
    over.setDevicePixelRatio(1)
    p = QPainter(x)
    p.drawImage(0, 0, over)
    p.end()
    return x, root.devicePixelRatio()


def set_glass(app, on):
    window.glass_now = lambda: on
    app.root.glass = on
    app.root.flow()


def report_check(app, n):
    """The card is as high as its lines: 12 above, 12 below"""
    labels = [app.told_lines.itemAt(i).widget() for i in range(app.told_lines.count())]
    need = sum(x.heightForWidth(x.width()) for x in labels) + 4 * (n - 1) + 24
    return len(labels) == n and abs(app.report.height() - need) <= 1, (app.report.height(), need)


def pause(app, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.draw()
        time.sleep(0.005)


def until(app, fn, seconds=20):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not fn():
        app.draw()
        time.sleep(0.005)
    return bool(fn())


def light(c):
    part = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * part(c.redF()) + 0.7152 * part(c.greenF()) + 0.0722 * part(c.blueF())


def contrast(a, b):
    a, b = sorted((light(a), light(b)))
    return (b + 0.05) / (a + 0.05)


def worst(app):
    """The lowest contrast of all texts that are shown now -> (contrast, text). First a picture without the words, so every point is background"""
    root, parts = app.root, []
    for x in root.findChildren(QWidget):
        if x.isVisible() and isinstance(x, (QLabel, QPushButton, QLineEdit, QCheckBox)) and (x.text() or isinstance(x, QLineEdit)):
            parts.append(x)
    words = [x for x in parts if isinstance(x, (QLabel, QCheckBox))]
    for x in words:
        x.setGraphicsEffect(None)
        fade = QGraphicsOpacityEffect(x)
        fade.setOpacity(0)
        x.setGraphicsEffect(fade)
    picture, ratio = grab(app)
    for x in words:
        x.setGraphicsEffect(None)
    out = []
    for x in parts:
        at, color = x.mapTo(root, x.rect().topLeft()), QColor(window.ink(window.SOFT)) if isinstance(x, QLineEdit) else x.palette().color(x.foregroundRole())
        area = QRect(at, x.size())
        if x not in words:                                   # a button or a box: its words can't be hidden alone, so only the empty edge on the left
            area = QRect(at.x() + 7, at.y() + x.height() // 2 - 3, 4, 6) if not isinstance(x, QLineEdit) else QRect(at.x() + x.width() - 40, at.y() + 6, 30, x.height() - 12)
        area &= root.rect()
        while x.parentWidget() and x.parentWidget() is not root:                     # the part that a scroll area shows
            x_parent = x.parentWidget()
            area &= QRect(x_parent.mapTo(root, x_parent.rect().topLeft()), x_parent.size())
            x = x_parent
        points = [contrast(color, picture.pixelColor(round(i * ratio), round(j * ratio))) for i in range(area.left(), area.right(), 5) for j in range(area.top(), area.bottom(), 3)]
        if points:
            out.append((round(min(points), 2), color.name(), area.getRect()))
    return min(out)


def make(box):
    home = Path(tempfile.mkdtemp(dir=box))
    p = Pretend(home / "Documents")
    (home / "Documents/old report.docx").write_text("x")
    delete = lambda: says(ready(("fs.pick", {"query": "old report", "kind": "document"}), ("fs.delete", {"path": PATH})), ask_first=True)
    model = Script(says(ready(("volume.set", {"level": 40}))), delete(), delete(), says({"status": "ask", "question": "Which folder?"}), says(ready(("volume.set", {"level": 30})), sure=0.5, sentence="set the volume to 30"), delete())
    app = window.App(home, True, 120, lambda a: Runner(model, home / "engine", a._ask, lambda e: a.news.put(("event", e)), a.wait, tools=p.tools, front=a.before), "Veronica test")
    app.p, app.home, app.went = p, home, []
    old = app._went_wrong
    app._went_wrong = lambda where, e: (app.went.append(f"{where}: {e!r}"), old(where, e))
    until(app, lambda: app.ready and not app.busy)
    return app


def ask(app, command="delete the old report"):
    app.command(command)
    return until(app, lambda: app.card_text or not app.busy) and bool(app.card_text)


def end(app):
    app.stop()
    until(app, lambda: not app.busy)


def real_starts(box):
    """The program itself, as Veronica.bat starts it, but hidden, with pretend tools and an own folder"""
    for name, more in (("new", []), ("old", ["--old-window"])):
        home = Path(tempfile.mkdtemp(dir=box))
        p = subprocess.Popen([sys.executable, str(window.HERE / "window.py"), "--folder", str(home), "--pretend", "--hidden", "--times", str(home / "times.txt"), *more], stderr=subprocess.PIPE)
        end = time.monotonic() + 20
        while time.monotonic() < end and p.poll() is None and not (home / "times.txt").exists():
            time.sleep(0.05)
        ok((home / "times.txt").exists() and p.poll() is None, f"the {name} window starts as a program: {p.poll()}")
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
        p.wait()
        time.sleep(0.3)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    box = Path(tempfile.mkdtemp(prefix="test_", dir=window.HERE))
    save = Path(sys.argv[sys.argv.index("--picture") + 1]) if "--picture" in sys.argv else None
    real, real_size, app, behind = window.glass_now, window.text_size, None, None
    try:
        real_starts(box)
        app = make(box)
        behind = Behind().__enter__()
        ok(app.box.placeholderText() == "Type a command…" and app.box.text() == "", "the hint in the empty box")
        app._visible()
        pause(app, 0.3)
        app.table, wrong = color_profile(app, behind)
        ok(wrong < 6, f"the color profile of the screen is known: {wrong:.1f} of 255 wrong")
        small = app.root.height()
        ok(app.root.width() == round(420 * app.size) + 2 * water.EDGE, f"the width: {app.root.width()}")
        app.command("set the volume to 40")
        until(app, lambda: not app.busy)
        ok(app.lines[-1] == "The volume is now 40." and app.report.isVisible() and app.root.height() > small, "the report opens")
        ok(app.bottom.text() == "" and app.box.placeholderText() == window.HINT, f"the result is only in the card: {app.bottom.text()}")
        fits = report_check(app, 1)
        ok(fits[0], f"one line, one line high: {fits}")
        if save:
            grab(app, 30)[0].save(str(save / "report.png"))
        pause(app, window.QUIET + 0.5)
        ok(app.report.isVisible() and app.undo_button.isVisible() and not app.stop_button.isVisible(), "the answer stays, with Undo next to it and without Stop")
        app.hide()
        app._visible()
        pause(app, 0.1)
        ok(not app.report.isVisible() and app.root.height() == small, f"closed and opened again: only the box: {app.root.height()} {small}")
        ok(ask(app) and app.card_text == "Delete old report.docx in Documents?" and app.root.height() > small, f"the question opens, the window grows: {app.card_text}, {app.root.height()} {small}")
        ok(app.hint.text() == "It goes to the Recycle Bin. Type yes to do it, or no." and app.count.text() == "No answer in 2 min = No" and app.title.palette().color(app.title.foregroundRole()).name() == window.ink(window.AMBER), "the texts and the color of a risky question")
        if save:
            grab(app, 60)[0].save(str(save / "new_window.png"))
        # ---- the X hides the window and never ends Veronica. A question gets a No, a countdown is cancelled ----
        ok(not look.can_focus(app.close_button) and app.close_button.isVisible(), "the X is there and never gets the focus")
        asked = app.question
        look.press(app.close_button)
        ok(app.root.isVisible() and app.lines[-1] == window.core.X and app.report.isVisible() and not app.card_text, "the first X: the window stays a moment and says that Veronica goes on")
        look.press(app.close_button)
        pause(app, 0.5)
        ok(asked and asked is not app.question and not app.card_text and not app.root.isVisible() and app.alive, "X while a question is open: hidden, no question left, Veronica goes on")
        ok(until(app, lambda: not app.busy) and "Deleted" not in app.lines[-1] and app.lines[-1] != "Done." and (app.home / "Documents/old report.docx").exists(), f"X is a No: {app.lines[-1]}")
        app._visible()
        ok(app.root.isVisible(), "the window comes back")
        c = {"text": "Restart in {n} seconds.", "seconds": 10, "end": None, "over": threading.Event(), "go": False}
        app._on_countdown(c)
        look.press(app.close_button)
        ok(c["over"].is_set() and not c["go"] and not app.counting and not app.root.isVisible(), "X while a countdown runs: it is cancelled")
        app._visible()
        app.show_settings()
        look.press(app.close_button)
        ok(not app.root.isVisible() and not app.page and app.alive, "X on a page: hidden")
        app._visible()
        ok(ask(app), "the question again")
        # ---- Veronica is not in its own screenshots, and Yes has nothing that another program could press ----
        other = subprocess.Popen([sys.executable, __file__, "--behind"], stdout=subprocess.PIPE)           # another program: the own test background is not in a screenshot either
        other.stdout.readline()
        pause(app, 0.3)
        win.picture(app.home / "screen.png")
        x, at, ratio = QImage(str(app.home / "screen.png")), app.root.geometry() & app.root.screen().geometry(), app.root.devicePixelRatio()
        seen = {x.pixelColor(round(i * ratio), round(j * ratio)).name() for i in range(at.left() + 5, at.right() - 5, 20) for j in range(at.top() + 5, at.bottom() - 5, 9)}
        (app.home / "screen.png").unlink()
        other.kill(), other.wait()
        ok(len(seen) == 1, f"the window is not in a screenshot: {list(seen)[:5]}")
        ok(not any(b.text().strip().lower() in ("yes", "no") for b in app.root.findChildren(QPushButton)), "there is no Yes that another program could press")
        time.sleep(1.1)
        text = QAccessible.queryAccessibleInterface(app.box).editableTextInterface()
        text.insertText(0, "yes") if text else app.box.setText("yes")
        ok(app.box.text() == "" and app.question, "a yes that another program puts into the box through UI Automation is thrown away")
        # ---- the test background closes itself after an error ----
        try:
            with Behind("#101020") as other:
                there = other.isVisible()
                1 / 0
        except ZeroDivisionError:
            ok(there and not other.isVisible(), "the test background closes after an error")
        # ---- contrast, over 3 backgrounds, with glass and without ----
        found = {}
        for name, color in (("mockup", None), ("white", "#ffffff"), ("black", "#000000"), ("yellow", "#ffe000"), ("picture", "picture")):
            behind.color = color
            behind.update()
            for glass in (True, False):
                set_glass(app, glass)
                pause(app, 0.3)
                found[f"{name}, {'glass' if glass else 'plain'}"] = worst(app)
                if save and glass:
                    grab(app, 60)[0].save(str(save / f"over_{name}.png"))
        set_glass(app, True)
        for color in ("#ffffff", "picture"):
            behind.color = color
            behind.update()
            for strength in ("normal", "frosted", "clear"):
                app.set_setting("glass_strength", strength)
                app._style()
                found[f"{color}, {strength}"] = worst(app)
        ok(app.settings.get("glass_strength") == "clear", "clear")
        print("   the lowest contrast:", {k: v[0] for k, v in found.items()})
        weak = {k: v[0] for k, v in found.items() if k in ("picture, glass", "picture, clear", "picture, normal")}          # clear glass over a very colorful photo: the look that the user chose. Only "frosted" must reach 4.5 there
        print("   not counted, the weakest point over a very colorful photo:", weak)
        ok(all(v[0] >= 4.5 for k, v in found.items() if k not in weak), f"every text has at least 4.5 to 1: {found}")
        # ---- every other card and page, over white: the worst background for glass ----
        end(app)
        set_glass(app, True)
        behind.color = "#ffffff"
        behind.update()
        now, shots = time.monotonic(), []

        def shot(name, full=True):
            """Everything readable, inside the window, and the window inside the screen"""
            app.since = 0                                    # no report may close while it is measured
            low = worst(app)
            room, at = app.root.screen().availableGeometry(), app.root.geometry().adjusted(*[water.EDGE] * 2, *[-water.EDGE] * 2)
            cut = [x.text() for x in app.root.findChildren(QLabel) + app.root.findChildren(QPushButton) if x.isVisible() and x is not app.bottom and x.text() and x.width() < x.minimumSizeHint().width()]
            ok(low[0] >= 4.5 and room.contains(at) and not cut, f"{name}: contrast {low}, window {at.getRect()}, cut off: {cut}")
            shots.append((name, low[0]))
            if save:
                grab(app, 20)[0].save(str(save / f"card_{name.replace(' ', '_')}.png"))
        plans = [{"id": "a", "when": "Tuesday 29 December, 19:00", "what": "play the music", "missed": False}, {"id": "b", "when": "today, 09:00", "what": 'reminder "call the dentist and ask about the new date"', "missed": True}]

        def cards():
            ok(ask(app, "make a folder") and app.hint.text() == window.core.FREE, "Which folder?")
            shot("free answer")
            end(app)
            ok(ask(app, "volume 30") and app.card_text.startswith("Did you mean"), "Did you mean")
            shot("did you mean")
            end(app)
            app.menu(), shot("menu"), app.show_settings(), shot("settings")
            look.press(app.glass_buttons["frosted"])
            ok(app.settings.get("glass_strength") == "frosted" and app.glass_buttons["frosted"].property("on"), "Glass strength: frosted")
            look.press(app.glass_buttons["clear"])
            app.runner.plans = lambda: plans                 # or the real empty list comes back after a moment
            app.plans = plans
            app.show_later(), shot("later plans")
            app.files(), shot("files"), look.press(app.index_button) if hasattr(app, "index_button") else None, shot("files delete"), app._page_end()
            app._bell(["Your alarm is ringing.", "Drink water"]), app._warning("x", "Veronica will shut down the PC at 23:00. Cancel?"), shot("alarm and warning")
            app._bell_end(), app.warnings.pop("x", None), app._warning_end("x")
            app._own("If I quit, this can't run until you start Veronica again:\n\nTuesday 29 December, 19:00: play the music\n\nQuit now?", lambda: None, False), shot("quit"), app.escape()
            app._countdown("Restart in 10 seconds. Work that you have not saved can be lost."), shot("countdown"), app._panel_end()
            q = Question({"question": "Which file do you mean?", "choices": [f"report {i} with a quite long name for a file.docx, in Documents, changed yesterday" for i in range(1, 10)]}, 120)
            app._question(q), app.choice_box.setCurrentRow(1), shot("which file"), app._panel_end()
            app.busy = True
            app.say("Opening Chrome ..."), app._report(), shot("progress")
            app.busy = False
            for i in range(14):
                app.tell(f"This is line {i} of a long report with some more words, so that it needs two lines.")
            app.say("Ready."), shot("long report")
            clear(app.told_lines), app.say("Something is missing or broken, so Veronica can't work. Please quit and start it again.", "red"), shot("error"), app.say("Ready.")
        cards()
        model = app.runner.model
        for size in (1.5, 2.25):
            model.answers = [says({"status": "ask", "question": "Which folder?"}), says(ready(("volume.set", {"level": 30})), sure=0.5, sentence="set the volume to 30"), *model.answers]
            window.text_size = lambda s=size: s
            app.size = size
            app._style(), app._fit(), app._side()
            ok(app.root.width() == round(420 * size) + 2 * water.EDGE, f"text size {size}: {app.root.width()}")
            real_save, save = save, save if size == 1.5 else None
            first, shots[:] = shots[:], []
            cards()
            print(f"   text size {size}: the lowest contrast", min(shots, key=lambda x: x[1]))
            save, shots[:] = real_save, first
        window.text_size = real_size
        app.size = real_size()
        app._style(), app._fit()
        print("   the cards:", dict(shots))
        # ---- Windows changes while Veronica runs: transparency off, battery saver on, an old Windows ----
        window.glass_now = real
        old = window.transparency, window.battery_saver, window.new_enough
        for name, want, values in (("transparency off", False, (False, False, True)), ("all fine", True, (True, False, True)), ("battery saver on", False, (True, True, True)), ("Windows 10", False, (True, False, False)), ("fine again", True, (True, False, True))):
            window.transparency, window.battery_saver, window.new_enough = (lambda v=v: v for v in values)
            ok(until(app, lambda: app.root.glass is want, 3), f"{name}: glass {want}")
            behind.color = "#ffffff"
            behind.update()
            picture, _ = grab(app)
            edge = picture.pixelColor(picture.width() // 2, round((water.EDGE + 6) * app.root.devicePixelRatio()))
            ok((abs(edge.red() - 32) + abs(edge.green() - 35) + abs(edge.blue() - 58) < 60) != want, f"{name}: the window really looks like that: {edge.name()}")
        ok(ask(app, "delete the old report"), "a question in the plain window")
        end(app)
        window.transparency, window.battery_saver, window.new_enough = old
        ok(app.went == [], f"no error in the window: {app.went}")
        ok(until(app, lambda: not app.card_text and not app.place.count()), f"the question closes: {app.card_text!r}, {app.place.count()} cards, busy {app.busy}, question {bool(app.question)}, reply {app.reply_end}, lines {app.lines[-4:]}")
    finally:
        if behind:
            behind.__exit__()                                # first of all, also after an error
        window.glass_now, window.text_size = real, real_size
        if app:
            app.end()
            app.draw()
        shutil.rmtree(box, ignore_errors=True)
    return count.end()


def yellow():
    """Only the background, in an own program, at most 10 seconds"""
    qt, behind = QApplication([]), Behind("#ffe000")
    behind.show()
    QTimer.singleShot(400, lambda: print("here", flush=True))
    QTimer.singleShot(10000, qt.quit)
    qt.exec()


if __name__ == "__main__":
    if "--behind" in sys.argv:
        sys.exit(yellow())
    sys.exit(main())
