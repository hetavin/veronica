"""Windows that run as administrator, for real, with Task Manager. python test_admin.py
Start Task Manager first. MindSync must say at once that it can't control it, and nothing may happen to it. Close it yourself afterwards"""
import shutil, sys, tempfile, time
from pathlib import Path
import ui, win
from home import HERE
from runner import Runner
from test_count import Count
from windows_tools import Windows

SAY = "Task Manager runs as administrator, so I can't control it. Please do it yourself."


def main():
    from viper_nlu import CommandModel
    sys.stdout.reconfigure(encoding="utf-8")
    count = Count("admin")
    task = [x for x in win.windows() if x["class"] == "TaskManagerWindow"]
    if not task or not ui.admin(task[0]["pid"]):
        sys.exit("Please start Task Manager first. Nothing was tested.")
    hwnd, box = task[0]["hwnd"], Path(tempfile.mkdtemp(prefix="test_", dir=HERE))
    try:
        w = Windows(box / "engine", [box])
        w.front = lambda: {"process": "taskmgr", "class": "TaskManagerWindow", "title": "Task Manager"}
        w._aim = lambda: hwnd                                # as if it was in front, without using the keyboard of the user
        r = Runner(CommandModel(), box / "engine", lambda q: False, tools=w.tools, front=w.front)
        w._list(True)
        place = win.placement(hwnd)
        for text in ("close task manager", "switch to task manager", "put task manager on the left", "click End task", "type hello", "press ctrl s", "scroll down"):
            start = time.perf_counter()
            a = r.command(text)
            seconds = time.perf_counter() - start
            count.ok(a["kind"] != "question" and a["lines"] == [SAY] and seconds < 1, f"{text}: {seconds:.2f} s, {a.get('lines') or a['say']}")
            print(f"   {text}: {seconds * 1000:.0f} ms, {a.get('lines') or a}")
        count.ok(win.user32.IsWindow(hwnd) and win.placement(hwnd) == place, "Task Manager is as before")
        return count.end()
    finally:
        shutil.rmtree(box, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(bool(main()))
