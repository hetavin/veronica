"""Does every typed text arrive EXACTLY? REAL keys, about 20 minutes for all. Only test copies and test files in build/typing, never the open windows of the user.
python test_typing.py                        6 apps, 3 texts, 20 runs each
python test_typing.py --caps --other         with Caps Lock on, and with the Gujarati keyboard in the test window
python test_typing.py --apps new,classic --runs 3        only some of it. Apps: new, classic, brave, code, word, excel
The truth does not come from the way that Veronica reads: window text (Notepad), title of the page (Brave), saved file (VS Code), Office itself (Word, Excel)
For "new" it makes a test copy of the new Notepad and removes it at the end (needs the developer mode of Windows). By hand: --copy and --remove. Word and Excel are left out if they are already open"""
import ctypes, json, os, re, shutil, statistics, subprocess, sys, time, winreg
from pathlib import Path
from test_count import Count
import test_copies, test_window, ui, win
from windows_tools import MaybeDone, ToolError, Windows

HERE = Path(__file__).resolve().parent
BOX, COPY = HERE / "build/typing", HERE / "build/notepad11"
u, w = win.user32, win.w
TEXTS = {"your command": "Pokiya is Best developer", "long": "Hello Team, kal subah 7 baje meeting hai! Is 25.5 OK? It's \"Final\", Rs. 1,200.", "signs": "{ } + ^ % ~ ( ) [ ] @ # $ &"}
APPS = {"new": "New Notepad (Windows 11)", "classic": "Classic Notepad", "brave": "Text box in Brave", "code": "VS Code", "word": "Word", "excel": "Excel cell"}
OTHER = 0x04090447                                            # Gujarati, one of the keyboards of this PC
u.GetKeyboardLayout.restype = ctypes.c_size_t
count = Count("typing")
ok = count.ok
windows = test_copies.real["windows"]                        # the real list: only windows that this test has opened are used
option = lambda name, other: sys.argv[sys.argv.index(name) + 1] if name in sys.argv else other


def shell(code):
    return subprocess.run(["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; $ProgressPreference='SilentlyContinue'; " + code], capture_output=True, creationflags=0x08000000).stdout.decode("utf-8", "replace").strip()


def copy_notepad():
    """The new Notepad under another name, with its own data. It has no file types and no name "notepad" in Windows"""
    old = shell("(Get-AppxPackage Microsoft.WindowsNotepad).InstallLocation")
    shutil.rmtree(COPY, ignore_errors=True)
    shutil.copytree(old, COPY)
    f = COPY / "AppxManifest.xml"
    s = f.read_text(encoding="utf-8-sig")
    s = re.sub(r"<Identity [^>]*?/>", '<Identity Name="VeronicaTest.Notepad" Publisher="CN=VeronicaTest" Version="1.0.0.0" ProcessorArchitecture="x64"/>', s, count=1)
    s = re.sub(r"<mp:PhoneIdentity[^>]*/>", "", s)
    i = s.index("<Extensions>")
    s = s[:i] + s[s.index("</Extensions>", i) + 13:]
    for name in ("AppStoreName", "AppDisplayName_Notepad", "AppDescription_Notepad"):
        s = s.replace("ms-resource:Resources/" + name, "VeronicaTestNotepad11")
    f.write_text(s, encoding="utf-8")
    for x in ("AppxSignature.p7x", "AppxBlockMap.xml"):
        (COPY / x).unlink(missing_ok=True)
    shutil.rmtree(COPY / "AppxMetadata", ignore_errors=True)
    print(shell(f"Add-AppxPackage -Register '{f}'; (Get-AppxPackage VeronicaTest.Notepad).PackageFamilyName"))


def remove_notepad():
    shell("Get-AppxPackage VeronicaTest.Notepad | Remove-AppxPackage")
    left = shell("(Get-AppxPackage VeronicaTest.Notepad).Name")
    shutil.rmtree(COPY, ignore_errors=True)
    print("still there: " + left if left else "the test copy of the new Notepad is removed")


