"""The whole chain: command -> Viper-Nlu -> translate.py -> check 1 -> each step: real values, check 2, question, tool, look -> report.

    r = Runner(CommandModel(), folder, ask)         ask({"question": ...}) -> True only for a real Yes
    a = r.command("open chrome")                    a["kind"]: "question"  a["question"], a["buttons"]. Then r.reply("...")
                                                               "done"      everything is over. a["ok"], a["lines"] one sentence per step, a["say"] all in one
                                                               "later"     the plan is kept for later
                                                               "refused"   a safety check said no
                                                               "nothing"   no plan, a["say"] says why
    r.stop()      r.undo()      r.start()           start(): plans that a power cut stopped. tick(): later plans
With tools=Pretend(folder).tools nothing real happens."""
import json, re, sys, time
from datetime import datetime
import convert, log, private, safety
from engine import SAY, Engine, PlanError, load, save
from translate import Translator, nothing, sentence, spoken_time

MAC = sys.platform == "darwin"
if MAC:
    import mac_words


def do(plan, s, results=None):
    """What the step should do, as words in the middle of a sentence"""
    return sentence(s, {x["id"]: x for x in plan["steps"]}, results, "do")


def what(plan, ring=None, done=(), results=None):
    """A later plan in some words"""
    text = plan["steps"][0]["args"].get("text") if ring else ""
    return {"alarm": "alarm", "timer": "timer", "reminder": f'reminder "{text}"'}[ring] if ring else ", ".join(do(plan, s, results) for s in plan["steps"] if s["id"] not in done)


def lines(report):
    """One simple sentence for each step, from the fixed texts of tools.json"""
    plan, out, stopped = report["plan"], [], False
    results = {k: v["output"] for k, v in report["steps"].items() if v["status"] == "succeeded"}
    for s in plan["steps"]:
        x = report["steps"].get(s["id"])
        if not x:
            continue
        if "back" in report.get("undo", {}).get(s["id"], {}) and x["status"] == "succeeded":
            out.append(SAY["undone"].replace("{do}", do(plan, s, results)))
        elif x["status"] == "succeeded" and x["output"].get("unchecked"):          # typed into an app that does not tell its text
            out.append(SAY["unchecked"])
        elif x["status"] == "succeeded":
            out.append((SAY["pretend"] if x["output"].get("pretend") else "") + sentence(s, {y["id"]: y for y in plan["steps"]}, results, *(["already"] if x["output"].get("same") else [])))
        elif x.get("say"):                                  # the sentence of the tool or of the safety checks
            out.append(x["say"])
        else:
            key = "stopped" if x.get("by") == "user" else "upstream" if x["status"] == "cancelled" else "not_seen" if x.get("not_seen") else "broke" if x.get("broke") else "slow" if x.get("slow") else "no_answer" if x.get("no_answer") else x.get("reason", "error")
            text = SAY.get(key, SAY["error"])
            if key == "stopped" and stopped:
                text = "I did not {do}."                    # "I stopped here" only once
            stopped = stopped or key == "stopped"
            out.append(text.replace("{do}", do(plan, s, results)))
    return out


