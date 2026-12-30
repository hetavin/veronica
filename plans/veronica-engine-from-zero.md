# Build the Veronica Execution Engine from zero

This file takes you from an empty folder to a working program on your PC: you type or speak a command, Veronica makes a plan, the engine checks it, asks you if it matters, and does it. Everything runs on your PC, without a server.

Follow the steps in order. Each step has the full code and a "Done when" line.

| What was tested (2026-12-23) | Result |
|---|---|
| The engine (steps 1 to 5): wrong plans, approval, slow tools, Stop, undo, power cut, later plans | All 7 tests pass. You run the same tests in step 5 |
| The new engine next to `execution_engine_v2.py`: 142 plans, 25 times each, with random errors and refusals | 3,550 runs, no difference in the results |
| The 42 PC tools (steps 6 and 7) | 85 checks pass, with real files in a test folder and **fake** Windows calls |
| The window, the keys and the voice code (steps 8 and 9) | 22 checks pass, on Linux, with a **fake** microphone and a **fake** speech program |
| A real Windows PC, real apps, real speech | **Not tested yet.** You do this in step 10 |

## What you will build

```mermaid
flowchart LR
    A["You type<br/>or hold F9 and speak"] --> B["NLU model<br/>veronica_planner.py + nlu.py"]
    B -->|plan JSON| C["Engine<br/>engine.py"]
    C -->|checks, asks you| D["Tools<br/>windows_tools.py<br/>app_control.py"]
    D --> E["Your PC"]
    C -->|report| A
```

The model only **proposes** a plan. The engine **decides**: it checks every plan again and asks you before anything risky. The model can never approve something for you.

| File | Its job | Step |
|---|---|---|
| `engine.py` | Checks a plan, asks, runs it, saves, reports, keeps later plans | 1 to 4 |
| `tests.py` | Shows that the engine is safe | 5 |
| `windows_tools.py` | Apps, files, sound, power, notes, reminders | 6 |
| `app_control.py` | Clicks, types and scrolls in any app | 7 |
| `voice.py` | Speech to text on your PC | 8 |
| `assistant.py`, `app.py` | Connect the model, show the window, listen to the keys | 9 |

From your project you also need `veronica_planner.py` and `action_catalog.json`. The files `pc_actions.json` and `nlu.py` are in `veronica-nlu-model-guide.md`.

## Before you start

1. Use Windows 10 or 11.
2. Install Python 3.10 or newer from python.org. Tick "Add python.exe to PATH".
3. Make a folder, for example `C:\Veronica`, open a terminal in it and run:

```
python -m venv .venv
.venv\Scripts\activate
pip install tzdata send2trash pycaw uiautomation pillow sounddevice onnxruntime tokenizers numpy
```

These packages need internet once. After that Veronica works offline.

## The plan JSON

This is all the engine gets. "Open Notepad and type hello" becomes:

```json
{
  "plan_version": "1",
  "goal": "Open an app, then type text",
  "steps": [
    {"id": "s1", "tool": "app.open", "args": {"name": "Notepad"}},
    {"id": "s2", "tool": "ui.type", "args": {"text": "hello"}, "depends_on": ["s1"]}
  ]
}
```

| Field of a step | Meaning |
|---|---|
| `tool`, `args` | What to do, and the values |
| `{{steps.s1.output.path}}` | A result of an earlier step, used as a value |
| `depends_on` | Only if these steps worked |
| `when` | Only if this is true: `{"left": "{{steps.s1.output.level}}", "op": "<", "right": 20}` |
| `run_if_failed` | A backup. It runs only if that step failed |
| `on_failure` | `abort` (normal) or `continue` |
| `timeout_s`, `retry` | A time limit. A second try, only for tools that read |

For later plans, the plan also has a `schedule`. One time: `{"at": "2026-12-24T20:00:00+05:30"}`. Repeating: `{"repeat": "weekly", "days": ["mon"], "time": "09:00", "timezone": "Asia/Kolkata"}`.

## Step 1. Tools

A tool is a normal Python function with `@tool` above it. The engine reads the function to know which values it needs.

Make `engine.py` and start with this:

```python
"""Veronica engine. It checks a plan, asks the user, runs it step by step, saves and reports. Python 3.10+, no extra packages."""
import calendar, inspect, json, operator, re, threading, typing, uuid
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TOOLS = {}
RISKY = ("destructive", "transfer")        # these always ask


class ToolError(Exception):
    """Raise it inside a tool, in simple words: "Chrome is not installed"."""


def tool(name, effect="read", ask=None, net=False, outputs=(), limit=20):
    """effect: read, write, destructive or transfer.
    ask: True, False, or a function of the values. None = reading does not ask, everything else asks."""
    def add(fn):
        params = inspect.signature(fn).parameters.values()
        TOOLS[name] = {
            "fn": fn, "effect": effect, "ask": True if effect in RISKY else (effect != "read" if ask is None else ask),
            "required": [p.name for p in params if p.default is p.empty],
            "optional": [p.name for p in params if p.default is not p.empty],
            "types": typing.get_type_hints(fn), "outputs": list(outputs), "net": net, "limit": limit}
        return fn
    return add


def tool_list():
    """The NLU model needs this list: context["devices"][0]["tools"]."""
    return {name: {k: t[k] for k in ("effect", "required", "optional", "outputs", "net")} for name, t in TOOLS.items()}
```

| `effect` | Example | Does it ask? |
|---|---|---|
| `read` | Find a file, read the battery | No |
| `write` | Send a message, change the volume | Yes, if the tool does not say `ask=False` |
| `destructive`, `transfer` | Delete, restart, pay | Always. `ask=False` does not help |

**Done when** `python engine.py` gives no error.

## Step 2. Check the plan

Nothing runs before the whole plan is checked: unknown tools, missing values, wrong types, broken links. A step can only use steps above it, so a plan can never run in a circle.

Add this to the end of `engine.py`:

```python
# ---- check a plan before anything runs ------------------------------------------

REF = re.compile(r"\{\{\s*steps\.([\w-]+)\.output((?:\.[\w-]+)*)\s*\}\}")
OPS = {"==": operator.eq, "!=": operator.ne, "<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge,
       "contains": lambda a, b: b in a}
PLAN_FIELDS = {"plan_version", "goal", "schedule", "steps"}
STEP_FIELDS = {"id", "tool", "args", "depends_on", "when", "run_if_failed", "run", "on_failure", "timeout_s", "retry"}


class PlanError(Exception):
    """The plan is wrong. Nothing has run. args[0] is the list of errors."""


def texts(value):
    if isinstance(value, str):
        return [value]
    inside = value.values() if isinstance(value, dict) else value if isinstance(value, list) else []
    return [t for v in inside for t in texts(v)]


def refs(value):
    """[(step id, [field, ...])] for every {{steps.s1.output.field}}."""
    return [(m[1], [p for p in m[2].split(".") if p]) for t in texts(value) for m in REF.finditer(t)]


def right_type(value, hint):
    options = typing.get_args(hint) or (hint,)              # "str | None" has two options
    for h in options:
        if h is typing.Any or h is None or (h is type(None) and value is None):
            return True
        if h in (int, float) and isinstance(value, (int, float) if h is float else int) and not isinstance(value, bool):
            return True
        if h in (str, bool, list, dict) and isinstance(value, h):
            return True
    return typing.get_origin(hint) in (list, dict) and isinstance(value, typing.get_origin(hint))


def wrong_values(name, args):
    return [f"{name}: '{k}' has the wrong type" for k, v in args.items()
            if not refs(v) and k in TOOLS[name]["types"] and not right_type(v, TOOLS[name]["types"][k])]


def check(plan):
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
        sid, t, args, when = s.get("id"), TOOLS.get(s.get("tool")), s.get("args", {}), s.get("when")
        if not sid or sid in above:
            errors.append(f"step id missing or used twice: {sid}")
        errors += [f"{sid}: unknown field '{k}'" for k in s if k not in STEP_FIELDS]
        if not t:
            errors.append(f"{sid}: unknown tool '{s.get('tool')}'")
        else:
            errors += [f"{sid}: '{k}' is missing" for k in t["required"] if k not in args]
            errors += [f"{sid}: unknown value '{k}'" for k in args if k not in t["required"] + t["optional"]]
            errors += [f"{sid}: {e}" for e in wrong_values(s["tool"], args)]
        if when is not None and (not isinstance(when, dict) or set(when) != {"left", "op", "right"} or when["op"] not in OPS):
            errors.append(f"{sid}: 'when' needs left, op and right")
        errors += [f"{sid}: broken link in '{x}'" for x in texts([args, when or {}]) if re.search(r"\{\{\s*steps?\b", REF.sub("", x))]
        for other, path in refs([args, when or {}]):
            if other not in above:
                errors.append(f"{sid}: uses step '{other}', which is not above it")
            elif path and above[other] and path[0] not in above[other]:
                errors.append(f"{sid}: step '{other}' has no output '{path[0]}'")
        backup, first = s.get("run_if_failed", []), s.get("depends_on", [])
        errors += [f"{sid}: waits for step '{d}', which is not above it" for d in backup + first if d not in above]
        if set(backup) & (set(first) | {r for r, _ in refs([args, when or {}])}):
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
```

**Done when** `python engine.py` gives no error.

## Step 3. Run the plan

This is the heart. Five rules make it safe:

1. **It saves before it acts.** After a power cut it knows which step was running, and asks you before it does that step again.
2. **No answer is a no.** After 2 minutes without an answer the step is skipped.
3. **Too slow is not the same as failed.** A message that took too long may be sent already, so the backup does not run.
4. **Only reading is tried again.** Sending or deleting never happens twice by itself.
5. **Stop works between steps.** The step that is running still finishes.

Add this to the end of `engine.py`:

