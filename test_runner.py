"""python test_runner.py           the new parts of engine.py and runner.py, with pretend tools
python test_runner.py --200     the 200 commands of checks/check_200.jsonl: from the text to the report, with the real model and pretend tools
Nothing real is opened, changed or deleted: all files are in a test folder that is deleted at the end."""
import collections, json, os, shutil, statistics, sys, tempfile, time
from test_count import Count
from datetime import datetime, timedelta
from pathlib import Path
import engine, private, safety, ui
from check_tools import HERE, TOOLS
from engine import SAY, AskAgain, Engine, MaybeDone, PlanError, ToolError, load, save
from pretend import Pretend
from runner import Runner, lines
from test_translate import Script, ready, says

ZONE, NOTEPAD = "Asia/Kolkata", {"process": "notepad.exe", "class": "Notepad", "title": "Untitled - Notepad"}
START = datetime.fromisoformat("2026-12-28T10:00:00+05:30")
PATH, S1 = "{{steps.s1.output.path}}", "{{steps.s1.output."
count = Count("runner")
ok = count.ok


def plan(*steps, **more):
    p = ready(*steps, **more)
    del p["status"]
    return {"plan_version": "2", "goal": "", **p}


class World:
    """An engine with pretend tools in its own test folder. asked: all questions. now: the clock"""

    def __init__(self, box, answer=True, model=None, wait=5, home=None):
        self.home = home or Path(tempfile.mkdtemp(dir=box))
        self.asked, self.now, self.answer, self.p = [], START, answer, Pretend(self.home / "files")
        self.r = Runner(model or Script(), self.home / "engine", self._ask, wait=wait, clock=lambda: self.now, zone=ZONE, tools=self.p.tools, front=lambda: NOTEPAD)
        self.e = self.r.engine

    def _ask(self, q):
        self.asked.append(q["question"])
        return self.answer(q) if callable(self.answer) else self.answer

    def run(self, *steps, ask_steps=(), **more):
        r = self.e.run(plan(*steps, **more), ask_steps)
        return r if "scheduled" in r else {**r, "how": [x.get("reason") or x["status"] for x in r["steps"].values()], "lines": lines(r)}

    def instead(self, tool, **more):
        self.p.tools[tool] = {**self.p.tools[tool], **more}