class App:
    """One of the six, with a test file"""

    def __init__(self, name):
        self.name, self.row, self.x, self.p = name, 0, None, None
        file, office = BOX / "typing_test.txt", lambda exe: winreg.QueryValue(winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}").strip('"')
        title, path = "typing_test", None
        if name == "new":
            family, title, path = shell("(Get-AppxPackage VeronicaTest.Notepad).PackageFamilyName"), "", str(COPY / "Notepad/Notepad.exe").lower()
            go = lambda: os.startfile(f"shell:AppsFolder\\{family}!App")
        elif name == "classic":
            exe = BOX / "classic/notepad.exe"
            for part in ("notepad.exe", "en-US/notepad.exe.mui"):
                (exe.parent / part).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(Path(r"C:\Windows") / part, exe.parent / part)
            title, path, args = "", str(exe).lower(), [str(exe)]
        elif name == "brave":
            page = BOX / "typing_test.html"
            page.write_text("<meta charset=utf-8><title>typing_test</title><textarea id=t autofocus rows=10 cols=80 aria-label=Message></textarea><script>t.focus();t.oninput=()=>{document.title='typing_test|'+t.value+'|'}</script>", encoding="utf-8")
            args = [str(Path(os.environ["ProgramFiles"], "BraveSoftware/Brave-Browser/Application/brave.exe")), f"--user-data-dir={BOX / 'brave'}", "--no-first-run", "--no-default-browser-check", "--new-window", page.as_uri()]
        elif name == "code":
            file.write_text("", encoding="utf-8")
            (BOX / "code/User").mkdir(parents=True, exist_ok=True)
            (BOX / "code/User/settings.json").write_text(json.dumps({"files.autoSave": "afterDelay", "files.autoSaveDelay": 200, "workbench.startupEditor": "none", "telemetry.telemetryLevel": "off", "update.mode": "none", "security.workspace.trust.enabled": False}))
            exe = shell("(Get-Process Code -ErrorAction SilentlyContinue | Select-Object -First 1).Path") or str(Path(os.environ["LOCALAPPDATA"], "Programs/Microsoft VS Code/Code.exe"))
            args = [exe, f"--user-data-dir={BOX / 'code'}", f"--extensions-dir={BOX / 'ext'}", "--new-window", "--skip-welcome", "--skip-release-notes", "--disable-workspace-trust", str(file)]
        elif name == "word":
            file = BOX / "typing_test.rtf"
            file.write_text(r"{\rtf1\ansi }")
            args = [office("Winword.exe"), str(file)]
        else:
            file = BOX / "typing_test.csv"
            file.write_text("\n")
            args = [office("excel.exe"), str(file)]
        self.file, old = file, {x["hwnd"] for x in windows()}
        if name == "new":
            go()
        else:
            self.p = subprocess.Popen(args, env={k: v for k, v in os.environ.items() if not k.startswith(("VSCODE", "ELECTRON"))})
        end = time.time() + 40
        while not self.x and time.time() < end:
            self.x = next((x for x in windows() if x["hwnd"] not in old and title in x["title"] and (not path or x["path"].lower() == path)), None)
            time.sleep(0.1)
        if not self.x:
            self.close()
            raise RuntimeError(f"{name}: no window")
        self.hwnd = self.x["hwnd"]
        time.sleep(5 if name in ("code", "word", "excel") else 2)
        if "--other" in sys.argv:                            # another keyboard language, only in this test window
            u.PostMessageW(w.HWND(self.hwnd), 0x50, w.WPARAM(0), w.LPARAM(OTHER))
            time.sleep(0.5)
            now = u.GetKeyboardLayout(u.GetWindowThreadProcessId(w.HWND(self.hwnd), None)) & 0xFFFFFFFF
            print(f"   keyboard of the test window: {now:08x}")

    def _edit(self):
        found = []

        def one(h, _):
            if win.text_of(h, u.GetClassNameW) in ("Edit", "RichEditD2DPT") and u.IsWindowVisible(h):
                found.append(h)
            return True
        u.EnumChildWindows(w.HWND(self.hwnd), ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)(one), 0)
        return found[0]

    def _send(self, message, text, n=0):
        b = ctypes.create_unicode_buffer(text, max(n, len(text) + 1))
        u.SendMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, ctypes.c_void_p]
        u.SendMessageW(self._edit(), message, n, ctypes.cast(b, ctypes.c_void_p))
        return b.value

    def keys(self, *keys):
        if not ui.bring(self.hwnd):
            raise RuntimeError("the test window is not in front, no key is sent")
        for k in keys:
            ui.press_keys(k, lambda: ui.is_front(self.hwnd))
            time.sleep(0.15)

    def clear(self):
        if self.name in ("new", "classic"):
            self._send(0x0C, "")
        elif self.name != "excel":
            self.keys("ctrl a", "delete")
        time.sleep(0.2)

    def truth(self, text=""):
        """What is really there. text: what should be there, only to know when a slow app has saved"""
        if self.name in ("new", "classic"):
            return self._send(0x0D, "", 20000)
        if self.name == "brave":
            b = ctypes.create_unicode_buffer(2000)
            u.GetWindowTextW(w.HWND(self.hwnd), b, 2000)
            m = re.search(r"typing_test\|(.*)\|", b.value, re.S)
            return m[1] if m else ""
        if self.name == "code":
            end = time.monotonic() + 15                      # on a busy PC VS Code was seen to save 1.4 s later
            while time.monotonic() < end and self.file.read_text(encoding="utf-8") != text:
                time.sleep(0.05)
            time.sleep(0.9)                                  # nothing more may come after it
            return self.file.read_text(encoding="utf-8")
        if self.name == "word":
            return shell("$a=[Runtime.InteropServices.Marshal]::GetActiveObject('Word.Application'); [Console]::Out.Write($a.ActiveDocument.Content.Text)").rstrip("\r\n")
        self.keys("enter")
        self.row += 1
        if self.row == 1:                                    # Excel tells other programs about itself only after it was in the background once
            win.to_front(w.HWND(u.GetShellWindow()))
            time.sleep(1)
        return shell(f"$a=[Runtime.InteropServices.Marshal]::GetActiveObject('Excel.Application'); [Console]::Out.Write($a.ActiveSheet.Range('A{self.row}').Formula)")

    def close(self):
        for pid in {self.p.pid if self.p else 0, self.x["pid"] if self.x else 0} - {0}:
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)        # only what this test has started
        time.sleep(1)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if "--copy" in sys.argv:
        return copy_notepad()
    if "--remove" in sys.argv:
        return remove_notepad()
    names, runs, table = option("--apps", ",".join(APPS)).split(","), int(option("--runs", 20)), []
    if os.environ.get("GITHUB_ACTIONS"):                     # there is no new Notepad, no Office and no Brave
        print("   NOT TESTED here:", ", ".join(APPS[n] for n in names if n != "classic"))
        names = ["classic"]
    BOX.mkdir(parents=True, exist_ok=True)
    tools = Windows(BOX / "engine", [BOX], lambda text: print("   Veronica:", text))
    tools.close_office = lambda: True
    test_window.nobody()
    made = "new" in names and not shell("(Get-AppxPackage VeronicaTest.Notepad).Name")
    if made:
        copy_notepad()
        first = App("new")                                   # its very first start shows a message about the Microsoft account, with the cursor on "Learn more". Veronica does not type there, and that is right
        ok(ui.bring(first.hwnd) and (ui.focus(first.hwnd) or {}).get("button") is not None, "the first start of the new Notepad")
        first.close()
        time.sleep(1.5)
    caps = lambda: shell("[Console]::CapsLock") == "True"    # a new program always knows it
    before = caps()
    if "--caps" in sys.argv and not before:
        ui._send([ui._vk(0x14), ui._vk(0x14, True)])
    if "--caps" in sys.argv:
        time.sleep(0.2)
        ok(caps(), "Caps Lock is on")
    try:
        run(names, runs, tools, table)
    finally:
        if made:
            time.sleep(2)
            remove_notepad()
        time.sleep(0.2)
        if "--caps" in sys.argv:
            on = caps()
            ok(on, "Caps Lock was on until the end")
            if on and not before:
                ui._send([ui._vk(0x14), ui._vk(0x14, True)])
    return count.end()


