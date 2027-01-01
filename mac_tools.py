"""The tools for a Mac. The logic (questions, Undo, never over another file, the look after a step) is the one of windows_tools.py, only the parts that touch the system are new here.

READY: the tools that are written for the Mac and tested on one. Every other tool refuses with one sentence before anything happens. A tool comes into this list only together with its test in test_mac.py."""
import errno, functools, os, re, shutil, stat, subprocess, threading, time
from datetime import datetime
from pathlib import Path
import safety                                                # first: it takes in mac_safety
import log, mac, mac_files, mac_safety, mac_switches, mac_ui, private, windows_tools
from check_tools import TOOLS as LIST
from common import load, save, tree
from engine import MaybeDone, ToolError
from translate import has_words
from file_index import drive_number, drives, is_usb, split
from windows_tools import Windows, nice, wrong

READY = {"app.open", "app.close", "app.status", "fs.pick", "fs.search", "show.list", "file.open", "file.reveal", "fs.space", "fs.copy", "fs.move", "fs.rename", "fs.create_folder", "fs.delete", "bin.list", "bin.restore",
         "volume.set", "volume.change", "screen.capture", "device.battery", "clock.get", "calc.run", "system.info", "respond", "notify", "reminder.set", "alarm.set", "timer.set", "note.add", "note.list",
         "ui.click", "ui.list", "ui.type", "ui.press", "ui.scroll", "window.switch", "window.arrange", "window.desktop",
         "settings.open", "setting.get", "setting.set", "screen.lock", "screen.off", "brightness.set", "brightness.change", "music.play", "music.pause", "music.next", "music.previous", "power.set"}
LIST["setting.set"]["ways"], LIST["settings.open"]["links"] = mac_switches.WAYS, mac_switches.PAGES
ALLOW = "macOS does not let me click, type or move windows yet. Please switch Veronica on here: " + mac.place("Accessibility. I tell you when it works, then type your command again.")
BLOCKED = ({"cmd", "q", "shift"}, {"cmd", "q", "ctrl"}, {"cmd", "q", "alt"}, {"cmd", "alt", "esc"}, {"cmd", "space"}, {"ctrl", "space"}, {"cmd", "tab"})          # log out, lock, force quit, and what belongs to macOS itself
NOT_YET = "I can't do this on a Mac yet, so I did nothing."
SAME_NAME = {errno.ENOTSUP, errno.EINVAL, errno.ENOSYS}     # this disk can't promise that nothing is written over
for name in LIST:
    if name.startswith("music."):
        LIST[name]["limit_s"] = 75                           # macOS may ask the user first if Veronica may control the player
LIST["power.set"]["limit_s"] += 70
windows_tools.ALSO.update({"task manager": "activity monitor", "microsoft store": "app store", "sticky notes": "stickies", "camera": "photo booth", "system preferences": "system settings", "file explorer": "finder", "explorer": "finder", "files": "finder", "file manager": "finder", "this pc": "finder", "my computer": "finder", "notepad": "textedit", "settings": "system settings", "control panel": "system settings", "app store": "app store"})


