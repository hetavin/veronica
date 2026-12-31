"""Checks tools.json against the installed model.   python check_tools.py            the list itself, and the 200 commands in checks/check_200.jsonl
                                                 python check_tools.py --saved F  also the saved answers of the model in the file F
It only reads and asks the model. It runs no tool."""
import json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOC = json.loads((HERE / "tools.json").read_text(encoding="utf-8"))
TOOLS, PLAN = DOC["tools"], DOC["plan"]


def mac_words(x):
    """The sentences for the user on a Mac. Only these, never the fixed lists of the checks"""
    if isinstance(x, dict):
        return {k: mac_words(v) for k, v in x.items()}
    if isinstance(x, list):
        return [mac_words(v) for v in x]
    for a, b in (("Recycle Bin", "Trash"), ("This PC", "This Mac"), ("this PC", "this Mac"), ("the PC", "the Mac"), ("Windows", "macOS")) if isinstance(x, str) else ():
        x = x.replace(a, b)
    return x


if sys.platform == "darwin":
    DOC["safety"]["say"], DOC["report"] = mac_words(DOC["safety"]["say"]), mac_words(DOC["report"])
    DOC["translate"]["keys"] = {"mod": "cmd"}               # on a Mac "ctrl" is another key
    for t in TOOLS.values():
        t.update({k: mac_words(t[k]) for k in ("errors", "question", "do", "done", "warning") if k in t})
LINK = re.compile(r"\{\{steps\.(\w+)\.output\.(\w+)\}\}")
IS = {"whole number": lambda v: type(v) is int, "true or false": lambda v: type(v) is bool}


def wrong_value(spec, v):
    """What tools.json does not know about this value, or None"""
    kind = spec["type"]
    if kind in IS:
        if not IS[kind](v):
            return "wrong type"
        return "number is not allowed" if kind == "whole number" and (not spec["min"] <= v <= spec["max"] or v in spec.get("not_values", [])) else None
    if not isinstance(v, str) or not v.strip():
        return "wrong type"
    if kind == "choice":
        return None if v in spec["values"] else "unknown value"
    if kind == "keys":
        return None if all(k in spec["values"] for k in v.split()) else "unknown key"
    if kind == "path":
        return None if re.search(r"[\\/]", v) else "not a path"
    return None                                              # folder and text: the words of the user


def conditions(s):
    """"when" of a step: nothing, one condition, or a list where all must be true"""
    when = s.get("when", [])
    return when if isinstance(when, list) else [when]


def unknown(js):
    """Everything in an answer of the model that tools.json does not know"""
    if js.get("status") not in PLAN["status"]:
        return [f"status {js.get('status')}"]
    if js["status"] == "none":
        return [] if js.get("reason") in PLAN["reasons"] else [f"reason {js.get('reason')}"]
    if js["status"] == "ask":
        return [] if set(js) == {"status", "question"} else ["ask: other fields"]
    out, have = [f"plan field {k}" for k in js if k not in ("status", "time", "steps")], {}
    for s in js["steps"]:
        name, t = s.get("tool"), TOOLS.get(s.get("tool"))
        out += [f"step field {k}" for k in s if k not in PLAN["step_fields"]]
        if not t:
            out.append(f"tool {name}")
            continue
        out += [f"{name}: {a} is missing" for a, spec in t["inputs"].items() if spec["needed"] and a not in s["args"]]
        if t.get("needs_one_input") and not s["args"]:
            out.append(f"{name}: no input")
        for a, v in s["args"].items():
            spec, link = t["inputs"].get(a), LINK.fullmatch(v) if isinstance(v, str) else None
            if not spec:
                out.append(f"{name}: input {a}")
            elif link:
                if link[2] not in spec.get("links", []) or link[2] not in TOOLS.get(have.get(link[1]), {"outputs": {}})["outputs"]:
                    out.append(f"{name}.{a}: link {v}")
            elif spec.get("only_links"):
                out.append(f"{name}.{a}: must be a link")
            elif wrong_value(spec, v):
                out.append(f"{name}.{a}: {wrong_value(spec, v)}: {v!r}")
        when = conditions(s)
        if len(when) > PLAN["conditions"]["most"]:
            out.append(f"{name}: too many conditions")
        for w in when:
            m = LINK.fullmatch(str(w["left"]))
            kind = m and PLAN["conditions"]["allowed"].get(have.get(m[1]), {}).get(m[2])
            if not kind or not IS[kind](w["right"]) or w["op"] not in PLAN["ops"]:
                out.append(f"{name}: condition {w}")
        have[s["id"]] = name
    return out


