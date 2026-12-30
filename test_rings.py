"""Group E: alarms, timers, reminders, notes, tray icon. Files only in test_real, which is deleted at the end.
python test_rings.py            quiet: rules with a moved clock, saved files, settings, login item (only a test place in the registry). No sound, no keys
python test_rings.py --times    10 real runs of each tool. Notifications and short sounds come
python test_rings.py --real --typing   only the typing part, half a minute
python test_rings.py --real     about 4 minutes. The commands in the window with the real model: a timer, a reminder and an alarm RING for real.
                                First it types into a copy of Notepad (real keys) while a later plan asks and an alarm rings. --wait 200: waits until nobody uses the PC"""
import ctypes, json, os, sys, threading, time, winreg
from test_count import Count
from datetime import datetime, timedelta
from pathlib import Path
import convert, private, test_look as look, rings, settings, safety, test_files, test_window, test_windows, ui, win
from engine import SAY, load, save
from pretend import Pretend
from runner import Runner, lines
from test_copies import end_notepad, note_text, notepads, use_copy
from test_files import TOP
from test_translate import Script, ready, says
from windows_tools import Windows

BOX, ZONE, S1 = test_windows.BOX, "Asia/Kolkata", "{{steps.s1.output."
START = datetime.fromisoformat("2026-12-28T10:00:00+05:30")
SECRET = "drink blue zebra water 77"
count = Count("rings")
ok = count.ok


class World:
    """The real tools with a clock that the test moves. rang: what was shown or rang"""

    def __init__(self, name, answer=True, clock=None, tools=None):
        self.asked, self.told, self.rang, self.answer, self.now, self.name = [], [], [], answer, START, name
        self.w = Windows(BOX / name, [TOP], self.told.append)
        self.w.bell = lambda kind, text: self.rang.append((kind, text)) or True
        self.r = Runner(Script(), BOX / name, self._ask, wait=5, clock=clock or (lambda: self.now), zone=ZONE, tools=tools or self.w.tools, front=lambda: None)
        self.e = self.r.engine
        self.w.later = self.e.later
        self.e.later.ring = self.w.bell                      # like start_rings(), but the test itself calls ring_due()

    def _ask(self, q):
        self.asked.append(q["question"])
        return self.answer(q) if callable(self.answer) else self.answer

    def run(self, *steps):
        p = ready(*steps)
        del p["status"]
        r = self.e.run({"plan_version": "2", "goal": "", **p})
        return {**r, "how": [x.get("reason") or x["status"] for x in r["steps"].values()], "lines": lines(r), "out": [x.get("output") for x in r["steps"].values()]}

    def go(self, **more):
        """Time goes on. What rings now?"""
        self.now += timedelta(**more)
        self.rang.clear()
        while self.e.later.ring_due() == 0:
            pass
        return list(self.rang)

    def files(self, but=()):
        return "".join(f.read_text(encoding="utf-8", errors="replace") for f in (BOX / self.name).rglob("*") if f.is_file() and f.name not in but)


def at(**more):
    return {"at": (START + timedelta(**more)).isoformat()}


HOURLY = {"repeat": "hourly", "every": 1, "from": START.isoformat(), "timezone": ZONE}