def tests(box):
    # ---- conditions ----
    both = [{"left": S1 + "level}}", "op": "<", "right": 60}, {"left": "{{steps.s2.output.on}}", "op": "==", "right": True}]
    for level, wifi, want in ((50, True, "succeeded"), (50, False, "condition_false"), (80, True, "condition_false"), (80, False, "condition_false")):
        w = World(box)
        w.instead("device.battery", fn=lambda: {"level": level, "charging": False, "text": ""})
        w.p.settings["wifi"] = wifi
        r = w.run(("device.battery", {}), ("setting.get", {"name": "wifi"}), ("volume.set", {"level": 20}, {"when": both}), ("music.play", {}, {"depends_on": ["s3"]}))
        ok(r["how"][2:] == [want, "succeeded"] and r["ok"] and w.p.volume == (20 if want == "succeeded" else 50), f"two conditions, battery {level}, wifi {wifi}: {r['how']}")
    ok(r["lines"][2] == "I did not set the volume to 20, because the condition was not true.", r["lines"])
    w = World(box)
    ok(w.run(("device.battery", {}), ("music.play", {}, {"when": both[0]}))["how"] == ["succeeded", "succeeded"], "one condition")
    three = both + [{"left": S1 + "charging}}", "op": "!=", "right": False}]
    ok(World(box).run(("device.battery", {}), ("setting.get", {"name": "wifi"}), ("music.play", {}, {"when": three}))["how"][2] == "succeeded", "three conditions")

    # ---- check 2 between the steps ----
    w = World(box)
    w.instead("fs.pick", fn=lambda **a: {"path": "C:\\Windows\\win.ini", "name": "win.ini"})
    w.instead("fs.delete", fn=lambda path: ok(False, "THE DELETE TOOL WAS CALLED FOR A SYSTEM FILE"))
    r = w.run(("fs.pick", {"query": "win"}), ("fs.delete", {"path": PATH}), ("music.play", {}, {"run_if_failed": ["s2"]}), ("music.pause", {}))
    ok(r["how"] == ["succeeded", "refused", "not_needed", "cancelled"] and not w.asked and r["lines"][1] == safety.SAY["system"], f"a system file from fs.pick: {r['how']} {r['lines']}")
    w = World(box)
    r = w.run(("fs.pick", {"query": "old report", "kind": "document"}), ("fs.delete", {"path": PATH}))
    ok(w.asked == ["Delete old report.docx in files?"] and r["ok"] and r["lines"] == ["I found old report.docx.", "Old report.docx is in the Recycle Bin."], f"delete asks with the real name: {w.asked} {r['lines']}")
    w = World(box, answer=False)
    r = w.run(("fs.pick", {"query": "a"}), ("fs.delete", {"path": PATH}), ("app.open", {"name": "Edge"}, {"run_if_failed": ["s2"]}), ("ui.type", {"text": "x"}, {"depends_on": ["s3"]}))
    ok(r["how"] == ["succeeded", "denied", "not_needed", "upstream"] and (w.p.box / "a.txt").exists(), f"No: nothing after it that needs it: {r['how']}")
    w = World(box, answer=lambda q: time.sleep(1) or True, wait=0.2)
    r = w.run(("power.set", {"to": "restart"}))
    ok(r["how"] == ["denied"] and r["lines"] == ["I got no answer, so I did not restart this PC."] and not w.p.said, f"no answer: {r['lines']}")
    w = World(box)
    r = w.run(("file.open", {"path": "D:\\not here\\x.txt"}), ("app.open", {"name": "Word"}, {"run_if_failed": ["s1"]}))
    ok(r["how"] == ["failed", "succeeded"] and r["ok"], f"a file that is not there is no refusal, the backup runs: {r['how']}")
    names = iter(["Next", "Send"])
    w = World(box, answer=True)
    w.instead("ui.click", find=lambda target: {"real": {"name": next(names)}})
    r = w.run(("ui.click", {"target": "Send"}))
    ok(r["how"] == ["refused"] and len(w.asked) == 1 and not w.p.said, f"another button after the question: {r['how']}")
    # ---- the focus moved directly before the key: the tool presses nothing and the engine asks again ----
    for moves, answers, want, questions in ((1, [True, True], "succeeded", 1), (1, [False], "denied", 1), (2, [True, False], "denied", 2), (3, [True] * 9, "succeeded", 3), (99, [True] * 9, "failed", 3)):
        calls, pressed, left = [], [], iter(answers)

        def press(keys, real=None):
            calls.append(1)
            if len(calls) <= moves:
                raise AskAgain(f"Moved {len(calls)}. Press enter?")
            pressed.append(keys)
        w = World(box, answer=lambda q: next(left))
        w.instead("ui.press", fn=press, find=lambda keys: {"real": {}})
        r = w.run(("ui.press", {"keys": "enter"}))
        ok(r["how"] == [want] and w.asked == [f"Moved {i + 1}. Press enter?" for i in range(questions)] and len(pressed) == (want == "succeeded"), f"moved {moves} times, answers {answers[:3]}: {r['how']} {w.asked} pressed {pressed}")
    w = World(box)
    r = w.run(("ui.press", {"keys": "enter"}), ask_steps=["s1"])
    ok(w.asked == ["Press enter in Untitled - Notepad?"], f"the translator wants a question: it is never lost: {w.asked}")
    w = World(box)
    w.run(("ui.type", {"text": "hello"}))
    w.run(("ui.press", {"keys": "enter"}))
    ok(len(w.asked) == 1 and "hello" in w.asked[0], "press enter as the next command asks")
    try:
        World(box).run(("t.x", {}))
        ran = True
    except PlanError:
        ran = False
    ok(not ran, "a tool that is not in tools.json never runs")
    e = Engine(box / "real", lambda q: True, tools={})
    try:
        e.run(plan(("volume.set", {"level": 5})))
        ok(False, "a tool that is not written yet runs")
    except PlanError as x:
        ok(x.say == safety.SAY["tool"], "a tool that is not written yet")

    # ---- backup ----
    def fail(**a):
        raise ToolError("Word is not installed.")
    w = World(box)
    w.instead("file.open", fn=fail)
    r = w.run(("fs.pick", {"query": "a"}), ("file.open", {"path": PATH}), ("fs.pick", {"query": "b"}, {"run_if_failed": ["s1", "s2"]}), ("file.reveal", {"path": "{{steps.s3.output.path}}"}, {"run_if_failed": ["s1", "s2"]}), ("music.play", {}, {"depends_on": ["s4"]}))
    ok(r["how"] == ["succeeded", "failed", "succeeded", "succeeded", "succeeded"] and r["ok"] and r["lines"][1] == "Word is not installed.", f"backup with two steps: {r['how']}")
    w = World(box)
    ok(w.run(("music.play", {}), ("music.pause", {}, {"run_if_failed": ["s1"]}))["how"] == ["succeeded", "not_needed"] and w.p.playing, "the backup is not needed")

    # ---- too slow, never repeated ----
    calls = []

    def slow(**a):
        calls.append(1)
        time.sleep(0.5)
    w = World(box)
    w.instead("app.open", fn=slow, limit=0.1)
    r = w.run(("app.open", {"name": "Word"}), ("app.open", {"name": "Edge"}, {"run_if_failed": ["s1"]}), ("music.play", {}))
    ok(r["how"] == ["maybe_done", "maybe_done", "cancelled"] and len(calls) == 1 and "too long" in r["lines"][0], f"a slow changing step: {r['how']}, called {len(calls)} times")
    for tool, args, want in (("app.close", {"name": "Word"}, 1), ("clock.get", {}, 2), ("notify", {"text": "x"}, 1)):
        calls.clear()

        def crash(**a):
            calls.append(1)
            raise OSError("x")
        w = World(box)
        w.instead(tool, fn=crash)
        r = w.run((tool, args), ("music.play", {}, {"run_if_failed": ["s1"]}))
        change = TOOLS[tool]["level"] != "safe"             # it broke in the middle: maybe it is done, so no backup
        ok(r["how"] == (["maybe_done", "maybe_done"] if change else ["failed", "succeeded"]) and len(calls) == want and r["lines"][0].startswith("I don't know if I could " if change else "I could not "), f"{tool} after an error: {r['how']}, called {len(calls)} times")

    # ---- the user chooses, and "maybe done" with a sentence ----
    for answer, want in ((1, "b.txt"), (True, None), (5, None), (None, None), (-1, None)):
        w = World(box, answer=answer)
        two = [{"path": str(w.p._file(x)), "name": x} for x in ("a.txt", "b.txt")]
        w.instead("fs.pick", fn=lambda **a: {"choose": two})
        r = w.run(("fs.pick", {"query": "x"}), ("file.open", {"path": PATH}))
        ok((r["steps"]["s1"].get("output") or {}).get("name") == want and r["how"] == (["succeeded", "succeeded"] if want else ["failed", "upstream"]) and (want or r["lines"][0] == "You did not choose a file."), f"several files, answer {answer!r}: {r['lines']}")
    w = World(box)

    def still(**a):
        raise MaybeDone("Word is still open. Maybe it asks you to save.")
    w.instead("app.close", fn=still)
    r = w.run(("app.close", {"name": "Word"}), ("music.play", {}, {"run_if_failed": ["s1"]}))
    ok(r["how"] == ["maybe_done", "maybe_done"] and r["lines"][0] == "Word is still open. Maybe it asks you to save.", f"still open: {r['lines']}")
    w = World(box)
    w.run(("fs.pick", {"query": "a"}), ("fs.delete", {"path": PATH}))
    del w.p.tools["bin.restore"]
    ok(w.r.undo()["lines"] == ["I can't undo this: delete a.txt."], "Undo with a tool that is not written yet")

    # ---- the look after a step ----
    w = World(box)
    w.instead("volume.set", fn=lambda level: {})
    r = w.run(("volume.set", {"level": 10}), ("music.play", {}, {"run_if_failed": ["s1"]}))
    ok(r["how"] == ["maybe_done", "maybe_done"] and r["lines"][0] == "I tried to set the volume to 10, but I can't see that it worked.", f"the volume did not change: {r['lines']}")
    w = World(box)
    ok(w.run(("volume.set", {"level": 10}))["steps"]["s1"].get("seen") is True, "the volume really changed")
    missing = [t for t, x in w.p.tools.items() if TOOLS[t]["level"] != "safe" and (TOOLS[t]["check"] != "none") != bool(x["seen"])]
    ok(not missing, f"tools.json says that they can check, the pretend tool can't, or the other way round: {missing}")

    # ---- Stop ----
    w = World(box)
    w.instead("app.open", fn=lambda **a: w.r.stop() or w.p.apps.add("word"))
    r = w.run(("music.play", {}), ("app.open", {"name": "Word"}), ("volume.set", {"level": 3}), ("music.pause", {}))
    ok(r["how"] == ["succeeded", "succeeded", "cancelled", "cancelled"], f"Stop: {r['how']}")
    ok(r["lines"][2:] == ["I stopped here, so I did not set the volume to 3.", "I did not pause the music."] and w.p.volume == 50, f"Stop: {r['lines']}")
    ok(w.run(("music.pause", {}))["ok"], "the next command works after Stop")
    w = World(box, answer=lambda q: w.r.stop() or time.sleep(3) or True)
    start = time.time()
    r = w.run(("power.set", {"to": "sleep"}))
    ok(r["how"] == ["cancelled"] and time.time() - start < 1 and not w.p.said, f"Stop while a question is open: {r['how']}")

    # ---- power cut ----
    class Cut(BaseException):
        pass
    for answer, volume in ((True, 20), (False, 50)):
        w = World(box, answer=answer)
        old_note = w.e._note

        def cut(rec, s, sure=False, **news):
            old_note(rec, s, sure, **news)
            if s["id"] == "s2" and news["status"] == "running":
                raise Cut                                   # saved, then the power is gone
        w.e._note = cut
        try:
            w.run(("music.play", {}), ("volume.change", {"by": -30}), ("brightness.set", {"level": 5}))
        except Cut:
            pass
        saved = [private.read(f) for f in (w.home / "engine" / "runs").glob("*.json")]
        ok(len(saved) == 1 and saved[0]["steps"]["s2"]["status"] == "running" and w.p.volume == 50, "saved before the step")
        w2 = World(box, answer=lambda q: True if "Should I go on?" in q["question"] else answer, home=w.home)
        out = w2.r.start()
        ok(len(w2.asked) == 2 and w2.asked[0] == "I was stopped before this was done: turn the volume down by 30, set the brightness to 5. Should I go on?" and "maybe it is done already" in w2.asked[1], f"after a power cut: {w2.asked}")
        ok(w2.p.volume == volume and not w2.p.playing and not w2.e.unfinished() and w2.p.brightness == 5, f"after a power cut, answer {answer}: volume {w2.p.volume}, brightness {w2.p.brightness}, {out[0]['lines']}")
    rec = {"id": "x1", "status": "running", "steps": {"s1": {"status": "running"}}, "plan": plan(("fs.delete", {"path": str(w.p._file("b.txt"))}))}
    save(w2.home / "engine" / "runs" / "x1.json", rec)
    w3 = World(box, home=w2.home)
    w3.r.start()
    ok(w3.asked[1:] == [SAY["again_short"] + "Delete b.txt in files?"], f"delete after a power cut asks with the real name: {w3.asked}")
    w4 = World(box)                                          # 40 older runs that changed nothing any more, then two new ones
    w4.run(("volume.set", {"level": 30}))
    first = w4.e.last()
    for i in range(40):
        f = w4.home / "engine" / "runs" / f"old{i}.json"
        save(f, {**first, "id": f"old{i}", "number": first["number"] - 10 ** 10 * (i + 1)})
        os.utime(f, ns=(first["number"] - 10 ** 10 * (i + 1),) * 2)
    w4.run(("volume.set", {"level": 40}))
    time.sleep(0.15), w4.e.last()                            # a file younger than 0.1 s is read again on purpose
    opened, real = [], private.read
    private.read = lambda p: opened.append(Path(p).name) or real(p)
    try:
        newest = w4.e.last()
    finally:
        private.read = real
    ok(newest["plan"]["steps"][0]["args"] == {"level": 40} and len(opened) == 1, f"the last run is found without reading the old files: {opened}")
    w4.r.undo()
    ok(w4.p.volume == 30 and w4.e.last()["id"] == first["id"], "the next Undo finds the run before, also after the file of the newer one was written again")
    w4.r.undo()
    ok(w4.e.last()["id"] == "old0", "then the older ones, newest first")
    # ---- the small list of runs, and cleaning ----
    w5, day, opened = World(box), 86400 * 10 ** 9, []
    w5.run(("volume.set", {"level": 30}))
    r, folder = w5.e.last(), w5.home / "engine" / "runs"
    for i in range(1000):
        (folder / f"n{i}.json").write_text(json.dumps({**r, "id": f"n{i}", "number": r["number"] - day * (i % 60 + 1)}), encoding="utf-8")
    w5.e.last()                                              # reads the new files once
    time.sleep(0.15), w5.e.last()
    private.read = lambda p: opened.append(Path(p).name) or real(p)
    try:
        again = Engine(w5.home / "engine", lambda q: True, tools=w5.p.tools)
        start = time.perf_counter()
        ok(again.unfinished() == [] and again.last()["id"] == r["id"] and len(opened) == 1, f"a new start with 1000 old runs opens only one run: {len(opened)}")
        print(f"   start with 1000 old runs: {(time.perf_counter() - start) * 1000:.0f} ms")
        (folder / "n5.json").write_text(json.dumps({**r, "id": "n5", "status": "running"}), encoding="utf-8")
        ok([x["id"] for x in Engine(w5.home / "engine", lambda q: True, tools=w5.p.tools).unfinished()] == ["n5"], "a file that is newer than the list is read again")
        (w5.home / "engine" / "runs.json").write_text("{broken")
        ok(Engine(w5.home / "engine", lambda q: True, tools=w5.p.tools).last()["id"] == r["id"], "a broken list is made again from the files")
    finally:
        private.read = real
    left = {f.stem for f in folder.glob("*.json")}
    gone, _ = w5.e.clean()
    ok(gone == sum(i % 60 + 1 >= 30 and i != 5 for i in range(1000)) and (folder / "n5.json").exists() and len(left) - gone == len(list(folder.glob("*.json"))), f"finished runs older than 30 days are deleted, others not: {gone}")
    w6 = World(box)
    w6.run(("music.play", {}), schedule={"at": "2026-12-28T18:00:00+05:30"})
    item = w6.e.later.all()[0]
    save(w6.home / "engine" / "later" / f"{item['id']}.json", {**item, "status": "done", "runs": 1, "last": "started", "next_run": None})
    save(w6.home / "engine" / "runs" / f"{item['id']}-1.json", {"id": f"{item['id']}-1", "status": "stopped", "number": 1, "plan": item["plan"], "steps": {}})
    w6.r.start()
    ok(not w6.asked and not list((w6.home / "engine" / "runs").glob("*.json")), "the run of a later plan was stopped and is old: deleted")
    World(box, home=w6.home).r.start()
    ok(not w6.asked and w6.e.later.all()[0]["last"] == "stopped", f"and it does not come back as a missed plan: {w6.e.later.all()[0]['last']}")
    (w3.home / "engine" / "runs" / "broken.json").write_text("{")
    (w3.home / "engine" / "later" / "broken.json").write_text("")
    ok(w3.e.unfinished() == [] and w3.r.start() == [{"kind": "error", "say": SAY["unreadable"]}] and w3.r.tick() == [], "damaged files stop nothing")

    # ---- Undo ----
    w = World(box)
    w.run(("volume.set", {"level": 10}), ("volume.change", {"by": 25}), ("setting.set", {"name": "dark_mode", "on": True}))
    w.p.said.clear()
    r = w.r.undo()
    ok(w.p.said == ["Pretend: I would turn dark mode OFF.", "Pretend: I would set the volume to 10.", "Pretend: I would set the volume to 50."], f"Undo of three steps, last one first: {w.p.said}")
    ok(w.p.volume == 50 and not w.p.settings["dark_mode"] and w.r.undo()["say"] == SAY["nothing_to_undo"], "Undo works once")
    w = World(box)
    w.run(("fs.create_folder", {"name": "Trip", "folder": "usb"}))
    trip = w.p.box / "usb" / "Trip"
    ok(trip.is_dir(), "the folder is there")
    (trip / "a.txt").write_text("x")
    r = w.r.undo()
    ok(trip.is_dir() and not w.asked and r["lines"] == [SAY["not_empty"]], f"Undo of a folder that is not empty: {r['lines']} {w.asked}")
    w.run(("fs.create_folder", {"name": "Trip2", "folder": "usb"}))
    w.answer = False
    w.r.undo()
    ok(len(w.asked) == 1 and (w.p.box / "usb" / "Trip2").is_dir(), "Undo into the Recycle Bin asks, No keeps the folder")
    w.answer = True
    w.r.undo()
    ok(len(w.asked) == 2 and not (w.p.box / "usb" / "Trip2").exists(), f"after a No, Undo can be asked again: {w.asked}")
    w = World(box, answer=lambda q: (w.p.box / "usb" / "Trip" / "new.txt").write_text("x") and True)
    w.run(("fs.create_folder", {"name": "Trip", "folder": "usb"}))
    r = w.r.undo()
    ok((w.p.box / "usb" / "Trip").is_dir() and len(w.asked) == 1, f"a file comes into the folder while the question is open: {r['lines']}")
    w = World(box)
    w.run(("fs.pick", {"query": "a"}), ("fs.copy", {"path": PATH, "folder": "usb"}))
    (w.p.box / "usb" / "a.txt").write_text("the user worked on it")
    ok(w.r.undo()["lines"] == [SAY["changed_since"]] and (w.p.box / "usb" / "a.txt").exists(), "Undo of a copy that was changed")
    w = World(box)
    w.run(("fs.pick", {"query": "a"}), ("fs.delete", {"path": PATH}))
    r = w.r.undo()
    ok((w.p.box / "a.txt").exists() and r["lines"] == ["A.txt is back from the Recycle Bin."], f"Undo of delete: {r['lines']}")
    w = World(box)
    w.run(("fs.pick", {"query": "a"}), ("fs.move", {"path": PATH, "folder": "usb"}))
    w.run(("fs.pick", {"query": "b"}), ("fs.rename", {"path": PATH, "name": "c"}))
    w.r.undo()
    ok((w.p.box / "b.txt").exists() and not (w.p.box / "c.txt").exists() and (w.p.box / "usb" / "a.txt").exists(), "Undo: only the last command")
    w.r.undo()
    ok((w.p.box / "a.txt").exists(), "Undo again: the command before")
    w = World(box)
    w.run(("reminder.set", {"text": "tea", "when": {"at": "2026-12-28T12:00:00+05:30"}}), ("screen.lock", {}))
    r = w.r.undo()
    ok(not w.p.kept and r["lines"] == ['I took this back: set the reminder "[typed text, 3 letters]".', "I can't undo this: lock the screen."], f"Undo inside of the engine, and a step without Undo: {r['lines']}")

    # ---- later ----
    at, daily = {"at": "2026-12-28T18:00:00+05:30"}, {"repeat": "daily", "time": "18:00", "timezone": ZONE}
    delete = (("fs.pick", {"query": "old"}), ("fs.delete", {"path": PATH}))
    w = World(box)
    r = w.run(*delete, schedule=at)
    ok(r["scheduled"] and w.asked == ["For Monday 28 December, 18:00: Delete old.txt in files?"] and (w.p.box / "old.txt").exists(), f"a later plan asks now, with the real name: {w.asked}")
    w.now, w.answer = START + timedelta(hours=8, minutes=1), False
    r = w.r.tick()
    ok(len(w.asked) == 1 and r[0]["kind"] == "done" and not (w.p.box / "old.txt").exists() and w.r.tick() == [], f"it runs once, without a second question: {r[0]['lines']}")
    w = World(box)
    w.run(*delete, schedule=at)
    (w.p.box / "old.txt").write_text("the user worked on it")
    w.now, w.answer = START + timedelta(hours=8), False
    w.r.tick()
    ok(len(w.asked) == 2 and (w.p.box / "old.txt").exists(), "the file has changed since the Yes: it asks again")
    w = World(box, answer=False)
    r = w.run(*delete, schedule=at)
    ok(not r["scheduled"] and r["say"] == safety.SAY["denied"] and not w.e.later.all(), "No: the later plan is not kept")
    w = World(box)
    w.instead("fs.pick", fn=lambda **a: {"path": "C:\\Windows\\win.ini", "name": "win.ini"})
    r = w.run(*delete, schedule=at)
    ok(not r["scheduled"] and r["say"] == safety.SAY["system"] and not w.asked, "a forbidden later plan is refused now")
    w = World(box)
    r = w.run(("device.battery", {}), ("fs.pick", {"query": "old"}, {"when": {"left": S1 + "level}}", "op": "<", "right": 20}}), ("fs.delete", {"path": "{{steps.s2.output.path}}"}), schedule=at)
    w.now += timedelta(hours=8)
    w.r.tick()
    ok(len(w.asked) == 1 and (w.p.box / "old.txt").exists(), "a later plan with a condition: the condition counts later, not now")
    w = World(box)
    r = w.run(*delete, schedule=daily)
    ok(r["scheduled"] and r["each_time"] and not w.asked, "a repeated delete is not asked now")
    for day in range(3):
        w.now = START + timedelta(days=day, hours=8)
        w.r.tick()
        ok(len(w.asked) == day + 1 and w.asked[-1] == "Delete old.txt in files?", f"a repeated delete asks every time, day {day + 1}: {w.asked}")
    w = World(box)
    w.run(("setting.set", {"name": "bluetooth", "on": False}), schedule=daily)
    ok(w.asked == ["For every day at 18:00: Turn Bluetooth OFF? Then Bluetooth mice, keyboards and headphones stop."], f"a repeated switch asks once, now: {w.asked}")
    w.now += timedelta(hours=8)
    w.r.tick()
    ok(len(w.asked) == 1 and not w.p.settings["bluetooth"], "and then it runs")
    for minutes, answer, asks, plays in ((15, True, 0, True), (16, True, 1, True), (16, False, 1, False)):
        w = World(box, answer=answer)
        w.run(("music.play", {}), schedule=at)
        w.now = START + timedelta(hours=8, minutes=minutes)
        w.r.tick()
        ok(len(w.asked) == asks and w.p.playing == plays and w.r.tick() == [], f"{minutes} minutes late, answer {answer}: {w.asked}")
    ok(w.asked == ["I missed this at 18:00. Run it now? It was: play the music."], f"the question for a missed plan: {w.asked}")
    w = World(box)
    w.run(("ui.press", {"keys": "delete"}), schedule=at)
    w.now += timedelta(days=1)
    w.r.tick()
    ok(len(w.asked) == 3, f"a missed plan with a step that asks: the old Yes does not count: {w.asked}")
    w = World(box)
    w.run(("music.play", {}), schedule=at)
    item = w.e.later.all()[0]
    save(w.home / "engine" / "later" / f"{item['id']}.json", {**item, "status": "done", "runs": 1, "last": "started", "next_run": None})
    w.r.start()
    ok(len(w.asked) == 1 and w.p.playing, "the power went just when a later plan started: it counts as missed")
    # ---- the chain with a made-up model ----
    w = World(box, model=Script(says(ready(("fs.pick", {"query": "report"}), ("fs.delete", {"path": PATH})), 0.9, True)))
    r = w.r.command("delete the report")
    ok(r["kind"] == "done" and w.asked == ["Delete report.txt in files?"] and r["say"] == "I found report.txt. Report.txt is in the Recycle Bin.", f"command to report: {r}")
    w = World(box, model=Script(says(ready(("volume.set", {"level": 5}))), says({"status": "none", "reason": "not_a_command"}), says({"status": "ask", "question": "Which app?"}), says(ready(("app.open", {"name": "Word"})))))
    ok(w.r.command("volume 5")["say"] == "The volume is now 5." and w.r.command("hi")["say"] == "Nothing to do." and w.r.reply("x")["kind"] == "nothing" and w.r.command(" ")["kind"] == "nothing", "command, nothing, no open question")
    ok(w.r.command("open it")["kind"] == "question" and w.r.reply("Word")["say"] == "Word is open.", "a question of the model")
    w = World(box, model=Script(says(ready(("volume.set", {"level": 5})))))
    w.e._work = lambda rec: (_ for _ in ()).throw(OSError("disk full"))
    ok(w.r.command("volume 5")["say"] == SAY["save"], "the disk is full")
    every = {t: x for t, x in TOOLS.items()}
    ok(set(World(box).p.tools) == set(every), "all 50 pretend tools")
    ok(all(("check" in t) == (t["level"] != "safe") and t["do"] and t["done"] for t in TOOLS.values()), "every tool has its texts and says if it can check")


