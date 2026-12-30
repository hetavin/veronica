"""The installed program, as a user has it. Meant for a new Windows account without Python: make it a program with  python make_installer.py --test
MindSyncTest.exe             installs, starts MindSync from the Start menu, types the commands with real keys, and writes everything into results.jsonl next to it
                             A risky question can only be answered by a person: then it says so, and you type the answer. That is a rule of MindSync, a program can't do it
MindSyncTest.exe --dry PROGRAM FOLDER      only the driving part with a test folder and pretend tools. Every question gets Escape"""
import ctypes, json, os, shutil, subprocess, sys, time, winreg
from pathlib import Path
import ui, win

u = win.user32
ME = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
LOCAL = Path(os.environ["LOCALAPPDATA"])
APP, DATA = LOCAL / "Programs/MindSync", LOCAL / "MindSync"
LINK = Path(os.environ["APPDATA"], r"Microsoft\Windows\Start Menu\Programs\Veronica.lnk")
COMMANDS = ["open notepad", "type hello", "close notepad", "make a folder called Test", "UNDO", "make a folder called Test2", "delete the folder Test2", "set volume to 30", "UNDO", "volume up", "close chrome", "open the budget file", "open setup.exe"]
FULL_WORD, X_TEXT = "type the full word yes", "Veronica keeps running in the tray"
wrong = []


def note(**x):
    print(json.dumps(x, ensure_ascii=False), flush=True)
    with open(ME / "results.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(x, ensure_ascii=False) + "\n")


def ok(good, text):
    note(ok=bool(good), what=text)
    if not good:
        wrong.append(text)


def size(folder):
    return round(sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) / 1e6)


def wait(fn, seconds):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        x = fn()
        if x:
            return x
        time.sleep(0.03)
    return None


class Window:
    def __init__(self, program, dry=False):
        self.program, self.dry, self.first_risky, self.called = str(program).lower(), dry, True, 0

    def find(self):
        """The box is a tool window, so it is not in win.windows()"""
        found = []

        def one(h, _):
            if u.IsWindowVisible(h) and win.text_of(h, u.GetWindowTextW).startswith("Veronica"):
                pid = win.pid_of(h)
                if (win.process(pid)[0] or "").lower() == self.program:
                    found.append({"hwnd": h, "pid": pid})
            return True
        u.EnumWindows(ctypes.WINFUNCTYPE(win.w.BOOL, win.w.HWND, win.w.LPARAM)(one), 0)
        return found[0] if found else None

    def key(self, *codes):
        for c in codes:
            u.keybd_event(c, 0, 0, 0)
        for c in reversed(codes):
            u.keybd_event(c, 0, 2, 0)
        time.sleep(0.03)

    def front(self):
        """As the user does it: Ctrl + Alt + Space"""
        for _ in range(5):
            x = self.find()
            if x and u.GetForegroundWindow() == x["hwnd"]:
                return x["hwnd"]
            self.called += 1
            if self.dry:                                     # the keys could open another MindSync that runs on this PC
                win.to_front(x["hwnd"]) if x else None
            else:
                self.key(0x11, 0x12, 0x20)
            time.sleep(0.4)
        raise RuntimeError("MindSync does not come to the front")

    def texts(self):
        x = self.find()
        if not x:
            return []
        try:
            with ui._Tree(x["hwnd"]) as things:
                return [" ".join(name.split()) for _, _, name, _, off in things if name and name.strip() and not off]
        except OSError:                                      # it changes just now
            return []

    def press(self, name):
        hwnd = self.front()
        b = next((x for x in ui.names(hwnd) if x["name"].strip() == name and x["kind"] == "button"), None)
        return bool(b) and ui.press_it(hwnd, b["id"], b["name"])

    def command(self, text, dry=False, answer="yes", seconds=15):
        """-> (what MindSync says, the question, seconds)"""
        hwnd = self.front()
        before = self.texts()
        if text == "UNDO":
            self.press("Undo")
        else:
            ui.type_text(text, lambda: ui.is_front(hwnd))
            self.key(0x0D)
        begin, asked, last, since = time.perf_counter(), "", None, time.perf_counter()
        while time.perf_counter() - begin < seconds:
            now = self.texts()
            question = next((x for x in now if x.startswith("No answer in")), None)
            if question and not asked:
                asked = max((x for x in now if x.endswith("?")), key=len, default="?")
                if dry:
                    time.sleep(0.3)
                    self.key(0x1B)
                else:
                    self.front()
                    first = self.first_risky and any("Type yes" in x for x in now)
                    print(f'\n   >>> MindSync asks: {asked}' + ('\n   >>> First type only  y  and Enter: MindSync must NOT accept it.' if first else "") + f'\n   >>> Then type  {answer}  and press Enter in the MindSync window.\n', flush=True)
                    refused = []

                    def over():
                        x = self.texts()
                        if any(FULL_WORD in t for t in x):
                            refused.append(True)
                        return x and not any(t.startswith("No answer in") for t in x)
                    wait(over, 240)
                    if first:
                        self.first_risky = False
                        ok(refused, "a real y did not approve the risky step")
                begin = since = time.perf_counter()
                continue
            if now != last:
                last, since = now, time.perf_counter()
            busy = any(x.endswith(("...", " ...")) and not x.startswith(("Last:", "Type")) for x in now)
            if not busy and now != before and time.perf_counter() - since > 0.8:
                break
            time.sleep(0.05)
        said = [x for x in dict.fromkeys(last or []) if x and x not in before and not x.startswith("No answer")]
        return said, asked, round(time.perf_counter() - begin - 0.8, 2)


