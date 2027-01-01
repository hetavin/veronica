"""Runs every test that does not need you, one after another. One line for each. Nothing real of yours is opened, changed or deleted.
python check_all.py             about 4 minutes. You can go on working. The brightness changes for a moment
python check_all.py --keys      also the eight tests with real keys or clicks and mouse clicks. They start when nobody has used the PC for 20 seconds: please keep your hands off then
python check_all.py --times 3   everything 3 times
python check_all.py --hands     only the eight tests with real keys or clicks, and the two with folder links. test_all.bat starts it, the result is also in build/test_all.txt
python check_all.py --only "tests.py,test_full.py --stops"      only these. The computers of GitHub use it, each one runs a part: .github/workflows/windows.yml
The rest needs you or your ok: test_window.py --real, test_apps.py --commands, test_rings.py --real, test_screen.py --music, --off and --commands, test_settings.py --real, --excel and --sleep, test_full.py --real, --wifi, --notepad, --pen and --login-on"""
import shutil, os, re, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUIET = ["tests.py", "test_bugs.py", "check_tools.py", "test_rules.py", "test_errors.py", "test_runner.py", "test_safety.py", "test_translate.py", "test_links.py", "test_convert.py", "test_past.py", "test_index.py", "test_home.py", "test_files.py", "test_screen.py", "test_settings.py", "test_settings.py --hidden",
         "test_rings.py", "test_glass.py", "test_box.py", "test_pages.py", "test_window.py files", "test_windows.py --pretend", "test_full.py", "test_full.py --stops", "test_full.py --danger"]
KEYS = ["test_typing.py --runs 2 --wait 600", "test_box.py --keys --wait 600", "test_window.py --wait 600", "test_cursor.py --wait 600", "test_apps.py --wait 600", "test_apps.py --notepad --wait 600", "test_apps.py --slow --wait 600", "test_links_web.py --pages --wait 600"]
LAST = re.compile(r"(\d+) checks, (\d+) passed")


LINKS = ["test_rules.py", "test_safety.py"]                 # started from VS Code they can't test folder links


def running():
    """Is the installed Veronica open? It has the keys Ctrl + Alt + Space, the tests need them"""
    return b"Veronica.exe" in subprocess.run(["tasklist", "/FI", "IMAGENAME eq Veronica.exe", "/NH"], stdout=subprocess.PIPE, creationflags=0x08000000).stdout


class Both:
    """The console and a file"""

    def __init__(self, file):
        self.parts = [sys.stdout, file]

    def write(self, text):
        for x in self.parts:
            x.write(text)

    def flush(self):
        for x in self.parts:
            x.flush()


def hands():
    file = open(HERE / "build/test_all.txt", "w", encoding="utf-8")
    sys.stdout = Both(file)
    if running():
        print("Please quit Veronica first: right-click its icon near the time, then Quit. I wait ...", flush=True)
        while running():
            time.sleep(1)
    print("Do not use the PC now, no mouse and no keys. It begins after 20 seconds of rest.\n", flush=True)
    tests, start = LINKS + KEYS, time.time()
    bad = [t for t in tests if not one(t)]
    print(f"\nREADY: {len(tests) - len(bad)} of {len(tests)} test files passed, {(time.time() - start) / 60:.0f} minutes. You can use the PC again.", flush=True)
    return bool(bad)


def left():
    """Test folders that are still there"""
    return {p.name for p in HERE.glob("test_*") if p.is_dir()}


def one(test):
    """Runs one test file and prints its line. True: everything passed"""
    start, before = time.time(), left()
    try:
        r = subprocess.run([sys.executable, *test.split()], cwd=HERE, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1200, env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"})
        code, text = r.returncode, r.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as e:
        code, text = "too slow", (e.stdout or b"").decode("utf-8", "replace")
    found, new = LAST.findall(text), left() - before
    n, passed = found[-1] if found else ("0", "0")
    good = code == 0 and n == passed != "0" and not new      # no count at all is not a success
    print(f"{'OK   ' if good else 'WRONG'} {test.replace(' --wait 600', ''):27} {passed:>4} of {n:>4} checks {time.time() - start:5.0f} s" + (f"   left behind: {', '.join(new)}" if new else ""), flush=True)
    if new and os.environ.get("GITHUB_ACTIONS"):            # only there: the computer is thrown away after the test, and the next test needs the place
        for n in new:
            shutil.rmtree(HERE / n, ignore_errors=True)
    if not good:
        lines = [x for x in text.splitlines() if x.strip()]
        print("\n".join("      " + x[:400] for x in ([x for x in lines if "WRONG" in x][:15] or lines[-8:])), flush=True)
    return good


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if left():
        sys.exit(f"A test is running, or an old test folder is still here: {', '.join(left())}")
    if "--hands" in sys.argv:
        return hands()
    if "--only" in sys.argv:
        tests = [t.strip() for t in sys.argv[sys.argv.index("--only") + 1].split(",")]
        if set(tests) - {*QUIET, *KEYS}:
            sys.exit(f"Not a test of this list: {set(tests) - {*QUIET, *KEYS}}")
        return bool([t for t in tests if not one(t)])        # every one runs, also after a wrong one
    if "--parts" in sys.argv:                                # is every test in the workflow of GitHub?
        text = (HERE / ".github/workflows/windows.yml").read_text(encoding="utf-8")
        there = [t.strip() for line in re.findall(r"tests: (.+)", text) for t in line.strip('"').split(",")]
        print("missing:", [t for t in QUIET + KEYS if t not in there], " two times:", [t for t in set(there) if there.count(t) > 1])
        return sorted(there) != sorted(QUIET + KEYS)
    tests, times = QUIET + (KEYS if "--keys" in sys.argv else []), int(sys.argv[sys.argv.index("--times") + 1]) if "--times" in sys.argv else 1
    rounds = 0
    for i in range(times):
        start = time.time()
        bad = [t for t in tests if not one(t)]
        rounds += not bad
        print(f"Round {i + 1}: {len(tests) - len(bad)} of {len(tests)} test files passed, {time.time() - start:.0f} s" + ("" if "--keys" in sys.argv else ". Not run: the eight tests with real keys or clicks (--keys)") + "\n", flush=True)
    if times > 1:
        print(f"{rounds} of {times} rounds passed")
    return rounds < times


if __name__ == "__main__":
    sys.exit(main())