def typed_words(box):
    """No typed word is ever saved. And finished later plans go after 30 days"""
    from private import hide_files
    soon = (datetime.now().astimezone() + timedelta(days=2)).isoformat(timespec="seconds")
    secret = "blue zebra 77"

    def everything(w):
        """All files, and what is in the locked ones"""
        out = []
        for f in w.home.rglob("*"):
            if f.is_file():
                out.append(f.read_text(encoding="utf-8", errors="replace"))
                if f.suffix == ".jsonl":
                    out += [json.dumps(x, ensure_ascii=False) for x in private.lines(f)]
                elif '"locked"' in out[-1]:
                    out.append(json.dumps(private.read(f), ensure_ascii=False))
        return "".join(out)
    for tool in ("ui.type", "note.add", "reminder.set", "notify"):
        w = World(box)
        more = {"schedule": {"at": soon}} if tool == "note.add" else {}
        r = w.run((tool, {"text": secret, **({"when": {"at": soon}} if "when" in TOOLS[tool]["inputs"] else {})}), **more)
        text = everything(w)
        if more:
            ok("zebra" not in "".join(f.read_text(encoding="utf-8", errors="replace") for f in w.home.rglob("*") if f.is_file()) and w.e.later.all()[0]["plan"]["steps"][0]["args"]["text"] == secret, "an active later plan keeps its words, but only as a locked text")
            item = w.e.later.all()[0]
            w.e.later._save({**item, "status": "done", "last": "succeeded", "next_run": None})
            text = everything(w)
        ok(r.get("ok", True) and "zebra" not in text and "[typed text, 13 letters]" in text, f"{tool}: no typed word in any file")
        ok(tool != "ui.type" or any(secret in x for x in r["lines"]), f"{tool}: the report on the screen shows it: {r.get('lines')}")
    w = World(box)
    w.run(("notify", {"text": "the battery is low"}))
    ok("the battery is low" in everything(w), "a fixed text of the engine may be saved")
    w = World(box)
    r = w.run(("ui.type", {"text": "hello"}))
    f = next((w.home / "engine" / "runs").glob("*.json"))
    old = private.read(f)
    old["plan"]["steps"][0]["args"] = {"text": secret}
    old["steps"]["s1"].update(args={"text": secret}, say=f'I typed "{secret}".')
    save(f, old)
    line = {"command": f"type {secret}", "model": [{"json": {"status": "ready", "steps": old["plan"]["steps"]}}], "questions": [], "result": f'I typed "{secret}".'}
    (w.home / "engine" / "commands.jsonl").write_text(json.dumps(line) + "\n" + json.dumps({"command": "open notepad", "model": [], "questions": []}) + "\n", encoding="utf-8")
    ok("open notepad" in (w.home / "engine/commands.jsonl").read_text(encoding="utf-8"), "an old file can be read by everybody")
    hide_files(w.home / "engine")
    raw = [x.read_text(encoding="utf-8") for x in (f, w.home / "engine/commands.jsonl")]
    ok(all("locked" in x for x in raw) and not any(x in "".join(raw) for x in ("open notepad", "ui.type", "typed text", "plan")), "run files and saved commands are locked: nothing of them can be read in the file")
    ok("zebra" not in everything(w) and "open notepad" in everything(w), "old files lose the typed words, the rest stays")
    w = World(box)
    w.run(("music.play", {}), schedule={"at": soon})
    first = w.e.later.all()[0]
    for i, status in enumerate(("done", "missed", "cancelled", "active")):
        for days in (5, 40):
            x = w.home / "engine" / "later" / f"p{i}{days}.json"
            save(x, {**first, "id": x.stem, "status": status, "last": None, **({} if status == "active" else {"next_run": None})})
            os.utime(x, (time.time() - days * 86400,) * 2)
    w.e.clean()
    left = {f.stem for f in (w.home / "engine" / "later").glob("p*.json")}
    ok(left == {"p05", "p15", "p25", "p35", "p340"}, f"finished later plans older than 30 days are deleted, active ones never: {sorted(left)}")


