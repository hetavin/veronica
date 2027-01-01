"""The answer of Viper-Nlu -> an engine plan, a question, or "nothing to do". It never decides what a command means and it runs nothing.

    t = Translator(CommandModel())
    r = t.start("set an alarm for tomorrow at 7")      r = {"kind": "question", "question": "In the morning or in the evening?", "buttons": None, "why": "time"}
    r = t.reply("morning")                             r = {"kind": "plan", "plan": {...}, "say": "The alarm is set ...", "ask_steps": []}
    kind "nothing": only "say".  buttons ["Yes", "No"]: only these two answers count.
    ask_steps: the ids of the steps that the engine must ask about, with the real names, before they run."""
import json, re, sys
from datetime import datetime
from pathlib import Path
import convert
from check_tools import DOC, LINK, TOOLS, conditions, unknown
from common import near
if sys.platform == "darwin":
    import mac_words
from viper_nlu._core import numbers                          # all numbers in a sentence, also as English words

FIX = DOC["translate"]
YES_NO = ["Yes", "No"]
MAC = sys.platform == "darwin"


# ---- check 8: is it in the command? ------------------------------------------------------------

def words(text):
    return re.findall(r"[^\W_]+", text.lower())


def has(said, listed):
    """Is one of these words or phrases in the command? Also with a small spelling difference, or glued to another word"""
    heard = words(said)
    for w in listed:
        parts = words(w)
        if len(parts) > 1:                                   # "pen drive" is also "pendrive", "pen driv"
            joined = "".join(parts)
            if any(near(joined, "".join(heard[i:i + n])) for n in range(1, len(parts) + 2) for i in range(len(heard) - n + 1)):
                return True
        elif any(near(w, h) or len(w) >= 4 and w in h for h in heard):
            return True
    return False


def copied(value, said):
    """Every word of the value is in the command"""
    heard, glued = words(said), "".join(words(said))
    mine = words(value)
    if re.fullmatch(r"(?i)[b-hj-z] drive", value) and value[0].lower() in heard:             # "space left on D": the letter alone is enough. Not A and I, they are words
        return True
    if not mine:                                             # only signs, for example "???"
        return value in said
    return "".join(mine) in glued or all(any(near(w, h) for h in heard) for w in mine)


def number_ok(tool, name, value, said, left=()):
    """left: numbers of the command that the plan does not use. "Louder" is 10, but "9 louder" must not become 10"""
    good = abs(value) in numbers(said)
    if name == "by":
        side = FIX["directions"][tool]["up" if value > 0 else "down"]
        return has(said, side) and (good or abs(value) == 10 and not left or has(said, FIX["numbers"].get(str(abs(value)), [])))
    return good or has(said, FIX["numbers"].get(str(value), []))


def not_said(plan, said):
    """The values of the model that are not in the words of the user: [(tool, input, value)]"""
    out = [("the plan", "time", plan["time"])] if "time" in plan and not copied(plan["time"], said) else []
    tools = {s["id"]: s["tool"] for s in plan["steps"]}
    used = numbers(" ".join(re.findall(r"[^\W_]+", json.dumps([s["args"] for s in plan["steps"]] + [s.get("when") for s in plan["steps"]] + [plan.get("time")], ensure_ascii=False))))
    left = {int(x) for x in re.findall(r"\d+", said.split(" [memory] ")[0])} - used
    for s in plan["steps"]:
        for name, value in s["args"].items():
            spec = TOOLS[s["tool"]]["inputs"][name]
            if isinstance(value, str) and LINK.fullmatch(value):
                continue
            if spec["type"] == "whole number":
                ok = number_ok(s["tool"], name, value, said, left)
            elif spec["type"] == "folder" and value in spec["values"]:
                ok = copied(value, said) or has(said, FIX["folders"][value])
            elif spec["type"] in ("text", "folder", "path"):
                ok = copied(value, said) or has(said, FIX["names"].get(value, []))
            else:
                continue                                     # a choice of a fixed list, for example "newest": nothing is copied
            if not ok:
                out.append((s["tool"], name, value))
        for w in conditions(s):
            if type(w["right"]) is int and w["right"] not in numbers(said):
                m = LINK.fullmatch(w["left"])
                listed = FIX["conditions"].get(f"{m[2]} {w['right']}", [])
                if listed != "any" and not has(said, listed):
                    out.append((tools[m[1]], m[2], w["right"]))
    return out


def types_the_command(plan, said):
    """The plan only types text, and nothing in the rest of the command speaks of typing"""
    if any(s["tool"] != "ui.type" for s in plan["steps"]):
        return None
    texts, rest = [s["args"]["text"] for s in plan["steps"]], " ".join(said.split())
    for t in texts:
        rest = rest.replace(t, " ", 1)
    heard = words(rest)
    return None if any(near(w, h) for w in FIX["typing"] for h in heard) else " ".join(texts)


