"""Veronica engine. It checks a plan, asks the user, runs it step by step, saves and reports. Python 3.10+.
Check 1 (the whole plan) and check 2 (each step with its real values) are in safety.py. The way from a command to here: runner.py"""
import json, operator, os, re, sys, threading, time as clock, uuid
from datetime import datetime, timedelta
from pathlib import Path
import log, private, safety, translate
from check_tools import DOC, TOOLS as LIST, conditions
from common import limited, load, next_time, save, schedule_errors, tree
from file_index import free_name
from settings import Settings
if sys.platform == "darwin":
    import mac_rings as rings
else:
    import rings

SAY = DOC["report"]


class ToolError(Exception):
    """Raise it inside a tool, in simple words: "Chrome is not installed". It means: nothing was changed."""


class AskAgain(ToolError):
    """A tool found out directly before a key or a click that something is not as it was at the check. Nothing was pressed. The engine checks the step again from the beginning and asks this question"""

    def __init__(self, question):
        super().__init__(safety.SAY["changed"])
        self.question = question


class MaybeDone(ToolError):
    """Also with a sentence, but something may have changed: "Notepad is still open. Maybe it asks you to save." Then no backup runs"""


# ---- check a plan before anything runs ------------------------------------------

REF = re.compile(r"\{\{\s*steps\.([\w-]+)\.output((?:\.[\w-]+)*)\s*\}\}")
OPS = {"==": operator.eq, "!=": operator.ne, "<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge,
       "contains": lambda a, b: b in a}
PLAN_FIELDS = {"plan_version", "goal", "schedule", "steps"}
STEP_FIELDS = {"id", "tool", "args", "depends_on", "when", "run_if_failed", "run", "on_failure", "timeout_s", "retry"}


class PlanError(Exception):
    """The plan is wrong. Nothing has run. args[0] is the list of errors, say is one sentence for the user."""

    def __init__(self, errors, say=safety.SAY["form"]):
        super().__init__(errors)
        self.say = say


def texts(value):
    if isinstance(value, str):
        return [value]
    inside = value.values() if isinstance(value, dict) else value if isinstance(value, list) else []
    return [t for v in inside for t in texts(v)]


def refs(value):
    """[(step id, [field, ...])] for every {{steps.s1.output.field}}."""
    return [(m[1], [p for p in m[2].split(".") if p]) for t in texts(value) for m in REF.finditer(t)]


def right_type(value, kind):
    return isinstance(value, kind) and (kind is bool or not isinstance(value, bool))


def wrong_values(name, args, tools):
    return [f"{name}: '{k}' has the wrong type" for k, v in args.items()
            if not refs(v) and k in tools[name]["types"] and not right_type(v, tools[name]["types"][k])]


def check(plan, tools):
    """The list of errors. Empty = the plan is fine. A step may only use steps above it, so there can be no loop."""
    if not isinstance(plan, dict) or not isinstance(plan.get("steps"), list) or not plan["steps"]:
        return ["the plan needs a list of steps"]
    errors = [f"unknown plan field '{k}'" for k in plan if k not in PLAN_FIELDS]
    if plan.get("plan_version", "1") not in ("1", "2"):
        errors.append("unknown plan_version")
    if "schedule" in plan:
        errors += schedule_errors(plan["schedule"])
    above = {}
    for s in plan["steps"]:
        sid, t, args, when = s.get("id"), tools.get(s.get("tool")), s.get("args", {}), conditions(s)
        if not sid or sid in above:
            errors.append(f"step id missing or used twice: {sid}")
        errors += [f"{sid}: unknown field '{k}'" for k in s if k not in STEP_FIELDS]
        if not t:
            errors.append(f"{sid}: unknown tool '{s.get('tool')}'")
        else:
            errors += [f"{sid}: '{k}' is missing" for k in t["required"] if k not in args]
            errors += [f"{sid}: unknown value '{k}'" for k in args if k not in t["required"] + t["optional"]]
            errors += [f"{sid}: {e}" for e in wrong_values(s["tool"], args, tools)]
        if any(not isinstance(w, dict) or set(w) != {"left", "op", "right"} or w["op"] not in OPS for w in when):
            errors.append(f"{sid}: 'when' needs left, op and right")
        errors += [f"{sid}: broken link in '{x}'" for x in texts([args, when]) if re.search(r"\{\{\s*steps?\b", REF.sub("", x))]
        for other, path in refs([args, when]):
            if other not in above:
                errors.append(f"{sid}: uses step '{other}', which is not above it")
            elif path and above[other] and path[0] not in above[other]:
                errors.append(f"{sid}: step '{other}' has no output '{path[0]}'")
        backup, first = s.get("run_if_failed", []), s.get("depends_on", [])
        errors += [f"{sid}: waits for step '{d}', which is not above it" for d in backup + first if d not in above]
        if set(backup) & (set(first) | {r for r, _ in refs([args, when])}):
            errors.append(f"{sid}: cannot need a step and also be its backup")
        if s.get("on_failure", "abort") not in ("abort", "continue"):
            errors.append(f"{sid}: on_failure must be abort or continue")
        if "run" in s and (s["run"] != "now" or "schedule" not in plan):
            errors.append(f"{sid}: run can only be 'now', in a plan with a schedule")
        if sid:
            above[sid] = t["outputs"] if t else []
    return errors


def fill(value, outputs):
    """Puts the real results in the place of {{steps.s1.output.path}}."""
    def look(m):
        x = outputs[m[1]]
        for key in filter(None, m[2].split(".")):
            x = x[int(key)] if isinstance(x, list) else x[key]
        return x
    if isinstance(value, str):
        whole = REF.fullmatch(value.strip())
        return look(whole) if whole else REF.sub(lambda m: str(look(m)), value)
    if isinstance(value, dict):
        return {k: fill(v, outputs) for k, v in value.items()}
    return [fill(v, outputs) for v in value] if isinstance(value, list) else value


