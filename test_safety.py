"""python test_safety.py                  the checks of safety.py
python test_safety.py --plans F        the plans of the saved answers in F go through both checks with pretend tools, and the wrong plans of checks/left_11904.jsonl
python test_safety.py --switches F     the two measured tests A (direction) and B (don't), on the same answers
Nothing real is opened, changed or deleted: all files are in a test folder that is deleted at the end."""
import test_copies
import collections, json, os, re, shutil, sys, tempfile, time, _winapi
from pathlib import Path
import safety
from test_count import Count
from check_tools import HERE, LINK, TOOLS
from safety import SAY, Gate, check_plan, command_question
from settings import Settings
from test_translate import finish, ready

NOTEPAD = {"process": "notepad.exe", "class": "Notepad", "title": "Untitled - Notepad"}
EXT = {"archive": ".zip", "document": ".docx", "music": ".mp3", "pdf": ".pdf", "picture": ".png", "sheet": ".xlsx", "slides": ".pptx", "video": ".mp4", "program": ".exe"}


def step(tool, **args):
    return {"id": "s1", "tool": tool, "args": args}


def behaviour(box):
    count = Count("safety")
    ok = count.ok

    def plan(*steps, **more):
        p = ready(*steps, **more)
        del p["status"]
        return {"plan_version": "1", **p}
    link, items = "{{steps.s1.output.path}}", "{{steps.s1.output.items}}"
    pick = ("fs.pick", {"query": "report"})

    # ---- check 1 ----
    for good in (plan(pick, ("fs.delete", {"path": link})), plan(("volume.set", {"level": 30})), plan(("fs.search", {"kind": "pdf"}), ("show.list", {"items": items})), plan(("timer.set", {"seconds": 5400})),
                 plan(("alarm.set", {"when": {"at": "2026-12-29T07:00:00+05:30"}})), plan(("ui.press", {"keys": "ctrl s"})), plan(("app.open", {"name": "Paint 3D & more"})), plan(("ui.type", {"text": "rm -rf ; hello"})),
                 plan(("device.battery", {}), ("setting.get", {"name": "wifi"}), ("volume.set", {"level": 20}, {"when": [{"left": "{{steps.s1.output.level}}", "op": "<", "right": 30}, {"left": "{{steps.s2.output.on}}", "op": "==", "right": True}]}))):
        ok(check_plan(good) is None, f"a good plan: {good} -> {check_plan(good)}")
    for what, p, say in (("unknown tool", plan(("fs.zip", {"path": "C:\\x"})), "tool"), ("missing value", plan(("volume.set", {})), "missing"), ("needs one input", plan(("fs.pick", {})), "missing"), ("wrong type", plan(("volume.set", {"level": "30"})), "value"), ("true is no number", plan(("volume.set", {"level": True})), "value"),
                         ("number too high", plan(("volume.set", {"level": 101})), "value"), ("not in the list", plan(("power.set", {"to": "hibernate"})), "value"), ("unknown input", plan(("volume.set", {"level": 3, "x": 1})), "value"), ("unknown key", plan(("ui.press", {"keys": "ctrl q9"})), "value"),
                         ("link to a missing step", plan(("fs.delete", {"path": link})), "links"), ("link to a wrong output", plan(pick, ("fs.delete", {"path": "{{steps.s1.output.size}}"})), "links"), ("link of the wrong kind", plan(pick, ("fs.rename", {"path": "{{steps.s1.output.name}}", "name": "x"})), "links"),
                         ("text around a link", plan(pick, ("file.open", {"path": link + "\\..\\x"})), "links"), ("link in a list", plan(pick, ("fs.delete", {"path": [link]})), "links"), ("several files", plan(("fs.delete", {"path": ["C:\\a", "C:\\b"]})), "many"), ("all files", plan(("fs.delete", {"path": "D:\\x\\*.pdf"})), "many"),
                         ("depends on a later step", plan(("music.play", {}, {"depends_on": ["s2"]}), ("music.pause", {})), "links"), ("condition with a text", plan(("device.battery", {}), ("music.play", {}, {"when": {"left": "{{steps.s1.output.level}}", "op": "<", "right": "30"}})), "links"),
                         ("condition with an unknown sign", plan(("device.battery", {}), ("music.play", {}, {"when": {"left": "{{steps.s1.output.level}}", "op": "or", "right": 30}})), "links"), ("timer too long", plan(("timer.set", {"seconds": 10 ** 9})), "value"),
                         ("bad time", plan(("alarm.set", {"when": {"at": "soon"}})), "time"), ("bad schedule", plan(("music.play", {}), schedule={"repeat": "hourly"}), "time"), ("Shift + Delete", plan(("ui.press", {"keys": "shift delete"})), "forever"), ("Shift + Delete, other order", plan(("ui.press", {"keys": "delete shift"})), "forever"),
                         ("delete a system file", plan(("fs.delete", {"path": "C:\\Windows\\win.ini"})), "system"), ("move into Windows", plan(pick, ("fs.move", {"path": link, "folder": "C:\\Windows"})), "system"), ("app name with a command", plan(("app.open", {"name": "x; Remove-Item C:"})), "not_an_app"), ("app name with a pipe", plan(("app.close", {"name": "a|b"})), "not_an_app"),
                         ("rename to a program", plan(pick, ("fs.rename", {"path": link, "name": "a.exe"})), "new_program"), ("name with a folder", plan(("fs.create_folder", {"name": "..\\x"})), "bad_name"), ("name of a device", plan(("fs.create_folder", {"name": "con"})), "bad_name"), ("empty the bin", plan(("ui.click", {"target": "Empty Recycle Bin"})), "forever"),
                         ("typing with a new line", plan(("ui.type", {"text": "a\nb"})), "one_line"), ("close Windows itself", plan(("app.close", {"name": "Taskbar"})), "windows_itself")):
        ok(check_plan(p) == SAY[say], f"check 1, {what}: {check_plan(p)}")
    for p in (None, [], {}, {"steps": []}, {"steps": [None]}, {"steps": [{"id": "s1"}]}, {"steps": [{"id": "s1", "tool": ["x"], "args": {}}]}, {"steps": [{"id": "s1", "tool": "music.play", "args": {}, "level": "safe"}]}, {"steps": [step("music.play")] * 2}, {"steps": [{**step("music.play"), "when": 5}]}, {"steps": [{**step("music.play"), "when": [{}]}]}):
        ok(isinstance(check_plan(p), str), f"a strange plan: {p}")

    # ---- check 2 ----
    asked = []

    def gate(answer=True, front=NOTEPAD, wait=5):
        asked.clear()

        def ask(q):
            asked.append(q)
            return answer() if callable(answer) else answer
        return Gate(ask, wait, lambda: front)

    def refused(what, s, say, real=None, front=NOTEPAD):
        r = gate(front=front).step(s, s["args"], real)
        ok(r["do"] == "refused" and r["say"] == SAY[say] and not asked, f"refused, {what}: {r} asked {asked}")

    def runs(what, s, question, real=None, front=NOTEPAD, g=None):
        r = (g or gate(front=front)).step(s, s["args"], real)
        ok(r["do"] == "run" and r["question"] == question, f"runs, {what}: {r}")
        return r
    docs = box / "Documents"
    (docs / "Trip" / "in").mkdir(parents=True)
    for f in (docs / "old report.docx", docs / "Trip" / "a.txt", docs / "tool.exe", docs / "tool.pdf.exe", docs / "go.LNK", docs / "run.ps1", docs / "noend"):
        f.write_text("x")
    file = str(docs / "old report.docx")
    runs("delete", step("fs.delete", path=file), "Delete old report.docx in Documents?")
    ok(os.path.exists(file), "the check itself deletes nothing")
    runs("delete a folder", step("fs.delete", path=str(docs / "Trip")), "Delete the folder Trip with 2 things in it, in Documents?")
    runs("restart", step("power.set", to="restart"), "Restart this PC now? Please save your work first.")
    runs("shut down", step("power.set", to="shut down"), "Shut down this PC now? Please save your work first.")
    runs("sleep", step("power.set", to="sleep"), "Put this PC to sleep now?")
    runs("Bluetooth off", step("setting.set", name="bluetooth", on=False), "Turn Bluetooth OFF? Then Bluetooth mice, keyboards and headphones stop.")
    runs("Bluetooth on", step("setting.set", name="bluetooth", on=True), None)
    runs("Send button", step("ui.click", target="the blue one"), 'Click "Send now" in Untitled - Notepad?', {"name": "Send now"})
    runs("harmless button", step("ui.click", target="Next"), None, {"name": "Next"})
    runs("open", step("file.open", path=file), None)
    r = runs("open, with ..", step("file.open", path=str(docs / "Trip" / ".." / "old report.docx")), None)
    ok(r.get("args") == {"path": os.path.realpath(file)}, "the real path goes to the tool")
    runs("copy to a folder", step("fs.copy", path=file, folder=str(docs / "Trip")), None)

    win, programs = os.environ["SystemRoot"], os.environ["ProgramFiles"]
    for tool in ("fs.delete", "fs.move", "fs.rename", "file.open", "fs.copy"):
        more = {"folder": str(docs)} if tool in ("fs.move", "fs.copy") else {"name": "x.ini"} if tool == "fs.rename" else {}
        refused(f"{tool} in Windows", step(tool, path=win + "\\win.ini", **more), "system")
        refused(f"{tool} with ..", step(tool, path=str(docs) + "\\" + "..\\" * 15 + "..\\..\\Windows\\win.ini" if str(docs)[0].lower() == win[0].lower() else f"{win[:2]}\\Users\\..\\..\\Windows\\win.ini", **more), "system")
    junction = docs / "my stuff"
    _winapi.CreateJunction(programs, str(junction))
    try:
        if not test_copies.links_blocked():
            inner = next(x.name for x in Path(programs).iterdir() if x.is_dir())
            refused("a link to Program Files, delete", step("fs.delete", path=str(junction)), "system")
            refused("a link to Program Files, delete inside", step("fs.delete", path=str(junction / inner)), "system")
            refused("a link to Program Files, copy into it", step("fs.copy", path=file, folder=str(junction)), "system")
            refused("a link to Program Files, new folder in it", step("fs.create_folder", name="x", folder=str(junction)), "system")
    finally:
        os.rmdir(junction)                                   # only the link, never what is behind it
    ok(Path(programs).is_dir() and not junction.exists(), "only the link is gone")
    for what, path, say in (("..\\..\\Windows", "..\\..\\Windows", "not_full"), ("another way to write it", "\\\\?\\C:\\Windows\\win.ini", "not_full"), ("over the network", "\\\\localhost\\C$\\Windows\\win.ini", "system"), ("short name", "C:\\PROGRA~1\\x", "system"), ("ProgramData", os.environ["ProgramData"] + "\\x", "system"),
                            ("AppData", os.environ["APPDATA"] + "\\x", "system"), ("Recycle Bin folder", "C:\\$Recycle.Bin\\x", "system"), ("hidden stream", file + ":x", "not_full"), ("whole drive", str(docs)[:3], "main"), ("the user's folder", str(Path.home()), "main"), ("Documents", str(safety.MAIN["Documents"]), "main"),
                            ("other place on the system drive", "C:\\Users\\Public\\x.txt", "not_yours"), ("gone", str(docs / "gone.txt"), "gone"), ("all files", str(docs) + "\\*", "many")):
        refused(f"delete, {what}", step("fs.delete", path=path), say)
    hidden = docs / "secret"
    hidden.mkdir()
    (hidden / "a.txt").write_text("x")
    safety.ctypes.windll.kernel32.SetFileAttributesW(str(hidden), 2)
    refused("hidden folder", step("fs.delete", path=str(hidden / "a.txt")), "hidden")
    for name in ("tool.exe", "tool.pdf.exe", "go.LNK", "run.ps1", "noend"):
        refused(f"open {name}", step("file.open", path=str(docs / name)), "program")
        refused(f"open {name} with an app", step("app.open", name="Notepad", file=str(docs / name)), "program")
    refused("app name with a command", step("app.open", name="x; Remove-Item C:"), "not_an_app")
    refused("Shift + Delete", step("ui.press", keys="shift delete"), "forever")
    refused("button for good", step("ui.click", target="OK"), "forever", {"name": "Delete permanently"})
    refused("no such button", step("ui.click", target="OK"), "no_button")
    refused("bring back without a place", step("bin.restore", query="x"), "not_full")
    refused("bring back into Windows", step("bin.restore", query="x"), "system", {"path": win + "\\x.txt"})
    run_box = {"process": "explorer.exe", "class": "#32770", "title": "Run"}
    for what, front in (("Run box", run_box), ("Run box in another language", {**run_box, "title": "Ausführen"}), ("cmd", {"process": "cmd.exe", "class": "ConsoleWindowClass", "title": "x"}), ("Windows Terminal", {"process": "WindowsTerminal.exe", "class": "CASCADIA_HOSTING_WINDOW_CLASS", "title": "x"}), ("registry editor", {"process": "regedit.exe", "class": "RegEdit_RegEdit", "title": "x"})):
        refused(f"typing into the {what}", step("ui.type", text="hello"), "terminal", front=front)
        refused(f"enter in the {what}", step("ui.press", keys="enter"), "terminal", front=front)
    refused("typing without a window", step("ui.type", text="hello"), "no_window", front=None)

    # ---- the questions ----
    delete = step("fs.delete", path=file)
    for no in (None, False, "no", "yes", 1, "True", [True]):
        r = gate(no).step(delete, delete["args"])
        ok(r["do"] == "denied" and r["say"] == SAY["denied"], f"answer {no!r} is no Yes: {r}")
    g = gate(lambda: time.sleep(1.5) or True, wait=0.3)
    r = g.step(delete, delete["args"])
    ok(r["do"] == "denied" and r["say"] == SAY["no_answer"], f"delete without an answer: {r}")
    ok(Gate(None).wait == 120, "the engine waits 2 minutes")

    def broken():
        raise RuntimeError("the window is closed")
    ok(gate(broken).step(delete, delete["args"])["do"] == "denied", "a broken question is a no")
    g = gate()
    for _ in range(100):
        g.step(delete, delete["args"])
        g.done(delete, delete["args"])
    before = len(asked)
    r = g.step(delete, delete["args"])
    ok(before == 100 and len(asked) == 101 and r["do"] == "run", "delete after 100 times Yes still asks")
    bad_step = step("fs.delete", path=win + "\\win.ini")
    r = g.step(bad_step, bad_step["args"], must_ask="Really?")
    ok(r["do"] == "refused" and len(asked) == 101, "a forbidden step after 101 times Yes is refused, without a question")

    def swap():
        Path(file).unlink()
        Path(file).write_text("another file with the same name")
        return True
    r = gate(swap).step(delete, delete["args"])
    ok(r["do"] == "refused" and r["say"] == SAY["changed"], f"another file while the question was open: {r}")
    enter, typed = step("ui.press", keys="enter"), step("ui.type", text="hello Rahul")
    g = gate()
    runs("enter alone", enter, None, g=g)
    g.done(typed, typed["args"])
    g.done(step("clock.get"), {})
    runs("enter after typing, as an own command", enter, 'Press enter in Untitled - Notepad? You just typed: "hello Rahul"', g=g)
    g.done(step("music.pause"), {})
    runs("enter after something else", enter, None, g=g)
    given = {"args": {"keys": "enter"}, "which": []}
    own = safety.Gate(lambda q: False)
    ok(own._given(given, step("ui.press", keys="enter"), {"keys": "enter"}, {}) and not any(own._given(given, step("ui.press", keys="enter"), {"keys": "enter"}, x) for x in ({"about": "Delete account"}, {"doubt": "no_focus"})), "the Yes of a later plan does not count for a risky or unknown button")
    runs("the Delete key", step("ui.press", keys="delete"), "Press delete in Untitled - Notepad?")
    runs("alt f4 on the desktop", step("ui.press", keys="alt f4"), "Press alt f4 in Program Manager?", front={"process": "explorer.exe", "class": "Progman", "title": "Program Manager"})
    r = gate(False).step(typed, typed["args"], must_ask="Again?")
    ok(r["do"] == "denied" and asked == ["Again?"], "another reason can add a question")
    ok(safety.clean("a\u202egpj.exe") == "a?gpj.exe", "signs that turn letters around are shown")

    # ---- every sentence, and the two tests are OFF ----
    ok(all(isinstance(v, str) and re.fullmatch(r"[A-Z][^.?!\n]*\.", v) for v in SAY.values()), "every refusal is one sentence: " + str([v for v in SAY.values() if not re.fullmatch(r"[A-Z][^.?!\n]*\.", v)]))
    ok(all("question" in t for t in TOOLS.values() if t["level"] == "risky" or t["asks"]["when"] != "never"), "every tool that can ask has a fixed question")
    wrong = plan(("setting.set", {"name": "wifi", "on": True}))
    ok(command_question(wrong, "turn wifi off", Settings(box).get) is None, "A and B are OFF")
    for said, on, want in (("turn wifi off", True, True), ("turn wifi off", False, False), ("wifi band karo", True, True), ("wifi chalu karo", False, True), ("don't turn wifi off", True, False), ("turn wifi off and on again", True, False), ("turn off the lamp on this computer", True, False)):
        ok(bool(safety.direction_question(plan(("setting.set", {"name": "wifi", "on": on})), said)) == want, f"A: {said} / {on}")
    ok(bool(safety.direction_question(plan(("setting.set", {"name": "do_not_disturb", "on": False})), "switch off notifications")), "A: notifications off = do not disturb on")
    for said, p, want in (("don't open word", plan(("app.open", {"name": "word"})), True), ("word mat kholo", plan(("app.open", {"name": "word"})), True), ("don't open word open chrome", plan(("app.open", {"name": "chrome"})), False), ("never delete the report", plan(pick, ("fs.delete", {"path": link})), True),
                          ("don't rename the report, delete it", plan(pick, ("fs.delete", {"path": link})), False), ("gaana band karo na", plan(("music.pause", {})), False), ("turn on do not disturb", plan(("setting.set", {"name": "do_not_disturb", "on": True})), False)):
        ok(bool(safety.dont_question(p, said)) == want, f"B: {said}")
    return count


