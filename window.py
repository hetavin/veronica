"""The window of Veronica: a small bar of glass.     venv\\Scripts\\pythonw.exe window.py      (or a double click on Veronica.bat)

--folder F     where everything is kept (default: the folder "data" here. Installed: AppData\\Local\\Veronica)
--pretend      pretend tools: nothing real happens
--try          real tools, but files only in a folder of Veronica with two files to try, never your own files
--wait 5       seconds for an answer, instead of 120
--hidden       starts without the window, only the tray icon (the login item uses it)
--old-window   the old window (tkinter), only in the source code
--move-from F  only at the first start of the installed program: the data of the source code version is in F
--times F      writes into this file how long the start took

This file is only the look. The three rules (one other thread, a typed yes, every question ends) are in core.py"""
import ctypes, sys, time
from ctypes import wintypes as w
from pathlib import Path
import core, home, log, water
from common import steady
from core import HERE, KEYS, MAC, QUICK, WAIT, Core, win
if not MAC:
    import winreg

if __name__ == "__main__" and sys.argv[1:2] == ["--file_index"]:                    # the installed program: the helper program of the file index is the same exe
    import file_index
    sys.exit(file_index.main(sys.argv[2:]))
if __name__ == "__main__" and MAC and sys.argv[1:] == ["--may-control"]:                # see mac_ui.allowed_for_a_new_start()
    import mac_ui
    sys.exit(0 if mac_ui.allowed() else 1)
if __name__ == "__main__" and "--old-window" in sys.argv and not home.FROZEN and not MAC:
    import old_window
    sys.exit(core.main(old_window.App))                     # without Qt

from PySide6.QtCore import QAbstractNativeEventFilter, QByteArray, QEventLoop, QPoint, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QLinearGradient, QPainterPath, QColor, QCursor, QGuiApplication, QIcon, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QCheckBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLayout, QLineEdit, QListWidget, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

HINT, WIDE, QUIET = "Type a command…", 420, 6                                        # the width in points. QUIET: only the tests still use it
TEXT, SOFT, AMBER, LIGHT_RED, MINT, LILAC = "#f8f8fc", "#e6e6ee", "#ffd591", "#ffcccc", "#a8f0d5", "#c4e8ff"
BLUE, PLAIN = "#0a6fe0", 0x20233A                              # what is chosen, the pieces without glass
INK = {TEXT: "#0b0b0f", SOFT: "#24242a", AMBER: "#743a00", LIGHT_RED: "#960f0f", MINT: "#08533a", LILAC: "#0a4488"}          # the same colors for a bright background
LOOK = {"bright": False}                                   # is it bright behind the glass? water.py finds it out
ICON = {"spark": '<path d="M9 5l1.7 4.3L15 11l-4.3 1.7L9 17l-1.7-4.3L3 11l4.3-1.7zM18 3v4M16 5h4M18 16v3M16.5 17.500h3"/>', "warn": '<path d="M12 4L2.800 20h18.400zM12 10v4.500M12 17.300v.2"/>', "ask": '<circle cx="12" cy="12" r="9"/><path d="M9.500 9.500a2.500 2.500 0 1 1 3.500 2.400c-.8.4-1 .9-1 1.800M12 16.800v.2"/>',
        "check": '<path d="M4 13l5 5L20 7"/>', "dot": '<circle cx="12" cy="12" r="3"/>', "stop": '<rect x="5" y="5" width="14" height="14" rx="2"/>', "undo": '<path d="M8 6L4 10l4 4M4 10h11a4.500 4.500 0 0 1 0 9h-3"/>', "back": '<path d="M14 5l-7 7 7 7"/>', "bell": '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 20.500h4"/>',
        "close": '<path d="M6 6l12 12M18 6L6 18"/>',
        "gear": '<circle cx="12" cy="12" r="3"/><path d="M12 2.800l1.500 2.700 3-.7.6 3 3 .7-.8 3 2.200 2.200-2.200 1.700.8 3-3 .7-.6 3-3-.8L12 21.200l-1.500-2.700-3 .8-.6-3-3-.7.8-3L2.500 12l2.200-2.200-.8-3 3-.7.6-3 3 .7z"/>'}
RISKY = {"fs.delete": "It goes to the Trash." if MAC else "It goes to the Recycle Bin.", "power.set": "You have 10 seconds to cancel it."}       # the grey line for these tools


# ---- Windows: glass, battery saver, text size -----------------------------------------------------------------

def _value(path, name, other):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return other


def battery_saver():
    x = (ctypes.c_byte * 12)()                               # SYSTEM_POWER_STATUS. Byte 3: battery saver
    return bool(win.kernel32.GetSystemPowerStatus(ctypes.byref(x))) and x[3] == 1


def transparency():
    return _value(r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "EnableTransparency", 1) == 1


def new_enough():
    return sys.getwindowsversion().build >= 22621            # Windows 11 22H2: the first one with this function


def glass_now():
    return not MAC and new_enough() and transparency() and not battery_saver()


def text_size():
    """The text size of Windows (Settings, Accessibility): 1 to 2.25"""
    if MAC:
        return 1.0
    x = _value(r"Software\Microsoft\Accessibility", "TextScaleFactor", 100)
    return min(2.25, max(1.0, x / 100)) if isinstance(x, int) else 1.0


def attribute(hwnd, number, value):
    """DwmSetWindowAttribute. An older Windows that does not know the number changes nothing"""
    win.dwmapi.DwmSetWindowAttribute(w.HWND(hwnd), number, ctypes.byref(ctypes.c_int(value)), 4)


