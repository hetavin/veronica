"""python test_bugs.py      One test for each repaired bug of BUGS.md, with its number. Made-up tools and an own folder that is deleted at the end. Nothing real is opened, clicked or changed.
The bugs that need real windows of a Mac are in test_mac_apps.py and test_mac_window.py"""
import json, os, shutil, sys, tempfile, threading, time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import safety                                                # first: on a Mac it takes in mac_safety
import common, convert
from engine import Engine, ToolError, needed
from test_count import Count

MAC = sys.platform == "darwin"
if not MAC:
    import ui, win, windows_tools
    from windows_tools import Windows
count = Count("bugs")
ok = count.ok
BOX = Path(tempfile.mkdtemp(prefix="test_bugs_", dir=Path(__file__).resolve().parent))
START = datetime.fromisoformat("2026-12-30T22:50:00+05:30")
LEFT = {"process": "app.exe", "class": "x", "title": "Mail"}


def engine(answer=True, **fns):
    """An engine with these made-up tools. e.now[0] is its clock"""
    now, asked = [START], []
    e = Engine(tempfile.mkdtemp(dir=BOX), ask=lambda q: (asked.append(q["question"]), answer)[1], clock=lambda: now[0], tools={n.replace("_", "."): {**needed(n.replace("_", ".")), "limit": 5, **(f if isinstance(f, dict) else {"fn": f})} for n, f in fns.items()})
    e.now, e.asked = now, asked
    return e


def step(i, tool, **args):
    return {"id": f"s{i}", "tool": tool, "args": args, "on_failure": "continue"}


def plan(*steps, **more):
    return {"plan_version": "2", "goal": "test", "steps": list(steps), **more}


how = lambda r: [x.get("reason") or x["status"] for x in r["steps"].values()]
LATER = lambda minutes: {"at": (START + timedelta(minutes=minutes)).isoformat()}


def cancelled_later_plan():
    """H2: Cancel while another later plan runs"""
    did, e = [], None

    def slow(level):                                         # while this plan runs, the user presses Cancel in the warning, and the time of the second one comes
        e.now[0] = START + timedelta(minutes=12)
        for x in e.later.all():
            if x["plan"]["steps"][0]["tool"] == "power.set":
                e.later.skip(x["id"])
        return {}
    first = ""
    while first != "volume.set":                             # they run in the order of their random names: the slow one must be first
        e = engine(volume_set=slow, power_set=lambda to: did.append(to))
        e.run(plan(step(1, "volume.set", level=5), schedule=LATER(9)))
        e.run(plan(step(1, "power.set", to="restart"), schedule=LATER(9)))
        first = json.loads(sorted(e.later.dir.glob("*.json"))[0].read_text(encoding="utf-8"))["plan"]["steps"][0]["tool"]
    e.now[0] = START + timedelta(minutes=9)
    e.later.tick()
    e.later.tick()
    last = [x for x in e.later.all() if x["plan"]["steps"][0]["tool"] == "power.set"]
    ok(did == [] and [x["status"] for x in last] == ["cancelled"], f"H2: a cancelled restart does not start: {did} {[(x['status'], x['last']) for x in last]}")
    did.clear()
    e = engine(power_set=lambda to: did.append(to))
    e.run(plan(step(1, "power.set", to="restart"), schedule=LATER(1)))
    e.now[0] = START + timedelta(minutes=1)
    e.later.tick()
    ok(did == ["restart"], f"H2: one that was not cancelled still starts: {did}")


def early_yes():
    """H4: the Yes for a later plan is no Yes for a new question"""
    asked = []
    g = safety.Gate(lambda q: (asked.append(q), False)[1], 2, lambda: LEFT)
    s = {"id": "s2", "tool": "ui.click", "args": {"target": "send"}}
    _, worth = g.early(s, s["args"], None)
    real = {"hwnd": 1, "name": "Send", "id": "1"}
    ok(g.step(s, s["args"], real, None, worth)["do"] == "run" and not asked, "H4: exactly what was asked runs without a second question")
    r = g.step(s, s["args"], real, "The program did not open a window. Click in Mail?", worth)
    ok(r["do"] == "denied" and len(asked) == 1, f"H4: a new question is asked: {r} {asked}")


def words_of_buttons():
    """H1, H3"""
    def look(name, front=LEFT, **real):
        try:
            return safety.look({"id": "s1", "tool": "ui.click", "args": {}}, {"target": name}, {"name": name, **real}, front, None)[1]
        except safety.Refused as e:
            return e
    for name in ("Löschen", "Senden", "Supprimer", "Envoyer", "Eliminar", "Elimina", "Excluir", "Verwijderen", "Удалить", "हटाएं", "Move to Trash", "Move to Bin", "Empty", "Delete"):
        ok(isinstance(look(name), str), f"H1, H3: {name} asks: {look(name)}")
    for name in ("Papierkorb leeren", "Vider la corbeille", "Empty Trash", "Endgültig löschen"):
        ok(isinstance(look(name), safety.Refused), f"H3: {name} is refused: {look(name)}")
    for name in ("Bold", "Fett", "New", "Neu", "Café"):
        ok(look(name) is None, f"H3: {name} still does not ask: {look(name)}")
    ok(isinstance(look("Dzēst", foreign=True), str), "H3: another language of the computer asks")
    if MAC:
        finder = {**LEFT, "class": "com.apple.finder"}
        ok(isinstance(look("Empty", finder), safety.Refused) and isinstance(look("Entleeren", finder), safety.Refused), "H1: Empty in the Finder is refused")


def sleep_counts():
    """H7: the clock of questions goes on while the computer sleeps"""
    real, start = common.steady, time.monotonic()
    try:
        common.steady = lambda: real() + (100 if time.monotonic() - start > 0.3 else 0)          # after 0.3 seconds it wakes up again
        r = common.limited(lambda: time.sleep(4), 60)
    finally:
        common.steady = real
    ok(not r[2] and time.monotonic() - start < 3, f"H7: after a sleep the time is over: {r}")
    ok(common.limited(lambda: 7, 5) == (7, None, True), "H7: a quick answer still counts")
    if MAC:
        ok(abs(time.clock_gettime(time.CLOCK_MONOTONIC_RAW) - common.steady()) < 1, "H7: the clock of a Mac that goes on during sleep")


