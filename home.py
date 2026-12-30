"""Where MindSync is. As source code: the data is in the folder "data" here. Installed (MindSync.exe): the data is in the AppData folder of this Windows user.
    DATA                 the folder with everything that MindSync keeps
    command(file, ...)   how to start another part of MindSync
    move_old(from)       once, at the first start of the installed program: the data of the source code version goes to DATA. The old folder stays as a copy"""
import hashlib, json, os, re, shutil, sys, winreg
from datetime import datetime
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))
HERE = Path(__file__).resolve().parent
DATA = Path(os.environ["LOCALAPPDATA"], "MindSync") if FROZEN else HERE / "data"
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"


def command(file, *args):
    """MindSync.exe holds all parts: the first word says which one"""
    return [sys.executable, *([] if file == "window.py" else ["--" + file.removesuffix(".py")]), *args] if FROZEN else [sys.executable, str(HERE / file), *args]


def event_name(folder):
    """For each folder only one MindSync: two of them would run a later plan twice"""
    return "MindSync " + hashlib.sha1(str(folder).lower().encode()).hexdigest()[:12]


def old_folder(key=RUN):
    """The data of the source code version, if it was started at sign-in: then Windows knows its place"""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            m = re.fullmatch(r'"[^"]+" "([^"]+)[\\/]window\.py" --hidden', winreg.QueryValueEx(k, "MindSync")[0])
    except OSError:
        return None
    return Path(m[1]) / "data" if m and (Path(m[1]) / "data").is_dir() else None


def _files(folder):
    return {str(f.relative_to(folder)): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(folder.rglob("*")) if f.is_file()}


def about(folder):
    """What is in there, in numbers"""
    def number(f, fn):
        try:
            return fn(folder / f)
        except (OSError, ValueError, KeyError, TypeError):
            return 0
    count = lambda p: len(list(p.glob("*.json")))
    return {"saved commands": number("engine/commands.jsonl", lambda f: len(f.read_bytes().splitlines())), "finished runs": count(folder / "engine/runs"), "later plans": count(folder / "engine/later"),
            "notes": number("engine/notes.json", lambda f: len(json.loads(f.read_text(encoding="utf-8"))["notes"])), "settings": number("settings.json", lambda f: len(json.loads(f.read_text(encoding="utf-8"))) - 1), "file index": int((folder / "index/files.db").exists())}


def can_move(old, new=DATA):
    return bool(old) and old.is_dir() and any(old.iterdir()) and old.resolve() != new.resolve() and not (new.exists() and any(new.iterdir()))


def move_old(old, new=DATA, key=RUN):
    """Copies everything, compares every file, and only then gives the old folder another name, so the old version can't run a later plan a second time. Raises before anything is changed if a file is different.
    Returns {"files", "bytes", "from", "to", "copy", "what"}"""
    before, tmp = _files(old), new.with_name(new.name + ".new")
    if tmp.exists():                                         # half a copy from a crash
        shutil.rmtree(tmp)
    shutil.copytree(old, tmp)
    if _files(tmp) != before or _files(old) != before:
        shutil.rmtree(tmp)
        raise OSError("a file is not the same after the copy")
    if new.exists():
        new.rmdir()                                          # only an empty one, can_move() has looked
    tmp.rename(new)
    kept, n = None, 1
    while kept is None or kept.exists():
        kept, n = old.with_name(f"data_copy_{datetime.now():%Y-%m-%d}" + (f"_{n}" if n > 1 else "")), n + 1
    try:
        old.rename(kept)
    except OSError:                                          # another program uses it. Two folders with the same later plans must not stay
        shutil.rmtree(new)
        raise
    out = {"files": len(before), "bytes": sum((new / f).stat().st_size for f in before), "from": str(old), "to": str(new), "copy": str(kept), "what": about(new)}
    (new / "moved.json").write_text(json.dumps({**out, "time": datetime.now().isoformat(timespec="seconds"), "list": before}, indent=1, ensure_ascii=False), encoding="utf-8")
    try:                                                     # the old version does not start at sign-in any more. The new one only when the user switches it on
        if old_folder_was(old, key):
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, "MindSync")
    except OSError:
        pass
    return out


def old_folder_was(old, key=RUN):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
        return str(old.parent / "window.py").lower() in winreg.QueryValueEx(k, "MindSync")[0].lower()


def moved_text(m):
    what = ", ".join(f"{n} {name}" if name != "file index" else "the file index" for name, n in m["what"].items() if n)
    return f"I moved your data to its new place: {m['files']} files ({what or 'nothing else'}).\nNew: {m['to']}\nThe old folder stays as a copy: {m['copy']}"