```python
# ---- run a plan --------------------------------------------------------------------

HARMLESS = ("condition_false", "not_needed")               # skipped, but nothing went wrong


def limited(fn, seconds):
    """Runs fn in its own thread, so a slow call cannot freeze the engine. Returns (result, error, finished in time)."""
    box = {}

    def work():
        try:
            box["result"] = fn()
        except Exception as e:
            box["error"] = e
    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    thread.join(seconds)
    return box.get("result"), box.get("error"), not thread.is_alive()


def save(path, data):
    """First a temporary file, then the real name. A crash never leaves half a file."""
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


class Engine:
    """ask(question) must return True or False. question: tool, args, schedule, again (maybe it was already done).
    show(event) gets live news: {"step", "tool", "status"}, and the report of plans that ran later."""

    def __init__(self, folder, ask, show=lambda event: None, wait=120, clock=lambda: datetime.now().astimezone()):
        self.dir = Path(folder)
        (self.dir / "runs").mkdir(parents=True, exist_ok=True)
        self.ask, self.show, self.wait, self.clock = ask, show, wait, clock
        self.halt, self.busy = threading.Event(), threading.Lock()
        self.later = Later(self)

    def run(self, plan):
        errors = check(plan)
        if errors:
            raise PlanError(errors)
        if "schedule" in plan:
            return self.later.add(plan)
        return self._work({"id": uuid.uuid4().hex[:8], "plan": plan, "status": "running", "steps": {}})

    def stop(self):
        """The Stop button. No new step starts. The step that is running now still finishes."""
        self.halt.set()

    # after a crash
    def unfinished(self):
        """Runs that a crash or a power cut has stopped. Ask the user, then call resume(id) or forget(id)."""
        runs = [json.loads(p.read_text(encoding="utf-8")) for p in (self.dir / "runs").glob("*.json")]
        return [r for r in runs if r["status"] == "running"]

    def resume(self, run_id):
        return self._work(json.loads((self.dir / "runs" / f"{run_id}.json").read_text(encoding="utf-8")))

    def forget(self, run_id):
        (self.dir / "runs" / f"{run_id}.json").unlink()

    # one plan, step by step
    def _work(self, rec):
        with self.busy:                                     # one plan at a time
            self.halt.clear()
            stopped = False
            for s in rec["plan"]["steps"]:
                if rec["steps"].get(s["id"], {}).get("status") not in (None, "running"):
                    continue                                # done before a crash, or done when it was scheduled
                why = self._reason_to_skip(rec, s)
                if why:
                    self._note(rec, s, status="skipped", reason=why)
                elif stopped or self.halt.is_set():
                    self._note(rec, s, status="cancelled")
                else:
                    self._step(rec, s)
                    backup = any(s["id"] in x.get("run_if_failed", []) for x in rec["plan"]["steps"])
                    if rec["steps"][s["id"]]["status"] == "failed" and s.get("on_failure", "abort") == "abort" and not backup:
                        stopped = True
            rec["status"] = "done"
            save(self.dir / "runs" / f"{rec['id']}.json", rec)
            return {"run_id": rec["id"], "ok": all(self._fine(rec, s["id"]) for s in rec["plan"]["steps"]), "steps": rec["steps"]}

    def _note(self, rec, s, **news):
        rec["steps"][s["id"]] = news
        save(self.dir / "runs" / f"{rec['id']}.json", rec)
        self.show({"step": s["id"], "tool": s["tool"], **news})

    def _fine(self, rec, sid):
        """Did this step work, was it skipped without a problem, or did its backup work?"""
        done = rec["steps"].get(sid, {})
        if done.get("status") == "succeeded" or done.get("reason") in HARMLESS:
            return True
        backups = [x["id"] for x in rec["plan"]["steps"] if sid in x.get("run_if_failed", [])]
        return done.get("status") == "failed" and any(rec["steps"].get(b, {}).get("status") == "succeeded" for b in backups)

    def _reason_to_skip(self, rec, s):
        steps = rec["steps"]
        main = [steps[d] for d in s.get("run_if_failed", [])]
        if main and not any(m["status"] == "failed" for m in main):
            return "not_needed"                             # it worked, or the user said no
        if any(m.get("reason") == "maybe_done" for m in main):
            return "maybe_done"                             # too slow is not the same as failed: do not do it twice
        used = {r for r, _ in refs([s.get("args", {}), s.get("when", {})])}
        lost = [steps[u].get("reason") for u in used if steps[u]["status"] != "succeeded"]
        if lost:
            return lost[0] if set(lost) <= set(HARMLESS) else "upstream"
        return None if all(self._fine(rec, d) for d in s.get("depends_on", [])) else "upstream"

    def _allowed(self, name, args, schedule=None, again=False):
        must = TOOLS[name]["ask"]
        if not again and not (must(args) if callable(must) else must):
            return True
        answer, _, in_time = limited(lambda: self.ask({"tool": name, "args": args, "schedule": schedule, "again": again}), self.wait)
        return in_time and answer is True                   # no answer is a no

    def _step(self, rec, s):
        t, interrupted = TOOLS[s["tool"]], rec["steps"].get(s["id"], {}).get("status") == "running"
        outputs = {k: v["output"] for k, v in rec["steps"].items() if v["status"] == "succeeded"}
        try:
            when = s.get("when")
            if when:
                left, right = fill(when["left"], outputs), fill(when["right"], outputs)
                if left is None or not OPS[when["op"]](left, right):
                    return self._note(rec, s, status="skipped", reason="condition_false")
            args = fill(s.get("args", {}), outputs)
        except (KeyError, IndexError, TypeError, ValueError) as e:
            return self._note(rec, s, status="failed", error=f"a value could not be read: {e!r}")
        if wrong_values(s["tool"], args):
            return self._note(rec, s, status="failed", error="; ".join(wrong_values(s["tool"], args)))
        again = interrupted and t["effect"] != "read"       # it was running at the crash: maybe it is done already
        if (again or rec.get("approved", {}).get(s["id"]) != args) and not self._allowed(s["tool"], args, again=again):
            return self._note(rec, s, status="skipped", reason="denied")
        self._note(rec, s, status="running")                # saved BEFORE it runs
        tries = s.get("retry", {}).get("max_attempts", 1) if t["effect"] == "read" else 1
        seconds = s.get("timeout_s", t["limit"])
        for _ in range(tries):                              # only reading is tried again
            result, error, in_time = limited(lambda: t["fn"](**args), seconds)
            if in_time and error is None:
                return self._note(rec, s, status="succeeded", output=result if result is not None else {})
            if isinstance(error, ToolError):
                break
        if not in_time:
            reason = {} if t["effect"] == "read" else {"reason": "maybe_done"}
            return self._note(rec, s, status="failed", error=f"it took longer than {seconds} seconds", **reason)
        self._note(rec, s, status="failed", error=str(error) if isinstance(error, ToolError) else f"{type(error).__name__}: {error}")


def undo_plan(report):
    """A plan that goes back, last change first. None = nothing to undo. Tools offer it with "undo" in their result."""
    back = [s["output"]["undo"] for s in reversed(list(report["steps"].values())) if s["status"] == "succeeded" and s["output"].get("undo")]
    return {"plan_version": "1", "goal": "Undo", "steps": [{"id": f"s{i}", **u} for i, u in enumerate(back, 1)]} if back else None
```

**Done when** `python engine.py` gives no error. It cannot run a plan yet, because the class `Later` comes in step 4.

## Step 4. Plans for later

"Message mom happy birthday at 8 pm" and "every Monday at 9 open Zoom" work like this:

- The engine asks you **now**, while you are there, and keeps your yes for exactly these values.
- Every 5 seconds it looks at the clock.
- If the PC was off or asleep and the plan is more than 15 minutes late, it does not run by itself. Veronica tells you, and you can say "run it now".
- A repeating plan that deletes something asks every time.

Add this to the end of `engine.py`:

```python
# ---- plans that run later --------------------------------------------------------------

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def schedule_errors(s):
    if not isinstance(s, dict) or ("at" in s) == ("repeat" in s):
        return ["the schedule needs 'at' or 'repeat'"]
    errors = [f"schedule: unknown field '{k}'" for k in s if k not in ("at", "repeat", "time", "timezone", "days", "day", "until", "late_ok_minutes")]
    if not isinstance(s.get("late_ok_minutes", 15), int):
        errors.append("schedule: late_ok_minutes must be a number")
    try:
        if "at" in s:
            return errors + ([] if datetime.fromisoformat(s["at"]).tzinfo else ["schedule: 'at' needs an offset like +05:30"])
        time.fromisoformat(s["time"]), ZoneInfo(s["timezone"]), date.fromisoformat(s.get("until", "2000-01-01"))
    except (KeyError, ValueError, TypeError) as e:
        return errors + [f"schedule: {e!r}"]
    fits = {"daily": True, "weekly": bool(s.get("days")) and set(s.get("days") or []) <= set(DAYS), "monthly": s.get("day") in range(1, 32)}
    return errors + ([] if fits.get(s["repeat"]) else ["schedule: repeat, days or day is wrong"])


def next_time(s, after):
    """The first moment later than `after`, or None."""
    if "at" in s:
        at = datetime.fromisoformat(s["at"])
        return at if at > after else None
    zone = ZoneInfo(s["timezone"])
    today = after.astimezone(zone).date()
    for day in [today + timedelta(days=i) for i in range(64)]:
        if "until" in s and day > date.fromisoformat(s["until"]):
            return None
        last = calendar.monthrange(day.year, day.month)[1]  # day 31 = the last day of a shorter month
        fits = {"daily": True, "weekly": DAYS[day.weekday()] in s.get("days", []), "monthly": day.day == min(s.get("day", 1), last)}
        run = datetime.combine(day, time.fromisoformat(s["time"]), zone)
        if fits[s["repeat"]] and run > after:
            return run


class Later:
    def __init__(self, engine):
        self.engine, self.dir = engine, engine.dir / "later"
        self.dir.mkdir(exist_ok=True)

    def _load(self, sid):
        return json.loads((self.dir / f"{sid}.json").read_text(encoding="utf-8"))

    def _save(self, item):
        save(self.dir / f"{item['id']}.json", item)

    def all(self):
        return [self._load(p.stem) for p in sorted(self.dir.glob("*.json"))]

    def cancel(self, sid):
        self._save({**self._load(sid), "status": "cancelled", "next_run": None})

    def add(self, plan):
        """Does the "now" steps, asks while the user is here, then stores the plan."""
        rule, e = plan["schedule"], self.engine
        first = next_time(rule, e.clock())
        if not first:
            raise PlanError(["this time is already over"])
        sid, now, approved = uuid.uuid4().hex[:8], [s for s in plan["steps"] if s.get("run") == "now"], {}
        done = e._work({"id": f"{sid}-now", "plan": {"steps": now}, "status": "running", "steps": {}}) if now else {"ok": True, "steps": {}}
        if not done["ok"]:
            return {"scheduled": False, "reason": "a step that runs now did not work", "steps": done["steps"]}
        outputs = {k: v["output"] for k, v in done["steps"].items() if v["status"] == "succeeded"}
        for s in plan["steps"]:
            t = TOOLS[s["tool"]]
            if s["id"] in done["steps"] or not {r for r, _ in refs(s.get("args", {}))} <= set(outputs):
                continue                                    # done, or its values are only known later: then it asks later
            if "repeat" in rule and t["effect"] in RISKY:
                continue                                    # deleting again and again asks every time
            args = fill(s.get("args", {}), outputs)
            if not e._allowed(s["tool"], args, schedule=rule):
                return {"scheduled": False, "reason": "denied", "steps": done["steps"]}
            approved[s["id"]] = args
        self._save({"id": sid, "status": "active", "schedule": rule, "next_run": first.isoformat(), "runs": 0, "last": None, "done": done["steps"],
                    "approved": approved, "plan": {k: v for k, v in plan.items() if k != "schedule"}})
        return {"scheduled": True, "schedule_id": sid, "next_run": first.isoformat()}

    def _fire(self, item, due):
        item["runs"], item["last"] = item["runs"] + 1, "started"
        self._save(item)                                    # saved BEFORE it runs: a crash cannot send it twice
        errors = check({**item["plan"], "schedule": item["schedule"]})        # a tool may be gone since
        report = {"ok": False, "steps": {}, "errors": errors} if errors else self.engine._work(
            {"id": f"{item['id']}-{item['runs']}", "plan": item["plan"], "status": "running", "steps": dict(item["done"]), "approved": item["approved"]})
        self._save({**self._load(item["id"]), "last": "ok" if report["ok"] else "failed"})
        return {"schedule_id": item["id"], "goal": item["plan"].get("goal"), "due": due, "missed": False, **report}

    def tick(self):
        """Runs what is due. Call it every few seconds, and after the PC wakes up."""
        reports = []
        for sid in [x["id"] for x in self.all()]:
            item, now = self._load(sid), self.engine.clock()
            if item["status"] != "active" or datetime.fromisoformat(item["next_run"]) > now:
                continue
            due, following = item["next_run"], next_time(item["schedule"], now)
            late = now - datetime.fromisoformat(due) > timedelta(minutes=item["schedule"].get("late_ok_minutes", 15))
            item.update(next_run=following.isoformat() if following else None, status="active" if following else "missed" if late else "done")
            if late:
                self._save({**item, "last": "missed"})
                reports.append({"schedule_id": sid, "goal": item["plan"].get("goal"), "due": due, "missed": True})
            else:
                reports.append(self._fire(item, due))
        return reports

    def run_now(self, sid):
        """The "Run it now" button after a missed plan."""
        item = self._load(sid)
        if item["status"] not in ("active", "missed"):
            raise ToolError(f"this plan is {item['status']}")
        if "at" in item["schedule"]:
            item.update(status="done", next_run=None)
        return self._fire(item, self.engine.clock().isoformat())

    def start(self, seconds=5):
        """Keeps watching the clock in the background."""
        def watch():
            pause = threading.Event()
            while not pause.wait(seconds):
                for report in self.tick():
                    self.engine.show(report)
        threading.Thread(target=watch, daemon=True).start()
```

Now try it. Make `try_it.py`:

```python
from engine import Engine, tool


@tool("hello.say", effect="write")
def hello(name: str):
    print("Hello", name)


engine = Engine("test-data", ask=lambda q: input(f"{q['tool']} {q['args']}? (y/n) ") == "y")
plan = {"plan_version": "1", "goal": "Say hello", "steps": [{"id": "s1", "tool": "hello.say", "args": {"name": "Rahul"}}]}
print(engine.run(plan))
```

**Done when** `y` prints "Hello Rahul" and a report with `'ok': True`, and `n` prints a report with `'reason': 'denied'` and no hello.

## Step 5. Test the engine

Make `tests.py`. It uses fake tools, so nothing on your PC changes:

```python
"""Run: python tests.py      Tests the engine with fake tools. Nothing on your PC changes."""
import json, tempfile, threading, time
from datetime import datetime, timedelta
from pathlib import Path
from engine import TOOLS, Engine, PlanError, ToolError, check, tool, undo_plan

done, now, light = [], [datetime.fromisoformat("2026-12-23T10:00:00+05:30")], [30]


@tool("t.find", outputs=("path",))
def find(name: str):
    if name == "nothing":
        raise ToolError("I can't find it.")
    return {"path": "C:/" + name}


@tool("t.send", effect="write")
def send(text: str):
    done.append(text)


@tool("t.wipe", effect="destructive", ask=False)            # ask=False must not help
def wipe(path: str):
    done.append("wipe " + path)


@tool("t.light", effect="write", ask=False)
def set_light(level: int):
    old, light[0] = light[0], level
    return {"undo": {"tool": "t.light", "args": {"level": old}}}


@tool("t.slow", effect="write", ask=False, limit=0.2)
def slow():
    time.sleep(0.6)
    done.append("slow")


@tool("t.wait", effect="write", ask=False)
def wait():
    time.sleep(0.3)


def step(i, name, args=None, **more):
    return {"id": f"s{i}", "tool": name, "args": args or {}, **more}


def plan(*steps, **more):
    return {"plan_version": "2", "goal": "test", "steps": list(steps), **more}


def engine(answer=True, **more):
    asked = []
    e = Engine(tempfile.mkdtemp(), ask=lambda q: (asked.append(q), answer(q) if callable(answer) else answer)[1], clock=lambda: now[0], **more)
    e.asked = asked
    done.clear()
    return e


def how(report):
    return [s.get("reason") or s["status"] for s in report["steps"].values()]


def test_wrong_plans_never_start():
    e = engine()
    for bad in ({}, plan(), plan(step(1, "shell.run")), plan(step(1, "t.send")), plan(step(1, "t.send", {"text": 5})), plan(step(1, "t.send", {"text": "a", "b": 1})),
                plan(step(1, "t.send", {"text": "a"}), step(1, "t.send", {"text": "b"})), plan(step(1, "t.send", {"text": "{{steps.s2.output.x}}"}), step(2, "t.find", {"name": "a"})),
                plan(step(1, "t.find", {"name": "a"}), step(2, "t.send", {"text": "{{steps.s1.output.nope}}"})), plan(step(1, "t.send", {"text": "{{steps.s1.out}}"})),
                plan(step(1, "t.send", {"text": "a"}, approved=True)), plan(step(1, "t.send", {"text": "a"}), schedule={"at": "2026-12-24T10:00:00"})):
        try:
            e.run(bad)
            assert False, bad
        except PlanError:
            assert not done


def test_values_order_and_backup():
    e = engine()
    r = e.run(plan(step(1, "t.find", {"name": "a.txt"}), step(2, "t.send", {"text": "see {{steps.s1.output.path}}"})))
    assert r["ok"] and done == ["see C:/a.txt"]
    r = e.run(plan(step(1, "t.find", {"name": "nothing"}), step(2, "t.send", {"text": "backup"}, run_if_failed=["s1"]), step(3, "t.send", {"text": "after"}, depends_on=["s2"])))
    assert r["ok"] and how(r) == ["failed", "succeeded", "succeeded"]
    r = e.run(plan(step(1, "t.find", {"name": "nothing"}), step(2, "t.send", {"text": "{{steps.s1.output.path}}"}), step(3, "t.send", {"text": "other"})))
    assert not r["ok"] and how(r) == ["failed", "upstream", "cancelled"]
    r = e.run(plan(step(1, "t.find", {"name": "b"}), step(2, "t.send", {"text": "x"}, when={"left": "{{steps.s1.output.path}}", "op": "==", "right": "no"})))
    assert r["ok"] and how(r) == ["succeeded", "condition_false"]


def test_approval():
    e = engine(False)
    r = e.run(plan(step(1, "t.wipe", {"path": "x"}), step(2, "t.send", {"text": "backup"}, run_if_failed=["s1"])))
    assert how(r) == ["denied", "not_needed"] and not done and e.asked[0]["args"] == {"path": "x"}
    for strange in ("yes", 1, None):                        # only a real True is a yes
        assert how(engine(strange).run(plan(step(1, "t.send", {"text": "a"})))) == ["denied"]
    start = time.time()
    r = engine(lambda q: time.sleep(5) or True, wait=0.2).run(plan(step(1, "t.send", {"text": "a"})))
    assert how(r) == ["denied"] and time.time() - start < 1 and not done


def test_slow_tool_and_stop():
    e = engine()
    start = time.time()
    r = e.run(plan(step(1, "t.slow"), step(2, "t.send", {"text": "again"}, run_if_failed=["s1"])))
    assert how(r) == ["maybe_done", "maybe_done"] and time.time() - start < 0.5      # it did not freeze, and nothing is done twice
    threading.Timer(0.1, e.stop).start()
    r = e.run(plan(step(1, "t.wait"), step(2, "t.send", {"text": "no"})))
    assert how(r) == ["succeeded", "cancelled"] and "no" not in done
    assert e.run(plan(step(1, "t.send", {"text": "next"})))["ok"]                    # the next plan works again


def test_undo():
    e = engine()
    r = e.run(plan(step(1, "t.light", {"level": 80}), step(2, "t.light", {"level": 50})))
    assert light == [50] and e.run(undo_plan(r))["ok"] and light == [30] and undo_plan(e.run(plan(step(1, "t.find", {"name": "a"})))) is None


def test_crash():
    for answer, sent in ((False, []), (True, ["money"])):
        e = engine(answer)
        rec = {"id": "r1", "status": "running", "steps": {"s1": {"status": "succeeded", "output": {"path": "p"}}, "s2": {"status": "running"}},
               "plan": plan(step(1, "t.find", {"name": "a"}), step(2, "t.send", {"text": "money"}))}
        (e.dir / "runs" / "r1.json").write_text(json.dumps(rec))                     # the PC lost power while it was sending
        assert [r["id"] for r in e.unfinished()] == ["r1"]
        e.resume("r1")
        assert done == sent and e.asked[0]["again"] is True and not e.unfinished()


def test_later():
    e = engine()
    r = e.run(plan(step(1, "t.send", {"text": "happy birthday"}), schedule={"at": "2026-12-23T20:00:00+05:30"}))
    assert r["scheduled"] and len(e.asked) == 1 and not done                         # it asks now, while the user is here
    for clock, count in (("19:59:59", 0), ("20:00:00", 1), ("20:00:05", 1)):
        now[0] = datetime.fromisoformat(f"2026-12-23T{clock}+05:30")
        e.later.tick()
        assert len(done) == count and len(e.asked) == 1
    r = e.run(plan(step(1, "t.send", {"text": "weekly"}), schedule={"repeat": "weekly", "days": ["mon"], "time": "09:00", "timezone": "Asia/Kolkata"}))
    assert r["next_run"] == "2026-12-28T09:00:00+05:30"
    now[0] = datetime.fromisoformat("2026-12-28T11:00:00+05:30")                     # the PC was asleep at 9
    assert e.later.tick()[0]["missed"] and "weekly" not in done
    assert e.later.run_now(r["schedule_id"])["ok"] and "weekly" in done
    e.later.cancel(r["schedule_id"])
    now[0] += timedelta(days=30)
    assert e.later.tick() == []
    r = e.run(plan(step(1, "t.wipe", {"path": "tmp"}), schedule={"repeat": "daily", "time": "08:00", "timezone": "Asia/Kolkata"}))
    before = len(e.asked)
    now[0] = datetime.fromisoformat(r["next_run"])
    e.later.tick()
    assert len(e.asked) == before + 1                                                # deleting again and again asks every time


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("OK ", name)
```