def memory(program):
    """MB in use of all processes of the program"""
    out = subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-Process | Where-Object Path -eq '{program}' | Measure-Object WorkingSet64 -Sum).Sum"], capture_output=True, text=True, creationflags=0x08000000).stdout.strip()
    return round(int(out or 0) / 1e6)


def end(program):
    """Only this program, never another MindSync"""
    for pid in {x["pid"] for x in win.windows() if x["path"].lower() == program.lower()}:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)


def drive(w, commands, dry):
    for c in commands:
        try:
            said, asked, seconds = w.command(c, dry)
            note(command=c, said=said, asked=asked, seconds=seconds)
            if not [x for x in said if not x.startswith("Last:")]:
                ok(False, f"{c}: no answer")
        except Exception as e:
            ok(False, f"{c}: {e!r}")
        time.sleep(0.5)


def leaving(w):
    """A later plan, then Quit: it says what will not run"""
    note(command="remind me tomorrow at 5 pm to call the bank", said=w.command("remind me tomorrow at 5 pm to call the bank", w.dry)[0])
    w.press("Settings"), time.sleep(0.6)
    ok(any(f"Later plans ({0 if w.dry else 1})" in x for x in w.texts()), "the later plan is in the menu")          # the pretend tools keep no later plan
    w.press("Quit"), time.sleep(0.6)
    if w.dry:
        return ok(not w.find(), "Quit without a later plan ends it at once")
    ok(any("call the bank" in x and "Quit now?" in x for x in w.texts()), "Quit says what will not run")


def first_x(w):
    """Opened with the keys, the box has no X: Escape closes it"""
    w.front(), w.key(0x1B)
    ok(wait(lambda: not w.find(), 5), "Escape closes the box")


def run_item():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
            return winreg.QueryValueEx(k, "MindSync")[0]
    except OSError:
        return None