def rules():
    # ---- on time, once, cancel, Undo ----
    w = World("a")
    r = w.run(("timer.set", {"seconds": 60}))
    ok(r["how"] == ["succeeded"] and r["lines"] == ["The timer runs for 1 minute."] and w.r.plans()[0]["what"] == "timer", r["lines"])
    ok(w.go(seconds=59) == [] and w.go(seconds=1) == [("timer", "1 minute is over.")] and w.go(minutes=5) == [] and not w.r.plans(), "a timer rings after 60 s, once")
    u = w.r.undo()
    ok(u["lines"] == ["It rang already."], f"Undo after it rang: {u['lines']}")
    r = w.run(("alarm.set", {"when": at(hours=3)}))
    ok("It only rings while this PC is on and awake and Veronica runs." in r["lines"][0], r["lines"])
    u = w.r.undo()
    ok(u["ok"] and not w.r.plans() and w.go(hours=3) == [], f"Undo of an alarm: {u['lines']}")
    r = w.run(("alarm.set", {"when": at(hours=-1)}))
    ok(r["lines"] == ["This time is already over."] and not w.r.plans(), r["lines"])
    # ---- the words are in no file ----
    w = World("b")
    r = w.run(("reminder.set", {"text": SECRET, "when": at(minutes=2)}))
    ok(r["lines"][0].startswith(f'I will remind you on Monday 28 December, 10:02: "{SECRET}".') and "zebra" not in w.files(), f"before it rings: {r['lines']}")
    ok(w.r.plans()[0]["what"] == f'reminder "{SECRET}"', "the list in the window knows the words")
    again = World("b")
    again.now = START + timedelta(minutes=2)
    ok(again.go() == [("reminder", SECRET)] and "zebra" not in again.files(), "after a new start it still rings with its words, and then they are in no file")
    plain = {"id": "old1", "status": "active", "ring": "reminder", "schedule": at(hours=1), "next_run": at(hours=1)["at"], "runs": 0, "last": None, "done": {}, "approved": {}, "pins": {}, "ask_steps": [], "plan": {"steps": [{"id": "s1", "tool": "notify", "args": {"text": SECRET}}]}}
    save(BOX / "b/later/old1.json", plain)
    again.r.start()
    ok("zebra" not in again.files() and again.r.plans()[0]["what"] == f'reminder "{SECRET}"', "an old file with plain words is locked at the start")
    x = load(BOX / "b/later/old1.json")
    save(BOX / "b/later/bad.json", {**x, "id": "bad", "locked": x["locked"][:40] + "AAAA" + x["locked"][44:]})
    out = again.r.start()
    ok([a["say"] for a in out] == [SAY["unreadable"]] and again.go(hours=1) == [("reminder", SECRET)], f"a damaged file is told and stops no other alarm: {out}")
    r = w.run(("notify", {"text": SECRET}))
    ok(w.rang == [("notify", SECRET)] and "zebra" not in w.files(), "notify: the text is in no file")
    w.run(("notify", {"text": "The battery is low."}))
    ok("battery" not in w.files() and any("The battery is low." in json.dumps(private.read(f)) for f in (w.e.dir / "runs").glob("*.json")), "the own text of the engine may stay, but locked like every run")
    w.w.bell = lambda kind, text: False
    ok(w.run(("notify", {"text": "x y"}))["lines"] == ["I could not show the message."], "Windows does not take the notification")
    # ---- every hour ----
    w = World("c")
    r = w.run(("reminder.set", {"text": "stretch", "when": HOURLY}))
    ok(r["lines"][0].startswith('I will remind you every hour: "stretch".'), r["lines"])
    ok(w.go(minutes=59) == [] and [w.go(minutes=1), w.go(minutes=60), w.go(minutes=60)] == [[("reminder", "stretch")]] * 3 and w.go(minutes=30) == [], "every hour")
    ok(w.r.plans()[0]["when"] == "every hour" and w.r.cancel(w.r.plans()[0]["id"])["say"] == "I cancelled this plan." and w.go(hours=3) == [] and not w.r.plans(), "Cancel in the list")
    w.e.later.add_ring("reminder", "stretch", {**HOURLY, "every": 12, "from": w.now.isoformat()})
    ok(w.go(hours=11) == [] and len(w.go(hours=1)) == 1, "every 12 hours")
    now = lambda t: convert.schedule(t, START, ZONE)[0]
    ok([now(t) and now(t)["every"] for t in ("every hour", "every 2 hours", "every 12 hours")] == [1, 2, 12], "the words for 1 to 12 hours")
    for text, kind in (("every 5 minutes", "nothing"), ("every half hour", "nothing"), ("every 30 seconds", "nothing"), ("every 24 hours", "question")):
        w.r.translator.model = w.r.model = Script(says(ready(("reminder.set", {"text": "stretch", "when": text}))))
        a = w.r.command(f"remind me {text} to stretch")
        ok(a["kind"] == kind and (kind != "nothing" or a["say"] == "I'm not capable of this right now."), f"{text}: {a['kind']} {a.get('say') or a.get('question')}")
        w.r.give_up() if kind == "question" else None
    # ---- missed ----
    for late, asks, more in ((3, True, {"late_ok_minutes": 1}), (3, False, {}), (14, False, {}), (16, True, {})):      # an own limit counts only for its own alarm
        w = World(f"d{late}{len(more)}", answer=False)
        w.run(("alarm.set", {"when": {"at": "2026-12-29T07:00:00+05:30", **more}}))
        w = World(f"d{late}{len(more)}", answer=False)       # MindSync was off
        w.now = datetime.fromisoformat("2026-12-29T07:00:00+05:30") + timedelta(minutes=late)
        rang = w.go()
        w.r.start(), w.r.tick()
        ok(bool(rang) != asks and w.asked == (["I missed this at 7:00. Run it now? It was: alarm."] if asks else []), f"{late} minutes late {more}: rang {rang}, asked {w.asked}")
    ok(w.r.plans()[0]["missed"] and w.go(hours=1) == [], "No: it stays in the list as missed and does not ring")
    a = w.r.run_now(w.r.plans()[0]["id"])
    ok(w.rang == [("notify", "Your alarm is ringing.")] and not w.r.plans(), f"Run it now: {w.rang} {a.get('lines')}")
    w = World("e")
    w.run(("reminder.set", {"text": "stretch", "when": HOURLY}))
    w.now += timedelta(hours=5, minutes=30)                  # the PC slept
    ok(w.go() == [] and w.r.tick() and len(w.asked) == 1 and w.asked[0] == 'I missed this at 11:00. Run it now? It was: reminder "stretch".', f"after sleeping one question, not five: {w.asked}")
    ok(w.go(minutes=30) == [("reminder", "stretch")], "and the next full hour rings again")
    ok("stretch" not in w.files(), "also not in the question of the saved commands")
    # ---- an open question does not hold an alarm back ----
    ended, times = threading.Event(), []
    w = World("f", clock=lambda: datetime.now().astimezone(), answer=lambda q: ended.wait(3) and False)
    w.e.later.start_rings(lambda kind, text: times.append(time.time()))
    f = TOP / "Documents/held.txt"
    f.write_text("x")
    w.run(("timer.set", {"seconds": 1}))
    begin = time.time()
    w.run(("fs.delete", {"path": str(f)}))
    ok(len(times) == 1 and 0.5 < times[0] - begin < 1.2 and time.time() - begin > 2.5 and f.exists(), f"rang after {[round(t - begin, 2) for t in times]} s, the question was open for {time.time() - begin:.1f} s")
    # ---- notes ----
    w = World("g")
    ok(w.run(("note.list", {}))["lines"][0] == "You have no notes yet.", "no notes")
    r = w.run(("note.add", {"text": SECRET}))
    ok(r["lines"] == ["I saved the note."] and SECRET in (BOX / "g/notes.json").read_text(encoding="utf-8") and "zebra" not in w.files(["notes.json"]), "a note is only in notes.json")
    for i in range(24):
        w.w.note_add(f"note {i}")
    r = w.run(("note.list", {}), ("show.list", {"items": S1 + "items}}"}))
    shown = w.told[-1].split("\n")
    ok(len(shown) == 20 and shown[0].endswith(": note 23") and shown[-1].endswith(": note 4") and "note 23" not in w.files(["notes.json"]), f"the last 20, and not in the run file: {shown[:1]} {len(shown)}")
    r = w.run(("note.add", {"text": "wrong"}))
    u = w.r.undo()
    ok(u["ok"] and "wrong" not in (BOX / "g/notes.json").read_text(encoding="utf-8") and SECRET in (BOX / "g/notes.json").read_text(encoding="utf-8"), f"Undo takes only this note out: {u['lines']}")
    (BOX / "g/notes.json").write_text("{broken", encoding="utf-8")
    ok(w.run(("note.add", {"text": "x"}))["lines"] == ["I could not save the note."] and (BOX / "g/notes.json").read_text() == "{broken", "a damaged file is not written over")
    # ---- the same as the pretend tools ----
    p, w = World("p", tools=Pretend(BOX / "pretend").tools), World("h")
    form = lambda x: {k: form(v) for k, v in x.items() if k != "number"} if isinstance(x, dict) else type(x).__name__
    w.w.note_add("x")
    for tool, args in (("notify", {"text": "x"}), ("reminder.set", {"text": "x", "when": at(hours=1)}), ("alarm.set", {"when": at(hours=1)}), ("timer.set", {"seconds": 60}), ("note.add", {"text": "x"}), ("note.list", {})):
        more = [("show.list", {"items": S1 + "items}}"})] if tool == "note.list" else []
        a, b = w.run((tool, args), *more), p.run((tool, args), *more)
        ok(a["ok"] and b["ok"] and form(a["out"][0]) == form(b["out"][0]), f"{tool}: real {a['out'][0]} {a['lines']}, pretend {b['out'][0]} {b['lines']}")
    # ---- settings, login item, browser ----
    key = r"Software\MindSync test"
    here = {"command": rings.start_command(BOX), "key": key + r"\Run", "approved": key + r"\Approved"}
    try:
        on = {k: here[k] for k in ("command", "key")}
        ok(rings.signs_in(**here) is False, "OFF at the start")
        rings.sign_in(True, **on)
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, here["key"]) as k:
            value = winreg.QueryValueEx(k, "MindSync")[0]
        ok(rings.signs_in(**here) is True and "pythonw.exe" in value and "--hidden" in value and Path(value.split('"')[1]).exists() and Path(value.split('"')[3]).exists(), value)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, here["approved"]) as k:
            winreg.SetValueEx(k, "MindSync", 0, winreg.REG_BINARY, bytes([3] + [0] * 11))
        ok(rings.signs_in(**here) == "off in Windows", "switched off in the Task Manager")
        rings.sign_in(False, **on), rings.sign_in(False, **on)
        ok(rings.signs_in(**here) is False, "off again, also twice")
    finally:
        for x in (r"\Run", r"\Approved", ""):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key + x)
            except OSError:
                pass
    s = settings.Settings(BOX / "set")
    ok(s.get("close_office") is True and (s.set("close_office", False), settings.Settings(BOX / "set").get("close_office"))[1] is False, "the setting for Office stays")
    w.w.apps = [{"name": "Brave", "id": "Brave", "target": r"C:\b\brave.exe"}, {"name": "Microsoft Edge", "id": "MSEdge", "target": r"C:\e\msedge.exe"}, {"name": "Tor Browser", "id": "t", "target": r"C:\t\tor.exe"}]
    old = win.opener
    try:
        for program, want in ((r"C:\e\msedge.exe", "Microsoft Edge"), (r"C:\b\brave.exe", "Brave")):
            win.opener = lambda x: program
            ok(w.w._app("browser", False)["name"] == want and w.w._app("brave", False)["name"] == "Brave", f"browser is {want}")
    finally:
        win.opener = old