def arriving():
    """ui.type_text with a pretend app: what does it say, and what is really there? No real key is sent"""
    real = ui._letter, ui._Reader, ui.press_keys, ui._sheet
    text = "hello big world, how are you?"

    class App:
        """way: what goes wrong. there: its text"""

        def __init__(self, way, old=""):
            self.way, self.there, self.n, self.sent, self.late, self.hwnd = way, old, 0, 0, [], 0

        def letter(self, c):
            self.sent += 1
            self.n += 1
            if self.way == "loses one" and self.n == 7 or self.way == "loses all" and self.n >= 7 or self.way in ("loses the first", "hidden, loses") and self.n == 1:
                return True
            if self.way == "late" and self.n == 7:
                self.late = [(time.monotonic() + 0.4, c)]
                return True
            self.there += "o" if self.way == "repeats" and self.n >= 7 else c
            return True

        def __call__(self, hwnd):
            return self

        __enter__ = lambda self: self
        __exit__ = lambda self, *_: None
        settle = lambda self: True

        def read(self, n):
            while self.late and self.late[0][0] < time.monotonic():
                self.there += self.late.pop(0)[1]
            return {"hidden": None, "hidden, loses": None, "starting": "" if self.n == 0 else "Folder of the project, file.txt, Text Editor", "same": ("Folder of the project, file.txt, Text Editor " * 9)[-n:]}.get(self.way, self.there[-n:])
    try:
        for way, old, says, exact in (("good", "", "right", True), ("good", "Old text. " * 9, "right", True), ("loses one", "", "right", True), ("late", "", "right", True), ("loses all", "", "shows hello ", False), ("loses the first", "", "shows ello big", False),
                                      ("repeats", "Old text. " * 9, "shows hello o", False), ("hidden", "", "unknown", True), ("same", "", "unknown", True), ("starting", "", "unknown", True), ("hidden, loses", "", "unknown", False)):
            app = App(way, old)
            ui._letter, ui._Reader, ui._sheet = app.letter, app, lambda hwnd: None
            n, how = ui.type_text(text, lambda: True, wait=0.6)
            ok(how.startswith(says) and (app.there == old + text) == exact, f"typing, an app that is {way!r}: {n}, {how!r}, really {app.there[len(old):]!r}")
            ok(way not in ("loses all", "repeats") or app.sent <= 9, f"{way}: no more letters into a text that is wrong: {app.sent}")
        app, seen = App("good"), []
        ui._letter, ui._Reader = app.letter, app
        n, how = ui.type_text(text, lambda: seen.append(1) or app.sent < 5)
        ok((n, how, app.there) == (5, "unknown", "hello"), f"another window comes: no letter after it: {n} {how} {app.there!r}")
    finally:
        ui._letter, ui._Reader, ui.press_keys, ui._sheet = real


