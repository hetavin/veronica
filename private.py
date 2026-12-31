"""The words that the user lets Veronica type, note or remind are never saved: only "[typed text, 12 letters]".
hide_run(rec): a run file.   hide_record(record, result): a line of the saved commands.   They return a copy, the engine itself still knows the words.
A later plan that is not over keeps its words, or it could not do its work. When it is over, hide_run() is used on it too."""
import copy, json, re, sys
from pathlib import Path
from check_tools import DOC
from common import load, save
if sys.platform == "darwin":
    import mac_rings as rings
else:
    import rings

TEXT = {"ui.type": "text", "note.add": "text", "reminder.set": "text", "notify": "text"}
FIXED = {x.lower().rstrip(".") for x in DOC["report"]["own_texts"]}          # texts of the engine itself: they may stay
WORDS = {*DOC["translate"]["typing"], "note", "notes", "remind", "reminder", "yaad", "password", "paste", "say", "notify", "notification", "tell"}
SHOWS = re.compile(r'(It shows: |You just typed: )"(.*)"', re.S)
MARK = re.compile(r"\[typed text, \d+ letters?\]")


def mark(text):
    text = str(text)
    return text if MARK.fullmatch(text) or text.strip().lower().rstrip(".") in FIXED else f"[typed text, {len(text)} letter{'s' * (len(text) != 1)}]"


def typed(plan):
    """All such words in a plan"""
    return [s["args"][TEXT[s["tool"]]] for s in (plan or {}).get("steps", []) if s.get("tool") in TEXT and isinstance(s.get("args", {}).get(TEXT[s["tool"]]), str)]


def _args(tool, args):
    return {**args, TEXT[tool]: mark(args[TEXT[tool]])} if tool in TEXT and isinstance(args, dict) and isinstance(args.get(TEXT[tool]), str) else args


def _out(value, words):
    """The words out of every text in here, also with other spaces or capital letters"""
    if isinstance(value, str):
        value = SHOWS.sub(lambda m: f'{m[1]}"{mark(m[2])}"', value)              # typed words that arrived in another way
        for x in sorted({w for w in words if w.strip() and mark(w) != w}, key=len, reverse=True):
            pattern = r"\s+".join(re.escape(p) for p in x.split())
            value = re.sub((r"(?<!\w)" if x.strip()[0].isalnum() else "") + pattern + (r"(?!\w)" if x.strip()[-1].isalnum() else ""), lambda m, x=x: mark(x), value, flags=re.I)
        return value
    if isinstance(value, dict):
        return {k: _out(v, words) for k, v in value.items()}
    return [_out(v, words) for v in value] if isinstance(value, list) else value


def _notes_out(rec):
    """The own notes of the user are only in their own file: not in the output of note.list, and not in the steps that got them"""
    mine = {s["id"] for s in (rec.get("plan") or {}).get("steps", []) if s.get("tool") == "note.list"}
    if not mine:
        return rec
    rec = copy.deepcopy(rec)
    hide = lambda v: [mark(x) for x in v] if isinstance(v, list) else mark(v) if isinstance(v, str) else v
    for s in rec["plan"]["steps"]:
        linked = {k for k, v in s.get("args", {}).items() if any(f"steps.{i}.output" in str(v) for i in mine)}
        for x in ((rec.get(place) or {}).get(s["id"]) for place in ("steps", "done")):
            if x and s["id"] in mine and isinstance(x.get("output"), dict):
                x["output"] = {k: hide(v) for k, v in x["output"].items()}
            if x and isinstance(x.get("args"), dict):
                x["args"] = {k: hide(v) if k in linked else v for k, v in x["args"].items()}
    return rec


