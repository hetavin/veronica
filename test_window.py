"""The window. Nothing of the user is touched: pretend tools and a test folder that is deleted at the end.
python test_window.py            the window itself, with answers that the test gives instead of the model. REAL keys and REAL mouse clicks, about a minute:
                                 please don't use mouse and keyboard then. A key or click is only sent if the MindSync window is in front
                                 It waits until nobody has used the PC for 20 seconds (at most 60 s, or --wait 600). Only one part: its name, for example files
python test_window.py --real     the 11 commands of prompt 6 with the real model and the real tools (screen lock only pretend). Opens a copy of the classic Notepad (Excel is not opened), changes the volume and puts it back
python test_window.py --start    10 starts: how long until the window is there and until the model is ready"""
import ctypes, json, os, shutil, statistics, subprocess, sys, tempfile, threading, time
from test_count import Count
from datetime import datetime, timedelta
from pathlib import Path
import core, private, test_look as look, safety, test_copies, try_folder, win
from check_tools import HERE
from engine import SAY, load, save
from pretend import Pretend
from runner import Runner
from test_translate import Script, ready, says
from windows_tools import Windows

test_copies.guard()
count = Count("window")
ok = count.ok
PATH = "{{steps.s1.output.path}}"
DELETE = lambda: says(ready(("fs.pick", {"query": "old"}), ("fs.delete", {"path": PATH})), ask_first=True)
u = win.user32
u.WindowFromPoint.restype, u.WindowFromPoint.argtypes = win.w.HWND, [win.w.POINT]
REAL_KEY = win.real_key
win.real_key = lambda: REAL_KEY() or keys.count              # the keys of a test are made by a program, and Windows says so. In a test they count, but not where keys.count is False


class keys:
    count = True


u.GetAncestor.restype, u.GetAncestor.argtypes = win.w.HWND, [win.w.HWND, ctypes.c_uint]


class Hands:
    """What a user does, with real keys and the real mouse. The app runs in the main thread, the hands in another"""

    def __init__(self, app):
        self.app = app

    def do(self, fn):
        """Runs fn in the thread of the window and gives its result"""
        box, over = [], threading.Event()
        self.app.news.put(("call", lambda: (box.append(fn()), over.set())))
        if not over.wait(20):
            raise TimeoutError("the window does not answer")
        return box[0]

    def until(self, fn, seconds=10):
        end = time.time() + seconds
        while time.time() < end:
            if self.do(fn):
                return True
            time.sleep(0.03)
        return False

    def top(self):
        """Is the window above all others?"""
        return bool(u.GetWindowLongW(self.app.hwnd(), -20) & 8)

    def front(self):
        """Is it safe to send a key?"""
        return self.do(lambda: u.GetForegroundWindow() == self.app.hwnd()) or self.do(self.app.show) or self.do(lambda: u.GetForegroundWindow() == self.app.hwnd())

    def key(self, *codes):
        if not self.front():
            raise RuntimeError("the window is not in front: no key is sent")
        for c in codes:
            u.keybd_event(c, 0, 0, 0)
        for c in reversed(codes):
            u.keybd_event(c, 0, 2, 0)
        time.sleep(0.12)

    def text(self, text):
        self.do(lambda: look.put(self.app.box, text))

    def command(self, text):
        self.text(text)
        self.key(0x0D)

    def keys(self, text):
        """Real keys for letters, without Enter"""
        for c in text:
            self.key(*([0x10] if c.isupper() else []), ord(c.upper()))

    def type(self, text, wait=1.1):
        """An answer: waits until the question may be answered, then letter by letter and Enter"""
        time.sleep(wait)
        self.keys(text)
        self.key(0x0D)

    def click(self, get, wait=0.6):
        """A real click on a button of the window. The mouse goes back to its place"""
        time.sleep(wait)
        x, y, mine = self.do(lambda: (*look.middle(get()), self.app.hwnd()))
        old = win.w.POINT()
        u.GetCursorPos(ctypes.byref(old))
        u.SetCursorPos(x, y)
        try:
            for i in range(20):                              # the user or Windows may show something there for a moment
                over = u.GetAncestor(u.WindowFromPoint(win.w.POINT(x, y)), 2)
                if over == mine:
                    break
                time.sleep(0.2)
            else:
                raise RuntimeError(f"another window is over the button, no click: {safety.front_window(over)}, the MindSync window is {self.do(lambda: (self.app.is_shown(), self.top()))}")
            u.SetCursorPos(x, y)
            u.mouse_event(2, 0, 0, 0, 0)
            time.sleep(0.05)
            u.mouse_event(4, 0, 0, 0, 0)
            time.sleep(0.15)
            now = win.w.POINT()
            u.GetCursorPos(ctypes.byref(now))
            if (now.x, now.y) != (x, y):
                raise RuntimeError("somebody moved the mouse during a click: run the test again and don't touch the mouse")
        finally:
            u.SetCursorPos(old.x, old.y)

    def shown(self):
        return self.do(lambda: "\n".join(self.app.lines).split("\n"))

    def free(self, seconds=30):
        return self.until(lambda: self.app.ready and not self.app.busy and not self.app.waiting, seconds)

    def asked(self):
        return self.until(lambda: self.app.question or self.app.reply_end)


