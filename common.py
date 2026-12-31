"""What several files need: safe saving, a time limit for a call, the time rules of later plans, and small spelling mistakes."""
import calendar, hashlib, json, os, sys, threading, time as clock
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo
import convert


def near(a, b):
    """The same word, or a small spelling difference"""
    if a == b:
        return True
    if min(len(a), len(b)) < 4:
        return False
    return convert.one_off(a, b) or min(len(a), len(b)) >= 8 and any(convert.one_off(a[:i] + a[i + 1:], b) for i in range(len(a)))


def steady():
    """Seconds that never jump back and also go on while the computer sleeps. The normal clock of Python stands still then on a Mac, and a question of the evening would still be open in the morning"""
    return clock.clock_gettime(clock.CLOCK_MONOTONIC_RAW) if sys.platform == "darwin" else clock.monotonic()


def limited(fn, seconds):
    """Runs fn in its own thread, so a slow call cannot freeze the engine. Returns (result, error, finished in time)."""
    box = {}

    def work():
        try:
            box["result"] = fn()
        except Exception as e:
            box["error"] = e
    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    end = steady() + seconds
    while thread.is_alive() and (left := end - steady()) > 0:
        thread.join(min(left, 1))                            # short, so that the time of a sleep counts too
    return box.get("result"), box.get("error"), not thread.is_alive()


class Stopped(Exception):
    """Stop, or the time is over. No OSError: shutil would go on with the next file"""


def tree(folder):
    """A fingerprint of a folder: names, sizes and times of all files in it. Another one means that somebody has changed something"""
    out = []
    for top, folders, files in os.walk(folder):
        folders.sort()
        out += [os.path.relpath(os.path.join(top, n), folder) for n in folders]
        for n in sorted(files):
            if n.lower() not in (".ds_store", "desktop.ini", "thumbs.db"):         # Windows and macOS write them by themselves
                s = os.lstat(os.path.join(top, n))
                out.append(f"{os.path.relpath(os.path.join(top, n), folder)}|{s.st_size}|{s.st_mtime_ns}")
    return hashlib.sha1("\n".join(out).encode("utf-8", "surrogatepass")).hexdigest()


def save(path, data, sure=False):
    """First a temporary file, then the real name. A crash never leaves half a file. sure: wait until it is really on the disk, also for a power cut"""
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, default=str, ensure_ascii=False)
        if sure:
            f.flush()
            os.fsync(f.fileno())
    for i in range(5):
        try:
            return tmp.replace(path)
        except PermissionError:                             # another program, for example a virus scanner, reads it just now
            if i == 4:
                raise
            clock.sleep(0.02 * (i + 1))


def load(path):
    """The saved data, or None if the file can't be read"""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))      # sig: Notepad can put a hidden mark at the start
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def schedule_errors(s):
    if not isinstance(s, dict) or ("at" in s) == ("repeat" in s):
        return ["the schedule needs 'at' or 'repeat'"]
    errors = [f"schedule: unknown field '{k}'" for k in s if k not in ("at", "repeat", "time", "timezone", "days", "day", "until", "late_ok_minutes", "every", "from")]
    if not isinstance(s.get("late_ok_minutes", 15), int):
        errors.append("schedule: late_ok_minutes must be a number")
    try:
        if "at" in s:
            return errors + ([] if datetime.fromisoformat(s["at"]).tzinfo else ["schedule: 'at' needs an offset like +05:30"])
        if s["repeat"] == "hourly":
            fine = type(s["every"]) is int and 1 <= s["every"] <= 12 and datetime.fromisoformat(s["from"]).tzinfo
            return errors + ([] if fine else ["schedule: only every 1 to 12 hours"])
        time.fromisoformat(s["time"]), ZoneInfo(s["timezone"]), date.fromisoformat(s.get("until", "2000-01-01"))
    except (KeyError, ValueError, TypeError) as e:
        return errors + [f"schedule: {e!r}"]
    fits = {"daily": True, "weekly": bool(s.get("days")) and set(s.get("days") or []) <= set(DAYS), "monthly": s.get("day") in range(1, 32)}
    return errors + ([] if fits.get(s["repeat"]) else ["schedule: repeat, days or day is wrong"])


def next_time(s, after):
    """The first moment later than `after`, or None."""
    if "at" in s:
        at = datetime.fromisoformat(s["at"])
        return at if at > after else None
    if s["repeat"] == "hourly":                             # "every" hours after "from", again and again
        first, step = datetime.fromisoformat(s["from"]), timedelta(hours=s["every"])
        return first + step * (max(0, (after - first) // step) + 1)
    zone = ZoneInfo(s["timezone"])
    today = after.astimezone(zone).date()
    for day in [today + timedelta(days=i) for i in range(64)]:
        if "until" in s and day > date.fromisoformat(s["until"]):
            return None
        last = calendar.monthrange(day.year, day.month)[1]  # day 31 = the last day of a shorter month
        fits = {"daily": True, "weekly": DAYS[day.weekday()] in s.get("days", []), "monthly": day.day == min(s.get("day", 1), last)}
        run = datetime.combine(day, time.fromisoformat(s["time"]), zone)
        if fits[s["repeat"]] and run > after:
            return run
