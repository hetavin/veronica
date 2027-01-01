"""The real tools for Windows: all 50 of tools.json.

    tools = Windows(state, roots, tell, index).tools     state: folder for the list of apps. tell(text): shows an answer. index: an Index of file_index.py
    roots: None = everywhere. A list = only in these folders, for tests: then without an index it looks at the disk itself
ToolError = nothing was changed. MaybeDone = something may have changed. The safety checks run before, in safety.py."""
import functools, json, os, re, shutil, sqlite3, stat, sys, threading, time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import calc, log, places, safety
from check_tools import TOOLS as LIST
from common import Stopped, load, save, steady, tree
from engine import SAY, AskAgain, MaybeDone, ToolError, clash, needed
from file_index import KINDS, drive_number, drives, fits, free_name, is_usb, renamed, split
from past import past, size
from translate import has_words, link_target, near, spoken_length, words
MAC = sys.platform == "darwin"
if MAC:                                                    # mac_tools.py uses the parts of this file that need no Windows function
    import mac as win, mac_ui as ui
    from mac_ui import pid_of
    import mac_switches as switches
else:
    import switches, ui, win
    from win import pid_of

LANGUAGES = {"en", "de", "fr", "es", "it", "pt", "nl"}      # the risky words of tools.json are there for these
SURE = ("oui", "sí", "sì", "sim", "si", "weiter", "zulassen", "continuer", "autoriser", "accepter", "continuar", "aceptar", "permitir", "aceitar", "continua", "consenti", "accetta", "doorgaan", "toestaan", "yes", "ok", "continue", "proceed", "allow", "agree", "accept", "next", "ja")          # what these buttons do is only in the text of their window
ONLINE = 0x1000 | 0x40000 | 0x400000                         # the content is not on this PC: offline, recall on open, recall on data access
HOLDING = {"ctrl", "shift", "alt", "win", "cmd", "mod"}
ANSWERS = {"enter", "space", "y", "j"}                       # keys that can answer a question window
INTO = {"ui.type": "Type into", "ui.press": "Press the keys in", "ui.click": "Click in", "ui.scroll": "Scroll in"}
BROWSERS = {"brave.exe", "chrome.exe", "msedge.exe"}        # their web pages tell their links. Others may do it too, but nobody has tried it
OFFICE = {"excel.exe", "winword.exe", "powerpnt.exe"}
KIND_WORDS = {"video": "video", "movie": "video", "clip": "video", "picture": "picture", "photo": "picture", "image": "picture", "pic": "picture", "pdf": "pdf", "song": "music", "document": "document", "presentation": "slides", "spreadsheet": "sheet"}
MAIN_DISK = {"hard disk", "hard drive", "disk", "my disk", "computer", "my computer", "pc", "my pc", "laptop", "my laptop", "ssd", "storage"}
BROWSER = {"browser", "web browser", "internet browser", "my browser", "default browser", "the browser", "internet"}
ALSO = {"vscode": "visual studio code", "vs code": "visual studio code", "calc": "calculator", "explorer": "file explorer", "files": "file explorer", "file manager": "file explorer", "this pc": "file explorer"}
RUNNERS = {"wscript.exe", "cscript.exe", "cmd.exe", "powershell.exe", "pwsh.exe", "mshta.exe", "rundll32.exe", "regedit.exe", "msiexec.exe", "python.exe", "pythonw.exe", "py.exe", "node.exe", "java.exe", "javaw.exe", "wsl.exe", "bash.exe", "mmc.exe"}


def wrong(tool, key, **values):
    """The sentence of tools.json"""
    text = re.sub(r"\{(\w+)\}", lambda m: str(values[m[1]]), LIST[tool]["errors"][key])
    return text if text.startswith("macOS") else text[0].upper() + text[1:]


