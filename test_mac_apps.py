"""python test_mac_apps.py      Clicking, typing, keys and windows on a Mac, with an own small app (checks/mac_target.m) that writes down every click it really gets.
For the Macs of GitHub: it takes the keyboard. It opens and closes only its own app, and Terminal to see that nothing is typed there."""
import os, plistlib, shutil, subprocess, sys, tempfile, threading, time, uuid
from pathlib import Path
import safety                                                # first: it takes in mac_safety
import mac, mac_rings, mac_ui
from mac_tools import Mac
from runner import Runner, lines
from engine import PlanError
from test_count import Count
from test_translate import Script, ready

count = Count("mac apps")
ok, HERE = count.ok, Path(__file__).resolve().parent
BOX = Path(tempfile.mkdtemp(prefix="test_mac_apps_", dir=HERE))
APP, OUT = BOX / "VeronicaTarget.app", BOX / "VeronicaTarget.app.txt"


class World:
    def __init__(self, name):
        self.asked, self.told, self.answer = [], [], True
        self.t = Mac(BOX / name, [BOX], self.told.append)
        self.r = Runner(Script(), BOX / name, self._ask, tools=self.t.tools, front=self.t.front, wait=20)

    def _ask(self, q):
        self.asked.append(q["question"])
        return self.answer(q) if callable(self.answer) else 0 if self.answer is True and q.get("choices") else self.answer

    def run(self, *steps, answer=True):
        self.asked, self.answer = [], answer
        p = ready(*steps)
        del p["status"]
        try:
            r = self.r.engine.run({"plan_version": "2", "goal": "", **p})
        except PlanError as e:
            return {"ok": False, "how": ["refused"], "lines": [str(e.say)]}
        self.last = r["run_id"]
        return {**r, "how": [x.get("reason") or x["status"] for x in r["steps"].values()], "lines": lines(r)}


def clicks():
    return OUT.read_text().split("\n")[1:-1] if OUT.exists() else []


def build():
    (APP / "Contents/MacOS").mkdir(parents=True)
    (APP / "Contents/Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier": "io.github.hetavin.veronica.target", "CFBundleName": "VeronicaTarget", "CFBundleExecutable": "VeronicaTarget", "CFBundlePackageType": "APPL"}))
    subprocess.run(["/usr/bin/clang", "-fobjc-arc", "-framework", "Cocoa", str(HERE / "checks/mac_target.m"), "-o", str(APP / "Contents/MacOS/VeronicaTarget")], check=True)
    subprocess.run(["/usr/bin/open", str(APP)], check=True)


def until(what, seconds=15):
    end = time.time() + seconds
    while time.time() < end:
        if what():
            return True
        time.sleep(0.05)
    return False


def field(hwnd):
    return next((x["id"] for x in mac_ui.names(hwnd) if x["kind"] == "text box"), None)


def look_at_letters():
    """Which way tells the letter of a key?"""
    import Quartz as Q
    from AppKit import NSEvent
    for code in (0, 8, 24):
        e = Q.CGEventCreateKeyboardEvent(None, code, True)
        print("   key", code, "CG", repr(Q.CGEventKeyboardGetUnicodeString(e, 4, None, None)), "source", repr(Q.CGEventKeyboardGetUnicodeString(Q.CGEventCreateKeyboardEvent(Q.CGEventSourceCreate(Q.kCGEventSourceStateHIDSystemState), code, True), 4, None, None)), "NS", repr(NSEvent.eventWithCGEvent_(e).charactersIgnoringModifiers()))