**Done when** `python tests.py` prints OK 7 times. Run it after every change in `engine.py`.

## Step 6. Windows tools

Each tool does one small thing and says in simple words when it cannot. Files are safe because of three rules: only the 6 folders in `FOLDERS`, delete always means Recycle Bin, and Veronica never starts a program from a file.

Make `windows_tools.py`:

```python
"""Windows tools. Each one does one small thing and says in simple words when it cannot."""
import ast, ctypes, json, operator, os, re, shutil, subprocess, time, urllib.parse
from datetime import datetime, timedelta
from pathlib import Path
from engine import tool, ToolError

# app.py puts the real functions here
UI = {"say": print, "choose": lambda title, names: 0, "engine": None, "folder": Path("veronica-data")}
# Let the user choose these folders in the settings. On many PCs they are inside OneDrive.
FOLDERS = {n.lower(): Path.home() / n for n in ("Desktop", "Documents", "Downloads", "Pictures", "Music", "Videos")}
PROGRAMS = set(".exe .msi .msix .appx .bat .cmd .com .ps1 .vbs .vbe .js .jse .wsf .wsh .hta .jar .scr .pif .cpl .msc .lnk .url .reg".split())


# ---- apps and web ------------------------------------------------------------------

@tool("app.open", effect="write", ask=False, limit=30)
def app_open(name: str, file: str | None = None):
    ask = "[Console]::OutputEncoding = [Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json"      # fixed text: the user's words never go in
    found = subprocess.run(["powershell", "-NoProfile", "-Command", ask], capture_output=True, encoding="utf-8", creationflags=0x08000000)
    apps, want = json.loads(found.stdout), name.lower()
    hits = [a for a in apps if a["Name"].lower() == want] or [a for a in apps if a["Name"].lower().startswith(want)] or [a for a in apps if want in a["Name"].lower()]
    if not hits:
        raise ToolError(f"{name} is not installed.")
    before = ctypes.windll.user32.GetForegroundWindow()
    os.startfile("shell:AppsFolder\\" + hits[0]["AppID"])
    for _ in range(40):                                     # wait for its window, so "open Notepad and type hello" works
        time.sleep(0.25)
        if ctypes.windll.user32.GetForegroundWindow() not in (0, before):
            break
    return {"opened": hits[0]["Name"]}


@tool("web.open", effect="write", ask=False, net=True)
def web_open(site: str):
    address = site.strip().lower().removeprefix("https://").removeprefix("http://")
    if " " in address or "." not in address:
        raise ToolError(f"{site} is not a web address.")
    os.startfile("https://" + address)                      # only web pages, never file: or other links


def people():
    """contacts.json: {"Rahul Sharma": "+919800000000"}. It stays on this PC."""
    file = UI["folder"] / "contacts.json"
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


def names_a_contact(args):
    """Someone you know is a private person: ask before the name goes to a search page."""
    return bool({w for name in people() for w in name.lower().split() if len(w) > 2} & set(re.findall(r"\w+", args["query"].lower())))


@tool("web.show", effect="write", ask=names_a_contact, net=True)
def web_show(query: str):
    os.startfile("https://www.google.com/search?q=" + urllib.parse.quote_plus(query))


@tool("settings.open", effect="write", ask=False)
def settings_open(page: str = ""):
    pages = {"sound": "sound", "volume": "sound", "display": "display", "screen": "display", "brightness": "display", "bluetooth": "bluetooth", "wifi": "network-wifi",
             "network": "network", "battery": "batterysaver", "power": "powersleep", "wallpaper": "personalization-background", "background": "personalization-background",
             "notification": "notifications", "do not disturb": "notifications", "printer": "printers", "update": "windowsupdate", "storage": "storagesense",
             "language": "regionlanguage", "keyboard": "typing", "mouse": "mousetouchpad", "microphone": "privacy-microphone", "camera": "privacy-webcam"}
    os.startfile("ms-settings:" + next((v for k, v in pages.items() if k in page.lower()), ""))


# ---- files: only in the allowed folders --------------------------------------------------

def inside(path, must_exist=True):
    """The real path, after links and '..'. Only allowed folders."""
    p = Path(path).expanduser().resolve()
    if not any(p.is_relative_to(f.resolve()) for f in FOLDERS.values()):
        raise ToolError("This folder is not allowed.")
    if must_exist and not p.exists():
        raise ToolError("This file does not exist any more.")
    return p


def folder_of(name):
    want = name.lower().removesuffix(" folder").strip()
    return FOLDERS.get(want) or Path(fs_pick(name, only_folders=True)["path"])


@tool("fs.pick", outputs=("path", "name"), limit=60)
def fs_pick(query: str, folder: str | None = None, only_folders: bool = False):
    """Exactly one file. If several fit, the user chooses."""
    main = query.lower().removesuffix(" folder").strip()
    if not folder and main in FOLDERS:                      # "open my Downloads folder"
        return {"path": str(FOLDERS[main]), "name": FOLDERS[main].name}
    words = [w for w in query.lower().replace(".", " ").split() if w not in ("the", "my", "a", "file", "folder", "document", "old", "last")] or query.lower().split()
    hits, places = [], [folder_of(folder)] if folder else FOLDERS.values()
    for place in places:
        for here, dirs, files in os.walk(place):
            dirs[:] = [d for d in dirs if d[0] not in ".$~" and d not in ("node_modules", "__pycache__")]
            for name in dirs + ([] if only_folders else files):
                low = name.lower()
                score = sum(w in low for w in words)
                if score == len(words) or score > 1 and score >= len(words) - 1:
                    full = Path(here) / name
                    hits.append((score, full.stat().st_mtime, full))
    if not hits:
        raise ToolError(f"I can't find {query}.")
    best = [p for s, _, p in sorted(hits, reverse=True) if s == max(h[0] for h in hits)][:8]
    n = 0 if len(best) == 1 else UI["choose"](f"Which {query}?", [f"{p.name}  ({p.parent.name})" for p in best])
    if n is None:
        raise ToolError("You did not choose a file.")
    return {"path": str(best[n]), "name": best[n].name}


@tool("file.open", effect="write", ask=False)
def file_open(path: str):
    p = inside(path)
    if p.is_file() and (p.suffix.lower() in PROGRAMS or not p.suffix):
        raise ToolError("I don't start programs from files.")
    os.startfile(p)
    return {"opened": p.name}


@tool("fs.delete", effect="destructive")
def fs_delete(path: str):
    from send2trash import send2trash
    p = inside(path)
    if p in [f.resolve() for f in FOLDERS.values()]:
        raise ToolError("I don't delete a main folder.")
    send2trash(p)                                           # Recycle Bin, never a final delete
    return {"deleted": p.name}


@tool("fs.move", effect="write", ask=False, limit=120)
def fs_move(path: str, folder: str):
    p = inside(path)
    target = inside(folder if Path(folder).is_absolute() else folder_of(folder))
    new = target / p.name
    if new.exists():
        raise ToolError(f"There is already a {p.name} in {target.name}.")
    shutil.move(p, new)
    return {"path": str(new), "undo": {"tool": "fs.move", "args": {"path": str(new), "folder": str(p.parent)}}}


@tool("fs.rename", effect="write", ask=False)
def fs_rename(path: str, name: str):
    p = inside(path)
    if any(c in name for c in '\\/:*?"<>|') or not name.strip(" ."):
        raise ToolError("This name is not possible.")
    new = p.with_name(name if p.is_dir() or Path(name).suffix.lower() == p.suffix.lower() else name + p.suffix)
    if new.exists():
        raise ToolError(f"There is already a {new.name} here.")
    p.rename(new)
    return {"path": str(new), "undo": {"tool": "fs.rename", "args": {"path": str(new), "name": p.name}}}


@tool("fs.create_folder", effect="write", ask=False, outputs=("path",))
def fs_create_folder(name: str, folder: str = "Documents"):
    if any(c in name for c in '\\/:*?"<>|') or not name.strip(" ."):
        raise ToolError("This name is not possible.")
    new = inside(folder_of(folder) / name, must_exist=False)
    if new.exists():
        raise ToolError(f"The folder {name} already exists.")
    new.mkdir()
    return {"path": str(new)}


# ---- sound, screen, power ------------------------------------------------------------------

def speaker():
    import comtypes
    from pycaw.pycaw import AudioUtilities
    comtypes.CoInitialize()                                 # Windows needs this in every thread that uses audio
    return AudioUtilities.GetSpeakers().EndpointVolume


@tool("volume.set", effect="write", ask=False)
def volume_set(level: int):
    s = speaker()
    before = round(s.GetMasterVolumeLevelScalar() * 100)
    s.SetMasterVolumeLevelScalar(max(0, min(100, level)) / 100, None)
    return {"level": max(0, min(100, level)), "undo": {"tool": "volume.set", "args": {"level": before}}}


@tool("volume.change", effect="write", ask=False)
def volume_change(by: int):
    return volume_set(round(speaker().GetMasterVolumeLevelScalar() * 100) + by)


def key(code):
    ctypes.windll.user32.keybd_event(code, 0, 0, 0)
    ctypes.windll.user32.keybd_event(code, 0, 2, 0)


@tool("music.pause", effect="write", ask=False)
def music_pause():
    key(0xB3)                                               # the play/pause key of a keyboard


@tool("music.next", effect="write", ask=False)
def music_next():
    key(0xB0)


@tool("music.previous", effect="write", ask=False)
def music_previous():
    key(0xB1)


@tool("music.play", effect="write", ask=False)
def music_play(query: str | None = None, app: str | None = None):
    if query:
        os.startfile("https://music.youtube.com/search?q=" + urllib.parse.quote_plus(query))       # needs internet
        return {"finish": "Choose the song."}
    key(0xB3)


@tool("screen.lock", effect="write", ask=False)
def screen_lock():
    ctypes.windll.user32.LockWorkStation()


@tool("screen.capture", effect="write", ask=False, outputs=("path",))
def screen_capture():
    from PIL import ImageGrab
    path = FOLDERS["pictures"] / f"Screenshot {datetime.now():%Y-%m-%d %H-%M-%S}.png"
    ImageGrab.grab(all_screens=True).save(path)
    return {"path": str(path)}


@tool("power.set", effect="destructive")                    # always asks: open work can be lost
def power_set(to: str):
    commands = {"restart": ["shutdown", "/r", "/t", "5"], "shut down": ["shutdown", "/s", "/t", "5"], "sleep": ["rundll32", "powrprof.dll,SetSuspendState", "0,1,0"]}
    if to not in commands:
        raise ToolError("I can restart, shut down or sleep.")
    subprocess.run(commands[to], creationflags=0x08000000)


@tool("device.battery", outputs=("level", "charging", "text"))
def device_battery():
    class Status(ctypes.Structure):
        _fields_ = [("line", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("percent", ctypes.c_ubyte), ("saver", ctypes.c_ubyte), ("left", ctypes.c_ulong), ("full", ctypes.c_ulong)]
    s = Status()
    ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s))
    if s.percent > 100:
        raise ToolError("This PC has no battery.")
    return {"level": s.percent, "charging": s.line == 1, "text": f"{s.percent}%" + (", charging" if s.line == 1 else "")}


# ---- time, notes, answers -------------------------------------------------------------------

@tool("clock.get", outputs=("text",))
def clock_get(place: str | None = None):
    if place:
        raise ToolError("I only know the time here.")
    return {"text": f"{datetime.now():%H:%M, %A %d %B %Y}"}


@tool("notify", effect="write", ask=False)
def notify(text: str):
    UI["say"]("Reminder: " + text)
    ctypes.windll.user32.MessageBeep(0x40)


def remember(goal, text, when):
    plan = {"plan_version": "2", "goal": goal, "schedule": when, "steps": [{"id": "s1", "tool": "notify", "args": {"text": text}}]}
    done = UI["engine"].later.add(plan)
    return {"next": done["next_run"], "id": done["schedule_id"]}


@tool("reminder.set", effect="write", ask=False)
def reminder_set(text: str, when: dict):
    return remember("Reminder", text, when)


@tool("alarm.set", effect="write", ask=False)
def alarm_set(when: dict):
    return remember("Alarm", "Alarm", when)


@tool("timer.set", effect="write", ask=False)
def timer_set(seconds: int):
    return remember("Timer", "The time is up", {"at": (datetime.now().astimezone() + timedelta(seconds=seconds)).isoformat()})


@tool("note.add", effect="write", ask=False)
def note_add(text: str):
    with open(UI["folder"] / "notes.txt", "a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M}  {text}\n")


@tool("note.list", outputs=("items",))
def note_list():
    file = UI["folder"] / "notes.txt"
    return {"items": file.read_text(encoding="utf-8").splitlines()[-20:] if file.exists() else ["No notes yet."]}


@tool("calc.run", outputs=("text",))
def calc_run(expression: str):
    ops = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.USub: operator.neg}
    words = {"plus": "+", "minus": "-", "times": "*", "multiplied by": "*", "into": "*", "x": "*", "divided by": "/", "percent of": "/100*", "% of": "/100*"}
    text = " " + expression.lower().replace("%", " %").replace("  ", " ") + " "
    for w, sign in words.items():
        text = text.replace(f" {w} ", f" {sign} ")

    def value(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in ops:
            return ops[type(n.op)](value(n.left), value(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in ops:
            return ops[type(n.op)](value(n.operand))
        raise ValueError
    try:                                                    # no eval: only numbers and + - * /
        return {"text": f"{round(value(ast.parse(text.strip(), mode='eval').body), 6):g}"}
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError, RecursionError):
        raise ToolError("I can't calculate this.")


@tool("respond")
def respond(answer: str, sources: list | None = None):
    UI["say"](answer)


@tool("show.list")
def show_list(items: list, sources: list | None = None, not_applied: list | None = None):
    UI["say"]("\n".join(str(i) for i in items))


# ---- people ------------------------------------------------------------------------------------

@tool("contacts.pick", outputs=("id", "name"))
def contacts_pick(name: str):
    known, want = people(), name.lower().removeprefix("my ")
    hits = [p for p in known if p.lower() == want] or [p for p in known if want in p.lower().split()]
    if not hits:
        raise ToolError(f"{name} is not in your contacts.")
    n = 0 if len(hits) == 1 else UI["choose"](f"Which {name}?", hits)
    if n is None:
        raise ToolError("You did not choose a person.")
    return {"id": known[hits[n]], "name": hits[n]}


@tool("message.send", effect="write", net=True)             # asks first
def message_send(contact_id: str, text: str):
    os.startfile("whatsapp://send?phone=" + "".join(c for c in contact_id if c.isdigit()) + "&text=" + urllib.parse.quote(text))
    return {"finish": "Press Send in WhatsApp."}


@tool("phone.call", effect="write")                         # asks first
def phone_call(contact_id: str):
    os.startfile("tel:" + "".join(c for c in contact_id if c.isdigit() or c == "+"))
    return {"finish": "Press Call."}
```