def undo_goes_on():
    """H11, M9"""
    back, busy = [], [True]

    def set_volume(level):
        back.append(level)
        return {"undo": {"tool": "volume.set", "args": {"level": 80}}}
    e = engine(volume_set=set_volume, app_open=lambda name: {"undo": {"tool": "app.close", "args": {"name": "Trine 2: Complete Story"}}}, app_close=lambda name: {})
    r = e.run(plan(step(1, "volume.set", level=20), step(2, "app.open", name="trine")))
    u = e.undo(r["run_id"])
    ok(how(u) == ["succeeded"] and back == [20, 80] and u["left"] == ["s2"], f"H11: a way back that is forbidden does not stop the others: {how(u)} {back} {u['left']}")
    ok(e.last() is None, "H11: the next Undo is not the same one again")

    def change(by):
        if by < 0 and busy[0]:
            raise ToolError("it is in use")
        return {"undo": {"tool": "volume.change", "args": {"by": -by}}} if by > 0 else {}
    e = engine(volume_change=change)
    r = e.run(plan(step(1, "volume.change", by=10)))
    ok(how(e.undo(r["run_id"])) == ["failed"] and (e.last() or {}).get("id", r["run_id"]) == r["run_id"] and e.last(), "M9: Undo that changed nothing can be asked again")
    busy[0] = False
    ok(how(e.undo(r["run_id"])) == ["succeeded"] and e.last() is None, "M9: the second try works")


def clock_change():
    """H12"""
    for zone, now, said, want in (("Europe/Berlin", "2027-03-27T12:00:00+01:00", "tomorrow at 7 am", "2027-03-28T07:00"), ("Europe/Berlin", "2027-03-27T12:00:00+01:00", "5 april at 8 pm", "2027-04-05T20:00"),
                                  ("America/New_York", "2026-10-31T12:00:00-04:00", "tomorrow at 7 am", "2026-11-01T07:00"), ("Asia/Kolkata", "2026-12-31T10:00:00+05:30", "tomorrow at 7 am", "2027-01-01T07:00")):
        r, _ = convert.schedule(said, datetime.fromisoformat(now), zone)
        ok(datetime.fromisoformat(r["at"]).astimezone(ZoneInfo(zone)).isoformat()[:16] == want, f"H12: {zone}, {said}: {r}")
    now = datetime.fromisoformat("2027-03-27T20:00:00+01:00")
    r, _ = convert.schedule("in 10 hours", now, "Europe/Berlin")
    ok(datetime.fromisoformat(r["at"]) - now == timedelta(hours=10), f"H12: 10 hours are 10 hours: {r}")


def stop_for_later_plan():
    """H10: a later plan that works can be stopped"""
    import types, core
    drawn, said = [], []
    p = plan(step(1, "volume.set", level=20))
    w = types.SimpleNamespace(quiet=True, _parts=lambda: drawn.append(1), say=lambda *a: said.append(a[0]), do=lambda plan, s, r: "Set the volume to 20")
    core.Core._on_event(w, {"status": "running", "plan": p, "step": "s1", "results": {}})
    ok(w.quiet is False and drawn == [1] and said, f"H10: the window shows Stop: quiet {w.quiet}, drawn {drawn}")
    core.Core._on_event(w, {"status": "running", "plan": p, "step": "s1", "results": {}})
    ok(drawn == [1], "H10: only once")


# ---- medium and low, both systems ----
def times_and_sums():
    """M2, M15, M16, L1 to L6"""
    import calc, past, places
    now, zone = datetime.fromisoformat("2026-12-30T10:00:00+05:30"), "Asia/Kolkata"
    at = lambda text, *answers: (lambda r: r[0] and (r[0].get("at") or r[0]) or r[1])(convert.schedule(text, now, zone, answers))
    ok(convert.seconds("eighty minutes") == (4800, None) and convert.seconds("seventy minutes") == (4200, None), "M2: seventy and eighty")
    ok(all(convert.seconds(x)[0] is None for x in ("eightyy minutes", "fiftyy minutes", "ninty minutes")), "M2: a number with a mistake is asked, never guessed")
    for t, want in (("5 thousand crore / 2", "25,000,000,000"), ("2 lakh crore + 1", "2,000,000,000,001"), ("5 thousand million + 0", "5,000,000,000"), ("one crore two lakh + 0", "10,200,000"), ("three hundred and fifty five plus 1", "356"),
                    ("100 divided by a third of 30", "10"), ("half of half of 40", "10"), ("100 / 10% of 50", "20"), ("half of 3 squared", "4.5"), ("200 + 10%", "220"), ("a third of (30+3)", "11")):
        ok(calc.calculate(t) == want, f"M15, L6: {t} = {calc.calculate(t)}")
    try:
        ok(False, f"M15: {calc.calculate('2 million thousand + 1')}")
    except calc.BadSum:
        ok(True, "")
    for t, want in (("Portland Maine", "America/New_York"), ("portland", "America/Los_Angeles"), ("el paso texas", "America/Denver"), ("paris texas", "America/Chicago"), ("boston massachusetts", "America/New_York"), ("sydney australia", "Australia/Sydney")):
        ok(places.look(t)[1] == want, f"M16: {t}: {places.look(t)}")
    ok(at("on 15/10") == convert.FULL and at("15/10 at 8 pm") == convert.FULL, f"L1: 15/10 is asked: {at('on 15/10')}")
    ok(at("this morning at 9") == convert.OVER and at("this evening at 8") == "2026-12-30T20:00:00+05:30", f"L2: {at('this morning at 9')} {at('this evening at 8')}")
    for t, days in (("9 am on mondays", ["mon"]), ("mondays and fridays at 9 am", ["mon", "fri"]), ("every monday at 9 am", ["mon"])):
        ok(isinstance(at(t), dict) and at(t)["days"] == days, f"L3: {t}: {at(t)}")
    ok(at("monday at 9 am") == "2027-01-04T09:00:00+05:30", f"L3: one monday is one monday: {at('monday at 9 am')}")
    for t, want in (("bigger than 1,500 MB", ("above", 1500 * 2 ** 20)), ("1 GB se zyada ka", ("above", 2 ** 30)), ("1 gb se kam", ("below", 2 ** 30)), ("bigger than 1,5 gb", None)):
        ok(past.size(t) == want, f"L4: {t}: {past.size(t)}")
    for answer, want in (("in the evening", "15:00"), ("morning", "03:00"), ("pm", "15:00"), ("7.30 pm", "19:30")):
        ok(str(at("tomorrow at 3", answer))[11:16] == want, f"L5: tomorrow at 3, {answer}: {at('tomorrow at 3', answer)}")
    ok(at("tomorrow at 7.30 pm") == "2026-12-31T19:30:00+05:30", "L5: a dot in the time")


