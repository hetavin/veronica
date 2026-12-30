"""The pages of the Windows settings, with the real command model. Files only in an own test folder, which is deleted at the end.
python test_pages.py            quiet: many sentences for each page -> which page would open? Nothing opens
python test_pages.py --real     opens each page two times in the real Settings and reads from the window which page is there. About 90 s. Not if Settings is already open"""
import os, sys
os.environ.setdefault("MINDSYNC_TEST", "_pages")
import shutil, time
from collections import Counter
from viper_nlu import CommandModel
from check_tools import TOOLS
from test_count import Count
from translate import Translator

count = Count("pages")
ok = count.ok
# page: (what a user calls it, the title that Windows 11 shows, in English)
PAGES = {
    "accounts": (["accounts", "account"], ["Your info", "Accounts"]), "apps": (["apps", "installed apps"], ["Installed apps"]), "battery": (["battery"], ["Power & battery"]),
    "bluetooth": (["bluetooth"], ["Devices", "Bluetooth & devices"]), "camera": (["camera"], ["Camera"]), "date_time": (["date and time", "time"], ["Date & time"]),
    "display": (["display", "screen"], ["Display"]), "keyboard": (["keyboard", "typing"], ["Typing"]), "language": (["language"], ["Language & region"]),
    "microphone": (["microphone", "mic"], ["Microphone"]), "mouse": (["mouse"], ["Mouse"]), "network": (["network", "wifi", "internet"], ["Network & internet"]),
    "notifications": (["notification", "notifications"], ["Notifications"]), "power": (["power", "sleep"], ["Power & battery"]), "printer": (["printer", "printers"], ["Printers & scanners"]),
    "privacy": (["privacy"], ["Privacy & security"]), "sound": (["sound", "audio", "volume"], ["Sound"]), "storage": (["storage"], ["Storage"]),
    "updates": (["update", "windows update"], ["Windows Update"]), "wallpaper": (["wallpaper", "background"], ["Background"])}
FORMS = ["open {} settings", "open the {} settings", "show me the {} settings", "go to {} settings", "open settings for {}", "{} settings", "please open {} settings", "can you open the {} settings"]
MISSING = ["focus", "nearby sharing", "contrast themes", "accessibility", "power and battery"]         # pages in Windows that the list does not have, or have another name. Only shown


def answer(r):
    if r["kind"] == "plan":
        return "+".join(f"{s['tool']}:{s['args'].get('page', '')}" if s["tool"] == "settings.open" else f"{s['tool']} {s['args']}" for s in r["plan"]["steps"])
    return r["kind"] + ": " + (r.get("question") or r["say"])


def sentences():
    ok(set(PAGES) == set(TOOLS["settings.open"]["inputs"]["page"]["values"]), "this test knows all pages")
    t, kinds, first = Translator(CommandModel()), Counter(), Counter()
    for page, (names, _) in PAGES.items():
        for name in names:
            wrong = []
            for form in FORMS:
                got = answer(t.start(form.format(name)))
                good = got == f"settings.open:{page}"
                kind = "right" if good else "asks" if got.startswith("question") else "says no" if got.startswith("nothing") else "WRONG PAGE OR ACTION"
                kinds[kind] += 1
                if not good:
                    wrong.append(f"{form.format(name)} -> {got}")
                if form == FORMS[0]:
                    first[kind] += 1
                asks = got == "question: Did you mean: open the " + page.replace("_", " and ") + " settings?"          # also fine: it asks for the right page
                ok(good or asks, wrong[-1] if wrong else "")
    print(f"   all sentences: {dict(kinds)}\n   \"open ... settings\": {dict(first)}")
    for c in ["open settings", "open the settings", "settings", "open windows settings"] + [f"open {m} settings" for m in MISSING]:
        print(f"   only shown: {c} -> {answer(t.start(c))}")


def real():
    import test_copies, ui
    from runner import Runner
    from windows_tools import Windows
    test_copies.guard()
    from test_settings import close_settings, settings_window
    if settings_window():
        return ok(False, "Settings is already open. Please close it first, this test does not touch your window")
    box = test_copies.BOX
    asked, w = [], Windows(box / "engine", [box], lambda text: None)
    r = Runner(CommandModel(), box / "engine", lambda q: asked.append(q["question"]) or False, tools=w.tools, front=lambda: None)
    test_copies.ALLOW.add("settings")

    def seen(titles, seconds=8):
        """The names in the window until one of the titles is there"""
        end, last = time.time() + seconds, []
        while time.time() < end:
            hwnd = settings_window()
            try:
                last = title(ui, hwnd) if hwnd else []
            except Exception as e:                          # the page is just changing
                last = [type(e).__name__]
            if last and last[-1] in titles:
                return True, last
            time.sleep(0.2)
        return False, last
    try:
        for turn in (1, 2):
            for page, (names, titles) in (PAGES.items() if turn == 1 else reversed(PAGES.items())):
                begin = time.time()
                a = r.command(f"open {names[0]} settings")
                if a["kind"] == "question":
                    print(f"   it asks first: {a['question']}")
                    a = r.reply("yes")
                good, last = seen(titles) if a["kind"] == "done" else (False, a["say"])
                ok(a["kind"] == "done" and good, f"open {names[0]} settings: {a['kind']}, wanted {titles}, the window shows {last}")
                if turn == 1:
                    print(f"   open {names[0]} settings -> {last} in {time.time() - begin:.1f} s")
        ok(not asked, f"it asked: {asked}")
    finally:
        test_copies.ALLOW.clear()
        close_settings()
    time.sleep(1.5)
    ok(not settings_window(), "Settings is closed again")
    shutil.rmtree(box, ignore_errors=True)


def title(ui, hwnd):
    """The path at the top of the page: ["System", "Sound"]. It comes after the list on the left, each part as a button with the same text in it. Nothing else of the window is kept, there is also the name of the user"""
    with ui._Tree(hwnd) as things:
        x = [(kind, name) for _, kind, name, _, off in things if name and not off]
    try:
        at, out = x.index((50007, "Windows Update")) + 1, []
    except ValueError:
        return []
    while x[at:at + 2] and x[at][0] in (50000, 50020) and (x[at + 1:at + 2] == [(50020, x[at][1])] or x[at][0] == 50020 and not out):
        out.append(x[at][1])
        at += 1 + (x[at][0] == 50000)
    return out


if __name__ == "__main__":
    real() if "--real" in sys.argv else sentences()
    sys.exit(bool(count.end()))