def idle():
    """Seconds since the last key or mouse move of the user"""
    x = (ctypes.c_uint * 2)(8)
    u.GetLastInputInfo(x)
    return ((win.kernel32.GetTickCount() & 0xFFFFFFFF) - x[1]) % 2 ** 32 / 1000


def nobody(seconds=20, most=float(sys.argv[sys.argv.index("--wait") + 1]) if "--wait" in sys.argv else 60):
    """Real keys and clicks only when the user does not use the PC"""
    end = time.time() + most
    while idle() < seconds:
        if time.time() > end:
            sys.exit("Somebody uses this PC now, so I send no keys and clicks. Nothing was tested.")
        time.sleep(1)


def with_app(app, test, show=True):
    """Runs the test while the window lives"""
    error = [RuntimeError("the window ended before the test")]

    def work():
        try:
            hands = Hands(app)
            hands.do(app.show if show else app.hide)
            hands.until(lambda: app.ready and (not app.busy or app.question), 30)
            test(hands)
            error.clear()
        except Exception as e:
            error[:] = [e]
        app.news.put(("call", app.end))
    threading.Thread(target=work, daemon=True).start()
    app.run()
    if error:
        raise error[0]


def pretend_app(box, answers, wait=120, home=None, change=None, clock=None):
    """A window with pretend tools"""
    home = home or Path(tempfile.mkdtemp(dir=box))
    p, model = Pretend(home / "files"), Script(*answers)
    if change:
        change(p)
    more = {"clock": clock, "zone": "Asia/Kolkata"} if clock else {}
    app = look.App(home, True, wait, lambda a: Runner(model, home / "engine", a._ask, lambda e: a.news.put(("event", e)), a.wait, tools=p.tools, front=a.before, **more), "MindSync test")
    app.p, app.home, app.model = p, home, model
    save(home / "window.json", {"x_told": True})             # the first X is tested in test_glass.py
    return app


def saved(app):
    f = app.home / "engine/commands.jsonl"
    return private.lines(f) if f.exists() else []


def slow(p, tool, seconds):
    old = p.tools[tool]["fn"]
    p.tools[tool] = {**p.tools[tool], "fn": lambda **a: time.sleep(seconds) or old(**a)}