def typing_report(box):
    """The two sentences, and the plan stops"""
    w = World(box)
    w.instead("ui.type", fn=lambda **a: {"unchecked": True})
    r = w.run(("ui.type", {"text": "zebra"}), ("music.play", {}))
    ok(r["ok"] and r["lines"][0] == "I typed it, but I can't check it in this app.", f"can't be read back: {r['lines']}")
    w = World(box)

    def wrong(**a):
        raise MaybeDone(TOOLS["ui.type"]["errors"]["differs"].replace("{text}", 'zebra "ooo'))
    w.instead("ui.type", fn=wrong)
    r = w.run(("ui.type", {"text": "zebra crossing"}), ("ui.press", {"keys": "enter"}), ("music.play", {}))
    ok(r["how"] == ["maybe_done", "cancelled", "cancelled"] and r["lines"][0] == 'The text did not arrive correctly. It shows: "zebra "ooo"' and not any("I typed" in x for x in r["lines"]), f"it differs: the plan stops: {r['how']} {r['lines']}")
    texts = "".join(json.dumps(private.read(f), ensure_ascii=False) for f in (w.home / "engine" / "runs").glob("*.json"))
    ok(texts and "zebra" not in texts and "did not arrive correctly" in texts, "what the app shows is in no file")


def same_time(box):
    """Two commands within one step of the clock: Undo takes the newer one"""
    keep = engine.clock.time_ns
    try:
        now = keep()
        engine.clock.time_ns = lambda: now
        for _ in range(20):
            w = World(box)
            w.p.volume = 30
            w.run(("volume.set", {"level": 80})), w.run(("volume.set", {"level": 50}))
            w.r.undo()
            ok(w.p.volume == 80, f"two runs at the same time: Undo gives {w.p.volume}, not 80")
            w.r.undo()
            ok(w.p.volume == 30, f"then the older one: {w.p.volume}, not 30")
    finally:
        engine.clock.time_ns = keep


