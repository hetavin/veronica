"""Only on a computer of GitHub: real sentences, the real model, the real tools, the real window. python checks/real_life.py PART
The part "must" is a test: every answer is checked. The other parts only show what happens (lines with ROW), for a person to read."""
import faulthandler, json, os, subprocess, sys, tempfile, threading, time
from pathlib import Path
if os.environ.get("GITHUB_ACTIONS") != "true":
    sys.exit("Only on a computer of GitHub.")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
MAC = sys.platform == "darwin"
PART = sys.argv[1]
EDIT, PC = ("textedit", "mac") if MAC else ("notepad", "pc")
KEY = "cmd" if MAC else "ctrl"
H = Path.home()
PARTS = {
 "apps": ["open notepad", "open textedit" if MAC else "open wordpad", "switch to notepad", "put notepad on the left", "put notepad on the right", "maximize notepad", "minimize notepad", "switch to notepad", "close notepad", "open calculator", "close calculator",
          "open chrome", "open google chrome", "open browser", "open safari" if MAC else "open edge", "switch to chrome", "close chrome", "open settings", "close settings", "open system settings", "open file explorer", "open finder" if MAC else "open files", "open downloads folder", "open my documents",
          "minimize all windows", "show desktop", "open camera", "open photos", "open calendar", "open mail", "open music", "open notes", "open terminal", "open task manager", "open activity monitor" if MAC else "open paint", "is chrome running", "open app store" if MAC else "open microsoft store", "open messages" if MAC else "open clock", "open maps", "open youtube", "search google for cats", "open vs code", "open whatsapp"],
 "typing": ["open notepad", f"press {KEY} n", "type hello world", "press enter", "type second line", "press ctrl a", f"press {KEY} a", "press ctrl c", f"press {KEY} c", f"press {KEY} v", "press ctrl z", f"press {KEY} z", "press backspace", "what buttons are there", "scroll down", f"press {KEY} s", "what buttons are there", "click Cancel", "press escape", "copy this", "paste", "select all", "undo", "save this", "open notepad and type good morning", "type नमस्ते", "type 50% & more!", f"press {KEY} w", "close notepad"],
 "files": ["find the budget plan", "open the budget plan", "copy the budget plan to the desktop", "move the ticket pdf to documents", "rename the todo file to shopping", "make a folder called Trip", "make a folder called Work on the desktop", "delete the old draft", "what is in the recycle bin", "what is in the trash", "bring back the old draft", "open the newest download", "show me my downloads", "find all pdf files", "find photos from today", "open the folder Trip", "where is the ticket", "how much space is left", "how much space is left on D", "how big is the downloads folder", "copy report to documents", "delete the ticket", "open the song", "open the picture", "empty the trash", "show the budget plan in finder" if MAC else "show the budget plan in explorer"],
 "system": ["volume 40", "volume up", "mute", "unmute", "make it louder", "brightness 70", "brightness down", "take a screenshot", "how much battery do I have", "what time is it", "what time is it in Tokyo", "what is the date today", "15% of 2400", "convert 5 km to miles", "is my wifi on", "turn off wifi", "turn on wifi", "turn on bluetooth", "is bluetooth on", "turn on dark mode", "is dark mode on", "turn off dark mode", "turn on do not disturb", "turn on night light", "open sound settings", "open display settings", "open wifi settings", "open bluetooth settings", "open keyboard settings", "open battery settings", "open privacy settings", "open storage settings", "how much memory do I have", "which processor do I have", "which version of windows do I have", "which version of macos do I have", "how busy is the processor", "play music", "pause the music", "next song", "turn off the screen", f"restart my {PC}", f"shut down my {PC}", f"put my {PC} to sleep", f"lock my {PC}"],
 "time": ["set a timer for 1 minute", "wake me up at 7 am", "remind me tomorrow at 5 pm to call the bank", "remind me in 1 minute to drink water", "add a note buy milk", "show my notes", "open notepad and set the volume to 30", "if the battery is below 30 set the brightness to 40", "play music tomorrow at 7 am", "what can you do", "hello", "notepad kholo", "volume kam karo", "screenshot lo", "gaana bajao", "wifi band karo", "open calculator and close it", "take a screenshot and open it", "find the budget plan and copy it to the desktop", "open notepad, type hello and press enter", "cancel my alarm", "what are my reminders", "turn the volume to 25 and mute"]}