class Runner:
    def __init__(self, model, folder, ask, show=lambda event: None, wait=120, clock=lambda: datetime.now().astimezone(), zone=None, tools=None, front=safety.front_window):
        self.engine = Engine(folder, self._ask, show, wait, clock, tools, front)
        self.user, self.clock = ask, clock
        self.saved, self.half = self.engine.dir / "commands.jsonl", self.engine.dir / "command_now.json"
        self.record, self.cleaned = None, None
        self.translator = Translator(self, clock, zone or convert.local_zone())
        self.model, self.limit, self.open = model, model.limit, False
        self.model_time = 0.0
        self.apps = lambda: []                               # only on a Mac: the names of its apps, see mac_words.py

    def predict(self, *args, **more):
        """The model, with a clock"""
        start = time.perf_counter()
        try:
            answer = None
            if MAC:
                answer = mac_words.propose(args[0], self.apps()) if not more.get("question") else None
                args = (mac_words.plain(args[0]), *args[1:])
            answer = answer or self.model.predict(*args, **more)
            if self.record:
                self.record["model"].append(answer)
            return answer
        finally:
            self.model_time += time.perf_counter() - start

    # ---- the saved commands, for later training. Only on this PC ----
    def _new(self, **what):
        return {"time": self.clock().isoformat(timespec="seconds"), "version": log.VERSION, **what, "model": [], "questions": []}

    def _ask(self, q):
        """Every question at a step goes through here"""
        entry, names = {"question": q["question"], "answer": "no answer"}, q.get("choices")
        if names:
            entry["choices"] = names
        if self.record:
            self.record["questions"].append(entry)
        answer = self.user(q)
        if not self.engine.halt.is_set():
            entry["answer"] = "yes" if answer is True else "no" if answer is False else names[answer] if names and type(answer) is int and 0 <= answer < len(names) else "no answer"
        return answer

    def _write(self, record, result):
        short = {k: result[k] for k in ("kind", "ok", "say", "run_id", "schedule_id") if k in result}
        if result.get("steps"):
            short["steps"] = {k: v.get("reason") or v["status"] for k, v in result["steps"].items()}
        try:
            with open(self.saved, "a", encoding="utf-8") as f:
                f.write(json.dumps(private.locked(private.hide_record({**record, "result": short}, result.get("plan")))) + "\n")
        except Exception as e:                              # a full disk must not stop the answer. A strange answer of the model where the typed words can't be found: better not saved
            log.error("saving a command", e)

    def _end(self, result):
        """The command is over"""
        record, self.record = self.record, None              # first: whatever happens now, the next command starts new
        if record:
            self._write(record, result)
            self.half.unlink(missing_ok=True)
        return result

    def give_up(self, said=False):
        """The user does not answer the question of command(), or says no. Both are a no"""
        self.open = False
        return self._end(nothing(safety.SAY["denied" if said else "no_answer"]))

    def saved_commands(self):
        try:
            with open(self.saved, "rb") as f:
                return sum(1 for _ in f)
        except OSError:
            return 0

    def forget_history(self):
        """Deletes all finished runs and the saved commands, after a Yes"""
        n = dict(zip(("runs", "plans"), self.engine.finished()), commands=self.saved_commands())
        if not any(n.values()):
            return nothing(SAY["nothing_to_forget"])
        fill = lambda text: re.sub(r"\{(\w+)\}", lambda m: str(n[m[1]]), text)
        if not self.engine.question(fill(SAY["forget"])):
            return nothing(safety.SAY["denied"])
        n["runs"], n["plans"] = self.engine.clean(0)
        self.saved.unlink(missing_ok=True)
        return {"kind": "done", "ok": True, "say": fill(SAY["forgotten"])}

    # ---- one command ----
    def command(self, text):
        if not text.strip():
            return nothing(SAY["nothing"])
        if self.record:                                     # the question before was never answered
            self.give_up()
        self.record = self._new(command=text)
        return self._next(lambda: self.translator.start(text))

    def reply(self, text):
        """The answer to a question of command(). The questions at the steps go to ask()"""
        if not self.open:
            return nothing(SAY["nothing"])
        if self.record and text.strip():
            self.record["questions"].append({"question": self.translator.last["question"], "answer": text})
        return self._next(lambda: self.translator.reply(text))

    def _next(self, get):
        self.open = False
        try:
            a = self._go(get())
        except Exception as e:
            self._end({"kind": "error", "say": type(e).__name__})
            raise                                           # the window says one sentence and writes one line in the log
        self.open = a["kind"] == "question"
        return a if self.open else self._end(a)

    def _go(self, r):
        if self.engine.stop_stays and self.engine.halt.is_set():                    # Stop while the model was still thinking
            return nothing(SAY["stop"])
        if r["kind"] != "plan":
            return r
        try:
            save(self.half, private.locked(private.hide_record(self.record, r["plan"])))         # after a crash the command is still there
        except OSError as e:
            log.error("saving a command", e)
        said = " ".join([self.translator.command] + [a for _, a in self.translator.asked])
        more = safety.command_question(r["plan"], said, self.engine.settings.get)     # the two measured tests: OFF
        if more and not self.engine.question(more):
            return nothing(safety.SAY["denied"])
        try:
            report = self.engine.run(r["plan"], r["ask_steps"])
        except PlanError as e:
            return {"kind": "refused", "ok": False, "say": e.say, "lines": [e.say]}
        except OSError as e:                                # for example a full disk: without a saved state nothing goes on
            log.error("saving a run", e)
            return {"kind": "refused", "ok": False, "say": SAY["save"], "lines": [SAY["save"]]}
        if "scheduled" in report:
            if not report["scheduled"]:
                return {"kind": "refused" if report["reason"] == "refused" else "nothing", "ok": False, "say": report["say"], "lines": [report["say"]]}
            return {"kind": "later", "ok": True, "say": r["say"] + (" " + SAY["each_time"] if report["each_time"] else ""), **report}
        return self._told(report)

    def _told(self, report):
        out = lines(report) if report["steps"] else [report.get("say", SAY["nothing_to_undo"])]
        return {**report, "kind": "refused" if any(x["status"] == "refused" for x in report["steps"].values()) or not report["steps"] else "done", "lines": out, "say": " ".join(out)}

    def stop(self):
        self.engine.stop()

    # ---- Undo ----
    def undo(self):
        """Takes back the newest run that is not taken back yet, last change first"""
        last = self.engine.last()
        if not last:
            return nothing(SAY["nothing_to_undo"])
        if self.record:
            self.give_up()
        self.record = self._new(undo=last["id"])
        report = self.engine.undo(last["id"])
        plan, results = last["plan"], {k: v.get("output", {}) for k, v in last["steps"].items() if v["status"] == "succeeded"}
        left = [SAY["no_change"] if results.get(s["id"], {}).get("same") else SAY["no_undo"].replace("{do}", do(plan, s, results)) for s in plan["steps"] if s["id"] in report["left"]]
        out = lines(report) + left
        return self._end({**report, "kind": "done", "lines": out, "say": " ".join(out)})

    # ---- after a power cut, and later plans ----
    def start(self):
        """Call it once when the program starts, and then tick() every few seconds"""
        half = private.read(self.half)
        if half:
            self._write(half, {"kind": "crash"})
            self.half.unlink(missing_ok=True)
        self.engine.later.lock_old()
        out = [{"kind": "error", "say": SAY["unreadable"]} for _ in self.engine.later.unreadable()]
        for rec in self.engine.unfinished():
            self.engine.begin()                             # Stop ends only one question
            self.record = self._new(after_crash=rec["id"])
            left = ", ".join(do(rec["plan"], s) for s in rec["plan"]["steps"] if rec["steps"].get(s["id"], {}).get("status") in (None, "running"))
            if self.engine.question(SAY["unfinished"].replace("{what}", left)):
                out.append(self._end(self._told(self.engine.resume(rec["id"]))))
            else:
                self.engine.forget(rec["id"])
                self._end(nothing(safety.SAY["denied"]))
        out += self._plans(self.engine.later.lost)
        self._clean_up()                                    # after lost(): it needs the files of the runs
        return out

    def _clean_up(self):
        """Once a day: finished runs that are too old (the setting keep_days)"""
        if self.cleaned != self.clock().date():
            self.cleaned = self.clock().date()
            self.engine.clean()

    def _plans(self, get):
        """Later plans that were due or missed. Each has its own line in the saved commands"""
        kept, self.record, out = self.record, self._new(), []                        # the user may just be asked something about another command
        try:
            for r in get():
                if r["missed"]:
                    self.engine.begin()                     # Stop ends only one question
                out.append(self._missed(r) if r["missed"] else self._told(r))
                self._write({**self.record, "later": r["schedule_id"]}, out[-1])
                self.record = self._new()
            return out
        finally:
            self.record = kept

    def plans(self):
        """The later plans for a list: [{"id", "when", "what", "missed"}]"""
        out = []
        for x in self.engine.later.all():
            try:
                missed = x["last"] == "missed"
                if x["status"] == "active" or missed and x["status"] == "missed":
                    when, names = spoken_time(x["schedule"]).removeprefix("for "), {**{k: v.get("output", {}) for k, v in x["done"].items()}, **x.get("pins", {})}
                    out.append({"id": x["id"], "when": when, "what": what(x["plan"], x.get("ring"), x["done"], names), "missed": missed})
            except (KeyError, TypeError, ValueError, AttributeError) as e:           # a damaged file must not hide the others
                log.error("a saved plan", e)
        return out

    def run_now(self, sid):
        """The button "Run it now" of a missed plan. A risky step asks again"""
        return self._plans(lambda: [self.engine.later.run_now(sid)])[0]

    def cancel(self, sid):
        self.engine.later.cancel(sid)
        return {"kind": "done", "ok": True, "say": SAY["cancelled"]}

    def _missed(self, m):
        when = "just when I was stopped"
        if m["due"]:
            due = datetime.fromisoformat(m["due"])
            when = f"at {due.hour}:{due:%M}" + ("" if due.date() == self.clock().date() else f" on {due:%A %d %B}")
        text = SAY["missed"].replace("{time}", when).replace("{what}", what(m["plan"], m.get("ring")))
        if not self.engine.question(text):
            return {**m, "kind": "nothing", "say": safety.SAY["denied"]}
        return self._told(self.engine.later.run_now(m["schedule_id"]))

    def tick(self):
        """Runs what is due. Too late: asks first"""
        self._clean_up()
        return self._plans(self.engine.later.tick)