def names_and_words():
    """M8, M10, L16: the old name comes back, and typed words are not saved"""
    import private
    from pretend import Pretend
    p = Pretend(BOX / "names")
    e = Engine(tempfile.mkdtemp(dir=BOX), ask=lambda q: True, tools=p.tools)
    f = p.box / "notes.log"
    f.write_text("x")
    made = p.fs_rename(str(f), "notes.txt")
    back = made["undo"]
    ok(back["args"]["name"] == "notes.log" and back["real"] == {"exact": True}, f"M8: Undo knows the exact name: {back}")
    p.fs_rename(**back["args"], real=back["real"])
    ok(f.exists() and not (p.box / "notes.log.txt").exists(), f"M8: {[x.name for x in p.box.iterdir()]}")
    p.fs_rename(str(f), "Notes.log")
    ok("Notes.log" in os.listdir(p.box), "L16: only another capital letter")
    q = 'Press enter in Mail? You just typed: "my secret 123"'
    out = private.hide_record({"command": "press enter", "questions": [{"question": q, "answer": "yes"}], "model": []})
    ok("secret" not in json.dumps(out) and "letters]" in json.dumps(out), f"M10: {out}")
    seen, real = [], {**needed("fs.rename")}
    e = engine(fs_rename={"fn": lambda path, name, real=None: seen.append(real) or {"undo": {"tool": "fs.rename", "args": {"path": path, "name": "a.log"}, "real": {"exact": True}}}})
    if MAC:
        safety.MAIN["Documents"].exists()
    r = e.run(plan(step(1, "fs.rename", path=str(safety.MAIN["Documents"] / "veronica test, not there.txt"), name="b")))
    ok(r["steps"]["s1"]["status"] in ("refused", "failed", "succeeded"), "M8: the engine")
    if r["steps"]["s1"]["status"] == "succeeded":
        e.undo(r["run_id"])
        ok(seen[-1] == {"exact": True}, f"M8: the engine gives it to the tool: {seen}")


def two_commands():
    """M3, M20, H10: a made-up window"""
    import core
    said, shown = [], []

    class W(core.Core):
        def __init__(self):
            self.broken, self.ready, self.busy, self.quiet, self.question, self.waiting, self.active, self.secret, self.ringing = False, False, True, True, None, None, False, [], []
            self.settings = type("S", (), {"get": lambda s, n: False})()

        def say(self, text, *a):
            said.append(text)

        def tell(self, text, *a):
            shown.append(text)

        def show(self):
            self.active = True
    w = W()
    ok(w.user(lambda: 1) is True and w.user(lambda: 2) is False and w.waiting() == 1 and "waiting" in said[-1], f"M3: the first command stays, the second one is told: {said}")
    if MAC:
        w._on_ring(("reminder", "call the doctor"))
        ok(shown and not any("doctor" in x for x in shown), f"M20: the words are not shown: {shown}")
        w._on_show(None)
        ok(any("doctor" in x for x in shown), f"M20: they come when the user opens the box: {shown}")


def own_settings():
    """M11"""
    import settings
    folder = BOX / "settings"
    s = settings.Settings(folder)
    s.set("leave_out", ["C:\\private"])
    text = s.file.read_text(encoding="utf-8")
    s.file.write_text(text, encoding="utf-8-sig")
    ok(s.get("leave_out") == ["C:\\private"] and not s.broken(), "M11: the hidden mark of Notepad is no mistake")
    s.file.write_text(text.replace(",", "", 1), encoding="utf-8")
    ok(s.broken() and s.get("leave_out") == [], "M11: the user is told")
    s.set("alarm_minutes", 7)
    kept = folder / "settings_not_readable.json"
    ok(kept.exists() and "private" in kept.read_text(encoding="utf-8") and s.get("alarm_minutes") == 7 and not s.broken(), "M11: the old file stays as a copy")


def index_repairs():
    """M12, M13, L18"""
    import file_index, sqlite3
    top = BOX / "index_files"
    (top / "secret").mkdir(parents=True), (top / "secret/a.txt").write_text("x"), (top / "b.txt").write_text("x")
    db = BOX / "index_data/index/files.db"
    x = file_index.Index(db, [top])
    x.sync(str(top))
    ok(x.search("b")[1] == 1, "the index works")
    file_index.settings(db).set("leave_out", [str(top)])
    x.leave_out(str(top))
    x.sync(str(top))
    ok(x.search("b")[1] == 0 and x.search("a")[1] == 0, "M12: the start folder itself is left out, also after the next reading")
    x.close()
    ok(file_index.same("/x/Mu\u0308ller") == file_index.same("/x/M\u00fcller"), "L18: two ways to write one letter")
    for end in ("-wal", "-shm"):
        Path(str(db) + end).unlink(missing_ok=True)
    db.write_bytes(b"this is no database " * 500)
    try:
        file_index.Index(db, [top])
        ok(False, "M13: a damaged file was taken")
    except sqlite3.DatabaseError:
        pass
    file_index.delete(db)
    ok(not db.exists(), "M13: it is closed, so it can be deleted")
    import subprocess
    db.write_bytes(b"this is no database " * 500)
    with open(db, "rb"):                                     # as the window holds it. Windows does not let it be deleted
        p = subprocess.Popen([sys.executable, str(Path(file_index.__file__)), str(db), str(top)], stdin=subprocess.PIPE)
        try:
            code = p.wait(6)
        except subprocess.TimeoutExpired:
            code = "works"
            p.stdin.close()
            p.wait(10)
    ok(code == (file_index.BROKEN if not MAC else "works"), f"M13: the helper tells the window that it can't: {code}")


def copied_folder():
    """L7, M4"""
    from engine import cannot_undo
    f = BOX / "copied"
    f.mkdir(), (f / "in").mkdir(), (f / "in/a.txt").write_text("x")
    rule = {"if": {"tree": {"path": str(f), "was": common.tree(f)}}}
    ok(cannot_undo(rule) is None, "L7: nothing changed")
    (f / "in/.DS_Store").write_text("x")
    ok(cannot_undo(rule) is None, "L7: a file of the system does not count")
    (f / "in/a.txt").write_text("new work")
    ok(cannot_undo(rule), "L7: a changed file in a folder in it")


def stop_after_the_clock():
    """The clock of the later plans ends while a command already waits: Stop must still work. It failed only sometimes, in test_glass.py"""
    import queue, types, core
    said = []
    w = core.Core.__new__(core.Core)
    w.engine = types.SimpleNamespace(begin=lambda: None, stop=lambda: said.append("stopped"), halt=threading.Event())
    w.jobs, w.pending, w.busy, w.quiet, w.ready, w.wanted, w.question, w.reply_end, w.quitting, w.waiting, w.card_text, w.counting = queue.Queue(), 0, False, True, True, None, None, None, False, None, "", None
    w.say, w._on_plans, w.tell = lambda t, *a: said.append(t), lambda p: None, lambda t, *a: said.append(t)
    w.submit(lambda: None, True)                             # the clock
    w.submit(lambda: None)                                   # the command
    w._on_result(([], []))                                   # the clock has finished
    ok(w.busy and "Ready." not in said, f"the command still runs: {w.busy} {said}")
    w.stop()
    ok("stopped" in said, f"Stop works: {said}")
    w._on_result(({"kind": "done", "say": "x"}, []))
    ok(not w.busy and said[-1] == "Ready.", f"then it is ready: {said}")