def tests():
    look_at_letters()
    if not mac_ui.allowed():
        return ok(False, "macOS has not allowed Accessibility here: clicking and typing are NOT TESTED")
    build()
    w = World("engine")
    pid = lambda: next((x["pid"] for x in mac.running() if x["id"] == "io.github.hetavin.veronica.target"), None)
    ok(until(lambda: pid() and OUT.exists() and "ready" in OUT.read_text()) and until(lambda: w.t.before.app() == pid()), "the test app is in front")
    me, hwnd = pid(), w.t.before.window()
    ok(hwnd and mac_ui.title(hwnd) == "Veronica target" and w.t.front()["class"] == "io.github.hetavin.veronica.target", f"its window: {hwnd and mac_ui.title(hwnd)} {w.t.front()}")
    box = lambda: mac_ui._value(mac_ui.things[field(hwnd)])

    def empty():
        x = mac_ui.things[field(hwnd)]
        mac_ui.A.AXUIElementSetAttributeValue(x, "AXFocused", True)
        mac_ui.A.AXUIElementSetAttributeValue(x, "AXValue", "")
        time.sleep(0.1)

    # buttons
    found = {x["name"]: x for x in mac_ui.names(hwnd)}
    ok({"Save", "Delete account", "Go", "Ask me", "Off", "Send"} <= set(found) and not found["Off"]["on"], f"the buttons: {list(found)}")
    r = w.run(("ui.list", {}))
    ok(r["ok"] and any("Save" in x for x in r["steps"]["s1"]["output"]["items"]), r["lines"])
    r = w.run(("ui.click", {"target": "save"}))
    ok(r["ok"] and not w.asked and clicks() == ["Save"], f"Save: {r['lines']} {w.asked} {clicks()}")
    for target in ("Delete account", "Send", "Go"):
        n = len(clicks())
        r = w.run(("ui.click", {"target": target}), answer=False)
        ok(len(w.asked) == 1 and r["how"] == ["denied"] and len(clicks()) == n, f"{target} without a Yes: {w.asked} {clicks()}")
        r = w.run(("ui.click", {"target": target}))
        ok(until(lambda: clicks()[n:] == [target], 3) and len(w.asked) == 1, f"{target} with a Yes, exactly once: {clicks()[n:]} {r['lines']}")
    n = len(clicks())
    for target in ("Off", "Delete", "Nothing here", "Empty Trash"):
        r = w.run(("ui.click", {"target": target}))
        ok(not r["ok"] and len(clicks()) == n, f"{target} is not clicked: {r['lines']}")
    # typing
    empty()
    text = "Hello wörld, is B 123 \u4f60 \U0001f600 'x' end"
    r = w.run(("ui.type", {"text": text}))
    ok(r["ok"] and box() == text, f"typing: {box()!r} {r['lines']} {w.asked}")
    n = len(clicks())
    r = w.run(("ui.press", {"keys": "enter"}), answer=False)
    ok(len(w.asked) == 1 and "Send" in w.asked[0] and len(clicks()) == n, f"enter would press the blue button: {w.asked} {clicks()[n:]}")
    r = w.run(("ui.press", {"keys": "enter"}))
    ok(until(lambda: clicks()[n:] == ["Send"], 3), f"with a Yes it sends once: {clicks()[n:]} {r['lines']}")
    empty()
    n = len(clicks())
    r = w.run(("ui.type", {"text": "hi"}), ("ui.press", {"keys": "enter"}), answer=False)
    ok(r["how"] == ["succeeded", "denied"] and len(clicks()) == n, f"type and enter asks: {r['how']} {w.asked}")
    empty()
    w.run(("ui.type", {"text": "abc"}))
    r = w.run(("ui.press", {"keys": "cmd a"}), ("ui.press", {"keys": "backspace"}))
    ok(r["ok"] and box() == "", f"cmd a, backspace: {box()!r} {r['lines']}")
    for keys in ("cmd shift q", "cmd alt esc", "cmd space", "cmd tab", "ctrl f2", "win", "cmd delete", "shift delete"):
        r = w.run(("ui.press", {"keys": keys}))
        ok(not r["ok"] and mac.alive(me), f"{keys} is never pressed: {r['lines']}")
    r = w.run(("ui.press", {"keys": "cmd enter"}), answer=False)
    ok(r["how"] == ["denied"] and w.asked, f"cmd enter asks: {w.asked}")
    # the focus changes while Veronica asks: not pressed without a new question
    n = len(clicks())

    def change(q):
        if len(w.asked) == 1:                                # the app shows its own question now: enter would press OK there, not Send
            mac_ui.press_it(hwnd, found["Ask me"]["id"], "Ask me")
            until(lambda: mac_ui.waiting(hwnd), 5)
            time.sleep(0.5)
        return len(w.asked) == 1
    r = w.run(("ui.press", {"keys": "enter"}), answer=change)
    ok(clicks()[n:] == ["Ask me"], f"another question came after the Yes: {w.asked} {clicks()[n:]} {r['lines']}")
    # the question of an app
    ok(until(lambda: mac_ui.waiting(hwnd), 5), "its question is seen")
    r = w.run(("ui.click", {"target": "ok"}), answer=False)
    ok(len(w.asked) >= 1 and "SHEET OK" not in clicks(), f"OK in a question about deleting asks: {w.asked} {r['lines']}")
    r = w.run(("ui.press", {"keys": "enter"}), answer=False)
    ok(w.asked and "SHEET OK" not in clicks(), f"enter there asks too: {w.asked}")
    r = w.run(("ui.click", {"target": "cancel"}))
    ok(until(lambda: "SHEET CANCEL" in clicks(), 3), f"cancel: {r['lines']} {clicks()[n:]} {w.asked}")
    # windows
    was = mac_ui._box(mac_ui.things[hwnd])
    for side in ("left", "right", "maximize", "minimize"):
        r = w.run(("window.arrange", {"side": side}))
        ok(r["ok"] and mac_ui.is_arranged(hwnd, side), f"{side}: {r['lines']} {mac_ui._box(mac_ui.things[hwnd])}")
        w.r.engine.undo(w.last)
        ok(until(lambda: not mac_ui.get(mac_ui.things[hwnd], "AXMinimized") and all(abs(a - b) < 3 for a, b in zip(was, mac_ui._box(mac_ui.things[hwnd]))), 4), f"undo {side}")
    until(lambda: mac_ui.bring(hwnd), 5)
    ok(w.run(("ui.scroll", {"by": -10}))["ok"], "scroll")
    r = w.run(("window.desktop", {}))
    ok(until(lambda: mac._app_of(me).isHidden(), 4), f"show the desktop: {r['lines']}")
    w.r.engine.undo(w.last)
    ok(until(lambda: not mac._app_of(me).isHidden(), 4), "and back")
    until(lambda: mac_ui.bring(hwnd), 5)
    # another app comes to the front in the middle of typing: no letter lands anywhere else
    empty()
    pad = BOX / "pad.txt"
    pad.write_text("")
    threading.Timer(0.5, lambda: subprocess.run(["/usr/bin/open", "-a", "TextEdit", str(pad)])).start()
    r = w.run(("ui.type", {"text": "0123456789" * 30}))
    other = next((x for x in mac.windows() if x["app"] == "com.apple.TextEdit" and "pad" in x["title"]), None)
    text = other and mac_ui._value(next(x for x, role in mac_ui._tree(other["hwnd"]) if role == "AXTextArea"))
    ok(not r["ok"] and text == "" and ("0123456789" * 30).startswith(box()) and len(box()) < 300, f"stopped after {len(box())} letters, in the other app: {text!r}, {r['lines']}")
    # typing into TextEdit after "open": into its new window
    r = w.run(("file.open", {"path": str(pad)}), ("ui.type", {"text": "hello from veronica"}))
    ok(mac_ui._value(next(x for x, role in mac_ui._tree(other["hwnd"]) if role == "AXTextArea")) == "hello from veronica" or not r["ok"], f"open and type: {r['lines']} {w.asked}")
    print("   open and type:", r["lines"], w.asked)
    subprocess.run(["/usr/bin/open", "-a", "Finder"])
    until(lambda: (w.t.before() or {}).get("class") == "com.apple.finder", 8)
    r = w.run(("window.switch", {"name": "textedit"}))
    ok(r["ok"] and w.t.front()["class"] == "com.apple.TextEdit", f"switch: {r['lines']}")
    r = w.run(("ui.press", {"keys": "cmd z"}))
    print("   cmd z:", r["lines"])
    # the pages of System Settings
    import mac_switches
    for page in mac_switches.PAGES:
        r = w.run(("settings.open", {"page": page}))
        time.sleep(1.2)
        n2 = next((x["title"] for x in mac.windows() if x["app"] == "com.apple.systempreferences"), None)
        print(f"   page {page}: {n2}")
        ok(r["ok"], f"page {page}")
    ok(mac.start("https://example.com") and mac.start("x-apple.systempreferences:evil") and mac.start("/bin/sh"), "only pages of System Settings")
    # never into a terminal
    subprocess.run(["/usr/bin/open", "-a", "Terminal"])
    ok(until(lambda: (w.t.before() or {}).get("class") == "com.apple.Terminal", 15), "Terminal is in front")
    until(lambda: w.t.before.window(), 5)
    for step in (("ui.type", {"text": "echo hi"}), ("ui.press", {"keys": "enter"})):
        r = w.run(step)
        ok(r["how"] == ["refused"] and "terminal" in r["lines"][0], f"{step[0]} into Terminal: {r['lines']}")
    # without the permission nothing works, and it says why
    real, ask = mac_ui.allowed, mac_ui.ask_allowed
    mac_ui.allowed = mac_ui.ask_allowed = lambda: False
    n = len(clicks())
    for step in (("ui.type", {"text": "x"}), ("ui.click", {"target": "Save"}), ("ui.press", {"keys": "a"}), ("window.arrange", {"side": "left"}), ("ui.list", {})):
        r = w.run(step)
        ok(not r["ok"] and len(clicks()) == n, f"{step[0]} without the permission: {r['lines']}")
    mac_ui.allowed, mac_ui.ask_allowed = real, ask


def end():
    for x in mac.running():
        if x["id"] in ("io.github.hetavin.veronica.target", "com.apple.TextEdit", "com.apple.Terminal", "com.apple.systempreferences"):
            mac.quit_app(x["pid"])


def main():
    from AppKit import NSApplication
    from PyObjCTools import AppHelper
    mac_rings.SERVICE = f"Veronica test {uuid.uuid4().hex[:8]}"
    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(1)

    def work():
        try:
            tests()
        except Exception as e:
            import traceback
            traceback.print_exc()
            ok(False, f"broke: {e!r}")
        try:
            end()
            from test_mac import forget
            forget()
            shutil.rmtree(BOX, ignore_errors=True)
        finally:
            bad = count.end()
            sys.stdout.flush()
            os._exit(bool(bad))
    threading.Thread(target=work, daemon=True).start()
    AppHelper.runConsoleEventLoop(installInterrupt=False)


if __name__ == "__main__":
    main()