# ---- the parts ------------------------------------------------------------------------------------------------------

def ink(color):
    return INK.get(color, color) if LOOK["bright"] else color


def picture(name, color, size):
    color = ink(color)
    ratio = QGuiApplication.primaryScreen().devicePixelRatio()
    p = QPixmap(round(size * ratio), round(size * ratio))
    p.fill(Qt.transparent)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.800" stroke-linecap="round" stroke-linejoin="round">{ICON[name]}</svg>'
    paint = QPainter(p)
    paint.setRenderHint(QPainter.Antialiasing)
    QSvgRenderer(QByteArray(svg.encode())).render(paint)
    paint.end()
    p.setDevicePixelRatio(ratio)
    return p


def small(widget, light, color=None):
    """A button on a card: only a thin film and a bright edge, the glass is under it already"""
    p = QPainter(widget)
    p.setRenderHint(QPainter.Antialiasing)
    r = QRectF(widget.rect()).adjusted(0.8, 0.8, -0.8, -0.8)
    shape = QPainterPath()
    shape.addRoundedRect(r, r.height() / 2, r.height() / 2)
    p.fillPath(shape, QColor(color) if color else QColor(255, 255, 255, 36 + light))
    edge = QLinearGradient(r.topLeft(), r.bottomRight())
    for at, white in ((0, 230), (0.3, 90), (0.7, 80), (1, 200)):
        edge.setColorAt(at, QColor(0, 0, 0, white // 3) if LOOK["bright"] and not color else QColor(255, 255, 255, white))
    p.setPen(QPen(edge, 1.2))
    p.drawPath(shape)
    p.end()


class Pane(QFrame):
    """The box and the cards. The window draws their glass"""


class Knob(QPushButton):
    """A round or capsule button. "bar": it has its own glass, drawn by the window. A button of a list has none until the mouse is on it"""

    def __init__(self, app, text, icon=None):
        super().__init__(text)
        self.app, self.name = app, icon
        self.color()

    def color(self):
        if self.name:
            size = round((18 if self.property("round") else 14) * self.app.size)
            self.setIconSize(QSize(size, size))              # without it Qt makes big icons small again
            self.setIcon(picture(self.name, "#ffffff" if self.property("on") else TEXT, size))

    def paintEvent(self, e):
        over = 34 * self.underMouse() + 30 * self.isDown()
        if self.property("on"):
            small(self, over, BLUE)
        elif not self.property("bar") and (over or not self.property("line")):
            small(self, over)
        super().paintEvent(e)


class Words(QLabel):
    """Letters with a soft edge in the other brightness, so they stay readable on clear glass"""
    look, icon = (TEXT, ""), None

    def paint(self, color, more=None):
        self.look = (color, self.look[1] if more is None else more)
        self.setStyleSheet(f"color: {ink(color)};{self.look[1]}")

    def draw(self, name, color, size):
        self.icon = (name, color, size)
        self.setPixmap(picture(name, color, size))

    def color(self):
        self.draw(*self.icon) if self.icon else self.paint(self.look[0])

    def paintEvent(self, e):
        if self.text():
            p = QPainter(self)
            p.setPen(QColor(255, 255, 255, 70) if LOOK["bright"] else QColor(0, 0, 0, 60))
            how = int(self.alignment()) | (int(Qt.TextWordWrap) if self.wordWrap() else 0)
            for x, y in ((-1, 0), (1, 0), (0, -1), (0, 1), (1, 1), (-1, 1)):
                p.drawText(self.contentsRect().translated(x, y), how, self.text())
            p.end()
        super().paintEvent(e)


def label(text="", color=TEXT, small=False, bold=False, wrap=True):
    """Always plain text: a file name can't bring its own colors or links"""
    x = Words()
    x.setTextFormat(Qt.PlainText)
    x.setText(text)
    x.setWordWrap(wrap)
    x.setProperty("small", small)
    x.paint(color, "font-weight: 600;" if bold else "font-weight: 500;")
    return x


def clear(layout):
    while layout.count():
        x = layout.takeAt(0)
        part, inside = x.widget(), x.layout()
        if part:
            part.hide()
            part.deleteLater()
        elif inside:
            clear(inside)


class Glass(QWidget):
    """The window itself: invisible, only its pieces of glass can be seen. Moved with the mouse"""

    def __init__(self, app):
        # Qt.Tool: no button in the taskbar and not in Alt + Tab, like the search box of a Mac
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint | Qt.WindowStaysOnTopHint)
        self.app, self.glass, self.letter, self.shots = app, False, False, ([], [])
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_MacAlwaysShowToolWindow)     # else a Mac hides it as soon as another app is in front
        self.setFocusPolicy(Qt.StrongFocus)
        self.number = int(self.winId())
        self.water, self.behind = water.Water(), win.Behind(self.number)

    def pieces(self):
        """The parts with their own glass: [(x, y, w, h, radius, light)] in real points"""
        k, out = self.devicePixelRatioF(), []
        for x in self.findChildren(QWidget):
            if (isinstance(x, Pane) or isinstance(x, Knob) and x.property("bar")) and x.isVisibleTo(self) and not isinstance(x.parentWidget(), Pane):
                at, light = x.mapTo(self, QPoint(0, 0)), 30 * (x.underMouse() + x.isDown()) if isinstance(x, Knob) else 0
                out.append((round(at.x() * k), round(at.y() * k), max(8, round(x.width() * k)), max(8, round(x.height() * k)), round(26 * self.app.size * k), light))
        return out

    def flow(self):
        """One picture of the glass. Draws only if something has changed"""
        k = self.devicePixelRatioF()
        wide, high = max(1, round(self.width() * k)), max(1, round(self.height() * k))
        seen = self.behind.take() if self.glass else None
        back = water.np.frombuffer(seen[2], water.np.uint32).reshape(seen[1], seen[0]) & 0xFFFFFF if seen else water.np.full((high, wide), PLAIN, water.np.uint32)
        new = self.water.draw(back, self.pieces(), k, self.app.settings.get("glass_strength"))
        if new:
            self.shots = new
            if self.water.bright != LOOK["bright"]:
                LOOK["bright"] = self.water.bright
                self.app._colors()
            self.update()

    def nativeEvent(self, kind, message):
        if MAC:                                              # see MacKeys
            return False, 0
        m = w.MSG.from_address(int(message))
        if m.message in (0x100, 0x104):                         # WM_KEYDOWN: while a question is open, only keys that a person has pressed late enough. Escape always works, it only means no
            self.letter = m.wParam == 0x1B or self.app.counts(m.time, win.real_key())
            return not self.letter, 0
        if m.message in (0x102, 0x106, 0x109) and self.app.card_text and not self.app.counting:            # WM_CHAR: the letter of the key before. Without one another program has sent it
            letter, self.letter = self.letter, False
            return not letter, 0
        return False, 0

    def paintEvent(self, e):
        p, k = QPainter(self), self.devicePixelRatioF()
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(self.rect(), Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        for part in self.shots:                              # first all shadows, then the glass
            for x, y, pic in part:
                pic.setDevicePixelRatio(k)
                p.drawImage(QPointF(x / k, y / k), pic)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.windowHandle():
            self.windowHandle().startSystemMove()

    def closeEvent(self, e):                                 # Alt + F4
        if self.app.alive:
            e.ignore()
            self.app.close_window()

    def focusNextPrevChild(self, forward):
        return False                                         # Tab goes nowhere, so also not to a button

    def keyPressEvent(self, e):
        """Enter runs the command also if the box has lost the focus"""
        if e.key() == Qt.Key_Escape:
            self.app._safe(self.app.escape_key)()
        elif self.app.card_text:                             # an answer is typed: the box takes it
            self.app.box.setFocus()
            self.app.box.keyPressEvent(e)
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.app._safe(self.app.enter_outside)()
        elif e.text() and e.text().isprintable():            # the box has lost the focus, for example after a button: letters still go into it
            self.app.box.setFocus()
            self.app.box.keyPressEvent(e)


class MacKeys(QAbstractNativeEventFilter):
    """The same rule as Glass.nativeEvent, for a Mac: while a question is open, only keys that a person has pressed late enough. All others are thrown away before Qt sees them. Escape always works, it only means no"""

    def __init__(self, app):
        super().__init__()
        self.app = app

    def nativeEventFilter(self, kind, message):
        try:
            if not self.app.card_text or self.app.counting:
                return False, 0
            k = win.key_event(int(message))
            return bool(k) and k["code"] != 53 and not self.app.counts(k["time"], k["real"]), 0
        except Exception as e:                               # not knowing means no
            log.error("a key", e)
            return True, 0


class Box(QLineEdit):
    """The command box. While a yes or no is wanted it only takes pressed letters: nothing pasted, dropped, taken back or set by another program"""

    def __init__(self, app, enter):
        super().__init__()
        self.app, self.enter, self.pressed = app, enter, False
        self.textChanged.connect(self._changed)

    def _changed(self, text):
        if text and not self.pressed and self.app.strict():
            self.clear()

    def focusNextPrevChild(self, forward):
        return False

    def inputMethodEvent(self, e):
        """Dictation and other programs can send text without a key: never as an answer"""
        if not (MAC and self.app.strict()):
            super().inputMethodEvent(e)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.app._safe(self.enter)()
        elif e.key() == Qt.Key_Escape:
            self.app._safe(self.app.escape_key)()
        elif self.app.strict() and e.modifiers() & (Qt.ControlModifier | Qt.MetaModifier | Qt.AltModifier):
            pass                                             # cmd + v has the text "v" on a Mac, but it is no letter
        elif self.app.strict() and not (e.text().isprintable() and e.text()) and e.key() not in (Qt.Key_Backspace, Qt.Key_Delete, Qt.Key_Left, Qt.Key_Right, Qt.Key_Home, Qt.Key_End):
            pass                                             # for example ctrl + v and ctrl + z
        else:
            self.pressed = True
            try:
                super().keyPressEvent(e)
            finally:
                self.pressed = False


class Scroll(QScrollArea):
    """Grows with what is in it, up to a height, then it scrolls"""

    def __init__(self, most):
        super().__init__()
        self.most, self.inside = most, QWidget()
        self.setFocusPolicy(Qt.NoFocus)
        self.verticalScrollBar().setFocusPolicy(Qt.NoFocus)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setWidgetResizable(True)
        self.setWidget(self.inside)
        self.lay = QVBoxLayout(self.inside)
        self.lay.setContentsMargins(0, 0, 6, 0)

    def fit(self, wide):
        self.lay.activate()
        high = self.lay.totalHeightForWidth(wide) if self.lay.hasHeightForWidth() else self.lay.totalSizeHint().height()
        self.setFixedHeight(min(high, self.most))


class App(Core):
    takes_tab = True

    # ---- the look ----
    def _build(self, title):
        self.qt = QApplication.instance() or QApplication(sys.argv[:1])
        self.qt.setWindowIcon(QIcon(str(HERE / "veronica.ico")))
        self.qt.setQuitOnLastWindowClosed(False)
        if MAC:
            win.quiet_program()
            self.mac_keys = MacKeys(self)
            self.qt.installNativeEventFilter(self.mac_keys)
        self.command_text = HINT
        self.loop, self.size, self.top, self.put, self.last = QEventLoop(), text_size(), 0, 0, ("", True)
        self.panel = self.page = self.page_name = self.settings_window = self.files_window = self.bell_row = None
        self.broken_glass = False
        self.warn_rows, self.plan_buttons, self.scrolls, self.since, self.hint = {}, [], [], 0, None
        g = self.root = Glass(self)
        g.setWindowTitle(title)
        self.all = QVBoxLayout(g)
        self.all.setContentsMargins(*[water.EDGE] * 4)
        self.all.setSpacing(10)
        top, row = self._frame()
        row.setContentsMargins(16, 0, 14, 0)
        self.top_pane = top
        self.spark, self.box, self.gear = Words(), Box(self, self.enter), self._button("", self.menu, "gear")
        self.box.setAccessibleName("Command")
        self.box.setPlaceholderText(HINT)
        for x in (self.spark, self.box):
            row.addWidget(x)
        line = QHBoxLayout()
        line.setSpacing(8)
        self.close_button = self._button("", self.close_window, "close")
        self.close_button.setAccessibleName("Close")
        self.close_button.setToolTip("Close the window. Veronica goes on working. " + KEYS.replace(" ", "") + " opens it again")
        for b in (self.gear, self.close_button):
            b.setProperty("round", True)
            b.setProperty("bar", True)
        line.addWidget(top, 1)
        line.addWidget(self.gear)
        line.addWidget(self.close_button)
        self.all.addLayout(line)
        self.bells, self.place, self.told, self.pages = QVBoxLayout(), QVBoxLayout(), QVBoxLayout(), QVBoxLayout()           # alarms, the question, the report, a page
        for x in (self.bells, self.place, self.told, self.pages):
            x.setSpacing(10)
            self.all.addLayout(x)
        self.report, inside = self._frame(True)
        self.scroll = Scroll(260)
        self.told_lines = self.scroll.lay
        self.told_lines.setSpacing(4)
        self.progress = label("", LILAC)
        inside.addWidget(self.scroll)
        inside.addWidget(self.progress)
        self.told.addWidget(self.report)
        self.report.hide(), self.progress.hide()
        bottom = QHBoxLayout()
        bottom.setSpacing(6)
        self.mark, self.bottom = Words(), label("", SOFT, wrap=False)
        self.bottom.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.stop_button, self.undo_button = self._button(" Stop", None, "stop"), self._button(" Undo", self.undo, "undo")
        self.stop_button.pressed.connect(self._safe(self.stop))                      # at once, not when the mouse button goes up: a slipping mouse must not miss it
        self.gear.setAccessibleName("Settings")
        self.gear.setToolTip("Settings, later plans, files, history, quit")
        self.said, row = self._frame()                       # text directly on clear glass can't be read over a white window
        row.setContentsMargins(12, 5, 12, 5)
        row.setSpacing(5)
        row.addWidget(self.mark)
        row.addWidget(self.bottom, 1)
        bottom.addWidget(self.said, 1)
        bottom.addStretch(0)
        for x in (self.stop_button, self.undo_button):
            x.setProperty("bar", True)
            bottom.addWidget(x)
        self.all.addLayout(bottom)
        self._style()
        self.clock = QTimer()
        self.clock.setTimerType(Qt.PreciseTimer)
        self.clock.timeout.connect(self._flow)
        self._look_again()
        self.box.setFocus()

    def _style(self):
        """All sizes follow the text size of Windows"""
        s = self.size
        px = lambda n: f"{round(n * s)}px"
        self.wide = min(round(WIDE * s) + 2 * water.EDGE, self._screen().width() - 20)
        self.root.setStyleSheet(f"""
            QWidget {{ font-family: '{'.AppleSystemUIFont' if MAC else 'Segoe UI'}'; font-size: {px(13)}; font-weight: 500; color: {ink(TEXT)}; }}
            QLabel, QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
            QLabel[small="true"] {{ font-size: {px(12)}; }}
            QFrame[panel="true"] {{ background: transparent; border: none; }}
            QLineEdit {{ placeholder-text-color: {ink(SOFT)}; background: transparent; border: none; padding: {px(7)} 0; font-size: {px(15)}; selection-background-color: {BLUE}; }}
            QPushButton {{ background: transparent; border: none; padding: {px(6)} {px(14)}; }}
            QPushButton[on="true"] {{ color: white; }}
            QPushButton[line="true"] {{ text-align: left; padding: {px(8)} {px(14)}; }}
            QPushButton[round="true"] {{ text-align: center; padding: 0; }}
            QListWidget {{ background: rgba(255, 255, 255, 16); border: none; border-radius: {px(6)}; outline: none; }}
            QListWidget::item {{ padding: {px(5)} {px(6)}; border-radius: {px(5)}; }}
            QListWidget::item:selected {{ background: {BLUE}; color: white; }}
            QCheckBox {{ spacing: {px(8)}; }}
            QCheckBox::indicator {{ width: {px(15)}; height: {px(15)}; border-radius: 4px; border: 1px solid {ink(SOFT)}; background: transparent; }}
            QCheckBox::indicator:checked {{ background: {MINT}; border-color: {MINT}; image: url("{(HERE / 'check.svg').as_posix()}"); }}
            QScrollBar:vertical {{ background: transparent; width: 6px; }}
            QScrollBar::handle:vertical {{ background: rgba(140, 140, 150, 150); border-radius: 3px; min-height: 24px; }}
            QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; border: none; height: 0; }}
            QToolTip {{ background: #20233a; color: {TEXT}; border: 1px solid #55586e; }}""")
        for b in (self.gear, self.close_button):             # round, as high as the box
            b.setFixedSize(round(44 * s), round(44 * s))
        self.top_pane.setFixedHeight(round(44 * s))
        self.spark.draw("spark", LILAC, round(19 * s))
        for b in self.root.findChildren(Knob):
            b.color()
        self._bottom()

    def _colors(self):
        """It has become bright or dark behind the glass: other letters"""
        self._style()
        for x in self.root.findChildren(Words):
            x.color()

    def _flow(self):
        """The glass, 30 times a second while the box is open. An error: the plain look"""
        try:
            self.root.flow()
        except Exception as e:
            if self.root.glass:
                log.error("the glass", e)
            self.root.glass, self.broken_glass = False, True

    def _look_again(self):
        """Every 2 seconds: the user may have changed transparency, battery saver or the text size of Windows"""
        self.root.glass = glass_now() and not self.broken_glass
        if text_size() != self.size:
            self.size = text_size()
            self._style()
            self._fit()
        self.after(2000, self._look_again)

    def _screen(self):
        """The room on the screen where the window is. Before it is shown: where the mouse is"""
        return (self.root.screen() if self.root.isVisible() else QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()).availableGeometry()

    def _safe(self, fn):
        """An error in a button or a timer: one sentence, one line in the log"""
        def do(*_):
            try:
                fn()
            except Exception as e:
                self._went_wrong("a button", e)
        return do

    def _frame(self, column=False):
        f = Pane()
        f.setProperty("panel", True)
        lay = (QVBoxLayout if column else QHBoxLayout)(f)
        lay.setContentsMargins(16, 12, 14, 12)
        lay.setSpacing(8)
        return f, lay

    def _button(self, text, do, icon=None, line=False):
        """A button without risk. Also this one never gets the focus"""
        b = Knob(self, text, icon)
        b.setFocusPolicy(Qt.NoFocus)
        b.setCursor(Qt.PointingHandCursor)
        b.setProperty("line", line)
        if do:
            b.clicked.connect(self._safe(do))
        return b

    def _fit(self):
        """The window is as high as what is in it. Its top stays where it is"""
        room = self._screen()
        self._parts()
        parts = self.root.findChildren(QWidget)
        for x in parts:                                      # Qt shows new parts only a moment later, and hidden parts have no height
            if isinstance(x, (QLabel, QPushButton, QLineEdit, QCheckBox, QListWidget, QScrollArea)) or x.property("panel"):
                if not x.testAttribute(Qt.WA_WState_ExplicitShowHide):
                    x.show()
                x.ensurePolished()                           # its real letters, not the ones of an unstyled part

        def again():                                         # Qt keeps old heights: all parts must say theirs again, the inner ones first
            for x in reversed(parts):
                x.updateGeometry()
            for x in self.root.findChildren(QLayout):
                x.invalidate()
        again()
        for x in self.scrolls + [self.scroll]:
            x.most = round(room.height() * (0.3 if x is self.scroll else 0.55))
            x.fit(self.wide - 2 * water.EDGE - 30)
        again()
        self.all.activate()
        high = self.all.totalHeightForWidth(self.wide) if self.all.hasHeightForWidth() else self.all.totalSizeHint().height()
        self.root.resize(self.wide, high)
        low = room.bottom() - 10 + water.EDGE - high                      # never below the end of the screen
        if self.root.y() != self.put:                        # the user has moved it
            self.top = self.root.y()
        self.put = max(room.top() - water.EDGE + 8, min(self.top, low))       # after a high page it goes back to its place
        self.root.move(self.root.x(), self.put)
        self._bottom()
        if self.root.isVisible():
            self._flow()

    def _side(self):
        """In the top right corner of the screen, 10 points from the edges. Every time when the window comes, also if the user has moved it before"""
        room = self._screen()
        self.root.move(max(room.left(), room.right() + 1 - self.wide - 10 + water.EDGE), room.top() + 10 - water.EDGE)
        self.top = self.put = self.root.y()

    # ---- what core.py needs ----
    def run(self):
        if self.alive:
            self.loop.exec()

    def _destroy(self):
        self.root.close()
        self.root.deleteLater()
        self.loop.quit()

    def draw(self):
        self.qt.processEvents()

    def after(self, ms, fn):
        QTimer.singleShot(ms, self._safe(lambda: self.alive and fn()))

    def typed(self):
        return self.box.text()

    def set_box(self, text):
        self.box.setText(text)

    def focus(self):
        x = self.root.focusWidget() if self.root.isActiveWindow() else None
        return "box" if x is self.box else ""

    def _cursor(self):
        self.root.activateWindow()
        self.box.setFocus()

    def _to_box(self):
        """Inside of this window only: Qt does not bring the window to the front for it"""
        self.box.clear()
        self.box.setPlaceholderText(self.how())
        self.box.setFocus()

    def _line(self, text, tag):
        if tag == "command":                                 # a new command: the old report goes, the box shows the command until it is done
            clear(self.told_lines)
            self.command_text = text.removeprefix("> ")
            self.box.setPlaceholderText(self.command_text)
        else:
            if not self.busy or self.quiet:                  # nobody asked for it just now, for example a reminder: it stays
                self.since = 0
            self.told_lines.addWidget(label(text))
            self.last = (text, True)
        self._report()

    def _report(self):
        lines = self.told_lines.count()
        self.scroll.setVisible(lines > 0)
        self.report.setVisible((lines > 0 or not self.progress.isHidden()) and not self.card_text and not self.page)
        self._fit()
        self.scroll.verticalScrollBar().setValue(0)

    def _status(self, text, color):
        working = text.endswith("...") and self.busy and not self.quiet and self.ready
        self.progress.setText(text)
        self.progress.setVisible(working)
        if self.hint and self.card_text and color == core.RED:                       # the line of the question says what was wrong
            self.hint.setText(text)
            self.hint.setVisible(True)
            self.hint.paint(LIGHT_RED)
        self._report()

    def _active(self):
        self._fit()

    def _parts(self):
        """Only the search box. The other parts come when they are useful"""
        self.stop_button.setVisible(self.busy and not self.quiet and self.ready)
        self.undo_button.setVisible(self.told_lines.count() > 0 and not self.busy and not self.report.isHidden())
        self.close_button.setVisible(not self.active)        # the window came by itself, for example for a reminder: without the keyboard Escape does not reach it
        self.said.setVisible(bool(self._bottom_text()[0]))

    def _bottom_text(self):
        """Something that the user must know now, -> (text, is it good, quiet). While the card shows the result, it is not here too"""
        now = self.status_text
        told = self.told_lines.count() > 0 and not self.report.isHidden()
        quiet = now == "Ready." or now.endswith("...") and self.ready or now.startswith("I need") or bool(self.hint) and now == self.hint.text()
        text, good = (self.note_text if self.pretend or self.only else "", True) if quiet else (now, now.startswith("Loading"))
        if told and (quiet or any(now == self.told_lines.itemAt(i).widget().text() for i in range(self.told_lines.count()))):
            text = ""
        return text, good, quiet

    def _bottom(self):
        text, good, quiet = self._bottom_text()
        self.all.activate()                                  # now the width is right
        self.mark.draw("check" if quiet and self.last[0] and good else "dot", MINT if good else AMBER, round(15 * self.size))
        self.bottom.paint(SOFT if quiet or good else LIGHT_RED)
        self.bottom.setText(self.bottom.fontMetrics().elidedText(text.replace("\n", " "), Qt.ElideRight, max(20, self.bottom.width())))
        self.bottom.setToolTip(text)

    def _on_result(self, data):
        result = data[0]
        before = len(self.lines)
        super()._on_result(data)
        if not self.alive:
            return
        if not self.busy:
            self.box.setPlaceholderText(HINT)
        if len(self.lines) > before:
            done = result if isinstance(result, list) else [result]
            self.last = (self.last[0], all(a.get("ok", a["kind"] == "done") for a in done))
            self.since = 0                                   # the answer stays until the next command or until the box closes
        if self.is_shown():
            self._fit()

    def _note(self, text):
        if self.page_name == "Files":
            self.files_note.setText(text)
        self._fit()

    # ---- cards ----
    def _card(self, text, icon, color, where):
        """A frame with an icon and a title -> (frame, layout, title)"""
        f, lay = self._frame(True)
        top, mark, title = QHBoxLayout(), Words(), label(text, color)
        title.paint(color, f"font-weight: 600; font-size: {round(15 * self.size)}px;")
        mark.draw(icon, color, round(19 * self.size))
        top.setSpacing(8)
        top.addWidget(mark, 0, Qt.AlignTop)
        top.addWidget(title, 1)
        lay.addLayout(top)
        where.addWidget(f)
        return f, lay, title

    def _panel(self, text, icon, color, about=""):
        if self.page:
            self._page_end()                                 # a question is never hidden
        self.panel, lay, self.title = self._card(text, icon, color, self.place)
        self.hint = label(about, SOFT)
        self.hint.setVisible(bool(about))
        lay.addWidget(self.hint)
        self.row, self.count = QHBoxLayout(), label("", SOFT, True, wrap=False)
        self.row.setSpacing(8)
        return lay

    def _panel_done(self, lay):
        self.row.addStretch(1)
        self.row.addWidget(self.count)
        lay.addLayout(self.row)
        self._count_text(round(self.wait))
        self._report()

    def _panel_end(self):
        clear(self.place)
        self.panel = self.hint = None
        self.box.setPlaceholderText(self.command_text if self.busy else HINT)
        self._report()

    def _count_text(self, seconds):
        text = f"No answer in {f'{(seconds + 59) // 60} min' if seconds > 60 else f'{seconds} s'} = No"
        if self.panel and self.count.text() != text:
            self.count.setText(text)

    def _question(self, q):
        if q.choices:
            lay = self._panel(q.text, "ask", TEXT, self.how())
            files = self.choice_box = QListWidget()
            files.setFocusPolicy(Qt.NoFocus)
            files.addItems([f"{i}   {x}" for i, x in enumerate(q.choices, 1)])
            files.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            files.setFixedHeight(min(7, len(q.choices)) * (files.sizeHintForRow(0) + 1) + 4)
            take = lambda: files.selectedItems() and self.answer(q, files.currentRow())
            files.itemDoubleClicked.connect(self._safe(take))
            lay.addWidget(files)
        else:
            lay = self._panel(q.text, "warn" if q.full else "ask", AMBER if q.full else TEXT, (RISKY.get(q.tool, "") + " " + self.how()).strip())
        self._panel_done(lay)

    def _reply(self, a):
        lay = self._panel(a["question"], "ask", TEXT, self.how())
        if not self.buttons:
            self.quick, grid = [], QGridLayout()
            grid.setSpacing(6)
            for i, t in enumerate(QUICK.get(a["question"], [])):
                self.quick.append(self._button(t, lambda t=t: self.reply(t.lower() if t.startswith("In ") else t)))
                grid.addWidget(self.quick[-1], i // 3, i % 3)
            if self.quick:
                lay.addLayout(grid)
        self._panel_done(lay)

    def _countdown(self, text):
        lay = self._panel(text, "warn", AMBER)
        self.cancel_button = self._button("Cancel", None)
        self.cancel_button.pressed.connect(self._safe(self.cancel_count))
        self.row.addWidget(self.cancel_button)
        self.row.addStretch(1)
        lay.addLayout(self.row)
        self._report()

    def _countdown_text(self, text):
        self.title.setText(text)

    def _bar(self, text, icon, color, button, do):
        f, lay, _ = self._card(text, icon, color, self.bells)
        b = self._button(button, do)
        lay.itemAt(0).layout().addWidget(b, 0, Qt.AlignTop)
        self._fit()
        return f, b

    def _bar_end(self, f):
        f.hide()
        self.bells.removeWidget(f)
        f.deleteLater()
        self._fit()

    def _bell(self, texts):
        if self.bell_row:
            self._bar_end(self.bell_row)
        self.bell_row, self.quiet_button = self._bar("\n".join(texts), "bell", MINT, "Stop ringing", self.stop_ringing)

    def _bell_end(self):
        self._bar_end(self.bell_row)
        self.bell_row = None

    def _warning(self, sid, text):
        self.warn_rows[sid], self.warn_button = self._bar(text, "warn", AMBER, "Cancel", lambda: self._skip(sid))

    def _warning_end(self, sid):
        self._bar_end(self.warn_rows.pop(sid))

    # ---- keys ----
    def escape_key(self):
        if self.page and not self.card_text:
            self.stay = False
            self._page_end()
        else:
            self.escape()

    def close_window(self):
        """The X and Alt + F4: only out of sight, Veronica goes on. An open question gets a No and a countdown is cancelled: nothing may wait or go on unseen"""
        self.stay = False
        if self.card_text:
            self.escape()
        if self.first_x():                                   # the window stays a moment, so the user can read it. A second X hides it at once
            since = self.since = steady()
            return self.after(8000, lambda: self.since == since and not self.card_text and not self.busy and self.hide())
        self.hide()

    # ---- pages, from the gear ----
    def _page(self, name):
        """An empty page in the place of the report -> its layout"""
        self._page_end()
        self.page_name = name
        self.page, lay = self._frame(True)
        top = QHBoxLayout()
        back = self._button("", self._page_end if name == "Veronica" else self.menu, "back")
        back.setProperty("round", True)
        back.setFixedSize(round(28 * self.size), round(28 * self.size))
        top.addWidget(back)
        top.addWidget(label(name, bold=True), 1)
        lay.addLayout(top)
        inside = Scroll(400)
        inside.lay.setSpacing(6)
        self.scrolls = [inside]
        lay.addWidget(inside)
        self.pages.addWidget(self.page)
        return inside.lay

    def _page_end(self):
        clear(self.pages)
        self.page = self.page_name = self.settings_window = self.files_window = None
        self.scrolls, self.plan_buttons = [], []
        self._report()

    def menu(self):
        if self.page_name == "Veronica":
            return self._page_end()
        if self.card_text:                                   # first the question
            return self.say(self.how(), core.RED)
        lay = self._page("Veronica")
        waiting = len(self.plans or [])
        for text, do in (("Settings", self.show_settings), (f"Later plans ({waiting})", self.show_later), *([("Files", self.files)] if not self.pretend and not self.only else []), ("Forget my history", lambda: (self._page_end(), self.forget())), ("Quit", self.quit)):
            lay.addWidget(self._button(text, do, line=True))
        lay.addWidget(label("\n".join(x for x in (self.note_text, f"Veronica {log.VERSION}") if x), SOFT, True))
        self._report()

    def show_later(self):
        lay = self._page("Later plans")
        if not self.plans:
            lay.addWidget(label("Nothing is planned.", SOFT))
        for p in self.plans or []:
            lay.addWidget(label(("Missed: " if p["missed"] else "") + f"{p['when']}: {p['what']}", LIGHT_RED if p["missed"] else TEXT))
            row, now = QHBoxLayout(), None
            cancel = self._button("Cancel", lambda i=p["id"]: self._with_plan(self.runner.cancel, i))
            row.addWidget(cancel)
            if p["missed"]:
                now = self._button("Run it now", lambda i=p["id"]: self._with_plan(self.runner.run_now, i))
                row.addWidget(now)
            row.addStretch(1)
            lay.addLayout(row)
            self.plan_buttons.append((cancel, now))
        self._report()

    def _plans(self):
        if self.page_name == "Later plans":
            self.show_later()

    def files(self):
        """Which folders to leave out, and the index itself"""
        if not self.ready:
            return self._on_broken() if self.broken else self.say("The model is still loading.")
        lay = self._page("Files")
        page = self.files_window = self.page
        lay.addWidget(label("Veronica keeps a list with the names of your files, only on this " + ("Mac" if MAC else "PC") + ". It never reads what is in a file. System, program and hidden folders are not in it.", SOFT, True))
        self.files_note = label(self.note_text, TEXT, True)
        lay.addWidget(self.files_note)
        lay.addWidget(label("Also leave out these folders:"))
        box = QListWidget()
        box.setFocusPolicy(Qt.NoFocus)
        box.addItems(self.settings.get("leave_out"))
        box.setFixedHeight(round(90 * self.size))
        lay.addWidget(box)

        def change(folder, out):
            if folder and self.user(lambda: self.submit(lambda: self.index_out(folder, out))) and self.page is page:
                self._page_end()

        def add():
            folder = QFileDialog.getExistingDirectory(self.root, "Leave out this folder")
            change(folder and str(Path(folder)), True)
        grid = QGridLayout()
        grid.setSpacing(6)
        grid.addWidget(self._button("Add a folder", add), 0, 0)
        grid.addWidget(self._button("Take it off the list", lambda: box.selectedItems() and change(box.currentItem().text(), False)), 0, 1)
        lay.addLayout(grid)
        if not self.settings.get("file_index"):
            grid.addWidget(self._button("Make the file index", lambda: self.user(lambda: self.submit(self.index_make)) and self._page_end()), 1, 0, 1, 2)
            return self._report()

        self.index_button = self._button("Delete the file index", self.ask_index)
        grid.addWidget(self.index_button, 1, 0, 1, 2)
        self._report()

    def _files_end(self):
        if self.files_window:
            self._page_end()

    def show_settings(self):
        lay = self._page("Settings")
        self.settings_window = self.page
        on, note = self.sign_in()

        def button(text, value, change, about):
            b = QCheckBox(text)
            b.setFocusPolicy(Qt.NoFocus)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(value)
            b.on = b.isChecked

            def do():
                now, say = change(b.isChecked())
                b.setChecked(now)
                self.settings_note.setText(say)
                self.settings_note.setVisible(bool(say))
                self._fit()
            b.clicked.connect(self._safe(do))
            lay.addWidget(b)
            lay.addWidget(label(about, SOFT, True))
            return b
        self.sign_button = button("Start Veronica when I sign in", on, self.sign_in, "It waits hidden, and " + KEYS.replace(" ", "") + " opens the box. Alarms and reminders ring only while Veronica runs.")
        self.office_button = button("Close the Office activation window", self.settings.get("close_office"), lambda x: self.set_setting("close_office", x), 'Only "Microsoft Office Activation Wizard", only its button "Close".')
        if MAC:                                              # this window of Office is only on Windows
            self.office_button.hide(), lay.itemAt(lay.count() - 1).widget().hide()
        self.text_button = button("Show reminder text in notifications", self.settings.get("reminder_text"), lambda x: self.set_setting("reminder_text", x), 'Off: the notification only says "Reminder from Veronica".')
        lay.addWidget(label("Glass strength"))
        row, self.glass_buttons = QHBoxLayout(), {}

        def strength(name):
            now, say = self.set_setting("glass_strength", name)
            for x, b in self.glass_buttons.items():
                b.setProperty("on", x == now)
            self.settings_note.setText(say)
            self.settings_note.setVisible(bool(say))
            self._style()
            self._fit()
        for name in water.STRENGTH:
            b = self.glass_buttons[name] = self._button(name.capitalize(), lambda n=name: strength(n))
            b.setProperty("on", name == self.settings.get("glass_strength"))
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addWidget(label("Clear shows the most of what is behind the window.", SOFT, True))
        self.settings_note = label(note, LIGHT_RED, True)
        self.settings_note.setVisible(bool(note))
        lay.addWidget(self.settings_note)
        lay.addWidget(label("The other settings", bold=True))
        for name, value, about in self.other_settings(("glass_strength",)):
            lay.addWidget(label(f"{name}: {value}"))
            lay.addWidget(label(about, SOFT, True))
        path = str(self.settings.file).replace("\\", "\\\u200b")                  # a long path may break at each folder
        lay.addWidget(label(f"They are in this file, each with an explanation:\n{path}\nFixed: no answer in {self.wait:.0f} seconds means no. Restart, shut down and sleep have a countdown.\nVeronica {log.VERSION}", SOFT, True))
        self._report()

    def _settings_end(self):
        self._page_end()

    # ---- show and hide ----
    def hwnd(self):
        return self.root.number

    def is_shown(self):
        return self.root.isVisible()

    def show(self):
        """Ctrl + Alt + Space. The app in front was noted before"""
        self.active = True                                   # no X: Escape closes it
        self._visible()
        win.to_front(self.hwnd())
        self.root.activateWindow()
        self.box.setFocus()
        self.box.selectAll()

    def _visible(self):
        """A question of a later plan or an alarm comes while the window is hidden: show it without taking the keyboard"""
        if not self.root.isVisible():
            self.root.glass = glass_now() and not self.broken_glass
            self._fit()
            self._side()
            self._flow()                                     # the glass is ready before the box is seen
            self.clock.start(33)
            self.root.setAttribute(Qt.WA_ShowWithoutActivating)
            if MAC:
                win.without_keyboard()
            self.root.show()
            self._fit()

    def hide(self):
        """Only out of sight. Later plans still run"""
        if self.page:
            self._page_end()
        if not self.busy:
            clear(self.told_lines)
            self._report()
        self.stay = False
        self._tab_keys(False)
        self.clock.stop()
        self.root.hide()
        if MAC and win.front_pid() == win.os.getpid():
            win.give_back()


if __name__ == "__main__":
    core.main(App)
