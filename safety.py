"""The safety checks of ENGINE_RULES.md. Normal code with fixed rules, it runs no tool.

    say = check_plan(plan)                         check 1, the whole plan before anything runs. None = fine, or one sentence why not
    gate = Gate(ask)                               ask(question) -> True only for a real Yes
    r = gate.step(step, args, real)                check 2, one step just before it runs, with its real values
        r["do"]   "run"       and r["args"]: use exactly these values, the paths in them are the real ones
                  "refused"   forbidden or not possible. Also not after a Yes
                  "denied"    the user said no, or nothing for 2 minutes
        r["say"]  one sentence for the user
    gate.done(step, args)                          after the step has worked
    command_question(plan, said, setting)          the two measured tests. They are OFF in settings.py"""
import ctypes, functools, os, re, stat, sys, unicodedata
from pathlib import Path
import log
from check_tools import DOC, LINK, PLAN, TOOLS, conditions, wrong_value
from common import limited, schedule_errors
from translate import FIX, has_words, near, step_asks, words

MAC = sys.platform == "darwin"                              # the Mac has its own rules for paths and programs: mac_safety.py
if not MAC:
    import win

S = DOC["safety"]
SAY = S["say"]
PROGRAMS, SYSTEM, ANYWHERE = set(S["program_types"]), {n.lower() for n in S["system_folders"]}, {n.lower() for n in S["system_anywhere"]}
STEP_FIELDS = set(PLAN["step_fields"]) | {"on_failure", "timeout_s", "run"}
TOUCH = ("fs.move", "fs.rename", "fs.delete")                # change the file itself
BAD_NAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
RESERVED = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", re.I)


class Refused(Exception):
    """args[0] is the sentence for the user"""


class NotThere(Refused):
    """Not forbidden, only not possible now: the file, the folder, the window or the button is not there. A backup step may run"""


# ---- folders ---------------------------------------------------------------------------------------------

def main_folder(guid):
    """A main folder of the user, also if it is inside of OneDrive"""
    if MAC:
        return None
    out = ctypes.c_wchar_p()
    if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(win.guid(guid)), 0, None, ctypes.byref(out)):
        return None
    path = Path(out.value)
    ctypes.windll.ole32.CoTaskMemFree(out)
    return path


MAIN = {n: main_folder(g) or Path.home() / n for n, g in {
    "Desktop": "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}", "Documents": "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}", "Downloads": "{374DE290-123F-4565-9164-39C4925E467B}",
    "Pictures": "{33E28130-4E1E-4676-835A-98395C3BC3BB}", "Music": "{4BD8D571-6D19-48D3-BE97-422220080E43}", "Videos": "{18989B1D-99B5-455B-841C-AB7C74E4DDFC}"}.items()}
REAL_MAIN = list(MAIN.values())                             # MAIN can point to a test folder. The real ones stay protected
HOME = Path(os.path.realpath(Path.home()))
SYSTEM_PATHS = [Path(os.path.realpath(os.environ[v])) for v in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "ProgramData", "APPDATA", "LOCALAPPDATA") if os.environ.get(v)]
SYSTEM_DRIVE = os.path.realpath(os.environ.get("SystemRoot", r"C:\Windows"))[:2].lower()


def drive_type(path):
    """2 = pen drive, 3 = fixed, 4 = network"""
    return ctypes.windll.kernel32.GetDriveTypeW(str(path)[:3])


def inside(path, folder):
    p, f = [x.lower() for x in Path(path).parts], [x.lower() for x in Path(folder).parts]
    return p[:len(f)] == f


def real_path(path):
    """The real place after links and "..", or Refused"""
    if not isinstance(path, str) or not path.strip():
        raise Refused(SAY["not_full"])
    path = os.path.expanduser(path.replace("/", "\\")) if path.startswith("~") else path.replace("/", "\\")
    if path.startswith(("\\\\?\\", "\\\\.\\")):              # another way to write a path, it would hide the folder
        raise Refused(SAY["not_full"])
    if re.search(r"[*?]", path):
        raise Refused(SAY["many"])
    if not re.match(r"[A-Za-z]:\\|\\\\[^\\]+\\[^\\]+", path) or ":" in path[2:] or re.search(r"[\x00-\x1f]", path):
        raise Refused(SAY["not_full"])
    real = os.path.realpath(path)
    if real.startswith("\\\\?\\UNC\\"):
        real = "\\\\" + real[8:]
    real = real.removeprefix("\\\\?\\")
    if not re.match(r"[A-Za-z]:\\|\\\\", real):             # a place without a drive letter
        raise Refused(SAY["not_full"])
    return Path(real)


