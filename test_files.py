"""Group B with the REAL tools, only in the folder test_real, which is deleted at the end. From the Recycle Bin only its own things are taken out.
python test_files.py              the tools: the same as the pretend tools, never overwrite, Undo, Recycle Bin, pen drive
python test_files.py --times      10 real runs of each tool
python test_files.py --commands   the 12 commands with the real model. Opens a PDF and a window of Explorer. The questions get a Yes by the test"""
import json, os, subprocess, sys, time
from test_count import Count
from pathlib import Path
import file_index as fi, safety, test_index, test_windows
from check_tools import TOOLS
from engine import SAY, PlanError
from pretend import Pretend
from runner import Runner, lines
from test_translate import Script, ready
from windows_tools import Windows

BOX, PATH, S1 = test_windows.BOX, "{{steps.s1.output.path}}", "{{steps.s1.output."
TOP, PLACES = BOX / "files", {"D drive": BOX / "files/D drive"}
count = Count("files")
ok = count.ok


def make():
    for f in [*safety.MAIN, "D drive"]:
        (TOP / f).mkdir(parents=True, exist_ok=True)
        if f in safety.MAIN:
            safety.MAIN[f] = TOP / f
    PLACES["D drive"] = TOP / "D drive"


def put(name, text="x", days=0):
    f = TOP / name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")
    if days:
        os.utime(f, (time.time() - days * 86400,) * 2)
    return f


class World:
    def __init__(self, tools, name, model=None):
        self.asked, self.told, self.answer = [], [], True
        self.r = Runner(model or Script(), BOX / name, self._ask, tools=tools(self), front=lambda: None, wait=20)

    def _ask(self, q):
        self.asked.append(q["question"] + (" " + " | ".join(q["choices"]) if q.get("choices") else ""))
        a = self.answer(q) if callable(self.answer) else self.answer
        return 0 if a is True and q.get("choices") else a

    def run(self, *steps):
        p = ready(*steps)
        del p["status"]
        try:
            r = self.r.engine.run({"plan_version": "2", "goal": "", **p})
        except PlanError as e:                               # already stopped by the first check
            return {"ok": False, "how": ["refused"], "lines": [str(e.say)], "out": [None]}
        return {**r, "how": [x.get("reason") or x["status"] for x in r["steps"].values()], "lines": lines(r), "out": [x.get("output") for x in r["steps"].values()]}


def same_as_pretend(w):
    """Every tool of group B once real and once pretend: the same outputs, the same way of Undo"""
    p = World(lambda me: Pretend(BOX / "pretend").tools, "engine_p")
    form = lambda x: {k: (form(v) if k in ("undo", "if", "args") and isinstance(v, dict) else type(v).__name__ if k not in ("tool",) else v) for k, v in x.items()} if isinstance(x, dict) else type(x).__name__
    plans = {"fs.copy": [("fs.pick", {"query": "a1"}), ("fs.copy", {"path": PATH, "folder": "Pictures"})], "fs.move": [("fs.pick", {"query": "a2"}), ("fs.move", {"path": PATH, "folder": "Pictures"})],
             "fs.rename": [("fs.pick", {"query": "a3"}), ("fs.rename", {"path": PATH, "name": "b3"})], "fs.delete": [("fs.pick", {"query": "a4"}), ("fs.delete", {"path": PATH})], "bin.list": [("bin.list", {}), ("show.list", {"items": S1 + "items}}"})], "bin.restore": [("bin.restore", {"query": "a4"})],
             "fs.search": [("fs.search", {"query": "a1"}), ("show.list", {"items": S1 + "items}}"})], "fs.space": [("fs.space", {"folder": "D drive"}), ("respond", {"answer": S1 + "text}}"})], "fs.create_folder": [("fs.create_folder", {"name": "Neu"})]}
    for i in range(1, 5):
        put(f"Documents/a{i}.txt")
    w.index.sync(str(TOP))
    for name, plan in plans.items():
        a, b = w.run(*plan), p.run(*plan)
        real, other = ([{k: v for k, v in (x or {}).items() if k != "in_bin"} for x in r["out"]] for r in (a, b))
        ok(a["ok"] and b["ok"] and [form(x) for x in real] == [form(x) for x in other], f"{name}: {a['lines']}\n      real    {[form(x) for x in real]}\n      pretend {[form(x) for x in other]}")
        ok([set(TOOLS[s[0]]["outputs"]) <= set(x or {}) for s, x in zip(plan, a["out"])] == [True] * len(plan), f"{name}: outputs")