For calls and messages, make `veronica-data\contacts.json`. It stays on your PC:

```json
{"Rahul Sharma": "+919800000000", "mom": "+919800000001"}
```

**Done when** `python -c "import windows_tools as t; print(t.device_battery())"` shows your battery, or says that the PC has none.

## Step 7. Control any app

This is the part that makes Veronica more than a launcher. Windows gives every button a name, for screen readers. Veronica asks Windows for these names and clicks the right one. It needs no picture of the screen, so it is fast and works offline.

- "Click Save" clicks at once. "Click Send" asks first, because of the words in `RISKY_WORDS`.
- If you say "account" and the button is "Delete account", it does not click. It tells you the real name.
- It never types into its own window. It goes back to the app you used before.

Make `app_control.py`:

```python
"""Control any Windows app: click, type, press, scroll, switch. It uses the names Windows gives to buttons, not pictures of the screen."""
import ctypes, functools, os, time
import uiautomation as auto
from engine import tool, ToolError
from windows_tools import UI

CLICKABLE = {"ButtonControl", "HyperlinkControl", "MenuItemControl", "TabItemControl", "CheckBoxControl", "RadioButtonControl", "ListItemControl",
             "TreeItemControl", "SplitButtonControl", "ComboBoxControl", "EditControl", "DataItemControl"}
RISKY_WORDS = {"send", "delete", "remove", "pay", "buy", "order", "purchase", "submit", "post", "publish", "transfer", "confirm", "uninstall", "format", "erase", "reset", "checkout"}
LAST = {"window": 0}                                        # the app the user was in before the Veronica window opened


def risky(text):
    return bool(set(text.lower().split()) & RISKY_WORDS)


def in_thread(fn):
    """Windows needs this in every thread that controls other apps."""
    @functools.wraps(fn)
    def run(*a, **k):
        with auto.UIAutomationInitializerInThread():
            return fn(*a, **k)
    return run


def note_window():
    """app.py calls this when the user presses the Veronica key."""
    LAST["window"] = ctypes.windll.user32.GetForegroundWindow()


def activate(window):
    handle = window.NativeWindowHandle
    if ctypes.windll.user32.IsIconic(handle):               # minimized
        ctypes.windll.user32.ShowWindow(handle, 9)
    ctypes.windll.user32.SetForegroundWindow(handle)
    time.sleep(0.3)


def front():
    """The window to control: the one in front, but never Veronica itself."""
    window = auto.GetForegroundControl().GetTopLevelControl()
    if window is None or window.ProcessId == os.getpid():
        window = auto.ControlFromHandle(LAST["window"]) if LAST["window"] else None
        if window is None:
            raise ToolError("Open the app first.")
        activate(window)
    return window


def things(seconds=4):
    """[(name, control)] that the user can see and click in the front window."""
    end, found = time.time() + seconds, []
    for c, _ in auto.WalkControl(front(), maxDepth=25):
        if time.time() > end or len(found) >= 400:
            break
        if c.ControlTypeName in CLICKABLE and c.Name.strip() and c.IsEnabled and not c.IsOffscreen:
            found.append((c.Name.strip(), c))
    return found


@tool("ui.click", effect="write", ask=lambda args: risky(args["target"]), limit=15)
@in_thread
def ui_click(target: str):
    want, all_things = target.lower(), things()
    hits = ([x for x in all_things if x[0].lower() == want] or [x for x in all_things if x[0].lower().startswith(want)]
            or [x for x in all_things if set(want.split()) <= set(x[0].lower().split())])
    if not hits:
        raise ToolError(f"I can't see \"{target}\" in this window.")
    names = sorted({n for n, _ in hits})
    n = 0 if len(names) == 1 else UI["choose"](f"Which {target}?", names[:8])
    if n is None:
        raise ToolError("You did not choose.")
    name, control = next(x for x in hits if x[0] == names[n])
    if risky(name) and not risky(target):                   # the user said "account", the button says "Delete account"
        raise ToolError(f"That button is \"{name}\". Say \"click {name}\" if you want it.")
    control.Click(simulateMove=False)
    return {"clicked": name}


@tool("ui.list", outputs=("items",), limit=15)
@in_thread
def ui_list():
    return {"items": sorted({n for n, _ in things()})[:60] or ["I can't see any names in this window."]}


@tool("ui.type", effect="write", ask=False, limit=60)
@in_thread
def ui_type(text: str):
    front()
    auto.SendKeys(text.replace("{", "\0").replace("}", "{}}").replace("\0", "{{}"), interval=0.005)       # { and } have a meaning in SendKeys


KEYS = {"enter": "Enter", "return": "Enter", "escape": "Esc", "esc": "Esc", "tab": "Tab", "space": "Space", "backspace": "Back", "delete": "Delete", "home": "Home", "end": "End",
        "page up": "PageUp", "page down": "PageDown", "up": "Up", "down": "Down", "left": "Left", "right": "Right", "print screen": "PrintScreen", "plus": "Add", "minus": "Subtract",
        **{f"f{i}": f"F{i}" for i in range(1, 13)}}
HOLD = {"control": "Ctrl", "ctrl": "Ctrl", "shift": "Shift", "alt": "Alt", "windows": "Win", "win": "Win"}


def to_keys(said):
    """'control shift t' -> '{Ctrl}{Shift}t'."""
    words, out = said.lower().replace("+", " ").replace(" key", "").replace(" arrow", "").split(), ""
    while words and words[0] in HOLD and len(words) > 1:
        out += "{" + HOLD[words.pop(0)] + "}"
    rest = " ".join(words)
    if rest in KEYS:
        return out + "{" + KEYS[rest] + "}"
    if len(rest) == 1 and rest.isalnum():
        return out + rest
    if rest in HOLD:
        return out + "{" + HOLD[rest] + "}"
    raise ToolError(f"I don't know the key {said}.")


@tool("ui.press", effect="write", ask=False)
@in_thread
def ui_press(keys: str):
    codes = to_keys(keys)
    front()
    auto.SendKeys(codes)


@tool("ui.scroll", effect="write", ask=False)
@in_thread
def ui_scroll(by: int):
    """by: 10 is up, -10 is down, like volume.change."""
    r = front().BoundingRectangle
    auto.SetCursorPos(r.xcenter(), r.ycenter())
    (auto.WheelUp if by > 0 else auto.WheelDown)(5)


def window_of(name):
    want = name.lower()
    for w in auto.GetRootControl().GetChildren():
        if w.ProcessId != os.getpid() and want in w.Name.lower():
            return w
    raise ToolError(f"{name} is not open.")


@tool("window.switch", effect="write", ask=False)
@in_thread
def window_switch(name: str):
    activate(window_of(name))


@tool("window.arrange", effect="write", ask=False)
@in_thread
def window_arrange(side: str, name: str | None = None):
    codes = {"left": "{Win}{Left}", "right": "{Win}{Right}", "full": "{Win}{Up}", "maxim": "{Win}{Up}", "bigger": "{Win}{Up}", "minim": "{Win}{Down}", "smaller": "{Win}{Down}"}
    code = next((v for k, v in codes.items() if k in side.lower()), None)
    if not code:
        raise ToolError("I can do left, right, full screen and minimize.")
    activate(window_of(name) if name else front())
    auto.SendKeys(code)


@tool("window.desktop", effect="write", ask=False)
@in_thread
def window_desktop():
    auto.SendKeys("{Win}d")


@tool("app.close", effect="write", ask=False)
@in_thread
def app_close(name: str):
    ctypes.windll.user32.PostMessageW(window_of(name).NativeWindowHandle, 0x10, 0, 0)       # like the X button: the app can still ask "Save?"
```