def questions(box):
    """A risky step: only the full word yes, only typed, only after 1 second"""
    app = pretend_app(box, [DELETE() for _ in range(9)])
    old = app.p.box / "old.txt"

    def still(why, box=""):
        ok(h_.do(lambda: app.question is not None and app.typed() == box) and old.exists(), f"{why}: nothing is approved. Box {h_.do(app.typed)!r}, {app.status_text}")

    def again(h):
        h.free()
        h.command("delete the old file")
        ok(h.asked(), "the question is open")

    def test(h):
        global h_
        h_ = h
        again(h)
        ok(h.do(lambda: app.question.text) == "Delete old.txt in files?" and h.do(lambda: app.hint.text()) == "It goes to the Recycle Bin. Type yes to do it, or no.", "the question has the real name and says how to answer")
        ok(h.do(lambda: not hasattr(app, "yes") and not any(x.text().strip() in ("Yes", "No") for x in app.panel.findChildren(look.QWidget) if hasattr(x, "text"))), "no Yes and No buttons")
        time.sleep(1.1)
        for k in (0x0D, 0x20, 0x0D, 0x09, 0x0D):              # Enter, Space, Tab
            h.key(k)
        h.do(lambda: app.box.clear())
        still("Enter, Space, Tab")
        h.type("y", 0)
        still("y")
        ok(h.do(lambda: app.hint.text()) == core.ONLY_YES, f"y: {h.do(lambda: app.hint.text())}")
        for word in ("Y", "ye", "yess", "ok", "yes no"):
            h.keys(word.replace(" ", "")) if " " not in word else (h.keys("yes"), h.key(0x20), h.keys("no"))
            h.key(0x0D)
            still(word)
        h.do(lambda: look.put(app.box, "yes"))               # not typed: set by a program
        h.key(0x0D)
        still("a text that nobody has typed")
        h.keys("yes")
        for _ in range(3):
            h.key(0x08)
        h.key(0x11, 0x5A)                                    # ctrl + z brings nothing back
        h.key(0x0D)
        still("ctrl + z")
        h.key(0x11, 0x56)                                    # and ctrl + v pastes nothing
        still("ctrl + v")
        h.type("no", 0)
        ok(h.free() and old.exists() and h.shown()[-1] == "OK, I did not delete old.txt.", f"no: {h.shown()[-1]}")

        # ---- too early ----
        again(h)
        h.keys("yes"), h.key(0x0D)
        still("yes in the first second")
        time.sleep(1)
        h.key(0x0D)
        still("the letters of the first second and Enter later")
        h.key(0x1B)
        ok(h.free() and old.exists(), "Esc is a no")
        slow(app.p, "fs.pick", 1.5)                          # the question comes later, the user types meanwhile
        h.command("delete the old file")
        h.keys("yes")
        ok(h.do(lambda: app.typed() == "yes" and not app.question), "yes is typed before the question")
        h.asked()
        h.key(0x0D)
        time.sleep(1.2)
        still("yes from before the question")
        h.key(0x0D)
        still("yes from before the question, Enter after it")
        h.click(lambda: app.stop_button)
        ok(h.free() and old.exists() and not h.do(lambda: app.card_text or app.panel) and h.shown()[-1].startswith("I stopped here"), f"Stop is a no: {h.shown()[-1]}")

        # ---- keys that another program makes ----
        again(h)
        keys.count = False
        try:
            for _ in range(2):
                h.type("yes")
                still("made-up keys")
            for m, x in ((0x100, 0x59), (0x102, 0x79), (0x102, 0x65), (0x102, 0x73), (0x100, 0x0D)):
                u.PostMessageW(app.hwnd(), m, x, 1)
            time.sleep(0.2)
            still("posted keys")
        finally:
            keys.count = True
        h.do(app.hide)
        time.sleep(0.2)
        h.do(app.show)
        h.keys("yes"), h.key(0x0D)
        still("yes just after the window was hidden")
        h.type("n")
        ok(h.free() and old.exists(), "n is a no")
        again(h)
        h.type("nahi")
        ok(h.free() and old.exists(), "nahi is a no")
        again(h)
        h.type("Yes")
        ok(h.free() and not old.exists() and h.shown()[-1] == "Old.txt is in the Recycle Bin.", f"yes after 1 second: {h.shown()[-1]}")
        old.write_text("x")
        again(h)
        h.type("haan")
        ok(h.free() and not old.exists(), "haan is a yes")
        x = saved(app)
        ok([y["questions"][0]["answer"] for y in x] == ["no", "no", "no answer", "no", "no", "yes", "yes"] and x[0]["command"] == "delete the old file" and x[0]["model"][0]["json"]["steps"][1]["tool"] == "fs.delete" and x[5]["result"]["steps"] == {"s1": "succeeded", "s2": "succeeded"}, f"the saved commands: {[(y['questions'], y['result']) for y in x]}")
    with_app(app, test)