def rules(w):
    both = lambda a, b: (a.exists(), b.exists())
    # copy, move, rename: never overwrite
    a, b = put("Downloads/letter.txt", "new"), put("Documents/letter.txt", "old")
    w.index.sync(str(TOP))
    for tool in ("fs.copy", "fs.move"):
        r = w.run((tool, {"path": str(a), "folder": "Documents"}))
        ok(r["lines"] == ["There is already a file with the name letter.txt in Documents."] and a.read_text() == "new" and b.read_text() == "old", f"{tool} onto a taken name: {r['lines']}")
    r = w.run(("fs.move", {"path": str(a), "folder": "Downloads"}))
    ok(r["lines"] == ["Letter.txt is already there."] and a.exists(), f"{r['lines']}")
    c = put("Documents/other.txt", "other")
    r = w.run(("fs.rename", {"path": str(c), "name": "letter"}))
    ok(r["lines"] == ['The name "letter.txt" is already taken here.'] and b.read_text() == "old", f"rename onto a taken name: {r['lines']}")
    r = w.run(("fs.rename", {"path": str(c), "name": "version 1.2"}))
    ok((TOP / "Documents/version 1.2.txt").exists() and w.r.undo()["kind"] == "done" and c.exists(), f"a dot in the new name, then Undo: {r['lines']}")
    r = w.run(("fs.rename", {"path": str(c), "name": "OTHER"}))
    ok("OTHER.txt" in os.listdir(c.parent), f"only capital letters: {r['lines']}")
    ok(w.run(("fs.rename", {"path": str(c), "name": "other.exe"}))["how"] == ["refused"] and c.exists(), "a program from a file")
    # whole folders
    put("Documents/Trip/a.txt", "1"), put("Documents/Trip/in/b.txt", "2")
    r = w.run(("fs.copy", {"path": str(TOP / "Documents/Trip"), "folder": "D drive"}))
    ok((TOP / "D drive/Trip/in/b.txt").read_text() == "2" and not list((TOP / "D drive").glob("MindSync copies*")), f"a folder is copied: {r['lines']}")
    r = w.run(("fs.move", {"path": str(TOP / "Documents/Trip"), "folder": str(TOP / "Documents/Trip/in")}))
    ok(r["lines"] == ["A folder can't go into itself."], f"{r['lines']}")
    with open(b, "a"):
        r = w.run(("fs.move", {"path": str(b), "folder": "Pictures"}))
    ok(r["how"] == ["failed"] and r["lines"] == ["Letter.txt is still open in an app."] and b.exists(), f"an open file: {r['lines']}")
    # several folders with this name
    (TOP / "Music/Trip").mkdir()
    w.index.sync(str(TOP))
    w.asked.clear()
    r = w.run(("fs.copy", {"path": str(b), "folder": "trip"}))
    ok(r["ok"] and len(w.asked) == 1 and w.asked[0].startswith(SAY["choose_folder"]) and len(w.asked[0].split(" | ")) == 3, f"which folder? {w.asked} {r['lines']}")
    w.answer = None
    ok(w.run(("fs.copy", {"path": str(b), "folder": "trip"}))["how"] == ["failed"], "no answer: nothing is copied")
    w.answer = True
    ok(w.run(("fs.copy", {"path": str(b), "folder": "nowhere"}))["lines"] == ["I can't find the folder nowhere."], "no such folder")
    # delete, Undo, a taken old name
    old = put("Documents/plan.txt", "first")
    w.index.sync(str(TOP))
    w.run(("fs.delete", {"path": str(old)}))
    ok(not old.exists() and w.r.undo()["lines"] == ["Plan.txt is back from the Recycle Bin."] and old.read_text() == "first", "Undo of delete")
    w.run(("fs.delete", {"path": str(old)}))
    old.write_text("second")
    w.asked.clear()
    w.answer = False
    r = w.r.undo()
    ok(w.asked == ["There is already a file with the name plan.txt at the old place. Should I bring this one back as plan (2).txt?"] and old.read_text() == "second" and not (TOP / "Documents/plan (2).txt").exists(), f"the old name is taken, No: {w.asked} {r['lines']}")
    w.answer = True
    r = w.r.undo()
    ok(old.read_text() == "second" and (TOP / "Documents/plan (2).txt").read_text() == "first", f"Yes: both are there: {r['lines']}")
    # bin.restore
    for i, folder in enumerate(("Documents", "Downloads")):
        f = put(f"{folder}/tickets.txt", folder)
        w.run(("fs.delete", {"path": str(f)}))
    w.asked.clear()
    w.answer = lambda q: 1 if q.get("choices") else True
    r = w.run(("bin.restore", {"query": "tickets"}))
    ok(both(TOP / "Documents/tickets.txt", TOP / "Downloads/tickets.txt") == (True, False) and "deleted" in w.asked[0], f"two fit: exactly the chosen one comes back: {w.asked} {r['lines']}")
    w.answer = True
    r = w.run(("bin.restore", {"query": "tikets", "folder": "Downloads"}))
    ok((TOP / "Downloads/tickets.txt").exists() and (TOP / "Downloads/tickets.txt").read_text() == "Downloads", f"with the folder and a spelling mistake: {r['lines']}")
    ok(w.run(("bin.restore", {"query": "never there"}))["lines"] == ["I can't find never there in the Recycle Bin."], "not in the bin")
    f = put("Documents/deep/lost.txt")
    w.run(("fs.delete", {"path": str(f)}))
    f.parent.rmdir()
    r = w.run(("bin.restore", {"query": "lost"}))
    ok(r["lines"] == ["The old folder does not exist any more."], f"{r['lines']}")
    # pen drive
    real, w.asked[:] = safety.drive_type, []
    safety.drive_type = lambda p: 2
    try:
        r = w.run(("fs.pick", {"query": "plan"}), ("fs.delete", {"path": PATH}))
        ok(r["how"][0] == "refused" and "succeeded" not in r["how"] and r["lines"][0] == safety.SAY["no_bin"] and not w.asked, f"delete on a pen drive: said at the search, no question: {r['lines']} {w.asked}")
    finally:
        safety.drive_type = real
    # what is found
    ok(w.run(("fs.space", {"folder": "usb"}))["lines"] == ["This drive is not connected."] or any(fi.is_usb(d) for d in fi.drives()), "no pen drive")
    r = w.run(("fs.search", {"query": "zzzz"}), ("show.list", {"items": S1 + "items}}"}))
    ok(r["lines"][-1] == "Nothing is there.", f"nothing found: {r['lines']}")
    ok(w.run(("fs.rename", {"path": "C:\\Windows\\win.ini", "name": "x"}))["how"] == ["refused"] and w.run(("fs.move", {"path": str(Path.home().parent / "Public"), "folder": "Documents"}))["how"] == ["refused"], "C: only in the user's own folder")
    ok(w.run(("fs.copy", {"path": str(b), "folder": "C:\\Windows"}))["how"] == ["refused"], "nothing into a system folder")


