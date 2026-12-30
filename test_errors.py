"""Settings, the local log, the version, and a window that never dies. Pretend tools, a hidden window, a test folder that is deleted at the end.     python test_errors.py"""
import json, shutil, sys, tempfile, threading, time
from pathlib import Path
import log, test_look as look, settings, test_copies
from check_tools import HERE
from test_count import Count
from test_translate import ready, says
from test_window import pretend_app, saved, with_app

count = Count("errors")
ok = count.ok
SECRET = "my secret 4711"
written = lambda folder: (folder / "log.txt").read_text(encoding="utf-8").splitlines() if (folder / "log.txt").exists() else []


def the_settings(box):
    folder = box / "set"
    log.start(folder)
    s = settings.Settings(folder)
    start = {n: x[0] for n, x in settings.ALL.items()}
    ok(s.all() == start and not s.file.exists(), "no file: the start values")
    s.make()
    data = json.loads(s.file.read_text(encoding="utf-8"))
    ok(set(data) == {"about", *settings.ALL} and all(data[n]["value"] == v and len(data[n]["about"]) > 20 for n, v in start.items()), "one file, each setting with its explanation")
    good = {"close_office": False, "reminder_text": False, "file_index": False, "leave_out": ["D:\\x"], "alarm_minutes": 2, "timer_minutes": 3, "late_minutes": 20, "keep_days": 5, "ask_opposite": True, "ask_dont": True, "glass_strength": "frosted"}
    for n, v in good.items():
        s.set(n, v)
    ok(settings.Settings(folder).all() == good, "every setting can be changed and stays")
    s.make()
    ok(s.all() == good, "a new start does not write over them")
    for n, bad in (("alarm_minutes", 0), ("alarm_minutes", 61), ("late_minutes", "20"), ("keep_days", True), ("close_office", 1), ("leave_out", [5]), ("leave_out", "D:\\"), ("ask_dont", None), ("keep_days", 2.5), ("glass_strength", "wet"), ("glass_strength", 1)):
        data = json.loads(s.file.read_text(encoding="utf-8"))
        data[n]["value"] = bad
        s.file.write_text(json.dumps(data), encoding="utf-8")
        ok(s.get(n) == start[n] and all(s.get(x) == good[x] for x in good if x != n), f"{n} = {bad!r} counts as the start value, the others stay")
        try:
            s.set(n, bad)
            ok(False, f"{n} = {bad!r} can be set")
        except ValueError:
            s.set(n, good[n])
    for text in ("", "{", "[]", "null", '{"keep_days": 5}', '"x"'):
        s.file.write_text(text, encoding="utf-8")
        ok(s.all() == start, f"a broken file: {text!r}")
    x = s.all()
    x["leave_out"].append("D:\\")
    ok(settings.ALL["leave_out"][0] == [], "the start value itself can't be changed by mistake")
    ok(written(folder) and SECRET not in str(written(folder)), "a broken settings file is in the log")


def the_log(box):
    folder = box / "log"
    log.start(folder)

    def breaks(e):
        try:
            raise e
        except Exception as x:
            log.error("a test", x)
    breaks(ValueError(SECRET))
    breaks(FileNotFoundError(2, SECRET, SECRET + ".txt"))
    lines = written(folder)
    ok(len(lines) == 2 and SECRET not in str(lines), f"one line for each error, without its text: {lines}")
    ok(f" {log.VERSION} a test: ValueError, test_errors.py " in lines[0] and "FileNotFoundError 2" in lines[1], f"where and which kind: {lines}")
    for _ in range(50):
        log.line("the same")
    ok(len(written(folder)) == 3, "the same line only once in 10 minutes")
    (folder / "log.txt").write_text("old line\n" * 70000, encoding="utf-8")
    log.line("the newest")
    size = (folder / "log.txt").stat().st_size
    ok(size < 300_000 and written(folder)[-1].endswith("the newest") and written(folder)[0] == "old line", f"it does not grow for ever: {size}")
    keep = threading.excepthook, sys.excepthook
    log.catch_all()
    t = threading.Thread(target=lambda: 1 / 0)
    t.start()
    t.join()
    threading.excepthook, sys.excepthook = keep
    ok("a thread: ZeroDivisionError" in written(folder)[-1], f"an error in any thread: {written(folder)[-1]}")
    log.start(box / "log" / "log.txt")                       # a file is there, so no folder can be made
    log.line("x")
    ok((folder / "log.txt").is_file() and written(folder)[-1].count("ZeroDivisionError"), "a log that can't be written stops nothing")


