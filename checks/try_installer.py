"""python checks/try_installer.py SETUP.exe      Really installs, starts and uninstalls Veronica, with its real folders. ONLY on a computer of GitHub, which is thrown away afterwards"""
import json, os, subprocess, sys, time, winreg
from pathlib import Path

if os.environ.get("GITHUB_ACTIONS") != "true":
    sys.exit("Only on a computer of GitHub: it would delete your real data.")
LOCAL = Path(os.environ["LOCALAPPDATA"])
APP, DATA, COPY = LOCAL / "Programs/Veronica", LOCAL / "Veronica", LOCAL / "Veronica_data_copy_2026-12-01"
n = good = 0


def ok(x, text):
    global n, good
    n, good = n + 1, good + bool(x)
    print("OK   " if x else "WRONG", text, flush=True)


def until(fn, seconds=60):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if fn():
            return True
        time.sleep(0.5)
    return False


def starts():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
            return winreg.QueryValueEx(k, "Veronica")[0]
    except OSError:
        return ""


def install():
    subprocess.run([sys.argv[1], "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], check=True, timeout=180)
    ok((APP / "Veronica.exe").exists(), "installed")


def uninstall(*more):
    subprocess.run([str(next(APP.glob("unins*.exe"))), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", *more], check=True, timeout=180)
    ok(until(lambda: not (APP / "Veronica.exe").exists() and not list(APP.glob("unins*"))), "uninstalled")          # it deletes itself a moment later


def programs():
    r = subprocess.run(["powershell", "-NoProfile", "-Command", "@(Get-CimInstance Win32_Process -Filter \"Name='Veronica.exe'\" | Select-Object ProcessId, CommandLine) | ConvertTo-Json -Compress"], capture_output=True, text=True).stdout.strip()
    x = json.loads(r) if r else []
    return x if isinstance(x, list) else [x]


def start():
    """The program as at sign-in"""
    p = subprocess.Popen([str(APP / "Veronica.exe"), "--hidden"])
    ok(until(lambda: "--hidden" in starts()), f"it starts at sign-in: {starts()}")
    ok(until(lambda: any("--file_index" in (x["CommandLine"] or "") for x in programs())), "the helper of the file index runs")
    loaded = lambda: "onnxruntime" in subprocess.run(["tasklist", "/M", "/FI", f"PID eq {p.pid}"], capture_output=True, text=True, errors="replace").stdout
    ok(until(loaded), "the command model is loaded")
    time.sleep(5)
    ok(p.poll() is None, "it stays open")
    log = DATA / "log.txt"
    text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
    print("   log:", text[-1500:])
    ok("Error" not in text, "no error in the log")
    for x in programs():
        subprocess.run(["taskkill", "/PID", str(x["ProcessId"]), "/F"], capture_output=True)
    ok(until(lambda: not programs()), "ended")
    time.sleep(2)


install()
start()
COPY.mkdir(), (COPY / "old.txt").write_text("old notes")
uninstall()
ok(DATA.exists() and COPY.exists(), "without a yes the data stays")
ok(not (DATA / "sign_in.json").exists() and not starts(), "M7: the start at sign-in is forgotten")
install()
start()                                                      # M7: it looks for the start at sign-in again
uninstall("/DELETEDATA=yes")
ok(until(lambda: not DATA.exists(), 20) and not COPY.exists(), f"L8: after a yes the data and the old copy are gone: {DATA.exists()} {COPY.exists()}")
print(f"installer: {n} checks, {good} passed")
sys.exit(n != good)