def first_start():
    """The very first start: the folder of the data does not exist yet. It must start at sign-in all the same"""
    import types, core
    box, asked = Path(tempfile.mkdtemp()), []
    try:
        old, core.MAC = core.MAC, False
        w = types.SimpleNamespace(folder=box / "not/there", tell=lambda t: None, sign_in=lambda on=None: (asked.append(on), (bool(on), ""))[1])
        core.Core.start_by_itself(w)
        ok(asked == [None, True] and (w.folder / "sign_in.json").exists(), f"the first start sets the start at sign-in: {asked}")
    finally:
        core.MAC = old
        shutil.rmtree(box)


def every_name():
    """Each name in the code of both systems exists. A missing import in a Mac file was seen only on a Mac before"""
    import builtins, symtable
    here = Path(__file__).resolve().parent
    for f in sorted(here.glob("*.py")):
        top, known, bad = symtable.symtable(f.read_text(encoding="utf-8"), f.name, "exec"), {*dir(builtins), "__file__", "__name__", "self"}, set()

        def look(table, collect):
            for s in table.get_symbols():
                if collect:
                    if (table is top or s.is_declared_global()) and (s.is_assigned() or s.is_imported() or s.is_namespace()):
                        known.add(s.get_name())
                elif s.is_referenced() and (table is top or s.is_global()) and s.get_name() not in known:
                    bad.add(s.get_name())
            for t in table.get_children():
                look(t, collect)
        look(top, True), look(top, False)
        ok(not bad, f"{f.name}: names that are nowhere made: {bad}")


def pasted_yes():
    """M1: a real box of the window, never shown"""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QGuiApplication, QKeyEvent
    from PySide6.QtWidgets import QApplication
    import window
    app = QApplication.instance() or QApplication([])
    b = window.Box(type("A", (), {"strict": lambda self: True, "_safe": lambda self, f: f, "escape_key": lambda self: None})(), lambda: None)
    press = lambda key, how, text: b.keyPressEvent(QKeyEvent(QEvent.KeyPress, key, how, text))
    QGuiApplication.clipboard().setText("yes")
    for how in (Qt.ControlModifier, Qt.MetaModifier, Qt.AltModifier):
        press(Qt.Key_V, how, "v")
        ok(b.text() == "", f"M1: {how}: {b.text()!r}")
    for c in "yes":
        press(getattr(Qt, "Key_" + c.upper()), Qt.NoModifier, c)
    ok(b.text() == "yes", f"M1: typed letters still count: {b.text()!r}")
    b.deleteLater()


def damaged_index():
    """M13: the window makes a damaged index new"""
    import types, core, file_index
    db, made, closed = BOX / "damaged/index/files.db", [], []
    db.parent.mkdir(parents=True), db.write_bytes(b"x")
    index = types.SimpleNamespace(close=lambda: closed.append(1), about=lambda: {"files": 0, "ready": None, "building": 0})
    w = types.SimpleNamespace(remade=-9999.0, db=db, windows=types.SimpleNamespace(index=index), helper=types.SimpleNamespace(program=types.SimpleNamespace(poll=lambda: 3), began=0, start=lambda: None))
    w.open_index = lambda: made.append(db.exists())
    core.Core.index_note(w)
    ok(closed == [1] and made and made[0] is False, f"M13: closed, deleted, made again: {closed} {made}")


# ---- only a Mac ----
def hide_finder():
    """L21"""
    import mac, mac_tools, mac_ui
    hid, old = [], (mac.running, mac_ui.hide, mac.own_programs)
    try:
        mac.running, mac.own_programs = lambda: [{"pid": i, "id": n} for i, n in enumerate(("com.apple.finder", "com.apple.dock", "com.apple.Notes"))], lambda: set()
        mac_ui.hide = lambda pid, on: hid.append(pid) or True
        mac_tools.Mac.__new__(mac_tools.Mac).window_desktop()
        ok(hid == [0, 2], f"L21: the Finder too, not the Dock: {hid}")
    finally:
        mac.running, mac_ui.hide, mac.own_programs = old


def no_window():
    """H14: an app without a window comes to the front, and that counts"""
    import mac, mac_tools, mac_ui
    t = mac_tools.Mac.__new__(mac_tools.Mac)
    t.want, t.stopped, t._app, t._mine = None, lambda: False, lambda name, x: name, lambda app: [{"pid": 77}]
    old, start = (mac_ui.allowed, mac.front_pid), time.monotonic()
    try:
        mac_ui.allowed, mac.front_pid = lambda: False, lambda: 77 if time.monotonic() - start > 0.5 else 5
        ok(t.seen_window_switch({"name": "x"}, {}) is True, "H14: it is there after half a second")
        mac.front_pid, start = lambda: 5, time.monotonic()
        ok(t.seen_window_switch({"name": "x"}, {}) is False and time.monotonic() - start > 7, "H14: never in front is no success")
    finally:
        mac_ui.allowed, mac.front_pid = old


def languages():
    """H15: ctrl + option + space belongs to macOS if there are two keyboard languages"""
    import Foundation, mac
    one = {"InputSourceKind": "Keyboard Layout"}
    real = Foundation.CFPreferencesCopyAppValue
    try:
        for name, sources, keys, want in (("one language", [one, {"InputSourceKind": "Non Keyboard Input Method"}], None, "Space"), ("two", [one, one], None, "V"), ("two, shortcut off", [one, one], {"61": {"enabled": False}}, "Space"), ("two, shortcut on", [one, one], {"61": {"enabled": True}}, "V"), ("nothing known", None, None, "Space")):
            Foundation.CFPreferencesCopyAppValue = lambda key, app: sources if key == "AppleEnabledInputSources" else keys
            mac.hot_key.cache_clear()
            ok(mac.hot_key()[1] == want, f"H15: {name}: {mac.hot_key()}")
    finally:
        Foundation.CFPreferencesCopyAppValue = real
        mac.hot_key.cache_clear()