def the_window(box):
    """Errors everywhere: one simple sentence, one line in the log, and the next command works"""
    volume, note = lambda: says(ready(("volume.set", {"level": 3}))), lambda: says(ready(("app.open", {"name": SECRET})))

    def change(p):
        p.tools["app.open"] = {**p.tools["app.open"], "fn": lambda **a: open("Z:\\" + SECRET + "\0")}
    app = pretend_app(box, [note(), volume(), {"json": 5}, volume(), volume(), volume(), volume()], change=change)

    def test(h):
        def run(text):
            h.do(lambda: (app.set_box(text), app.enter()))
            h.free()
            return h.shown()[-1]
        works = lambda what: ok(run("volume 3") == "The volume is now 3.", f"after {what} the next command works: {h.shown()[-1]}")
        ok(h.do(lambda: app.root.windowTitle()) == f"Veronica test {log.VERSION}", "the version is in the title")
        say = run("open " + SECRET)
        ok("Error" not in say and say.count(".") <= 2 and len(say) < 160, f"a tool breaks: {say}")
        works("a broken tool")
        say = run("x")
        ok(say == "Something went wrong, so I stopped.", f"the model gives nonsense: {say}")
        works("a broken answer of the model")
        h.do(lambda: app.after(0, lambda: 1 / 0))       # like an error in a button
        time.sleep(0.2)
        ok(h.do(lambda: app.status_text) == "Something went wrong in the window. Please try it again.", "an error in a button")
        works("an error in a button")
        app.news.put(("event", {"status": "running", "plan": {}}))         # like an error while showing something
        app.news.put(("no such news", None))
        time.sleep(0.2)
        works("an error in the window")
        plans, app.runner.plans = app.runner.plans, lambda: 1 / 0
        works("an error in the list of plans")
        app.runner.plans = plans
        lines = written(app.home)
        ok(all(any(x in y for y in lines) for x in ("app.open: ", "a command: ", "a button: ZeroDivisionError", "the window: ", "the list of plans: ZeroDivisionError")), f"each has its line: {lines}")
        ok(SECRET not in str(lines) and str(HERE) not in str(lines), f"no typed word and no path in the log: {lines}")
        ok([x["version"] for x in saved(app)] == [log.VERSION] * 6, f"the version is in every saved command, the broken one is not saved: {len(saved(app))}")
        runs = [json.loads(f.read_text(encoding="utf-8")) for f in (app.home / "engine/runs").glob("*.json")]
        ok(runs and all(r["version"] == log.VERSION for r in runs), f"and in every run: {len(runs)}")
        h.do(app.show_settings)
        text = h.do(lambda: look.words(app.settings_window))
        ok(all(x in text for x in (f"Veronica {log.VERSION}", "settings.json", "Restart, shut down and sleep have a countdown")), "the Settings window has the version and the file")
        names = [n for n in settings.ALL if n not in ("file_index", "leave_out", "glass_strength")]
        ok(all(settings.ALL[n][1][:12] in text for n in names if n != "reminder_text") and "Show reminder text" in text and "Glass strength" in text.replace("glass_strength", "Glass strength"), f"and every setting: {text}")
        h.do(app._settings_end)
    with_app(app, test, show=False)


def broken_start(box):
    """The model can't be loaded: the window stays, says one sentence, and can be closed"""
    home = Path(tempfile.mkdtemp(dir=box))

    def make(app):
        raise ImportError(SECRET)
    app, said = look.App(home, True, 5, make, "Veronica test"), []

    def test():
        end = time.time() + 10
        while not app.broken and time.time() < end:
            time.sleep(0.05)
        for do in (lambda: said.append(app.status_text), lambda: (app.set_box("open word"), app.enter()), lambda: said.append(app.status_text), lambda: said.append(app.alive), app.end):
            app.news.put(("call", do))
    threading.Thread(target=test, daemon=True).start()
    app.hide()
    app.run()
    say = "Something is missing or broken, so Veronica can't work. Please quit and start it again."
    ok(said == [say, say, True], f"a broken start: {said}")
    ok("the start: ImportError" in str(written(home)) and SECRET not in str(written(home)), f"and one line: {written(home)}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    test_copies.guard()
    box = Path(tempfile.mkdtemp(prefix="test_", dir=HERE))
    try:
        for test in (the_settings, the_log, the_window, broken_start):
            test(box)
        return count.end()
    finally:
        shutil.rmtree(box, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(bool(main()))