# ---- run a plan --------------------------------------------------------------------

HARMLESS = ("condition_false", "not_needed")               # skipped, but nothing went wrong


def changes(name):
    """Does it change something? tools.json decides, not the code of the tool"""
    return LIST[name]["level"] != "safe"


def needed(name):
    """The fields of a tool that come from tools.json. The rest are functions: "fn" does the work. Three more, if a tool needs them:
    find(**args) -> {"args": {...}, "real": {...}}: only reads, before check 2. For example the real folder, or the real name of a button. Then fn gets real=... too
    seen(args, result) -> True, False or None: looks after the step if it really happened. None = can't say
    back(**data): takes it back inside of the engine, if no other tool can do it. Then fn returns {"undo": {"back": data}}"""
    kind = {"text": str, "path": str, "folder": str, "choice": str, "keys": str, "whole number": int, "true or false": bool, "list": list, "schedule": dict}
    i = LIST[name]["inputs"]
    return {"limit": LIST[name]["limit_s"], "outputs": list(LIST[name]["outputs"]),
            "required": [a for a, s in i.items() if s["needed"]], "optional": [a for a, s in i.items() if not s["needed"]], "types": {a: kind[s.get("in_the_plan", s["type"])] for a, s in i.items()}}


class Engine:
    """ask(question) must return True or False. question: {"question": the text, "tool", "args", "schedule", "again"}.
    show(event) gets live news: {"step", "tool", "status"}, and the report of plans that ran later.
    tools: the functions that do the work, {name: {**needed(name), "fn": ...}}: the real ones of windows_tools.py, or the pretend tools."""

    def __init__(self, folder, ask, show=lambda event: None, wait=120, clock=lambda: datetime.now().astimezone(), tools=(), front=safety.front_window):
        self.dir = Path(folder)
        (self.dir / "runs").mkdir(parents=True, exist_ok=True)
        self.ask, self.show, self.wait, self.clock, self.tools = ask, show, wait, clock, tools or {}
        self.settings = Settings(self.dir.parent)
        self.halt, self.busy = threading.Event(), threading.RLock()
        self.stop_stays = False                             # True: only begin() ends a Stop. The window calls it when the user presses Enter, so a Stop while the model still thinks is not lost
        self.runs, self.listing = None, threading.Lock()
        self.gate, self.asking = safety.Gate(self._ask, wait, front), {}
        self.outside = 0.0                                  # seconds in tools and questions, to measure the engine alone
        self.later = Later(self)

    def check(self, plan):
        """Check 1. Raises PlanError if anything is wrong, then nothing has run"""
        say = safety.check_plan(plan)
        if say:
            raise PlanError([say], say)
        errors = check(plan, self.tools)
        if errors:
            raise PlanError(errors, safety.SAY["tool"] if any("unknown tool" in e for e in errors) else safety.SAY["form"])

    def run(self, plan, ask_steps=()):
        """ask_steps: the steps where the translator wants a question. The engine can only add more"""
        self.check(plan)
        if "schedule" in plan:
            return self.later.add(plan, list(ask_steps))
        return self._work({"id": uuid.uuid4().hex[:8], "plan": plan, "status": "running", "steps": {}, "ask_steps": list(ask_steps)})

    def begin(self):
        """A new command: an old Stop does not count any more"""
        self.halt.clear()

    def _fresh(self):
        if not self.stop_stays:
            self.halt.clear()

    def stop(self):
        """The Stop button. No new step starts, an open question is a no. The step that is running now still finishes."""
        self.halt.set()

    # after a crash
    def _file(self, run_id):
        return self.dir / "runs" / f"{run_id}.json"

    def _save(self, rec, sure=False):
        """The only way into a run file. Typed words stay out"""
        save(self._file(rec["id"]), private.locked(private.hide_run({"version": log.VERSION, **rec})), sure)

    def _number(self):
        """For the order of the runs. Always higher than all before: the clock of Windows has steps of 16 ms, so two fast runs would get the same time, and Undo could take the older one"""
        return max(clock.time_ns(), 1 + max((x["number"] for x in (self.runs or self._list()).values()), default=0))

    def _list(self):
        """The small list of all runs, runs.json: {id: {"t": time of its file, "status", "number", "tools": tools whose change is not taken back yet}}.
        The files decide, not the list: a file that is new or has another time is read again, so a crash can't make the list wrong.
        Windows counts file times in steps of 16 ms: two saves in one step look the same. So a file younger than 0.1 s gets the time 0 here and is read again the next time"""
        with self.listing:
            if self.runs is None:
                was = load(self.dir / "runs.json") or {}
                if was.get("private") != 2:                 # files from before this rule, or the list is broken: look once at every file
                    private.hide_files(self.dir)
                self.runs = was.get("runs")
            old, now, young = self.runs if isinstance(self.runs, dict) else {}, {}, clock.time_ns() - 10 ** 8
            for f in os.scandir(self.dir / "runs"):
                if f.name.endswith(".json"):
                    sid, t = f.name[:-5], f.stat().st_mtime_ns
                    x = old.get(sid)
                    now[sid] = x if isinstance(x, dict) and x.get("t") == t else {**self._short(private.read(f.path), t), "t": t if t < young else 0}
            if now != self.runs or not (self.dir / "runs.json").exists():
                self.runs = now
                try:
                    save(self.dir / "runs.json", {"private": 2, "runs": now})
                except OSError as e:                        # only slower the next time
                    log.error("the list of runs", e)
            return now

    def _short(self, r, t):
        try:
            return {"t": t, "status": r["status"], "number": r.get("number", t), "tools": [] if "of" in r else [s["tool"] for s in open_steps(r)]}
        except (KeyError, TypeError, AttributeError):       # can't be read: it stays, and nothing is done with it
            return {"t": t, "status": "unreadable", "number": 0, "tools": []}

    def clean(self, days=None):
        """Deletes the files of finished runs and finished later plans that are older. No days: the setting. 0 days: all. What is not finished or can't be read stays, and active later plans too. Returns (runs, later plans)"""
        days = self.settings.get("keep_days") if days is None else days
        with self.busy:                                     # nothing runs now
            gone, old, end = 0, 0, clock.time_ns() - days * 86400 * 10 ** 9
            for sid, x in self._list().items():
                if x["status"] in ("done", "stopped") and (not days or x["number"] < end):
                    try:
                        self._file(sid).unlink()
                        gone += 1
                    except OSError:                         # another program reads it just now: the next time
                        pass
            for f in self.later.dir.glob("*.json"):
                try:
                    if self.later.over(self.later._read(f)) and (not days or f.stat().st_mtime_ns < end):
                        f.unlink()
                        old += 1
                except OSError:
                    pass
            for f in (self.dir / "runs").glob("*.tmp"):     # half a file from a crash
                f.unlink(missing_ok=True)
            self._list()
            return gone, old

    def finished(self):
        """How many finished runs are saved"""
        return sum(x["status"] in ("done", "stopped") for x in self._list().values()), sum(map(self.later.over, self.later.all()))

    def unfinished(self):
        """Runs that a crash or a power cut has stopped. Ask the user, then call resume(id) or forget(id)."""
        return [r for sid, x in self._list().items() if x["status"] == "running" and (r := private.read(self._file(sid)))]

    def resume(self, run_id):
        rec = private.read(self._file(run_id))
        self.check(rec["plan"])
        rec.pop("approved", None)                           # a Yes from before the crash does not count any more
        return self._work(rec)

    def forget(self, run_id):
        rec = private.read(self._file(run_id))                      # it stays readable: what was done before can still be undone
        self._save({**rec, "status": "stopped", "number": self._number()})

    # one plan, step by step
    def _work(self, rec):
        with self.busy:                                     # one plan at a time
            self._fresh()
            stopped = False
            for s in rec["plan"]["steps"]:
                if rec["steps"].get(s["id"], {}).get("status") not in (None, "running"):
                    continue                                # done before a crash, or done when it was scheduled
                why = self._reason_to_skip(rec, s)
                if why:
                    self._note(rec, s, status="skipped", reason=why)
                elif stopped or self.halt.is_set():
                    self._note(rec, s, status="cancelled", **({"by": "user"} if self.halt.is_set() else {}))
                else:
                    self._step(rec, s)
                    now, backup = rec["steps"][s["id"]], any(s["id"] in x.get("run_if_failed", []) for x in rec["plan"]["steps"])
                    bad = now["status"] == "refused" or now.get("reason") == "maybe_done" or now["status"] == "failed" and not backup
                    if bad and s.get("on_failure", "abort") == "abort" or now.get("reason") == "maybe_done":
                        stopped = True
            rec.update(status="done", number=self._number())
            self._save(rec)
            self._list()
            return {"run_id": rec["id"], "ok": all(self._fine(rec, s["id"]) for s in rec["plan"]["steps"]), "steps": rec["steps"], "plan": rec["plan"]}

    def _note(self, rec, s, sure=False, **news):
        rec["steps"][s["id"]] = news
        self._save(rec, sure)
        self.show({"step": s["id"], "tool": s["tool"], **news, "plan": rec["plan"], "results": self._outputs(rec)})

    def _fine(self, rec, sid):
        """Did this step work, was it skipped without a problem, or did its backup work?"""
        done = rec["steps"].get(sid, {})
        if done.get("reason") == "not_needed":              # a backup: only fine if the first try was fine
            mine = next(s for s in rec["plan"]["steps"] if s["id"] == sid)
            return all(self._fine(rec, m) for m in mine["run_if_failed"])
        if done.get("status") == "succeeded" or done.get("reason") in HARMLESS:
            return True
        backups = [x["id"] for x in rec["plan"]["steps"] if sid in x.get("run_if_failed", [])]
        return (done.get("status") == "failed" or done.get("reason") == "upstream") and any(rec["steps"].get(b, {}).get("status") == "succeeded" for b in backups)

    def _reason_to_skip(self, rec, s):
        steps = rec["steps"]
        main = [steps[d] for d in s.get("run_if_failed", [])]
        if any(m.get("reason") == "maybe_done" for m in main):
            return "maybe_done"                             # too slow is not the same as failed: do not do it twice
        if main and not any(m["status"] == "failed" for m in main):
            return "not_needed"                             # it worked, or the user said no, or it is forbidden
        used = {r for r, _ in refs([s.get("args", {}), s.get("when", {})])}
        lost = [steps[u].get("reason") for u in used if steps[u]["status"] != "succeeded"]
        if lost:
            return lost[0] if set(lost) <= set(HARMLESS) else "upstream"
        return None if all(self._fine(rec, d) for d in s.get("depends_on", [])) else "upstream"

    # questions and tools: always with a time limit
    def _call(self, fn, seconds):
        def work():
            start = clock.perf_counter()
            try:
                return fn()
            finally:
                self.outside += clock.perf_counter() - start
        return limited(work, seconds)

    def _ask(self, text):
        """Every question goes through here. Stop ends it with a no"""
        about, box = {k: v for k, v in self.asking.items() if k != "before"}, []
        if about.get("schedule"):
            text = text.replace(" now?", "?")
        q = {**about, "question": self.asking.get("before", "") + text}

        def work():
            start = clock.perf_counter()
            try:
                box.append(self.ask(q))
            except Exception as e:                          # a broken window is a no
                log.error("a question", e)
                box.append(None)
            self.outside += clock.perf_counter() - start
        thread = threading.Thread(target=work, daemon=True)
        thread.start()
        while thread.is_alive():
            thread.join(0.05)
            if self.halt.is_set():
                return False
        return box[0]

    def question(self, text):
        """A question that belongs to no step. No answer is a no"""
        self.asking = {}
        self._fresh()
        answer, _, in_time = limited(lambda: self._ask(text), self.wait)
        return in_time and answer is True

    def _choose(self, options, text=SAY["choose"]):
        """The user takes one of them. ask() gets {"choices": [...]} and returns the number, 0 is the first. Anything else is none"""
        self.asking = {"choices": [o.get("label") or f"{o['name']}  ({Path(o['path']).parent.name or o['path'][:3]})" for o in options]}
        answer, _, in_time = limited(lambda: self._ask(text), self.wait)
        return options[answer] if in_time and type(answer) is int and 0 <= answer < len(options) else None

    def _failed(self, name, error, in_time, seconds, change):
        """What to write down when a tool did not work"""
        if not in_time:
            log.line(f"{name}: longer than {seconds} s")
            return {"status": "failed", "error": f"it took longer than {seconds} seconds", **({"reason": "maybe_done"} if change else {"slow": True})}
        if isinstance(error, ToolError):
            return {"status": "failed", "error": str(error), "say": str(error), **({"reason": "maybe_done"} if isinstance(error, MaybeDone) and change else {})}
        log.error(name, error)
        return {"status": "failed", "error": type(error).__name__, **({"reason": "maybe_done", "broke": True} if change else {})}      # it broke in the middle: maybe it is done

    def _check_2(self, rec, s, args, extra, again, more=None):
        """Check 2 of ENGINE_RULES.md with the real values -> (what to write down or None, args, real). more: a question that comes in any case, see AskAgain"""
        t, sid, find, taken = self.tools[s["tool"]], s["id"], self.tools[s["tool"]].get("find"), []

        def look():
            """The real name of the button, the real folder, the old place of a file: only read"""
            if extra.get("real") or not find:
                return {"real": extra.get("real", {})}, None
            found, error, in_time = self._call(lambda: find(**said), t["limit"])
            if not in_time or error is not None:
                return found, self._failed(s["tool"], error, in_time, t["limit"], False)
            if "choose" in found:                           # several folders, or several things in the Recycle Bin
                if not taken:
                    taken.append(self._choose(found["choose"], found.get("ask", SAY["choose"])))
                if taken[0] not in found["choose"]:         # nothing was chosen, or it is gone since
                    say = LIST[s["tool"]]["errors"].get("not_chosen", safety.SAY["denied"]) if taken[0] is None else safety.SAY["changed"]
                    return found, {"status": "failed", "error": say, "say": say}
                found = taken[0]
            return found, None
        said = args
        found, bad = look()
        if bad:
            return bad, args, {}
        args, real, other = {**args, **found.get("args", {})}, found.get("real", {}), found.get("must")                           # a question of the tool, for example if the window did not come to the front
        if t.get("clash"):
            real, other = t["clash"](args, real)
        do = translate.sentence({**s, "args": args}, {x["id"]: x for x in rec["plan"]["steps"]}, self._outputs(rec), "do")
        self.asking = {"tool": s["tool"], "args": args, "schedule": None, "again": again, "before": SAY["again_short"] if again and LIST[s["tool"]]["asks"]["when"] == "always" else ""}
        must = SAY["again"].replace("{do}", do) if again else sid in rec.get("ask_steps", ()) or None
        if again and LIST[s["tool"]]["asks"]["when"] == "always":
            must = True
        if more:
            other = f"{more} {other}" if other else more
        if other:                                           # this question says more than the other one
            must = other if must in (None, True) else must + " " + other
        r = self.gate.step(s, args, real, must, None if again or more else rec.get("approved", {}).get(sid), other if more else None)
        if r["do"] == "denied":
            return {"status": "skipped", "reason": "denied", **({"no_answer": True} if r["say"] == safety.SAY["no_answer"] else {})}, args, real
        if r["do"] == "refused":
            return {"status": "failed" if r["not_there"] else "refused", "error": r["say"], "say": r["say"]}, args, real
        same = lambda x: {k: v for k, v in (x or {}).items() if k != "must"}
        if r["question"] and find and same(look()[0]) != same(found):   # 2 minutes later the window can be another one
            return {"status": "refused", "error": safety.SAY["changed"], "say": safety.SAY["changed"]}, args, real
        return None, r["args"], real

    def _no_bin(self, plan, sid, found):
        """Is this file only searched to delete it, and is it on a pen drive? In a list only the files that can be deleted stay"""
        if not any(s["tool"] == "fs.delete" and sid in {r for r, _ in refs(s["args"])} for s in plan["steps"]):
            return False
        if "choose" in found:
            found["choose"] = [o for o in found["choose"] if safety.drive_type(o["path"]) == 3]
            return not found["choose"]
        return safety.drive_type(found["path"]) != 3

    def _outputs(self, rec):
        return {k: v["output"] for k, v in rec["steps"].items() if v["status"] == "succeeded"}

    def _step(self, rec, s):
        name, sid = s["tool"], s["id"]
        t, change, extra = self.tools[name], changes(name), rec.get("undo", {}).get(sid, {})
        interrupted, outputs = rec["steps"].get(sid, {}).get("status") == "running", self._outputs(rec)
        try:
            for when in conditions(s):                      # all must be true
                left, right = fill(when["left"], outputs), fill(when["right"], outputs)
                if left is None or not OPS[when["op"]](left, right):
                    return self._note(rec, s, status="skipped", reason="condition_false")
            args = fill(s.get("args", {}), outputs)
        except (KeyError, IndexError, TypeError, ValueError) as e:
            return self._note(rec, s, status="failed", error=f"a value could not be read: {e!r}")
        if wrong_values(name, args, self.tools):
            return self._note(rec, s, status="failed", error="; ".join(wrong_values(name, args, self.tools)))
        if sid in rec.get("pins", {}):                      # this file was found and shown when the later plan was made
            return self._note(rec, s, status="succeeded", output=rec["pins"][sid])
        if private.MARK.fullmatch(str(args.get(private.TEXT.get(name, ""), ""))) and "back" not in extra:
            return self._note(rec, s, status="failed", error=SAY["not_kept"], say=SAY["not_kept"])       # after a crash: the words were never saved
        again, real = interrupted and change, {}            # it was running at the crash: maybe it is done already
        if cannot_undo(extra):
            return self._note(rec, s, status="failed", error=cannot_undo(extra), say=cannot_undo(extra))
        if "back" in extra:
            work = lambda: t["back"](**extra["back"])        # takes something back inside of the engine, for example an alarm
        else:
            stop, args, real = self._check_2(rec, s, args, extra, again)
            stop = stop or cannot_undo(extra) and {"status": "failed", "error": cannot_undo(extra), "say": cannot_undo(extra)}
            if stop:
                return self._note(rec, s, **({"status": "cancelled", "by": "user"} if self.halt.is_set() else stop))
            said, work = args, (lambda: t["fn"](**args, real=real)) if t.get("find") or extra.get("real") else lambda: t["fn"](**args)
        if self.halt.is_set():
            return self._note(rec, s, status="cancelled", by="user")
        self._note(rec, s, sure=change, status="running", args=args)       # saved BEFORE it runs
        if name == "ui.type":
            self.gate.done(s, args)                         # also if it is too slow: then "press enter" still asks
        tries = 1 if change else s.get("retry", {}).get("max_attempts", 2 if LIST[name]["outputs"] else 1)
        seconds = s.get("timeout_s", t["limit"])
        for _ in range(tries):                              # only reading is tried again
            result, error, in_time = self._call(work, seconds)
            if in_time and error is None or isinstance(error, ToolError) or not in_time:
                break
        for _ in range(3):                                  # nothing was pressed: check and ask again
            if not in_time or not isinstance(error, AskAgain) or self.halt.is_set():
                break
            stop, args, real = self._check_2(rec, s, said, extra, False, error.question)
            if stop:
                return self._note(rec, s, **({"status": "cancelled", "by": "user"} if self.halt.is_set() else stop))
            result, error, in_time = self._call(work, seconds)
        if not in_time or error is not None:
            return self._note(rec, s, args=args, **self._failed(name, error, in_time, seconds, change))
        result = result if result is not None else {}
        if name == "fs.pick" and self._no_bin(rec["plan"], sid, result):             # before any question
            return self._note(rec, s, args=args, status="refused", error=safety.SAY["no_bin"], say=safety.SAY["no_bin"])
        if "choose" in result:                              # several files fit: the user takes one
            result = self._choose(result["choose"])
            if result is None:
                say = LIST[name]["errors"]["not_chosen"]
                return self._note(rec, s, args=args, status="failed", error=say, say=say)
        self.gate.done(s, args)
        seen = None
        if change and t.get("seen") and "back" not in extra:               # did it really happen?
            seen, error, in_time = self._call(lambda: t["seen"](args, result), 10)
            if in_time and error is None and seen is False:
                return self._note(rec, s, status="failed", reason="maybe_done", not_seen=True, args=args, error="the check after the step did not find the change")
        self._note(rec, s, status="succeeded", args=args, output=result, **({"seen": True} if seen is True else {}))

    # ---- Undo ----
    def last(self):
        """The newest run that changed something and was not taken back yet, or None"""
        for sid, x in sorted(self._list().items(), key=lambda i: -i[1]["number"]):
            if x["status"] in ("done", "stopped") and any(t in self.tools and changes(t) for t in x["tools"]):
                r = private.read(self._file(sid))
                if r and self._changed(r):
                    return r
        return None

    def _changed(self, rec):
        """[step] that changed something, or maybe did, last one first"""
        return [s for s in reversed(open_steps(rec)) if s["tool"] in self.tools and changes(s["tool"])]

    def _possible(self, s, x, way):
        """Would the first check allow this way back? One that is forbidden must not stop the others, for example a name that is a program again"""
        try:
            self.check({"plan_version": "1", "goal": "Undo", "steps": [{"id": "s1", "tool": s["tool"] if "back" in way else way["tool"], "args": x["args"] if "back" in way else way["args"]}]})
            return True
        except PlanError:
            return False

    def undo(self, run_id):
        """Takes a run back, last change first. Returns the report, with "left": the steps without a way back"""
        with self.busy:
            old, steps, extra, left, source = private.read(self._file(run_id)), [], {}, [], {}
            for s in self._changed(old):
                x = old["steps"][s["id"]]
                way = x["output"].get("undo") if x["status"] == "succeeded" else None
                if way and ("back" in way or way["tool"] in self.tools) and self._possible(s, x, way):
                    i = f"s{len(steps) + 1}"
                    steps.append({"id": i, "tool": s["tool"] if "back" in way else way["tool"], "args": x["args"] if "back" in way else way["args"], "on_failure": "continue"})
                    extra[i], source[i] = {k: way[k] for k in ("if", "real", "back") if k in way}, s["id"]
                else:
                    left.append(s["id"])
            plan = {"plan_version": "1", "goal": "Undo", "steps": steps}
            if steps:
                self.check(plan)
            for s in self._changed(old):
                old["steps"][s["id"]]["closed"] = True      # saved BEFORE: nothing is taken back twice
            self._save(old, True)
            if not steps:
                return {"run_id": None, "ok": False, "steps": {}, "plan": plan, "left": left, "of": old, "undo": {}}
            r = self._work({"id": f"{run_id}-undo-{uuid.uuid4().hex[:4]}", "of": run_id, "plan": plan, "status": "running", "steps": {}, "undo": extra})
            for i, sid in source.items():
                if r["steps"][i].get("reason") == "denied" or r["steps"][i]["status"] == "cancelled" or r["steps"][i]["status"] == "failed" and r["steps"][i].get("reason") != "maybe_done" and not cannot_undo(extra[i]):
                    old["steps"][sid].pop("closed")         # the user said no, or nothing was changed, for example "in use": Undo can be asked again
            self._save(old)
            self._list()
            return {**r, "left": left, "of": old, "undo": extra}