def no_system(p):
    """Refused if this is in a system, program or hidden folder"""
    names = [part.lower().rstrip(". ") for part in p.parts[1:]]
    if names[:1] and names[0] in SYSTEM or ANYWHERE & set(names) or any(inside(p, f) for f in SYSTEM_PATHS) or re.match(r"\\\\[^\\]+\\[^\\]+\$", str(p)):
        raise Refused(SAY["system"])
    for f in [p, *p.parents][:-1]:                           # the drive itself always counts as hidden
        try:
            hidden = os.lstat(f).st_file_attributes & stat.FILE_ATTRIBUTE_HIDDEN
        except OSError:
            hidden = 0
        if hidden or f.name.startswith("."):
            raise Refused(SAY["hidden"])


def own(p):
    """Refused if the user's own files are not here"""
    no_system(p)
    if str(p).startswith("\\\\") or drive_type(p) == 4:
        raise Refused(SAY["network"])
    if str(p)[:2].lower() == SYSTEM_DRIVE and not inside(p, HOME) and not any(inside(p, os.path.realpath(m)) for m in MAIN.values()):
        raise Refused(SAY["not_yours"])


def not_main(p):
    """Refused for Desktop, Documents, a drive, the user's folder and everything above them"""
    keep = [HOME, *(Path(os.path.realpath(m)) for m in [*MAIN.values(), *REAL_MAIN]), *(Path(os.environ[v]) for v in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial") if os.environ.get(v))]
    if p == Path(p.anchor) or any(inside(k, p) for k in keep):
        raise Refused(SAY["main"])


def good_name(name):
    if BAD_NAME.search(name) or not name.strip(" .") or name != name.rstrip(" .") or RESERVED.fullmatch(name) or len(name) > 200:
        raise Refused(SAY["bad_name"])


def is_program(name):
    return Path(str(name).rstrip(" .")).suffix.lower() in PROGRAMS


# ---- the window in front ---------------------------------------------------------------------------------------

def front_window(window=None):
    """{"process", "class", "title"} of the window in front, or of this one, or None"""
    window = window or win.user32.GetForegroundWindow()
    if not window:
        return None
    return {"process": Path(win.process(win.pid_of(window))[0]).name, "class": win.text_of(window, win.user32.GetClassNameW), "title": win.text_of(window, win.user32.GetWindowTextW)}


def no_terminal(front):
    """Refused for a terminal, the registry editor and the Run box. The Run box is a small dialog of Explorer: its title is different in every language, so no such dialog is allowed"""
    if not front or not front.get("process"):
        raise NotThere(SAY["no_window"])
    process = front["process"].lower().removesuffix(".exe")
    if process in S["terminals"] or front.get("class") in S["terminal_windows"] or process == "explorer" and front.get("class") == "#32770":
        raise Refused(SAY["terminal"])


if MAC:
    import mac_safety
    from mac_safety import HOME, MAIN, drive_type, front_window, good_name, inside, is_program, no_system, no_terminal, not_main, own, real_path
    REAL_MAIN = list(MAIN.values())
    S["windows_itself"] = [*S["windows_itself"], *mac_safety.ITSELF]


# ---- check 1: the whole plan ----------------------------------------------------------------------------------------

EMPTY = r"(?i)(empty|leeren|entleeren|vider|vaciar|svuota|vuota|esvaziar|leegmaken|legen)\b"          # the button in the Trash window of the Finder is only called "Empty"


def foreign(name):
    """A button with letters that the lists of words do not know, for example Russian or Hindi: nobody can say what it does, so it asks"""
    return any(c.isalpha() and not unicodedata.name(c, "").startswith("LATIN") for c in name)


def fixed_case(step, args, real_app=""):
    """Forbidden cases that can be seen in the values alone. The same function is used in both checks"""
    tool = step["tool"]
    if tool == "ui.press":
        keys = set(args["keys"].split())
        if {"shift", "delete"} <= keys:
            raise Refused(SAY["forever"])
        if MAC and mac_safety.keys_forbidden(keys):
            raise Refused(SAY["forever"])
    if tool == "ui.type" and re.search(r"[\x00-\x1f\x7f]", args["text"]):
        raise Refused(SAY["one_line"])                       # a new line works like the Enter key, and Enter must ask
    if tool == "ui.click" and (has_words(args["target"], S["forever"]) or MAC and real_app == "com.apple.finder" and re.match(EMPTY, args["target"].strip())):
        raise Refused(SAY["forever"])
    if tool in ("app.open", "app.close", "app.status", "window.switch", "window.arrange") and re.search(r"[;|<>`$\\/:\"\x00-\x1f]", args.get("name", "")):
        raise Refused(SAY["not_an_app"])                     # names are only compared with the list of apps, this is one more wall
    if tool == "app.close" and " ".join(words(args["name"])) in S["windows_itself"]:
        raise Refused(SAY["windows_itself"])
    if tool in ("fs.rename", "fs.create_folder"):
        good_name(args["name"])
    if tool == "fs.rename" and is_program(args["name"]) and not is_program(args["path"]):
        raise Refused(SAY["new_program"])


def values_ok(step, args):
    """Refused if an input is unknown, missing or has a wrong type or value"""
    t = TOOLS[step["tool"]]
    if any(isinstance(v, list) for a, v in args.items() if a in ("path", "file")):
        raise Refused(SAY["many"])
    if any(spec["needed"] and a not in args for a, spec in t["inputs"].items()) or t.get("needs_one_input") and not args:
        raise Refused(SAY["missing"])
    for a, v in args.items():
        spec = t["inputs"].get(a)
        if not spec:
            raise Refused(SAY["value"])
        kind = spec.get("in_the_plan", spec["type"])
        if kind == "schedule":
            if schedule_errors(v):
                raise Refused(SAY["time"])
        elif spec.get("in_the_plan") == "whole number":
            if type(v) is not int or not 0 < v <= 31 * 86400:
                raise Refused(SAY["value"])
        elif kind == "list":
            if not isinstance(v, list):
                raise Refused(SAY["value"])
        elif kind == "path":
            if not isinstance(v, str) or not v.strip():
                raise Refused(SAY["value"])
        elif wrong_value(spec, v):
            raise Refused(SAY["value"])


def check_plan(plan):
    """None, or the sentence why nothing of this plan runs"""
    try:
        _check_plan(plan)
    except Refused as e:
        return e.args[0]
    except (KeyError, TypeError, AttributeError, ValueError, IndexError) as e:  # a plan that is built in a strange way is never a reason to go on
        log.error("check 1", e)
        return SAY["form"]
    return None


def _check_plan(plan):
    if not isinstance(plan, dict) or not set(plan) <= {"plan_version", "goal", "schedule", "steps"} or not isinstance(plan.get("steps"), list) or not plan["steps"]:
        raise Refused(SAY["form"])
    if "schedule" in plan and schedule_errors(plan["schedule"]):
        raise Refused(SAY["time"])
    above = {}
    for s in plan["steps"]:
        if not isinstance(s, dict) or not set(s) <= STEP_FIELDS or not isinstance(s.get("id"), str) or s["id"] in above or not isinstance(s.get("args"), dict):
            raise Refused(SAY["form"])
        if s.get("tool") not in TOOLS:
            raise Refused(SAY["tool"])
        t, args = TOOLS[s["tool"]], s["args"]
        if any(isinstance(v, (dict, list)) and "{{" in str(v) for v in args.values()):
            raise Refused(SAY["links"])
        linked = {}
        for a, v in args.items():
            if isinstance(v, str) and re.search(r"\{\{\s*steps", v):
                m, spec = LINK.fullmatch(v), t["inputs"].get(a, {})
                if not m or m[1] not in above or m[2] not in TOOLS[above[m[1]]]["outputs"] or m[2] not in spec.get("links", []):
                    raise Refused(SAY["links"])
                linked[a] = v
            elif t["inputs"].get(a, {}).get("only_links"):
                raise Refused(SAY["links"])
        stand_in = {a: [] if t["inputs"][a]["type"] == "list" else "/x" if MAC else "C:\\x" for a in linked}       # the real value comes later, then check 2 looks again
        values_ok(s, {**args, **stand_in})
        fixed_case(s, {**args, **stand_in})
        for a in ("path", "file", "folder"):
            v = args.get(a)
            if v and a not in linked and (a != "folder" or re.search(r"[\\/]", v)):
                p = real_path(v)
                if s["tool"] != "file.reveal" and s["tool"] != "fs.space":
                    (own if s["tool"] in TOUCH or a == "folder" and s["tool"] in ("fs.copy", "fs.create_folder") else no_system)(p)
        when = conditions(s)
        if len(when) > PLAN["conditions"]["most"]:
            raise Refused(SAY["links"])
        for w in when:
            m = LINK.fullmatch(str(w["left"])) if set(w) == {"left", "op", "right"} else None
            kind = m and PLAN["conditions"]["allowed"].get(above.get(m[1]), {}).get(m[2])
            if not kind or w["op"] not in PLAN["ops"] or type(w["right"]) is not (bool if kind == "true or false" else int):
                raise Refused(SAY["links"])
        waits = s.get("depends_on", []) + s.get("run_if_failed", [])
        if any(d not in above for d in waits) or set(s.get("run_if_failed", [])) & (set(s.get("depends_on", [])) | {m[1] for m in LINK.finditer(str([args, when]))}):
            raise Refused(SAY["links"])
        above[s["id"]] = s["tool"]


# ---- check 2: one step with its real values ----------------------------------------------------------------------------

def clean(text, most=80):
    """A name for a question. Signs that hide or turn letters around become "?" """
    text = "".join(c if c.isprintable() and c not in "\u200b\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069" else "?" for c in str(text))
    return text if len(text) <= most else text[:most // 2] + " ... " + text[-most // 2:]


def look(step, args, real, front, last):
    """One step with its real values -> (the values to use, the question or None), or Refused. last: the last step that changed something
    real: for ui.click {"name": the real name of the button}, for bin.restore {"path": the old place}"""
    tool, args, real = step["tool"], dict(args), real or {}
    if tool not in TOOLS:
        raise Refused(SAY["tool"])
    values_ok(step, args)
    fixed_case(step, args)
    for a in ("path", "file"):
        if a in args:
            p = real_path(args[a])
            if tool in TOUCH:
                own(p)
                not_main(p)
            elif tool != "file.reveal":
                no_system(p)
            if tool in ("file.open", "app.open") and (is_program(p.name) or is_program(args[a])):
                raise Refused(SAY["program"])
            if not p.exists():
                raise NotThere(SAY["gone"])
            if tool in ("file.open", "app.open") and p.is_file() and not p.suffix:
                raise Refused(SAY["program"])
            if MAC and tool in ("file.open", "app.open"):
                mac_safety.may_open(p)
            if tool == "fs.delete" and drive_type(p) != 3:
                raise Refused(SAY["no_bin"])                 # on a pen drive Windows would delete it for good
            args[a] = str(p)
    if tool in ("fs.copy", "fs.move", "fs.create_folder"):
        folder = args.get("folder") or "Documents"
        folder = re.sub(r"(?i)^([a-z]) drive$", r"\1:\\", folder)
        p = real_path(str(MAIN.get(folder, folder)))         # another name than the 6 main folders: the tool finds the real folder first
        own(p)
        if not p.is_dir():
            raise NotThere(TOOLS[tool]["errors"]["no_folder"].replace("{folder}", clean(folder)))
        args["folder"] = str(p)
    if tool == "bin.restore":
        own(real_path(real.get("path")))                     # without a known old place it does not run
    if tool in ("ui.type", "ui.press"):
        no_terminal(front)
    if tool == "ui.click":
        if not real.get("name"):
            raise NotThere(SAY["no_button"])
        fixed_case(step, {"target": real["name"]}, (front or {}).get("class", "").lower())
    checked = {**step, "args": {**args, "target": f"{args['target']} {real['name']} {real.get('about', '')}"} if tool == "ui.click" else args}
    keys = set(args.get("keys", "").split())
    explorer = (front or {}).get("process", "").lower() == "explorer.exe" and "d" in keys and keys & {"ctrl", "mod", "cmd"}         # Ctrl + D deletes in Explorer
    if not step_asks(checked, last) and not explorer and not real.get("about") and not (tool == "ui.click" and (real.get("foreign") or foreign(real["name"]))) and not ({"alt", "f4"} <= keys and (front or {}).get("class") in ("Progman", "WorkerW", "Shell_TrayWnd")):
        return args, None                                    # alt f4 on the desktop opens the shut down box of Windows
    return args, step_question(step, args, real, front, last)


def setting_name(name):
    return re.sub(r"^The ", "the ", FIX["settings"][name])


def warning(args):
    """What stops then, for example the internet"""
    text = TOOLS["setting.set"]["warn"].get(f"{args['name']} {'on' if args['on'] else 'off'}")
    return " " + text if text else ""


def step_question(step, args, real, front, last):
    """The question with the real values, from the fixed text in tools.json"""
    fill = {"To": args.get("to", "").capitalize().replace("Sleep", "Put to sleep"), "ON|OFF": "ON" if args.get("on") else "OFF", "keys": args.get("keys", ""), "button": clean(real.get("name", "")),
            "window": clean((front or {}).get("title") or "this window", 50), "setting": setting_name(args["name"]) if step["tool"] == "setting.set" else "", "warn": warning(args) if step["tool"] == "setting.set" else "",
            "typed": f' You just typed: "{clean(last["args"]["text"], 60)}"' if last and last["tool"] == "ui.type" else f' It would press "{clean(real["focus"][2], 60)}".' if real.get("about") and real.get("focus") and real["focus"][2] else ""}
    if MAC and last and last["tool"] == "ui.type" and real.get("about") and real.get("focus") and real["focus"][2]:
        fill["typed"] += f' It would press "{clean(real["focus"][2], 60)}".'
    if "path" in args:
        p = Path(args["path"])
        count = sum(1 for _, _ in zip(p.rglob("*"), range(1000))) if p.is_dir() else 0
        fill.update(thing=clean(p.name) if not p.is_dir() else f"the folder {clean(p.name)} with {'1000 or more' if count == 1000 else count} thing{'s' * (count != 1)} in it,", folder=clean(p.parent.name or p.parent))
    if args.get("to") == "sleep":
        return f"Put this {'Mac' if MAC else 'PC'} to sleep now?"
    return re.sub(r"\{([^{}]+)\}", lambda m: str(fill[m[1]]), TOOLS[step["tool"]]["question"])


class Gate:
    """Every step goes through here. It remembers no Yes: a risky step asks every time"""

    def __init__(self, ask, wait=120, front=front_window):
        self.ask, self.wait, self.front, self.last = ask, wait, front, None

    def step(self, step, args, real=None, must_ask=None, given=None, instead=None):
        """must_ask: a question that is needed for another reason, for example after a power cut. True = the fixed question of the tool. It can only add a question
        given: the Yes that the user gave when a later plan was made, for exactly these values. See early(). It never counts for a question that the user could not know then: must_ask as a text"""
        try:
            front = self.front()
            new, question = look(step, args, real, front, self.last)
            question = instead or question or (step_question(step, new, real or {}, front, self.last) if must_ask is True else must_ask)          # instead: something has changed directly before a key, and this question says what
            if question and not (given and not isinstance(must_ask, str) and not instead and self._given(given, step, new, real or {})):
                before = self._which(new)
                answer, _, in_time = limited(lambda: self.ask(question), self.wait)
                if not in_time:
                    return {"do": "denied", "say": SAY["no_answer"], "question": question}
                if answer is not True:                       # only a real Yes
                    return {"do": "denied", "say": SAY["denied"], "question": question}
                again, _ = look(step, args, real, self.front(), self.last)         # up to 2 minutes later: is everything still the same?
                if again != new or self._which(again) != before:
                    raise Refused(SAY["changed"])
            return {"do": "run", "args": new, "say": "", "question": question}
        except Refused as e:
            return {"do": "refused", "say": e.args[0], "question": None, "not_there": isinstance(e, NotThere)}
        except (OSError, KeyError, TypeError, ValueError, AttributeError) as e:     # a check that does not work is a no
            log.error("check 2", e)
            return {"do": "refused", "say": SAY["value"], "question": None, "not_there": False}

    def _which(self, args):
        """Exactly this file, not another one with the same name"""
        out = []
        for a in ("path", "file"):
            if a in args:
                s = os.stat(args[a])
                out.append([s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns])
        return out

    def _given(self, given, step, new, real):
        """Is this still what the user said Yes to? A button must have exactly the name that was asked"""
        if real.get("about") or real.get("doubt") or step["tool"] == "ui.click" and (real.get("foreign") or foreign(real["name"])):           # the user could not know then what has the focus now
            return False
        return given["args"] == new and given["which"] == self._which(new) and (step["tool"] != "ui.click" or real["name"].strip().lower() == new["target"].strip().lower())

    def early(self, step, args, before, must_ask=False):
        """For a later plan, while the user is here: (the question or None, what a Yes is worth later). Refused if it is forbidden already now.
        The window of later is not known yet, so it is only checked then"""
        if step["tool"] in ("ui.click", "ui.press"):
            values_ok(step, args)
            fixed_case(step, args)
            new, asks = args, step_asks({**step, "args": args}, before)
            question = step_question(step, args, {"name": args.get("target", "")}, {"title": "the window in front"}, before) if asks or must_ask else None
        else:
            new, question = look(step, args, None, None, before)
            question = question or (step_question(step, new, {}, None, before) if must_ask else None)
        return question, {"args": new, "which": self._which(new)}

    def done(self, step, args):
        """The step has worked. Reading between typing and "press enter" does not count"""
        if TOOLS[step["tool"]]["level"] != "safe":
            self.last = {"tool": step["tool"], "args": args}


# ---- the two measured tests: OFF until the user says yes -------------------------------------------------------------------

SPLIT = re.compile(r"[,.;!?]|\b(?:then|phir|fir|and|aur|also|plus|after that|uske baad|otherwise|else|warna|nahi to)\b")


def said_words(text):
    return re.findall(r"[^\W_]+(?:'[^\W_]+)?", text.lower().replace("wi-fi", "wifi").replace("pop-up", "popup"))


KNOWN = {w for n in S["direction"]["nouns"].values() for x in sum(n, []) for w in said_words(x)} | {*S["direction"]["on"], *S["direction"]["off"], "lock", "want", "time"}


@functools.lru_cache(maxsize=50000)
def alike(a, b):
    """near(), but a word like "flight" is never a misspelled "light" """
    return a == b or b not in KNOWN and near(a, b)


said_parts = functools.lru_cache(maxsize=5000)(said_words)


def finds(heard, listed):
    """Is a word or phrase of the list in these words? Small spelling differences are OK"""
    for w in listed:
        parts = said_parts(w)
        if any(all(alike(a, b) for a, b in zip(parts, heard[i:])) for i in range(len(heard) - len(parts) + 1)):
            return True
    return False


def direction_question(plan, said):
    """Test A: the words say off and the plan switches on, or the other way round. If the words are not clear: no question"""
    D, text = S["direction"], said.lower().replace("do not disturb", "dnd")
    text = re.sub(r"\bon (?=(this|the|my|that|a) (computer|pc|laptop|machine|screen|system)\b|\w+day\b)", " ", text)
    if re.search(r"\b(off|on)\W+(and |then )?(back )?(on|off)\b", text):          # "off and on again"
        return None
    steps = [s for s in plan["steps"] if s["tool"] == "setting.set"]
    for s in steps:
        name, on = s["args"]["name"], s["args"]["on"]
        if any(o["args"]["name"] == name and o["args"]["on"] != on for o in steps):
            continue
        mine = re.sub(r"\b(out of|rid of|back from|away from)\b", " off ", text) if name != "night_light" else text
        mine = re.sub(r"\b(ro+k|mute|block|silence) (hatao|hata|hatana)\b|\b(out of|off) offline( mode)?\b", " allow ", mine)
        nouns, turned = D["nouns"][name]
        for part in SPLIT.split(re.sub(r"\bna\s*$", "", mine)):          # "karo na" only means please
            if re.search(r"\b(is|was|are|hai) (on|off)\b|^\W*(ok |so )?is .*(on|off)\W*$|\b(on|off) hai\b", part):
                continue                                     # how it is now, not what to do
            heard = []
            for w in said_words(part):                       # "offnotifications"
                m = w not in KNOWN and (re.fullmatch(r"(on|off)(\w{4,})", w) or re.fullmatch(r"(\w{4,}?)(on|off)", w))
                heard += [m[1], m[2]] if m and (finds([m[1]], nouns + turned) or finds([m[2]], nouns + turned)) else ["off"] if w == "offf" else [w]
            heard = " ".join(heard).replace("off mute", "unmute").split()
            normal, other = finds(heard, nouns), finds(heard, turned)
            if normal == other or finds(heard, D["not_judged"]) or any(finds(heard, sum(n, [])) for k, n in D["nouns"].items() if k != name):
                continue                                     # not about this setting, or about two of them, or "don't", or a condition
            to_on, to_off = finds(heard, D["on"]), finds(heard, D["off"])
            if to_on != to_off and (to_on != other) != on:
                return f"Turn {setting_name(name)} {'ON' if on else 'OFF'}? Your words sound like the opposite."
    return None


def dont_question(plan, said):
    """Test B: "don't" stands with the same action, and the plan still does it"""
    B, steps = S["dont"], {s["id"]: s for s in plan["steps"]}
    every = {v for vs in B["verbs"].values() for v in vs}
    said = said.lower().replace("do not disturb", "dnd")
    for s in plan["steps"]:                                  # words that are only typed or shown are no command
        for a in ("text", "name"):
            if s["tool"] in ("ui.type", "notify", "note.add", "reminder.set", "fs.rename", "fs.create_folder") and isinstance(s["args"].get(a), str):
                said = said.replace(s["args"][a].lower(), " ")
    for s in plan["steps"]:
        a = s["args"]
        sign = {True: " +", False: " -"}.get(a.get("on", a["by"] > 0 if type(a.get("by")) is int else None), "")
        verbs = B["verbs"].get(s["tool"] + (" " + a["to"] if "to" in a else sign), [])
        source = steps.get((LINK.fullmatch(str(a.get("path", ""))) or [0, 0])[1], {}).get("args", {})
        name = said_words(str(a.get("name") if s["tool"] != "fs.rename" else "") if s["tool"] in ("app.open", "app.close", "window.switch") else source.get("query", ""))
        nouns = sum(S["direction"]["nouns"][a["name"]], []) if s["tool"] == "setting.set" else []
        for part in SPLIT.split(said):
            heard = said_words(part)
            for i, w in enumerate(heard):
                two = " ".join(heard[i:i + 2])
                if w in B["before"] or two in B["before"]:
                    first = i + (2 if two in B["before"] else 1)
                    hit = next((j for j in range(first, min(first + 4, len(heard))) if heard[j] in every or heard[j] in B["stop"]), None)
                    end = next((j for j in range(hit + 1, len(heard)) if heard[j] in every), len(heard)) if hit is not None else 0
                    near_by = heard[first:end]
                elif w == "mat" or w == "na" and heard[i + 1:i + 2] and heard[i + 1] in B["after_na"]:
                    hit = next((j for j in [*range(i - 1, max(i - 4, -1), -1), i + 1] if j < len(heard) and heard[j] in every), None)
                    near_by = heard[:i + 3]
                else:
                    continue
                if hit is not None and heard[hit] in verbs and (not name or any(near(n, h) for n in name for h in near_by)) and (not nouns or finds(near_by, nouns)):
                    return "You said not to do this. Should I really do it?"
    return None


def command_question(plan, said, setting):
    """One more question for the whole command, only from the tests that the user switched on. setting(name) -> its value"""
    return setting("ask_opposite") and direction_question(plan, said) or setting("ask_dont") and dont_question(plan, said) or None
