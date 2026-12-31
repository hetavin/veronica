"""Every rule of ENGINE_RULES.md: is it still in the code, and does it work? Pretend tools only, in a test folder that is deleted at the end.     python test_rules.py
The other test files test more cases. The table "rule, where in the code, which test" is in ENGINE_PROGRESS.md"""
import ast, inspect, json, os, re, shutil, subprocess, sys, tempfile, time, _winapi
from datetime import timedelta
from pathlib import Path
import core, engine, old_window, private, runner, safety, settings, test_copies, ui, win, window, windows_tools
from check_tools import HERE, TOOLS
from safety import SAY, Gate, look
from test_count import Count
from test_runner import NOTEPAD, PATH, World
from test_translate import Script, ready, says

count = Count("rules")
ok = count.ok
CODE = {p.name: ast.parse(p.read_text(encoding="utf-8")) for p in HERE.glob("*.py") if not p.name.startswith("test") and p.name not in ("check_all.py", "make_installer.py")}
DELETE = [("fs.pick", {"query": "old"}), ("fs.delete", {"path": PATH})]


def name(node):
    """x.y.z() -> "x.y.z" """
    return ast.unparse(node.func) if isinstance(node, ast.Call) else ""


def places(test):
    """{(file, function)} where test(node) is true"""
    out = set()

    def go(node, file, inside):
        if isinstance(node, (ast.FunctionDef, ast.Lambda)) and hasattr(node, "name"):
            inside = node.name
        if test(node):
            out.add((file, inside))
        for x in ast.iter_child_nodes(node):
            go(x, file, inside)
    for file, tree in CODE.items():
        go(tree, file, "")
    return out


def raises(fn, sentence):
    try:
        fn()
    except safety.Refused as e:
        return e.args[0] == sentence
    return False


def rule_a(box):
    """The model only proposes. The engine decides"""
    ran = places(lambda n: isinstance(n, ast.Call) and isinstance(n.func, ast.Subscript) and ast.unparse(n.func.slice) == "'fn'")
    ok({f for f, _ in ran} == {"engine.py"} and len(ran) == 2, f"only the engine calls a tool: {ran}")
    ok(all(TOOLS[x]["level"] == "safe" for x in ("fs.pick", "fs.search")), "looking for the file of a later plan changes nothing")
    for bad in (ready(("shell.run", {"text": "x"})), ready(("fs.delete", {"path": r"C:\Windows\notepad.exe"})), ready(("volume.set", {"level": 500}))):
        w = World(box, model=Script(says(bad, sure=1.0)))
        r = w.r.command(r"do it with C:\Windows\notepad.exe")
        ok(r["kind"] in ("refused", "nothing") and not w.asked and not w.e._list(), f"the model is sure, the engine says no: {r}")
    ok(not places(lambda n: isinstance(n, (ast.Import, ast.ImportFrom)) and re.search(r"command_model|command_json|understand", ast.unparse(n))), "the model comes only from the package")


def rule_b(box):
    """Nothing runs before two checks: the whole plan, then each step with its real values"""
    seen, w = [], World(box)
    whole, one, tool = safety.check_plan, w.e.gate.step, w.p.tools["app.open"]["fn"]
    safety.check_plan = lambda p: seen.append("plan") or whole(p)
    w.e.gate.step = lambda *a, **k: seen.append("step") or one(*a, **k)
    w.instead("app.open", fn=lambda **a: seen.append("tool") or tool(**a))
    try:
        w.run(("app.open", {"name": "word"}), ("app.open", {"name": "excel"}))
        ok(seen == ["plan", "step", "tool", "step", "tool"], f"the order: {seen}")
        seen.clear()
        safety.check_plan = lambda p: SAY["system"]
        try:
            w.run(("app.open", {"name": "word"}))
        except engine.PlanError as e:
            seen.append(e.say)
        ok(seen == [SAY["system"]], f"check 1 says no: {seen}")
        seen.clear()
        safety.check_plan = whole
        w.e.gate.step = lambda *a, **k: {"do": "refused", "say": SAY["system"], "question": None, "not_there": False}
        r = w.run(("app.open", {"name": "word"}))
        ok(not seen and r["how"] == ["refused"], f"check 2 says no: {seen} {r['how']}")
    finally:
        safety.check_plan = whole