def words_of_a_mac():
    """MAC_PROBLEMS.md 5, 6, 8, 10, 13, 19: mac_words.py only proposes, so it can be tried on Windows too"""
    import mac_words as m
    apps = ["Mail", "Notes", "Music", "Messages", "App Store", "chrome", "System Settings", "settings", "task manager"]
    get = lambda text: (lambda a: a and (a["json"]["steps"][0]["tool"], *a["json"]["steps"][0]["args"].values()))(m.propose(text, apps))
    for text, want in {"open mail": ("app.open", "mail"), "please open the app store": ("app.open", "app store"), "open notes": ("app.open", "notes"), "notes kholo": ("app.open", "notes"), "switch to messages": ("window.switch", "messages"), "close the music app": ("app.close", "music"), "open task manager": ("app.open", "task manager"),
                       "press cmd n": ("ui.press", "cmd n"), "press cmd+shift+t": ("ui.press", "cmd shift t"), "press escape": ("ui.press", "esc"), "press page down": ("ui.press", "page down"), "press cmd plus": ("ui.press", "cmd plus"), "press \u2318S": ("ui.press", "cmd s"),
                       "close music": None, "open settings": None, "open mail and type hi": None, "open report.pdf": None, "open": None, "press save": None, "press a b": None, "press cmd": None, "press page": None, "don't open mail": None, "delete mail": None, "open mail in 5 minutes": None}.items():
        ok(get(text) == want, f"{text}: {get(text)}")
    for text, want in {"restart my mac": "restart my pc", "please shut down the macbook pro at 9": "please shut down the pc at 9", "put my mac to sleep": "put my pc to sleep", "mac band karo": "pc band karo", "open my documents": "open the documents folder",
                       "type restart my mac": "type restart my mac", "add a note lock my mac": "add a note lock my mac", "find mac and cheese": "find mac and cheese", "restart my machine": "restart my machine", "open my documents and close chrome": "open my documents and close chrome"}.items():
        ok(m.plain(text) == want, f"{text}: {m.plain(text)}")
    for ks, want in {"ctrl c": "cmd c", "mod s": "cmd s", "ctrl shift t": "cmd shift t", "ctrl y": "cmd shift z", "mod y": "cmd shift z", "ctrl plus": "cmd plus", "ctrl enter": "cmd enter", "alt f4": "cmd w", "f5": "cmd r", "ctrl tab": "ctrl tab", "ctrl left": "ctrl left", "ctrl space": "ctrl space",
                     "ctrl alt delete": "ctrl alt delete", "shift delete": "shift delete", "ctrl f2": "ctrl f2", "cmd ctrl q": "cmd ctrl q", "enter": "enter", "a": "a"}.items():
        ok(m.keys(ks.split()) == want.split(), f"{ks}: {m.keys(ks.split())}")
    ok(m.sentence("press Ctrl + W") == "press Cmd + W", "the question names the real key")


def mac_like_windows():
    """MAC_PROBLEMS.md 1, 2, 3, 4, 7, 9"""
    import subprocess, mac, mac_tools, mac_ui
    from engine import MaybeDone, ToolError
    # 1: a letter key from the thread of the tools. macOS ended the whole program, but only with a real window: that is shown by checks/real_life.py must. Here: it is only read in the main thread
    code = """if 1:
        import os, threading, time, mac_ui
        from PyObjCTools import AppHelper
        from AppKit import NSApplication
        NSApplication.sharedApplication()
        def work():
            time.sleep(1)
            read, where = mac_ui._read_keys, []
            mac_ui._read_keys = lambda: (where.append(threading.current_thread() is threading.main_thread()), read())[1]
            print([mac_ui.split_keys(x)[1] for x in ("cmd a", "cmd c", "ctrl s")], where, flush=True)
            os._exit(0)
        threading.Thread(target=work, daemon=True).start()
        AppHelper.runConsoleEventLoop(installInterrupt=False)"""
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    ok(r.returncode == 0 and r.stdout.strip() == "[[0], [8], [1]] [True, True, True]", f"1: letters from another thread: {r.returncode} {r.stdout} {r.stderr[-300:]}")
    keep = mac.in_main
    try:
        mac.in_main = lambda fn, seconds=3: None             # the window is busy
        ok(mac_ui.split_keys("cmd a")[1] == [0], "1: no answer in time: the usual keyboard")
    finally:
        mac.in_main = keep
    (BOX / "like").mkdir(exist_ok=True)
    told, t = [], mac_tools.Mac(BOX / "like", [BOX], lambda text: told.append(text))
    keep = mac.tool, mac.open_app, mac.reveal, mac.may_control, mac_ui.allowed, mac_ui.ask_allowed, t._mine, mac.running

    def error(fn, kind=ToolError):
        try:
            fn()
        except kind as e:
            return str(e)
        return ""
    try:
        # 2
        seen = []
        t.needs_right = lambda: seen.append(1)
        mac_ui.allowed = mac_ui.ask_allowed = lambda: False
        ok("Accessibility" in error(lambda: t.tools["ui.press"]["find"](keys="cmd a")) and seen == [1], "2: the window looks for the permission from now on")
        # 3
        answers = {False: "ask", True: "yes"}
        mac.may_control = lambda app, ask=False: (time.sleep(0.3) if ask else None, answers[ask])[1]
        ok(not error(lambda: t._may("x", "Music")) and "Allow" in told[-1], f"3: it says what to click and waits: {told}")
        answers[True] = "no"
        ok("Automation" in error(lambda: t._may("x", "Music")), "3: a no")
        mac.may_control = lambda app, ask=False: (time.sleep(5) if ask else None, "ask")[1]
        t.stopped, start = lambda: True, time.time()
        ok("not control Music yet" in error(lambda: t._may("x", "Music")) and time.time() - start < 2, "3: Stop ends the waiting")
        t.stopped = lambda: False
        ok(mac_tools.LIST["music.play"]["limit_s"] > 60, "3: the time limit is longer than the waiting")
        mac.may_control = keep[3]
        ok(mac.may_control("io.github.hetavin.not.there") == "off", "3: an app that does not run")
        mac.running = lambda: []
        ok("none of them is open" in error(lambda: t._music("music.play")), "12: no player: no key is pressed")
        mac.running = keep[7]
        # 4
        t._mine = lambda app: []
        for kind, word in (("slow", "checks the app"), ("no", "did not open")):
            mac.open_app = lambda *a: kind
            said = error(lambda: t.app_open("calculator"))
            ok(word in said and "installed" not in said, f"4: {said}")
        mac.open_app = keep[1]

        def slow(*a, **k):
            raise subprocess.TimeoutExpired("open", 1)
        mac.tool = slow
        ok(mac.open_app("/System/Applications/Calculator.app") == "slow", "4: too slow is not a no")
        mac.tool = keep[0]
        # 7
        shown, f = [], BOX / "plan.txt"
        f.write_text("x")
        mac.reveal, mac.open_app = lambda p: shown.append(str(p)) or True, lambda *a: shown.append("WRONG") or "no"
        t.app_open("finder", str(f))
        ok(shown == [str(f)], f"7: the Finder shows the file: {shown}")
    finally:
        mac.tool, mac.open_app, mac.reveal, mac.may_control, mac_ui.allowed, mac_ui.ask_allowed, t._mine, mac.running = keep
    # 9
    names = [mac.local_name(f"/System/Applications/{x}.app", ["de-DE", "en"]) for x in ("Notes", "Calculator", "System Settings")]
    ok(names == ["Notizen", "Rechner", "Systemeinstellungen"] or mac.version() < 13, f"9: the names on a German Mac: {names}")
    ok({"Notes", "Mail", "Voice Memos"} <= {x["name"] for x in mac.list_apps()}, "9: the English names stay")
    ok(type(mac.sounds()) is bool, "12: macOS tells if something plays") if mac.running() else None


