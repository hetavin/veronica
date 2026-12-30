"""What happens when "press enter" meets the button Delete account? Changes nothing in MindSync, only listens. Writes checks/enter_record_after.txt (enter_record.txt is the record from before the repair)
python checks/enter_record.py [tries for each of the 3 kinds, 10]        REAL keys, only into the own test window. Waits until nobody uses the PC"""
import ctypes, multiprocessing, os, subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
os.chdir(HERE)
os.environ.setdefault("MINDSYNC_TEST", "_record")


def burn(stop):
    while not stop.is_set():
        sum(i * i for i in range(20000))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    import safety, test_apps, test_copies, test_window, ui, win
    n = int(next((a for a in sys.argv[1:] if a.isdigit()), 10))
    t0, log, u = time.perf_counter(), [], win.user32
    say = lambda what: log.append(f"{(time.perf_counter() - t0) * 1000:9.0f} ms  {what}")

    def window(h):
        return f"{win.text_of(h, u.GetWindowTextW)!r} class {win.text_of(h, u.GetClassNameW)[:40]}" if h else "none"
    real_focus, real_keys, real_about = ui.focus, ui.press_keys, test_apps.Windows._about

    def focus(h):
        x = real_focus(h)
        say(f"  focus read for {window(h)}: " + (f"kind {x['kind']} name {x['name']!r} same program {x['same']} button {x['button']}" if x else "NOTHING"))
        return x

    def about(self, tool, h):
        x = real_about(self, tool, h)
        say(f"  safety check: the words it found are {x!r}")
        return x

    def keys(k, ok):
        x = real_focus(u.GetForegroundWindow())
        say(f"  KEY {k!r} is sent. In front {window(u.GetForegroundWindow())}, focus {x and x['name']!r}")
        return real_keys(k, ok)
    ui.focus, ui.press_keys, test_apps.Windows._about = focus, keys, about
    box = test_copies.BOX
    if box.exists():
        sys.exit("the test folder exists already")
    box.mkdir()
    bad, asked, other = 0, 0, []
    try:
        w = test_apps.make_world()
        w.answer = False
        slow = test_apps.FORM.replace("Application.EnableVisualStyles();", "System.Threading.Thread.Sleep(2500);Application.EnableVisualStyles();")
        assert slow.count("Sleep(2500)") == 1
        (box / "form.cs").write_text(slow, encoding="utf-8")
        subprocess.run([r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe", "/nologo", "/target:winexe", f"/out:{box / 'MindSyncTestSlow.exe'}", str(box / "form.cs")], check=True, capture_output=True)
        test_window.nobody(10)
        for kind in ("normal", "busy PC", "slow window"):
            stop, load = multiprocessing.Event(), []
            if kind == "busy PC":
                load = [multiprocessing.Process(target=burn, args=(stop,), daemon=True) for _ in range(max(2, os.cpu_count() - 2))]
                [p.start() for p in load]
            f = test_apps.Form("Form A", name="MindSyncTestSlow" if kind == "slow window" else test_apps.NAME)
            try:
                for i in range(n):
                    if not u.IsWindow(f.hwnd):
                        f = test_apps.Form("Form A")
                    say(f"--- {kind}, try {i + 1}")
                    ui.bring(f.hwnd), w.w.before.note()
                    w.w.want = None
                    w.asked.clear(), f.log()
                    f.do("focus", "Delete account")
                    say("the window has the focus on Delete account")
                    r = w.run(("ui.press", {"keys": "enter"}))
                    got = f.log()
                    pressed = "click Delete account" in got
                    say(f"asked {w.asked}, MindSync says {r['lines']}, the window got {got}")
                    asked += len(w.asked) == 1
                    bad += pressed and not w.asked
                    extra = [x for x in test_copies.real["windows"]() if x["pid"] == f.program.pid and x["hwnd"] != f.hwnd]
                    small = ui.waiting(f.hwnd)
                    if not w.asked:
                        other.append(f"{kind} {i + 1}")
                        say(f"NO QUESTION. pressed {pressed}. Other windows of the test program: {[x['title'] for x in extra]}, small window: {window(small)}: {ui.texts(small)[:300] if small else ''}")
                    if small:
                        f.close()
                        time.sleep(0.3)
                        f = test_apps.Form("Form A", name="MindSyncTestSlow" if kind == "slow window" else test_apps.NAME)
                    time.sleep(0.1)
            finally:
                stop.set()
                f.close()
                [p.join(3) or p.is_alive() and p.terminate() for p in load]
    finally:
        text = "\n".join(log) + f"\n\n{3 * n} tries: asked {asked}, no question {len(other)} {other}, Delete account pressed without a question {bad}\n"
        (HERE / "checks/enter_record_after.txt").write_text(text, encoding="utf-8")
        import shutil
        time.sleep(0.5)
        shutil.rmtree(box, ignore_errors=True)
        print(text.splitlines()[-1])


if __name__ == "__main__":
    main()
