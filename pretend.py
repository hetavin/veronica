"""Pretend tools for all 50 tools, made from tools.json. They only say what they would do: Pretend(folder).said.
They keep a small pretend world (volume, settings, apps, files), so conditions, the look after a step and Undo can be tried.
Files are made, moved and deleted ONLY inside of the given folder. A place outside of it is replaced by a folder with the same name inside of it."""
import re, shutil
from pathlib import Path
import safety
from check_tools import TOOLS as LIST
from engine import ToolError, needed
from file_index import free_name, renamed
from engine import clash
from translate import sentence

ENDING = {"archive": ".zip", "document": ".docx", "music": ".mp3", "pdf": ".pdf", "picture": ".png", "sheet": ".xlsx", "slides": ".pptx", "video": ".mp4", "program": ".exe"}
ANY = {"text": "pretend", "whole number": 50, "number": 50.0, "true or false": True, "list": ["pretend 1", "pretend 2"]}


class Pretend:
    def __init__(self, folder):
        self.box, self.said = Path(folder).resolve(), []
        self.bin = self.box / "bin"
        self.bin.mkdir(parents=True, exist_ok=True)
        self.volume, self.brightness, self.playing, self.front = 50, 70, False, "Notepad"
        self.settings = {n: n in ("wifi", "bluetooth") for n in LIST["setting.set"]["inputs"]["name"]["values"]}
        self.apps, self.kept, self.count = {"notepad"}, {}, 0
        self.tools = {}
        for name in LIST:
            own = name.replace(".", "_")
            self.tools[name] = {**needed(name), "fn": self._tool(name, getattr(self, own, None)), "find": getattr(self, "find_" + own, None), "seen": getattr(self, "seen_" + own, None), "clash": getattr(self, "clash_" + own, None), "back": None}
        for name in ("reminder.set", "alarm.set", "timer.set", "note.add", "window.arrange", "window.desktop"):
            self.tools[name].update(fn=self._tool(name, lambda _n=name, **a: self._keep(_n, a)), back=self._take_back)
        for name in ("reminder.set", "alarm.set", "timer.set", "note.add"):
            self.tools[name]["seen"] = lambda args, result: result["undo"]["back"]["number"] in self.kept
        for name in ("volume.change", "brightness.change"):
            self.tools[name]["seen"] = lambda args, result, _n=name.split(".")[0]: getattr(self, _n) == result["now"]

    def _tool(self, name, own):
        def fn(real=None, **args):
            step = {"id": "s1", "tool": name, "args": args}
            self.said.append("Pretend: I would " + sentence(step, {"s1": step}, None, "do") + ".")
            result = (own(**args, real=real) if name in ("ui.click", "bin.restore") else own(**args)) if own else None
            return {**{o: str(self._file("pretend.txt")) if kind == "path" else ANY[kind] for o, kind in LIST[name]["outputs"].items()}, **(result or {})}
        return fn

    # ---- files, only in the box ----
    def _file(self, name, folder=False):
        p = self.box / name
        if not p.exists():
            p.mkdir() if folder else p.write_text("pretend", encoding="utf-8")
        return p

    def _here(self, path):
        """The same place inside of the box"""
        p = Path(path)
        if safety.inside(p, self.box):
            return p
        p = self.box / (re.sub(r"[^\w -]", "", p.name) or "drive")
        p.mkdir(exist_ok=True)
        return p

    def _new(self, tool, p, to):
        """Never overwrite: if the name is taken, nothing happens"""
        if (to / p.name).exists():
            raise ToolError(LIST[tool]["errors"]["same_place" if to == p.parent else "exists"].replace("{file}", p.name).replace("{folder}", to.name))
        return to / p.name

    def _was(self, p):
        s = p.stat()
        return {"same": {"path": str(p), "was": [s.st_size, s.st_mtime_ns]}}

    def _mine(self, path):
        if not safety.inside(path, self.box):
            raise ToolError("I only pretend, and this file is not in my test folder.")
        return Path(path)

    def fs_pick(self, query="", kind=None, **_):
        name = re.sub(r"[^\w -]", "", query).strip()[:60] or "newest"
        p = self._file(name if kind == "folder" else name + ENDING.get(kind, ".txt"), kind == "folder")
        return {"path": str(p), "name": p.name}

    def find_folder(self, **args):
        """usb, F drive or a folder name: the real tool looks for the folder. Here it is made in the box"""
        folder = args.get("folder", "Documents")
        if folder in safety.MAIN or re.search(r"[\\/]", folder) or folder in ("C drive", "D drive"):
            return {}
        return {"args": {"folder": str(self._here(folder))}}
    find_fs_copy = find_fs_move = find_fs_create_folder = find_folder

    def fs_copy(self, path, folder):
        p, to = self._mine(path), self._here(folder)
        new = self._new("fs.copy", p, to)
        shutil.copytree(p, new) if p.is_dir() else shutil.copy2(p, new)
        return {"new": str(new), "undo": {"tool": "fs.delete", "args": {"path": str(new)}, "if": self._was(new)}}

    def seen_fs_copy(self, args, result):
        return Path(result["new"]).exists()

    def fs_move(self, path, folder):
        p = self._mine(path)
        new = self._new("fs.move", p, self._here(folder))
        p.rename(new)
        return {"new": str(new), "undo": {"tool": "fs.move", "args": {"path": str(new), "folder": str(p.parent)}, "if": {"free": str(p)}}}

    def fs_rename(self, path, name, real=None):
        p = self._mine(path)
        new = p.with_name(name) if (real or {}).get("exact") else renamed(p, name)
        if new.exists() and not new.samefile(p):             # only other capital letters: the same file
            raise ToolError(LIST["fs.rename"]["errors"]["exists"].replace("{name}", name))
        p.rename(new)
        return {"new": str(new), "undo": {"tool": "fs.rename", "args": {"path": str(new), "name": p.name}, "real": {"exact": True}, "if": {"free": str(p)}}}

    def seen_fs_move(self, args, result):
        return Path(result["new"]).exists() and not Path(args["path"]).exists()
    seen_fs_rename = seen_fs_move

    def fs_create_folder(self, name, folder="Documents"):
        p = self._here(folder) / name
        if p.exists():
            raise ToolError(LIST["fs.create_folder"]["errors"]["exists"].replace("{name}", name))
        p.mkdir()
        return {"path": str(p), "undo": {"tool": "fs.delete", "args": {"path": str(p)}, "if": {"empty": str(p)}}}

    def seen_fs_create_folder(self, args, result):
        return Path(result["path"]).is_dir()

    def fs_delete(self, path):
        p = self._mine(path)
        new = free_name(self.bin / p.name)
        p.rename(new)
        return {"undo": {"tool": "bin.restore", "args": {"query": p.name}, "real": {"path": str(p), "item": str(new)}}}

    def seen_fs_delete(self, args, result):
        return not Path(args["path"]).exists()

    def find_bin_restore(self, query="", kind=None, **_):
        name = (re.sub(r"[^\w -]", "", query).strip()[:60] or "newest") + ENDING.get(kind, ".txt")
        item = self.bin / name
        if not item.exists():
            item.write_text("pretend", encoding="utf-8")
        return {"real": {"path": str(self.box / name), "item": str(item)}}

    def clash_bin_restore(self, args, real):
        return clash(real)

    def bin_restore(self, real, **_):
        old = Path(real["path"])
        if old.exists():
            raise ToolError(LIST["bin.restore"]["errors"]["exists"])
        Path(real["item"]).rename(old)
        return {"path": str(old), "undo": {"tool": "fs.delete", "args": {"path": str(old)}, "if": self._was(old)}}

    def seen_bin_restore(self, args, result):
        return Path(result["path"]).exists()

    def screen_capture(self):
        p = free_name(self.box / "Screenshot.png")
        p.write_text("pretend", encoding="utf-8")
        return {"path": str(p), "undo": {"tool": "fs.delete", "args": {"path": str(p)}, "if": self._was(p)}}

    def seen_screen_capture(self, args, result):
        return Path(result["path"]).stat().st_size > 0

    # ---- sound, screen, settings ----
    def _set(self, what, level):
        old = getattr(self, what)
        setattr(self, what, max(0, min(100, level)))
        return {"now": getattr(self, what), "undo": {"tool": what + ".set", "args": {"level": old}}}

    def volume_set(self, level):
        return self._set("volume", level)

    def volume_change(self, by):
        return self._set("volume", self.volume + by)

    def brightness_set(self, level):
        return self._set("brightness", level)

    def brightness_change(self, by):
        return self._set("brightness", self.brightness + by)

    def seen_volume_set(self, args, result):
        return self.volume == args["level"]

    def seen_brightness_set(self, args, result):
        return self.brightness == args["level"]

    def _music(self, on):
        old, self.playing = self.playing, on
        return {} if old == on else {"undo": {"tool": "music.play" if old else "music.pause", "args": {}}}

    def music_play(self):
        return self._music(True)

    def music_pause(self):
        return self._music(False)

    def seen_music_play(self, args, result):
        return self.playing

    def seen_music_pause(self, args, result):
        return not self.playing

    def setting_get(self, name):
        return {"on": self.settings[name], "text": f"{name} is {'on' if self.settings[name] else 'off'}"}

    def setting_set(self, name, on):
        old, self.settings[name] = self.settings[name], on
        return {} if old == on else {"undo": {"tool": "setting.set", "args": {"name": name, "on": old}}}

    def seen_setting_set(self, args, result):
        return self.settings[args["name"]] == args["on"]

    # ---- apps and windows ----
    def app_open(self, name, file=None):
        new = name.lower() not in self.apps
        self.apps.add(name.lower())
        return {"undo": {"tool": "app.close", "args": {"name": name}}} if new else {}

    def app_close(self, name):
        self.apps.discard(name.lower())

    def seen_app_open(self, args, result):
        return args["name"].lower() in self.apps

    def seen_app_close(self, args, result):
        return args["name"].lower() not in self.apps

    def app_status(self, name):
        return {"running": name.lower() in self.apps}

    def window_switch(self, name):
        old, self.front = self.front, name
        return {"undo": {"tool": "window.switch", "args": {"name": old}}}

    def seen_window_switch(self, args, result):
        return self.front == args["name"]

    def seen_window_arrange(self, args, result):
        return True

    def find_ui_click(self, target):
        return {"real": {"name": target}}

    def ui_click(self, target, real):
        return {"clicked": real["name"]}

    def ui_scroll(self, by):
        return {"undo": {"tool": "ui.scroll", "args": {"by": -by}}}

    # ---- things that the engine keeps itself ----
    def _keep(self, name, args):
        self.count += 1
        self.kept[self.count] = [name, args]
        return {"undo": {"back": {"number": self.count}}}

    def _take_back(self, number):
        self.kept.pop(number)