def mac_files_and_keys():
    """M5, M6, M18, M19, M21, M22, L17, L19, L20, L22, L23, M17"""
    import plistlib, subprocess, mac, mac_files, mac_rings, mac_safety, mac_tools, mac_ui
    import Security
    # M5
    asked, real, service = [], Security.SecItemCopyMatching, mac_rings.SERVICE
    try:
        mac_rings.SERVICE = "Veronica test, denied"
        Security.SecItemCopyMatching = lambda *a: (asked.append(1), (-128, None))[1]
        for _ in range(3):
            try:
                mac_rings.unlock("x")
                ok(False, "M5: no error")
            except OSError:
                pass
        ok(len(asked) == 1 and mac_rings.refused, f"M5: after Deny it is not asked again: {len(asked)}")
    finally:
        Security.SecItemCopyMatching = real
        mac_rings.refused.clear()
        mac_rings.SERVICE = service
    # M6, L20
    file, here = BOX / "agent.plist", [sys.executable, "window.py", "--hidden"]
    ok(not mac_rings.repair(here, file) and not file.exists(), "M6: switched off stays off")
    mac_rings.sign_in(True, ["/Volumes/Veronica gone/Veronica.app/Contents/MacOS/Veronica", "--hidden"], file)
    ok(mac_rings.repair(here, file) and mac_rings.signs_in(here, file) is True, "M6: the old place gets the new one")
    ok(not mac_rings.repair(here, file), "M6: only once")
    ok(not mac_rings.not_installed() and mac_rings.not_installed("/private/var/folders/x/AppTranslocation/1/d/Veronica.app/x"), "M6: this place is fine, a hidden one not")
    ok(mac_rings.signs_in(here) is False, "L20: macOS can be asked")
    # M19, M22
    home = Path(os.path.realpath(Path.home()))
    ok(mac.is_trash(home / "Library/Mobile Documents/com~apple~CloudDocs/.Trash") and mac.is_trash(home / ".Trash") and not mac.is_trash(home / "Library/Mobile Documents/x"), "M19: the Trash of iCloud")
    f = BOX / "one.txt"
    f.write_text("x")
    t = mac_tools.Mac.__new__(mac_tools.Mac)
    s, trash = os.lstat(f), mac.is_trash
    try:
        mac.is_trash = lambda p: True
        name = mac_files.disk_name(f)
        ok(name and t._in_trash({"item": str(f), "id": [name, s.st_ino]}) and t._in_trash({"item": str(f), "id": [s.st_dev, s.st_ino]}), "M22: the name of the disk, and the old way")
        ok(not t._in_trash({"item": str(f), "id": [s.st_dev + 1, s.st_ino]}) and not t._in_trash({"item": str(f), "id": [name, s.st_ino + 1]}), "M22: another thing is another thing")
    finally:
        mac.is_trash = trash
    # M18, L22
    flags, codes = mac_ui.split_keys("cmd plus")
    ok(codes and (codes != [24] or flags & mac_ui.HOLD["shift"]), f"M18: cmd plus: {flags} {codes}")
    code = mac_ui._code
    try:
        mac_ui._code = lambda c: None                        # a keyboard without these letters
        ok(mac_ui.split_keys("cmd c")[1] == [8] and mac_ui.split_keys("ctrl shift v")[1] == [9] and mac_ui.split_keys("c")[1] == [], "M18: the place of the key, only with cmd or ctrl")
    finally:
        mac_ui._code = code
    ok(all(code(c) in (None, n) for c, n in mac_ui.US.items()) and code("c") == 8, f"M18: the table is right on this keyboard: {[(c, n, code(c)) for c, n in mac_ui.US.items() if code(c) not in (None, n)]}")
    ok(mac_ui.split_keys("delete")[1] == [51], "L22: delete")
    # M21, L12
    state, did, old = [("com.apple.Music", "stopped")], [], (mac.players, mac.player_do)
    try:
        mac.players = lambda: list(state)

        def do(app, what):
            did.append((app, what))
            state[:] = [(a, {"play": "playing", "pause": "paused"}.get(what, s) if a == app else s) for a, s in state]
        mac.player_do = do
        t._music("music.play")
        ok(did == [("com.apple.Music", "play")], f"M21: {did}")
        state[:] = [("com.apple.Music", "playing"), ("com.spotify.client", "playing")]
        t.back_music_pause(**t._music("music.pause")["undo"]["back"])
        ok([s for _, s in state] == ["playing", "playing"], f"L12: {state}")
        state[:] = [("com.apple.Music", "stopped")]
        try:
            t._music("music.next")
            ok(False, "M21: next without a song")
        except ToolError:
            pass
    finally:
        mac.players, mac.player_do = old
    # L23
    kept = dict(mac_ui.things), set(mac_ui.windows)
    try:
        mac_ui.things.clear(), mac_ui.windows.clear()
        first = mac_ui.number("a window")
        mac_ui.keep([first])
        for i in range(4100):
            mac_ui.number(f"thing {i}")
        ok(mac_ui.things.get(first) == "a window" and len(mac_ui.things) < 4002, f"L23: the window stays: {len(mac_ui.things)}")
    finally:
        mac_ui.things.clear(), mac_ui.things.update(kept[0]), mac_ui.windows.clear(), mac_ui.windows.update(kept[1])
    # L17
    f.write_text("locked")
    os.chflags(f, 2)
    try:
        mac.copy_file(f, BOX / "two.txt")
        folder = BOX / "locked"
        folder.mkdir(), (folder / "a.txt").write_text("x"), os.chflags(folder, 2)
        mac.copy_tree(folder, BOX / "half"), mac.rename(BOX / "half", BOX / "whole")
        ok((BOX / "two.txt").read_text() == "locked" and (BOX / "whole/a.txt").exists() and not [x for x in BOX.iterdir() if x.name.startswith("Veronica copies")], "L17: a locked file and a locked folder")
        os.chflags(folder, 0)
    finally:
        os.chflags(f, 0)
    # M17, L19: a real stick with exFAT, only in a file
    image, stick = BOX / "stick.dmg", BOX / "stick"
    stick.mkdir()
    run = lambda *a: subprocess.run(a, capture_output=True, text=True, timeout=60)
    made = run("/usr/bin/hdiutil", "create", "-size", "20m", "-fs", "ExFAT", "-volname", "VTEST", str(image))
    there = run("/usr/bin/hdiutil", "attach", "-nobrowse", "-mountpoint", str(stick), str(image))
    if there.returncode:
        return ok(False, f"M17, L19: NOT TESTED, no stick: {made.stderr} {there.stderr}")
    try:
        mac.copy_file(f, stick / "a.txt")
        ok((stick / "a.txt").read_text() == "locked", "M17: a file on a stick")
        for fn in (lambda: mac.copy_file(BOX / "whole/a.txt", stick / "a.txt"), lambda: mac.rename(stick / "b", stick / "a.txt")):
            (stick / "b").write_text("b")
            try:
                fn()
                ok(False, "M17: a taken name was written over")
            except FileExistsError:
                ok((stick / "a.txt").read_text() == "locked" and (stick / "b").read_text() == "b", "M17: never over another file")
        mac.copy_tree(BOX / "whole", stick / "half"), mac.rename(stick / "half", stick / "whole")
        ok((stick / "whole/a.txt").read_text() == "x" and not (stick / "half").exists() and not [x for x in stick.iterdir() if x.name.startswith("Veronica copies")], "M17: a folder on a stick")
        for name, text, fine in (("page.html", "<html>", True), ("run.html", "#!/bin/sh", False), ("noending", "x", False)):
            (stick / name).write_text(text)
            try:
                mac_safety.may_open(stick / name)
                good = True
            except safety.Refused:
                good = False
            ok(good is fine, f"L19: {name} on a stick: {good}")
        (BOX / "page.html").write_text("<html>")
        os.chmod(BOX / "page.html", 0o755)
        try:
            mac_safety.may_open(BOX / "page.html")
            ok(False, "L19: on a normal disk the right to run still counts")
        except safety.Refused:
            ok(True, "")
    finally:
        for _ in range(5):
            if not run("/usr/bin/hdiutil", "detach", "-force", str(stick)).returncode:
                break
            time.sleep(1)


