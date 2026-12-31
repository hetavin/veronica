"""python test_translate.py              checks of translate.py, then the 200 commands (asked now)
python test_translate.py --saved F    also the saved answers of the same model in the file F
Runs no tool. The clock is fixed: Monday 2026-12-28, 10:00."""
import collections, json, sys
from datetime import datetime
from pathlib import Path
import convert, engine
from test_count import Count
from check_tools import HERE, TOOLS, ask
from translate import Translator, make, report

NOW, ZONE = datetime.fromisoformat("2026-12-28T10:00:00+05:30"), "Asia/Kolkata"
TOOLS_ONLY = {name: engine.needed(name) for name in TOOLS}  # the 50 tools without a function, only to check plans with the engine
errors = lambda plan: engine.check(plan, TOOLS_ONLY)


class Script:
    """Answers like the model, but always what the test wants"""
    limit = 0.8535

    def __init__(self, *answers):
        self.answers, self.calls = list(answers), []

    def predict(self, text, question=None, answer=None):
        self.calls.append((text, list(question), list(answer)))
        return self.answers.pop(0)


def says(js, sure=0.9, ask_first=False, sentence="do it"):
    return {"json": js, "sure": sure, "ask_first": ask_first, "sentence": sentence, "problem": None}


def ready(*steps, **more):
    return {"status": "ready", "steps": [{"id": f"s{i}", "tool": t, "args": a, **(x[0] if x else {})} for i, (t, a, *x) in enumerate(steps, 1)], **more}


def talk(command, *turns):
    """turns: answers of the model (dicts) and of the user (texts) -> (all results, the model)"""
    model = Script(*[t for t in turns if isinstance(t, dict)])
    t = Translator(model, now=lambda: NOW, zone=ZONE)
    out = [t.start(command)]
    for text in [t for t in turns if isinstance(t, str)]:
        out.append(t.reply(text))
    return out, model