def rule_c(box):
    """Four levels: safe, change, risky, forbidden"""
    ok({t["level"] for t in TOOLS.values()} == {"safe", "change", "risky"}, "the levels of the tools")
    ok({n for n, t in TOOLS.items() if t["level"] == "risky"} == {"fs.delete", "power.set"}, "delete, and restart, shut down and sleep are risky")
    ok(all(t["asks"]["when"] == "always" for t in TOOLS.values() if t["level"] == "risky"), "risky always asks")
    w = World(box, answer=False)
    r = w.run(*DELETE)
    ok(w.asked == ["Delete old.txt in files?"] and r["how"] == ["succeeded", "denied"] and (w.p.box / "old.txt").exists(), f"delete asks with the real name: {w.asked} {r['how']}")
    for to in ("restart", "shut down", "sleep"):
        w = World(box, answer=False)
        w.instead("power.set", fn=lambda to: ok(False, "power without a Yes"))
        r = w.run(("power.set", {"to": to}))
        ok(len(w.asked) == 1 and r["how"] == ["denied"], f"{to} asks: {w.asked}")
    w = World(box)
    ok(w.run(("volume.set", {"level": 7}))["how"] == ["succeeded"] and not w.asked and w.e.last(), "a change runs and keeps a way back")
    for path, say in ((r"C:\Windows\notepad.exe", "system"), (r"C:\*.txt", "many"), (str(w.p.box) + "\\*", "many")):
        w.asked.clear()
        try:
            w.run(("fs.delete", {"path": path}))
            ok(False, f"forbidden: {path}")
        except engine.PlanError as e:
            ok(e.say == SAY[say] and not w.asked, f"forbidden has a sentence and no question: {path} {e.say}")
    asked = []
    program = w.p.box / "setup.exe"
    program.write_text("this is no program")
    r = Gate(lambda q: asked.append(q) or True, 5, lambda: NOTEPAD).step({"id": "s1", "tool": "file.open", "args": {}}, {"path": str(program)}, must_ask="Really?")
    ok(r["do"] == "refused" and r["say"] == SAY["program"] and not asked, f"a program from a file never starts, also not after a Yes: {r}")


def buttons(box):
    """Added to rule c: a button with a risky word asks, also inside of a longer name"""
    risky = TOOLS["ui.click"]["asks"]["only_if"][0]["real_name_has"]
    ok(all(x in risky for x in ("send", "pay", "buy", "submit", "order", "delete", "remove", "confirm", "uninstall")), f"the words of the rule are in the list: {risky}")
    for word in risky:
        for real in (word.capitalize(), f"{word} now", f"please {word.upper()} it"):
            q = look({"id": "s1", "tool": "ui.click", "args": {}}, {"target": "ok"}, {"name": real}, NOTEPAD, None)[1]
            ok(q and real in q, f"the button {real}: {q}")
    ok(look({"id": "s1", "tool": "ui.click", "args": {}}, {"target": "bold"}, {"name": "Bold"}, NOTEPAD, None)[1] is None, "the button Bold does not ask")


def rule_d(box):
    """No answer in 2 minutes means no"""
    first = lambda fn, what: inspect.signature(fn).parameters[what].default
    ok([window.WAIT, first(engine.Engine, "wait"), first(runner.Runner, "wait"), first(Gate, "wait"), first(window.App, "wait")] == [120] * 5, "2 minutes, everywhere")
    w = World(box, answer=lambda q: time.sleep(1.5) or True, wait=0.3)
    start = time.time()
    r = w.run(*DELETE)
    ok(r["how"] == ["succeeded", "denied"] and time.time() - start < 1.2 and (w.p.box / "old.txt").exists(), f"no answer: {r['how']}")
    time.sleep(1.5)
    ok((w.p.box / "old.txt").exists(), "a Yes that comes too late does nothing")
    ok("wait" not in str(sorted(settings.ALL)) and "answer" not in str(sorted(settings.ALL)), "the 2 minutes are no setting")