def normal(box):
    """Did you mean ...?: y is enough"""
    ask = lambda: says(ready(("volume.set", {"level": 30})), sure=0.5, sentence="set the volume to 30")
    app = pretend_app(box, [ask() for _ in range(9)] + [says({"status": "ask", "question": "Which folder?"})])

    def test(h):
        for word, yes in (("y", True), ("n", False), ("yes", True), ("no", False), ("haan", True), ("nahi", False), ("Y", True), ("N", False)):
            app.p.volume = 50
            h.command("volume 30")
            ok(h.asked() and h.do(lambda: app.hint.text()) == "Type Y or N", "the card says how")
            h.type(word, 0.1)
            ok(h.free() and app.p.volume == (30 if yes else 50) and not h.do(lambda: app.card_text), f"{word}: {h.shown()[-1]}")
        app.p.volume = 50
        h.command("volume 30")
        h.asked()
        h.type("maybe", 0.1)
        h.key(0x0D), h.key(0x20), h.key(0x0D)
        keys.count = False
        h.type("y", 0.1)
        keys.count = True
        ok(h.do(lambda: app.reply_end is not None) and app.p.volume == 50, "another word, Enter, Space and made-up keys are no answer")
        h.key(0x1B)
        ok(h.free() and app.p.volume == 50 and h.shown()[-1] == "OK, I did not do it." and h.do(app.is_shown), f"Esc is a no: {h.shown()[-1]}")
        h.command("make a folder")
        h.asked()
        h.type("no", 0.1)
        ok(h.free() and h.shown()[-1] == "OK, I did not do it.", "no to a free question")
        h.do(lambda: (app.box.clear(), app.root.setFocus()))
        h.keys("abc")
        ok(h.do(lambda: app.box.text()) == "abc" and h.do(app.box.hasFocus), "letters go into the box also when it has lost the focus")
    with_app(app, test)


def no_answer(box):
    app = pretend_app(box, [DELETE(), says({"status": "ask", "question": "Which folder?"})], wait=5)

    def test(h):
        h.command("delete the old file")
        h.asked()
        start = time.time()
        h.do(app.hide)                                       # closing the window is no answer either
        ok(h.free(10) and 4 < time.time() - start < 7 and (app.p.box / "old.txt").exists() and h.shown()[-1].startswith("I got no answer"), f"5 seconds without an answer: {time.time() - start:.1f} s, {h.shown()[-1]}")
        ok(not h.do(lambda: app.card_text or app.panel), "the question is gone")
        h.command("make a folder")
        h.asked()
        ok(h.until(lambda: not app.reply_end and not app.busy, 8) and h.shown()[-1] == safety.SAY["no_answer"], f"no answer to the model: {h.shown()[-1]}")
        ok([x["result"]["kind"] for x in saved(app)] == ["done", "nothing"], "both are saved")
    with_app(app, test)


def stop_and_free(box):
    """Stop in a plan with 3 steps. The window stays usable while a step needs 4 seconds"""
    three = lambda: says(ready(("app.open", {"name": "word"}), ("volume.set", {"level": 3}), ("music.play", {})))
    late = threading.Event()

    class Slow(Script):
        def predict(self, *a, **k):
            if late.is_set():
                time.sleep(1)
            return super().predict(*a, **k)
    app = pretend_app(box, [], change=lambda p: slow(p, "app.open", 4))
    app.model.__class__ = Slow
    app.model.answers = [three(), three(), three()]

    def test(h):
        h.command("open word, set the volume to 3 and play music")
        ok(h.until(lambda: app.status_text == "Opening Word ..."), f"while it runs: {app.status_text}")
        app.gap, start = 0, time.time()
        h.text("typed while it works")
        h.key(0x0D)
        ok(h.do(lambda: app.typed() == "typed while it works" and "still working" in app.status_text), "typing works, a second command waits for the user")
        for _ in range(3):
            h.do(app.hide), h.do(app.show)
            ok(h.do(h.top), "it stays above other windows, also after hiding")
        time.sleep(1)
        h.click(lambda: app.stop_button)
        ok(h.free() and app.p.volume == 50 and not app.p.playing, "Stop: step 2 and 3 did not run")
        ok(h.shown()[-3:] == ["Word is open.", "I stopped here, so I did not set the volume to 3.", "I did not play the music."], f"{h.shown()[-3:]}")
        ok(app.gap < 0.3, f"the longest pause of the window: {app.gap * 1000:.0f} ms")
        late.set()
        h.command("open word, set the volume to 3 and play music")
        h.click(lambda: app.stop_button, 0.2)                # the model is still thinking
        ok(h.free() and h.shown()[-1] == SAY["stop"] and app.p.volume == 50, f"Stop while the model thinks: {h.shown()[-1]}")
        late.clear()
        h.command("open word, set the volume to 3 and play music")
        ok(h.free() and app.p.volume == 3 and app.p.playing, f"the next command works again: {h.shown()[-4:]}, box {h.do(app.typed)!r}, {app.status_text!r}, in front {safety.front_window()}")
        h.click(lambda: app.undo_button)
        ok(h.free() and app.p.volume == 50, f"the button Undo: {h.shown()[-3:]}")
    with_app(app, test)