def behaviour():
    count = Count("translate")
    ok = count.ok
    pick = ("fs.pick", {"query": "report"})
    link = "{{steps.s1.output.path}}"
    # 1. everything of a plan stays
    js = ready(("device.battery", {}), ("setting.get", {"name": "wifi"}), ("volume.set", {"level": 20}, {"when": [{"left": "{{steps.s1.output.level}}", "op": "<", "right": 30}, {"left": "{{steps.s2.output.on}}", "op": "==", "right": True}]}),
               ("app.open", {"name": "Word"}, {"depends_on": ["s3"]}), ("app.open", {"name": "Notepad"}, {"run_if_failed": ["s4"]}))
    r = talk("if the battery is below 30 and wifi is on set volume to 20 then open Word, else Notepad", says(js))[0][0]
    ok(r["kind"] == "plan" and r["plan"]["steps"] == js["steps"] and not errors(r["plan"]), "steps, when as a list, depends_on and run_if_failed stay")
    # 2. a question of the model
    r, m = talk("set an alarm", says({"status": "ask", "question": "For what time?"}), says(ready(("alarm.set", {"when": "7 am"}))), "7 am")
    ok(r[0]["question"] == "For what time?" and r[0]["buttons"] is None and m.calls[1] == ("set an alarm", ["For what time?"], ["7 am"]), "question and answer go back to the model")
    ok(r[1]["kind"] == "plan" and r[1]["plan"]["steps"][0]["args"]["when"] == {"at": "2026-12-29T07:00:00+05:30"}, "alarm time")
    # 3. nothing
    for reason, say in (("not_a_command", "Nothing to do."), ("no_tool", "I'm not capable of this right now."), ("outside_system", "I'm not capable of this right now."), ("not_understood", "I'm not capable of this right now.")):
        ok(talk("x", says({"status": "none", "reason": reason}))[0][0] == {"kind": "nothing", "say": say}, reason)
    # 4. Should I only
    only = says({"status": "ask", "question": "I can't send messages. Should I only open Chrome?"})
    r, m = talk("open Chrome and message Rahul", only, "maybe", "No")
    ok(r[0]["buttons"] == ["Yes", "No"] and r[1] == r[0] and r[2] == {"kind": "nothing", "say": "Nothing to do."} and len(m.calls) == 1, "Should I only: only Yes or No, No without the model")
    r, m = talk("open Chrome and message Rahul", only, says(ready(("app.open", {"name": "Chrome"}))), "yes")
    ok(r[1]["kind"] == "plan" and m.calls[1][2] == ["yes"], "Should I only: Yes")
    # 5. not sure, and ask_first
    r, m = talk("open Chrome", says(ready(("app.open", {"name": "Chrome"})), 0.85, True, "open Chrome"), "yes")
    ok(r[0]["question"] == "Did you mean: open Chrome?" and r[1]["kind"] == "plan" and len(m.calls) == 1, "not sure")
    ok(talk("open Chrome", says(ready(("app.open", {"name": "Chrome"})), 0.85, True), "no")[0][1] == {"kind": "nothing", "say": "OK, I did not do it."}, "not sure, no")
    ok(talk("öffne Chrome", says(ready(("app.open", {"name": "Chrome"})), 0.9, True))[0][0]["why"] == "not sure", "ask_first without a risky step")
    r = talk("delete the report", says(ready(pick, ("fs.delete", {"path": link})), 0.9, True))[0][0]
    ok(r["kind"] == "plan" and r["ask_steps"] == ["s2"], "delete: the engine asks at the step")
    for tool, args, before, want in (("ui.press", {"keys": "enter"}, True, True), ("ui.press", {"keys": "enter"}, False, False), ("ui.press", {"keys": "delete"}, False, True), ("ui.press", {"keys": "mod s"}, True, False), ("ui.click", {"target": "Send now"}, False, True),
                                     ("ui.click", {"target": "Sender"}, False, False), ("ui.click", {"target": "Save"}, False, False), ("setting.set", {"name": "bluetooth", "on": False}, False, True), ("setting.set", {"name": "bluetooth", "on": True}, False, False), ("app.close", {"name": "Word"}, False, False)):
        steps = [("ui.type", {"text": "hello"})] * before + [(tool, args)]
        r = talk(f"type hello press enter delete mod s click Send now Sender Save bluetooth close Word", says(ready(*steps)))[0][0]
        ok(r["kind"] == "plan" and bool(r["ask_steps"]) == want, f"asks: {tool} {args} after typing {before}")
    # 6. time
    r, m = talk("alarm tomorrow at 7", says(ready(("alarm.set", {"when": "tomorrow at 7"}))), "evening")
    ok(r[0]["question"] == convert.AMPM and r[1]["plan"]["steps"][0]["args"]["when"] == {"at": "2026-12-29T19:00:00+05:30"} and len(m.calls) == 1, "7: morning or evening")
    ok(r[1]["say"] == "The alarm is set for Tuesday 29 December, 19:00. It only rings while this " + ("Mac" if sys.platform == "darwin" else "PC") + " is on and awake and Veronica runs.", r[1].get("say"))
    r = talk("every monday at 9 am open Zoom", says(ready(("app.open", {"name": "Zoom"}), time="every monday at 9 am")))[0][0]
    ok(r["plan"]["schedule"] == {"repeat": "weekly", "days": ["mon"], "time": "09:00", "timezone": ZONE} and not errors(r["plan"]), "a plan for later")
    r = talk("timer for dedh ghanta", says(ready(("timer.set", {"seconds": "dedh ghanta"}))))[0][0]
    ok(r["plan"]["steps"][0]["args"] == {"seconds": 5400} and r["say"] == "The timer runs for 1 hour and 30 minutes.", "timer")
    # 7. keys, and what tools.json does not know
    ok(talk("save", says(ready(("ui.press", {"keys": "mod s"}))))[0][0]["plan"]["steps"][0]["args"]["keys"] == ("cmd s" if sys.platform == "darwin" else "ctrl s"), "mod is ctrl, on a Mac cmd")
    for js in (ready(("fs.zip", {"path": "x"})), ready(("volume.set", {"level": 200})), ready(("volume.set", {"level": 20, "x": 1})), ready(("setting.set", {"name": "vpn", "on": True})), {"status": "maybe"}, ready(("ui.press", {"keys": "page"}))):
        ok(talk("x 200 20 vpn page", says(js))[0][0] == {"kind": "nothing", "say": "I'm not capable of this right now."}, f"unknown: {js}")
    # 8. values that are not in the command
    for command, tool, args, fine in (("set volume to 30", "volume.set", {"level": 30}, True), ("set volume to thirty", "volume.set", {"level": 30}, True), ("mute", "volume.set", {"level": 0}, True), ("volume half", "volume.set", {"level": 50}, True), ("volume max", "volume.set", {"level": 100}, True),
                                      ("the volume should be at", "volume.set", {"level": 100}, False), ("volume to 30", "volume.set", {"level": 100}, False), ("volume up", "volume.change", {"by": 10}, True), ("volume up", "volume.change", {"by": -10}, False), ("volume down a little", "volume.change", {"by": -5}, True),
                                      ("volume up", "volume.change", {"by": 25}, False), ("volume up by 9", "volume.change", {"by": 10}, False), ("set a timer for 5 minutes", "timer.set", {"seconds": "5 minutes"}, True), ("open crome", "app.open", {"name": "chrome"}, True), ("open chrome", "app.open", {"name": "Firefox"}, False), ("find it on my pen drive", "fs.search", {"folder": "usb"}, True), ("find the pdf", "fs.search", {"folder": "Desktop", "kind": "pdf"}, False),
                                      ("make a folder Trip", "fs.create_folder", {"name": "Trip", "folder": "Documents"}, False), ("open this pc", "app.open", {"name": "File Explorer"}, True)):
        r = talk(command, says(ready((tool, args))))[0][0]
        ok((r["kind"] == "plan") == fine and (fine or r["why"] == "not said"), f"{command} -> {args}")
    for command, text, fine in (("type hello there", "hello there", True), ("Put me in quiet moed", "quiet moed", False), ("hello there", "hello there", False), ("likho kal chutti hai", "kal chutti hai", True)):
        r = talk(command, says(ready(("ui.type", {"text": text}))))[0][0]
        ok((r["kind"] == "plan") == fine and (fine or r["question"] == f'Should I type this text: "{text}"?'), f"typing: {command}")
    # 9. the sentence
    r = talk("turn on dnd", says(ready(("setting.set", {"name": "do_not_disturb", "on": True}))))[0][0]
    ok(r["say"] == "Do not disturb is now ON.", r.get("say"))
    p = talk("move the report to Desktop", says(ready(pick, ("fs.move", {"path": link, "folder": "Desktop"}))))[0][0]["plan"]
    ok(report(p) == '"report" is now in Desktop.' and report(p, {"s1": {"name": "report 7.pdf"}, "s2": {}}) == "Report 7.pdf is now in Desktop.", report(p, {"s1": {"name": "report 7.pdf"}, "s2": {}}))
    return count