**Done when** Notepad is open and this prints the names of its menus: `python -c "import time, app_control as a; time.sleep(4); print(a.ui_list())"`. Click on Notepad in the 4 seconds.

**It does not work everywhere.** Some games, some drawing apps and some old programs give no names. Then say "press" with a key, for example "press control s". And Windows does not let a normal program control an app that runs as administrator.

## Step 8. Voice

Hold F9, speak, let go. The sound becomes text on your PC and is deleted at once.

You need one speech program. Choose one:

| | Whisper (whisper.cpp) | Vosk |
|---|---|---|
| Get it | The Windows x64 zip from the whisper.cpp releases page, and a model file | `pip install vosk`, and a model from the Vosk models page |
| Put it | Everything from the zip in the folder `voice`. The model as `voice\model.bin` | The unpacked model folder as `voice\vosk` |
| Models | tiny 75 MiB, base 142 MiB, small 466 MiB | Indian English 36 MB or 1 GB, Hindi 42 MB or 1.5 GB |
| Start with | `ggml-base.bin` | `vosk-model-small-en-in-0.4` |

Start with Whisper base. Then test the other ones with **your** voice: say 30 commands and count the right ones. Lists on the internet do not know your microphone or your accent.

Keep `language="en"`. With "hi" or "auto", Whisper can write Hindi words in Hindi letters, and the catalog has only English letters.

Make `voice.py`:

```python
"""Speech to text on this PC, without internet. Records while a key is held."""
import json, re, subprocess, tempfile, wave
from pathlib import Path

RATE = 16000


class Voice:
    """folder/whisper-cli.exe + folder/model.bin  = Whisper (whisper.cpp).      folder/vosk/ = a Vosk model."""

    def __init__(self, folder="voice", language="en"):
        """language "en" writes English letters. "hi" or "auto" can write Hindi letters, and the catalog has none."""
        self.dir, self.language, self.parts, self.stream = Path(folder), language, [], None
        self.whisper = self.dir / "whisper-cli.exe"
        self.vosk = None
        if not self.whisper.exists() and (self.dir / "vosk").exists():
            from vosk import Model
            self.vosk = Model(str(self.dir / "vosk"))

    def ready(self):
        return self.whisper.exists() or self.vosk is not None

    def start(self):
        import sounddevice
        self.parts = []
        self.stream = sounddevice.RawInputStream(samplerate=RATE, channels=1, dtype="int16", callback=lambda data, *_: self.parts.append(bytes(data)))
        self.stream.start()

    def stop(self):
        """Returns the text. The sound is deleted at once."""
        self.stream.stop()
        self.stream.close()
        return self.text(b"".join(self.parts))

    def text(self, sound):
        if len(sound) < RATE * 2 * 0.3:                     # shorter than 0.3 seconds: a wrong key press
            return ""
        if self.vosk:
            from vosk import KaldiRecognizer
            hear = KaldiRecognizer(self.vosk, RATE)
            hear.AcceptWaveform(sound)
            return clean(json.loads(hear.FinalResult())["text"])
        with tempfile.TemporaryDirectory() as folder:
            file = str(Path(folder) / "command.wav")
            with wave.open(file, "wb") as w:
                w.setnchannels(1), w.setsampwidth(2), w.setframerate(RATE), w.writeframes(sound)
            done = subprocess.run([str(self.whisper), "-m", str(self.dir / "model.bin"), "-f", file, "-nt", "-np", "-l", self.language], capture_output=True, encoding="utf-8",
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return clean(done.stdout)


def clean(text):
    text = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", text)        # [BLANK_AUDIO], (music)
    return " ".join(text.split()).strip(" .")
```

**Done when** `python -c "import time; from voice import Voice; v = Voice(); v.start(); time.sleep(4); print(v.stop())"` prints what you say in the 4 seconds.

## Step 9. The model and the window

Put these files into your folder:

| File | From |
|---|---|
| `veronica_planner.py`, `action_catalog.json` | Your project. Take `veronica_planner.py` new, it changed on 2026-12-23 |
| `pc_actions.json`, `nlu.py` | `veronica-nlu-model-guide.md`, section 12 |
| The folder `nlu` | Your trained network. Until you have it, Veronica works with the catalog phrases and asks more questions |