# ---- which steps ask ------------------------------------------------------------------------------

def has_words(text, listed):
    text = " " + " ".join(words(text)) + " "
    return any(f" {w} " in text for w in listed)


def step_asks(step, before=None):
    """Must the engine ask before this step? tools.json decides. before: the step before it"""
    asks, a = TOOLS[step["tool"]]["asks"], step["args"]
    if asks["when"] != "sometimes":
        return asks["when"] == "always"
    for rule in asks["only_if"]:
        if "real_name_has" in rule:
            hit = has_words(a["target"], rule["real_name_has"])       # the engine looks again at the real name of the button
        elif "keys_have" in rule:
            hit = bool(set(rule["keys_have"]) & set(a["keys"].split())) and ("right_after" not in rule or before is not None and before["tool"] == rule["right_after"])
        else:
            hit = all(a.get(k) == v for k, v in rule.items())
        if hit:
            return True
    return False


# ---- the sentence for the report ----------------------------------------------------------------------

def spoken_time(s):
    if "at" in s:
        return f"for {datetime.fromisoformat(s['at']):%A %d %B, %H:%M}"
    if s["repeat"] == "hourly":
        return "for every hour" if s["every"] == 1 else f"for every {s['every']} hours"
    days = {"daily": "every day", "weekly": "every " + ", ".join(d.capitalize() for d in s.get("days", [])), "monthly": f"on day {s.get('day')} of every month"}[s["repeat"]]
    return f"for {days} at {s['time']}"