# ---- only Windows: the tools with a made-up ui.py ----
def late_click():
    """H6: no click after Veronica has said that nothing was pressed"""
    clicks, wake = [], threading.Event()

    class Tree:
        def __init__(self, hwnd):
            pass

        def __enter__(self):
            wake.wait(20)                                    # the app hangs
            return [(1, 50000, "Send", True, False)]

        def __exit__(self, *_):
            pass
    old = {n: getattr(ui, n) for n in ("_Tree", "_number", "_out", "_pattern", "method", "release")}
    wait, join = threading.Event.wait, threading.Thread.join
    try:
        ui._Tree, ui._number, ui._out, ui.release = Tree, lambda x: [1], lambda *a: type("P", (), {"value": None})(), lambda *a: None
        ui._pattern, ui.method = lambda x, n: 1, lambda p, n: lambda: clicks.append(1)
        threading.Event.wait = lambda self, t=None: wait(self, 0.2 if t == 10 else t)             # not 10 seconds in a test
        threading.Thread.join = lambda self, t=None: join(self, 0.1 if t == 2 else t)
        said = ui.press_it(1, [1], "Send")
        wake.set()
        time.sleep(0.5)
        ok(said is False and clicks == [], f"H6: too late means no click: {said} {clicks}")
        ok(ui.press_it(1, [1], "Send") is True and clicks == [1], f"H6: in time it clicks once: {clicks}")
    finally:
        threading.Event.wait, threading.Thread.join = wait, join
        for n, f in old.items():
            setattr(ui, n, f)


def keys_and_letters():
    """H5, H8"""
    at = {"kind": 50000, "name": "Save", "password": False, "writes": False, "known": True, "id": [1], "button": True, "filled": False, "same": True}
    t = Windows.__new__(Windows)
    t.want = t.new = None
    t.stopped, t._new_window, t._aim, t._terminal, t._again = lambda: False, lambda: True, lambda: 5, lambda h: False, lambda tool, h: None
    t._ready, t._about, t._silent, t._friendly = lambda tool: {"real": {"hwnd": 5}}, lambda tool, h: "", lambda h: False, lambda h: "Mail"
    t._focus = lambda h, s=1: at
    typed, old = [], {n: getattr(ui, n) for n in ("focus", "type_text")}
    try:
        for keys in ("tab enter", "down enter", "tab space"):
            ok("must" in t.find_ui_press(keys), f"H5: {keys} asks: {t.find_ui_press(keys)}")
        for keys in ("ctrl enter", "tab", "enter"):
            ok("must" not in t.find_ui_press(keys), f"H5: {keys} has no new question: {t.find_ui_press(keys)}")
        ui.focus, ui.type_text = lambda h: {**at, "name": "Terminal 1, bash", "button": False, "writes": True}, lambda *a: (typed.append(a[0]), (len(a[0]), "right"))[1]
        try:
            t.ui_type("hello", {"hwnd": 5})
            said = "typed"
        except ToolError as e:
            said = str(e)
        ok(said == safety.SAY["terminal"] and not typed, f"H8: also after a Yes nothing is typed into a terminal: {said} {typed}")
        ui.focus = lambda h: {**at, "name": "Text", "button": False, "writes": True}
        ok(t.ui_type("hello", {"hwnd": 5}) == {} and typed == ["hello"], "H8: a normal text box still works")
    finally:
        for n, f in old.items():
            setattr(ui, n, f)


def only_online():
    """H9: a file with the attribute "offline", as OneDrive uses it"""
    t = Windows.__new__(Windows)
    f, folder = BOX / "cloud.txt", BOX / "cloud"
    f.write_text("x"), folder.mkdir(), (folder / "a.txt").write_text("x")
    went, old = [], (win.recycle, win.bin_room, win.in_bin)
    try:
        win.recycle, win.bin_room, win.in_bin = lambda p: went.append(p) or 1, lambda p: 10 ** 9, lambda *a: None
        for p, mark in ((f, f), (folder, folder / "a.txt")):
            win.kernel32.SetFileAttributesW(str(mark), 0x1000)
            try:
                t.fs_delete(str(p))
                ok(False, "H9: it was deleted")
            except ToolError as e:
                ok("only online" in str(e) and not went, f"H9: {p.name}: {e}")
    finally:
        win.recycle, win.bin_room, win.in_bin = old