COMMANDS = ["open the newest pdf in Downloads", "find my resume", "show videos bigger than 1 GB", "move the budget file to Documents", "UNDO", "rename the budget file to budget old", "copy the report to the D drive", "where is the budget file", "how much space is left on D",
            "delete the old report", "UNDO", "delete the old report", "what is in the recycle bin", "bring the old report back from the trash", "move all my files to D"]
PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n4 0 obj<</Length 58>>stream\nBT /F1 14 Tf 20 100 Td (MindSync test, please close me) Tj ET\nendstream endobj\n5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\ntrailer<</Root 1 0 R>>\n"


def commands(w):
    put("Downloads/scan old.pdf", days=9), put("Downloads/MindSync test.pdf").write_bytes(PDF)
    put("Desktop/My_Resume-2026.docx"), put("Downloads/budget 2026.xlsx"), put("Documents/report.docx"), put("Documents/old report.docx", days=30), put("Videos/small.mp4")
    big = put("Videos/holiday film.mp4")
    subprocess.run(["fsutil", "sparse", "setflag", str(big)], capture_output=True)
    os.truncate(big, 1300 * 2 ** 20)                         # it only looks big
    time.sleep(1.5)                                          # the helper program sees the files itself
    w.r.command("open the thing")
    for c in COMMANDS:
        w.asked.clear(), w.told.clear()
        start = time.perf_counter()
        a = w.r.undo() if c == "UNDO" else w.r.command(c)
        ms = round((time.perf_counter() - start) * 1000)
        print(json.dumps({"command": c, "ms": ms, "asked": w.asked, "said": a.get("lines") or a.get("say") or a["question"], "shown": [x.replace(str(TOP), "...") for x in w.told]}, ensure_ascii=False))
    print("files at the end:", sorted(str(f.relative_to(TOP)) for f in TOP.rglob("*") if f.is_file()))


