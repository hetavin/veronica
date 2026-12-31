"""The local log: data/log.txt, only on this PC. One line for each unexpected error: the time, the version, where it was, which kind of error.
Never the text of an error: it can hold typed words, names of files or what is in them.
    start(folder)      before that nothing is written     error(where, e)     line(text): only fixed words and numbers"""
import sys, threading, time
from datetime import datetime
from pathlib import Path

NUMBER, BUILD = "0.1.0", "pre-released"                      # what the user sees
COUNT = 2                                                    # only for Windows and macOS, they want a number: one more for every installer that a person gets
VERSION = f"{NUMBER} build {BUILD}"                          # in the title, in Settings, in every saved command and in the log
HERE, MOST = str(Path(__file__).resolve().parent).lower(), 500_000       # MOST: bytes. Then the older half goes
file, one, last = None, threading.Lock(), {}                # last: {a line: when it was written}. The same error every second is one line in 10 minutes


def start(folder):
    global file
    file = Path(folder) / "log.txt"
    last.clear()


def place(e):
    """"engine.py 512 < runner.py 170": the last 3 places in the code of Veronica, the newest first"""
    out, t = [], e.__traceback__
    while t:
        f = Path(t.tb_frame.f_code.co_filename)
        if str(f.parent).lower() == HERE or str(f.parent) == ".":             # ".": in the installed program
            out.append(f"{f.name} {t.tb_lineno}")
        t = t.tb_next
    return " < ".join(out[-3:][::-1])


def error(where, e):
    number = getattr(e, "winerror", None) or getattr(e, "errno", None)
    line(f"{where}: {type(e).__name__}{f' {number}' if type(number) is int else ''}{', ' + place(e) if place(e) else ''}")


def line(text):
    """Never raises: a log that does not work must not stop anything"""
    if not file:
        return
    try:
        with one:
            now = time.monotonic()
            if now - last.get(text, -601) < 600:
                return
            last[text] = now
            file.parent.mkdir(parents=True, exist_ok=True)
            if file.exists() and file.stat().st_size > MOST:
                file.write_bytes(file.read_bytes()[-MOST // 2:].partition(b"\n")[2])
            with open(file, "a", encoding="utf-8") as f:
                f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {VERSION} {text}\n")
    except OSError:
        pass


def catch_all():
    """Also what nobody has caught, in every thread"""
    sys.excepthook = lambda kind, e, _: error("the program", e)
    threading.excepthook = lambda x: x.exc_value and error("a thread", x.exc_value)