def install(setup, *more):
    begin = time.perf_counter()
    code = subprocess.run([str(setup), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", *more]).returncode
    return code, round(time.perf_counter() - begin, 1)


def start(w):
    begin = time.perf_counter()
    os.startfile(LINK)
    there = wait(w.find, 40) and time.perf_counter() - begin
    ready = there and wait(lambda: any(x.startswith(("Ready", "Last")) for x in w.texts()), 40) and time.perf_counter() - begin
    return there and round(there, 2), ready and round(ready, 2)


def everything():
    setup, volume = next(ME.glob("Veronica-Setup-*.exe")), win.get_volume()
    os.environ["PATH"] = ";".join(p for p in os.environ["PATH"].split(";") if "python" not in p.lower())          # this PC has Python for all users: MindSync must not see it
    note(user_has_python=[p for p in os.environ["PATH"].split(";") if "python" in p.lower()], which=shutil.which("python"), administrator=bool(ctypes.windll.shell32.IsUserAnAdmin()), windows=sys.getwindowsversion()[:3])
    ok(not DATA.exists() and not APP.exists(), "a clean account")
    code, seconds = install(setup)
    ok(code == 0 and (APP / "MindSync.exe").exists() and LINK.exists(), f"installed without administrator rights: {code}, {seconds} s, {size(APP)} MB")
    ok(run_item() is None, "the start at sign-in is off")
    w = Window(APP / "MindSync.exe")
    there, ready = start(w)
    ok(there and ready, f"the first start: window {there} s, ready {ready} s, {memory(w.program)} MB")
    ok(DATA.exists(), "the data is in the AppData folder of this user")
    drive(w, COMMANDS, False)
    said, _, seconds = w.command("remind me in 1 minute to drink water")
    note(command="remind me in 1 minute to drink water", said=said, seconds=seconds)
    ok(wait(lambda: any("Reminder: drink water" in x for x in w.texts()), 90), "the reminder came")
    raw = (DATA / "engine/commands.jsonl").read_text(encoding="utf-8") + "".join(f.read_text(encoding="utf-8") for f in (DATA / "engine/runs").glob("*.json"))
    ok("notepad" not in raw.lower() and "locked" in raw, "the saved commands and runs can't be read in the files")
    note(called=w.called, what="so often MindSync had to be called to the front with Ctrl + Alt + Space. The cursor should stay there by itself")
    first_x(w)
    leaving(w)
    print("\n   >>> MindSync asks: Quit now?\n   >>> Please type  y  and press Enter in the MindSync window.\n", flush=True)
    ok(wait(lambda: memory(w.program) == 0, 120), "MindSync has ended")
    there, ready = start(w)
    ok(there and ready, f"started again: window {there} s, ready {ready} s")
    w.press("Settings"), time.sleep(0.6)
    ok(any("Later plans (1)" in x for x in w.texts()), "the later plan is still there")
    w.key(0x1B)
    print("\n   >>> Now try it yourself: right-click the blue flower next to the Windows clock, click Quit, then type  y  and Enter.\n", flush=True)
    ok(wait(lambda: memory(w.program) == 0, 180), "Quit in the menu of the blue flower")
    print("\n   >>> The uninstaller comes. Click Yes to remove MindSync, and then  No  when it asks about your data.\n", flush=True)
    subprocess.run([str(APP / "unins000.exe")])
    wait(lambda: not (APP / "MindSync.exe").exists(), 180)
    time.sleep(3)
    wait(lambda: not any("_iu" in x["path"].lower() or "unins" in x["path"].lower() for x in win.windows()), 180)          # until its last question is answered
    ok(not (APP / "MindSync.exe").exists() and not LINK.exists() and DATA.exists(), "uninstalled, the data stayed")
    install(setup)
    ok(start(w)[1] and any(x for x in (DATA / "engine/later").glob("*.json")), "installed again: the old data is used")
    end(w.program)
    time.sleep(1)
    subprocess.run([str(APP / "unins000.exe"), "/VERYSILENT", "/DELETEDATA=yes"])
    time.sleep(4)
    ok(not DATA.exists() and not (APP / "MindSync.exe").exists(), "uninstalled together with the data")
    win.set_volume(*volume)
    note(finished=True, wrong=wrong, volume=win.get_volume() == volume)


def remove(answer):
    """The uninstaller with its windows. Clicks Yes to remove, then this answer about the data. Everything that it shows is noted"""
    subprocess.Popen([str(APP / "unins000.exe")])
    seen, asked, end, quiet = set(), None, time.time() + 90, None
    while time.time() < end:
        found = []

        def one(h, _):
            if u.IsWindowVisible(h) and win.text_of(h, u.GetWindowTextW).startswith("Veronica") and win.text_of(h, u.GetClassNameW) == "#32770":
                found.append(h)
            return True
        u.EnumWindows(ctypes.WINFUNCTYPE(win.w.BOOL, win.w.HWND, win.w.LPARAM)(one), 0)
        for h in found:
            try:
                text, buttons = ui.texts(h), [b for b in ui.names(h) if b["kind"] == "button"]
            except OSError:
                continue
            if h in seen or not buttons:
                continue
            about = "delete your Veronica data" in text
            at = {1: "OK", 6: "Yes", 7: "No"}.get(u.SendMessageW(win.w.HWND(h), 0x400, 0, None) & 0xFFFF)            # DM_GETDEFID: the button that Enter presses
            want = answer if about else "Yes" if any(b["name"].replace("&", "") == "Yes" for b in buttons) else "OK"
            b = next((b for b in buttons if b["name"].replace("&", "") == want), None)
            note(window=text, buttons=[b["name"] for b in buttons], marked=at, click=want)
            if b:
                seen.add(h)
                asked = asked or about and (at or "?")
                ui.press_it(h, b["id"], b["name"])
        quiet = None if found or (APP / "MindSync.exe").exists() else quiet or time.time()
        if quiet and time.time() - quiet > 5:
            break
        time.sleep(0.1)
    ok(asked == "No", f"it asks about the data, and No is the marked answer: {asked}")
    ok(not (APP / "MindSync.exe").exists(), "the program is gone")
    ok(not LINK.exists(), "the Start menu entry is gone")


def only_uninstall():
    setup, w = next(ME.glob("Veronica-Setup-*.exe")), Window(APP / "MindSync.exe")
    print("\n   >>> Please touch nothing for about a minute. This test clicks by itself.\n", flush=True)
    note(before=[APP.exists(), DATA.exists(), LINK.exists()])
    for answer in ("No", "Yes"):
        ok(install(setup)[0] == 0 and start(w)[1], "installed and started")
        mark = DATA / "mark.txt"
        if answer == "No":
            mark.write_text("x")
        else:
            ok(mark.exists() and (DATA / "engine").exists(), "installed again: the old data is still there")
        end(w.program)
        time.sleep(1)
        remove(answer)
        ok((mark.exists() and (DATA / "engine").exists()) if answer == "No" else not DATA.exists(), f"answer {answer}: the data {'stayed' if answer == 'No' else 'is gone'}")
    note(finished=True, wrong=wrong)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        if "--dry" in sys.argv:
            program, folder = sys.argv[sys.argv.index("--dry") + 1:][:2]
            p = subprocess.Popen([program, "--folder", folder, "--pretend"])
            try:
                w = Window(program, True)
                wait(w.find, 20), time.sleep(2)
                ok(any(x.startswith(("Ready", "Last")) or "retend" in x for x in w.texts()), f"ready: {w.texts()[-3:]}")
                drive(w, COMMANDS, True)
                first_x(w)
                subprocess.Popen([program, "--folder", folder, "--pretend"]), wait(w.find, 10), time.sleep(1)          # a second start only shows the window
                leaving(w)
            finally:
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
        elif "uninstall" in Path(sys.executable).stem.lower():
            only_uninstall()
        else:
            everything()
    except Exception as e:
        note(stopped=repr(e))
    print("\nFinished. " + (f"{len(wrong)} wrong: {wrong}" if wrong else "All is fine."))
    if "--dry" not in sys.argv:
        input("Press Enter to close this window.")


if __name__ == "__main__":
    main()