def answers(box):
    """Buttons, a free answer, and the list of files"""
    now = datetime.fromisoformat("2026-12-28T10:00:00+05:30")
    app = pretend_app(box, [says(ready(("volume.set", {"level": 30})), sure=0.5, sentence="set the volume to 30"), says({"status": "ask", "question": "Which folder?"}), says(ready(("fs.create_folder", {"name": "Trip", "folder": "Pictures"}))),
                            says({"status": "ask", "question": "What should the folder be called?"}), says(ready(("fs.create_folder", {"name": "Goa"}))), says({**ready(("music.play", {})), "time": "tomorrow at 7"}),
                            says(ready(("fs.pick", {"query": "report"}), ("fs.delete", {"path": PATH})), ask_first=True)], clock=lambda: now)

    def test(h):
        h.command("volume 30")
        ok(h.asked() and h.do(lambda: look.text(app.title)) == "Did you mean: set the volume to 30?", "Did you mean")
        h.type("y", 0.1)
        ok(h.free() and app.p.volume == 30, "y")
        h.command("make a folder called trip")
        ok(h.asked() and h.do(lambda: [look.text(b) for b in app.quick])[:2] == ["Desktop", "Documents"], "Which folder? with buttons")
        h.click(lambda: app.quick[3])
        ok(h.free() and app.model.calls[-1][2] == ["Pictures"], f"a click gives the answer: {app.model.calls[-1]}")
        h.command("make a folder")
        h.asked()
        h.type("Goa", 0.1)
        ok(h.free() and app.model.calls[-1][2] == ["Goa"], "a free answer with Enter")
        h.command("play music tomorrow at 7")
        ok(h.asked() and h.do(lambda: [look.text(b) for b in app.quick]) == ["In the morning", "In the evening"], "morning or evening with buttons")
        h.click(lambda: app.quick[1])
        ok(h.free() and h.do(lambda: app.plans[0]["when"] == "Tuesday 29 December, 19:00" and app.plans[0]["what"] == "play the music"), f"it is in the list of later plans: {app.plans}")
        h.click(lambda: look.plan_button(app, 0))
        ok(h.free() and not app.plans and h.shown()[-1] == SAY["cancelled"], "Cancel")
        files = [app.p.box / f"report {i}.txt" for i in (1, 2)]
        for f in files:
            f.write_text("x")
        real = app.p.tools["fs.pick"]
        app.p.tools["fs.pick"] = {**real, "fn": lambda **a: {"choose": [{"path": str(f), "name": f.name} for f in files]}}
        h.command("delete the report")
        ok(h.asked() and len(h.do(lambda: app.question.choices)) == 2 and h.do(lambda: not app.choice_box.selectedIndexes() and app.hint.text() == "Type a number from 1 to 2, or no."), "Which file? shows a list, nothing is chosen before")
        h.key(0x0D), h.key(0x20)
        ok(h.do(lambda: app.question is not None and app.question.choices is not None), "Enter chooses no file")
        h.type("5")
        ok(h.do(lambda: app.question.choices is not None), "5 is not in the list")
        h.keys("2"), h.key(0x0D)
        ok(h.until(lambda: app.question and not app.question.choices) and h.do(lambda: app.question.text) == "Delete report 2.txt in files?", "then it asks with the name of this file")
        h.type("yes")
        ok(h.free() and files[0].exists() and not files[1].exists(), "exactly this file")
    with_app(app, test)


