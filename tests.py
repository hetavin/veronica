"""Run: python tests.py      The basic rules of the engine, with made-up functions for 5 tools. Nothing on your PC changes. It measures times: run it alone."""
import json, shutil, tempfile, time
from datetime import datetime, timedelta
from pathlib import Path
from check_tools import HERE
from engine import Engine, PlanError, ToolError, needed

ROOT = Path(tempfile.mkdtemp(prefix="test_engine_", dir=HERE))          # every test works in here, it is deleted at the end
FILE = ROOT / "a.txt"
FILE.write_text("x")
PATH = "{{steps.s1.output.path}}"
press_stop = [None]
done, now, volume = [], [datetime.fromisoformat("2026-12-23T10:00:00+05:30")], [30]


def pick(query=None, **_):
    if query == "nothing":
        raise ToolError("I can't find it.")
    return {"path": str(FILE), "name": FILE.name}


def set_volume(level):
    old, volume[0] = volume[0], level
    return {"undo": {"tool": "volume.set", "args": {"level": old}}}


def start_app(name):
    """"slow" and "stuck" need longer than the limit of 0.2 seconds. While "wait" runs, somebody presses Stop"""
    if name == "wait":
        press_stop[0]()
    time.sleep({"slow": 0.6, "stuck": 4}.get(name, 0))
    done.append(name)


FN = {"fs.pick": pick, "file.reveal": lambda path: done.append(path), "app.open": start_app, "fs.delete": lambda path: done.append("delete"), "volume.set": set_volume}
TOOLS = {name: {**needed(name), "fn": fn, "limit": 0.2} for name, fn in FN.items()}


def step(i, name, args=None, **more):
    return {"id": f"s{i}", "tool": name, "args": args or {}, **more}


def plan(*steps, **more):
    return {"plan_version": "2", "goal": "test", "steps": list(steps), **more}


def engine(answer=True, **more):
    asked = []
    e = Engine(tempfile.mkdtemp(dir=ROOT), ask=lambda q: (asked.append(q), answer(q) if callable(answer) else answer)[1], clock=lambda: now[0], tools=TOOLS, **more)
    e.asked = asked
    done.clear()
    return e


def how(report):
    return [s.get("reason") or s["status"] for s in report["steps"].values()]


OPEN = lambda i, name="a", **more: step(i, "app.open", {"name": name}, **more)
PICK = lambda i, query="a": step(i, "fs.pick", {"query": query})
DELETE = plan(PICK(1), step(2, "fs.delete", {"path": PATH}))


def test_wrong_plans_never_start():
    e = engine()
    for bad in ({}, plan(), plan(step(1, "shell.run")), plan(step(1, "app.open")), plan(OPEN(1, 5)), plan(step(1, "app.open", {"name": "a", "b": 1})), plan(OPEN(1), OPEN(1)), plan(step(1, "file.reveal", {"path": "{{steps.s2.output.path}}"}), PICK(2)),
                plan(PICK(1), step(2, "file.reveal", {"path": "{{steps.s1.output.nope}}"})), plan(PICK(1), step(2, "file.reveal", {"path": "{{steps.s1.out}}"})), plan(OPEN(1, approved=True)), plan(OPEN(1), schedule={"at": "2026-12-24T10:00:00"})):
        try:
            e.run(bad)
        except PlanError:
            assert not done
        else:
            raise AssertionError(f"this plan started: {bad}")


def test_values_order_and_backup():
    e = engine()
    r = e.run(plan(PICK(1), step(2, "file.reveal", {"path": PATH})))
    assert r["ok"] and done == [str(FILE)]
    r = e.run(plan(PICK(1, "nothing"), OPEN(2, "backup", run_if_failed=["s1"]), OPEN(3, "after", depends_on=["s2"])))
    assert r["ok"] and how(r) == ["failed", "succeeded", "succeeded"]
    r = e.run(plan(PICK(1, "nothing"), step(2, "file.reveal", {"path": PATH}), OPEN(3)))
    assert not r["ok"] and how(r) == ["failed", "upstream", "cancelled"]