def toast():
    """The text of the notification of Windows that is on the screen now"""
    h = win.user32.FindWindowExW
    h.restype, h.argtypes = win.w.HWND, [win.w.HWND, win.w.HWND, win.w.LPCWSTR, win.w.LPCWSTR]
    hwnd, out = None, ""
    while hwnd := h(None, hwnd, "Windows.UI.Core.CoreWindow", None):
        if "notification" in win.text_of(hwnd, win.user32.GetWindowTextW).lower():
            try:
                out += ui.texts(hwnd) + " | "
            except OSError:
                pass
    return out


class Watch:
    """Notes all notifications, and at every moment which window has the keyboard"""

    def __init__(self):
        self.seen, self.fronts, self.over = {}, [], threading.Event()
        threading.Thread(target=self._look, daemon=True).start()

    def _look(self):
        while not self.over.wait(0.1):
            t = toast()
            if t and t not in self.seen:
                self.seen[t] = time.time()

    def has(self, text, seconds=6):
        end = time.time() + seconds
        while time.time() < end:
            if any(text in x for x in self.seen):
                return True
            time.sleep(0.05)
        return False


def times():
    from test_screen import show_times
    home, took = World("t", clock=lambda: datetime.now().astimezone()), {}
    tray, watch, first = rings.Tray("MindSync test", lambda: None, lambda: None), Watch(), []
    try:
        ok(tray.ok, "the tray icon is there")
        home.w.bell = lambda kind, text: tray.message(rings.TITLE[kind], text) and rings.sound("notify")

        def t(tool, **args):
            begin = time.perf_counter()
            out = home.w.tools[tool]["fn"](**args)
            took.setdefault(tool, []).append((time.perf_counter() - begin) * 1000)
            return out
        for i in range(10):
            t("notify", text=f"MindSync test {i}")
            first.append(watch.has(f"MindSync test {i}", 8))
            later = {"at": (datetime.now().astimezone() + timedelta(hours=1)).isoformat()}
            t("reminder.set", text="x", when=later), t("alarm.set", when=later), t("timer.set", seconds=600), t("note.add", text=f"note {i}"), t("note.list")
        time.sleep(5)
        ok(tray.message("Reminder", "first zebra") and tray.message("Alarm", "second zebra") and watch.has("second zebra") and any("first zebra" in x and "second zebra" in x for x in watch.seen), "two at the same moment: both are shown")
        print(f"   notifications really seen on the screen: {sum(first)} of 10")
        ok(sum(first) == 10 and len(home.r.plans()) == 30, f"{first} {len(home.r.plans())}")
        show_times(took)
    finally:
        watch.over.set()
        tray.remove()