Make `assistant.py`. It connects everything and has no window code:

```python
"""Command text -> NLU model -> plan -> engine -> answer. No window code here."""
import ctypes, json, os, re
from datetime import datetime
from pathlib import Path
from engine import Engine, PlanError, tool_list, undo_plan
from veronica_planner import Meaning, Planner
import windows_tools
if os.name == "nt":
    import app_control

SKIPPED = {"denied": "OK, I did not do it.", "condition_false": "The condition was not true, so I did nothing.", "upstream": "I stopped, because the step before did not work.",
           "maybe_done": "I am not sure if it was done, so I did not do it again."}


def load_catalog(*files):
    """action_catalog.json, and the PC actions from the NLU file (pc_actions.json) on top of it."""
    catalog = json.loads(Path(files[0]).read_text(encoding="utf-8"))
    for f in files[1:]:
        for part, new in json.loads(Path(f).read_text(encoding="utf-8")).items():
            catalog[part] = {**catalog.get(part, {}), **new}
    return catalog


def network(catalog, folder="nlu"):
    """Your trained network, if its folder is here. Without it Veronica knows the catalog phrases and asks more."""
    if not (Path(folder) / "nlu.onnx").exists():
        return {}
    from nlu import Network
    net = Network(catalog, folder)
    return {"network": net, "nearest": Meaning(catalog, net.embed, per_action=8)}


def online():
    return bool(ctypes.windll.wininet.InternetGetConnectedState(ctypes.byref(ctypes.c_ulong()), 0)) if os.name == "nt" else True


class Assistant:
    """ui needs four functions: say(text), approve(question) -> bool, answer(question, choices) -> text or None, choose(title, names) -> number or None."""

    def __init__(self, folder, ui, catalogs=("action_catalog.json", "pc_actions.json"), timezone="Asia/Kolkata"):
        self.dir, self.ui, self.zone, self.last = Path(folder), ui, timezone, None
        self.dir.mkdir(exist_ok=True)
        catalog = load_catalog(*catalogs)
        self.planner = Planner(catalog, **network(catalog))
        self.engine = Engine(self.dir, ask=ui.approve, show=self.news)
        windows_tools.UI.update(say=ui.say, choose=ui.choose, engine=self.engine, folder=self.dir)
        self.memory = self.dir / "taught.json"
        self.taught = json.loads(self.memory.read_text(encoding="utf-8")) if self.memory.exists() else {}

    def news(self, event):
        if event.get("missed"):
            self.ui.say(f"I missed this: {event['goal']}. Say \"run it now\" if you still want it.")
            self.missed = event["schedule_id"]
        elif "due" in event and not event["ok"]:
            self.ui.say(f"This did not work: {event['goal']}")

    def context(self):
        return {"now": datetime.now().astimezone().isoformat(timespec="seconds"), "timezone": self.zone, "this_device": "pc", "taught": self.taught, "online": online(),
                "devices": [{"id": "pc", "tools": tool_list()}], "engine": {"plan_version": "2", "features": ["schedule", "when", "fallback"]}}

    def handle(self, text):
        """One command. Call it in a worker thread, so the window never freezes."""
        said = text.lower().strip(" .!?")
        if said in ("undo", "undo that") and self.last:
            plan, self.last = undo_plan(self.last), None
            return self.tell(self.engine.run(plan)) if plan else self.ui.say("I can't undo that.")
        if said == "run it now" and getattr(self, "missed", None):
            return self.tell(self.engine.later.run_now(self.missed))
        ctx = self.context()
        routine = re.fullmatch(r"""when i say ["']?(.+?)["']?,? (?:do|then) (.+)""", text.strip(" .!"), re.I)
        if routine:
            return self.learn_routine(routine[1], re.split(r"\s*,?\s*\bthen\b\s*", routine[2], flags=re.I), ctx)
        result = self.planner.plan(text, ctx)
        while result["status"] == "ask_user":
            result = self.planner.answer(result, self.ui.answer(result["ask_user"]["question"], result["ask_user"]["choices"]), ctx)
        if result["status"] == "no_plan":
            return self.ui.say(result["message"])
        try:
            report = self.engine.run(result["plan"])
        except PlanError as e:
            return self.ui.say("I can't run this: " + "; ".join(e.args[0]))
        self.tell(report)
        lesson = result.get("lesson")                       # learn only after it worked
        if lesson and report.get("ok") and ("ask" not in lesson or self.ui.answer(lesson["ask"], ["yes", "no"]) == "yes"):
            self.taught, phrase = self.planner.learn(self.taught, lesson, ctx)
            if phrase:
                self.remember(phrase)

    def learn_routine(self, name, commands, ctx):
        """'When I say work time, do open Outlook then open Teams'. Risky steps still ask every time."""
        for c in commands:
            if self.planner.plan(c, ctx)["status"] != "ready":
                return self.ui.say(f"I don't know how to do \"{c}\". Say it another way.")
        self.taught = self.planner.teach(self.taught, name, commands=commands)
        self.remember(name)

    def remember(self, phrase):
        self.memory.write_text(json.dumps(self.taught, ensure_ascii=False, indent=1), encoding="utf-8")
        self.ui.say(f"Learned: {phrase}")

    def tell(self, report):
        if "scheduled" in report:
            when = f"{datetime.fromisoformat(report['next_run']):%A %d %B, %H:%M}" if report["scheduled"] else ""
            return self.ui.say(f"OK, I will do it on {when}." if when else "OK, I will not do it.")
        self.last, lines = report, []
        for step in report["steps"].values():
            if step["status"] == "failed":
                lines.append(step["error"])
            elif step["status"] == "succeeded" and step["output"].get("finish"):
                lines.append(step["output"]["finish"])
            elif step.get("reason") in SKIPPED:
                lines.append(SKIPPED[step["reason"]])
        self.ui.say("\n".join(dict.fromkeys(lines)) or "Done.")
```

Make `app.py`, the window:

```python
"""The Veronica window. Ctrl+Alt+Space opens it. Hold F9 to speak."""
import ctypes, os, queue, threading, tkinter as tk
from assistant import Assistant
from voice import Voice


class Window:
    def __init__(self, folder="veronica-data"):
        self.root, self.jobs, self.reply, self.kind, self.busy = tk.Tk(), queue.Queue(), queue.Queue(), None, False
        r = self.root
        r.title("Veronica")
        r.attributes("-topmost", True)
        r.geometry(f"620x230+{(r.winfo_screenwidth() - 620) // 2}+{r.winfo_screenheight() - 320}")
        r.configure(bg="#16181d", padx=12, pady=10)
        self.log = tk.Text(r, height=6, bg="#16181d", fg="#e8e8e8", font=("Segoe UI", 11), relief="flat", wrap="word", state="disabled")
        self.log.pack(fill="both", expand=True)
        self.buttons = tk.Frame(r, bg="#16181d")
        self.buttons.pack(fill="x", pady=4)
        row = tk.Frame(r, bg="#16181d")
        row.pack(fill="x")
        self.entry = tk.Entry(row, font=("Segoe UI", 13), bg="#262a33", fg="white", insertbackground="white", relief="flat")
        self.entry.pack(side="left", fill="x", expand=True, ipady=6)
        self.entry.bind("<Return>", lambda e: self.submit(self.entry.get()))
        r.bind("<Escape>", lambda e: r.withdraw())
        for text, do in (("Stop", lambda: self.assistant.engine.stop()), ("Undo", lambda: self.submit("undo"))):
            tk.Button(row, text=text, command=do).pack(side="left", padx=3)
        r.protocol("WM_DELETE_WINDOW", r.withdraw)          # closing only hides it: later plans must still run
        self.voice, self.assistant = Voice(), Assistant(folder, self)
        self.assistant.engine.later.start()
        if os.name == "nt":
            threading.Thread(target=self.keys, daemon=True).start()
        self.poll()
        threading.Thread(target=self.after_crash, daemon=True).start()

    # other threads may not touch the window: they put a job in the queue
    def do(self, fn):
        self.jobs.put(fn)

    def poll(self):
        while not self.jobs.empty():
            self.jobs.get()()
        self.root.after(40, self.poll)

    def write(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.configure(state="disabled")
        self.log.see("end")

    def show_buttons(self, names):
        for b in self.buttons.winfo_children():
            b.destroy()
        for name in names:
            tk.Button(self.buttons, text=name, command=lambda n=name: self.submit(n)).pack(side="left", padx=3)

    def wait_for(self, kind, text, names):
        def show():
            self.kind = kind
            self.write(text)
            self.show_buttons(names)
            self.open()
        while not self.reply.empty():
            self.reply.get()                                # an old click must not answer a new question
        self.do(show)
        try:
            return self.reply.get(timeout=115)
        except queue.Empty:
            return None                                     # no answer
        finally:
            self.kind = None
            self.do(lambda: self.show_buttons([]))

    # the four functions the assistant needs
    def say(self, text):
        self.do(lambda: self.write(text))

    def answer(self, question, choices):
        return self.wait_for("question", question, [*choices, "Cancel"])

    def choose(self, title, names):
        reply = self.wait_for("question", title, [*names, "Cancel"])
        return names.index(reply) if reply in names else None

    def approve(self, q):
        values = "\n".join(f"   {k}: {v}" for k, v in q["args"].items())
        text = f"{'This may be done already. Do it again?' if q['again'] else 'May I do this?'}\n   {q['tool']}\n{values}"
        return self.wait_for("approve", text + (f"\n   time: {q['schedule']}" if q["schedule"] else ""), ["Yes", "No"]) == "Yes"

    def submit(self, text, spoken=False):
        """A typed command, a click on a button, or spoken words."""
        self.entry.delete(0, "end")
        if not text.strip():
            return
        self.write("> " + text)
        if self.kind == "approve" and (spoken or text not in ("Yes", "No")):
            return self.write("Please click Yes or No.")    # a voice from the TV must not approve anything
        if self.kind:
            return self.reply.put(None if text == "Cancel" else text)
        if self.busy:
            return self.write("One moment, I am still working. Press Stop to end it.")
        self.busy = True
        threading.Thread(target=self.work, args=(text,), daemon=True).start()

    def work(self, text):
        try:
            self.assistant.handle(text)
        except Exception as e:                              # the window must never die
            self.say(f"Something went wrong: {e}")
        self.busy = False

    def after_crash(self):
        for run in self.assistant.engine.unfinished():
            if self.answer(f"I was stopped while doing this: {run['plan'].get('goal')}. Should I go on?", ["Go on", "Forget it"]) == "Go on":
                self.assistant.tell(self.assistant.engine.resume(run["id"]))
            else:
                self.assistant.engine.forget(run["id"])

    def open(self):
        self.root.deiconify()
        self.root.lift()
        self.entry.focus_force()

    def keys(self):
        """Windows calls this thread when a hot key is pressed, in every app."""
        from ctypes import wintypes
        import app_control
        u = ctypes.windll.user32
        for number, hold, code, name in ((1, 0x0002 | 0x0001, 0x20, "Ctrl+Alt+Space"), (2, 0x4000, 0x78, "F9")):      # 0x4000: only once while it is held
            if not u.RegisterHotKey(None, number, hold, code):
                self.say(f"Another program already uses {name}. Close it, or choose another key in app.py.")
        msg = wintypes.MSG()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message != 0x0312:
                continue
            app_control.note_window()                       # the app the user is working in
            if msg.wParam == 1:
                self.do(self.open)
            elif not self.voice.ready():
                self.say("Voice is not set up yet. See step 8.")
            else:
                try:
                    self.voice.start()
                    self.say("Listening...")
                    while u.GetAsyncKeyState(0x78) & 0x8000:
                        threading.Event().wait(0.03)
                    heard = self.voice.stop()
                except Exception as e:                      # no microphone, or Windows does not allow it: the keys must go on working
                    self.say(f"I can't use the microphone: {e}")
                    continue
                self.do(lambda h=heard: self.submit(h, spoken=True) if h else self.write("I did not hear anything."))


if __name__ == "__main__":
    Window().root.mainloop()
```