def start_again(box):
    """After a crash, a missed plan, the old files, the history, the app before"""
    first = pretend_app(box, [])
    home, engine = first.home, first.home / "engine"
    with_app(first, lambda h: None)
    p, day, now = ready(("volume.set", {"level": 20}), ("music.play", {})), 86400 * 10 ** 9, time.time_ns()
    del p["status"]
    p = {"plan_version": "2", "goal": "", **p}
    run = lambda sid, status, age, first_step: save(engine / "runs" / f"{sid}.json", {"id": sid, "status": status, "number": now - age * day, "plan": p, "steps": {"s1": first_step}})
    done = {"status": "succeeded", "args": {"level": 20}, "output": {}}
    run("old", "done", 31, done), run("young", "done", 29, done), run("oldstop", "stopped", 40, done), run("crash", "running", 50, done)
    save(engine / "command_now.json", {"command": "set the volume to 20 and play music", "model": [], "questions": []})
    due = datetime.now().astimezone() - timedelta(hours=2)
    save(engine / "later/x1.json", {"id": "x1", "status": "active", "schedule": {"at": due.isoformat()}, "next_run": due.isoformat(), "runs": 0, "last": None, "done": {}, "approved": {}, "pins": {}, "ask_steps": [], "plan": p})
    app = pretend_app(box, [], home=home)

    def test(h):
        runs = lambda: {f.stem for f in (engine / "runs").glob("*.json")}
        ok(h.until(lambda: app.question) and h.do(lambda: app.question.text) == "I was stopped before this was done: play the music. Should I go on?", "after a crash it asks at the start")
        h.key(0x0D)
        h.type("yes")
        ok(h.until(lambda: app.p.playing), "Yes: it goes on")
        ok(saved(app)[0]["result"] == {"kind": "crash"} and saved(app)[0]["command"] == "set the volume to 20 and play music", "the command of the crash is saved")
        ok(h.until(lambda: app.question, 12) and h.do(lambda: app.question.text).startswith("I missed this at "), "then it asks for the missed plan")
        h.type("no")
        ok(h.free() and h.do(lambda: app.plans and app.plans[0]["missed"]), "No: it stays in the list as missed")
        ok({"young", "crash"} <= runs() and not {"old", "oldstop"} & runs(), f"30 days: the old finished runs are deleted, the unfinished one stays: {runs()}")
        app.p.playing = False
        h.click(lambda: look.plan_button(app, 0, True))
        ok(h.free() and app.p.playing and not app.plans, f"the button Run it now: {h.shown()[-2:]}")
        run("crash2", "running", 50, done)
        save(engine / "later/x2.json", {"id": "x2", "status": "active", "schedule": {"at": "2030-01-01T10:00:00+05:30"}, "next_run": "2030-01-01T10:00:00+05:30", "runs": 0, "last": None, "done": {}, "approved": {}, "pins": {}, "ask_steps": [], "plan": p})
        (engine / "runs/half.json").write_text("{")
        for yes in (False, True):
            h.free()
            h.do(app.forget)
            ok(h.until(lambda: app.question) and h.do(lambda: app.question.text).startswith("Delete "), "Forget my history asks")
            h.type("yes" if yes else "no")
            h.free()
            ok(((engine / "commands.jsonl").exists(), "young" in runs()) == (not yes, not yes), f"Forget, answer {yes}")
        ok(runs() == {"crash2", "half"} and (engine / "later/x2.json").exists(), f"unfinished runs, unreadable files and later plans stay: {runs()}")
        ok(set(load(engine / "runs.json")["runs"]) == runs(), "the small list fits to the files")
        was = h.do(app.before.window)                         # by the program, not by the title: a console can be called "MindSync tests"
        ok(not was or win.pid_of(was) != os.getpid(), f"the app before is never MindSync: {h.do(app.before)}")
        h.do(app.hide)
        ok(not h.do(app.is_shown), "closing only hides")
        time.sleep(0.3)
        if not free:
            return print("   NOT TESTED: Ctrl + Alt + Space, the installed MindSync is open and has these keys")
        for c in (0x11, 0x12, 0x20):
            u.keybd_event(c, 0, 0, 0)
        for c in (0x20, 0x12, 0x11):
            u.keybd_event(c, 0, 2, 0)
        ok(h.until(lambda: app.is_shown() and u.GetForegroundWindow() == app.hwnd() and app.focus() == "box", 3), "Ctrl + Alt + Space opens it in front, ready to type")
    event = win.only_one("MindSync test")
    ok(event and win.only_one("MindSync test") is None, "a second start does not run")
    import check_all
    taken, free = [], not check_all.running()
    threading.Thread(target=win.listen, args=(event, lambda: app.news.put(("show", None)), lambda: taken.append(1)), daemon=True).start()
    with_app(app, test)
    ok(not free or not taken, "Ctrl + Alt + Space was free")