def nice(size):
    """1234567890 -> "1.1 GB" """
    for unit in ("bytes", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "bytes" or size >= 100 else f"{size:.1f} {unit}"
        size /= 1024


def bin_label(x):
    d = datetime.fromtimestamp(x["date"])
    return f"{x['name']}  (from {Path(x['path']).parent}, deleted {d.day} {d:%B}, {d:%H:%M})"


class Windows:
    def __init__(self, state, roots=None, tell=print, index=None, places=None, before=None):
        """places: only for tests, {"D drive": another folder}"""
        self.file, self.roots, self.tell, self.index, self.places = Path(state) / "apps.json", None if roots is None else [Path(os.path.realpath(r)) for r in roots], tell, index, places or {}
        self.before, self.want, self.stopped = before or win.Before(), None, lambda: False                       # before: the app in front of the user. stopped: was Stop pressed?
        self.later, self.bell, self.close_office = None, lambda kind, text: self.tell(text) or True, lambda: True
        self.count = lambda text, seconds: False             # count(text, seconds): the countdown in the window. True only if it came to its end. Without a window: no countdown, so nothing happens
        # later: the later plans of the engine. bell(kind, text): shows and rings, False = it did not work
        self.notes = Path(state) / "notes.json"
        self.office_wait, self.office_one, self.office_new = (4, 90), threading.Lock(), None          # seconds that a step waits for the activation window, then seconds in the background
        self.apps, self.tools, self.listing = None, {}, threading.Lock()
        self.using = False                                   # does a step need another window in front just now? Then Veronica does not take the keyboard back: core.py keep_cursor()
        self.new, self.new_wait = None, 15                   # what a step before has started, until its new window is found: _new_window(). new_wait: seconds
        for name in ("app.open", "app.close", "fs.pick", "file.open", "fs.create_folder", "fs.delete", "volume.set", "volume.change", "screen.lock", "respond", "fs.search", "show.list", "file.reveal", "fs.copy", "fs.move", "fs.rename", "fs.space", "bin.list", "bin.restore",
                     "music.play", "music.pause", "music.next", "music.previous", "screen.capture", "screen.off", "brightness.set", "brightness.change", "device.battery", "clock.get", "calc.run", "system.info", "app.status", "notify",
                     "ui.click", "ui.list", "ui.type", "ui.press", "ui.scroll", "window.switch", "window.arrange", "window.desktop",
                     "reminder.set", "alarm.set", "timer.set", "note.add", "note.list",
                     "settings.open", "setting.get", "setting.set", "power.set"):
            own = name.replace(".", "_")
            self.tools[name] = {**needed(name), "fn": self._turn(name, getattr(self, own)), "find": self._turn(name, getattr(self, "find_" + own, None)), "seen": getattr(self, "seen_" + own, None), "back": getattr(self, "back_" + own, None), "clash": getattr(self, "clash_" + own, None)}

    def _turn(self, name, fn):
        """Steps that open or use a window get the keyboard for them. The next other step gives it back"""
        if fn is None:
            return None

        @functools.wraps(fn)
        def work(*a, **k):
            self.using = name.startswith(("ui.", "window.", "app.open", "app.close", "file.", "settings.", "setting.set"))
            return fn(*a, **k)
        return work

    # ---- apps ----
    def _list(self, again=False):
        """The list of apps: made once and kept in a file. Made again only for an unknown name, and then only if it is older than an hour or an app was installed since"""
        with self.listing:                                   # get_ready() may be making it just now
            return self._made(again)

    def get_ready(self):
        """Right after the start, in its own thread: the list takes 1.5 to 4 seconds. Else the first "open ..." would wait for it"""
        def work():
            try:
                self._list()
            except Exception as e:                           # the command tries it again, and says it if it does not work
                log.error("the list of apps", e)
        threading.Thread(target=work, daemon=True).start()

    def _made(self, again):
        now = win.installed() if again else None
        if again:
            kept = load(self.file) or {}
            try:
                age = (datetime.now() - datetime.fromisoformat(kept["made"])).total_seconds()
            except (KeyError, ValueError, TypeError):
                age = -1
            again = not (0 <= age < 3600 and kept.get("installed") == now)
        if self.apps is None and not again:
            self.apps = (load(self.file) or {}).get("apps")
        if self.apps is None or again:
            every = win.list_apps()
            self.apps = [x for x in every if x["name"] and not x["id"].lower().startswith(("http:", "https:")) and Path(x["target"] or "").suffix.lower() in ("", ".exe", ".msc", ".cpl", ".app")
                         and "msiexec" not in (x["target"] or "").lower() and not re.search(r"(?i)\b(uninstall|remove|deinstall|readme|website|documentation|manual)", x["name"])]
            save(self.file, {"made": datetime.now().isoformat(), "installed": now or win.installed(), "apps": self.apps})
        return self.apps

    def _app(self, name, again):
        if " ".join(split(name)) in BROWSER:                 # the default browser of Windows
            program = (win.opener("https") or "").lower()
            mine = [x for x in self._list() if program and program in ((x["target"] or "").lower(), x["id"].lower())]
            if mine:
                return mine[0]
        name = ALSO.get(" ".join(split(name)), name)
        for fresh in (False, True)[:1 + again]:
            found = sorted(((-fits(name, x["name"]), len(split(x["name"])), x["name"].lower(), i) for i, x in enumerate(self._list(fresh)) if fits(name, x["name"])))
            if found:
                return self._list()[found[0][3]]
        return None

    def _windows(self, app, name):
        """The open windows of an app, the front one first. app: from the list, or None: then the name of the program must be exactly the word of the user"""
        out = []
        for x in win.windows():
            if x["pid"] == os.getpid():                      # never Veronica itself
                continue
            program = Path(x["path"])
            if app and app["id"] == "Microsoft.Windows.Explorer":
                mine = x["class"] == "CabinetWClass"
            elif app and x["app"] and x["app"].lower() == app["id"].lower():
                mine = True
            elif app and app["target"]:
                other = x["app"] and any(x["app"].lower() == y["id"].lower() for y in self._list())        # a web app that runs inside of a browser
                mine = not other and program.name.lower() not in RUNNERS and str(program).lower() == app["target"].lower()
            else:
                mine = not app and program.name.lower() not in RUNNERS | {"explorer.exe", "applicationframehost.exe"} and "".join(split(program.stem)) == "".join(split(name))
            if mine:
                out.append(x)
        return out

    def app_open(self, name, file=None):
        self._settled(False)
        app = self._app(name, True)
        if not app:
            raise ToolError(wrong("app.open", "not_installed", name=name))
        program = app["target"] or ""
        if file and Path(program).name.lower() in RUNNERS | {"git-bash.exe"}:          # it would run the file
            raise ToolError(wrong("app.open", "program_file"))
        before, stay = self._windows(app, name), self.before.window()
        if not before or file:
            self._starts(lambda: self._windows(app, name), True)
        if before and not file:
            self._show(before[0], stay)
            self.want["opened"] = True
            return {}
        if not file:
            bad = win.start("shell:AppsFolder\\" + app["id"])
        elif program.lower().endswith(".exe"):               # directly: through the list of apps Windows starts the program without the file
            bad = win.start(program, '"' + file + ("\\" if file.endswith("\\") else "") + '"')
        else:
            bad = win.open_with(app["id"], file)
        if bad:
            self.new = None                                  # nothing was started
            raise ToolError(wrong("app.open", "no_file" if file else "not_installed", name=name, file=Path(file or "").name))
        end, now = time.time() + 20, []
        while not now and time.time() < end:
            time.sleep(0.05)
            now = self._windows(app, name)
        if now and not before:                               # else a program that was open before gets a file: _new_window() waits for its new window
            self._show(now[0], stay)
            program = Path(now[0]["path"]).name.lower()
            if program in OFFICE:
                self._office_start(program)
            self.want["opened"] = True
        return {} if before else {"undo": {"tool": "app.close", "args": {"name": app["name"]}}}

    def seen_app_open(self, args, result):
        return bool(self._windows(self._app(args["name"], False), args["name"]))

    def app_close(self, name):
        self._settled()
        app = self._app(name, False)
        mine = self._windows(app, name)
        if not mine:                                         # Windows may hide the path of an administrator program
            self._no_admin("app.close", *(x["hwnd"] for x in win.windows() if not x["path"] and fits(name, x["title"], True) >= 3), app=name.capitalize())
            raise ToolError(wrong("app.close", "not_open", name=name))
        self._no_admin("app.close", *(x["hwnd"] for x in mine), app=app and app["name"])            # at once: Windows would only throw the message away
        own = win.own_programs()
        if any(x["pid"] in own for x in mine):
            raise ToolError("I run inside of this program, so I don't close it.")
        sent, end = set(), time.time() + 15                  # time to answer "Save?"
        while any(win.is_window(x["hwnd"]) and win.is_visible(x["hwnd"]) for x in mine):
            for x in mine:                                   # once for each window. If a small window is open there, wait until the user has answered it
                if x["hwnd"] not in sent and win.close(x["hwnd"]):
                    sent.add(x["hwnd"])
            if time.time() > end:
                raise (MaybeDone if sent else ToolError)(wrong("app.close", "still_open", name=name))
            time.sleep(0.05)

    def seen_app_close(self, args, result):
        return not self._windows(self._app(args["name"], False), args["name"])

    def app_status(self, name):
        """running = it has an open window, so "if it is running close it" works"""
        self._settled()
        app = self._app(name, False)
        mine = self._windows(app, name)
        if not app and not mine:
            app = self._app(name, True)
            if not app:
                raise ToolError(wrong("app.status", "not_installed", name=name))
            mine = self._windows(app, name)
        show = app["name"] if app else name
        behind = not mine and app and app["target"] and Path(app["target"]).name.lower() not in RUNNERS | {"explorer.exe"} and app["target"].lower() in win.programs()
        return {"running": bool(mine), "text": f"{show} is running." if mine else f"{show} has no open window, but it still works in the background." if behind else f"{show} is not running."}

    # ---- the window that the user means ----
    def _show(self, x, stay):
        """Brings a window to the front and remembers it: the next step of the command is meant for it, also if Windows did not let it come to the front"""
        seen = ui.bring(x["hwnd"])
        self.want, self.new = {"hwnd": x["hwnd"], "pid": x["pid"], "stay": stay, "seen": seen, "until": time.monotonic() + 60, "old": set()}, None
        return seen

    def _starts(self, windows, app=False):
        """Call it just before something is started. windows(): the windows of this program. All that are there now are old: they are not the ones that the next step is meant for"""
        self.new = {"windows": windows, "old": {x["hwnd"] for x in windows()}, "stay": self.before.window(), "since": time.monotonic(), "app": app}

    def _new_window(self):
        """Has a step before started something? Then typing, keys and clicks are meant for its NEW window, never for the one that was in front before. Waits up to 15 seconds after the start for it. False: it did not come"""
        new = self.new
        while new and time.monotonic() - new["since"] < 60:
            mine = [x for x in new["windows"]() if x["hwnd"] not in new["old"]]
            if mine:
                self._show(mine[0], new["stay"])
                self.want.update(old=new["old"], opened=new["app"])
                break
            if time.monotonic() - new["since"] > self.new_wait or self.stopped():
                return False
            time.sleep(0.05)
        return True

    def _aim(self):
        """The window for keys and clicks: the app that a step before has opened, else the app in front, never Veronica. A small window that must be answered first comes before its app"""
        front, want = self.before.window(), self.want
        pid = lambda h: pid_of(h) if h else None
        if want and time.monotonic() < want["until"]:
            alive, old = win.is_window(want["hwnd"]), want.get("old", ())
            if front and pid(front) == want["pid"] and front not in old:
                pass
            elif front in old or front == want["stay"] and not (want["seen"] and alive) or not front:             # old: a window that this program had before
                front = want["hwnd"] if alive else next((x["hwnd"] for x in win.windows() if x["pid"] == want["pid"] and x["hwnd"] not in old), None)
            else:                                            # the user went to another app
                self.want = None
        return (ui.waiting(front) or front) if front else None

    def front(self):
        """For the safety checks: {"process", "class", "title"} of this window"""
        hwnd = self._aim()
        return safety.front_window(hwnd) if hwnd else None

    def _no_admin(self, tool, *windows, app=None):
        """Windows does not let Veronica control a program that runs as administrator. Veronica never tries to get these rights"""
        for hwnd in windows:
            if hwnd and ui.admin(pid_of(hwnd)):
                raise ToolError(wrong(tool, "admin", app=app or self._friendly(hwnd)))

    def _friendly(self, hwnd):
        """The name of the app of a window"""
        path = win.process(pid_of(hwnd))[0] or ""
        name = next((a["name"] for a in self._list() if a["target"] and a["target"].lower() == path.lower()), None)
        return name or Path(path).stem.capitalize() or "This app"

    def _office(self, hwnd):
        """The user's rule of 2026-12-28: the activation window of Office is closed with its button "Close", then the app is used.
        Only this window, only this button, never "Change Product Key". Every other window waits for the user. True: it was there and is gone"""
        with self.office_one:                                # the command and the background never press together
            return self._office_close(hwnd)

    def _office_close(self, hwnd):
        small = ui.waiting(hwnd) if self.close_office() else None
        if not small or win.title(small) != "Microsoft Office Activation Wizard" or Path(win.process(pid_of(small))[0] or "").name.lower() not in OFFICE:
            return False
        close = [x for x in ui.names(small) if x["name"].replace("&", "") == "Close" and x["kind"] == "button" and x["on"] and not x["where"].startswith("top")]             # not the X in the title bar
        if not close or not ui.press_it(small, close[-1]["id"], close[-1]["name"]):
            return False
        end = time.monotonic() + 3
        while win.is_window(small) and win.is_visible(small):
            if time.monotonic() > end:
                return False
            time.sleep(0.05)
        self.tell("I closed the Office activation window.")
        return True

    def _office_start(self, program):
        """Office was just started: its activation window comes a moment later and is closed in the background. The command does not wait for it, only a step that needs the window: _settled()"""
        if not self.close_office():
            return
        new = self.office_new = {"window": threading.Event(), "over": threading.Event(), "since": time.monotonic()}         # since: the start, then the first window

        def work():
            began, end = time.monotonic(), time.monotonic() + self.office_wait[1]
            while time.monotonic() < end:
                try:
                    mine = [x["hwnd"] for x in win.windows() if Path(x["path"]).name.lower() == program]
                    if any(self._office(x) for x in mine) or new["window"].is_set() and not mine:
                        break
                    if mine and not new["window"].is_set():
                        new["since"] = time.monotonic()
                        new["window"].set()
                except OSError:                              # the window went away just now
                    pass
                time.sleep(0.1 if time.monotonic() - began < 15 else 0.5)
            new["window"].set(), new["over"].set()
        threading.Thread(target=work, daemon=True).start()

    def _settled(self, use=True):
        """Did a step just before start Office? Then its window must be there, and if it is used now, its activation window gets a moment to come. use=False: another app is opened, only the order of the windows counts"""
        new = self.office_new
        if use:
            self.office_new = None
        for event, seconds in ((new["window"], 10), (new["over"], self.office_wait[0]))[:1 + use] if new else ():
            while not event.is_set() and time.monotonic() - new["since"] < seconds and not self.stopped():
                event.wait(0.05)

    def _asks_itself(self, hwnd):
        """A window that only the user may answer: one that came when the app was opened, or one about activation"""
        small = ui.waiting(hwnd)
        if not small:
            return None
        came = self.want and time.monotonic() < self.want["until"] and pid_of(small) == self.want["pid"]
        return small if came or re.search(r"(?i)activat|licen[cs]e|product key|aktivier", ui.texts(small)) else None

    def _ready(self, tool, real=None):
        """The right window, in front. Returns {"real": {"hwnd"}} and maybe "must": a question"""
        self._settled()
        came = self._new_window()
        hwnd = (real or {}).get("hwnd") or self._aim()
        if not hwnd or not win.is_window(hwnd):
            raise ToolError(wrong(tool, "no_window"))
        self._no_admin(tool, hwnd)
        owner = win.owner(hwnd)
        if self._office(hwnd):
            time.sleep(0.2)
            hwnd = hwnd if win.is_window(hwnd) and win.is_visible(hwnd) else self._aim() or owner
        app, small = self._friendly(hwnd), self._asks_itself(hwnd)
        if small:                                            # never clicked away: the user answers it
            say, end, owner = wrong(tool, "needs_answer", app=app), time.monotonic() + 45, win.owner(small)
            self.tell(say)
            while win.is_window(small) and win.is_visible(small):
                if time.monotonic() > end or self.stopped():
                    raise ToolError(say)
                time.sleep(0.1)
            time.sleep(0.3)
            hwnd = self._aim() or owner
            if not hwnd or self._asks_itself(hwnd):
                raise ToolError(say)
        out = {"real": {"hwnd": hwnd}}
        if not ui.bring(hwnd):
            out["must"] = SAY["not_front"].replace("{app}", app)
        if not came:                                         # never without a Yes
            title = safety.clean(win.title(hwnd), 50)
            out["must"] = SAY["no_new_window"].replace("{do}", INTO[tool]).replace("{window}", title if app.lower() in title.lower() else f"{title} ({app})" if title else app)
        return out

    def _again(self, tool, hwnd):
        """Just before the keys: the user may have clicked Yes in the window of Veronica"""
        if not win.is_window(hwnd):
            raise ToolError(wrong(tool, "no_window"))
        if not ui.bring(hwnd) or not ui.hands_off() or not ui.bring(hwnd, 0.3):
            raise ToolError(wrong(tool, "not_front", app=self._friendly(hwnd)))
        if tool != "ui.scroll" and tool != "ui.click":
            try:
                safety.no_terminal(safety.front_window(hwnd))
            except safety.Refused as e:
                raise ToolError(e.args[0])

    def _about(self, tool, hwnd):
        """What a small question window is about, and for enter and space the button that they would press. "Yes" there can mean "delete for good". Returns its dangerous words, or raises"""
        risky = LIST["ui.click"]["asks"]["only_if"][0]["real_name_has"]
        at = self._focus(hwnd) if tool == "ui.press" else None
        if at and not at["writes"] and any(has_words(at["name"], [x]) for x in risky):
            return at["name"]
        if not ui.waiting(hwnd) and safety.front_window(hwnd)["class"] != "#32770":
            return ""
        text = ui.texts(hwnd)
        if has_words(text, safety.S["forever"]):
            raise ToolError(wrong(tool, "forever"))
        return " ".join(x for x in risky if has_words(text, [x]))

    def _focus(self, hwnd, seconds=1.0):
        """The thing that enter and space would press. A window that has just come to the front needs a moment. None: it can't be read"""
        end = time.monotonic() + seconds
        while True:
            at = ui.focus(hwnd)
            if at and at["same"]:
                return at
            if time.monotonic() > end:
                return None
            time.sleep(0.03)

    def _pressed(self, hwnd, seconds=1.0):
        """-> (what enter and space would press, to compare it later, and why this is not sure: a name of a sentence in SAY, or None)"""
        at = self._focus(hwnd, seconds)
        if not at:
            return None, "no_focus"
        mark = [at["kind"], at["id"], "" if at["writes"] else at["name"]]
        return mark, "no_name" if at["button"] and not at["name"].strip() else None if at["known"] else "no_focus"

    def _silent(self, hwnd):
        """A small question window that does not tell what it asks"""
        return bool(ui.waiting(hwnd) or safety.front_window(hwnd)["class"] == "#32770") and not ui.tells(hwnd)

    # ---- buttons and keys ----
    def ui_list(self):
        self._settled()
        hwnd = self._aim()
        if not hwnd:
            raise ToolError(wrong("ui.list", "no_window"))
        self._no_admin("ui.list", hwnd)
        found = self._names(hwnd, lambda x: len(x) > 5)
        items = list(dict.fromkeys(f"{x['name'][:80]}  ({x['kind']})" for x in found if x["on"] and x["kind"] not in ("entry", "text box")))
        if not items:
            raise ToolError(wrong("ui.list", "no_names"))
        return {"items": items[:60] + [f"and {len(items) - 60} more"] * (len(items) > 60)}

    def _names(self, hwnd, enough):
        """A browser only starts to tell its names when somebody asks: so ask again for a moment"""
        end = time.monotonic() + 1.5
        while True:
            try:
                found = ui.names(hwnd)
            except OSError:
                found = []
            if enough(found) or time.monotonic() > end:
                return found
            time.sleep(0.15)

    def find_ui_click(self, target):
        ready = self._ready("ui.click")
        hwnd, plain = ready["real"]["hwnd"], lambda x: " ".join(re.sub(r"[^\w+\- ]", " ", x.lower().replace("&", "")).split()) or x.strip().lower()          # only signs, for example "?": they must be the same
        say = plain(target)
        short = re.sub(r"^the | (button|tab|link|menu|icon|checkbox|option)$", "", say) or say
        exact = lambda found: [x for x in found if plain(x["name"]) in (say, short)]
        link = None if MAC else link_target(target)          # "second link", "pricing link"
        if link and link[0] == "place":
            exact = lambda found: [x for x in found if plain(x["name"]) == say]           # not "last" alone: many pages have a button "Last"
        page = ui.page(hwnd, link[1]) if link and link[0] == "place" and self._browser(hwnd) else None
        if page and page["cut"]:                             # what was not read could come before
            raise ToolError(wrong("ui.click", "cut_page"))
        found = self._names(hwnd, exact if not link else lambda found: exact(found) or any(x["kind"] == "link" for x in found))
        mine = exact(found)
        if link:                                             # not the line of a list around the same link
            mine = [x for x in mine if x["kind"] in ("link", "button")] or mine
        if link and self._browser(hwnd) and (not mine or any(x["kind"] == "link" for x in mine)):
            out = self._find_link(ready, target, *link, mine, page)
            if out:
                return out
        elif link and not mine and (link[0] == "place" or not any(link[1].lower() in x["name"].lower() for x in found)):
            raise ToolError(wrong("ui.click", "no_page"))
        if not mine:                                         # never click something with another name, only tell its name
            close = sorted((x["name"] for x in found if set(short.split()) <= set(plain(x["name"]).split()) or near(short, plain(x["name"]))), key=len)
            raise ToolError(wrong("ui.click", "other_name", found=safety.clean(close[0])) if close else wrong("ui.click", "not_found", target=target))
        mine = [x for x in mine if x["on"]]
        if not mine:
            raise ToolError(wrong("ui.click", "off", target=target))
        sure = short in SURE
        about = self._about("ui.click", hwnd) if sure else ""
        if sure and self._silent(hwnd):
            ready.setdefault("must", SAY["silent"].replace("{app}", self._friendly(hwnd)).replace("{do}", f'click "{mine[0]["name"]}"'))
        strange = win.language() not in LANGUAGES            # the lists of risky words do not know this language
        out = [{"label": f"{x['name']}  ({x['kind']}, {x['where']})", "real": {"hwnd": hwnd, "name": x["name"], "id": x["id"], **({"foreign": True} if strange else {}), **({"about": about} if about else {}), **({"sure": True} if sure else {})}} for x in mine]
        must = {"must": ready["must"]} if "must" in ready else {}
        return {**out[0], **must} if len(out) == 1 else {"choose": [{**x, **must} for x in out], "ask": SAY["choose_button"]}

    def _browser(self, hwnd):
        return Path(win.process(pid_of(hwnd))[0] or "").name.lower() in BROWSERS

    def _find_link(self, ready, target, how, which, exact, page=None):
        """A link of the web page in front, by its place (which: 1 = first, -1 = last) or by its name. exact: the buttons and links that have exactly this name"""
        hwnd, no = ready["real"]["hwnd"], lambda say, **words: ToolError(wrong("ui.click", say, **words))
        plain = lambda x: words(x.replace("&", " "))
        ids, heard = [tuple(x["id"]) for x in exact], set(plain(which)) if how == "name" else None
        if how == "name":
            page = ui.page(hwnd, None, lambda name: heard <= set(plain(name)))
        if exact and how == "name" and (not page or page["two"] or page["busy"] or page["cut"]):
            return None                                      # a button or link with exactly this name: as without a web page, by its name and number
        if not page:                                         # a browser tells nothing about a page that another window covers
            raise no("covered" if "must" in ready or win.user32.GetForegroundWindow() != hwnd else "no_page")
        if page["two"]:
            raise no("two_pages")
        if page["busy"]:
            raise no("busy_page")
        links, kind = page["links"], "result" if page["search"] and how == "place" else "link"
        if page["cut"]:
            raise no("cut_page")
        if how == "place":
            if len(links) < abs(which):
                raise no("few_links" if links else "no_links", n=len(links), links=kind + "s" * (len(links) != 1))
            mine = [links[which - 1 if which > 0 else 0]]
        elif exact:
            known = {tuple(x["id"]): x for x in links + page["more"]}
            mine = [x for x in links if tuple(x["id"]) in ids]
            if len(mine) < len([x for x in exact if x["on"]]):                    # one of them is a button, or no link of the page: as before, without the address
                mine = [known.get(tuple(x["id"])) or {"name": x["name"], "id": x["id"], "kind": x["kind"]} for x in exact if x["on"]]
        else:
            links = links or page["more"]                    # not in view now: it still asks with the real name
            same = [x for x in links if plain(x["name"]) == plain(which)]          # only other signs, for example "Pricing »"
            exact, links = bool(same), same or links
            mine = links
            if not mine:
                raise no("not_found", target=target)
        if not mine:
            raise no("off", target=target)
        mine = list({x["to"] if ui.one_place(x.get("to", ""), page["address"]) else str(x["id"]): x for x in reversed(mine)}.values())[::-1]          # each address once
        strange = win.language() not in LANGUAGES
        out = []
        for x in mine:
            site, name = ui.website(x.get("to", "")), safety.clean(x["name"])
            title = name if x["name"] else f"a link without a name ({site or 'it does not tell its website'})"
            real = {"hwnd": hwnd, "name": x["name"] or title, "id": x["id"], **({"foreign": True} if strange else {}), **({"title": x["name"], "page": page["address"], "address": x["address"]} if "address" in x else {})}
            if x["name"].strip().lower() in SURE:
                real["sure"], about = True, self._about("ui.click", hwnd)
                if about:
                    real["about"] = about
            must = [ready["must"]] if "must" in ready else []
            if not x["name"]:
                must.append(SAY["no_link_name"].replace("{site}", site or "an address that it does not tell"))
            elif how == "name" and not exact and len(mine) == 1 or how == "place" and (page["unsure"] or self.later and self.later.plan):          # only a part of the name fits. Or another window covers a link, so the number can be wrong. Or a later plan: nobody knew then which link it is
                must.append(SAY["click_link"].replace("{name}", name))
            out.append({"label": f"{title}  ({x.get('kind', 'link')}{', ' + site if site else ''})", "real": real, **({"must": " ".join(must)} if must else {})})
        return {k: v for k, v in out[0].items() if k != "label"} if len(out) == 1 else {"choose": out, "ask": SAY["choose_link"]}

    def ui_click(self, target, real):
        hwnd = real["hwnd"]
        self._again("ui.click", hwnd)
        moved = lambda: AskAgain(SAY["moved_click"].replace("{app}", self._friendly(hwnd)).replace("{name}", safety.clean(real["name"])))
        if real.get("sure") and self._about("ui.click", hwnd) != real.get("about", ""):         # "Yes" in another question than before
            raise moved()
        if not (ui.press_link(hwnd, real["id"], real["title"], real["page"], real["address"]) if "page" in real else ui.press_it(hwnd, real["id"], real["name"])):                 # it looks for exactly this button with exactly this name, directly before the click
            raise moved()
        self.want = self.new = None
        return {"clicked": real["name"], **({"link": True} if "page" in real else {})}

    def find_ui_type(self, text):
        self._new_window()                                   # before the look at the window in front: it may still be the old one
        hwnd = self._aim()
        if hwnd and self._terminal(hwnd):
            return {"real": {"hwnd": hwnd}}                  # the safety check says no, nothing comes to the front
        out = self._ready("ui.type")
        hwnd, end, at = out["real"]["hwnd"], time.monotonic() + 2, None
        while "must" not in out:                             # an app that was just opened needs a moment until its text box takes letters
            at = ui.focus(hwnd)
            if at and at["same"] and at["writes"] or time.monotonic() > end:
                break
            time.sleep(0.05)
        if at and at["same"] and re.match(r"(?i)terminal\b", at["name"]):
            raise ToolError(safety.SAY["terminal"])
        if at and at["same"] and at["button"]:               # letters on a button: a space would press it. Never, also not after a Yes
            boxes = [x for x in ui.names(hwnd) if x["kind"] == "text box" and x["on"]]
            if len(boxes) == 1 and ui.press_it(hwnd, boxes[0]["id"], boxes[0]["name"]):
                time.sleep(0.05)
                at = ui.focus(hwnd)
            if not at or at["button"]:
                raise ToolError(wrong("ui.type", "on_button"))
        if "must" not in out and at and at["same"] and at["filled"] and self.want and self.want.get("opened"):        # Notepad brings back old notes: "open notepad and type hello" must not write into them
            out["must"] = SAY["old_text"].replace("{app}", self._friendly(hwnd))
        if "must" not in out and not (at and at["same"] and at["writes"]):
            out["must"] = SAY["no_text_box"].replace("{app}", self._friendly(hwnd))
        return out

    def ui_type(self, text, real):
        hwnd = real["hwnd"]
        self._again("ui.type", hwnd)
        at = ui.focus(hwnd)
        if at and at["button"]:                              # the place has changed while Veronica asked
            raise ToolError(wrong("ui.type", "on_button"))
        if at and re.match(r"(?i)terminal\b", at["name"]):   # also after a Yes: the question was about the window, not about the terminal in it
            raise ToolError(safety.SAY["terminal"])
        end = time.monotonic() + 170                         # before the time limit of the engine: no letter comes after "it took too long"
        n, how = ui.type_text(*([hwnd] if MAC else []), text, lambda: ui.is_front(hwnd) and not self.stopped() and time.monotonic() < end)
        self.want = self.new = None
        if how.startswith("shows "):                         # letters are missing or others are there: never "I typed"
            shown = how[6:].replace("\n", " ")
            raise MaybeDone(wrong("ui.type", "differs", text=shown if len(shown) <= 200 else "... " + shown[-200:]))
        if n >= len(text):
            return {} if how == "right" else {"unchecked": True}
        if n < len(text):
            raise (MaybeDone if n else ToolError)(wrong("ui.type", "halted" if ui.is_front(hwnd) else "stopped", n=n))

    def _terminal(self, hwnd):
        try:
            safety.no_terminal(safety.front_window(hwnd))
        except safety.Refused:
            return True
        return False

    def find_ui_press(self, keys):
        self._new_window()
        hwnd = self._aim()
        if hwnd and self._terminal(hwnd):
            return {"real": {"hwnd": hwnd}}
        out, ks = self._ready("ui.press"), set(keys.split())
        hwnd, app = out["real"]["hwnd"], lambda: self._friendly(out["real"]["hwnd"])
        about, doubt = self._about("ui.press", hwnd) if ks & ANSWERS else "", None
        if about:
            out["real"]["about"] = about
        if ks & {"enter", "space"}:                          # not knowing means asking
            out["real"]["focus"], doubt = self._pressed(hwnd)
        if ks & ANSWERS and self._silent(hwnd):
            doubt = doubt or "silent"
        if ks & {"enter", "space"} and ks - {"enter", "space"} - HOLDING and not doubt:          # "tab enter": after tab another button has the focus than the one that was looked at
            doubt = "moves"
        if doubt:
            out["real"]["doubt"] = doubt
            say = SAY[doubt].replace("{app}", app()).replace("{do}", f"press {keys}").replace("{keys}", keys)
            out["must"] = f"{out['must']} {say}" if "must" in out else say
        return out

    def ui_press(self, keys, real):
        ks = set(keys.split())
        if not ui.split_keys(keys)[1] and ks != {"win"} and ks != {"alt"} or {"ctrl", "alt", "delete"} <= ks or {"win", "l"} <= ks:
            raise ToolError(wrong("ui.press", "blocked"))
        hwnd, part = real["hwnd"], None
        self._again("ui.press", hwnd)

        def moved():
            at = self._focus(hwnd, 0.3)
            now = f'"{safety.clean(at["name"])}"' if at and at["name"].strip() else "something without a name" if at else "something that I can't read"
            return AskAgain(SAY["moved"].replace("{app}", self._friendly(hwnd)).replace("{now}", now).replace("{keys}", keys))
        if ks & ANSWERS and self._about("ui.press", hwnd) != real.get("about", ""):
            raise moved()
        if ks & {"enter", "space"}:                          # the last look, directly before the key
            part = ui.keys_go_to(hwnd)
            if self._pressed(hwnd, 0.3)[0] != real.get("focus"):
                raise moved()
        still = lambda: ui.is_front(hwnd) and (not ks & {"enter", "space"} or ui.keys_go_to(hwnd) == part)
        if not ui.press_keys(*([hwnd] if MAC else []), keys, still):
            raise moved() if ks & {"enter", "space"} and not still() else ToolError(wrong("ui.press", "blocked"))
        self.want = self.new = None
        time.sleep(0.05)

    def find_ui_scroll(self, by):
        return self._ready("ui.scroll")

    def ui_scroll(self, by, real):
        self._again("ui.scroll", real["hwnd"])
        if not ui.scroll(real["hwnd"], by):
            raise MaybeDone(wrong("ui.scroll", "not_front", app=self._friendly(real["hwnd"])))
        self.new = None
        return {"undo": {"tool": "ui.scroll", "args": {"by": -by}, "real": {"hwnd": real["hwnd"]}}}

    # ---- windows ----
    def _window(self, tool, name):
        """The front window of an app, else a window with these words in its title. None: it is not open"""
        app = self._app(name, False)
        mine = self._windows(app, name)
        if not mine:
            mine = [x for x in win.windows() if x["pid"] != os.getpid() and fits(name, x["title"], True) >= 3]
        if mine:
            self._no_admin(tool, mine[0]["hwnd"], app=app and app["name"])
        return mine[0] if mine else None

    def find_window_switch(self, name):
        return {"real": {}}

    def window_switch(self, name, real):
        self._settled()
        stay = self.before.window()
        x = {"hwnd": real["hwnd"], "pid": pid_of(real["hwnd"])} if real.get("hwnd") else self._window("window.switch", name)
        if not x:                                            # not running: open it
            if not self._app(name, True):
                raise ToolError(wrong("window.switch", "not_installed", name=name))
            return self.app_open(name)
        if not win.is_window(x["hwnd"]):
            raise ToolError(wrong("window.switch", "not_open", name=name))
        self._no_admin("window.switch", x["hwnd"])           # also for Undo, where the window is already known
        small = ui.waiting(x["hwnd"])
        if small:
            x = {**x, "hwnd": small}
        if not self._show(x, stay):
            raise ToolError(wrong("window.switch", "not_front", app=name))
        if small and self._asks_itself(small):
            self.tell(wrong("window.switch", "needs_answer", app=self._friendly(small)))
        return {"undo": {"tool": "window.switch", "args": {"name": self._friendly(stay)}, "real": {"hwnd": stay}}} if stay and stay != x["hwnd"] else {}

    def seen_window_switch(self, args, result):
        return bool(self.want) and win.front() in {self.want["hwnd"]} | {x["hwnd"] for x in win.windows() if x["pid"] == self.want["pid"]}

    def window_arrange(self, side, name=None):
        self._settled()
        if name:
            x = self._window("window.arrange", name)
            if not x:
                raise ToolError(wrong("window.arrange", "not_open", name=name))
            hwnd = x["hwnd"]
        else:
            hwnd = self._aim()
            if not hwnd or safety.front_window(hwnd)["class"] in ("Progman", "WorkerW"):
                raise ToolError(wrong("window.arrange", "no_window"))
            self._no_admin("window.arrange", hwnd)
        old = win.placement(hwnd)
        if not win.arrange(hwnd, side):
            raise ToolError(wrong("window.arrange", "fixed_size"))
        return {"undo": {"back": {"windows": [[hwnd, pid_of(hwnd), old]]}}}

    def seen_window_arrange(self, args, result):
        return win.is_arranged(result["undo"]["back"]["windows"][0][0], args["side"])

    def back_window_arrange(self, windows):
        """Only windows that are still the same ones"""
        mine = [(h, old) for h, pid, old in windows if win.is_window(h) and pid_of(h) == pid]
        if not mine:
            raise ToolError(wrong("window.arrange", "no_window"))
        for h, old in reversed(mine):                        # the front one last, so the order stays
            win.put_back(h, old)

    def window_desktop(self):
        self._settled()
        mine = [[x["hwnd"], x["pid"], win.placement(x["hwnd"])] for x in win.windows() if x["pid"] != os.getpid() and not win.user32.IsIconic(x["hwnd"])]
        for h, _, _ in mine:
            win.user32.ShowWindowAsync(h, 11 if not win.user32.IsWindowEnabled(h) else 7)
        end = time.monotonic() + 1.5
        while time.monotonic() < end and any(win.is_window(h) and not win.user32.IsIconic(h) for h, _, _ in mine):
            time.sleep(0.02)
        return {"undo": {"back": {"windows": mine}}} if mine else {}

    def back_window_desktop(self, windows):
        self.back_window_arrange(windows)

    # ---- music ----
    def _music(self, tool):
        what, end = tool.split(".")[1], time.monotonic() + 0.8
        try:
            while not self._players() and time.monotonic() < end:        # between two songs an app plays nothing for a moment
                time.sleep(0.05)
            with win.Media() as media_apps:
                loud, quiet = ([x for x in media_apps if x["status"] == s] for s in (win.PLAYING, win.PAUSED))
                if not loud and not quiet:
                    raise ToolError(wrong(tool, "no_player"))
                if what == "play" and loud or what == "pause" and not loud:
                    return {}                                # it is so already
                media = win.Media.current
                todo = loud if what == "pause" else (loud or quiet)[:1]
                if what in ("next", "previous") and not todo[0][what]:
                    raise ToolError(wrong(tool, "cant"))
                said, many = [media.do(x, what) for x in todo], [x["app"] for x in todo]
                if not any(said):
                    raise ToolError(wrong(tool, "cant"))
                want, end = {"play": win.PLAYING, "pause": win.PAUSED}.get(what), time.monotonic() + 3
                while want and time.monotonic() < end and any(media.now(x["session"])["status"] != want for x in todo):
                    time.sleep(0.03)
        except win.NoMedia:
            raise ToolError("This Windows has no media part, so I can't control the music. I changed nothing.")
        except OSError as e:
            raise MaybeDone(str(e))
        if what == "pause" and len(many) > 1:
            return {"undo": {"back": {"apps": many}}}
        return {"undo": {"tool": "music.pause" if what == "play" else "music.play", "args": {}}} if want else {}

    def music_play(self):
        return self._music("music.play")

    def music_pause(self):
        return self._music("music.pause")

    def back_music_pause(self, apps):
        """Several apps were paused: all of them play again"""
        with win.Media() as media_apps:
            for x in media_apps:
                if x["app"] in apps and x["status"] == win.PAUSED:
                    win.Media.current.do(x, "play")

    def music_next(self):
        return self._music("music.next")

    def music_previous(self):
        return self._music("music.previous")

    def _players(self):
        with win.Media() as media_apps:
            return any(x["status"] in (win.PLAYING, win.PAUSED) for x in media_apps)

    def _loud(self):
        with win.Media() as media_apps:
            return any(x["status"] == win.PLAYING for x in media_apps)

    def seen_music_play(self, args, result):
        return self._loud()

    def seen_music_pause(self, args, result):
        return not self._loud()

    # ---- the screen ----
    def screen_capture(self):
        self._settled()
        to = Path(safety.MAIN["Pictures"]) / "Screenshots"
        try:
            to.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(to).free < 100 * 2 ** 20:
                raise ToolError(wrong("screen.capture", "full"))
            p = free_name(to / f"Screenshot {datetime.now():%Y-%m-%d %H%M%S}.png")
            win.picture(p)
        except OSError:
            raise ToolError(wrong("screen.capture", "failed"))
        self._changed(p)
        s = p.stat()
        return {"path": str(p), "undo": {"tool": "fs.delete", "args": {"path": str(p)}, "if": {"same": {"path": str(p), "was": [s.st_size, s.st_mtime_ns]}}}}

    def seen_screen_capture(self, args, result):
        return Path(result["path"]).stat().st_size > 0

    def screen_off(self):
        if not win.screen_off():
            raise MaybeDone(wrong("screen.off", "failed"))
        return {}

    def _brightness(self, tool, change):
        try:
            old = win.get_brightness()
            now = win.set_brightness(max(0, min(100, change(old))))
        except OSError:
            raise ToolError(wrong(tool, "no_light"))
        return {"now": now, "undo": {"tool": "brightness.set", "args": {"level": old}}}

    def brightness_set(self, level):
        return self._brightness("brightness.set", lambda old: level)

    def brightness_change(self, by):
        return self._brightness("brightness.change", lambda old: old + by)

    def seen_brightness_set(self, args, result):
        return abs(win.get_brightness() - args["level"]) <= 10        # some screens know only 11 steps

    def seen_brightness_change(self, args, result):
        return win.get_brightness() == result["now"]

    # ---- information ----
    def device_battery(self):
        b = win.battery()
        if b["level"] is None:
            raise ToolError(wrong("device.battery", "no_battery"))
        return {"level": b["level"], "charging": b["charging"], "text": f"The battery is at {b['level']} %{' and charging' if b['charging'] else ', the charger is connected' if b['plug'] else ''}."}

    def clock_get(self, place=None):
        if not place:
            return {"text": f"It is {places.say(datetime.now())}."}
        try:
            name, zone = places.look(place)
        except places.Several:
            raise ToolError(wrong("clock.get", "several", place=place))
        except places.Unknown:
            raise ToolError(wrong("clock.get", "unknown_place", place=place))
        return {"text": f"In {name} it is {places.say(datetime.now(ZoneInfo(zone)))}."}

    def calc_run(self, expression):
        try:
            return {"text": f"{' '.join(expression.split())} = {calc.calculate(expression)}"}
        except ZeroDivisionError:
            raise ToolError(wrong("calc.run", "zero"))
        except (calc.BadSum, RecursionError):
            raise ToolError(wrong("calc.run", "bad_sum"))

    def system_info(self, about):
        key = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
        try:
            if about == "cpu_use":
                n = win.cpu_use()
                return {"text": f"The processor is {n} % busy.", "value": n}
            total, used, built = win.memory()
            if about == "memory_use":
                return {"text": f"{used} % of the memory is in use.", "value": used}
            if about == "memory":
                return {"text": f"This PC has {built / 2 ** 30:.0f} GB of memory."}
            if about == "processor":
                return {"text": "The processor is " + " ".join(win.read_registry(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString").replace("(R)", "").replace("(TM)", "").split()) + "."}
            name, build = win.read_registry(key, "ProductName"), win.read_registry(key, "CurrentBuildNumber")
            if int(build) >= 22000:                          # Windows 11 still calls itself 10 there
                name = name.replace("Windows 10", "Windows 11")
            version = ""
            for value in ("DisplayVersion", "ReleaseId"):    # an older Windows 10 has only the second one
                try:
                    version = version or f", version {win.read_registry(key, value)}"
                except OSError:
                    pass
            return {"text": f"This is {name}{version}, build {build}."}
        except (OSError, ValueError):
            raise ToolError(wrong("system.info", "failed"))

    # ---- time and notes ----
    def notify(self, text):
        if not self.bell("notify", text):
            raise ToolError(wrong("notify", "failed"))

    def _keep_ring(self, tool, text, schedule):
        if not self.later:
            raise ToolError(wrong(tool, "failed"))
        try:
            sid = self.later.add_ring(tool.split(".")[0], text, schedule)
        except OSError:
            raise ToolError(wrong(tool, "failed"))
        if not sid:
            raise ToolError(wrong(tool, "past"))
        return {"undo": {"back": {"number": sid}}}

    def reminder_set(self, text, when):
        return self._keep_ring("reminder.set", text, when)

    def alarm_set(self, when):
        return self._keep_ring("alarm.set", "Your alarm is ringing.", when)

    def timer_set(self, seconds):
        end = self.later.engine.clock() + timedelta(seconds=seconds) if self.later else None
        return self._keep_ring("timer.set", f"{spoken_length(seconds).capitalize()} is over." if seconds in (1, 60, 3600) else f"{spoken_length(seconds).capitalize()} are over.", {"at": end and end.isoformat()})

    def _seen_ring(self, args, result):
        return self.later.waits(result["undo"]["back"]["number"])
    seen_reminder_set = seen_alarm_set = _seen_ring

    def seen_timer_set(self, args, result):
        return args["seconds"] < 3 or self._seen_ring(args, result)

    def back_reminder_set(self, number):
        with self.later.lock:
            if not self.later.waits(number):
                raise ToolError(wrong("reminder.set", "rang"))
            self.later.cancel(number)
    back_alarm_set = back_timer_set = back_reminder_set

    def _notes(self, tool):
        """All notes. A file that can't be read is never written over"""
        if not self.notes.exists():
            return []
        data = load(self.notes)
        if not data or not isinstance(data.get("notes"), list):
            raise ToolError(wrong(tool, "failed"))
        return data["notes"]

    def _save_notes(self, tool, notes):
        try:
            self.notes.parent.mkdir(parents=True, exist_ok=True)
            save(self.notes, {"notes": notes}, True)
        except OSError:
            raise ToolError(wrong(tool, "failed"))

    def note_add(self, text):
        notes = self._notes("note.add")
        new = {"id": max([x["id"] for x in notes], default=0) + 1, "time": datetime.now().isoformat(timespec="seconds"), "text": text}
        self._save_notes("note.add", notes + [new])
        return {"undo": {"back": {"number": new["id"]}}}

    def seen_note_add(self, args, result):
        return any(x["id"] == result["undo"]["back"]["number"] and x["text"] == args["text"] for x in self._notes("note.add"))

    def back_note_add(self, number):
        notes = self._notes("note.add")
        if not any(x["id"] == number for x in notes):
            raise ToolError(wrong("note.add", "gone"))
        self._save_notes("note.add", [x for x in notes if x["id"] != number])

    def note_list(self):
        """The last 20, the newest first"""
        notes = self._notes("note.list")[-20:][::-1]
        if not notes:
            raise ToolError(wrong("note.list", "empty"))
        return {"items": [f"{datetime.fromisoformat(x['time']):%d %b, %H:%M}: {x['text']}" for x in notes]}

    # ---- settings of Windows ----
    def settings_open(self, page=None):
        if win.start("ms-settings:" + (LIST["settings.open"]["links"][page] if page else "")):
            raise ToolError(wrong("settings.open", "failed"))

    def _setting(self, name):
        """"the camera", "night light", "Wi-Fi": in the middle of a sentence"""
        text = safety.setting_name(name)
        return text if text.startswith(("Wi-Fi", "Bluetooth")) else text[0].lower() + text[1:]

    def setting_get(self, name):
        try:
            on = switches.read(name)
        except switches.NoDevice:
            raise ToolError(wrong("setting.get", "no_device", name=self._setting(name).removeprefix("the ")))
        except OSError:
            raise ToolError(wrong("setting.get", "unknown", name=self._setting(name)))
        text = f"{self._setting(name)} is {'on' if on else 'off'}."
        return {"on": on, "text": text[0].upper() + text[1:]}

    def _is(self, name):
        """True, False, or None: can't say"""
        try:
            return switches.read(name)
        except OSError:
            return None

    def setting_set(self, name, on):
        """Windows switches it, or the user on the right page. Then it is read again. It is never tried a second time"""
        way, words = LIST["setting.set"]["ways"][name], {"name": self._setting(name), "on": "ON" if on else "OFF"}
        try:
            old = self._is(name)
        except switches.NoDevice:
            raise ToolError(wrong("setting.set", "no_device", name=words["name"].removeprefix("the ")))
        if old is on:
            return {"same": True}
        back = {"undo": {"tool": "setting.set", "args": {"name": name, "on": not on}}} if old is not None else {}
        warn = safety.warning({"name": name, "on": on}).strip()
        if way["way"] == "direct":
            if warn and not LIST["setting.set"]["asks"]["only_if"].count({"name": name, "on": on}):
                self.tell(f"I turn {words['name']} {words['on']}. {warn}")
            if switches.switch(name, on):
                return back
            if self._is(name) is not old:                    # Windows said no, but something is different
                raise MaybeDone(SAY["not_seen"].replace("{do}", f"turn {words['name']} {words['on']}"))
        if win.start(way.get("otherwise", way["how"])):
            raise ToolError(wrong("setting.set", "not_allowed", **words))
        if old is None:                                      # nobody could see the change
            raise ToolError(wrong("setting.set", "finish", **words))
        self.tell(wrong("setting.set", "finish", **words))
        end = time.monotonic() + 45
        while time.monotonic() < end and not self.stopped():
            if self._is(name) is on:
                return back
            time.sleep(0.3)
        raise ToolError(wrong("setting.set", "not_yet", **words))

    def seen_setting_set(self, args, result):
        end = time.monotonic() + 6
        while True:
            now = self._is(args["name"])
            if now is args["on"] or time.monotonic() > end:
                return None if now is None else now is args["on"]
            time.sleep(0.1)

    # ---- power. The question comes before, from the safety check ----
    def power_set(self, to):
        kind, count = win.sleep_kind() if to == "sleep" else None, LIST["power.set"]["countdown"]
        if to == "sleep" and not kind:
            raise ToolError(wrong("power.set", "no_sleep"))
        if self.count(count["text"].replace("{To}", to.capitalize()), count["later_seconds" if self.later and self.later.running and to != "sleep" else "seconds"]) is not True or self.stopped():
            raise ToolError(wrong("power.set", "cancelled"))
        if to == "sleep":
            win.sleep_now(kind)
        elif not win.power_off(to):
            raise ToolError(wrong("power.set", "failed"))

    # ---- files ----
    def _inside(self, p):
        return self.roots is None or any(safety.inside(p, r) for r in self.roots)

    def _walk(self, top):
        """Everything below a folder, without links, hidden and system things"""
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
                if s.st_file_attributes & (stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM | stat.FILE_ATTRIBUTE_REPARSE_POINT) or e.name.startswith("."):
                    continue
                folder = e.is_dir(follow_symlinks=False)
                if folder:
                    stack.append(Path(e.path))
                yield Path(e.path), folder, s

    def _look(self, query=None, kind=None, folders=None, when=None, big=None, order=None, most=50):
        """In the index, or without one in the test folders themselves"""
        if self.index:
            return self.index.search(query, kind, folders, when, big, order, most)
        if self.roots is None:
            raise ToolError(SAY["no_index"])
        found = []
        for top in self.roots if folders is None else folders:
            for p, is_folder, s in self._walk(top):
                if kind and (is_folder != (kind == "folder") or not is_folder and p.suffix.lower() not in KINDS[kind].split()):
                    continue
                points = fits(query, p.name, True) if query else 1
                if points and (not when or when[0].timestamp() <= s.st_mtime < when[1].timestamp()) and (not big or not is_folder and (s.st_size > big[1]) == (big[0] == "above")):
                    found.append((points, {"path": str(p), "name": p.name, "folder": str(p.parent), "size": s.st_size, "date": s.st_mtime}))
        best = max((p for p, _ in found), default=0)
        found = sorted((x for p, x in found if p == best), key=lambda x: x["size"] if order in ("biggest", "smallest") else x["date"], reverse=order not in ("oldest", "smallest"))
        return found[:most], len(found)

    def _folders(self, name, tool):
        """A folder in the words of the user -> all paths that fit"""
        if name in self.places:
            found = [self.places[name]]
        elif name == "usb":
            found = [r for r in drives() if is_usb(r) and drive_number(r)]
        elif re.fullmatch(r"[A-Za-z] drive", name):
            found = [name[0].upper() + ":\\"]
        elif name in safety.MAIN or re.search(r"[\\/]", name):
            found = [os.path.realpath(safety.MAIN.get(name, name))]
        else:
            points = [(fits(name, x["name"]), x["path"]) for x in self._look(name, "folder", most=20)[0]]
            best = max((p for p, _ in points), default=0)
            found = [path for p, path in points if p == best and p >= 3]
        found = [str(f) for f in found if os.path.isdir(f) and self._inside(f)]
        if not found:
            raise ToolError(wrong(tool, "no_folder", folder={"usb": "of a pen drive"}.get(name, name)))
        return found

    def _one_folder(self, name, tool):
        """For a tool that changes something: if several folders fit, the user takes one"""
        found = self._folders(name, tool)
        if len(found) == 1:
            return {"args": {"folder": found[0]}}
        return {"ask": SAY["choose_folder"], "choose": [{"name": Path(f).name, "path": f, "label": f, "args": {"folder": f}} for f in found]}

    def _find(self, tool, query, kind, folder, changed, size, order, most):
        when, big = past(changed, datetime.now()) if changed else None, size and to_size(size)
        if changed and not when:
            raise ToolError(wrong(tool, "bad_time", changed=changed))
        if size and not big:
            raise ToolError(wrong(tool, "bad_size", size=size))
        where = self._folders(folder, tool) if folder else None
        found, total = self._look(query, kind, where, when, big, order, most)
        words = split(query or "")
        if not found and len(words) > 1 and words[-1] in KIND_WORDS and kind in (None, KIND_WORDS[words[-1]]):   # "birthday video": the video with the name birthday
            found, total = self._look(" ".join(words[:-1]), KIND_WORDS[words[-1]], where, when, big, order, most)
        if not found and self.index and not self.index.state("ready"):
            raise ToolError(SAY["building"])
        return found, total, big

    def fs_pick(self, query=None, kind=None, folder=None, changed=None, size=None, order=None):
        found, _, _ = self._find("fs.pick", query, kind, folder, changed, size, order, 20)
        if not found:
            raise ToolError(wrong("fs.pick", "not_found", query=query or {"folder": "a folder"}.get(kind, "a file") + " like that"))
        out = [{"path": x["path"], "name": x["name"]} for x in found]
        return out[0] if order or len(out) == 1 else {"choose": [{**o, "label": f"{x['name']}  ({x['folder']})"} for o, x in zip(out, found)]}

    def fs_search(self, query=None, kind=None, folder=None, changed=None, size=None, order=None):
        found, total, big = self._find("fs.search", query, kind, folder, changed, size, order, 50)
        items = [f"{x['name']}  ({x['folder']}{', ' + nice(x['size']) if big or order in ('biggest', 'smallest') else ''})" for x in found]
        return {"items": items + [f"and {total - len(items)} more"] * (total > len(items)), "count": total}

    def show_list(self, items):
        if not items:
            raise ToolError(wrong("show.list", "empty"))
        self.tell("\n".join(map(str, items)))

    def file_reveal(self, path):
        if not win.reveal(path):
            raise ToolError(wrong("file.reveal", "gone"))

    def _changed(self, *paths):
        """The index learns it at once, so the next command already finds it"""
        for p in paths:
            if self.index:
                try:
                    self.index.update(str(p), True)
                except sqlite3.Error:                        # the helper program learns it from Windows too
                    pass

    def _refused(self, tool, e, p, folder=""):
        """An error of Windows -> one sentence. Nothing was changed"""
        key = {32: "in_use", 33: "in_use", 112: "full", 39: "full", 80: "exists", 183: "exists", 2: "gone", 3: "gone"}.get(getattr(e, "winerror", 0), "not_own")
        if getattr(e, "winerror", 0) == 5 and p.is_dir() and tool in ("fs.rename", "fs.move"):
            key = "in_use"                                   # so Windows says it if a file in the folder is open. A system folder was refused before
        return ToolError(wrong(tool, key, file=p.name, folder=folder, name=p.name))

    def _target(self, tool, p, folder):
        to = Path(folder)
        if os.path.lexists(to / p.name):
            raise ToolError(wrong(tool, "same_place" if to == p.parent else "exists", file=p.name, folder=to.name or str(to)))
        if p.is_dir() and safety.inside(to, p):
            raise ToolError("A folder can't go into itself.")
        return to / p.name

    def _size(self, p):
        """All bytes. A folder with a link in it is left alone: nobody knows where the link goes"""
        if p.is_file():
            return p.stat().st_size
        total = 0
        for top, folders, files in os.walk(p, onerror=self._raise):
            for n in folders + files:
                s = os.lstat(os.path.join(top, n))
                if s.st_reparse_tag in (stat.IO_REPARSE_TAG_SYMLINK, stat.IO_REPARSE_TAG_MOUNT_POINT):
                    raise ToolError("There is a link in this folder, so I leave it.")
                total += s.st_size if stat.S_ISREG(s.st_mode) else 0
        return total

    def _raise(self, e):
        raise e

    def _copy(self, tool, p, new):
        """A folder is copied under another name first, so half a copy never looks like a whole one. Stop, and the end of the time, end it between two files"""
        end = steady() + LIST[tool]["limit_s"] - 5           # after that the engine says "it took too long", so nothing may happen any more
        go = lambda: not self.stopped() and steady() < end
        try:
            total = self._size(p)
            if shutil.disk_usage(new.parent).free < total + 50 * 2 ** 20:
                raise ToolError(wrong(tool, "full"))
            if p.is_file():
                return win.copy_file(p, new)
            half = free_name(new.with_name("Veronica copies " + new.name))
            try:
                was = tree(p)
                win.copy_tree(p, half, go)
                if tree(p) != was:
                    raise ToolError(f"Something in {p.name} was changed while I copied it, so I stopped. The old folder is as it was. Please try again.")
                if self._size(half) != total:
                    raise OSError("not everything was copied")
                if not go():
                    raise Stopped()
                win.rename(half, new)
            except (OSError, shutil.Error, ToolError, Stopped):
                self._sweep(half)                            # only what was made here just now
                raise
            return was
        except Stopped:
            raise ToolError(f"I stopped before {p.name} was copied. The old folder is as it was.")
        except shutil.Error:
            raise ToolError(wrong(tool, "in_use", file=p.name))
        except OSError as e:
            raise self._refused(tool, e, p, new.parent.name)

    def _sweep(self, half):
        """Takes the own half copy away, also files that are read-only"""
        def again(fn, path, _):
            try:
                os.chmod(path, stat.S_IWRITE | stat.S_IREAD | (stat.S_IEXEC if os.path.isdir(path) else 0))
                fn(path)
            except OSError as e:
                log.error("half a copy", e)
        if os.path.lexists(half):
            shutil.rmtree(half, onerror=again)

    def find_fs_copy(self, path, folder):
        return self._one_folder(folder, "fs.copy")

    def fs_copy(self, path, folder, real=None):
        p = Path(path)
        new = self._target("fs.copy", p, folder)
        self._copy("fs.copy", p, new)
        self._changed(new)
        s = new.stat()
        rule = {"tree": {"path": str(new), "was": tree(new)}} if new.is_dir() else {"same": {"path": str(new), "was": [s.st_size, s.st_mtime_ns]}}
        return {"new": str(new), "undo": {"tool": "fs.delete", "args": {"path": str(new)}, "if": rule}}

    def seen_fs_copy(self, args, result):
        new, old = Path(result["new"]), Path(args["path"])
        return new.exists() and (new.is_dir() or new.stat().st_size == old.stat().st_size)

    def find_fs_move(self, path, folder):
        return self._one_folder(folder, "fs.move")

    def fs_move(self, path, folder, real=None):
        p = Path(path)
        new = self._target("fs.move", p, folder)
        try:
            if p.is_dir() and p.drive.lower() != new.drive.lower():
                if not win.bin_room(p) or safety.drive_type(p) != 3:
                    raise ToolError("I can't move a folder away from this drive, because it has no Recycle Bin. I can copy it.")
                if len(str(p)) >= 250 or self._size(p) >= win.bin_room(p):
                    raise ToolError("This folder does not fit in the Recycle Bin, so I don't move it to another drive. I can copy it.")
                if self._copy("fs.move", p, new) != tree(p):                      # somebody works in the old folder: it must not go to the Recycle Bin
                    raise MaybeDone(f"{p.name} is copied, but something in the old folder was changed just now, so it stays. Please look at both.")
                if self.stopped():
                    raise MaybeDone(f"{p.name} is copied, but the old folder is still there.")
                if win.recycle(p) or p.exists():
                    raise MaybeDone(f"{p.name} is copied, but the old folder is still there.")
            else:
                if p.drive.lower() != new.drive.lower() and shutil.disk_usage(new.parent).free < p.stat().st_size + 50 * 2 ** 20:
                    raise ToolError(wrong("fs.move", "full"))
                win.move_file(p, new)
        except OSError as e:
            raise self._refused("fs.move", e, p, new.parent.name)
        self._changed(p, new)
        return {"new": str(new), "undo": {"tool": "fs.move", "args": {"path": str(new), "folder": str(p.parent)}, "if": {"free": str(p)}}}

    def seen_fs_move(self, args, result):
        return os.path.lexists(result["new"]) and not os.path.lexists(args["path"])

    def fs_rename(self, path, name, real=None):
        p = Path(path)
        new = p.with_name(name) if (real or {}).get("exact") else renamed(p, name)          # exact: Undo gives the old name back, also with an ending that Veronica does not know
        if os.path.lexists(new) and not os.path.samefile(p, new):                    # only other capital letters: the same file
            raise ToolError(wrong("fs.rename", "exists", name=new.name))
        try:
            win.rename(p, new)
        except OSError as e:
            raise self._refused("fs.rename", e, p)
        self._changed(p, new)
        return {"new": str(new), "undo": {"tool": "fs.rename", "args": {"path": str(new), "name": p.name}, "real": {"exact": True}, "if": {"free": str(p)}}}

    def seen_fs_rename(self, args, result):
        return Path(result["new"]).name in os.listdir(Path(result["new"]).parent)

    def fs_space(self, folder="C drive"):
        folder = "C drive" if " ".join(split(folder)) in MAIN_DISK else folder
        try:
            place = self._folders(folder, "fs.space")[0]
            use = shutil.disk_usage(place)
        except (ToolError, OSError):
            raise ToolError(wrong("fs.space", "no_drive") if folder == "usb" or folder.endswith(" drive") else wrong("fs.space", "no_folder", folder=folder))
        return {"text": f"{nice(use.free)} of {nice(use.total)} are free on drive {str(place)[0]}.", "free_gb": round(use.free / 2 ** 30, 1)}

    # ---- the Recycle Bin ----
    def _bin(self):
        return [x for x in win.bin_items(drives()) if self._inside(x["path"])]

    def bin_list(self):
        found = sorted(self._bin(), key=lambda x: -x["date"])
        items = [bin_label(x) for x in found[:50]]
        return {"items": items + [f"and {len(found) - 50} more"] * (len(found) > 50), "count": len(found)}

    def find_bin_restore(self, query=None, kind=None, folder=None, changed=None, order=None):
        when = past(changed, datetime.now()) if changed else None
        if changed and not when:
            raise ToolError(wrong("bin.restore", "bad_time", changed=changed))
        places = [str(safety.MAIN[folder])] if folder in safety.MAIN else [self.places.get(folder, folder[0] + ":\\")] if folder and re.fullmatch(r"[A-Za-z] drive", folder) else None
        found = []
        for x in self._bin():
            is_folder, up = os.path.isdir(x["item"]), Path(x["path"]).parent
            points = fits(query, x["name"], True) if query else 1
            if not points or kind and (is_folder != (kind == "folder") or not is_folder and Path(x["name"]).suffix.lower() not in KINDS[kind].split()) or when and not when[0].timestamp() <= x["date"] < when[1].timestamp():
                continue
            if folder and not (any(safety.inside(up, p) for p in places) if places else safety.inside(up, folder) if re.search(r"[\\/]", folder) else any(fits(folder, part) >= 3 for part in up.parts[1:])):
                continue
            found.append((points, x))
        if not found:
            raise ToolError(wrong("bin.restore", "not_found", query=query or "a file like that"))
        best = max(p for p, _ in found)
        found = sorted((x for p, x in found if p == best), key=lambda x: x["size"] if order in ("biggest", "smallest") else x["date"], reverse=order not in ("oldest", "smallest"))
        out = [{"name": x["name"], "path": x["path"], "label": bin_label(x), "real": {"path": x["path"], "item": x["item"]}} for x in found[:20]]
        return out[0] if order or len(out) == 1 else {"choose": out}

    def clash_bin_restore(self, args, real):
        return clash(real)

    def bin_restore(self, real, **_):
        """Exactly this one thing goes back to its old place"""
        item, old = Path(real["item"]), Path(real["path"])
        if not re.fullmatch(r"(?i)\$R[^\\/]+", item.name) or item.parent.parent.name.lower() != "$recycle.bin":
            raise ToolError(wrong("bin.restore", "not_found", query=old.name))
        if not old.parent.is_dir():
            raise ToolError(wrong("bin.restore", "no_place"))
        try:
            win.rename(item, old)
        except FileExistsError:
            raise ToolError(wrong("bin.restore", "exists"))
        except OSError:
            raise ToolError(wrong("bin.restore", "not_found", query=old.name))
        try:
            item.with_name("$I" + item.name[2:]).unlink()
        except OSError:                                      # Windows ignores the note without its file
            pass
        win.changed(item.parent), win.changed(old.parent)
        self._changed(old)
        s = old.stat()
        return {"path": str(old), "undo": {"tool": "fs.delete", "args": {"path": str(old)}, "if": {"same": {"path": str(old), "was": [s.st_size, s.st_mtime_ns]}}}}

    def seen_bin_restore(self, args, result):
        return os.path.lexists(result["path"])

    def file_open(self, path):
        self._settled(False)
        p, program = Path(path), ""
        if p.is_file():
            program = win.opener(p.suffix)
            if not program:
                raise ToolError(wrong("file.open", "no_app", file=p.name))
            if Path(program).name.lower() in RUNNERS:        # on this PC the ending belongs to a program that runs files
                raise ToolError(wrong("file.open", "program_file"))
        program = Path(program).name.lower()
        fresh = program in OFFICE and not any(Path(x["path"]).name.lower() == program for x in win.windows())
        own = program or "explorer.exe"                      # a folder
        self._starts(lambda: [x for x in win.windows() if x["pid"] != os.getpid() and own in (Path(x["path"] or "").name.lower(), (x["app"] or "").lower()) and (own != "explorer.exe" or x["class"] == "CabinetWClass")])
        if win.start(str(p)):
            self.new = None
            raise ToolError(wrong("file.open", "no_app", file=p.name))
        if fresh:
            self._office_start(program)

    def find_fs_create_folder(self, name, folder="Documents"):
        return self._one_folder(folder, "fs.create_folder")

    def fs_create_folder(self, name, folder, real=None):
        p = Path(folder) / name
        try:
            p.mkdir()
        except FileExistsError:
            raise ToolError(wrong("fs.create_folder", "exists", name=name))
        except PermissionError:
            raise ToolError(wrong("fs.create_folder", "not_own"))
        self._changed(p)
        return {"path": str(p), "undo": {"tool": "fs.delete", "args": {"path": str(p)}, "if": {"empty": str(p)}}}

    def seen_fs_create_folder(self, args, result):
        return Path(result["path"]).is_dir()

    def fs_delete(self, path):
        """Only the Recycle Bin. What does not fit in there is not deleted, because Windows would delete it for good"""
        p, started = Path(path), time.time()
        if any(getattr(f.lstat(), "st_file_attributes", 0) & ONLINE for f in ([p] if p.is_file() else [p, *p.rglob("*")])):
            raise ToolError(f"{p.name} is only online (OneDrive), or something in it is. It would not go to the Recycle Bin of this PC, so I don't delete it. Open it once, then try again.")
        total = p.stat().st_size if p.is_file() else sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
        if len(str(p)) >= 250 or total >= win.bin_room(p):
            raise ToolError(wrong("fs.delete", "no_bin") if win.bin_room(p) == 0 else "This does not fit in the Recycle Bin, so I don't delete it.")
        code = win.recycle(p)
        if code or p.exists():
            raise (ToolError if p.is_file() else MaybeDone)(wrong("fs.delete", "in_use", file=p.name))
        place, end = win.in_bin(p, started), time.time() + 3
        while not place and time.time() < end:               # Windows holds the information file for some milliseconds
            time.sleep(0.02)
            place = win.in_bin(p, started)
        self._changed(p)
        return {"in_bin": place, "undo": {"tool": "bin.restore", "args": {"query": p.name}, "real": {"path": str(p), "item": place and place[0]}}}

    def seen_fs_delete(self, args, result):
        return not Path(args["path"]).exists() and bool(result["in_bin"])

    # ---- sound, screen, answers ----
    def _volume(self, tool, change):
        try:
            old, muted = win.get_volume()
            now = max(0, min(100, change(round(old * 100))))
            win.set_volume(now / 100, muted and now <= round(old * 100) and tool == "volume.change")          # louder, or an exact number: the sound is on again
        except OSError:
            raise ToolError(wrong(tool, "no_sound"))
        return {"now": now, "undo": {"back": {"level": old, "muted": True}} if muted else {"tool": "volume.set", "args": {"level": round(old * 100)}}}

    def volume_set(self, level):
        return self._volume("volume.set", lambda old: level)

    def volume_change(self, by):
        return self._volume("volume.change", lambda old: old + by)

    def seen_volume_set(self, args, result):
        return abs(win.get_volume()[0] * 100 - result["now"]) < 1.5
    seen_volume_change = seen_volume_set

    def back_volume_set(self, level, muted):
        win.set_volume(level, muted)
    back_volume_change = back_volume_set

    def screen_lock(self):
        if not win.lock():
            raise ToolError(wrong("screen.lock", "failed"))

    def respond(self, answer):
        if not answer.strip():
            raise ToolError(wrong("respond", "empty"))
        self.tell(answer)


to_size = size                                              # fs_pick has an input with the same name