| Key or button | What it does |
|---|---|
| Ctrl+Alt+Space | Opens Veronica over any app |
| Hold F9 | Speak |
| Esc | Hides the window. Later plans still run |
| Yes, No | Only a real click counts. A voice from the TV cannot approve anything |
| Stop, Undo | Undo works for volume, moved files and new names |

**Done when** `python app.py` opens the window and "what's 15% of 2400" answers 360.

## Step 10. First day on your real PC

Nothing in this file has run on a real Windows PC before you. So go through this list once, with test files only. Write down every line that does something else.

| Say or type | This must happen |
|---|---|
| open Notepad and type hello | Notepad opens, "hello" is in it |
| select all and copy it | The text is marked and copied |
| press control s | The Save window opens |
| click Cancel | The Save window closes |
| put Notepad on the left | Notepad fills the left half |
| minimize all windows | You see the desktop |
| set the volume to 30 | The volume is 30. Then press Undo: the old volume is back |
| make a folder called Test | The folder is in Documents |
| rename the test folder to Old test | It has the new name |
| delete the old test folder | It asks. After Yes, the folder is in the Recycle Bin |
| take a screenshot | A picture is in Pictures |
| open the sound settings | The sound page opens |
| in 1 minute lock the screen | It asks nothing. The screen locks after a minute |
| message mom I'm home | It asks. After Yes, WhatsApp opens with the text. You press Send |
| who is Rahul Sharma | It asks if this is a private person before it opens Google |
| when I say quiet time, do set the volume to 0 then minimize all windows | It says "Learned". After that, "quiet time" does both |

**Start with Windows.** Press Win+R and type `shell:startup`. Make a shortcut there to `C:\Veronica\.venv\Scripts\pythonw.exe app.py`, and set "Start in" to `C:\Veronica`.

## Add your own tool

Three small things, and the new command works:

1. The function, in `windows_tools.py`:

```python
@tool("bin.empty", effect="destructive")
def bin_empty():
    ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 7)
```

2. Its line in `pc_actions.json`, in `tools`:

```json
"bin.empty": {"effect": "destructive", "required": [], "optional": [], "outputs": []}
```

3. Its phrases in `pc_actions.json`, in `actions`:

```json
"empty_bin": {"goal": "Empty the Recycle Bin", "say": ["(empty|clean|clear) [out] [the|my] (recycle bin|bin|trash)"], "slots": {}, "steps": [{"tool": "bin.empty", "args": {}}]}
```

**When you write a tool:** one job only. Raise `ToolError` with a sentence that the user understands. Never put the user's words into PowerShell or another command line. If the tool can lose something, use `destructive`.

## All 42 tools

"Asks" means: Veronica shows you the values and waits for Yes.

| Group | Tools | Asks? |
|---|---|---|
| Apps | `app.open`, `app.close` | No |
| Any app | `ui.click` | Only for risky words like send, delete, pay |
| | `ui.type`, `ui.press`, `ui.scroll`, `ui.list` | No |
| Windows | `window.switch`, `window.arrange`, `window.desktop` | No |
| Files | `fs.pick`, `file.open`, `fs.move`, `fs.rename`, `fs.create_folder` | No |
| | `fs.delete` | **Always** |
| Web | `web.open` | No |
| | `web.show` | Only if a name from your contacts is in the question |
| Sound | `volume.set`, `volume.change`, `music.play`, `music.pause`, `music.next`, `music.previous` | No |
| Screen and power | `screen.lock`, `screen.capture`, `settings.open`, `device.battery` | No |
| | `power.set` | **Always** |
| Time and notes | `clock.get`, `timer.set`, `alarm.set`, `reminder.set`, `notify`, `note.add`, `note.list`, `calc.run` | No |
| People | `contacts.pick` | No |
| | `message.send`, `phone.call` | **Yes** |
| Answers | `respond`, `show.list` | No |

Four things need internet: `web.open`, `web.show`, `message.send`, and `music.play` with a name. Everything else works offline.

## Three things you should know

- **"Press enter" does not ask.** "Type hello then press enter" in a chat sends the message. If you do not want this, write `ask=True` in `ui.press`.
- **`web.show` opens Google.** The question then leaves your PC. Questions about your own things ("what is my password") never go there. For "who is Rahul Sharma" it asks first. But "tell me about Priya Mehta" goes there without a question if she is not in your contacts.
- **Alarms need the PC.** If the PC sleeps, no alarm rings. For waking up, use your phone.

## Veronica and Skydive

| | OpenAI Skydive | Veronica |
|---|---|---|
| Speak or type, and it works in your apps | Yes | Yes |
| How it sees your apps | A live video of your screen goes to OpenAI's model | Windows tells it the names of the buttons. No picture |
| Works offline | No | Yes |
| New screens and long tasks it never saw | It can work them out | It cannot. It does the steps you say, in the order you say them |

So Veronica is good for clear commands: "open", "click", "type", "move", "every Monday". For "make a nice chart from this table" you need a large model.

To get closer, teach Veronica your own **routines**: "When I say start my work day, do open Outlook then open Teams then set the volume to 20." From then on, "start my work day" does all three. This works now.

## Android and iPhone

Keep the plan JSON and the model the same. Only the tools are new.

1. Finish the PC first. The engine rules and the plan format must stop changing.
2. Write `engine.py` again in Kotlin (Android) and Swift (iPhone). It has about 410 lines and uses no packages. It is right when the same 7 tests pass.
3. Write the tools. What each phone allows, and what it does not allow, is in `veronica-execution-engine.md`, section 5. An iPhone app may not click in other apps.

## Work order

| # | Do | Done when |
|---|---|---|
| 1 | Steps 1 to 5: the engine | `python tests.py` prints OK 7 times |
| 2 | Step 6: files, apps, sound | The battery line and "try it" work |
| 3 | Step 9 with typing only | "What's 15% of 2400" answers 360 |
| 4 | Step 7: control any app | Lines 1 to 6 of the list in step 10 work |
| 5 | Step 10: the full list | You wrote down and fixed every wrong line |
| 6 | Step 8: voice | 27 of your 30 spoken commands are right |
| 7 | The trained network | `test_model.py` in the NLU guide shows PASS 4 times |
| 8 | Let 5 other people use it for a week | You have a list of their commands that failed. They are your next training rows |

## If you read the older files

`veronica-execution-engine.md` and `execution_engine_v2.py` describe the engine before this one. Use this file for the code. The older file is still right for the phones. This engine also fixes four problems of version 2: a message could be sent twice after a power cut, a question could wait forever, a slow tool could freeze everything, and Stop gave no report.

## Sources

- [whisper.cpp](https://github.com/ggml-org/whisper.cpp), its [options](https://github.com/ggml-org/whisper.cpp/blob/master/examples/cli/README.md) and [releases](https://github.com/ggml-org/whisper.cpp/releases)
- [Vosk models](https://alphacephei.com/vosk/models)
- [uiautomation](https://pypi.org/project/uiautomation/) 2.0.29, [pycaw](https://pypi.org/project/pycaw/), [sounddevice](https://pypi.org/project/sounddevice/), [Send2Trash](https://pypi.org/project/Send2Trash/): function names checked in the package code
- Skydive: [Help Net Security](https://www.helpnetsecurity.com/2026/12/15/openai-skydive-chatgpt-feature/), [Interesting Engineering](https://interestingengineering.com/ai-robotics/openai-skydive-chatgpt-desktop-control), [Digital Trends](https://digitaltrends.com/computing/chatgpt-skydive-has-landed-on-windows-and-chatgpt-plus-users-are-also-getting-a-brief-taste-for-free)