def files(box):
    """The button Files with a real index of a small test folder, and the log after Stop"""
    home = Path(tempfile.mkdtemp(dir=box))
    top = home / "disk"
    for f in ("in/letter.txt", "out/secret plan.txt"):
        (top / f).parent.mkdir(parents=True, exist_ok=True)
        (top / f).write_text("x")
    find = lambda name: says(ready(("fs.search", {"query": name}), ("show.list", {"items": "{{steps.s1.output.items}}"})))

    def make(a):
        a.starts = [str(top)]
        a.windows = Windows(home / "engine", None, lambda text: a.news.put(("tell", text)))
        a.open_index()
        return Runner(Script(find("secret"), find("secret"), find("secret"), find("secret")), home / "engine", a._ask, lambda e: a.news.put(("event", e)), a.wait, tools=a.windows.tools, front=a.before)
    app = look.App(home, make=make, name="MindSync test")

    def test(h):
        shown = lambda: "\n".join(h.shown()[-3:])
        def search():
            h.text("find secret")
            h.do(app.enter)                                  # no real key, so this test also runs while the user works
            h.free()
            return h.until(lambda: app.typed() == "", 3) and shown()
        ok(h.until(lambda: app.windows.index and app.windows.index.state("ready"), 15), "the helper program makes the index")
        h.free()
        ok("secret plan.txt" in search(), f"found: {shown()}")
        h.do(lambda: app.user(lambda: app.submit(lambda: app.index_out(str(top / "out"), True))))
        h.free()
        ok("leave this folder out" in shown() and "secret plan" not in search(), f"left out: {shown()}")
        h.do(lambda: app.user(lambda: app.submit(lambda: app.index_out(str(top / "out"), False))))
        h.free()
        ok(h.until(lambda: app.windows.index.search("secret")[1] == 1, 10), "back in the index")
        h.do(app.files)
        ok(h.do(lambda: app.files_window is not None), "the window Files opens")
        h.do(lambda: look.press(app.index_button))
        ok(app.db.exists(), "the button alone deletes nothing")
        ok(h.do(lambda: app.question and app.question.full and app.card_text.startswith("Delete the file index?")), "it asks")
        h.do(lambda: (look.put(app.box, "yes"), app.enter()))
        ok(h.do(lambda: not app.busy) and app.db.exists(), "a yes that nobody has typed deletes nothing")
        h.do(app.escape)
        h.free()
        if app.db.exists():
            h.do(lambda: app.user(lambda: app.submit(app.index_delete)))
        h.free()
        ok(not list(app.db.parent.glob("files.db*")) and app.helper is None and (top / "in/letter.txt").exists(), f"the index is deleted, the files stay: {shown()}")
        ok(SAY["no_index"] in search(), f"without an index: {shown()}")
        h.do(lambda: app.user(lambda: app.submit(app.index_make)))
        ok(h.until(lambda: app.windows.index and app.windows.index.state("ready"), 15) and h.free() and "secret plan.txt" in search(), f"made again: {shown()}")
        h.do(lambda: (setattr(app, "stopped_at", time.monotonic()), app.note_stop("test")))
        line = (home / "log.txt").read_text(encoding="utf-8")
        ok(line.count("\n") == 1 and "after stop: 0." in line and "secret" not in line, f"one line in the log: {line}")
        helper.append(app.helper)
    helper = []
    try:
        with_app(app, test, False)
    finally:
        for x in helper or [app.helper]:
            if x:
                x.stop()
        if app.windows and app.windows.index:
            app.windows.index.close()


REAL = ["open notepad", "type hello", "close notepad", "make a folder called Test", "UNDO", "make a folder called Test2", "delete the Test2 folder", "delete the folder Test2", "set volume to 30", "UNDO", "volume up", "close chrome", "open the budget file", "open setup.exe", "lock the screen"]


