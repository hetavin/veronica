"""The move of the old data to AppData, and the locked files. Only in a test folder, and in an own place of the registry"""
import json, os, shutil, sys, tempfile
from pathlib import Path
import home, private, rings, test_copies, win
from test_count import Count

test_copies.guard()
count = Count("home")
ok = count.ok


def fill(old):
    for f, text in {"settings.json": json.dumps({"about": "x", "a": {}, "b": {}}), "engine/commands.jsonl": "{}\n{}\n{}\n", "engine/runs/r1.json": "{}", "engine/runs/r2.json": "{}", "engine/later/l1.json": "{}",
                    "engine/notes.json": json.dumps({"notes": [{"text": "a"}, {"text": "b"}]}, ensure_ascii=False), "index/files.db": "x" * 9000, "log.txt": "ü"}.items():
        (old / f).parent.mkdir(parents=True, exist_ok=True)
        (old / f).write_text(text, encoding="utf-8")


def test(box):
    old, new = box / "local" / home.OLD_NAME, box / "local/Veronica"
    fill(old)
    ok(home.OLD_DATA.name == home.OLD_NAME != "Veronica" and home.OLD_DATA.parent == Path(os.environ["LOCALAPPDATA"]), f"the data of the old name is looked for: {home.OLD_DATA.name}")
    ok(home.event_name(old, home.OLD_NAME) != home.event_name(old), "a running program of the old name is found by its own name")
    ok(home.can_move(old, new), "it can be moved")
    before = home._files(old)
    # ---- a file that another program holds: nothing is lost and nothing is there twice ----
    with open(old / "index/files.db"):
        try:
            home.move_old(old, new)
            ok(False, "a file in use")
        except OSError:
            ok(home._files(old) == before and not new.exists(), "a file in use: nothing is changed")
    # ---- the disk writes something else than it should ----
    real = home.shutil.copytree
    home.shutil.copytree = lambda a, b, *c, **d: (real(a, b, *c, **d), (Path(b) / "log.txt").exists() and (Path(b) / "log.txt").write_text("z"))
    try:
        home.move_old(old, new)
        ok(False, "a different file")
    except OSError:
        ok(home._files(old) == before and not new.exists() and list(new.parent.iterdir()) == [old], "a wrong copy: nothing is changed")
    finally:
        home.shutil.copytree = real
    (new.parent / "Veronica.new").mkdir()                    # from a crash
    m = home.move_old(old, new)
    now = home._files(new)
    now.pop("moved.json")
    ok(now == before and home._files(Path(m["copy"])) == before and not old.exists(), "every file is the same at the new place and in the copy")
    ok(m["what"] == {"saved commands": 3, "finished runs": 2, "later plans": 1, "notes": 2, "settings": 2, "file index": 1} and m["files"] == 8, f"what moved: {m['what']}")
    ok(Path(m["copy"]).name.startswith("Veronica_data_copy_"), f"the name of the copy: {Path(m['copy']).name}")
    ok(m["copy"] in home.moved_text(m) and "2 notes" in home.moved_text(m), home.moved_text(m).replace("\n", " | "))
    fill(old)
    ok(not home.can_move(old, new), "a second start never moves over new data")
    ok(not home.can_move(None, new) and not home.can_move(box / "no", box / "x") and not home.can_move(old, old), "nothing to move")
    event = win.only_one("Veronica test home")
    ok(event and win.is_running("Veronica test home") and not win.is_running("Veronica test nobody"), "a running old version is seen")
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


if __name__ == "__main__":
    sys.exit(bool(main()))