def rule_e(box):
    """Delete always means Recycle Bin"""
    kill = ("unlink", "remove", "rmtree", "rmdir", "DeleteFileW", "RemoveDirectoryW", "MoveFileExW")
    found = {(f, i) for f, i in places(lambda n: isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in kill and not (n.func.attr == "remove" and "list" in ast.unparse(n.func)))}
    known = {("engine.py", "clean"), ("runner.py", "_end"), ("runner.py", "forget_history"), ("runner.py", "start")}                 # own files of Veronica
    mine = {x for x in found if x[0] in ("windows_tools.py", "win.py", "ui.py", "switches.py", "safety.py")}
    ok(known <= found and mine == GONE, f"only these places delete anything: {sorted(found)}")
    flags, real = [], win.shell32.SHFileOperationW
    win.shell32.__dict__["SHFileOperationW"] = lambda op: flags.append((op._obj.what, op._obj.flags)) or 0
    try:
        win.recycle(box / "nothing.txt")
    finally:
        win.shell32.__dict__["SHFileOperationW"] = real
    ok(len(flags) == 1 and flags[0][0] == 3 and flags[0][1] & 0x40 and flags[0][1] & 0x4000, f"with Undo, and Windows warns before it would delete for good: {flags}")
    ok(raises(lambda: look({"id": "s1", "tool": "ui.press", "args": {}}, {"keys": "shift delete"}, {}, NOTEPAD, None), SAY["forever"]), "shift + delete is refused")


# the half copy that was made just now, the information file of a thing that was taken out of the Recycle Bin, and moving (it fails if the new name is taken)
GONE = {("windows_tools.py", "_sweep"), ("windows_tools.py", "bin_restore"), ("win.py", "move_file")}


def rule_f(box):
    """Find everywhere, change only the user's own files. Also not through a link or ".." """
    files = Path(tempfile.mkdtemp(dir=box))
    _winapi.CreateJunction(r"C:\Windows", str(files / "holiday"))
    up = "\\".join([str(files)] + [".."] * 12 + ["Windows"])
    for path in (r"C:\Windows\win.ini", *([] if test_copies.links_blocked() else [str(files / "holiday" / "win.ini")]), up + r"\win.ini", r"C:\Program Files\desktop.ini", r"C:\ProgramData\x.txt"):
        for tool, more in (("fs.delete", {}), ("fs.move", {"folder": "Documents"}), ("fs.rename", {"name": "x.txt"})):
            ok(raises(lambda: look({"id": "s1", "tool": tool, "args": {}}, {"path": path, **more}, {}, NOTEPAD, None), SAY["system"]), f"{tool} {path}")
    mine = files / "mine.txt"
    mine.write_text("x")
    ok(look({"id": "s1", "tool": "fs.rename", "args": {}}, {"path": str(mine), "name": "new.txt"}, {}, NOTEPAD, None)[0]["path"] == str(mine), "an own file is fine")
    os.rmdir(files / "holiday")


def rule_g(box):
    """A changing step is never repeated by itself. It is saved before"""
    change = [n for n, t in TOOLS.items() if t["level"] != "safe"]
    ok(len(change) > 25, f"{len(change)} tools change something")
    calls, w = [], World(box)

    def breaks(**a):
        run = private.read(next((w.e.dir / "runs").glob("*.json")))
        calls.append(run["steps"]["s1"]["status"])
        raise OSError(5, "in the middle")
    w.instead("app.open", fn=breaks)
    r = w.run(("app.open", {"name": "word"}), ("app.open", {"name": "excel"}, {"run_if_failed": ["s1"]}))
    ok(calls == ["running"], f"called once, and it was on the disk before: {calls}")
    ok(r["how"] == ["maybe_done", "maybe_done"], f"also no backup: {r['how']}")


