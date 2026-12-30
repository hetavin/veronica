"""For the tests: small helpers for the parts of the window (Qt)"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget
from window import App


def middle(b):
    """The middle of a button in real pixels of the screen"""
    p, ratio = b.mapToGlobal(b.rect().center()), b.devicePixelRatio()
    return round(p.x() * ratio), round(p.y() * ratio)


def text(b):
    return b.text()


def words(widget):
    """All texts that are in a part of the window"""
    return " | ".join(x.text() for x in widget.findChildren(QWidget) if hasattr(x, "text") and x.text())


def press(b):
    """Like a click, for a button without risk"""
    b.click()


def can_focus(b):
    return b.focusPolicy() != Qt.NoFocus


def put(box, text):
    """Text into the command box, with the focus"""
    box.setText(text), box.setFocus()


def plan_button(app, i, now=False):
    """Cancel or "Run it now" of a later plan, on the page Later plans"""
    if app.page_name != "Later plans":
        app.show_later()
        app.draw()
    return app.plan_buttons[i][now]