def hide_run(rec):
    """Only at the fixed places, so a typed "a" does not change a path"""
    rec = _notes_out(rec)
    if not typed(rec.get("plan")):
        return rec
    words, tools = typed(rec["plan"]), {s["id"]: s["tool"] for s in rec["plan"]["steps"]}
    rec = copy.deepcopy(rec)
    for s in rec["plan"]["steps"]:
        s["args"] = _args(s["tool"], s["args"])
    if rec["plan"].get("goal"):
        rec["plan"]["goal"] = _out(rec["plan"]["goal"], words)
    for place in ("steps", "done"):
        for sid, x in (rec.get(place) or {}).items():
            if tools.get(sid) in TEXT:
                x.update({k: _out(x[k], words) for k in ("error", "say") if k in x})
                if "args" in x:
                    x["args"] = _args(tools[sid], x["args"])
                if isinstance(x.get("output"), dict):
                    x["output"] = {k: v if k == "undo" else _out(v, words) for k, v in x["output"].items()}
            way = (x.get("output") or {}).get("undo") if isinstance(x.get("output"), dict) else None
            if isinstance(way, dict) and way.get("tool") in TEXT:
                way["args"] = _args(way["tool"], way["args"])
    for sid, x in (rec.get("approved") or {}).items():
        if tools.get(sid) in TEXT and isinstance(x, dict):
            rec["approved"][sid] = _args(tools[sid], {**x, "args": _args(tools[sid], x["args"])} if isinstance(x.get("args"), dict) else x)
    return rec


def _wrong_words(text):
    return any(w in WORDS for w in re.findall(r"[^\W_]+", text.lower()))


def hide_record(record, plan=None):
    """One command with its questions and its result"""
    answers = [a.get("json", {}) for a in record.get("model", []) if isinstance(a, dict)]
    words = [w for p in [plan, *answers] for w in typed(p)]
    said = [record.get("command", "")] + [q["answer"] for q in record.get("questions", []) if isinstance(q.get("answer"), str)]
    out = _out(record, words)
    lost = any(not any(_out(t, [w]) != t for t in said) for w in words if mark(w) != w) and record.get("command")      # the model wrote the words in another way than the user
    unknown = not words and (_wrong_words(record.get("command", "")) or any(_wrong_words(q.get("question", "")) for q in record.get("questions", []))) and not any(p.get("status") == "ready" for p in answers)
    if lost or unknown:                                      # which words are they? Not known, so none of the user's own words stay
        out["command"] = mark(out["command"]) if out.get("command") else out.get("command")
        for q in out.get("questions", []):
            if isinstance(q.get("answer"), str) and q["answer"].lower() not in ("yes", "no", "no answer"):
                q["answer"] = mark(q["answer"])
    return out


# ---- the files are locked with the protection of Windows (DPAPI): only this Windows user can read them ----
def locked(rec):
    """What stands in the file. Outside are only the things that say nothing about the user"""
    return {**{k: rec[k] for k in ("version", "id", "status", "number") if k in rec}, "locked": rings.lock(json.dumps(rec, ensure_ascii=False, default=str))}


def opened(x):
    """The record again. A file from before this rule is not locked. None = can't be read"""
    if isinstance(x, dict) and "locked" in x:
        try:
            return json.loads(rings.unlock(x["locked"]))
        except (OSError, ValueError, TypeError):
            return None
    return x


def read(file):
    return opened(load(Path(file)))


def lines(file):
    """All saved commands. A line that can't be read is left out"""
    out = []
    for line in Path(file).read_text(encoding="utf-8").splitlines():
        try:
            out.append(opened(json.loads(line)))
        except ValueError:                                   # half a line from a crash
            pass
    return [x for x in out if x is not None]


def hide_files(folder):
    """Old files from before these rules: words out, then locked. Rewritten once. folder: the folder of the engine. Returns how many were changed"""
    n = 0
    for f in folder.glob("runs/*.json"):
        rec = load(f)
        if not rec or "locked" in rec:
            continue
        try:
            new = locked(hide_run(rec))
        except (KeyError, TypeError, AttributeError):        # nobody knows what is in it
            continue
        save(f, new)
        n += 1
    f = folder / "commands.jsonl"
    if f.exists():
        old, new = f.read_text(encoding="utf-8").splitlines(), []
        for line in old:
            try:
                new.append(line if "locked" in json.loads(line) else json.dumps(locked(hide_record(json.loads(line)))))
            except (ValueError, KeyError, TypeError, AttributeError):                # half a line from a crash
                pass
        if new != old:
            n += 1
            tmp = f.with_suffix(".tmp")
            tmp.write_text("".join(x + "\n" for x in new), encoding="utf-8")
            tmp.replace(f)
    return n


if __name__ == "__main__":                                   # python private.py data/engine/commands.jsonl      only this Windows user can do it
    sys.stdout.reconfigure(encoding="utf-8")
    for x in lines(sys.argv[1]) if sys.argv[1].endswith("l") else [read(sys.argv[1])]:
        print(json.dumps(x, ensure_ascii=False))
