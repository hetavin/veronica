"""The tools for a Mac. The logic (questions, Undo, never over another file, the look after a step) is the one of windows_tools.py, only the parts that touch the system are new here.

READY: the tools that are written for the Mac and tested on one. Every other tool refuses with one sentence before anything happens. A tool comes into this list only together with its test in test_mac.py."""
import errno, os, re, shutil, stat, time
from datetime import datetime
from pathlib import Path
import safety                                                # first: it takes in mac_safety
import log, mac, mac_files, mac_safety, private, windows_tools
from check_tools import TOOLS as LIST
from common import load, save
from engine import MaybeDone, ToolError
from file_index import drive_number, drives, is_usb, split
from windows_tools import Windows, nice, wrong

READY = {"app.open", "app.close", "app.status", "fs.pick", "fs.search", "show.list", "file.open", "file.reveal", "fs.space", "fs.copy", "fs.move", "fs.rename", "fs.create_folder", "fs.delete", "bin.list", "bin.restore",
         "volume.set", "volume.change", "screen.capture", "device.battery", "clock.get", "calc.run", "system.info", "respond", "notify", "reminder.set", "alarm.set", "timer.set", "note.add", "note.list"}
NOT_YET = "I can't do this on a Mac yet, so I did nothing."
SAME_NAME = {errno.ENOTSUP, errno.EINVAL, errno.ENOSYS}     # this disk can't promise that nothing is written over
windows_tools.ALSO.update({"file explorer": "finder", "explorer": "finder", "files": "finder", "file manager": "finder", "this pc": "finder", "my computer": "finder", "notepad": "textedit", "settings": "system settings", "control panel": "system settings", "app store": "app store"})


