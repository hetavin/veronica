"""Group A on the REAL PC. Files only in the folder test_real, which is made here.
python test_windows.py --pretend            the 11 commands with pretend tools. The real ones: test_window.py --real
python test_windows.py --times files        10 real runs of each tool. Also: undo, apps, excel, volume
python test_windows.py --clean              deletes test_real, and exactly its things from the Recycle Bin"""
import json, os, shutil, statistics, sys, tempfile, time
from pathlib import Path
import safety, win
import test_copies
from check_tools import HERE
from pretend import Pretend
from runner import Runner, lines
from test_count import Count
from test_translate import Script, ready
from try_folder import sheet
from windows_tools import Windows

test_copies.guard()                                          # no real app of the user, only test copies
BOX, NOTEPAD = test_copies.BOX, {"process": "notepad.exe", "class": "Notepad", "title": "Untitled - Notepad"}
PATH = "{{steps.s1.output.path}}"
COMMANDS = ["open notepad", "type hello", "close notepad", "make a folder called Test", "UNDO", "make a folder called Test2", "delete the Test2 folder", "delete the folder Test2", "set volume to 30", "UNDO", "volume up", "close chrome", "open the budget file", "open setup.exe",
            f"open {BOX}\\Downloads\\setup.exe", "lock the screen"]


def make_box():
    for f in safety.MAIN:
        (BOX / f).mkdir(parents=True, exist_ok=True)
        safety.MAIN[f] = BOX / f                             # only in this test: "Documents" is the folder in the box
    if not (BOX / "Documents/budget 2026.xlsx").exists():
        sheet(BOX / "Documents/budget 2026.xlsx")
    (BOX / "Downloads/setup.exe").write_text("this is no program")


def note(name, data):
    with open(BOX / name, "a", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False, default=str) + "\n")


def runner(model, answer, tools, front=safety.front_window):
    return Runner(model, BOX / "engine", answer, tools=tools, front=front)


class Clock:
    """Measures each real tool"""

    def __init__(self, tools):
        self.ms, self.tools = {}, tools
        for name, t in tools.items():
            t["fn"] = self._timed(name, t["fn"])

    def _timed(self, name, fn):
        def run(**a):
            start = time.perf_counter()
            try:
                r = fn(**a)
            finally:
                self.ms.setdefault(name, []).append((time.perf_counter() - start) * 1000)
            return r
        return run


def times(part):
    clock = Clock(Windows(BOX / "engine", [BOX], lambda t: None).tools)
    r, bad = runner(Script(), lambda q: True, clock.tools), []          # Yes only for files in the box
    e = r.engine

    def run(*steps):
        p = ready(*steps)
        del p["status"]
        x = e.run({"plan_version": "2", "goal": "", **p})
        if not x["ok"]:
            bad.append(lines(x))
        return x
    w = Windows(BOX / "engine", [BOX])
    if part == "excel":
        sys.exit("Excel is a real app of the user: this test is not allowed any more")
    test_copies.use_copy(w)
    for name in {"apps": ["notepad"], "excel": ["excel"]}.get(part, []):
        if w._windows(w._app(name, False), name):
            sys.exit(f"{name} is open. I don't close the windows of the user.")
    if part == "apps":
        front = 0
        for _ in range(10):
            run(("app.open", {"name": "notepad"}))
            time.sleep(0.5)
            front += (safety.front_window() or {}).get("process", "").lower() == "notepad.exe"
            run(("app.close", {"name": "notepad"}))
        print("Notepad was in front:", front, "of 10")
    if part == "excel":
        shown = 0
        for _ in range(int(sys.argv[3]) if len(sys.argv) > 3 else 10):
            run(("fs.pick", {"query": "budget"}), ("file.open", {"path": PATH}))
            end = time.time() + 20
            while time.time() < end and not any("budget 2026" in y["title"] for y in win.windows()):
                time.sleep(0.1)
            shown += any("budget 2026" in y["title"] for y in win.windows())
            time.sleep(1)
            run(("app.close", {"name": "excel"}))
        print("Excel really showed the file:", shown)
        clock.ms["app.close (Excel)"] = clock.ms.pop("app.close")
    if part == "files":
        for i in range(10):
            run(("fs.create_folder", {"name": f"Run {i}"}))
            run(("fs.pick", {"query": f"Run {i}", "kind": "folder"}), ("fs.delete", {"path": PATH}))
            run(("fs.pick", {"query": "budget"}))
        for _ in range(10):
            clock.tools["respond"]["fn"](answer="hello")
        clock.ms["fs.pick"] = clock.ms["fs.pick"][-10:]
        left = [x for x in (BOX / "Documents").iterdir() if x.name.startswith("Run")]
        print("folders left:", left, "| in the Recycle Bin:", len(things_in_bin()))
    if part == "undo":                                       # with 150 run files that nobody has read yet: that made Undo slow
        whole, move = [], clock.ms.setdefault("fs.delete", [])
        for i in range(10):
            x = run(("fs.create_folder", {"name": f"Undo {i}"}))
            text = json.dumps({**e.last(), "id": "old", "number": 1}, indent=1)
            for k in range(150):
                f = BOX / "engine/runs" / f"old{i}_{k}.json"
                f.write_text(text, encoding="utf-8")
                os.utime(f, (time.time() - 3600,) * 2)
            time.sleep(2)                                    # the virus scanner is busy with the new files
            start = time.perf_counter()
            a = r.undo()
            whole.append((time.perf_counter() - start) * 1000)
            if a["of"]["id"] != x["run_id"] or (BOX / f"Documents/Undo {i}").exists() or not a["steps"]["s1"].get("seen"):
                bad.append(a["say"])
            for k in range(150):
                (BOX / "engine/runs" / f"old{i}_{k}.json").unlink()
        print("each, all / only the tool:", *(f"{x:.0f}/{y:.0f}" for x, y in zip(whole, move)))
        clock.ms["Undo of a new folder"] = whole
    if part == "volume":
        old = win.get_volume()
        try:
            for i in range(10):
                run(("volume.set", {"level": 20 + i}))
                run(("volume.change", {"by": 10 if i % 2 else -10}))
        finally:
            win.set_volume(*old)
        print("volume before", old, "after", win.get_volume())
    for name, v in clock.ms.items():
        note("times.jsonl", {"tool": name, "runs": len(v), "middle": round(statistics.median(v), 1), "slowest": round(max(v), 1)})
        print(f"{name}: {len(v)} runs, middle {statistics.median(v):.1f} ms, slowest {max(v):.1f} ms")
    print("not OK:", len(bad), bad[:5])