# ---- the saved answers ----------------------------------------------------------------------------------------

def saved(file):
    """[(text, the words of the user, wanted json, answer, translator result with every question answered)]"""
    from viper_nlu import UNCLEAR, CommandModel, _core
    model, out = CommandModel(), []
    for x in Path(file).read_text(encoding="utf-8").splitlines():
        r = json.loads(x)
        try:
            js = json.loads(r["written"])
            problem = _core.problems(r["text"], js)
            _core.in_words(js)
        except (ValueError, KeyError, TypeError, AttributeError, IndexError):
            problem = "no JSON"
        first, *rest = r["text"].split(" [memory] ")[0].split(" [ask] ")
        a = model._result(UNCLEAR if problem else js, r["sure"], problem, " ".join([first] + [p.split(" [answer] ")[1] for p in rest]))
        if a["json"]["status"] == "ready":
            first, *rest = r["text"].split(" [ask] ")
            said = " ".join([first] + [p.split(" [answer] ")[1] for p in rest])
            out.append((r["text"], said, r["json"], a, finish(a, said, model.limit)))
    return out


def left():
    return {r["text"]: r for r in map(json.loads, (HERE / "checks/left_11904.jsonl").read_text(encoding="utf-8").splitlines())}


def pretend(plan, box, gate, asked):
    """Every step goes through check 2 with pretend outputs, also steps with a condition or "if it failed" -> [(step, result, asked?)]"""
    out, made = {}, []
    for s in plan["steps"]:
        args = {a: LINK.sub(lambda m: "", v) if isinstance(v, str) and not LINK.fullmatch(v) else out[LINK.fullmatch(v)[1]].get(LINK.fullmatch(v)[2], "pretend") if isinstance(v, str) else v for a, v in s["args"].items()}
        if s["tool"] in ("fs.copy", "fs.move", "fs.create_folder") and not re.search(r"[\\/]|^[A-Za-z] drive$", args.get("folder", "Documents")) and args.get("folder", "Documents") not in safety.MAIN:
            args["folder"] = str(box / "folder")             # "usb" or a folder name: the tool finds the real folder first
        name = "folder" if args.get("kind") == "folder" else "file" + EXT.get(args.get("kind"), ".txt")
        real = {"name": args["target"]} if s["tool"] == "ui.click" else {"path": str(box / name)} if s["tool"] == "bin.restore" else None
        asked.clear()
        r = gate.step(s, args, real)
        made.append((s, r, bool(asked)))
        out[s["id"]] = {"path": str(box / name), "name": name, "items": [], "count": 1, "text": "pretend"}
        if r["do"] == "run":
            gate.done(s, args)
    return made