class Mac(Windows):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.trash = self.file.with_name("trash.json")       # what Veronica has put into the Trash, and where it was. Locked like the saved commands
        for name in set(self.tools) - READY:
            self.tools[name].update(fn=self._not_yet, find=self._not_yet, seen=None, back=None, clash=None)

    def _not_yet(self, *_, **__):
        raise ToolError(NOT_YET)

    def front(self):
        """For the safety checks: the app of the user, never Veronica itself"""
        return self.before()

    # ---- apps. On a Mac an app can run without a window ----
    def _mine(self, app):
        """The running parts of exactly this app"""
        return [x for x in mac.running() if app and x["id"].lower() == app["id"].lower()]

    def app_open(self, name, file=None):
        app = self._app(name, True)
        if not app:
            raise ToolError(wrong("app.open", "not_installed", name=name))
        if file and self._runs_files(app["target"]):
            raise ToolError(wrong("app.open", "program_file"))
        before = self._mine(app)
        if mac.open_app(app["target"], file):
            raise ToolError(wrong("app.open", "no_file" if file else "not_installed", name=name, file=Path(file or "").name))
        end = time.monotonic() + 20
        while not self._mine(app) and time.monotonic() < end and not self.stopped():
            time.sleep(0.1)
        return {} if before or app["id"].lower() in mac_safety.ITSELF_IDS else {"undo": {"tool": "app.close", "args": {"name": app["name"]}}}

    def seen_app_open(self, args, result):
        return bool(self._mine(self._app(args["name"], False)))

    def app_close(self, name):
        app = self._app(name, False)
        if app and app["id"].lower() in mac_safety.ITSELF_IDS:
            raise ToolError(safety.SAY["windows_itself"])
        mine = self._mine(app)
        if not mine:
            raise ToolError(wrong("app.close", "not_open", name=name))
        own = mac.own_programs()
        if any(x["pid"] in own for x in mine):
            raise ToolError("I run inside of this program, so I don't close it.")
        sent = [x for x in mine if mac.quit_app(x["pid"])]
        if not sent:
            raise ToolError(wrong("app.close", "still_open", name=name))
        end = time.monotonic() + 15                          # time to answer "Save?". Never by force
        while any(mac.alive(x["pid"]) for x in mine):
            if time.monotonic() > end:
                raise MaybeDone(wrong("app.close", "still_open", name=name))
            time.sleep(0.05)

    def seen_app_close(self, args, result):
        return not self._mine(self._app(args["name"], False))

    def app_status(self, name):
        app = self._app(name, True)
        if not app:
            raise ToolError(wrong("app.status", "not_installed", name=name))
        on = bool(self._mine(app))
        return {"running": on, "text": f"{app['name']} is {'' if on else 'not '}running."}

    def _runs_files(self, bundle):
        """Would this app run the file, and not only show it?"""
        return mac.bundle_id(bundle).lower() in mac_safety.TERMINALS or mac_safety.same(Path(bundle).stem) in mac_safety.TERMINAL_NAMES

    def file_open(self, path):
        p = Path(path)
        if p.is_dir() and p.suffix.lower() not in mac_safety.PACKAGES:
            app = mac.FINDER
        else:
            app = mac.opener(p)                              # for exactly this file: a single file can belong to another app than its ending says
        if not app:
            raise ToolError(wrong("file.open", "no_app", file=p.name))
        if self._runs_files(app):
            raise ToolError(wrong("file.open", "program_file"))
        if mac.open_app(app, str(p)):                        # with the app that was just checked, not with the one that macOS takes a moment later
            raise ToolError(wrong("file.open", "no_app", file=p.name))

    # ---- information ----
    def system_info(self, about):
        try:
            if about == "cpu_use":
                n = mac.cpu_use()
                return {"text": f"The processor is {n} % busy.", "value": n}
            if about in ("memory", "memory_use"):
                total, used, _ = mac.memory()
                return {"text": f"{used} % of the memory is in use.", "value": used} if about == "memory_use" else {"text": f"This Mac has {total / 2 ** 30:.0f} GB of memory."}
            return {"text": f"The processor is {mac.about(about)}." if about == "processor" else f"This is {mac.about('version')}."}
        except (OSError, ValueError):
            raise ToolError(wrong("system.info", "failed"))

    def device_battery(self):
        try:
            return super().device_battery()
        except OSError:
            raise ToolError(wrong("device.battery", "no_battery"))

    def screen_capture(self):
        if not mac.may_picture() and not mac.ask_picture():
            raise ToolError("macOS does not let me take a picture of the screen. Please allow it in System Settings, Privacy & Security, Screen Recording, then start Veronica again.")
        return super().screen_capture()

    # ---- files ----
    def _walk(self, top):
        stack = [Path(top)]
        while stack:
            try:
                entries = list(os.scandir(stack.pop()))
            except OSError:
                continue
            for e in entries:
                try:
                    s = e.stat(follow_symlinks=False)
                except OSError:
                    continue
                if mac_files.hidden(e.name, s):
                    continue
                folder = stat.S_ISDIR(s.st_mode) and os.path.splitext(e.name)[1].lower() not in mac_safety.PACKAGES
                if folder:
                    stack.append(Path(e.path))
                yield Path(e.path), folder, s

    def _folders(self, name, tool):
        if re.fullmatch(r"[A-Za-z] drive", name) and name not in self.places:
            raise ToolError("A Mac has no drive letters. Please say the name of the folder.")
        return super()._folders(name, tool)

    def _size(self, p):
        """All bytes. A folder with a link in it is left alone: nobody knows where the link goes"""
        if p.is_file():
            return p.stat().st_size
        total = 0
        for top, folders, files in os.walk(p, onerror=self._raise):
            for n in folders + files:
                s = os.lstat(os.path.join(top, n))
                if stat.S_ISLNK(s.st_mode):
                    raise ToolError("There is a link in this folder, so I leave it.")
                if not stat.S_ISREG(s.st_mode) and not stat.S_ISDIR(s.st_mode):
                    raise ToolError("There is something in this folder that is no normal file, so I leave it.")
                total += s.st_size if stat.S_ISREG(s.st_mode) else 0
        return total

    def _refused(self, tool, e, p, folder=""):
        if e.errno in SAME_NAME:
            return ToolError("This disk can't promise that no other file is overwritten, so I changed nothing.")
        key = {errno.EBUSY: "in_use", errno.ETXTBSY: "in_use", errno.ENOSPC: "full", errno.EDQUOT: "full", errno.EEXIST: "exists", errno.ENOTEMPTY: "exists", errno.ENOENT: "gone"}.get(e.errno, "not_own")
        return ToolError(wrong(tool, key if key in LIST[tool]["errors"] else "not_own", file=p.name, folder=folder, name=p.name))

    def fs_move(self, path, folder, real=None):
        p = Path(path)
        new = self._target("fs.move", p, folder)
        try:
            if os.stat(p).st_dev == os.stat(new.parent).st_dev:
                mac.rename(p, new)
            else:                                            # to another disk: copy, compare, and only then the old one goes into the Trash
                if safety.drive_type(p) != 3:
                    raise ToolError("I can't move something away from this disk, because it has no safe Trash. I can copy it.")
                self._copy("fs.move", p, new)
                if self._size(new) != self._size(p):
                    raise MaybeDone(f"The copy of {p.name} is not complete. The old one is still there.")
                try:
                    self._to_trash(p)
                except OSError:
                    raise MaybeDone(f"{p.name} is copied, but the old one is still there.")
        except OSError as e:
            raise self._refused("fs.move", e, p, new.parent.name)
        self._changed(p, new)
        return {"new": str(new), "undo": {"tool": "fs.move", "args": {"path": str(new), "folder": str(p.parent)}, "if": {"free": str(p)}}}

    def fs_rename(self, path, name):
        p = Path(path)
        if p.is_dir() and p.suffix.lower() in mac_safety.PACKAGES and Path(name).suffix.lower() != p.suffix.lower():
            name += p.suffix                                 # "budget.numbers" is a folder. Without its ending it could not be opened any more
        return super().fs_rename(path, name)

    def fs_space(self, folder="C drive"):
        whole = " ".join(split(folder)) in windows_tools.MAIN_DISK | {"c drive", "mac", "my mac", "macintosh hd"}
        try:
            place = str(mac_safety.HOME) if whole else self._folders(folder, "fs.space")[0]
            use = shutil.disk_usage(place)
        except (ToolError, OSError):
            raise ToolError(wrong("fs.space", "no_drive") if folder == "usb" or folder.endswith(" drive") else wrong("fs.space", "no_folder", folder=folder))
        root = mac_files.cut(str(place))[0]
        return {"text": f"{nice(use.free)} of {nice(use.total)} are free on {'this Mac' if root == '/' else Path(root).name}.", "free_gb": round(use.free / 2 ** 30, 1)}

    # ---- the Trash. A Mac does not tell other programs where a thing was before. So Veronica remembers it for what she deletes herself ----
    def _kept(self):
        x = private.opened(load(self.trash)) if self.trash.exists() else {"items": []}
        if not isinstance(x, dict) or not isinstance(x.get("items"), list):
            raise OSError("the list of the Trash can't be read")            # never written over
        return x["items"]

    def _keep(self, items):
        self.trash.parent.mkdir(parents=True, exist_ok=True)
        save(self.trash, private.locked({"items": items[-1000:]}), True)

    def _to_trash(self, p):
        """Returns the new place. The list is written before and after, so a crash between them loses nothing"""
        s, items = os.lstat(p), self._kept()
        new = {"name": p.name, "path": str(p), "item": None, "id": [s.st_dev, s.st_ino], "size": s.st_size, "date": time.time()}
        self._keep(items + [new])
        try:
            place = mac.recycle(p)
        except OSError:
            self._keep(items)
            raise
        new["item"] = str(place) if place else None
        self._keep(items + [new])
        return new["item"]

    def _in_trash(self, x):
        """Is it still exactly this thing?"""
        try:
            s = os.lstat(x["item"])
            return mac.is_trash(Path(x["item"]).parent) and [s.st_dev, s.st_ino] == list(x["id"])
        except (OSError, TypeError, KeyError):
            return False

    def _bin(self):
        try:
            return [x for x in self._kept() if self._in_trash(x) and self._inside(x["path"])]
        except OSError:
            raise ToolError(LIST["bin.list"]["errors"]["failed"])

    def bin_list(self):
        out = super().bin_list()
        return {**out, "items": out["items"] + ["(only what I have deleted myself. For the rest please look into the Trash)"]}

    def fs_delete(self, path):
        """Only the Trash. If macOS can't use the Trash there, nothing is deleted"""
        p = Path(path)
        try:
            place = self._to_trash(p)
        except OSError:
            raise (MaybeDone if not os.path.lexists(p) else ToolError)(wrong("fs.delete", "in_use", file=p.name))
        if os.path.lexists(p):
            raise MaybeDone(wrong("fs.delete", "in_use", file=p.name))
        self._changed(p)
        x = self._kept()[-1]
        back = {"undo": {"tool": "bin.restore", "args": {"query": p.name}, "real": {"path": str(p), "item": place, "id": x["id"]}}} if self._in_trash(x) else {}
        return {"in_bin": [place] if place else [], **back}  # macOS may not let us look into the Trash. Then the Finder can still bring it back

    def find_bin_restore(self, query=None, kind=None, folder=None, changed=None, order=None):
        found = super().find_bin_restore(query, kind, folder, changed, order)
        ids = {x["item"]: x["id"] for x in self._bin()}
        for x in found.get("choose", [found]):
            x["real"]["id"] = ids[x["real"]["item"]]
        return found

    def bin_restore(self, real, **_):
        """Exactly this one thing goes back to its old place, never over another file"""
        old = Path(real["path"])
        if not self._in_trash(real):
            raise ToolError(wrong("bin.restore", "not_found", query=old.name))
        if not old.parent.is_dir():
            raise ToolError(wrong("bin.restore", "no_place"))
        try:
            mac.rename(real["item"], old)
        except FileExistsError:
            raise ToolError(wrong("bin.restore", "exists"))
        except OSError:
            log.line("the Trash did not give a file back")
            raise ToolError("macOS does not let me take it out of the Trash. Please open the Trash and drag it back yourself.")
        self._changed(old)
        s = old.stat()
        return {"path": str(old), "undo": {"tool": "fs.delete", "args": {"path": str(old)}, "if": {"same": {"path": str(old), "was": [s.st_size, s.st_mtime_ns]}}}}