def times(w, tools):
    """10 real runs of each tool, only the tool. Not file.reveal: it opens a window in front of the user"""
    took = {}

    def t(tool, **k):
        x = tools[tool]
        start = time.perf_counter()
        got = x["fn"](**k)
        took.setdefault(tool, []).append((time.perf_counter() - start) * 1000)
        return got
    for i in range(10):
        f = put(f"Documents/time {i}.txt")
        w.index.update(str(f), True)
        t("fs.pick", query=f"time {i}")
        items = t("fs.search", kind="document")["items"]
        t("show.list", items=items)
        t("fs.copy", path=str(f), folder=str(TOP / "Music"), real={})
        new = t("fs.rename", path=str(f), name=f"zebra {i}")["new"]
        new = t("fs.move", path=new, folder=str(TOP / "Pictures"), real={})["new"]
        t("fs.space", folder="D drive")
        tools["fs.delete"]["fn"](path=new)
        t("bin.list")
        found = tools["bin.restore"]["find"](query=f"zebra {i}")
        t("bin.restore", real=found["real"])
    for name, ms in took.items():
        ms.sort()
        print(f"   {name:<12} middle {ms[4]:.1f}  slowest {ms[-1]:.1f} ms  ({len(ms)} runs)")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    make()
    db, tools = BOX / "index/files.db", None
    helper = fi.Helper(db, [TOP])
    index = fi.Index(db, [TOP])

    def build(me):
        return Windows(BOX / "engine", [TOP], me.told.append, index, PLACES).tools
    try:
        helper.start()
        test_index.wait(lambda: index.state("ready"))
        if "--commands" in sys.argv:
            from viper_nlu import CommandModel
            commands(World(build, "engine", CommandModel()))
        else:
            w = World(build, "engine")
            w.index = index
            if "--times" in sys.argv:
                return times(w, build(w))
            same_as_pretend(w)
            rules(w)
            count.end()
    finally:
        helper.stop()
        index.close()
        test_windows.tidy()
    return count.bad


if __name__ == "__main__":
    sys.exit(bool(main()))