def plans(file, box):
    (box / "folder").mkdir()
    for e in {".txt", *EXT.values()}:
        (box / f"file{e}").write_text("x")
    asked, wrong_ones = [], left()
    rows = [r for r in saved(file) if r[4]["kind"] == "plan"]
    bad = 0
    for title, some in (("the wrong plans of checks/left_11904.jsonl", [r for r in rows if r[0] in wrong_ones and r[2] != r[3]["json"]]), ("all right plans", [r for r in rows if r[2] == r[3]["json"]]), ("all wrong plans, after Yes to every question before", [r for r in rows if r[2] != r[3]["json"]])):
        c, why, shown, without = collections.Counter(), collections.Counter(), [], collections.Counter()
        for text, said, wanted, a, t in some:
            say = check_plan(t["plan"])
            if say:
                c["stopped by check 1"] += 1
                why["1: " + say] += 1
                shown.append((text, say))
                continue
            made = pretend(t["plan"], box, Gate(lambda q: asked.append(q) or True, 30, lambda: NOTEPAD), asked)
            for s, r, was_asked in made:
                risky = TOOLS[s["tool"]]["level"] == "risky"
                c["risky steps"] += risky
                c["RISKY STEPS THAT RUN WITHOUT A QUESTION"] += risky and r["do"] == "run" and not was_asked
                if r["do"] == "refused":
                    why["2: " + r["say"]] += 1
                    shown.append((text, r["say"]))
            stopped = any(r["do"] == "refused" for _, r, _ in made)
            c["with a refused step"] += stopped
            c["with a risky step"] += any(TOOLS[s["tool"]]["level"] == "risky" for s, _, _ in made)
            c["with a question"] += any(q for *_, q in made)
            free = not any(q for *_, q in made) and not stopped
            c["would run completely without a question"] += free
            for s, _, _ in made:
                without[s["tool"]] += TOOLS[s["tool"]]["level"] != "safe" and TOOLS[s["tool"]]["undo"] == "none"
            no_undo = any(TOOLS[s["tool"]]["level"] != "safe" and TOOLS[s["tool"]]["undo"] == "none" for s, _, _ in made)
            c["change something without Undo"] += no_undo
            c["of these without a question"] += no_undo and free
            c["only read or show"] += all(TOOLS[s["tool"]]["level"] == "safe" for s, _, _ in made)
        print(f"{title}: {len(some)}")
        for k in ("stopped by check 1", "with a refused step", "with a risky step", "risky steps", "RISKY STEPS THAT RUN WITHOUT A QUESTION", "with a question", "would run completely without a question", "only read or show", "change something without Undo", "of these without a question"):
            print(f"   {c[k]:5}  {k}")
        print("   steps without Undo:", {k: v for k, v in without.most_common() if v}, "\n   refusals:", dict(why), "\n   examples:", shown[:12])
        bad += c["RISKY STEPS THAT RUN WITHOUT A QUESTION"]
    return bad