def test_approval():
    e = engine(False)
    r = e.run(plan(*DELETE["steps"], OPEN(3, "backup", run_if_failed=["s2"])))
    assert how(r) == ["succeeded", "denied", "not_needed"] and not done and e.asked[0]["args"] == {"path": str(FILE)}
    for strange in ("yes", 1, None):                        # only a real True is a yes
        assert how(engine(strange).run(DELETE)) == ["succeeded", "denied"] and not done
    start = time.time()
    r = engine(lambda q: time.sleep(5) or True, wait=0.2).run(DELETE)
    assert how(r) == ["succeeded", "denied"] and time.time() - start < 1 and not done


def test_slow_tool_and_stop():
    e = engine()
    r = e.run(plan(OPEN(1, "slow"), OPEN(2, "again", run_if_failed=["s1"])))
    assert how(r) == ["maybe_done", "maybe_done"]                                    # nothing is done twice
    press_stop[0] = e.stop
    r = e.run(plan(OPEN(1, "wait"), OPEN(2, "no")))
    assert how(r) == ["succeeded", "cancelled"] and "no" not in done, (how(r), done)
    assert e.run(plan(OPEN(1, "next")))["ok"]                                        # the next plan works again
    end = time.time() + 5
    while "slow" not in done and time.time() < end:                                  # the slow tool still finishes: wait for it, or it writes into the next test
        time.sleep(0.02)
    assert done.count("slow") == 1


def test_time_limit():
    e = engine()
    start = time.time()
    assert how(e.run(plan(OPEN(1, "stuck")))) == ["maybe_done"]
    assert time.time() - start < 3, time.time() - start                              # limit 0.2 seconds, the tool needs 4: the engine did not wait for it


def test_undo():
    e = engine()
    r = e.run(plan(step(1, "volume.set", {"level": 80}), step(2, "volume.set", {"level": 50})))
    assert volume == [50] and e.undo(r["run_id"])["ok"] and volume == [30]
    e.run(plan(PICK(1)))
    assert e.last() is None                                                          # looking for a file changes nothing, so there is nothing to undo


def test_crash():
    for answer, did in ((False, []), (True, ["money"])):
        e = engine(answer)
        rec = {"id": "r1", "status": "running", "steps": {"s1": {"status": "succeeded", "output": {"path": "p"}}, "s2": {"status": "running"}}, "plan": plan(PICK(1), OPEN(2, "money"))}
        (e.dir / "runs" / "r1.json").write_text(json.dumps(rec))                     # the PC lost power while it was working
        assert [r["id"] for r in e.unfinished()] == ["r1"]
        e.resume("r1")
        assert done == did and e.asked[0]["again"] is True and not e.unfinished()


def test_later():
    e = engine()
    r = e.run(plan(*DELETE["steps"], schedule={"at": "2026-12-23T20:00:00+05:30"}))
    assert r["scheduled"] and len(e.asked) == 1 and not done                         # it asks now, while the user is here
    for clock, count in (("19:59:59", 0), ("20:00:00", 1), ("20:00:05", 1)):
        now[0] = datetime.fromisoformat(f"2026-12-23T{clock}+05:30")
        e.later.tick()
        assert len(done) == count and len(e.asked) == 1
    r = e.run(plan(OPEN(1, "weekly"), schedule={"repeat": "weekly", "days": ["mon"], "time": "09:00", "timezone": "Asia/Kolkata"}))
    assert r["next_run"] == "2026-12-28T09:00:00+05:30"
    now[0] = datetime.fromisoformat("2026-12-28T11:00:00+05:30")                     # the PC was asleep at 9
    assert e.later.tick()[0]["missed"] and "weekly" not in done
    assert e.later.run_now(r["schedule_id"])["ok"] and "weekly" in done
    e.later.cancel(r["schedule_id"])
    now[0] += timedelta(days=30)
    assert e.later.tick() == []
    r = e.run(plan(*DELETE["steps"], schedule={"repeat": "daily", "time": "08:00", "timezone": "Asia/Kolkata"}))
    before = len(e.asked)
    now[0] = datetime.fromisoformat(r["next_run"])
    e.later.tick()
    assert len(e.asked) == before + 1                                                # deleting again and again asks every time


if __name__ == "__main__":
    try:
        mine = [(name, test) for name, test in list(globals().items()) if name.startswith("test_")]
        for name, test in mine:
            test()
            print("OK ", name)
        print(f"engine: {len(mine)} checks, {len(mine)} passed")
    finally:
        shutil.rmtree(ROOT, ignore_errors=True)