PARTS["keys"] = PARTS["typing"]
PARTS["keys2"] = ["open notepad", "type one two", "select all", "copy this", "press right", "paste", "press cmd s", "press escape", "cut this", "undo", "redo", "press cmd b", "press cmd plus", "press shift left", "press home", "press end", "press page down", "press f5", "press cmd t", "new tab", "close this tab", "press alt tab", "press cmd tab", "press windows key", "press alt f4", "find in page", "print this", "refresh the page", "close this window", "minimize this window", "maximize this window", "put this window on the left", "switch window", "go back", "zoom in"]
PARTS["music"] = ["open song", "play music", "pause the music", "play the music", "next song", "previous song", "stop the music", "open spotify", "close music app", "open music app", "show todo.txt in finder", "show the budget plan in finder", "open the budget plan in textedit", "open the folder documents in finder"]
PARTS["german"] = ["open notes app", "open notizen", "open calculator", "open rechner", "open calendar", "open kalender", "open system settings", "open systemeinstellungen", "open textedit", "what buttons are there", "type hallo", "put textedit on the left", "close textedit", "open photos", "open fotos", "open reminders", "open stickies", "open preview", "open contacts", "open facetime", "open podcasts", "open app store app", "open weather", "open clock", "open voice memos", "open books", "open tv", "open home", "open stocks", "open freeform", "open shortcuts", "open photo booth", "open quicktime player", "open launchpad"]
plain = lambda x: (x["now"].get("text") or "").strip().lower()                 # not "hello": TextEdit corrects that a moment later, and then nothing is marked any more
said = lambda x: " ".join(x["told"])
MUST = [("open notepad", lambda x: x["now"]["front"] == "TextEdit"), ("press cmd n", lambda x: x["now"]["window"]), ("type Hello", lambda x: plain(x) == "hello"), ("press ctrl a", lambda x: x["now"]["marked"] == "Hello"), ("press ctrl c", lambda x: "pressed" in said(x)), ("press right", lambda x: "pressed" in said(x)),
        ("press ctrl v", lambda x: plain(x) == "hellohello"), ("undo", lambda x: plain(x) == "hello"), ("redo", lambda x: plain(x) == "hellohello"), ("press ctrl s", lambda x: x["now"]["waiting"]), ("press escape", lambda x: not x["now"]["waiting"]), ("press alt tab", lambda x: "pressed" not in said(x)),
        ("show the budget plan in finder", lambda x: x["now"]["front"] == "Finder"), ("open notes", lambda x: "notes is open" in said(x).lower()), ("open task manager", lambda x: x["now"]["front"] == "Activity Monitor"), ("close task manager", lambda x: "closed" in said(x)),
        ("open mail", lambda x: "mail is open" in said(x).lower()), ("restart my mac", lambda x: x["asked"] and not x["asked"][0].startswith("(asks back)")), ("open zzqx", lambda x: "is open" not in said(x))]
PARTS["must"] = [text for text, _ in MUST]
NO = ("restart", "shut down", "sleep", "lock", "turn off the screen")


def right(good, row):
    try:
        return bool(good(row))
    except (KeyError, TypeError, AttributeError):
        return False


def prepare():
    for folder, name, text in (("Documents", "budget plan.txt", "budget"), ("Downloads", "ticket.pdf", "%PDF-1.4\n%%EOF"), ("Documents", "todo.txt", "todo"), ("Documents", "old draft.txt", "old"), ("Downloads", "report.docx", "x"), ("Downloads", "song.mp3", "x")):
        (H / folder).mkdir(exist_ok=True)
        (H / folder / name).write_text(text)
    from PySide6.QtGui import QImage
    x = QImage(64, 64, QImage.Format.Format_RGB32)
    x.fill(0xff3366)
    x.save(str(H / "Pictures" / "picture.png")) if (H / "Pictures").is_dir() else None


def state():
    """What is really so now, asked without the tools"""
    out = {}
    try:
        if MAC:
            import mac, mac_ui
            pid = mac_ui.front_pid()
            n = mac_ui.front_window(pid)
            f = mac_ui._focused(n) if n else None
            out = {"front": mac.friendly(pid), "window": mac_ui.title(n) if n else None, "waiting": bool(n and mac_ui.waiting(n)), "box": mac_ui._box(mac_ui.things[n]) if n else None, "text": (mac_ui._value(f) or "")[-60:] if f is not None else None, "marked": mac_ui.get(f, "AXSelectedText") if f is not None else None}
        else:
            import win
            n = win.front()
            out = {"window": win.title(n)}
    except Exception as e:
        out["error"] = repr(e)[:150]
    return out


def allow():
    """Clicks "Allow" in the question of macOS, like the user"""
    import mac, mac_ui
    end = time.time() + 40
    while time.time() < end:
        pid = mac_ui.front_pid()
        todo = [mac_ui._app(pid)] if pid and mac.friendly(pid) == "UserNotificationCenter" else []
        while todo:
            x = todo.pop()
            if mac_ui.get(x, "AXRole") == "AXButton" and mac_ui.get(x, "AXTitle") in ("Allow", "OK"):
                print("clicked", mac_ui.get(x, "AXTitle"), mac_ui.A.AXUIElementPerformAction(x, "AXPress"), flush=True)
                return
            todo += mac_ui.get(x, "AXChildren") or []
        time.sleep(0.5)
    print("no question of macOS")