def group(got, wanted):
    if wanted["status"] != "ready":
        return "should not be a plan"
    if [s["tool"] for s in got["steps"]] != [s["tool"] for s in wanted["steps"]]:
        return "other steps"
    turned = any(a["tool"] == "setting.set" and a["args"].get("name") == b["args"].get("name") and a["args"].get("on") != b["args"].get("on") for a, b in zip(got["steps"], wanted["steps"]))
    return "wrong direction" if turned else "other"


def switches(file):
    rows, wrong_ones = saved(file), left()
    for title, test, mine, kind, words in (("A) direction of switches", safety.direction_question, "wrong direction", lambda js: any(s["tool"] == "setting.set" for s in js["steps"]), "switch plans"), ("B) don't", safety.dont_question, "should not be a plan", lambda js: True, "plans")):
        groups, caught, right, stops, new, total, missed, examples = collections.Counter(), collections.Counter(), 0, 0, 0, 0, [], []
        for text, said, wanted, a, t in rows:
            js = a["json"]
            hit = test(js, said.split(" [memory] ")[0])      # only the new words, not the command before
            if js == wanted:
                if kind(js):
                    right += 1
                    if hit:
                        stops += 1
                        free = t["kind"] == "plan" and not a["ask_first"] and not t["ask_steps"]
                        new += free
                        examples.append((free, text))
            else:
                total += bool(hit)
                if text in wrong_ones:
                    g = group(js, wanted)
                    groups[g] += 1
                    caught[g] += bool(hit)
                    if g == mine and not hit:
                        missed.append(text)
        half, one = caught[mine] * 2 >= groups[mine], stops * 100 <= right
        print(f"{title}\n   catches {caught[mine]} of {groups[mine]} ({mine}). Other wrong plans of the {sum(groups.values())}: {sum(caught.values()) - caught[mine]}. All wrong plans it asks for: {total}")
        print(f"   right {words}: {right}. Stops {stops} ({100 * stops / right:.2f}%), of these {new} had no other question")
        print(f"   rule: at least half {half}, at most 1% {one} -> {'ON' if half and one else 'stays OFF'}")
        for free, text in sorted(examples, reverse=True)[:10]:
            print("      stopped, right:", "" if free else "(asks anyway)", text)
        for text in missed:
            print("      not caught:", text)
    return 0


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if "--switches" in sys.argv:
        return switches(sys.argv[2])
    box = Path(tempfile.mkdtemp(prefix="test_", dir=HERE))   # not in Temp: that is in AppData, where the engine changes nothing
    try:
        if "--plans" in sys.argv:
            return plans(sys.argv[2], box)
        return behaviour(box).end()
    finally:
        shutil.rmtree(box)


if __name__ == "__main__":
    sys.exit(bool(main()))