def make_app(login):
    import try_folder

    def make(a):
        a.rang, ring = [], a.ring
        a.ring = lambda kind, text: (a.rang.append((time.time(), kind, text)), ring(kind, text))[1]
        try_folder.make(BOX / "files")
        a.starts = [str(BOX / "files")]
        r = a._make(a)
        a.windows.roots = [BOX / "files"]
        use_copy(a.windows)
        return r
    app = look.App(BOX, make=make, name="MindSync test", tray=True)
    app.login = login
    return app


def end_app(app):
    if app.helper:
        app.helper.stop()
    if app.windows and app.windows.index:
        app.windows.index.close()


def item(sid, due, ring=None, steps=None):
    return {"id": sid, "status": "active", **({"ring": ring} if ring else {}), "schedule": {"at": due.isoformat()}, "next_run": due.isoformat(), "runs": 0, "last": None, "done": {}, "approved": {}, "pins": {}, "ask_steps": [],
            "plan": {"plan_version": "2", "goal": "", "steps": steps or [{"id": "s1", "tool": "notify", "args": {"text": "Your alarm is ringing."}}]}}


class Hand:
    """Counts what a real hand does: keys, clicks and moves that no program has sent. Only the number, never which key"""

    def __init__(self):
        self.keys = self.mouse = 0
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        u, proc = win.ctypes.WinDLL("user32"), ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, win.w.WPARAM, ctypes.c_void_p)
        u.CallNextHookEx.restype, u.CallNextHookEx.argtypes = ctypes.c_ssize_t, [ctypes.c_void_p, ctypes.c_int, win.w.WPARAM, ctypes.c_void_p]
        u.SetWindowsHookExW.restype, u.SetWindowsHookExW.argtypes = ctypes.c_void_p, [ctypes.c_int, proc, ctypes.c_void_p, win.w.DWORD]

        def key(n, a, b):
            self.keys += n == 0 and not ctypes.cast(b, ctypes.POINTER(win.w.DWORD))[2] & 0x10
            return u.CallNextHookEx(None, n, a, b)

        def mouse(n, a, b):
            self.mouse += n == 0 and not ctypes.cast(b, ctypes.POINTER(win.w.DWORD))[3] & 1
            return u.CallNextHookEx(None, n, a, b)
        self.keep = [proc(key), proc(mouse)]
        u.SetWindowsHookExW(13, self.keep[0], None, 0), u.SetWindowsHookExW(14, self.keep[1], None, 0)
        message = win.w.MSG()
        while u.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            pass