CANT = "I'm not capable of this right now."                 # the model itself says no to these three
SAID = ["Notepad is open.", 'I typed "hello".', "I closed notepad.", 'The new folder "Test" is in Documents.', "Test is in the Recycle Bin.", 'The new folder "Test2" is in Documents.', CANT, "I found Test2. Test2 is in the Recycle Bin.", "The volume is now 30.",
        "The volume is now 50.", "The volume is 10 up.", "I closed chrome.", "I found budget.txt. Budget.txt is open.", CANT, CANT, "The screen is locked."]


def commands():
    from viper_nlu import CommandModel
    count, world = Count("windows"), Pretend(tempfile.mkdtemp(prefix="test_", dir=HERE))      # not in BOX: fs.pick would find these files
    r = runner(CommandModel(), lambda q: True, world.tools, lambda: NOTEPAD)
    try:
        for c, want in zip(COMMANDS, SAID):
            a = r.undo() if c == "UNDO" else r.command(c)
            say = a.get("say") or a.get("question")
            print(f"{c}: {say}")
            count.ok(say == want, f"{c}: {say}")
        return count.end()
    finally:
        shutil.rmtree(world.box, ignore_errors=True)
        tidy()


def things_in_bin():
    """Only what came from inside of test_real"""
    out, top = [], Path(str(BOX)[:3], "$Recycle.Bin")
    for own in top.iterdir() if top.exists() else ():        # a fresh drive has none before the first thing is deleted
        try:
            infos = [x for x in own.iterdir() if x.name.upper().startswith("$I")]
        except OSError:                                      # the bin of another user
            continue
        for info in infos:
            old = info.read_bytes()[28:].decode("utf-16-le", "replace").split("\0")[0]
            if old.lower().startswith(str(BOX).lower() + "\\"):
                out.append((info.with_name("$R" + info.name[2:]), info))
    return out


def empty_bin():
    """Takes ONLY the things from test_real out of the Recycle Bin. Returns their old places. Stops if anything else has changed"""
    def others():
        mine = {x.name for pair in things_in_bin() for x in pair}
        return {str(x) for own in (Path(str(BOX)[:3], "$Recycle.Bin").iterdir() if os.path.exists(str(BOX)[:3] + "$Recycle.Bin") else ()) if os.access(own, os.R_OK) for x in seen(own) if x.name not in mine}

    def seen(folder):
        try:
            return list(folder.iterdir())
        except OSError:
            return []
    before, gone = others(), []
    for thing, info in things_in_bin():
        gone.append(info.read_bytes()[28:].decode("utf-16-le", "replace").split("\0")[0])
        if thing.exists():
            shutil.rmtree(thing) if thing.is_dir() else thing.unlink()
        info.unlink()
    print(f"{len(gone)} test things taken out of the Recycle Bin. Other files there before: {len(before)}, now: {len(others())}, the same: {before == others()}")
    return gone


def tidy():
    """The end of a test: test_real and exactly its things in the Recycle Bin are deleted"""
    gone = empty_bin()
    for _ in range(20):
        shutil.rmtree(BOX, ignore_errors=True)
        if not BOX.exists():
            break
        time.sleep(0.5)
    print("test_real is deleted:", not BOX.exists(), "| in the Recycle Bin from it:", len(gone))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--clean" in sys.argv:
        if not (BOX / "engine").is_dir():
            sys.exit("there is no test_real")
        tidy()
    elif "--pretend" in sys.argv:
        sys.exit(bool(commands()))
    elif "--times" in sys.argv:
        make_box()
        times(sys.argv[sys.argv.index("--times") + 1])
    else:
        sys.exit(__doc__)                                   # never the real commands by mistake