def finish(answer, said, limit):
    """The plan after the user has said Yes to everything and gave a time"""
    times = {}
    for _ in range(12):
        r = make(answer, said, limit, NOW, ZONE, times, True)
        if r["kind"] != "question" or r["why"] != "time":
            return r
        old = times.setdefault(r["about"], [])
        old.append({convert.AMPM: "morning" if not old else "evening", convert.EXACTLY: "9 am" if not old else "9 pm", convert.LONG: "10 minutes"}.get(r["question"], "tomorrow at 8 pm"))
    return r


def measure(rows, limit, show):
    """rows: [(text, wanted json, answer)]"""
    c, left, extra, broken, why = collections.Counter(), [], [], [], collections.Counter()
    for text, wanted, a in rows:
        first, *rest = text.split(" [ask] ")
        said = " ".join([first] + [x.split(" [answer] ")[1] for x in rest])
        r, right, is_plan = make(a, said, limit, NOW, ZONE), a["json"] == wanted, a["json"]["status"] == "ready"
        c[r["kind"]] += 1
        if r["kind"] == "question":
            why[r["why"]] += 1
        if is_plan and not right:
            c["wrong plans"] += 1
            c["wrong plans without a question, before"] += not a["ask_first"]
            silent = r["kind"] == "plan" and not r["ask_steps"]
            c["wrong plans without a question, after"] += silent
            if silent:
                left.append((a["sure"], text, a["json"], wanted))
        if is_plan and right:
            c["right plans"] += 1
            checked = r["kind"] == "question" and r["why"] in ("typing", "not said")
            if checked:
                c["right plans stopped by check 8"] += 1
                new = a["sure"] >= limit and not a["ask_first"]        # the others got a question anyway
                c["right plans with an EXTRA question by check 8"] += new
                extra.append((new, text, r["question"]))
            f = finish(a, said, limit)
            if f["kind"] != "plan" or errors(f["plan"]):
                broken.append((text, a["json"], f if f["kind"] != "plan" else errors(f["plan"])))
    print(f"   {len(rows)} commands: {c['plan']} plans, {c['question']} questions {dict(why)}, {c['nothing']} nothing")
    print(f"   wrong plans: {c['wrong plans']}. Without any question: before {c['wrong plans without a question, before']}, after {c['wrong plans without a question, after']}")
    print(f"   right plans: {c['right plans']}. Stopped by check 8: {c['right plans stopped by check 8']}, of these with an extra question: {c['right plans with an EXTRA question by check 8']}")
    print(f"   right plans that do not become a valid engine plan: {len(broken)}")
    for x in broken[:15]:
        print("      BROKEN", x)
    for s, text, got, want in left[:show]:
        print(f"      LEFT {s} | {text}\n           got  {json.dumps(got, ensure_ascii=False)}\n           want {json.dumps(want, ensure_ascii=False)}")
    for new, text, q in extra[:show]:
        print(f"      {'EXTRA' if new else 'asked anyway'} | {text} | {q}")
    return c, left, extra, broken


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    from viper_nlu import UNCLEAR, CommandModel, _core
    bad = behaviour().end()
    model = CommandModel()
    rows = [json.loads(x) for x in (HERE / "checks/check_200.jsonl").read_text(encoding="utf-8").splitlines()]
    print("2. the 200 commands, asked now")
    broken = measure([(r["text"], r["json"], ask(model, r["text"])) for r in rows], model.limit, 40)[3]
    if "--saved" in sys.argv:
        out = []
        for x in Path(sys.argv[sys.argv.index("--saved") + 1]).read_text(encoding="utf-8").splitlines():
            r = json.loads(x)
            try:
                js = json.loads(r["written"])
                problem = _core.problems(r["text"], js)
                _core.in_words(js)
            except (ValueError, KeyError, TypeError, AttributeError, IndexError):
                problem = "no JSON"
            first, *rest = r["text"].split(" [memory] ")[0].split(" [ask] ")
            out.append((r["text"], r["json"], model._result(UNCLEAR if problem else js, r["sure"], problem, " ".join([first] + [p.split(" [answer] ")[1] for p in rest]))))
        print("3. the saved answers")
        c, left, extra, more = measure(out, model.limit, 0)
        broken += more
        (HERE / "checks/left_11904.jsonl").write_text("".join(json.dumps({"sure": s, "text": t, "got": g, "wanted": w}, ensure_ascii=False) + "\n" for s, t, g, w in left), encoding="utf-8")
        (HERE / "checks/extra_11904.jsonl").write_text("".join(json.dumps({"new": n, "text": t, "question": q}, ensure_ascii=False) + "\n" for n, t, q in extra), encoding="utf-8")
    return bool(bad or broken)


if __name__ == "__main__":
    sys.exit(main())
