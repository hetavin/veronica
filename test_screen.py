"""Group C: sound, screen, information. Files only in the folder test_real, which is deleted at the end.
python test_screen.py             calculator, places, and the real tools against the pretend tools. Takes a few screenshots into test_real, changes the brightness for a moment. No music
python test_screen.py --music     PLAYS quiet test tones in an own Brave window. 10 real runs of the music tools
python test_screen.py --times     10 real runs of the others, without screen.off
python test_screen.py --commands  the commands in the window with the real model, real keys and test tones. Opens and closes Notepad. Waits until nobody uses the PC (--wait 600)
python test_screen.py --off       ONLY after the ok of the user: the screen goes off once. Move the mouse to switch it on again"""
import json, os, struct, subprocess, sys, time, wave, zlib
from test_count import Count
from pathlib import Path
import calc, math, places, test_files, test_copies, test_windows, win
from check_tools import TOOLS
from pretend import Pretend
from test_files import World
from windows_tools import Windows

BOX, TOP = test_windows.BOX, test_files.TOP
OUT = "{{steps.s1.output."
count = Count("screen")
ok = count.ok


SUMS = {"nine times nine": "81", "15% of 2400": "360", "square root of 81": "9", "45 guna 3": "135", "twelve divided by four": "3", "(2 + 3) * 4": "20", "2 + 3 * 4": "14", "2 to the power of 10": "1,024", "2400 ka 15%": "360", "20 aur 30 ka jod": "50", "a third of 90": "30", "half of 7": "3.5",
        "twenty percent of one hundred and fifty": "30", "one hundred and thirty six plus three hundred and eighty seven": "523", "twenty three times fifty two": "1,196", "0.1 + 0.2": "0.3", "10 / 4": "2.5", "-5 + 3": "-2", "2 lakh plus 5": "200,005", "1,234.5 * 2": "2,469", "200 + 10%": "220", "15% of $80": "12",
        "two point five times 2": "5", "7 squared": "49", "5 into 6": "30", "12 x 12": "144", "2 - -3": "5", "1/3": "0.3333333333", "100 minus 20 percent": "80", "2^3^2": "512", "1,00,000 / 4": "25,000", "square root of 2": "1.414213562", "nine timesnine": "81"}
NOT = ["nine nine", "5", "hello", "__import__('os')", "2 plus", "3,5 + 1", "9**9**9", "10^999", "square root of -4", "5 5", "(2+3", "2 bananas times 3", "(" * 100 + "1" + ")" * 100, ""]


def words():
    for text, want in SUMS.items():
        try:
            got = calc.calculate(text)
        except (calc.BadSum, ZeroDivisionError) as e:
            got = repr(e)
        ok(got == want, f"{text}: {got}, not {want}")
    for text in NOT:
        try:
            ok(False, f"{text[:30]!r} gives {calc.calculate(text)}")
        except calc.BadSum:
            ok(True, "")
    for text, zone in {"London": "Europe/London", "new york": "America/New_York", "India": "Asia/Kolkata", "são paulo": "America/Sao_Paulo", "sydney australia": "Australia/Sydney", "paris texas": "America/Chicago", "ocho rios jamaica": "America/Jamaica", "Londn": "Europe/London", "China": "Asia/Shanghai", "atlanta georgia": "America/New_York"}.items():
        ok(places.look(text)[1] == zone, f"{text}: {places.look(text)}")
    for text, error in {"USA": places.Several, "Georgia": places.Several, "Canada": places.Several, "Atlantis": places.Unknown, "": places.Unknown, "sydney canada": places.Several}.items():
        try:
            ok(False, f"{text}: {places.look(text)}")
        except error:
            ok(True, "")


def png(path):
    """(wide, high, the pixels) of our own kind of PNG"""
    raw, at, body = Path(path).read_bytes(), 8, b""
    while at < len(raw):
        size, name = struct.unpack(">I4s", raw[at:at + 8])
        part = raw[at + 8:at + 8 + size]
        if struct.unpack(">I", raw[at + 8 + size:at + 12 + size])[0] != zlib.crc32(name + part):
            raise ValueError("broken")
        if name == b"IHDR":
            wide, high = struct.unpack(">II", part[:8])
        body += part if name == b"IDAT" else b""
        at += 12 + size
    return wide, high, zlib.decompress(body)


SQUARE = "import tkinter as t,sys;r=t.Tk();r.overrideredirect(1);r.attributes('-topmost',1);r.geometry('60x60+40+40');r.configure(bg='#ff8000');r.after(9000,r.destroy);r.mainloop()"