def check_list():
    """tools.json itself, and against everything that the package allows"""
    import copy
    from importlib.metadata import version
    from viper_nlu import CommandModel, _core, _risky
    model, bad, n = CommandModel(), [], 0

    def ok(good, text):
        nonlocal n
        n += 1
        if not good:
            bad.append(text)
    ok(DOC["model"] == "Viper-Nlu " + version("Viper-Nlu"), "another version of the model")
    ok(set(TOOLS) == set(model.tools), f"other tools: {set(TOOLS) ^ set(model.tools)}")
    ok([sum(t["group"] == g for t in TOOLS.values()) for g in "ABCDEF"] == [10, 9, 13, 8, 6, 4], "groups")
    ok(set(PLAN["reasons"]) == _core.REASONS, "reasons")
    ok({(t, o): k for t, x in PLAN["conditions"]["allowed"].items() for o, k in x.items()} == {k: {int: "whole number", bool: "true or false"}[v] for k, v in _core.CONDITIONS.items()}, "conditions")
    for name, m in model.tools.items():
        t = TOOLS[name]
        ok({"group", "level", "inputs", "outputs", "asks", "undo", "windows", "errors", "limit_s"} <= set(t), f"{name}: a field is missing")
        ok([a for a, s in t["inputs"].items() if s["needed"]] == m["required"] and [a for a, s in t["inputs"].items() if not s["needed"]] == m["optional"], f"{name}: inputs")
        ok(list(t["outputs"]) == m["output"], f"{name}: outputs")
        ok(t["level"] == {"read": "safe", "change": "change", "risky": "risky"}[m["effect"]], f"{name}: level")
        ok((t["asks"]["when"] == "always") == (t["level"] == "risky") == (m["ask_first"] == "always"), f"{name}: asks")
        ok(t["windows"]["way"] in DOC["about"]["ways"] and type(t["limit_s"]) is int and 1 <= t["limit_s"] <= 300, f"{name}: way or time limit")
        ok(t["undo"] == "none" or {"how", "asks"} <= set(t["undo"]) and t["undo"].get("tool", name) in TOOLS, f"{name}: undo")
        ok(t["errors"] and all(e[0].isupper() or e[0] == "{" or e.startswith("macOS") for e in t["errors"].values()) and all(e.endswith((".", '"')) for e in t["errors"].values()), f"{name}: errors")
        for a, s in t["inputs"].items():
            values = _core.SETTINGS if name.startswith("setting.") and a == "name" else _core.KEYS if a == "keys" else _core.FOLDERS if a == "folder" else _core.VALUES.get(a)
            ok(set(s.get("values", [])) == (values or set()), f"{name}.{a}: values")
    for name in _core.SETTINGS:                              # the same switches ask as in the package
        for on in (True, False):
            ok(_risky({"tool": "setting.set", "args": {"name": name, "on": on}}) == ({"name": name, "on": on} in TOOLS["setting.set"]["asks"]["only_if"]), f"setting.set {name} {on}: asks")
    good = {"status": "ready", "steps": [{"id": "s1", "tool": "device.battery", "args": {}}, {"id": "s2", "tool": "volume.set", "args": {"level": 30}, "when": {"left": "{{steps.s1.output.level}}", "op": "<", "right": 20}}]}
    ok(unknown(good) == [], "a good plan is refused")
    for change in (lambda p: p["steps"][1].update(tool="fs.zip"), lambda p: p["steps"][1]["args"].update(level=101), lambda p: p["steps"][1]["args"].update(level=True), lambda p: p["steps"][1]["args"].update(x=1),
                   lambda p: p["steps"][1].update(args={}), lambda p: p["steps"][1]["when"].update(left="{{steps.s1.output.nope}}"), lambda p: p["steps"][1].update(retry=3), lambda p: p.update(schedule=1),
                   lambda p: p["steps"][1].update(tool="power.set", args={"to": "hibernate"}), lambda p: p["steps"][1].update(tool="file.open", args={"path": "{{steps.s1.output.level}}"}),
                   lambda p: p["steps"][1].update(tool="setting.set", args={"name": "vpn", "on": True}), lambda p: p["steps"][1].update(tool="ui.press", args={"keys": "mod ü"})):
        p = copy.deepcopy(good)
        change(p)
        ok(len(unknown(p)) > 0, f"a wrong plan is not found: {p}")
    return model, n, bad