def rule_h(box):
    """The words of the user never go into a terminal"""
    run = places(lambda n: name(n).startswith(("subprocess.", "os.system", "os.popen", "os.spawn", "os.exec", "os.startfile")))
    run = {x for x in run if not x[0].startswith("make_")}   # they build the installers, they are no part of Veronica
    mac = {("mac.py", "tool"), ("mac_rings.py", "play"), ("mac_switches.py", "read")}
    ok(run == {("file_index.py", "start"), ("win.py", "list_apps"), ("win.py", "power_off")} | mac, f"only 3 places on Windows and 3 on a Mac start another program: {run}")
    ok(isinstance(win.LIST_APPS, str) and not places(lambda n: isinstance(n, ast.Assign) and "LIST_APPS" in ast.unparse(n.targets[0]) and not isinstance(n.value, ast.Constant)), "the text for PowerShell is fixed")
    ok(not inspect.signature(win.list_apps).parameters, "and nothing can be given to it")
    ok(not places(lambda n: isinstance(n, ast.keyword) and n.arg == "shell"), "no shell=True")
    for front in ({"process": "cmd.exe", "class": "ConsoleWindowClass"}, {"process": "powershell.exe", "class": "x"}, {"process": "WindowsTerminal.exe", "class": "CASCADIA_HOSTING_WINDOW_CLASS"}, {"process": "regedit.exe", "class": "x"}, {"process": "explorer.exe", "class": "#32770"}):
        for tool, args in (("ui.type", {"text": "dir"}), ("ui.press", {"keys": "enter"})):
            ok(raises(lambda: look({"id": "s1", "tool": tool, "args": {}}, args, {}, {"title": "", **front}, None), SAY["terminal"]), f"{tool} in {front}")
    for x in ("cmd /c dir", "$(calc)", "a|b", "`calc`"):
        ok(raises(lambda: look({"id": "s1", "tool": "app.open", "args": {}}, {"name": x}, {}, NOTEPAD, None), SAY["not_an_app"]), f"no app: {x}")


def rule_i(box):
    """No picture of the screen, only when the user asks for a screenshot. Nobody looks at it"""
    ok(places(lambda n: name(n).endswith(".BitBlt")) == {("win.py", "picture"), ("win.py", "take")} and places(lambda n: name(n) == "win.picture") == {("windows_tools.py", "screen_capture")}, "two places make a picture: the screenshot of the user, and the glass")
    ok(places(lambda n: name(n) == "win.Behind") == {("window.py", "__init__")}, "only the window looks behind itself, for its glass")
    ok({f for f, _ in places(lambda n: isinstance(n, (ast.Import, ast.ImportFrom)) and re.search(r"\b(PIL|cv2|numpy|pytesseract|mss|pyautogui)\b", ast.unparse(n)))} <= {"water.py"}, "nothing that could read a picture, only the drawing of the glass")
    ok(set(TOOLS["screen.capture"]["outputs"]) == {"path"}, f"the tool gives back only the place of the file: {TOOLS['screen.capture']['outputs']}")
    ok("IUIAutomation" in inspect.getsource(ui) or "{ff48dba4-60ef-4201-aa87-54103eef594e}" in inspect.getsource(ui), "buttons are found by their names")


