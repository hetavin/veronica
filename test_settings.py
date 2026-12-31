"""Group F: settings and power. Files only in test_real, which is deleted at the end. Restart and shut down never happen here: test_copies.py blocks them.
python test_settings.py            quiet: rules with a made-up Windows. Nothing is switched
python test_settings.py --hidden   the countdown and the reminder setting in a hidden window, 40 s. Nothing real happens
python test_settings.py --times    10 real runs of each tool. Opens the 20 pages of the settings, mutes the microphone for moments
python test_settings.py --real     the commands in the window with the real model. Switches Wi-Fi and Bluetooth OFF for 15 seconds, night light and dark mode for moments.
                                   Two own programs switch Wi-Fi and Bluetooth on again, also if this test breaks
python test_settings.py --sleep    sleeps for real, only after the ok of the user. With --short: about 5 minutes
python test_settings.py --excel    opens the real Excel once and closes it again
python test_settings.py --back wifi 15 F     (one of these own programs)"""
import json, os, subprocess, sys, time
import convert
from test_count import Count
from datetime import datetime, timedelta
from pathlib import Path
import test_look as look, rings, switches, test_copies, test_files, test_rings, test_window, test_windows, ui, win
from check_tools import TOOLS
from engine import SAY
from test_rings import START, ZONE, World, end_app, make_app

BOX = test_windows.BOX
NAMES = TOOLS["setting.set"]["inputs"]["name"]["values"]
PAGES = TOOLS["settings.open"]["inputs"]["page"]["values"]
count = Count("settings")
ok = count.ok


def back(name, seconds, note):
    """An own program: when the setting goes off, it comes on again after some seconds"""
    if switches.read(name) is not True:
        return
    switch = test_copies.real["switch"]                      # test_copies.py blocks switching in tests. This program only switches ON
    if not switch(name, True):                  # changes nothing, but shows that this program may switch it
        return
    Path(note).write_text("ready")
    end = time.time() + 150
    while time.time() < end and switches.read(name):
        time.sleep(0.2)
    if time.time() < end:
        time.sleep(seconds)
    for _ in range(60):
        try:
            if switches.read(name):
                break
            switch(name, True)
        except Exception:
            pass
        time.sleep(1)


