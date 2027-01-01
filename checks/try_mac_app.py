"""Only on a Mac of GitHub: the real app, used like a person does: dmg, Applications, open, the keys, commands. python checks/try_mac_app.py FILE.dmg [restart]
It ends with an error if the app is not alive after a shortcut with a letter."""
import json, os, plistlib, subprocess, sys, time
from pathlib import Path
if os.environ.get("GITHUB_ACTIONS") != "true":
    sys.exit("Only on a Mac of GitHub.")
import Quartz as Q
import ApplicationServices as A
OUT = Path("out"); OUT.mkdir(exist_ok=True)
sh = lambda *a, t=60: (lambda r: (r.stdout + r.stderr).strip())(subprocess.run(a, capture_output=True, text=True, timeout=t))


def shot(name):
    sh("/usr/sbin/screencapture", "-x", "-t", "jpg", f"out/{name}.jpg")


def windows(screen=True):
    every = Q.CGWindowListCopyWindowInfo(Q.kCGWindowListOptionOnScreenOnly if screen else Q.kCGWindowListOptionAll, 0)
    return [(w["kCGWindowOwnerName"], w.get("kCGWindowName"), w["kCGWindowLayer"], [round(v) for v in w["kCGWindowBounds"].values()], w.get("kCGWindowAlpha")) for w in every]


def mine(screen=True):
    return [w for w in windows(screen) if w[0] == "Veronica" and w[3][2] > 60 and w[3][3] > 30 or w[0] == "Veronica" and w[2] not in (25,)]


def key(code, flags=0, text=None):
    for down in (True, False):
        e = Q.CGEventCreateKeyboardEvent(None, code, down)
        if text:
            Q.CGEventKeyboardSetUnicodeString(e, len(text), text)
        Q.CGEventSetFlags(e, flags)
        Q.CGEventPost(Q.kCGHIDEventTap, e)
        time.sleep(0.03)


HOT = Q.kCGEventFlagMaskControl | Q.kCGEventFlagMaskAlternate
def hot():
    key(49, HOT)


def say(text, name, wait=6):
    for c in text:
        key(0, 0, c)
    time.sleep(0.3); shot(name + "_typed")
    key(36); time.sleep(wait); shot(name)
    print(f"{name}: after '{text}': windows {mine()}", flush=True)


print("screen", sh("/usr/sbin/system_profiler", "SPDisplaysDataType")[-500:])
dmg = sys.argv[1]
print(sh("/usr/bin/xattr", "-w", "com.apple.quarantine", "0081;00000000;Safari;", dmg))
print(sh("/usr/bin/hdiutil", "attach", "-nobrowse", "-mountpoint", "/tmp/v", dmg)[-200:])
shot("dmg")
print("copy", sh("/usr/bin/ditto", "/tmp/v/Veronica.app", "/Applications/Veronica.app", t=200))
print("gatekeeper:", sh("/usr/sbin/spctl", "-a", "-vv", "/Applications/Veronica.app"))
print("signature:", sh("/usr/bin/codesign", "-dv", "--entitlements", "-", "/Applications/Veronica.app"))
print("quarantine:", sh("/usr/bin/xattr", "-l", "/Applications/Veronica.app"))
print(sh("/usr/bin/xattr", "-dr", "com.apple.quarantine", "/Applications/Veronica.app"))      # what "Open Anyway" allows
for d, n in (("Documents", "budget plan.txt"), ("Desktop", "todo.txt"), ("Downloads", "ticket.txt")):
    (Path.home() / d).mkdir(exist_ok=True); (Path.home() / d / n).write_text("x")
t = time.time(); print("open", sh("/usr/bin/open", "/Applications/Veronica.app"))
for i in range(60):
    if mine():
        break
    time.sleep(0.5)
print("first window after", round(time.time() - t, 1), "s:", mine(), "all:", [w for w in windows() if w[2] != 24][:25], flush=True)
time.sleep(1); shot("start_1")
time.sleep(12); shot("start_13s")
print("dialogs:", [w for w in windows() if w[0] in ("UserNotificationCenter", "universalAccessAuthWarn", "SecurityAgent", "CoreServicesUIAgent", "System Settings", "Notification Center")], flush=True)
print("is it alive:", sh("/usr/bin/pgrep", "-fl", "Veronica"))
if not mine():
    hot(); time.sleep(1.5)
print("before the command:", mine())
say("open textedit", "cmd_open", 7)
print("front app:", sh("/usr/bin/osascript", "-e", 'tell application "System Events" to name of first process whose frontmost is true'))
dbs = [str(Path.home() / "Library/Application Support/com.apple.TCC/TCC.db"), "/Library/Application Support/com.apple.TCC/TCC.db"]
def again(wait=9):
    time.sleep(wait)
    if not mine():
        hot(); time.sleep(1.5)
alive = lambda: sh("/usr/bin/pgrep", "-f", "MacOS/Veronica$") or "GONE"
again(); say("type hello", "no_right", 5); print("without the right:", alive())
print("give the right:", sh("sudo", "sqlite3", dbs[1], "insert or replace into access (service,client,client_type,auth_value,auth_reason,auth_version) values ('kTCCServiceAccessibility','io.github.hetavin.veronica',0,2,3,1)"))
sh("sudo", "pkill", "-9", "tccd"); time.sleep(3)
sh("/usr/bin/pkill", "-f", "universalAccessAuthWarn")
print(sh("sudo", "sqlite3", dbs[1], "select service,client,auth_value from access where client like '%eronica%'"))
for text, name in (("open textedit", "a1"), ("type hello", "a2"), ("put textedit on the left", "a3"), ("press enter", "a4")):
    again(); say(text, name, 5); print("   alive:", alive(), flush=True)
pid = alive()
if "GONE" not in pid and sys.argv[2:] == ["restart"]:
    print("now with a new start"); sh("/usr/bin/pkill", "-f", "MacOS/Veronica"); time.sleep(2); sh("/usr/bin/open", "/Applications/Veronica.app"); time.sleep(12)
    again(1); say("type hello", "a5", 5)
again(); say("press ctrl a", "crash", 6); print("AFTER 'press ctrl a':", alive(), flush=True)
time.sleep(12)
print("crash reports:", sh("/bin/bash", "-c", "ls -t ~/Library/Logs/DiagnosticReports | head"))
for f in sorted((Path.home() / "Library/Logs/DiagnosticReports").glob("Veronica*")):
    t = f.read_text(errors="replace"); x = json.loads(t[t.index("\n"):])
    th = x["threads"][x["faultingThread"]]
    print(f.name, x["exception"], x.get("asi"), "thread", x["faultingThread"], th.get("queue"), [(y.get("symbol"), x["usedImages"][y["imageIndex"]].get("name")) for y in th["frames"][:14]])
print("does it start again by itself:", alive())
sys.exit("GONE" in alive())