def real():
    """Only a copy of Notepad is opened. "open the budget file" is only noted: Excel is a real app"""
    home, volume = test_copies.BOX, win.get_volume()

    def make(a):
        """Like the real start, with the file index, but "Documents" and the others are folders in test_real and nothing else is found"""
        try_folder.make(home / "files")
        a.starts = [str(home / "files")]
        r = a._make(a)
        a.windows.roots = [home / "files"]
        test_copies.use_copy(a.windows)                      # the real Notepad may hold notes of the user, and this test says Yes to everything
        r.engine.tools["screen.lock"] = {**r.engine.tools["screen.lock"], "fn": lambda: {"pretend": True}}
        return r
    app = look.App(home, make=make, name="MindSync test")
    nobody()

    def test(h):
        h.until(lambda: app.windows.index and app.windows.index.state("ready"), 20)
        for c in REAL:
            before, waited, app.gap = len(h.shown()), 0, 0
            if c != "UNDO":
                h.text(c)
            h.front()
            start = time.perf_counter()
            if c == "UNDO":
                h.do(app.undo)
            else:
                h.key(0x0D)
            question, status = "", set()
            while not h.do(lambda: not app.busy and not app.waiting and app.idle):
                status.add(h.do(lambda: app.status_text))
                if h.do(lambda: app.question is not None):
                    question, begin = h.do(lambda: app.question.text), time.perf_counter()
                    h.type("y")                              # nothing may happen
                    ok(h.do(lambda: app.question is not None), "y approves nothing, real tools")
                    h.type("yes", 0)
                    waited += time.perf_counter() - begin
                time.sleep(0.01)
            ms = (time.perf_counter() - start - waited) * 1000
            front = h.do(lambda: app.before.window() and app.before()["process"])
            print(json.dumps({"command": c, "ms": round(ms), "pause": round(app.gap * 1000), "asked": question, "said": h.shown()[before:][1:], "status": sorted(x for x in status if x.endswith("...")), "volume": round(win.get_volume()[0] * 100), "app before": front}, ensure_ascii=False), flush=True)
            time.sleep(1)
    try:
        with_app(app, test)
    finally:
        if app.helper:
            app.helper.stop()
        if app.windows and app.windows.index:
            app.windows.index.close()
        test_copies.end_notepad()
        win.set_volume(*volume)
        print("volume before", volume, "now", win.get_volume())
        import test_windows
        test_windows.tidy()


def starts():
    home, out = HERE / "test_start", []
    home.mkdir()
    try:
        for i in range(10):
            p = subprocess.Popen([sys.executable, str(HERE / "window.py"), "--folder", str(home), "--try", "--hidden", "--times", str(home / "times.txt")])
            end = time.time() + 30
            while time.time() < end and (not (home / "times.txt").exists() or len((home / "times.txt").read_text().splitlines()) <= i):
                time.sleep(0.1)
            while time.time() < end and not (home / "engine/apps.json").exists():        # the first start makes the list of apps: not while the next start is measured
                time.sleep(0.1)
            time.sleep(0.5)
            p.kill()
            p.wait()
        out = [[int(x) for x in line.split()] for line in (home / "times.txt").read_text().splitlines()]
        for name, v in zip(("the window is there", "the model is ready", "the longest pause of the window meanwhile"), zip(*out)):
            print(f"{name}: middle {statistics.median(v):.0f} ms, slowest {max(v)} ms, {list(v)}")
    finally:
        shutil.rmtree(home, ignore_errors=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if "--real" in sys.argv:
        return real()
    if "--start" in sys.argv:
        return starts()
    box = Path(tempfile.mkdtemp(prefix="test_", dir=HERE))
    try:
        names = [t for t in (files, questions, normal, no_answer, stop_and_free, answers, start_again) if t.__name__ in sys.argv]
        for t in names or (files, questions, normal, no_answer, stop_and_free, answers, start_again):
            if t is not files:
                nobody(5 if count.n > 20 else 20)
            start, before = time.time(), count.n
            t(box)
            print(f"{t.__name__}: {count.n - before} checks, {time.time() - start:.0f} s")
        return count.end()
    finally:
        shutil.rmtree(box, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(bool(main()))