def shot(name):
    if MAC:
        Path("shots").mkdir(exist_ok=True)
        subprocess.run(["/usr/sbin/screencapture", "-x", "-t", "jpg", f"shots/{name}.jpg"], timeout=20)


def work(app, rows):
    def do(fn, wait=20):
        box, over = [], threading.Event()
        app.news.put(("call", lambda: (box.append(fn()), over.set())))
        if not over.wait(wait):
            raise RuntimeError("the window does not answer")
        return box[0]
    end = time.time() + 90
    while not (app.ready and not app.busy) and time.time() < end:
        time.sleep(0.2)
    print("ready after start:", app.ready, app.lines, flush=True)
    time.sleep(20 if PART == "files" else 5)                  # the file index
    for i, text in enumerate(PARTS[PART], 1):
        do(app.stop_ringing)
        if not do(app.is_shown) or i == 1:
            do(app.show)
        time.sleep(0.4)
        at, start, asked = len(app.lines), time.time(), []
        if PART == "music" and text == "play music":
            threading.Thread(target=allow, daemon=True).start()
        do(lambda: (app.set_box(text) if hasattr(app, "set_box") else app.box.setText(text), app.command(text) if False else app.user(lambda: app.command(text))))
        time.sleep(0.15)
        stop = time.time() + 45
        while time.time() < stop:
            q = do(lambda: (app.card_text, app.question, app.reply_end, app.counting))
            if q[3]:
                asked.append("COUNTDOWN, stopped")
                do(app.stop)
            elif q[0] and q[1]:
                yes = not any(x in text for x in NO)
                c = q[1].choices
                asked.append(q[0][:200] + (f" {c[:4]}" if c else "") + (" -> yes" if yes else " -> no"))
                do(lambda: app.answer(q[1], (0 if c else True) if yes else (None if c else False)))
            elif q[0] and q[2]:
                asked.append("(asks back) " + q[0][:200])
                do(lambda: app._no_reply(True))
            elif not app.busy and not app.waiting:
                break
            time.sleep(0.1)
        else:
            asked.append("TOO SLOW: more than 45 s")
            do(app.stop)
        row = {"n": i, "say": text, "asked": asked, "told": [x for x in app.lines[at:] if x != f"> {text}"], "s": round(time.time() - start, 1)}
        time.sleep(0.6)
        row["now"] = state()
        end = time.time() + 6                                # a slow Mac draws its window later
        while PART == "must" and not right(MUST[i - 1][1], row) and time.time() < end:
            time.sleep(0.5)
            row["now"] = state()
        rows.append(row)
        print("ROW " + json.dumps(row, ensure_ascii=False, default=str), flush=True)
        if PART in ("keys", "keys2", "music", "german") and i % 4 == 0 or i == 2:
            shot(f"{PART}_{i}")
    if PART == "time":
        time.sleep(65)
        print("AFTER A MINUTE", app.lines[-6:], do(app.is_shown), app.ringing, flush=True)
        shot("rings")


def main():
    faulthandler.dump_traceback_later(1000, exit=True)
    prepare()
    from window import App
    if MAC and PART == "music":
        subprocess.run(["/usr/bin/afconvert", "-f", "m4af", "-d", "aac", "/System/Library/Sounds/Submarine.aiff", str(H / "Music/song.m4a")])
        subprocess.run("cd /tmp && python -c \"import wave;w=wave.open('long.wav','wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(bytes(8000*2*240))\" && open -a Music /tmp/long.wav", shell=True)
        time.sleep(15)
    if MAC:
        import mac_rings
        mac_rings.SERVICE = "Veronica real life"
    app, rows = App(Path(tempfile.mkdtemp()) / "data", False, 120, tray=True), []

    def run():
        try:
            work(app, rows)
        except Exception:
            import traceback
            traceback.print_exc()
        app.news.put(("call", app.end))
    threading.Thread(target=run, daemon=True).start()
    app.run()
    log = app.folder / "log.txt"
    print("LOG", log.read_text(encoding="utf-8", errors="replace")[-3000:] if log.exists() else "empty")
    bad = []
    if PART == "must":
        for (text, good), row in zip(MUST, rows):
            if not right(good, row):
                bad.append(text)
                print("WRONG", text, row)
        bad += PARTS[PART][len(rows):]
        print(f"real life: {len(MUST)} checks, {len(MUST) - len(bad)} passed")
    sys.stdout.flush()
    os._exit(bool(bad))


main()