def ask(model, text):
    """A row of the check part: 'command [ask] question [answer] answer'. The package wants them one by one"""
    first, *rest = text.split(" [ask] ")
    pairs = [r.split(" [answer] ") for r in rest]
    return model.predict(first, question=[p[0] for p in pairs], answer=[p[1] for p in pairs])


def sure(rows, limit):
    """rows: [(sure, right)]"""
    import statistics
    good, bad, every = sorted(s for s, r in rows if r), sorted(s for s, r in rows if not r), [s for s, _ in rows]
    print(f"   sure: lowest {min(every):.4f}, middle {statistics.median(every):.4f}, highest {max(every):.4f}. Below {limit}: {sum(s < limit for s in every)} of {len(every)}")
    for name, x in (("right", good), ("wrong", bad)):
        if x:
            print(f"   {name}: {len(x)}, middle {statistics.median(x):.4f}, average {statistics.mean(x):.4f}, lowest {x[0]:.4f}, highest {x[-1]:.4f}, below the limit {sum(s < limit for s in x)} ({100 * sum(s < limit for s in x) / len(x):.1f}%)")
    if good and bad:
        wins = sum((b < g) + (b == g) / 2 for g in good for b in bad) / len(good) / len(bad) if len(good) * len(bad) < 3e7 else None
        print(f"   a wrong answer is less sure than a right one in {100 * wins:.1f}% of all pairs (50% = no difference)")


def show_missing(plans):
    found = {}
    for js in plans:
        for u in unknown(js):
            found[u] = found.get(u, 0) + 1
    used = {(s["tool"], a) for js in plans for s in js.get("steps", []) for a in s["args"]}
    print(f"   tools used: {len({s['tool'] for js in plans for s in js.get('steps', [])})} of 50, inputs used: {len(used)} of {sum(len(t['inputs']) for t in TOOLS.values())}. NOT in tools.json: {found or 'nothing'}")
    return len(found)


def main():
    import time
    sys.stdout.reconfigure(encoding="utf-8")
    model, n, bad = check_list()
    print(f"1. tools.json against the package: {n} checks, {n - len(bad)} passed", *bad, sep="\n   ")
    rows = [json.loads(x) for x in (HERE / "checks/check_200.jsonl").read_text(encoding="utf-8").splitlines()]
    start, got = time.perf_counter(), [ask(model, r["text"]) for r in rows]
    print(f"2. {len(rows)} commands of the check part of round 5, asked now ({(time.perf_counter() - start) * 1000 / len(rows):.0f} ms each)")
    missing = show_missing([g["json"] for g in got])
    sure([(g["sure"], g["json"] == r["json"]) for g, r in zip(got, rows)], model.limit)
    (HERE / "checks/check_200_answers.jsonl").write_text("".join(json.dumps({"text": r["text"], "wanted": r["json"], "right": g["json"] == r["json"], **g}, ensure_ascii=False) + "\n" for g, r in zip(got, rows)), encoding="utf-8")
    if "--saved" in sys.argv:
        from viper_nlu import UNCLEAR, _core
        rows, out = [json.loads(x) for x in Path(sys.argv[sys.argv.index("--saved") + 1]).read_text(encoding="utf-8").splitlines()], []
        for r in rows:
            try:
                js = json.loads(r["written"])
                js = UNCLEAR if _core.problems(r["text"], js) else js
            except (ValueError, KeyError, TypeError, AttributeError, IndexError):
                js = UNCLEAR
            out.append(js)
        print(f"3. {len(rows)} saved answers of the same model")
        missing += show_missing(out)
        sure([(r["sure"], js == r["json"]) for r, js in zip(rows, out)], model.limit)
    return bool(bad or missing)


if __name__ == "__main__":
    sys.exit(main())