def type_there(hwnd, text, pause, hand, begin, letters):
    """letters: gets one line for every letter: [number, which window is in front, real keys, real mouse moves so far]. Like a person: letter by letter, to whatever has the keyboard. Returns every change of the front window: (letter, seconds, which, real keys and mouse moves until then)"""
    wrong, last = [], hwnd
    for i, c in enumerate(text):
        now = win.user32.GetForegroundWindow()
        x = safety.front_window(now) if now and now != hwnd else {}
        letters.append([i, "Notepad (test copy)" if now == hwnd else f"{x.get('process')} / {x.get('class')}", hand.keys, hand.mouse])
        if now != last:
            wrong.append((i, round(time.time() - begin, 1), "Notepad" if now == hwnd else (x.get("process"), x.get("class")), hand.keys, hand.mouse))
            last = now
        if c == "\n":
            ui.press_keys("enter", lambda: win.user32.GetForegroundWindow() == hwnd)
        else:
            ui.type_text(c, lambda: win.user32.GetForegroundWindow() == hwnd)
        time.sleep(pause)
    return wrong


def real():
    login = {"command": "x", "key": r"Software\MindSync test\Run", "approved": r"Software\MindSync test\Approved"}
    table = lambda **x: print(json.dumps(x, ensure_ascii=False), flush=True)
    app = make_app(login)
    watch = Watch()

    def test(h):
        ok(h.do(lambda: app.tray.ok), "the tray icon is there")
        h.until(lambda: app.windows.index and app.windows.index.state("ready"), 20)
        h.free()

        def say(c, answer=None):
            h.free()
            before = len(h.shown())
            h.text(c)
            h.front()
            begin = time.perf_counter()
            h.key(0x0D)
            while not h.do(lambda: not app.busy and not app.waiting and app.idle):
                time.sleep(0.01)
            ms = round((time.perf_counter() - begin) * 1000)
            said = h.shown()[before:][1:]
            table(command=c, ms=ms, said=said[:6])
            return said
        # ---- typing in another app while a later plan asks and an alarm rings, the window is hidden ----
        say("open notepad")
        pad = notepads()[0]["hwnd"]
        old = app.home_file = BOX / "files/Documents/old.txt"
        old.parent.mkdir(parents=True, exist_ok=True)
        old.write_text("x")
        h.do(app.hide)
        time.sleep(0.3)
        ui.bring(pad)
        now = datetime.now().astimezone()
        save(BOX / "engine/later/q1.json", item("q1", now + timedelta(seconds=3), steps=[{"id": "s1", "tool": "fs.delete", "args": {"path": str(old)}}]))
        save(BOX / "engine/later/r1.json", item("r1", now + timedelta(seconds=14), "alarm"))
        text = "yes y i type here \n" * 14
        hand = Hand()
        letters = []
        wrong = type_there(pad, text, 0.045, hand, now.timestamp(), letters)
        fronts = {}
        for _, front, _, _ in letters:
            fronts[front] = fronts.get(front, 0) + 1
        table(window_in_front_at_every_letter=fronts, letters_recorded=len(letters))
        with open(BOX.parent / "checks/typing_front.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"time": now.isoformat(timespec="seconds"), "letters": letters}) + "\n")
        typed = note_text(pad)[0][1].replace("\r\n", "\n")
        state = h.do(lambda: (app.question and app.question.text, app.is_shown(), len(app.ringing)))
        table(command="(a later plan asks and an alarm rings while I type)", letters_typed=len(text), letters_in_notepad=len(typed), same=typed == text, another_window_in_front=wrong, real_keys=hand.keys, real_mouse_moves=hand.mouse, question=state[0], window=state[1], ringing=state[2])
        ok(typed == text and not wrong, f"the typing was not interrupted: {len(typed)} of {len(text)}, {wrong}")
        ok(state[0] and "old.txt" in state[0] and state[1] and old.exists() and state[2] == 1, f"the question is there, nothing is approved: {state}")
        ok(watch.has("I need your answer.", 1) and watch.has("Your alarm is ringing.", 1) and not any("old.txt" in x for x in watch.seen), f"both notifications, no file name in them: {list(watch.seen)}")
        ok(win.user32.GetForegroundWindow() == pad, "Notepad still has the keyboard")
        h.click(lambda: app.quiet_button)
        ok(h.do(lambda: not app.ringing), "Stop ringing")
        h.type("no")
        h.free()
        ok(old.exists(), "No: the file is still there")
        end_notepad()
        if "--typing" in sys.argv:
            return
        # ---- the commands. Three of them ring later ----
        say("set a timer for 1 minute")
        begin = [datetime.now().astimezone()]
        say("remind me in 2 minutes to drink water")
        begin.append(datetime.now().astimezone())
        clock = datetime.now().astimezone() + timedelta(minutes=3)
        say(f"wake me up at {clock:%I:%M %p}".replace(" 0", " ").lower())
        say("every hour remind me to stretch")
        say("add a note buy milk")
        ok(any("buy milk" in x for x in say("show my notes")), "the note is shown")
        say("remind me every 5 minutes to blink")
        plans = h.do(lambda: [(p["when"], p["what"]) for p in app.plans])
        table(list=plans)
        ok(len(plans) == 4 and ("every hour", 'reminder "stretch"') in plans, f"{plans}")
        saved = lambda: b"".join(f.read_bytes() for f in (BOX / "engine").rglob("*") if f.is_file() and f.name != "notes.json").decode("utf-8", "replace").lower()
        ok(not any(x in saved() for x in ("drink water", "stretch", "buy milk", "blink")), "the words are in no saved file, while they wait")
        # ---- quit says it first ----
        h.do(app.quit)
        ok(h.do(lambda: app.question is not None and app.question.do is not None and app.alive and "every hour" in app.leave_text), "Quit says what will not run")
        h.key(0x0D), h.key(0x20), h.key(0x0D)
        ok(h.do(lambda: app.question is not None), "Enter and Space are no answer")
        h.type("n", 0)
        ok(h.do(lambda: app.question is None and app.alive), "n: MindSync stays")
        # ---- cancel every hour, and one more that must not ring ----
        i = h.do(lambda: next(i for i, p in enumerate(app.plans) if p["when"] == "every hour"))
        h.click(lambda: look.plan_button(app, i))
        h.free()
        ok(h.do(lambda: len(app.plans)) == 3, "Cancel in the list")
        h.do(app.hide)
        # ---- they ring ----
        app.rang.clear()
        want = [("timer", begin[0] + timedelta(seconds=60), "1 minute is over."), ("reminder", begin[1] + timedelta(seconds=120), "drink water"), ("alarm", clock.replace(second=0, microsecond=0), "Your alarm is ringing.")]
        for kind, due, text in want:
            while time.time() < due.timestamp() + 5 and not any(k == kind for _, k, _ in app.rang):
                time.sleep(0.1)
            got = next((t for t, k, x in app.rang if k == kind and x == text), None)
            seen = watch.has(text, 5)
            time.sleep(0.2)
            table(rings=kind, seconds_late=got and round(got - due.timestamp(), 2), notification=seen, sound="again and again" if h.do(lambda: bool(app.ringing)) else "once")
            ok(got and -1.5 < got - due.timestamp() < 1.5 and seen, f"{kind}: {got}")
            if kind != "reminder":
                h.do(app.stop_ringing)
        ok("drink water" not in saved(), "after it rang the words are in no file")
        old_plans.extend(p["id"] for p in h.do(lambda: app.plans or []))
        app.runner.engine.later.add_ring("alarm", "Your alarm is ringing.", {"at": (datetime.now().astimezone() + timedelta(hours=5)).isoformat()})
        app.runner.engine.later.add_ring("reminder", "stretch", {"repeat": "hourly", "every": 2, "from": datetime.now().astimezone().isoformat(), "timezone": ZONE})
        missed = item("m1", datetime.now().astimezone() - timedelta(minutes=20), "alarm")
        save(BOX / "engine/later/m1.json", missed)
        app.due = datetime.fromisoformat(missed["next_run"])
    old_plans, error = [], None
    try:
        test_window.with_app(app, test)
        end_app(app)
        if "--typing" in sys.argv:
            return
        # ---- MindSync is started again ----
        due, app = app.due, make_app(login)

        def second(h):
            h.until(lambda: app.question, 20)
            q = h.do(lambda: app.question.text)
            table(after_the_new_start=q)
            ok(q == f"I missed this at {due.hour}:{due:%M}. Run it now? It was: alarm.", q)
            h.type("yes")
            h.free()
            time.sleep(0.3)
            plans = h.do(lambda: [(p["when"], p["what"]) for p in app.plans])
            table(list_after_the_new_start=plans)
            ok(len(plans) == 2 and ("every 2 hours", 'reminder "stretch"') in plans, f"the active plans are still there: {plans}")
            # ---- the setting ----
            h.do(app.show_settings)
            ok(h.do(lambda: (app.sign_button.on(), app.office_button.on())) == (False, True), "sign in OFF, Office ON at the start")
            h.do(lambda: (look.press(app.sign_button), look.press(app.office_button)))
            ok(rings.signs_in(**login) is True and app.windows.close_office() is False, "both settings work")
            h.do(lambda: (look.press(app.sign_button), app._settings_end()))
            ok(rings.signs_in(**login) is False, "and off again")
        test_window.with_app(app, second)
        db = Path(os.environ["LOCALAPPDATA"], "Microsoft/Windows/Notifications")
        found = []
        for f in db.glob("wpndatabase.db*"):                 # only: is my own test text in it?
            try:
                data = f.read_bytes()
                found.append(any("drink water".encode(c) in data for c in ("utf-8", "utf-16-le")))
            except OSError:
                found.append("can't be read")
        print("   Windows itself keeps the text of the notification in its own list:", found)
    finally:
        watch.over.set()
        end_notepad()
        end_app(app)
        for x in (r"\Run", r"\Approved", ""):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r"Software\MindSync test" + x)
            except OSError:
                pass


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if BOX.exists():
        sys.exit("test_real exists already")
    if "--real" in sys.argv:
        test_window.nobody()
    test_files.make()
    try:
        real() if "--real" in sys.argv else times() if "--times" in sys.argv else rules()
        return count.end()
    finally:
        rings.quiet()
        test_windows.tidy()


if __name__ == "__main__":
    sys.exit(bool(main()))