def folders():
    """M4, M14, L9, L10, L11: copying folders. Nothing goes into the real Recycle Bin"""
    t = Windows.__new__(Windows)
    stop = [False]
    t.stopped = lambda: stop[0]
    old, new = BOX / "from", BOX / "to"
    (old / "in").mkdir(parents=True), new.mkdir(), (old / "in/a.txt").write_text("a"), (old / "b.txt").write_text("b")
    (old / "in/a.txt:Zone.Identifier").write_text("[ZoneTransfer]\nZoneId=3")
    win.kernel32.SetFileAttributesW(str(old / "b.txt"), 2), win.kernel32.SetFileAttributesW(str(old / "in"), 2)
    t._copy("fs.copy", old, new / "from")
    ok("ZoneId=3" in (new / "from/in/a.txt:Zone.Identifier").read_text(), "M14: the mark from the internet")
    ok(all(os.lstat(new / "from" / x).st_file_attributes & 2 for x in ("b.txt", "in")), "M14: hidden stays hidden")
    names = lambda: sorted(x.name for x in new.iterdir())
    real = win.copy_file
    try:
        def busy(a, b):
            real(a, b)
            (old / "in/a.txt").write_text("newer work")
        win.copy_file = busy
        try:
            t._copy("fs.move", old, new / "second")
            ok(False, "M4: a changed folder was taken")
        except ToolError as e:
            ok("changed while I copied" in str(e) and names() == ["from"], f"M4: {e} {names()}")

        def stopping(a, b):
            real(a, b)
            stop[0] = True
        win.copy_file = stopping
        try:
            t._copy("fs.move", old, new / "second")
            ok(False, "M4: Stop was not heard")
        except ToolError as e:
            ok("stopped" in str(e) and names() == ["from"], f"M4: Stop ends it: {e} {names()}")
        stop[0] = False

        def locked(a, b):
            real(a, b)
            os.chmod(b, 0o400)
            if Path(a).name == "b.txt":
                raise OSError(13, "in use", str(a), 32)
        win.copy_file = locked
        try:
            t._copy("fs.copy", old, new / "third")
            ok(False, "L9: no error")
        except ToolError:
            ok(names() == ["from"], f"L9: no half copy stays: {names()}")
    finally:
        win.copy_file = real
    e = OSError(13, "x", "y", 5)
    ok("still open" in str(t._refused("fs.rename", e, old)) and "still open" not in str(t._refused("fs.rename", e, old / "b.txt")), f"L11: {t._refused('fs.rename', e, old)}")
    was, went, text = (win.bin_room, win.recycle, safety.drive_type), [], []
    try:
        win.recycle, safety.drive_type = lambda p: went.append(p) or 0, lambda p: 3

        class Other(type(old)):                              # looks like another drive
            drive = "Q:"
        t._target, t._changed = lambda *a: Other(new / "far"), lambda *a: None
        for room, want in ((3, "does not fit"), (10 ** 9, "still there")):
            win.bin_room = lambda p: room
            try:
                t.fs_move(str(old), str(new))
            except ToolError as e:
                text.append(str(e))
            ok(want in (text or [""])[-1], f"L10: room {room}: {text}")
        ok(names() == ["far", "from"] and went == [old], f"L10: without room nothing is copied: {names()} {went}")

        def later(a, b):
            real(a, b)
        t._copy_real = t._copy
        t._copy = lambda *a: (t._copy_real(*a), (old / "in/a.txt").write_text("saved a moment later"))[0]
        t._target = lambda *a: Other(new / "far2")
        try:
            t.fs_move(str(old), str(new))
            ok(False, "M4: newer work went to the Recycle Bin")
        except ToolError as e:
            ok("changed just now" in str(e) and went == [old], f"M4: newer work stays: {e}")
    finally:
        win.bin_room, win.recycle, safety.drive_type = was


def music():
    """L12, L14, with made-up players"""
    t, did = Windows.__new__(Windows), []

    class Media:
        CALL, current = {}, None

        def __init__(self):
            Media.current = self

        def __enter__(self):
            return [{"session": n, "app": n, "status": s, "next": True, "previous": True} for n, s in state.items()]

        def __exit__(self, *_):
            pass

        def do(self, x, what):
            did.append((x["app"], what))
            state[x["app"]] = win.PLAYING if what == "play" else win.PAUSED
            return True

        def now(self, session):
            return {"status": state[session]}
    state, old = {"a": win.PLAYING, "b": win.PLAYING, "c": win.PAUSED}, win.Media
    try:
        win.Media = Media
        r = t._music("music.pause")
        t.back_music_pause(**r["undo"]["back"])
        ok(state == {"a": win.PLAYING, "b": win.PLAYING, "c": win.PAUSED}, f"L12: both play again, the third not: {state}")
        state = {"a": win.PLAYING}
        ok(t._music("music.pause") == {"undo": {"tool": "music.play", "args": {}}}, "L12: one player as before")

        class Without(Media):
            def __enter__(self):
                raise win.NoMedia("no media control: 1")
        win.Media = Without
        try:
            t._music("music.pause")
            ok(False, "L14: no error")
        except ToolError as e:
            ok("no media part" in str(e) and not type(e).__name__ == "MaybeDone", f"L14: {e}")
    finally:
        win.Media = old


def signs_and_versions():
    """L13, L15, M7, L8"""
    t = Windows.__new__(Windows)
    t._ready, t._silent, t._about = lambda tool: {"real": {"hwnd": 1}}, lambda h: False, lambda *a: ""
    t._names = lambda h, exact: [{"name": n, "kind": "button", "where": "", "id": i, "on": True, "more": n} for i, n in enumerate(("Save", "\u2715", "?!"))]
    try:
        r = t.find_ui_click("?")
        ok(False, f"L13: it takes {r}")
    except ToolError:
        ok(True, "")
    ok(t.find_ui_click("\u2715")["real"]["name"] == "\u2715" and t.find_ui_click("save")["real"]["name"] == "Save", "L13: the same sign still works")
    real = win.read_registry
    try:
        def old_windows(key, name):
            if name == "DisplayVersion":
                raise OSError("not there")
            return {"ProductName": "Windows 10 Home", "CurrentBuildNumber": "18363", "ReleaseId": "1909"}[name]
        win.read_registry = old_windows
        ok(t.system_info("windows_version")["text"] == "This is Windows 10 Home, version 1909, build 18363.", f"L15: {t.system_info('windows_version')}")
    finally:
        win.read_registry = real
    text = (Path(__file__).resolve().parent / "installer/Veronica.iss").read_text(encoding="utf-8")
    ok("DeleteFile(ExpandConstant('{localappdata}\\Veronica\\sign_in.json'))" in text and "Veronica_data_copy_*" in text, "M7, L8: only the text of the uninstaller. NOT TESTED with a real one")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parts = [cancelled_later_plan, early_yes, words_of_buttons, sleep_counts, undo_goes_on, clock_change, stop_for_later_plan, times_and_sums, names_and_words, two_commands, own_settings, index_repairs, copied_folder, pasted_yes, damaged_index, stop_after_the_clock, first_start, every_name, words_of_a_mac] + ([mac_like_windows, no_window, languages, hide_finder, mac_files_and_keys] if MAC else [late_click, keys_and_letters, only_online, folders, music, signs_and_versions])
    try:
        for part in parts:
            try:
                part()
            except Exception:
                import traceback
                traceback.print_exc()
                ok(False, f"{part.__name__} broke")
    finally:
        shutil.rmtree(BOX, ignore_errors=True)
    return count.end()


if __name__ == "__main__":
    sys.exit(bool(main()))
