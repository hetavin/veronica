"""The move of the old data to AppData, and the locked files. Only in a test folder, and in an own place of the registry"""
import json, os, shutil, sys, tempfile, winreg
from pathlib import Path
import home, private, rings, test_copies, win
from test_count import Count

test_copies.guard()
count = Count("home")
ok = count.ok
KEY = r"Software\MindSync test\Run"


def fill(old):
    for f, text in {"settings.json": json.dumps({"about": "x", "a": {}, "b": {}}), "engine/commands.jsonl": "{}\n{}\n{}\n", "engine/runs/r1.json": "{}", "engine/runs/r2.json": "{}", "engine/later/l1.json": "{}",
                    "engine/notes.json": json.dumps({"notes": [{"text": "a"}, {"text": "b"}]}, ensure_ascii=False), "index/files.db": "x" * 9000, "log.txt": "ü"}.items():
        (old / f).parent.mkdir(parents=True, exist_ok=True)
        (old / f).write_text(text, encoding="utf-8")


def item(command):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY) as k:
        winreg.SetValueEx(k, "MindSync", 0, winreg.REG_SZ, command)


def test(box):
    old, new = box / "engine folder/data", box / "local/MindSync"
    fill(old), new.parent.mkdir()
    item(f'"{old.parent}\\venv\\Scripts\\pythonw.exe" "{old.parent}\\window.py" --hidden')
    ok(home.old_folder(KEY) == old, f"the old folder is known from the start at sign-in: {home.old_folder(KEY)}")
    ok(home.can_move(old, new), "it can be moved")
    before = home._files(old)
    # ---- a file that another program holds: nothing is lost and nothing is there twice ----
    with open(old / "index/files.db"):
        try:
            home.move_old(old, new, KEY)
            ok(False, "a file in use")
        except OSError:
            ok(home._files(old) == before and not new.exists(), "a file in use: nothing is changed")
    # ---- the disk writes something else than it should ----
    real = home.shutil.copytree
    home.shutil.copytree = lambda a, b, *c, **d: (real(a, b, *c, **d), (Path(b) / "log.txt").exists() and (Path(b) / "log.txt").write_text("z"))
    try:
        home.move_old(old, new, KEY)
        ok(False, "a different file")
    except OSError:
        ok(home._files(old) == before and not new.exists() and not list(new.parent.iterdir()), "a wrong copy: nothing is changed")
    finally:
        home.shutil.copytree = real
    (new.parent / "MindSync.new").mkdir()                    # from a crash
    m = home.move_old(old, new, KEY)
    now = home._files(new)
    now.pop("moved.json")
    ok(now == before and home._files(Path(m["copy"])) == before and not old.exists(), "every file is the same at the new place and in the copy")
    ok(m["what"] == {"saved commands": 3, "finished runs": 2, "later plans": 1, "notes": 2, "settings": 2, "file index": 1} and m["files"] == 8, f"what moved: {m['what']}")
    ok(home.old_folder(KEY) is None, "the old version does not start at sign-in any more")
    ok(m["copy"] in home.moved_text(m) and "2 notes" in home.moved_text(m), home.moved_text(m).replace("\n", " | "))
    fill(old)
    ok(not home.can_move(old, new), "a second start never moves over new data")
    ok(not home.can_move(None, new) and not home.can_move(box / "no", box / "x") and not home.can_move(old, old), "nothing to move")
    item('"C:\\x\\MindSync.exe" --hidden')
    ok(home.old_folder(KEY) is None, "the sign-in start of the installed program is not an old version")
    event = win.only_one("MindSync test home")
    ok(event and win.is_running("MindSync test home") and not win.is_running("MindSync test nobody"), "a running old version is seen")
    # ---- locked files ----
    rec = {"id": "x", "status": "done", "number": 5, "plan": {"steps": [{"id": "s1", "tool": "fs.delete", "args": {"path": "C:\\secret.txt"}}]}}
    x = private.locked(rec)
    ok(private.opened(x) == rec and "secret" not in json.dumps(x) and set(x) == {"id", "status", "number", "locked"}, "locked and open again")
    ok(private.opened(rec) == rec and private.opened({"locked": "bm8="}) is None and private.opened(None) is None, "old files open too, a broken one is no crash")
    ok(home.command("file_index.py", "a") == [sys.executable, str(home.HERE / "file_index.py"), "a"], "the source code version starts the .py file")
    home.FROZEN = True
    try:
        ok(home.command("file_index.py", "a") == [sys.executable, "--file_index", "a"] and rings.start_command() == f'"{sys.executable}" --hidden', "the installed one starts itself")
    finally:
        home.FROZEN = False


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    box = Path(tempfile.mkdtemp(prefix="test_", dir=home.HERE))
    try:
        test(box)
        return count.end()
    finally:
        shutil.rmtree(box, ignore_errors=True)
        for x in (KEY, KEY.rpartition("\\")[0]):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, x)
            except OSError:
                pass


if __name__ == "__main__":
    sys.exit(bool(main()))