def open_steps(rec):
    """The steps that were done, or maybe were, and are not taken back"""
    return [s for s in rec["plan"]["steps"] if (x := rec["steps"].get(s["id"], {})) and not x.get("closed") and (x["status"] == "succeeded" or x.get("reason") == "maybe_done" and x.get("args") is not None)]


def clash(real):
    """bin.restore: if the old name is taken again, never overwrite, ask for another name -> (real, the question or None)"""
    if not os.path.lexists(real["path"]):
        return real, None
    new = free_name(real["path"])
    return {**real, "path": str(new)}, SAY["clash"].replace("{name}", Path(real["path"]).name).replace("{new}", new.name)


def cannot_undo(extra):
    """The condition of a way back, for example "only if the folder is still empty" -> the sentence why not, or None"""
    rule = extra.get("if", {})
    try:
        if "empty" in rule and any(os.scandir(rule["empty"])):
            return SAY["not_empty"]
        if "same" in rule:
            s = os.stat(rule["same"]["path"])
            if [s.st_size, s.st_mtime_ns] != rule["same"]["was"]:
                return SAY["changed_since"]
        if "tree" in rule and (not os.path.isdir(rule["tree"]["path"]) or tree(rule["tree"]["path"]) != rule["tree"]["was"]):
            return SAY["changed_since"]
        if "free" in rule and os.path.lexists(rule["free"]):
            return SAY["not_free"]
    except OSError:
        return safety.SAY["gone"]
    return None