def quick_saves(box):
    """Two saves so quick that Windows gives both the same file time: the list must still know that the run is finished"""
    home, wrong, same = Path(tempfile.mkdtemp(dir=box)), 0, 0
    for i in range(60):
        e = Engine(home / str(i), lambda q: True, tools={})
        rec, f = {"id": "r", "status": "running", "steps": {}, "plan": {"steps": []}, "number": 1}, home / str(i) / "runs/r.json"
        save(f, rec)
        before = f.stat()
        e._list()
        save(f, {**rec, "status": "done"})
        os.utime(f, ns=(before.st_atime_ns, before.st_mtime_ns))
        wrong += bool(e.unfinished()) or bool(Engine(home / str(i), lambda q: True, tools={}).unfinished())
    ok(not wrong, f"two saves with the same file time: the list was wrong {wrong} times of 60")


def all_tools(box):
    """Each of the 50 pretend tools once through the engine, and its Undo"""
    say = {"text": "hello", "path": None, "whole number": 5, "true or false": True, "keys": "ctrl s", "list": None}
    for name, t in TOOLS.items():
        w, args, first = World(box), {}, []
        for a, spec in t["inputs"].items():
            if spec["needed"] or t.get("needs_one_input") and not args:
                kind = spec.get("in_the_plan", spec["type"])
                args[a] = {"at": "2026-12-29T10:00:00+05:30"} if kind == "schedule" else "Documents" if a == "folder" else spec["values"][0] if spec["type"] == "choice" else say[kind] or PATH
        if PATH in args.values():
            first = [("fs.pick", {"query": "a"})]
            if t["inputs"][next(a for a in args if args[a] == PATH)]["type"] == "list":
                first, args = [("fs.search", {"query": "a"})], {"items": S1 + "items}}"}
        if name == "respond":
            first, args = [("clock.get", {})], {"answer": S1 + "text}}"}
        try:
            r = w.run(*first, (name, args))
            ok(r["ok"] and set(t["outputs"]) <= set(list(r["steps"].values())[-1]["output"]) and w.p.said, f"{name}: {r['how']} {r['lines']}")
            ok((t["undo"] == "none") or w.r.undo()["kind"] == "done", f"{name}: Undo")
        except Exception as e:
            ok(False, f"{name}: {type(e).__name__} {e}")


