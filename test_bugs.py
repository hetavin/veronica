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
    e = engine(volume_set=slow, power_set=lambda to: did.append(to))
    e.run(plan(step(1, "volume.set", level=5), schedule=LATER(9)))
    e.run(plan(step(1, "power.set", to="restart"), schedule=LATER(9)))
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


# ---- only a Mac ----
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


def main():
    parts = [cancelled_later_plan, early_yes, words_of_buttons, sleep_counts, undo_goes_on, clock_change, stop_for_later_plan] + ([no_window, languages] if MAC else [late_click, keys_and_letters, only_online])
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