def picture(tools):
    """Only the place of our own two small windows is looked at, never the rest of the picture"""
    import tkinter as tk
    other = subprocess.Popen([sys.executable, "-c", SQUARE])
    mine = tk.Tk()
    mine.overrideredirect(1), mine.attributes("-topmost", 1), mine.geometry("60x60+140+40"), mine.configure(bg="#00ff40")
    try:
        end = time.time() + 1.5
        while time.time() < end:
            mine.update()
            time.sleep(0.02)
        path = tools["screen.capture"]["fn"]()["path"]
        wide, high, data = png(path)
        ok(len(data) == high * (wide * 3 + 1), "the picture is whole")
        colors = [{tuple(data[y * (wide * 3 + 1) + 1 + x * 3:][:3]) for x in range(left, left + 120, 3) for y in (60, 70, 80)} for left in (30, 130)]
        ok((255, 128, 0) in {c for part in colors for c in part}, "the colors are right")
        everything = {tuple(data[y * (wide * 3 + 1) + 1 + x * 3:][:3]) for x in range(100, 420, 5) for y in (60, 80, 90)}
        ok((0, 255, 64) not in everything, "the window of Veronica itself is not in the picture")
    finally:
        mine.destroy()
        other.kill()


def same(w):
    """Real against pretend: the same outputs and the same Undo"""
    p = World(lambda me: Pretend(BOX / "pretend").tools, "engine_p")
    form = lambda x: {k: (form(v) if isinstance(v, dict) else v if k == "tool" else type(v).__name__) for k, v in x.items()} if isinstance(x, dict) else type(x).__name__
    answer = lambda out: ("respond", {"answer": OUT + out + "}}"})
    plans = [[("brightness.set", {"level": 45})], [("brightness.change", {"by": -10})], [("screen.capture", {})], [("device.battery", {}), answer("text")], [("clock.get", {"place": "London"}), answer("text")], [("calc.run", {"expression": "nine times nine"}), answer("text")],
             *([("system.info", {"about": a}), answer("text")] for a in TOOLS["system.info"]["inputs"]["about"]["values"]), [("app.status", {"name": "notepad"}), answer("text")]]
    try:
        win.get_brightness()
        light = win.get_brightness
    except OSError:                                          # no laptop, for example a computer of GitHub
        plans, light = plans[2:], lambda: None
        print("   NOT TESTED: the brightness, this screen can't change it")
    if win.battery()["level"] is None:
        plans = [x for x in plans if x[0][0] != "device.battery"]
        print("   NOT TESTED: the real battery, this PC has none")
    for plan in plans:
        old = light()
        a, b = w.run(*plan), p.run(*plan)
        x, y = ([{k: v for k, v in (o or {}).items() if not (plan[0][0] == "system.info" and k == "value")} for o in r["out"]] for r in (a, b))
        ok(a["ok"] and b["ok"] and [form(o) for o in x] == [form(o) for o in y], f"{plan[0]}: {a['lines']}\n      real    {[form(o) for o in x]}\n      pretend {[form(o) for o in y]}")
        if plan[0][0].startswith("brightness") or plan[0][0] == "screen.capture":
            w.asked.clear()
            u = w.r.undo()
            ok(u["kind"] == "done", f"Undo of {plan[0][0]}: {u.get('lines')}")
            if plan[0][0] == "screen.capture":
                ok(len(w.asked) == 1 and not Path(a["out"][0]["path"]).exists(), f"Undo of a screenshot asks and moves it to the Recycle Bin: {w.asked}")
            else:
                ok(win.get_brightness() == old, f"the old brightness is back: {old}, {win.get_brightness()}")
    ok(a["out"][0] and "value" in w.run(("system.info", {"about": "cpu_use"}), answer("text"))["out"][0], "cpu use has a number")
    for tool in ("music.play", "music.pause", "music.next", "music.previous"):
        with win.Media() as apps:
            quiet = not any(x["status"] in (win.PLAYING, win.PAUSED) for x in apps)
        if quiet:
            ok(w.run((tool, {}))["lines"] == ["No music is playing."], f"{tool} without a music app")
    # the list of apps is not made again for every unknown name
    made, real, new = [], win.list_apps, win.installed
    win.list_apps = lambda: made.append(1) or real()
    file, ask = BOX / "engine/apps.json", lambda: w.run(("app.status", {"name": "blender xyz"}))["lines"] == ["Blender xyz is not installed."]
    try:
        ok(ask() and ask() and len(made) <= 1, f"unknown names: the list was made {len(made)} times")
        made.clear()
        win.installed = lambda: "a new app"
        ok(ask() and ask() and len(made) == 1, f"a new app: made again once: {len(made)}")
        made.clear()
        data = json.loads(file.read_text(encoding="utf-8"))
        file.write_text(json.dumps({**data, "made": "2026-01-01T10:00:00"}), encoding="utf-8")
        ok(ask() and ask() and len(made) == 1, f"older than an hour: made again once: {len(made)}")
    finally:
        win.list_apps, win.installed = real, new
    # what this PC does not have
    real, light = win.battery, win.get_brightness
    win.battery = lambda: {"plug": True, "level": None, "charging": False}
    ok(w.run(("device.battery", {}))["lines"] == ["This PC has no battery."], "a PC without a battery")

    for level in (12, 60):
        win.battery, w.told[:] = lambda: {"plug": False, "level": level, "charging": False}, []
        r = w.run(("device.battery", {}), ("notify", {"text": "the battery is low"}, {"when": {"left": OUT + "level}}", "op": "<", "right": 20}}))
        ok(w.told == ["the battery is low"] * (level < 20), f"if the battery is low tell me, at {level} %: {w.told} {r['lines']}")

    def none():
        raise OSError
    win.battery, win.get_brightness = real, none
    ok(w.run(("brightness.set", {"level": 40}))["lines"] == ["This screen can't change its brightness."], "a screen without brightness")
    win.get_brightness = light
    ok(w.run(("calc.run", {"expression": "5 divided by 0"}))["lines"] == ["I can't divide by zero."] and w.run(("calc.run", {"expression": "red plus blue"}))["lines"] == ["I can't calculate this."], "sums that don't work")
    ok(w.run(("clock.get", {"place": "Atlantis"}))["lines"] == ["I don't know the time in Atlantis."], "an unknown place")
    ok(w.run(("app.status", {"name": "blender xyz"}))["lines"] == ["Blender xyz is not installed."], "an app that is not installed")