def the_200(box):
    from viper_nlu import CommandModel
    model, c, first, sec, errors, alone, statuses = CommandModel(), collections.Counter(), collections.Counter(), collections.Counter(), [], [], collections.Counter()
    rows = [json.loads(x) for x in (HERE / "checks/check_200.jsonl").read_text(encoding="utf-8").splitlines()]
    steps_done, out = 0, []
    for row in rows:
        text, *rest = row["text"].split(" [ask] ")
        given, talk = [x.split(" [answer] ")[1] for x in rest], []
        w = World(box, model=model, wait=30)
        try:
            start, total, before = time.perf_counter(), 0.0, 0
            r = w.r.command(text)
            total += time.perf_counter() - start
            first["asked" if r["kind"] == "question" else "done" if r["kind"] == "later" else r["kind"]] += 1
            times = 0
            while r["kind"] == "question" and len(talk) < 8:
                if r["buttons"]:
                    answer = "yes"
                elif r["why"] == "time":
                    answer = ["morning", "9 am", "tomorrow at 8 pm"][times % 3] if "morning" in r["question"] else ["9 am", "10 minutes", "tomorrow at 8 pm"][times % 3]
                    times += 1
                elif given:
                    answer = given.pop(0)
                else:
                    break                                   # the model asks for a word that nobody gave: the chain ends with its question
                talk.append((r["question"], answer))
                start = time.perf_counter()
                r = w.r.reply(answer)
                total += time.perf_counter() - start
            if r["kind"] == "later":
                c["kept for later, then run"] += 1
                w.now = datetime.fromisoformat(r["next_run"])
                start = time.perf_counter()
                r = w.r.tick()[0]
                total += time.perf_counter() - start
            c[r["kind"]] += 1
            if "steps" in r:
                alone.append((1000 * (total - w.e.outside - w.r.model_time), text))
                steps_done += len(r["steps"])
                for x in r["steps"].values():
                    statuses[x.get("reason") or x["status"]] += 1
                    if x.get("error") and not x.get("say") and not x.get("reason"):
                        errors.append((text, x["error"]))
                if len(r["lines"]) != len(r["steps"]):
                    errors.append((text, "a step without a sentence"))
                c["with a question at a step"] += bool(w.asked)
                c["everything worked"] += r["ok"]
            out.append({"text": row["text"], "kind": r["kind"], "talk": talk, "asked": w.asked, "report": r.get("lines") or r.get("say") or r.get("question")})
        except Exception as e:
            errors.append((text, f"{type(e).__name__}: {e}"))
    (HERE / "checks/chain_200.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out), encoding="utf-8")
    ms = sorted(a for a, _ in alone)
    print(f"the first answer to {len(rows)} commands: {dict(first)}")
    print(f"at the end, after Yes and the saved answers: {dict(c)}")
    print(f"{steps_done} steps: {dict(statuses)}")
    print(f"the engine alone, {len(ms)} plans: middle {statistics.median(ms):.1f} ms, 95% below {ms[int(len(ms) * .95)]:.1f} ms, slowest {ms[-1]:.1f} ms ({max(alone)[1][:80]})")
    print(f"errors: {len(errors)}")
    for x in errors[:20]:
        print("   ERROR", x)
    return len(errors)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    box = Path(tempfile.mkdtemp(prefix="test_", dir=HERE))
    try:
        if "--200" in sys.argv:
            return the_200(box)
        tests(box)
        typed_words(box)
        typing_report(box)
        arriving()
        quick_saves(box)
        same_time(box)
        all_tools(box)
        return count.end()
    finally:
        time.sleep(0.6)                                     # the slow pretend tools finish first
        shutil.rmtree(box, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(bool(main()))