# ---- plans that run later --------------------------------------------------------------

class Later:
    def __init__(self, engine):
        self.engine, self.dir = engine, engine.dir / "later"
        self.dir.mkdir(exist_ok=True)
        self.warn, self.warned, self.running, self.plan = None, {}, False, False                        # plan: a later plan runs now, also at the wish of the user. warn(sid, text, when): before a later restart or shut down. running: a later plan runs now, not at the wish of the user
        self.lock, self.new, self.ring, self.known = threading.RLock(), threading.Event(), None, {}         # ring: set by start_rings(). known: {file: (its time, when it rings)}

    def _read(self, path):
        """A plan with typed words is locked: only this Windows user can read it. None = can't be read"""
        x = load(path)
        if x and "locked" in x:
            try:
                return json.loads(rings.unlock(x["locked"]))
            except (OSError, ValueError):
                return None
        return x

    def _load(self, sid):
        x = self._read(self.dir / f"{sid}.json")
        if x is None:
            raise ToolError(SAY["unreadable"])
        return x

    def over(self, x):
        """Nothing will come of this plan any more. A missed one can still be started by hand"""
        return bool(x) and x.get("status") in ("done", "cancelled", "missed") and x.get("last") != "started"

    def _save(self, item):
        if item["status"] in ("done", "cancelled") and item["last"] != "started":
            item = private.hide_run(item)                   # it is over: the typed words go
        elif private.typed(item.get("plan")):               # it still needs its words: they are only in the file as a locked text
            item = {**{k: item.get(k) for k in ("id", "status", "last", "next_run")}, "locked": rings.lock(json.dumps(item, default=str))}
        with self.lock:
            save(self.dir / f"{item['id']}.json", item, True)
        self.new.set()

    def lock_old(self):
        """Files from before this rule"""
        for p in self.dir.glob("*.json"):
            x = load(p)
            try:
                if x and "locked" not in x and private.typed(x.get("plan")):
                    self._save(x)
            except (KeyError, TypeError, AttributeError, OSError) as e:
                log.error("locking an old plan", e)

    def all(self):
        return [x for x in map(self._read, sorted(self.dir.glob("*.json"))) if x]

    def unreadable(self):
        return [p.name for p in self.dir.glob("*.json") if self._read(p) is None]

    def cancel(self, sid):
        with self.lock:
            self._save({**self._load(sid), "status": "cancelled", "next_run": None})

    # ---- alarms, timers, reminders ----
    def add_ring(self, kind, text, schedule):
        """Kept like every later plan: one step, notify. Returns its id, or None if the time is over"""
        first, sid = next_time(schedule, self.engine.clock()), uuid.uuid4().hex[:8]
        if not first:
            return None
        self._save({"id": sid, "status": "active", "ring": kind, "schedule": schedule, "next_run": first.isoformat(), "runs": 0, "last": None, "done": {}, "approved": {}, "pins": {}, "ask_steps": [],
                    "plan": {"plan_version": "2", "goal": "", "steps": [{"id": "s1", "tool": "notify", "args": {"text": text}}]}})
        return sid

    def skip(self, sid):
        """Cancel in the warning before a restart or shut down: only this time. A plan without a repeat is over then. Returns the sentence for the user"""
        with self.lock:
            item = self._load(sid)
            following = next_time(item["schedule"], datetime.fromisoformat(item["next_run"])) if item["status"] == "active" and "repeat" in item["schedule"] else None
            if not following:
                self.cancel(sid)
                return SAY["cancelled"]
            self._save({**item, "next_run": following.isoformat()})
            return SAY["skipped"]

    def _warns(self, item):
        """When a restart or shut down comes, else None"""
        to = next((s["args"].get("to") for s in item["plan"]["steps"] if s["tool"] == "power.set" and s["args"].get("to") != "sleep"), None)
        return (datetime.fromisoformat(item["next_run"]), to) if to and item["status"] == "active" else None

    def waits(self, sid):
        """Is it still in the list, and did it never ring?"""
        x = self._read(self.dir / f"{sid}.json")
        return bool(x) and x["status"] == "active" and not x["runs"]

    def start_rings(self, ring, warn=None):
        """ring(kind, text): called on time in an own thread, also while a command runs or a question is open. Too late (the setting late_minutes): tick() asks"""
        self.ring, self.warn = ring, warn

        def watch():
            wait = 0.0
            while True:
                self.new.wait(wait)
                self.new.clear()
                try:
                    wait = min(1.0, max(0.01, self.ring_due()))             # at least once a second: the PC may have slept, or its clock was changed
                except Exception as e:                      # one bad file must not stop all alarms
                    log.error("the clock of the alarms", e)
                    wait = 1.0
        threading.Thread(target=watch, daemon=True).start()

    def _late(self, item, due, now):
        return now - due > timedelta(minutes=item["schedule"].get("late_ok_minutes") or self.engine.settings.get("late_minutes"))

    def ring_due(self):
        """Rings what is due. Returns the seconds until the next one"""
        next_one, seen, young = 60.0, {}, clock.time_ns() - 10 ** 8
        for f in os.scandir(self.dir):
            if not f.name.endswith(".json"):
                continue
            t, x = f.stat().st_mtime_ns, self.known.get(f.name)
            if not x or x[0] != t:
                item, at, off, rule = self._read(Path(f.path)), None, None, {}
                try:
                    if item and item.get("ring") and item["status"] == "active":
                        at, rule = datetime.fromisoformat(item["next_run"]), item["schedule"]
                    elif item:
                        off = self._warns(item)
                except (KeyError, TypeError, ValueError, AttributeError) as e:
                    log.error("a saved plan", e)
                x = (t if t < young else 0, at, off, rule)
            seen[f.name] = x
            if x[2] and self.warn and self.warned.get(f.name) != x[2][0]:             # 5 minutes before
                rule, left = LIST["power.set"]["warning"], (x[2][0] - self.engine.clock()).total_seconds()
                if 0 < left <= rule["minutes"] * 60:
                    self.warned[f.name] = x[2][0]
                    self.warn(f.name[:-5], rule["text"].replace("{to}", x[2][1]).replace("{time}", f"{x[2][0]:%H:%M}"), x[2][0])
                elif left > 0:
                    next_one = min(next_one, left - rule["minutes"] * 60)
            if x[1] is None:
                continue
            left = (x[1] - self.engine.clock()).total_seconds()
            if left > 0:
                next_one = min(next_one, left)
            elif not self._late({"schedule": x[3]}, x[1], self.engine.clock()):
                self._ring(f.name[:-5])
                seen.pop(f.name)
                next_one = 0.0
        self.known = seen
        return next_one

    def _ring(self, sid):
        with self.lock:
            item, now = self._load(sid), self.engine.clock()
            if item["status"] != "active" or datetime.fromisoformat(item["next_run"]) > now:
                return                                      # cancelled in this moment
            following, text = next_time(item["schedule"], now), item["plan"]["steps"][0]["args"]["text"]
            self._save({**item, "runs": item["runs"] + 1, "last": "ok", "next_run": following.isoformat() if following else None, "status": "active" if following else "done"})        # saved BEFORE it rings
        self.ring(item["ring"], text)

    def add(self, plan, ask_steps=()):
        """Does the "now" steps, asks while the user is here, then stores the plan."""
        rule, e = plan["schedule"], self.engine
        first = next_time(rule, e.clock())
        if not first:
            raise PlanError(["this time is already over"], SAY["past"])
        with e.busy:
            e._fresh()
            sid, now, approved = uuid.uuid4().hex[:8], [s for s in plan["steps"] if s.get("run") == "now"], {}
            done = e._work({"id": f"{sid}-now", "plan": {"steps": now}, "status": "running", "steps": {}}) if now else {"ok": True, "steps": {}}
            if not done["ok"]:
                return {"scheduled": False, "reason": "a step that runs now did not work", "steps": done["steps"]}
            outputs, pins, before, each_time = {k: v["output"] for k, v in done["steps"].items() if v["status"] == "succeeded"}, {}, None, False
            for s in plan["steps"]:
                last, before = before, s
                if s["id"] in done["steps"]:
                    continue
                if "repeat" in rule and LIST[s["tool"]]["level"] == "risky":
                    each_time = True
                    continue                                # deleting again and again asks every time
                say = self._early(plan, s, last, s["id"] in ask_steps, outputs, pins, approved)
                if say:
                    return {"scheduled": False, "reason": "denied" if say in (safety.SAY["denied"], safety.SAY["no_answer"]) else "refused", "say": say, "steps": {}}
            self._save({"id": sid, "status": "active", "schedule": rule, "next_run": first.isoformat(), "runs": 0, "last": None, "done": done["steps"], "approved": approved, "pins": pins, "ask_steps": list(ask_steps),
                        "plan": {k: v for k, v in plan.items() if k != "schedule"}})
            return {"scheduled": True, "schedule_id": sid, "next_run": first.isoformat(), "each_time": each_time}

    def _early(self, plan, s, last, must, outputs, pins, approved):
        """Asks now for a step that runs later. Returns the sentence why the plan is not kept, or None"""
        e, args, tool = self.engine, s["args"], LIST[s["tool"]]
        if not must and tool["asks"]["when"] == "never":
            return None
        for r in {r for r, _ in refs(args)} - set(outputs):                # which file? Look now, so the question can show its real name
            look = next(x for x in plan["steps"] if x["id"] == r)
            if LIST[look["tool"]]["level"] != "safe" or not {x for x, _ in refs(look["args"])} <= set(outputs):
                return None                                 # only known later: then it asks later
            got, error, in_time = e._call(lambda: e.tools[look["tool"]]["fn"](**fill(look["args"], outputs)), LIST[look["tool"]]["limit_s"])
            if error is not None or not in_time:
                return str(error) if isinstance(error, ToolError) else SAY["error"].replace("{do}", translate.sentence(look, {x["id"]: x for x in plan["steps"]}, None, "do"))
            if look["tool"] == "fs.pick" and e._no_bin(plan, look["id"], got):
                return safety.SAY["no_bin"]
            if "choose" in got:
                got = e._choose(got["choose"])
                if got is None:
                    return LIST[look["tool"]]["errors"]["not_chosen"]
            outputs[r] = pins[r] = got
        try:
            text, worth = e.gate.early({**s}, fill(args, outputs), last, must)
        except safety.Refused as why:
            return why.args[0]
        except (OSError, KeyError, TypeError, ValueError, AttributeError) as e:
            log.error("check 2 of a later plan", e)
            return safety.SAY["value"]
        if text:
            e.asking = {"tool": s["tool"], "args": worth["args"], "schedule": plan["schedule"], "again": False, "before": "F" + translate.spoken_time(plan["schedule"])[1:] + ": "}
            answer, _, in_time = limited(lambda: e._ask(text), e.wait)
            if not in_time or answer is not True:
                return safety.SAY["denied" if in_time else "no_answer"]
            approved[s["id"]] = worth
        return None

    def _fire(self, item, due, fresh=False, was=None):
        """fresh: the user is here now, so a Yes from before does not count any more. was: the time that the saved plan must still have. None: it was cancelled in the last moment"""
        with self.engine.busy:                              # the run and its result in the plan belong together
            return self._fire_now(item, due, fresh, was)

    def _fire_now(self, item, due, fresh, was=None):
        with self.lock:                                     # Cancel comes from another thread: either it is first, or the plan has started
            if was and not self._still(item, was):
                return None
            item["runs"], item["last"] = item["runs"] + 1, "started"
            self._save(item)                                # saved BEFORE it runs: a crash cannot send it twice
        try:
            self.engine.check({**item["plan"], "schedule": item["schedule"]})     # a tool may be gone since
            self.running, self.plan = not fresh, True
            report = self.engine._work({"id": f"{item['id']}-{item['runs']}", "plan": item["plan"], "status": "running", "steps": dict(item["done"]), "approved": {} if fresh else item["approved"],
                                        "pins": item.get("pins", {}), "ask_steps": item.get("ask_steps", [])})
        except PlanError as e:
            report = {"ok": False, "steps": {}, "errors": e.args[0], "say": e.say, "plan": item["plan"]}
        finally:
            self.running = self.plan = False
        self._save({**self._load(item["id"]), "last": "ok" if report["ok"] else "failed"})
        return {"schedule_id": item["id"], "goal": item["plan"].get("goal"), "due": due, "missed": False, **report}

    def lost(self):
        """Plans that had just started when the power went, before the run was saved. They count as missed"""
        out = []
        for x in self.all():
            if x["last"] == "started" and self.engine._file(f"{x['id']}-{x['runs']}").exists():
                self._save({**x, "last": "stopped"})        # start() has asked about this run. Later its file is deleted, then it must not look lost
            elif x["last"] == "started":
                self._save({**x, "last": "missed", "status": "missed" if x["status"] == "done" else x["status"]})
                out.append({"schedule_id": x["id"], "goal": x["plan"].get("goal"), "due": None, "missed": True, "plan": x["plan"], "ring": x.get("ring")})
        return out

    def tick(self):
        """Runs what is due. Call it every few seconds, and after the PC wakes up."""
        reports = []
        for item in self.all():
            try:
                sid, now, is_due = item["id"], self.engine.clock(), item["status"] == "active" and datetime.fromisoformat(item["next_run"]) <= self.engine.clock()
            except (KeyError, TypeError, ValueError):       # a damaged file must not stop the others
                continue
            if not is_due:
                continue
            if self.engine.stop_stays and self.engine.halt.is_set():
                break                                       # the user pressed Stop: this plan stays, and is due again the next time
            due, following = item["next_run"], next_time(item["schedule"], now)
            late = self._late(item, datetime.fromisoformat(due), now)
            if not self._still(item):                        # another plan has just run for minutes, and the user has cancelled this one meanwhile
                continue
            if item.get("ring") and self.ring and not late:
                continue                                    # start_rings() does it
            item.update(next_run=following.isoformat() if following else None, status="active" if following else "missed" if late else "done")
            if late:
                self._save({**item, "last": "missed"})
                reports.append({"schedule_id": sid, "goal": item["plan"].get("goal"), "due": due, "missed": True, "plan": item["plan"], "ring": item.get("ring")})
            else:
                report = self._fire(item, due, was=due)
                if report:
                    reports.append(report)
        return reports

    def _still(self, item, due=None):
        """Is this plan still as it was read, or was it cancelled, skipped or deleted since?"""
        try:
            now = self._load(item["id"])
        except (OSError, ValueError, KeyError, ToolError):
            return False
        return now["status"] == "active" and now["next_run"] == (due or item["next_run"])

    def run_now(self, sid):
        """The "Run it now" button after a missed plan."""
        item = self._load(sid)
        if item["status"] == "active" and item["last"] != "missed" and item.get("ring"):
            raise ToolError("this plan is not missed")
        if item["status"] not in ("active", "missed"):
            raise ToolError(f"this plan is {item['status']}")
        if "at" in item["schedule"]:
            item.update(status="done", next_run=None)
        return self._fire(item, self.engine.clock().isoformat(), True)