class Tones:
    """Three quiet test tones in an own Brave window with an own profile. The title of the window tells the number of the tone"""
    PAGE = """<title>tone 1</title><h2>Veronica test tones</h2><audio id=a loop autoplay src=1.wav></audio><script>
let i=1;const m=navigator.mediaSession,a=document.getElementById('a');function go(k){i=(i+k+2)%3+1;a.src=i+'.wav';a.play();show()}
function show(){document.title='tone '+i;m.metadata=new MediaMetadata({title:'tone '+i})}
m.setActionHandler('nexttrack',()=>go(1));m.setActionHandler('previoustrack',()=>go(-1));show()</script>"""

    def __enter__(self):
        with win.Media() as apps:
            if any(x["status"] == win.PLAYING for x in apps):
                sys.exit("Something of the user plays music now. This test would stop it, so nothing was tested")
        folder = BOX / "tones"
        folder.mkdir(parents=True, exist_ok=True)
        for i in (1, 2, 3):
            with wave.open(str(folder / f"{i}.wav"), "wb") as f:
                f.setnchannels(1), f.setsampwidth(2), f.setframerate(16000)
                f.writeframes(b"".join(struct.pack("<h", int(900 * math.sin(k * (180 + 60 * i) * 2 * math.pi / 16000))) for k in range(160000)))
        (folder / "tones.html").write_text(self.PAGE, encoding="utf-8")
        brave = Path(os.environ["ProgramFiles"], "BraveSoftware/Brave-Browser/Application/brave.exe")
        self.program = subprocess.Popen([str(brave), f"--user-data-dir={BOX / 'brave'}", "--no-first-run", "--no-default-browser-check", "--autoplay-policy=no-user-gesture-required", "--window-size=420,200", "--window-position=20,20", "--app=" + (folder / "tones.html").as_uri()], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        test_copies.PIDS.add(self.program.pid)
        end = time.time() + 20
        while time.time() < end and self.status() != win.PLAYING:
            time.sleep(0.2)
        if self.status() != win.PLAYING:
            self.__exit__()
            raise RuntimeError("the test tones do not play")
        return self

    def status(self):
        with win.Media() as apps:
            return next((x["status"] for x in apps), None)

    def number(self, want=None):
        end = time.time() + 3
        while True:
            title = next((x["title"] for x in win.windows() if x.get("title", "").startswith("tone ")), "")
            if want is None or title == f"tone {want}" or time.time() > end:
                return title
            time.sleep(0.05)

    def __exit__(self, *_):
        subprocess.run(["taskkill", "/PID", str(self.program.pid), "/T", "/F"], capture_output=True)       # only the Brave that was started here
        time.sleep(1)


def show_times(took):
    for name, ms in took.items():
        ms.sort()
        print(f"   {name:<18} middle {ms[len(ms) // 2 - 1]:.1f}  slowest {ms[-1]:.1f} ms  ({len(ms)} runs)")


def timer(tools, took):
    def t(tool, **k):
        start = time.perf_counter()
        got = tools[tool]["fn"](**k)
        took.setdefault(tool, []).append((time.perf_counter() - start) * 1000)
        return got
    return t


def music(w, tools):
    with win.Media() as apps:
        if any(x["status"] == win.PLAYING for x in apps):
            sys.exit("music of the user plays, so I don't test")
    old = win.Media.__enter__

    def only_tones(self):
        """A paused tab of the user stays untouched: the tools do not see what was there before the tones. Its title is only compared, never shown or saved"""
        out, seen = [], set()
        for x in old(self):
            try:
                about = win._finish(win._get(x["session"], 7), win.ctypes.c_void_p)
                self.keep.append(about)
                text = win._get(about, 6)
                title = self.base.WindowsGetStringRawBuffer(text, None) or ""
                self.base.WindowsDeleteString(text)
            except OSError:
                title = ""
            seen.add(title)
            out += [x] * (title not in mine)
        if first:                                            # before the tones
            mine.update(seen)
        return out
    first, mine = True, set()
    win.Media.__enter__ = only_tones
    try:
        with win.Media():
            pass
        first = False
        if "" in mine:
            sys.exit("a music app of the user is open and has no title, so I can't leave it out")
        _music(w, tools)
    finally:
        win.Media.__enter__ = old


def _music(w, tools):
    took = {}
    t = timer(tools, took)
    p = World(lambda me: Pretend(BOX / "pretend").tools, "engine_p")
    p.run(("music.play", {}))
    with Tones() as tones:
        for i in range(10):
            a = t("music.pause")
            ok(tones.status() == win.PAUSED and a["undo"]["tool"] == "music.play", f"pause {i}")
            t("music.play")
            ok(tones.status() == win.PLAYING, f"play {i}")
            t("music.next")
            ok(tones.number(2) == "tone 2", f"next {i}: {tones.number()}")
            t("music.previous")
            ok(tones.number(1) == "tone 1", f"previous {i}: {tones.number()}")
        for tool in ("music.pause", "music.pause", "music.play", "music.play", "music.next", "music.previous"):
            a, b = w.run((tool, {})), p.run((tool, {}))
            ok(a["ok"] and a["out"] == b["out"], f"{tool}: real {a['out']} {a['lines']}, pretend {b['out']}")
        for i in range(5):
            fast = [w.run((tool, {})) for tool in ("music.next", "music.previous", "music.next", "music.pause", "music.play")]
            ok(all(x["ok"] for x in fast), f"quick commands one after another: {[x['lines'] for x in fast]}")
        w.run(("music.pause", {}))
        ok(w.r.undo()["kind"] == "done" and tones.status() == win.PLAYING, "Undo of pause plays again")
    show_times(took)


def times(tools):
    took, old = {}, win.get_brightness()
    t = timer(tools, took)
    try:
        for i in range(10):
            t("brightness.set", level=40 + i), t("brightness.change", by=10 if i % 2 else -10)
            t("screen.capture"), t("device.battery"), t("clock.get", place=["London", "Tokyo", "USA city", "New York"][i % 4] if i % 4 != 2 else "India"), t("calc.run", expression="square root of 81 plus nine times nine"), t("system.info", about="cpu_use"), t("app.status", name="edge")
            start = time.perf_counter()
            tools["system.info"]["fn"](about="memory")
            took.setdefault("system.info memory", []).append((time.perf_counter() - start) * 1000)
    finally:
        win.set_brightness(old)
    show_times(took)
    print("brightness before", old, "now", win.get_brightness())


COMMANDS = ["pause the music", "next song", "previous song", "play the music", "take a screenshot", "UNDO", "set brightness to 40", "UNDO", "brightness down", "how much battery do I have", "what time is it in London", "what's 15% of 2400", "how much ram do I have", "is chrome running",
            "if the battery is low tell me", "if chrome is running close it otherwise open it", "is notepad running", "if notepad is running close it otherwise open it", "if notepad is running close it otherwise open it"]


def commands(off=False):
    import test_look as look, test_window, try_folder
    old, volume = win.get_brightness(), win.get_volume()

    def make(a):
        try_folder.make(BOX / "files")
        a.starts = [str(BOX / "files")]
        r = a._make(a)
        a.windows.roots = [BOX / "files"]
        test_copies.use_copy(a.windows)
        return r
    tones = None if off else Tones()
    if tones:
        tones.__enter__()
    app = None
    try:
        test_window.nobody()
        app = look.App(BOX, make=make, name="Veronica test")

        def test(h):
            h.until(lambda: app.windows.index and app.windows.index.state("ready"), 20)
            for c in ["turn the screen off"] if off else COMMANDS:
                before, waited, question = len(h.shown()), 0, ""
                if c != "UNDO":
                    h.text(c)
                h.front()
                start = time.perf_counter()
                h.do(app.undo) if c == "UNDO" else h.key(0x0D)
                while not h.do(lambda: not app.busy and not app.waiting and app.idle):
                    if h.do(lambda: app.question is not None):
                        question, begin = h.do(lambda: app.question.text), time.perf_counter()
                        h.type("yes")
                        waited += time.perf_counter() - begin
                    time.sleep(0.01)
                ms = (time.perf_counter() - start - waited) * 1000
                now = {} if off else {"music": {4: "plays", 5: "paused"}.get(tones.status()), "tone": tones.number()}
                note = any(Path(x["path"]).name.lower() == "notepad.exe" for x in win.windows())
                print(json.dumps({"command": c, "ms": round(ms), "asked": question, "said": [x.replace(str(BOX), "...") for x in h.shown()[before:][1:]], **now, "brightness": None if off else win.get_brightness(), "notepad": note}, ensure_ascii=False), flush=True)
                time.sleep(2 if "notepad" in c else 1)
        test_window.with_app(app, test)
    finally:
        test_copies.end_notepad()
        if tones:
            tones.__exit__()
        if app and app.helper:
            app.helper.stop()
        if app and app.windows and app.windows.index:
            app.windows.index.close()
        if not off:                                          # the screen is dark now: nothing touches it
            win.set_brightness(old), win.set_volume(*volume)
            print("brightness before", old, "now", win.get_brightness(), "| volume before", volume, "now", win.get_volume())


def off():
    """The command in the window. Another thread notes 4 times a second: is the display off, is the PC locked, does the PC work? After 20 s the test moves the mouse"""
    import threading
    notes, over = [], threading.Event()

    def look():
        with win.Display() as d:
            while not over.is_set():
                notes.append((time.time(), d.state, win.locked()))
                if any(s == 0 for _, s in d.log) and d.state == 0 and time.time() - next(t for t, s in d.log if s == 0) > 20:
                    win.user32.mouse_event(1, 3, 0, 0, 0)
                time.sleep(0.25)
    t = threading.Thread(target=look, daemon=True)
    t.start()
    try:
        commands(True)
        end = time.time() + 40
        while time.time() < end and (not notes or notes[-1][1] != 1):
            time.sleep(0.25)
        time.sleep(3)
    finally:
        over.set()
    dark = [x for x in notes if x[1] == 0]
    seen = [notes[0]] + [b for a, b in zip(notes, notes[1:]) if a[1:] != b[1:]]
    print("seconds, display (0 off, 1 on, 2 dark), locked:", [(round(t - notes[0][0], 1), s, x) for t, s, x in seen])
    gaps = [b[0] - a[0] for a, b in zip(notes, notes[1:])]
    print(f"the display was off for {dark[-1][0] - dark[0][0]:.0f} s" if dark else "the display was never off", f"| locked: {any(x[2] for x in notes)} | longest moment without work: {max(gaps):.1f} s | display now: {notes[-1][1]}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if (BOX).exists():
        sys.exit("test_real exists already")
    test_files.make()
    try:
        old = win.get_brightness()
    except OSError:
        old = None
    try:
        if "--commands" in sys.argv:
            return commands()
        if "--off" in sys.argv:
            return off()
        build = lambda me: Windows(BOX / "engine", [TOP], me.told.append).tools
        w = World(build, "engine")
        tools = build(w)
        if "--music" in sys.argv:
            music(w, tools)
        elif "--times" in sys.argv:
            times(tools)
        else:
            words(), picture(tools), same(w)
        return count.end() if count.n else 0
    finally:
        if old is not None:
            win.set_brightness(old)
        test_windows.tidy()


if __name__ == "__main__":
    sys.exit(bool(main()))