class Mac(Windows):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.trash = self.file.with_name("trash.json")       # what Veronica has put into the Trash, and where it was. Locked like the saved commands
        self.keys = set()                                    # the keys of the step that is running
        self.needs_right = lambda: None                      # the window looks from now on if the permission has come
        for name in READY:
            if name.startswith(("ui.", "window.")):
                for part in ("find", "fn"):
                    if self.tools[name][part]:
                        self.tools[name][part] = self._with_right(self.tools[name][part])
        for name in set(self.tools) - READY:
            self.tools[name].update(fn=self._not_yet, find=self._not_yet, seen=None, back=None, clash=None)

    def app_names(self):
        """For mac_words.py"""
        return [x["name"] for x in self._list()] + [k for k, v in windows_tools.ALSO.items() if self._app(v, False)]

    def _may(self, app, name):
        """May Veronica control this app? macOS asks the user once, and that can take longer than a step normally has"""
        out, asks = [], threading.Event()

        def work():                                          # in its own thread: also the first look waits as long as a question of macOS is open
            state = mac.may_control(app)
            if state == "ask":
                asks.set()
                state = mac.may_control(app, True)
            out.append(state)
        t = threading.Thread(target=work, daemon=True)
        t.start()
        start, told = time.monotonic(), False
        while t.is_alive() and time.monotonic() - start < 60 and not self.stopped():
            if not told and (asks.is_set() or time.monotonic() - start > 2):
                told = True
                self.tell(f'macOS asks if I may control {name}. Please click "Allow". I wait.')
            t.join(0.1)
        if not out:
            raise ToolError(f'I may not control {name} yet. Please click "Allow" in the window of macOS, then try it again.')
        if out[0] == "no":
            raise ToolError(f"macOS does not let me control {name}. Please allow it: " + mac.place("Automation, Veronica."))

    def power_set(self, to):
        if to != "sleep":                                    # first the permission, then the countdown
            self._may_system()
        return super().power_set(to)

    def _may_system(self):
        """System Events is a part of macOS that restarts and shuts down. It must run before macOS can be asked"""
        mac.tool("/usr/bin/open", "-g", "-b", "com.apple.systemevents")
        end = time.monotonic() + 5
        while mac.may_control("com.apple.systemevents") == "off" and time.monotonic() < end:
            time.sleep(0.2)
        self._may("com.apple.systemevents", "System Events")

    def _not_yet(self, *_, **__):
        raise ToolError(NOT_YET)

    def _with_right(self, fn):
        """Only with the permission "Accessibility" of macOS"""
        @functools.wraps(fn)
        def work(*a, **k):
            if not mac_ui.allowed() and not mac_ui.ask_allowed():
                self.needs_right()
                raise ToolError(ALLOW)
            return fn(*a, **k)
        return work

    def front(self):
        """For the safety checks: the app that the next key goes to, never Veronica itself"""
        hwnd = self._aim() if mac_ui.allowed() else None
        return safety.front_window(hwnd) if hwnd else self.before()

    # ---- windows, buttons, keys: the logic of windows_tools.py, and what is different on a Mac ----
    def _windows(self, app, name):
        """The open windows of an app, the front one first"""
        return [x for x in mac.windows() if app and x["app"].lower() == app["id"].lower() and x["pid"] != os.getpid()]

    def _friendly(self, hwnd):
        return mac.friendly(mac_ui.pid_of(hwnd)) or "This app"

    def _office(self, hwnd):
        return False                                         # this window of Office is only on Windows

    def _focus(self, hwnd, seconds=1.0):
        """What enter or space would press. On a Mac enter presses the blue button of the window, also if the cursor is in a text field"""
        at = super()._focus(hwnd, seconds)
        if "enter" in self.keys and not (at and at["kind"] == "AXTextArea"):
            return mac_ui.default_button(mac_ui.waiting(hwnd) or hwnd) or at
        return at

    def _names(self, hwnd, enough):
        found = super()._names(hwnd, enough)
        self.more = {x["id"]: x.get("more", "") for x in found}
        return found

    def find_ui_click(self, target):
        """A button can be called "OK" and tell only in its help what it does: "Deletes the account". Then it asks too"""
        out, risky = super().find_ui_click(target), LIST["ui.click"]["asks"]["only_if"][0]["real_name_has"]
        for x in out.get("choose", [out]):
            more = self.more.get(x["real"]["id"], "")
            if has_words(more, safety.S["forever"]):
                raise ToolError(safety.SAY["forever"])
            hit = " ".join(w for w in risky if re.search(rf"(?i)\b{w}", more))           # also "Deletes", "Sending"
            if hit and not has_words(x["real"]["name"], risky):
                x["real"]["about"] = f"{x['real'].get('about', '')} {hit}".strip()
        return out

    def find_ui_press(self, keys):
        self.keys = set(keys.split())
        for x in BLOCKED:
            if x <= self.keys:
                raise ToolError(wrong("ui.press", "blocked"))
        if not mac_ui.split_keys(keys)[1] or "ctrl" in self.keys and any(re.fullmatch(r"f\d+", k) for k in self.keys):          # ctrl + f2: the menu bar gets the keyboard
            raise ToolError(wrong("ui.press", "blocked"))
        out = super().find_ui_press(keys)
        app = safety.front_window(out["real"]["hwnd"]) or {}
        starts = app.get("class", "").lower() == "com.apple.finder" and "cmd" in self.keys and self.keys & {"o", "down"}          # it opens what is marked, also a program
        sends = self.keys & {"cmd", "ctrl"} and "enter" in self.keys or {"cmd", "shift", "d"} <= self.keys                       # these keys send a mail or a message in many apps
        if (starts or sends) and "must" not in out:
            out["must"] = f"{keys} can {'open a program' if starts else 'send something'} in {self._friendly(out['real']['hwnd'])}. Press it?"
        return out

    def ui_press(self, keys, real):
        self.keys = set(keys.split())
        try:
            if self.keys == {"esc"} and mac_ui.is_front(real["hwnd"]) and mac_ui.cancel(mac_ui.waiting(real["hwnd"]) or real["hwnd"]):
                self.want = self.new = None
                return None
            return super().ui_press(keys, real)
        finally:
            self.keys = set()

    def seen_window_switch(self, args, result):
        if self.want:
            return mac_ui.is_front(self.want["hwnd"])
        end = time.monotonic() + 8                           # it was closed, or had no window: then the app itself must come to the front
        while time.monotonic() < end and not self.stopped():
            pid = mac_ui.front_pid() if mac_ui.allowed() else mac.front_pid()
            if any(x["pid"] == pid for x in self._mine(self._app(args["name"], False))):
                return True
            time.sleep(0.1)
        return False

    def window_desktop(self):
        """Every app is hidden, like cmd + H. Undo shows them again"""
        mine = [x for x in mac.running() if x["pid"] not in mac.own_programs() and x["id"].lower() not in mac_safety.ITSELF_IDS - {"com.apple.finder"} and mac_ui.hide(x["pid"], True)]
        return {"undo": {"back": {"windows": [[x["pid"], x["id"]] for x in mine]}}} if mine else {}

    def back_window_desktop(self, windows):
        for pid, name in windows:
            if mac.id_of(pid) == name:                       # still the same app
                mac_ui.hide(pid, False)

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
        if file and app["id"].lower() == "com.apple.finder" and not Path(file).is_dir():             # "show the plan in finder": its folder, with the file marked. The Finder itself can't open a file
            if not mac.reveal(file):
                raise ToolError(wrong("app.open", "no_file", name=app["name"], file=Path(file).name))
            return {}
        before, look, stay = self._mine(app), mac_ui.allowed(), self.before.window()
        old = self._windows(app, name) if look else []
        if look:
            self._starts(lambda: self._windows(app, name), True)
        bad = mac.open_app(app["target"], file)
        if bad:
            self.new = None
            if bad == "slow":
                raise MaybeDone(f"macOS has not opened {app['name']} yet. Maybe it checks the app before its first start, or asks you something. Please look at the screen.")
            raise ToolError(wrong("app.open", "no_file", name=name, file=Path(file).name) if file else f"macOS did not open {app['name']}. Maybe it still checks the app, or asks you something. Please look at the screen, then try it again.")
        end = time.monotonic() + 20
        while not self._mine(app) and time.monotonic() < end and not self.stopped():
            time.sleep(0.1)
        if old and not file:                                 # it was open: its front window is meant
            self._show(old[0], stay)
            self.want["opened"] = True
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
        if mac_ui.allowed():
            own = mac.bundle_id(app).lower()
            self._starts(lambda: [x for x in mac.windows() if x["app"].lower() == own])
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
            raise ToolError("macOS does not let me take a picture of the screen. Please allow it: " + mac.place("Screen Recording, Veronica. Then start Veronica again."))
        return super().screen_capture()

    # ---- settings, music, screen ----
    def settings_open(self, page=None):
        address = mac_switches.PAGES[page] if page else mac_switches.FIRST
        if address is None:                                  # only "storage", until macOS 12
            raise ToolError("This macOS has no settings page for it. Click the Apple menu, About This Mac, Storage.")
        if mac.start(address):
            raise ToolError(wrong("settings.open", "failed"))

    def screen_off(self):
        try:
            return super().screen_off()
        except (OSError, subprocess.TimeoutExpired):
            raise ToolError(wrong("screen.off", "failed"))

    def _music(self, tool):
        what = tool.split(".")[1]
        try:
            for x in mac.running():
                if x["id"] in mac.PLAYERS:
                    self._may(x["id"], mac.PLAYERS[x["id"]])
            every = mac.players()
            loud, quiet = ([a for a, s in every if s == state] for state in ("playing", "paused"))
            if not every or what == "pause" and not loud and self._others() and mac.sounds():
                return self._any_player(what)
            if what == "play" and loud or what == "pause" and not loud:
                return {}
            use = loud if what == "pause" else (loud or quiet or [a for a, _ in every if what == "play"])[:1]
            if not use:
                raise ToolError("No music app plays now.")
            for app in use:
                mac.player_do(app, what)
            want, end = {"play": True, "pause": False}.get(what), time.monotonic() + 3
            while want is not None and self._loud() is not want and time.monotonic() < end:
                time.sleep(0.1)
        except (OSError, subprocess.TimeoutExpired):
            raise ToolError("macOS does not let me control the music. Please allow it: " + mac.place("Automation, Veronica."))
        if what == "pause" and len(use) > 1:
            return {"undo": {"back": {"apps": use}}}
        return {"undo": {"tool": "music.pause" if what == "play" else "music.play", "args": {}}} if want is not None else {}

    def _others(self):
        return any(x["id"].lower() in mac.PLAY_KEYS for x in mac.running())

    def _any_player(self, what):
        """Music in a browser or another app, with the play keys. macOS tells only if there is a sound at all. Without such an app no key is pressed: macOS would start its app Music"""
        if not self._others():
            raise ToolError("I can control Music, Spotify, browsers and some other players on a Mac, and none of them is open now.")
        if not mac_ui.allowed():
            raise ToolError("Without a permission I can only control the apps Music and Spotify, and none of them is open. Please switch Veronica on here: " + mac.place("Accessibility."))
        loud = mac.sounds()
        if what == "play" and loud:
            return {}
        if what != "play" and not loud:
            raise ToolError(wrong("music." + what, "no_player"))
        mac.media_key(what)
        want, end = {"play": True, "pause": False}.get(what), time.monotonic() + 12
        while want is not None and mac.sounds() is not want:
            if time.monotonic() > end or self.stopped():
                raise MaybeDone(f"I pressed the key for {what}, but {'I hear no music yet' if want else 'something still plays'}.")
            time.sleep(0.2)
        return {"undo": {"tool": "music.pause" if what == "play" else "music.play", "args": {}}} if want is not None else {}

    def back_music_pause(self, apps):
        for app, state in mac.players():
            if app in apps and state == "paused":
                mac.player_do(app, "play")

    def _loud(self):
        every = mac.players()
        return any(s == "playing" for _, s in every) or not every and self._others() and mac.sounds()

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
                was = self._copy("fs.move", p, new)
                if was and was != tree(p):
                    raise MaybeDone(f"{p.name} is copied, but something in the old folder was changed just now, so it stays. Please look at both.")
                if self.stopped():
                    raise MaybeDone(f"{p.name} is copied, but the old one is still there.")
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

    def fs_rename(self, path, name, real=None):
        p = Path(path)
        if not real and p.is_dir() and p.suffix.lower() in mac_safety.PACKAGES and Path(name).suffix.lower() != p.suffix.lower():
            name += p.suffix                                 # "budget.numbers" is a folder. Without its ending it could not be opened any more
        return super().fs_rename(path, name, real)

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
        s, disk, items = os.lstat(p), mac_files.disk_name(p), self._kept()
        new = {"name": p.name, "path": str(p), "item": None, "id": [disk or s.st_dev, s.st_ino], "size": s.st_size, "date": time.time()}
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
            return mac.is_trash(Path(x["item"]).parent) and s.st_ino == x["id"][1] and x["id"][0] in (s.st_dev, mac_files.disk_name(x["item"]))             # the number of a disk can be another one after a restart, its name not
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