def run(names, runs, tools, table):
    for name in names:
        if name in ("word", "excel") and any(Path(x["path"]).stem.lower() in ("winword", "excel") and Path(x["path"]).stem.lower().endswith(name) for x in windows()):
            print(f"{APPS[name]} is open already, so it is not tested")
            ok(False, f"{name} could not be tested")
            continue
        app = App(name)
        try:
            if name in ("word", "excel"):
                tools._office_close(app.hwnd)
                time.sleep(0.5)
            for what, text in TEXTS.items():
                good, said, seconds = 0, set(), []
                for i in range(runs):
                    app.clear()
                    begin = time.perf_counter()
                    try:
                        said.add("can't check" if tools.ui_type(text, {"hwnd": app.hwnd}).get("unchecked") else "read back")
                        told = True
                    except (ToolError, MaybeDone) as e:
                        told = False
                        said.add(f"error: {e}")
                    seconds.append(time.perf_counter() - begin)
                    time.sleep(0.15)
                    there = app.truth(text)
                    good += there == text
                    ok(there == text, f"{APPS[name]}, {what}, run {i + 1}: {there!r}, Veronica said: {said}")
                    ok(told == (there == text), f"{APPS[name]}, {what}, run {i + 1}: Veronica says {'it worked' if told else 'it did not work'}, really: {there!r}")
                table.append((APPS[name], what, runs, good, ", ".join(sorted(said)), statistics.median(seconds)))
                print("   {:26} {:13} {:>3} runs {:>3} exactly right   {}   {:.1f} s".format(*table[-1]), flush=True)
        finally:
            app.close()


if __name__ == "__main__":
    sys.exit(bool(main()))