def spoken_length(n):
    parts = [(n // 3600, "hour"), (n % 3600 // 60, "minute"), (n % 60, "second")]
    return " and ".join(f"{x} {u}" + "s" * (x != 1) for x, u in parts if x)


def sentence(step, steps, results=None, field="done"):
    """What the step did (or with field "do": what it should do), from the fixed text in tools.json. steps: {id: step}. results: {id: output} with the real names, after the run"""
    a, tool, results = step["args"], TOOLS[step["tool"]], results or {}

    def name_of(value, what):
        m = LINK.fullmatch(str(value))
        if not m:
            return Path(value).name if re.search(r"[\\/]", value) else value
        real, other = results.get(m[1], {}), steps[m[1]]["args"]
        if real.get("name") or real.get("path"):
            return real.get("name") or Path(real["path"]).name
        return f'"{other.get("query") or other["name"]}"' if other.get("query") or other.get("name") else what
    by = a.get("by", 0)
    fill = {**a, "file": name_of(a.get("path") or a.get("file") or "", "the file"), "folder": name_of(a.get("folder", "Documents"), "the folder"), "by": abs(by), "up|down": "up" if by > 0 else "down",
            "ON|OFF": "ON" if a.get("on") else "OFF", "setting": FIX["settings"].get(a.get("name"), ""), "name": a.get("name", "The window"), "side": TOOLS["window.arrange"]["side_words"].get(a.get("side"), ""),
            "when": spoken_time(a["when"]) if isinstance(a.get("when"), dict) else "", "on": spoken_time(a["when"]).replace("for ", "on " if "at" in a["when"] else "", 1) if isinstance(a.get("when"), dict) else "", "seconds": spoken_length(a["seconds"]) if type(a.get("seconds")) is int else ""}
    if step["tool"] in ("fs.pick", "bin.restore"):
        real = results.get(step["id"], {})
        fill["file"] = real.get("name") or (Path(real["path"]).name if real.get("path") else f'"{a["query"]}"' if "query" in a else "the file")
    if field == "do":                                        # stands in the middle of a sentence
        if not fill["setting"].startswith(("Wi-Fi", "Bluetooth")):
            fill["setting"] = fill["setting"][:1].lower() + fill["setting"][1:]
        computer = "Mac" if sys.platform == "darwin" else "PC"
        fill["power"] = f"put this {computer} to sleep" if a.get("to") == "sleep" else f"{a.get('to')} this {computer}"
    text = re.sub(r"\{([^{}]+)\}", lambda m: str(fill[m[1]]), tool[field])
    return text if field == "do" else text[0].upper() + text[1:]


def report(plan, results=None):
    """One short sentence for the plan. After the run: results = {id: output} of the steps that worked, then only these count"""
    steps = {s["id"]: s for s in plan["steps"]}
    done = [s for s in plan["steps"] if results is None or s["id"] in results]
    main = [s for s in done if TOOLS[s["tool"]]["level"] != "safe" or s["tool"] in ("respond", "show.list", "notify")] or done
    return " ".join(sentence(s, steps, results) for s in main) or FIX["say"]["not_a_command"]


# ---- the translator ------------------------------------------------------------------------------------

def question(text, why, buttons=None):
    return {"kind": "question", "question": text, "buttons": buttons, "why": why}


def nothing(say):
    return {"kind": "nothing", "say": say}


def make(answer, said, limit, now, zone, times=None, sure_now=False):
    """One answer of the model -> {"kind": "plan" | "question" | "nothing", ...}. said: the command and the answers of the user.
    times: {"s1": [answers to "when?"]}. sure_now: the user has said Yes to "Did you mean ...?" """
    js, times = answer["json"], times or {}
    if unknown(js):                                          # a tool, an input or a value that tools.json does not know
        return nothing(FIX["say"]["other"])
    if js["status"] == "none":
        return nothing(FIX["say"].get(js["reason"], FIX["say"]["other"]))
    if js["status"] == "ask":
        only = "should i only" in js["question"].lower()
        return question(js["question"], "model", YES_NO if only else None)

    steps, before = json.loads(json.dumps(js["steps"])), None
    ask_steps = []
    for s in steps:
        if step_asks(s, before):
            ask_steps.append(s["id"])
        before = s
    heard = set(words(said))
    if {"shift", "delete"} <= heard | ({"delete"} if "del" in heard else set()) and any(s["tool"] == "ui.press" and "delete" in s["args"]["keys"] for s in steps):
        return nothing(DOC["safety"]["say"]["forever"])      # the model leaves the word shift out: "press shift delete" must not become "press delete"
    if not sure_now:
        text, strange = types_the_command(js, said), not_said(js, said)
        if text:
            return question(f'Should I type this text: "{text}"?', "typing", YES_NO)
        if strange:
            values = ", ".join(f'"{v}"' for _, _, v in strange)
            return question(f"I did not find {values} in your command. Did you mean: {answer['sentence']}?", "not said", YES_NO)
        if answer["sure"] < limit or answer["ask_first"] and not ask_steps:      # ask_first because of a step: the engine asks there, with the real name
            return question(f"Did you mean: {mac_words.sentence(answer['sentence']) if MAC else answer['sentence']}?", "not sure", YES_NO)

    plan = {"plan_version": "2", "goal": "", "steps": steps}
    if "time" in js:
        when, ask = convert.schedule(js["time"], now, zone, times.get("time", ()))
        if ask == convert.TOO_OFTEN:
            return nothing(FIX["say"]["other"])
        if ask:
            return {**question(ask, "time"), "about": "time"}
        plan["schedule"] = when
    for s in steps:
        for name, spec in TOOLS[s["tool"]]["inputs"].items():
            if name in s["args"] and spec.get("in_the_plan"):
                more = times.get(s["id"], ())
                value, ask = convert.schedule(s["args"][name], now, zone, more) if spec["in_the_plan"] == "schedule" else convert.seconds(s["args"][name], more)
                if ask == convert.TOO_OFTEN:
                    return nothing(FIX["say"]["other"])
                if ask:
                    return {**question(ask, "time"), "about": s["id"]}
                s["args"][name] = value
        if s["tool"] == "ui.press":
            keys = mac_words.keys(s["args"]["keys"].split()) if MAC else [FIX["keys"].get(k, k) for k in s["args"]["keys"].split()]
            if keys == ["page"]:
                return nothing(FIX["say"]["other"])          # page up or page down?
            s["args"]["keys"] = " ".join(dict.fromkeys(keys))
    say = report(plan)
    plan["goal"] = say
    if "schedule" in plan:
        say = f"I will do this {spoken_time(plan['schedule'])}. After that: {say}"
    return {"kind": "plan", "plan": plan, "say": say, "ask_steps": ask_steps}


class Translator:
    """One command with all its questions"""

    def __init__(self, model, now=lambda: datetime.now().astimezone(), zone=None):
        self.model, self.now, self.zone = model, now, zone or convert.local_zone()

    def start(self, command):
        self.command, self.asked, self.times, self.yes = command, [], {}, False
        return self._ask_model()

    def _ask_model(self):
        self.answer = self.model.predict(self.command, question=[q for q, _ in self.asked], answer=[a for _, a in self.asked])
        return self._make()

    def _make(self):
        said = " ".join([self.command] + [a for _, a in self.asked])
        self.last = make(self.answer, said, self.model.limit, self.now(), self.zone, self.times, self.yes)
        return self.last

    def reply(self, text):
        """The answer of the user to the last question"""
        q, text = self.last, " ".join(text.split())
        if q["kind"] != "question":
            raise ValueError("there is no open question")
        if not text:
            return q
        if q["buttons"]:
            choice = text.lower().strip(" .!")
            if choice not in ("yes", "no"):
                return q                                     # only Yes or No: the same question again
            if choice == "no":
                self.last = nothing(FIX["say"]["not_a_command"] if q["why"] == "model" else FIX["say"]["no"])
                return self.last                             # the model is not asked
            text = choice
        if q["why"] == "model":
            self.asked.append((q["question"], text))
            return self._ask_model()
        if q["why"] == "time":
            self.times.setdefault(q["about"], []).append(text)
        else:
            self.yes = True
        return self._make()