def rule_j(box):
    """Windows first"""
    r = subprocess.run([sys.executable, "-c", "import sys; sys.platform = 'linux'; import win"], capture_output=True, text=True, cwd=HERE, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    ok(r.returncode == 1 and r.stderr.strip() == "Veronica works only on Windows.", f"on another system one sentence: {r.stderr[-200:]}")


def added(box):
    """Rules that came later, with the yes of the user"""
    w = World(box, answer=False)
    r = w.run(("ui.type", {"text": "hello"}), ("ui.press", {"keys": "enter"}))
    ok(len(w.asked) == 1 and r["how"] == ["succeeded", "denied"], f"enter right after typing asks: {w.asked}")
    w.asked.clear()
    ok(w.run(("ui.press", {"keys": "enter"}))["how"] == ["denied"] and len(w.asked) == 1, "also as the next command")
    w = World(box, answer=False, model=Script(says(ready(("app.open", {"name": "word"})), ask_first=True)))
    a = w.r.command("open word")
    ok(a["kind"] == "question" or w.asked, f"ask_first of the model always asks: {a}")
    w = World(box, model=Script(says(ready(("volume.change", {"by": 10}))), says(ready(("volume.change", {"by": 9})))))
    a = w.r.command("turn the volume up by 9")
    ok(a["kind"] == "question", f"another number than the user said asks: {a}")
    w.r.give_up()
    ok(w.r.command("turn the volume up by 9")["kind"] == "done", "the right number does not ask")
    ok(core.FULL == ("yes", "haan") and core.READ == 1000 and "y" not in core.FULL, "a risky step needs the full word, after 1 second")
    everything = inspect.getsource(core) + inspect.getsource(window) + inspect.getsource(old_window)
    ok(not re.search(r"answer\([^()]*, True\)|reply\(.yes.\)", everything.replace(inspect.getsource(core.Core.type_answer), "")), "no other place says Yes than the typed answer")
    ok("self.letter = m.wParam == 0x1B or self.app.counts(m.time, win.real_key())" in inspect.getsource(window.Glass.nativeEvent) and window.App.checks_keys and not old_window.App.checks_keys, "every key is checked before it counts. The old window can't check, so it can't approve")
    net = places(lambda n: isinstance(n, (ast.Import, ast.ImportFrom)) and re.search(r"\b(socket|urllib|http|requests|ssl|ftplib|smtplib|asyncio|webbrowser)\b", ast.unparse(n)) or isinstance(n, ast.Constant) and isinstance(n.value, str) and re.fullmatch(r"(?i)(winhttp|wininet|ws2_32)(\.dll)?", n.value))
    ok(not net, f"Veronica itself never uses the internet: {net}")
    start = {n: x[0] for n, x in settings.ALL.items()}
    ok((start["close_office"], start["reminder_text"], start["late_minutes"], start["keep_days"], start["ask_opposite"], start["ask_dont"], start["alarm_minutes"], start["timer_minutes"]) == (True, True, 15, 30, False, False, 5, 1), f"the start values of the settings: {start}")
    office = inspect.getsource(windows_tools.Windows._office_close)
    ok('!= "Microsoft Office Activation Wizard"' in office and '== "Close"' in office and office.count("press_it") == 1, "only the activation window of Office, only Close")
    for late, asks in ((14, 0), (16, 1)):
        w = World(box)
        at = {"at": (w.now + timedelta(hours=1)).isoformat()}
        w.run(("app.open", {"name": "word"}), schedule=at)
        w.now += timedelta(hours=1, minutes=late)
        w.r.tick()
        ok(len(w.asked) == asks, f"{late} minutes late: asked {w.asked}")
    ok(test_copies.real and win.power_off is not test_copies.real["power"], "tests can never restart or shut down this PC")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    test_copies.guard()
    box = Path(tempfile.mkdtemp(prefix="test_", dir=HERE))
    try:
        for test in (rule_a, rule_b, rule_c, buttons, rule_d, rule_e, rule_f, rule_g, rule_h, rule_i, rule_j, added):
            before = count.bad
            test(box)
            print(f"{'ok   ' if count.bad == before else 'WRONG'} {test.__name__}: {test.__doc__.strip()}")
        return count.end()
    finally:
        for x in box.iterdir():                              # first the link, so nothing behind it can be touched
            if os.path.lexists(x / "holiday"):
                os.rmdir(x / "holiday")
        shutil.rmtree(box, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(bool(main()))