def guards(name, times=(15, 25)):
    """Two of them, so one may fail. They live on without this test"""
    for i, seconds in enumerate(times):
        note = BOX / f"back_{name}_{i}_{time.time_ns()}.txt"
        subprocess.Popen([sys.executable, __file__, "--back", name, str(seconds), str(note)], creationflags=0x08000000 | 0x00000200, close_fds=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        end = time.time() + 10
        while not note.exists():
            if time.time() > end:
                raise RuntimeError(f"the program that switches {name} on again does not run, so nothing is switched off")
            time.sleep(0.05)


class Made:
    """A made-up Windows: what is on, what may be switched, what the user does on a page"""

    def __init__(self):
        self.on, self.no, self.user, self.pages, self.log = {x: x in ("wifi", "bluetooth", "microphone", "camera", "touchpad") for x in NAMES}, set(), True, [], []
        self.missing, self.dark, self.stuck = set(), set(), set()

    def read(self, name):
        if name in self.missing:
            raise switches.NoDevice
        if name in self.dark:
            raise OSError
        return self.on[name]

    def switch(self, name, on):
        self.log.append((name, on))
        if name in self.no:
            return False
        if name not in self.stuck:
            self.on[name] = on
        return True

    def start(self, target, args=None):
        self.pages.append(target)
        if self.user:
            for x, way in TOOLS["setting.set"]["ways"].items():
                if way.get("otherwise", way["how"]) == target and x not in self.dark:
                    self.on[x] = not self.on[x]
        return 0


def rules():
    m, keep = Made(), (switches.read, switches.switch, win.start, win.power_off, win.sleep_now, win.sleep_kind, subprocess.run)
    switches.read, switches.switch, win.start = m.read, m.switch, m.start
    direct = {x for x, way in TOOLS["setting.set"]["ways"].items() if way["way"] == "direct"}
    try:
        ok(direct == set(switches.SWITCH) and set(switches.READ) == set(NAMES), "tools.json and switches.py have the same settings")
        # ---- all 12, both directions, Undo ----
        for x in NAMES:
            for _ in range(2):
                w, old = World(f"s_{x}"), m.on[x]
                m.pages.clear(), m.log.clear()
                r = w.run(("setting.set", {"name": x, "on": not old}))
                ok(r["how"] == ["succeeded"] and m.on[x] is not old and bool(m.pages) == (x not in direct), f"{x}: {r['lines']} {m.pages}")
                asks = {"name": x, "on": not old} in TOOLS["setting.set"]["asks"]["only_if"]
                ok(len(w.asked) == asks, f"{x} {not old}: asked {w.asked}")
                u = w.r.undo()
                ok(m.on[x] is old and u["ok"], f"Undo {x}: {u['lines']} {m.log}")
                w.run(("setting.set", {"name": x, "on": not old}))
        # ---- said before ----
        w = World("warn")
        for x in ("wifi", "bluetooth"):
            m.on[x] = True
            w.run(("setting.set", {"name": x, "on": False}))
        m.on["airplane_mode"] = False
        w.run(("setting.set", {"name": "airplane_mode", "on": True}))
        ok(w.told[0] == "I turn Wi-Fi OFF. Then the internet over Wi-Fi stops." and w.asked == ["Turn Bluetooth OFF? Then Bluetooth mice, keyboards and headphones stop.", "Turn Airplane mode ON? Then the internet stops."], f"{w.told} {w.asked}")
        # ---- a No, already so, no device, can't say ----
        w = World("no", answer=False)
        m.on.update(bluetooth=True, wifi=True), m.log.clear()
        ok(w.run(("setting.set", {"name": "bluetooth", "on": False}))["how"] == ["denied"] and not m.log, "No: nothing is switched")
        ok(w.run(("setting.set", {"name": "wifi", "on": True}))["lines"] == ["Wi-Fi is already ON."] and not m.log, "already on: nothing is switched")
        ok(w.r.undo()["lines"] == ["Nothing was changed there, so there is nothing to undo."] and not m.log, "Undo of a command that changed nothing")
        m.missing.add("camera")
        ok(w.run(("setting.get", {"name": "camera"}))["lines"] == ["This PC has no camera."], "no camera")
        m.dark.add("night_light")
        ok(w.run(("setting.get", {"name": "night_light"}))["lines"] == ["I can't see if night light is on."], "can't say")
        r = w.run(("setting.set", {"name": "night_light", "on": True}))
        ok(r["lines"] == ["I opened the page. Please switch night light ON there."], r["lines"])
        # ---- Windows says yes, but nothing changes: maybe done, once ----
        m.stuck.add("wifi"), m.log.clear()
        r = w.run(("setting.set", {"name": "wifi", "on": False}))
        ok(r["how"] == ["maybe_done"] and len(m.log) == 1 and r["lines"] == ["I tried to turn Wi-Fi OFF, but I can't see that it worked."], f"{r['lines']} {m.log}")
        m.stuck.clear()
        # ---- Windows says no: the page ----
        m.no.add("wifi"), m.pages.clear()
        r = w.run(("setting.set", {"name": "wifi", "on": False}))
        ok(r["how"] == ["succeeded"] and m.pages == ["ms-settings:network-wifi"], f"{r['lines']} {m.pages}")
        # ---- the user does nothing on the page. Stop ends the waiting ----
        m.user = False
        w.w.stopped = lambda: True
        r = w.run(("setting.set", {"name": "dark_mode", "on": True}))
        ok(r["lines"] == ["Dark mode has not changed. You can still switch it on the page that I opened."], r["lines"])
        # ---- pages ----
        m.pages.clear()
        w.run(*[("settings.open", {"page": x}) for x in PAGES], ("settings.open", {}))
        ok(len(set(m.pages)) == 21 and m.pages[-1] == "ms-settings:", f"{m.pages}")
        # ---- the night light in the registry ----
        off = "43 42 01 00 0a 02 01 00 2a 06 82 f4 ad d5 06 2a 2b 0e 13 43 42 01 00 d0 0a 02 c6 14 fa dd c7 b1 d1 cc d1 ee 01 00 00 00 00"
        on = off.replace("0e 13", "0e 15").replace("01 00 d0 0a", "01 00 10 00 d0 0a")
        ok(switches.night(bytes.fromhex(off)) is False and switches.night(bytes.fromhex(on)) is True, "night light: both forms")
        for wrong in ("", "43 42 01 00", off[:41], on.replace("d0 0a 02", "d0 0b 02")):
            try:
                switches.night(bytes.fromhex(wrong))
                ok(False, f"night light: unknown form {wrong}")
            except OSError:
                ok(True, "")
        # ---- power ----
        did, seconds = [], []
        win.power_off, win.sleep_now = lambda to: did.append(to) or True, lambda kind: did.append(kind)
        win.sleep_kind = lambda: "s3"                        # a computer of GitHub can't sleep at all
        for to, question in (("restart", "Restart this PC now? Please save your work first."), ("shut down", "Shut down this PC now? Please save your work first."), ("sleep", "Put this PC to sleep now?")):
            for yes, end in ((False, True), (None, True), (True, False), (True, None), (True, True)):
                w = World(f"p{to}{yes}{end}", answer=yes)
                w.w.count = lambda text, s: seconds.append((text, s, len(w.asked))) or end
                did.clear(), seconds.clear()
                r = w.run(("power.set", {"to": to}))
                ok(w.asked == [question] and len(seconds) == bool(yes) and bool(did) == bool(yes and end), f"{to} {yes} {end}: {w.asked} {seconds} {did}")
                ok(not seconds or seconds[0] == (f"{to.capitalize()} in {{n}} seconds. Work that you have not saved can be lost.", 10, 1), seconds)
            w = World(f"q{to}")
            ok(w.run(("power.set", {"to": to}))["lines"] == ["OK, I did not do it."] and len(did) == 1, "no window, no countdown: nothing happens")
        win.sleep_kind = lambda: None
        w.w.count = lambda *a: True
        ok(w.run(("power.set", {"to": "sleep"}))["lines"] == ["This PC can't sleep."] and len(did) == 1, "a PC that can only hibernate")
        # ---- a later plan and a repeated one ----
        for rule, later in (({"at": (START + timedelta(hours=13)).isoformat()}, 1), ({"repeat": "daily", "time": "23:00", "timezone": ZONE}, 2)):
            w = World(f"later{later}")
            w.w.count = lambda *a: True
            did.clear()
            p = {"plan_version": "2", "goal": "", "schedule": rule, "steps": [{"id": "s1", "tool": "power.set", "args": {"to": "shut down"}}]}
            w.e.later.add(p)
            first = list(w.asked)
            w.now += timedelta(hours=13)
            w.r.tick()
            ok(len(w.asked) == 1 and did == ["shut down"] and len(first) == (later == 1), f"{rule}: {first} {w.asked} {did}")
            w.now += timedelta(days=1)
            w.r.tick()
            ok(len(w.asked) == later and len(did) == later, f"the next day: {w.asked}")
        w = World("late", answer=False)
        w.w.count = lambda *a: True
        did.clear()
        w.e.later.engine.ask = lambda q: True
        w.e.later.add({"plan_version": "2", "goal": "", "schedule": {"at": (START + timedelta(hours=1)).isoformat()}, "steps": [{"id": "s1", "tool": "power.set", "args": {"to": "shut down"}}]})
        w.e.later.engine.ask = w.r._ask
        w.now += timedelta(hours=2)
        w.r.tick()
        ok(not did and w.asked == ["I missed this at 11:00. Run it now? It was: shut down this PC."], f"missed by an hour: {w.asked} {did}")
        # ---- the activation window of Office comes later than the command waits ----
        w, tries, windows = World("office"), [], win.windows
        w.w.office_wait, w.w._office = (0.2, 5), lambda hwnd: tries.append(hwnd) or len(tries) >= 4
        win.windows = lambda: [{"path": r"C:\\x\\EXCEL.EXE", "hwnd": 7}]
        try:
            begin = time.time()
            w.w._office_start("excel.exe")
            took = time.time() - begin
            time.sleep(1.5)
            ok(took < 0.1 and len(tries) == 4, f"the command does not wait, and the background stops after it is closed: {took:.1f} {len(tries)}")
            begin = time.time()
            w.w._settled()
            ok(time.time() - begin < 0.1 and w.w.office_new is None, "closed already: the next step does not wait")
            w.w.office_wait = (1, 5)
            w.w._office = lambda hwnd: False                 # Office is activated: no such window comes
            w.w._office_start("excel.exe")
            begin = time.time()
            w.w._settled()
            ok(0.8 < time.time() - begin < 1.5, f"a step that needs the window waits a moment for it: {time.time() - begin:.1f} s")
            w.w._office_start("excel.exe")
            time.sleep(1.2)
            begin = time.time()
            w.w._settled()
            ok(time.time() - begin < 0.1, "a command some seconds later does not wait at all")
            w.w._office_start("excel.exe")
            begin = time.time()
            w.w._settled(False)
            ok(time.time() - begin < 0.4 and w.w.office_new, "opening another app waits only for the window")

            class Waits(Exception):
                pass

            def settled(use=True):
                raise Waits
            w.w._settled = settled
            for name, args in {"app.open": {"name": "x"}, "app.close": {"name": "x"}, "app.status": {"name": "x"}, "file.open": {"path": "x"}, "window.switch": {"name": "x", "real": {}}, "window.arrange": {"side": "left"}, "window.desktop": {}, "screen.capture": {}}.items():
                try:
                    w.w.tools[name]["fn"](**args)
                    ok(False, f"{name} right after opening a Word file must wait for its window")
                except Waits:
                    ok(True, name)
        finally:
            win.windows = windows
        # ---- 5 minutes before, and 60 seconds: only for later plans ----
        plan = lambda rule, *steps: {"plan_version": "2", "goal": "", "schedule": rule, "steps": [{"id": f"s{i}", "tool": x, "args": y} for i, (x, y) in enumerate(steps, 1)]}
        once, daily = {"at": (START + timedelta(hours=13)).isoformat()}, {"repeat": "daily", "time": "23:00", "timezone": ZONE}
        for to in ("shut down", "restart"):
            for rule in (once, daily):
                for press in (False, True):
                    w, warned, counts = World(f"warn{to}{len(rule)}{press}"), [], []
                    w.w.count = lambda text, s: counts.append(s) or True
                    w.e.later.warn = lambda *a: warned.append(a)
                    did.clear()
                    w.e.later.add(plan(rule, ("power.set", {"to": to})))
                    w.go(hours=12, minutes=54, seconds=59)
                    ok(not warned, "not earlier than 5 minutes before")
                    w.go(seconds=1), w.go(seconds=30), w.go(seconds=30)
                    ok([x[1] for x in warned] == [f"Veronica will {to} the PC at 23:00. Cancel?"], f"once, 5 minutes before: {warned}")
                    if press:
                        said = w.e.later.skip(warned[0][0])
                        ok(said == SAY["skipped" if rule is daily else "cancelled"], said)
                    w.go(minutes=5)
                    w.r.tick()
                    ok((did, counts) == (([], []) if press else ([to], [60])), f"{to} {rule} cancel {press}: {did} {counts}")
                    if rule is daily:                        # Cancel is only for this one time
                        w.go(hours=23, minutes=56)
                        ok(len(warned) == 2, f"the next day it warns again: {warned}")
                        w.go(minutes=5), w.r.tick()
                        ok(did == [to] * (2 - press), f"the next day: {did}")
        win.sleep_kind = lambda: "standby"
        w, counts, warned = World("nowarn"), [], []
        w.w.count, w.e.later.warn = lambda text, s: counts.append(s) or True, lambda *a: warned.append(a)
        w.e.later.add(plan({"at": (START + timedelta(minutes=10)).isoformat()}, ("power.set", {"to": "sleep"})))
        w.go(minutes=9), w.go(minutes=2), w.r.tick()
        ok(not warned and counts == [10], f"sleep: no warning, 10 seconds: {warned} {counts}")
        w.run(("power.set", {"to": "restart"}))
        ok(counts == [10, 10], "a command for now: 10 seconds")
        # ---- the fixed text for Windows ----
        runs = []
        win.power_off = test_copies.real["power"]
        subprocess.run = lambda what, **k: runs.append((what, k.get("shell"))) or type("R", (), {"returncode": 0})
        ok(win.power_off("restart") and win.power_off("shut down") and [x[0][1:] for x in runs] == [["/r", "/t", "0"], ["/s", "/t", "0"]] and all(x[0][0].lower().endswith(r"\system32\shutdown.exe") and not x[1] for x in runs), runs)
    finally:
        switches.read, switches.switch, win.start, win.power_off, win.sleep_now, win.sleep_kind, subprocess.run = keep


def settings_window():
    return next((x["hwnd"] for x in test_copies.real["windows"]() if x["class"] == "ApplicationFrameWindow" and x["path"].lower().endswith("systemsettings.exe")), None)


def close_settings():
    hwnd = settings_window()
    if hwnd:
        win.close(hwnd)


def press(*wanted, seconds=15):
    """The hand of the user on the page of Windows: one thing after the other, by its name"""
    for name in wanted:
        end = time.time() + seconds
        if name.startswith("key "):                          # the open list is an own window without a name: a real key, only if the page is in front
            hwnd = settings_window()
            if not hwnd or not ui.is_front(hwnd) or not ui.press_keys(name[4:], lambda: ui.is_front(hwnd)):
                return print("   the page is not in front, no key was sent")
            time.sleep(0.3)
            continue
        while True:
            hwnd = settings_window()
            try:
                x = next((x for x in ui.names(hwnd) if x["name"] == name and x["on"]), None) if hwnd else None
                if x and ui.press_it(hwnd, x["id"], name):
                    break
            except OSError:
                pass
            if time.time() > end:
                return print(f"   the page has no {name}")
            time.sleep(0.3)
        time.sleep(0.5)


def everything():
    out = {}
    for x in NAMES:
        try:
            out[x] = switches.read(x)
        except (OSError, switches.NoDevice) as e:
            out[x] = repr(e)
    return out


def times():
    took, before = {}, everything()
    w = World("times", clock=lambda: datetime.now().astimezone())
    p = test_rings.Pretend(BOX / "pretend")

    def t(tool, **args):
        begin = time.perf_counter()
        r = w.run((tool, args))
        took.setdefault(tool, []).append((time.perf_counter() - begin) * 1000)
        ok(r["ok"], f"{tool} {args}: {r['lines']}")
        return r
    for name, args in (("settings.open", {"page": "sound"}), ("setting.get", {"name": "wifi"}), ("setting.set", {"name": "wifi", "on": False}), ("power.set", {"to": "restart"})):
        p.tools[name]["fn"](**args)
    print("   " + " ".join(p.said))
    test_copies.ALLOW.update(("settings", "microphone"))
    try:
        for _ in range(10):
            for x in NAMES:
                t("setting.get", name=x)
        for i in range(10):
            t("setting.set", name="microphone", on=before["microphone"] is (i % 2 == 1))
        ok(everything()["microphone"] is before["microphone"], "the microphone is as before")
        for x in PAGES:
            t("settings.open", page=x)
            time.sleep(1.3)
            found = [y["name"] for y in ui.names(settings_window()) if y["kind"] == "button"] if settings_window() else []
            print(f"   {x}: {[y for y in found if 'Settings' not in y and '@' not in y and y != 'Back'][:4]}")
        from test_screen import show_times
        show_times(took)
        print("before:", before)
    finally:
        test_copies.ALLOW.clear()
        close_settings()


def online(seconds=40):
    end = time.time() + seconds
    while time.time() < end:
        try:
            with switches.tethering() as x:
                if x:
                    return True
        except (OSError, switches.NoDevice):
            pass
        time.sleep(0.5)
    return False


def user(h, app):
    """say(command, yes=True, hand=("Turn on now",)) -> what Veronica said"""
    import threading

    def say(c, yes=True, hand=(), cancel=False):
        h.free()
        before, asked, counted, waited = len([x for x in h.shown() if x]), [], [], 0.0            # the empty report counts as 0 lines
        if c != "UNDO":
            h.text(c)
        h.front()
        if hand:
            threading.Thread(target=press, args=hand, daemon=True).start()
        begin = time.perf_counter()
        h.do(app.undo) if c == "UNDO" else h.key(0x0D)
        while h.do(lambda: len([x for x in "\n".join(app.lines).split("\n") if x])) <= before and time.perf_counter() - begin < 10:       # the command has arrived
            time.sleep(0.01)
        while not h.do(lambda: not app.busy and not app.waiting and app.idle):
            text = h.do(lambda: app.question and app.question.text)
            if text:
                start = time.perf_counter()
                asked.append(text)
                h.type("y")
                ok(h.do(lambda: app.question is not None), "y does not approve")
                h.type("yes" if yes else "no", 0)
                waited += time.perf_counter() - start
            if h.do(lambda: app.counting is not None) and not counted:
                counted.append(time.perf_counter())
                if cancel:
                    time.sleep(1.2)
                    h.click(lambda: app.cancel_button, 0)
            time.sleep(0.01)
        ms = round((time.perf_counter() - begin - waited) * 1000)
        said = h.shown()[before:][1:]
        print(json.dumps({"command": c, "ms": ms, "asked": asked, "said": said, **({"countdown_s": round(time.perf_counter() - counted[0], 1)} if counted else {}), **({"hand on the page": hand} if hand else {})}, ensure_ascii=False), flush=True)
        return said, asked, counted and time.perf_counter() - counted[0]
    return say


def real():
    before, blocked = everything(), test_copies.BLOCKED
    print("before:", before)
    app = make_app({"command": "x", "key": r"Software\Veronica test\Run", "approved": r"Software\Veronica test\Approved"})
    watch = test_rings.Watch()

    def goes_off(say, c, name, **more):
        """It comes on again by itself"""
        guards(name)
        test_copies.ALLOW.add(name)
        out, begin = say(c, **more), time.time()
        test_copies.ALLOW.discard(name)
        ok(switches.read(name) is False, f"{name} is off")
        while not switches.read(name) and time.time() < begin + 60:
            time.sleep(0.2)
        print(f"   {name} was off and came on again by itself after {time.time() - begin:.0f} s")
        ok(switches.read(name) is True and time.time() - begin < 30, f"{name} is on again")
        time.sleep(11)                                      # the second program ends too
        return out

    def test(h):
        h.until(lambda: app.windows.index and app.windows.index.state("ready"), 20)
        say = user(h, app)
        test_copies.ALLOW.add("settings")
        ok(say("open bluetooth settings")[0] == ["The settings are open."], "bluetooth page")
        ok(say("open display settings")[0] == ["The settings are open."], "display page")
        ok("Wi-Fi is on." in say("is my wifi on")[0], "wifi?")
        ok("Bluetooth is on." in say("is bluetooth on")[0], "bluetooth?")
        ok("Night light is now ON." in say("turn on night light", hand=("Turn on now",))[0] and switches.read("night_light"), "night light")
        say("UNDO", hand=("Turn off now",))
        ok(switches.read("night_light") is False, "night light Undo")
        ok(say("turn on dark mode")[0] == ["Dark mode is already ON."], "dark mode is on already")
        ok(say("UNDO")[0] == ["Nothing was changed there, so there is nothing to undo."], "Undo of a command that changed nothing")
        ok("Dark mode is now OFF." in say("turn off dark mode", hand=("Choose your mode", "key up", "key enter"))[0] and switches.read("dark_mode") is False, "dark mode")
        say("UNDO", hand=("Choose your mode", "key down", "key enter"))
        ok(switches.read("dark_mode") is True, "dark mode Undo")
        test_copies.ALLOW.add("microphone")
        ok(say("mute my microphone")[0] == ["The microphone is now OFF."] and not switches.read("microphone"), "microphone off")
        ok(say("UNDO")[1] and switches.read("microphone"), "Undo asks, because the microphone comes on")
        # ---- restart and shut down: the last function is blocked ----
        out = say("restart my pc", yes=False)
        ok(out[1] and not out[2] and not blocked, "No: no countdown")
        out = say("restart my pc")
        ok(out[1] == ["Restart this PC now? Please save your work first."] and 9.5 < out[2] < 11.5 and blocked[-1:] == ["restart"], f"{out} {blocked}")
        out = say("restart my pc", cancel=True)
        ok(out[0] == ["OK, I did not do it."] and blocked.count("restart") == 1, f"Cancel: {out}")
        out = say("shut down at 11 pm")
        plans = h.do(lambda: [(p["when"], p["what"]) for p in app.plans or []])
        print("   list:", plans)
        ok(len(out[1]) == 1 and len(plans) == 1 and "shut down" not in blocked, f"{out} {plans}")
        h.click(lambda: look.plan_button(app, 0))
        h.free()
        ok(not h.do(lambda: app.plans), "cancelled in the list")
        # ---- the reminder setting ----
        h.do(app.show_settings)
        ok(h.do(app.text_button.on) is True, "reminder text: ON at the start")
        h.do(lambda: (look.press(app.text_button), app._settings_end()))
        app.ring("reminder", "secret zebra")
        ok(watch.has("Reminder from Veronica", 8) and not any("zebra" in x for x in watch.seen) and any("secret zebra" in x for x in h.shown()), f"OFF: {watch.seen}")
        app.settings.set("reminder_text", True)
        time.sleep(6)
        app.ring("reminder", "open zebra")
        ok(watch.has("open zebra", 8), "ON: the text is there")
        # ---- they come on again by themselves ----
        if "--no-radio" in sys.argv:
            return
        ok(goes_off(say, "turn off wifi", "wifi")[1] == [], "Wi-Fi asks nothing")
        ok(online(), "the internet is back")
        goes_off(say, "if wifi is on turn it off otherwise turn it on", "wifi")
        ok(online(), "the internet is back")
        ok(len(goes_off(say, "turn off bluetooth", "bluetooth")[1]) == 1, "Bluetooth asks")
    try:
        test_window.with_app(app, test)
    finally:
        watch.over.set()
        test_copies.ALLOW.clear()
        for x in ("wifi", "bluetooth", "microphone"):
            if switches.read(x) is not before[x]:
                test_copies.real["switch"](x, before[x])
        end_app(app)
        close_settings()
        after = everything()
        print("after: ", after)
        ok(after == before, "every setting is as before")


def hidden():
    """The countdown and the reminder setting in the hidden window: made-up model, no real key, click, sound or notification, and nothing is switched"""
    from test_translate import Script, ready, says
    shown, keep = [], (rings.sound, win.sleep_kind)
    rings.sound = lambda kind: True
    if os.environ.get("GITHUB_ACTIONS"):                     # it can't sleep at all. Sleeping itself is blocked in every test
        win.sleep_kind = lambda: "s3"
    tray = type("T", (), {"ok": True, "message": lambda self, a, b: shown.append((a, b)) or True, "remove": lambda self: None})()

    def make(a):
        r = a._make(a)
        a.windows.roots = [BOX / "files"]
        r.model = r.translator.model = Script(*[says(ready(("power.set", {"to": to})), ask_first=True) for to in ("restart", "restart", "restart", "shut down", "sleep", "restart")])
        return r
    app = look.App(BOX, make=make, name="Veronica test", only=True)
    app.tray = tray

    def test(h):
        def go(c, end):
            h.free()
            before, count = len(h.shown()), len(test_copies.BLOCKED)
            h.do(lambda: app.command(c))
            ok(h.until(lambda: app.question), f"{c}: it asks")
            time.sleep(0.2)
            ok(h.do(lambda: app.counting is None), "no countdown before the Yes")
            h.do(lambda: app.answer(app.question, True))
            ok(h.until(lambda: app.counting), "the countdown is there")
            begin = time.time()
            first = h.do(lambda: look.text(app.title))
            time.sleep(1.2)
            second = h.do(lambda: look.text(app.title))
            if end:
                h.do(end)
            h.free()
            return first, second, time.time() - begin, test_copies.BLOCKED[count:], h.shown()[before:][1:]
        for name, end in (("Cancel", app.cancel_count), ("Stop", app.stop), ("Escape", app.escape)):
            first, second, _, did, said = go("restart my pc", end)
            ok(first == "Restart in 10 seconds. Work that you have not saved can be lost." and second != first and not did, f"{name}: {first} {second} {did} {said}")
        for c, did_what in (("shut down my pc", "shut down"), ("put the pc to sleep", f"sleep {win.sleep_kind()}")):
            _, _, seconds, did, said = go(c, None)
            ok(9 < seconds < 12 and did == [did_what], f"{c}: {seconds:.1f} s {did} {said}")
        # ---- a countdown that comes back much too late, for example after a sleep ----
        c = {"text": "{n}", "seconds": 10, "end": None, "over": __import__("threading").Event(), "go": False}
        h.do(lambda: app._on_countdown(c))
        h.do(lambda: app._count(c["end"] + 60))
        ok(c["over"].is_set() and not c["go"], "too late: nothing happens")
        # ---- the warning in the window, also while a question is open ----
        due = datetime.now().astimezone() + timedelta(minutes=4)
        shown.clear()
        later = app.engine.later
        later.add({"plan_version": "2", "goal": "", "schedule": {"repeat": "daily", "time": f"{due:%H:%M}", "timezone": convert.local_zone()}, "steps": [{"id": "s1", "tool": "power.set", "args": {"to": "shut down"}}]})
        words = f"Veronica will shut down the PC at {due:%H:%M}. Cancel?"
        ok(h.until(lambda: app.warnings, 5) and shown == [("Veronica", words)], f"{shown}")
        h.do(lambda: app.command("restart my pc"))
        ok(h.until(lambda: app.question), "a question is open")
        h.do(lambda: look.press(app.warn_button))
        ok(h.do(lambda: not app.warnings and app.question is not None and SAY["skipped"] in "\n".join(app.lines) and len(app.plans) == 1), "Cancel works at once, the question stays, the daily plan stays")
        ok(datetime.fromisoformat(later.all()[0]["next_run"]) > due + timedelta(hours=23), "the next time is tomorrow")
        h.do(lambda: app.answer(app.question, False))
        h.free()
        # ---- the reminder setting ----
        shown.clear()
        app.ring("reminder", "secret zebra")
        app.settings.set("reminder_text", False)
        app.ring("reminder", "secret zebra"), app.ring("timer", "1 minute is over.")
        ok(shown == [("Reminder", "secret zebra"), ("Veronica", "Reminder from Veronica"), ("Timer", "1 minute is over.")], shown)
        ok(h.until(lambda: "secret zebra" in "\n".join(app.lines)), "the window itself shows the words")
        h.do(app.stop_ringing)
    try:
        test_window.with_app(app, test, show=False)
    finally:
        rings.sound, win.sleep_kind = keep
        end_app(app)


def sleep(short=False):
    """Only after the ok of the user. An alarm in 5 minutes, then the PC sleeps, the user wakes it after about 20 minutes.
    short: an alarm in 1 minute that is missed after 1 more minute, only this one. The user wakes the PC after 3 to 4 minutes"""
    app = make_app({"command": "x", "key": r"Software\Veronica test\Run", "approved": r"Software\Veronica test\Approved"})

    def test(h):
        h.until(lambda: app.windows.index and app.windows.index.state("ready"), 20)
        say, later = user(h, app), app.runner.engine.later
        for c in ("remind me tomorrow at 5 pm to look at the test", "remind me every day at 11 pm to stretch"):
            say(c)
        others = {x["id"]: json.dumps(x, sort_keys=True, default=str) for x in later.all()}
        ok(len(others) == 2 and "late_ok_minutes" not in str(others), "two other later plans with the normal limit")
        if short:
            time.sleep(60 - datetime.now().second + 0.5)     # the start of a minute, so the PC sleeps before it rings
        due = datetime.now().astimezone() + timedelta(minutes=1 if short else 5)
        print(say(f"wake me up at {due:%I:%M %p}".replace(" 0", " ").lower())[0], flush=True)
        if short:
            mine = [x for x in later.all() if x["id"] not in others]
            ok(len(mine) == 1 and mine[0]["ring"] == "alarm", f"one test alarm: {len(mine)}")
            later._save({**mine[0], "schedule": {**mine[0]["schedule"], "late_ok_minutes": 1}})
        test_copies.ALLOW.add("sleep")
        say("put the pc to sleep")
        test_copies.ALLOW.clear()
        print(f"   sleep was asked at {datetime.now():%H:%M:%S}", flush=True)
        last, end, question = time.time(), time.time() + 45 * 60, None
        while time.time() < end and not question:
            time.sleep(0.5)
            if time.time() - last > 5:
                print(f"   nothing ran from {datetime.fromtimestamp(last):%H:%M:%S} to {datetime.now():%H:%M:%S}", flush=True)
            last = time.time()
            try:
                question = h.do(lambda: app.question and app.question.text)
            except TimeoutError:                             # it slept in the middle of this
                continue
            if app.rang:
                break
        print("   rang:", [(f"{datetime.fromtimestamp(t):%H:%M:%S}", k) for t, k, _ in app.rang], "| question:", question, f"at {datetime.now():%H:%M:%S}", flush=True)
        ok(not app.rang and question == f"I missed this at {due.hour}:{due:%M}. Run it now? It was: alarm.", "missed, and asked after waking up")
        h.do(app.stop_ringing)
        if question:
            h.do(lambda: app.answer(app.question, False))
        h.free()
        time.sleep(3)
        ok(not app.rang, "after the No nothing rings")
        now = {x["id"]: json.dumps(x, sort_keys=True, default=str) for x in later.all() if x["id"] in others}
        ok(now == others, "the other later plans are unchanged, also their limit")
        print("   said:", [x for x in h.shown() if x][-3:], flush=True)
    try:
        test_window.with_app(app, test)
    finally:
        test_copies.ALLOW.clear()
        end_app(app)


def excel():
    """Real Excel, asked by the user once (prompt 12): which button does Veronica press?"""
    open_now = lambda: [x for x in test_copies.real["windows"]() if x["path"].lower().endswith("\\excel.exe")]
    if open_now():
        sys.exit("Excel is open already, so I don't test")
    pressed, press_it, app = [], ui.press_it, make_app({"command": "x", "key": r"Software\Veronica test\Run", "approved": r"Software\Veronica test\Approved"})
    ui.press_it = lambda hwnd, number, name: (pressed.append((win.text_of(hwnd, win.user32.GetWindowTextW), name)), press_it(hwnd, number, name))[1]

    def test(h):
        h.until(lambda: app.windows.index and app.windows.index.state("ready"), 20)
        test_copies.ALLOW.add("excel")
        said = user(h, app)("open excel")[0]
        end = time.time() + 40                               # the activation window may come after the command
        while not pressed and time.time() < end:
            time.sleep(0.2)
        time.sleep(2)
        said = h.shown()
        print("   pressed:", pressed, "| Excel windows:", len(open_now()))
        ok(pressed == [("Microsoft Office Activation Wizard", "Close")], f"only Close: {pressed}")
        ok(said.count("I closed the Office activation window.") == 1 and open_now(), said)
    try:
        test_window.with_app(app, test)
    finally:
        ui.press_it = press_it
        for x in open_now():
            win.close(x["hwnd"])
        end = time.time() + 15
        while open_now() and time.time() < end:
            time.sleep(0.5)
        print("   Excel windows left:", len(open_now()))
        end_app(app)


if __name__ == "__main__" and "--back" in sys.argv:
    i = sys.argv.index("--back")
    back(sys.argv[i + 1], float(sys.argv[i + 2]), sys.argv[i + 3])
    sys.exit()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if BOX.exists():
        sys.exit("test_real exists already")
    if "--real" in sys.argv or "--sleep" in sys.argv or "--excel" in sys.argv:
        test_window.nobody()
    test_files.make()
    try:
        hidden() if "--hidden" in sys.argv else excel() if "--excel" in sys.argv else real() if "--real" in sys.argv else sleep("--short" in sys.argv) if "--sleep" in sys.argv else times() if "--times" in sys.argv else rules()
        return count.end()
    finally:
        rings.quiet()
        test_windows.tidy()


if __name__ == "__main__":
    sys.exit(bool(main()))
