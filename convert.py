"""Time words of the user -> an exact time for the engine. when.py does the English part (copied from NLU/understand, not changed).
This file only puts Hinglish, number words and "half past six" into words that when.py knows, and never guesses: everything unclear becomes a question.

    schedule("tomorrow at 8 pm", now, zone)  -> ({"at": "2026-12-29T20:00:00+05:30"}, None)
    schedule("tomorrow at 7", now, zone)     -> (None, "In the morning or in the evening?")
    seconds("dedh ghanta")                   -> (5400, None)"""
import ctypes, re, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import when

AMPM, EXACTLY = "In the morning or in the evening?", "At what time exactly? For example: 7 pm."
FULL = "When exactly? For example: tomorrow at 8 pm."
LONG = "How long? For example: 10 minutes."
OVER = "This time is already over. When should I do it?"
REPEAT = "I can only repeat something every 1 to 12 hours, every day, every week or every month. When should I do it?"
TOO_OFTEN = "too often"                                      # no question: the translator says that there is no tool for it
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
NUMBER = {w: i for i, w in enumerate(ONES)} | {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "panch": 5, "paanch": 5,
          "chhe": 6, "che": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10, "gyarah": 11, "barah": 12, "pandrah": 15, "bees": 20, "tees": 30}
WORD = {"kal": "tomorrow", "tmrw": "tomorrow", "aaj": "today", "parso": "day after tomorrow", "subah": "morning", "savere": "morning", "dopahar": "afternoon", "shaam": "evening", "sham": "evening", "raat": "night",
        "roz": "every day", "rozana": "every day", "everyday": "every day", "daily": "every day", "har": "every", "each": "every", "din": "day", "mahine": "month", "first": "1st", "weekdays": "every weekday",
        "somvar": "monday", "somwar": "monday", "mangalvar": "tuesday", "budhvar": "wednesday", "guruvar": "thursday", "shukravar": "friday", "shanivar": "saturday", "ravivar": "sunday", "itvar": "sunday",
        "ghanta": "hour", "ghante": "hour", "hours": "hour", "hr": "hour", "hrs": "hour", "minutes": "minute", "min": "minute", "mins": "minute", "seconds": "second", "sec": "second", "secs": "second", "days": "day",
        "baad": "after", "mein": "in", "me": "in", "ke": "", "ko": "", "ka": "", "oclock": "baje"}
KNOWN = {*when.DAYS, "weekday", "morning", "noon", "afternoon", "evening", "night", "midnight", "tonight", "tomorrow", "today", "every", "day", "month", "hour", "minute", "second", "half", "quarter", "past", "to", "an", "a", "and",
         "of", "the", "in", "at", "on", "after", "this", "am", "pm", "baje", "saade", "sadhe", "sava", "paune", "aadha", "aadhe", "dedh", "dhai", "january", "february", "march", "april", "may", "june", "july", "august",
         "september", "october", "november", "december", *when.MONTHS, "for", "next", "week", "from", "now", "later"}
SPELL = sorted(w for w in KNOWN | set(WORD) if len(w) >= 5)                  # no numbers: a wrong number is worse than a question
SECONDS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}


def one_off(a, b):
    """At most one letter is missing, too much or different, or two letters are swapped"""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return a[i + 1:] == b[i + 1:] or a[i:] == b[i + 1:] or a[i + 1:] == b[i:] or a[i:i + 2] == b[i:i + 2][::-1] and a[i + 2:] == b[i + 2:]


def simple(text):
    """The words in plain English with digits, or None if a word is unknown"""
    t = re.sub(r"\b([ap])\.\s?m\b\.?", r"\1m", text.lower()).replace("o'clock", "oclock")
    if re.search(r"\d\s*/\s*\d", t):                        # "15/10": a day and a month, or the other way round? never guess
        return None
    t = re.sub(r"\b(\d{1,2})\.(\d{2})(?=\s*(?:[ap]m|baje)\b)", r"\1:\2", t)       # "7.30 pm"
    many = rf"\b((?:on|every) )?({'|'.join(when.DAYS)})s\b"   # "on mondays" is every monday
    if re.search(many, t):
        first = [] if re.search(r"\bevery\b", re.sub(many, " ", t)) else ["every "]
        t = re.sub(many, lambda m: (first.pop() if first else "") + m[2], t)
    t = re.sub(r"(\d)([a-z])", lambda m: m[0] if re.match(r"\d(st|nd|rd|th)\b", t[m.start():]) else m[1] + " " + m[2], t)
    out = []
    for w in re.findall(r"\d{1,2}:\d{2}|\d+(?:st|nd|rd|th)|\d+(?:\.\d+)?|[^\W\d_]+", t):
        if not w[0].isdigit() and w not in KNOWN and w not in WORD and w not in NUMBER:
            near = set() if any(len(w) >= 5 and one_off(w, k) for k in NUMBER if len(k) >= 5) else {WORD.get(k, k) for k in SPELL if len(w) >= 5 and one_off(w, k)}
            if len(near) != 1:
                return None
            w = near.pop()
        out.append(str(NUMBER[w]) if w in NUMBER else WORD.get(w, w))
    return " ".join(" ".join(out).split())


def length(t):
    """The seconds in "2 hour and 30 minute", or None"""
    t = re.sub(r"^(in|after|for) |( from now| later| after| in)$", "", t)
    t = re.sub(r"\b(a )?quarter of an? hour\b", "15 minute", t)
    t = re.sub(r"\b(half an?|aadha|aadhe) (hour|minute)\b", lambda m: "30 minute" if m[2] == "hour" else "30 second", t)
    t = re.sub(r"\bdedh hour\b", "90 minute", t)
    t = re.sub(r"\bdhai hour\b", "150 minute", t)
    t = re.sub(r"\b(an?|\d+) hour and a half\b", lambda m: f"{(1 if m[1][0] == 'a' else int(m[1])) * 60 + 30} minute", t)
    if not re.fullmatch(r"(?:an?|\d+(?:\.\d+)?) (?:second|minute|hour|day)(?: (?:and )?\d+ (?:second|minute))*", t):
        return None
    return int(sum((1 if n[0] == "a" else float(n)) * SECONDS[u] for n, u in re.findall(r"(an?|\d+(?:\.\d+)?) (second|minute|hour|day)", t)))


def clocks(t):
    """"half past 6" -> "6:30", "9 baje" -> "at 9", "morning at 7" -> "7 am" """
    t = re.sub(r"\b(?:half past|saade|sadhe) (\d+)\b", r"\1:30", t)
    t = re.sub(r"\b(?:quarter past|sava) (\d+)\b", r"\1:15", t)
    t = re.sub(r"\b(?:quarter to|paune) (\d+)\b", lambda m: f"{(int(m[1]) - 2) % 12 + 1}:45", t)
    t = re.sub(r"\b(\d{1,2}) (15|20|30|40|45|50|10)\b(?! (?:minute|second|hour))", r"\1:\2", t)
    t = re.sub(r"\b(\d{1,2}(?::\d{2})?) baje\b", lambda m: m[1] if ":" in m[1] else f"at {m[1]}", t)
    months = "|".join(when.MONTHS)
    t = re.sub(rf"(?<!at )(?<![:\d])\b(\d{{1,2}})\b(?!:|\d| (?:am|pm|minute|second|hour|day|(?:of )?(?:{months})))", lambda m: m[0] if re.search(rf"\b(?:{months})[a-z]* $", t[:m.start()]) else f"at {m[1]}", t)
    return re.sub(r"\bat (\d{1,2} [ap]m|\d{1,2}:\d{2})", r"\1", t)


CLOCK = r"\b\d{1,2}(?::\d{2})? [ap]m\b|\b\d{1,2}:\d{2}\b|\bat \d{1,2}\b"
PARTS = r"(?:in the |this |at )?\b(morning|afternoon|evening|night|tonight)\b"


def one_time(text, now, zone):
    t = simple(text)
    if not t:
        return None, FULL
    n = length(t)
    if n:
        return {"at": (now + timedelta(seconds=n)).isoformat(timespec="seconds")}, None
    now = now.astimezone(ZoneInfo(zone))                     # from here on the clock on the wall: after a change to summer time 8 am is still 8 am
    every = re.fullmatch(r"every (?:(\d+) )?hour", t)
    if every and 1 <= int(every[1] or 1) <= 12:
        return {"repeat": "hourly", "every": int(every[1] or 1), "from": now.isoformat(timespec="seconds"), "timezone": zone}, None
    if re.search(r"\bevery (\d+ )?(half an? |half |quarter )?(minute|second)\b|\bevery (half|quarter)( an?| of an)? hour\b", t):
        return None, TOO_OFTEN
    if re.search(r"\bevery (\d+ )?(hour|minute|second)\b", t):
        return None, REPEAT
    t = re.sub(r"\bevery (morning|afternoon|evening|night)\b", r"every day \1", clocks(t))
    t = t.replace("day after tomorrow", f"{now + timedelta(days=2):%d} {when.MONTHS[(now + timedelta(days=2)).month - 1]} {(now + timedelta(days=2)).year}")       # when.py stops at the word "after"
    said, part, noon = re.findall(CLOCK, t), re.search(PARTS, t), re.search(r"\b(noon|midnight)\b", t)
    if len(said) + bool(noon) > 1 or noon and part or len(re.findall(PARTS, t)) > 1:
        return None, FULL                                    # two times: which one?
    if said:
        c = re.fullmatch(r"(?:at )?(\d{1,2})(?::(\d{2}))?(?: ([ap]m))?", said[0])
        hour, minute, half = int(c[1]), int(c[2] or 0), c[3]
        if hour > 23 or minute > 59 or half and not 1 <= hour <= 12:
            return None, FULL
        if part:
            fits = {"morning": range(1, 12), "afternoon": (12, 1, 2, 3, 4, 5), "evening": range(4, 12), "night": range(7, 12), "tonight": range(6, 12)}[part[1]]
            want = "am" if part[1] == "morning" else "pm"
            if hour > 12 or hour not in fits or half and half != want:
                return None, FULL                            # "2 at night": which day? never guess
            half = want
            t = t.replace(part[0], "today" if part[1] == "tonight" or part[0].startswith("this ") else " ", 1)
        if not half and 1 <= hour <= 12 and said[0].lstrip("at ")[0] != "0":
            return None, AMPM
        t = t.replace(said[0], f" {hour}:{minute:02} {half} " if half else f" {hour:02}:{minute:02} ", 1)
    elif not noon:
        known = part or re.search(r"\b(today|tomorrow|every|" + "|".join(when.DAYS + when.MONTHS) + r")", t)
        return None, EXACTLY if known and not re.search(r"\b(next|week|month)\b", t) else FULL
    m = re.search(r"\b(?:on )?(?:the )?(\d{1,2})(?:st|nd|rd|th) (?:of )?every month\b", t)
    if m and 1 <= int(m[1]) <= 31:
        if t.replace(m[0], "").replace("on", "").split() and not re.fullmatch(r"\s*(on|at)?\s*(\d{1,2}:\d{2}( [ap]m)?|noon|midnight)\s*", t.replace(m[0], " ")):
            return None, FULL
        hour, minute, _, _ = when.clock(" " + t.replace(m[0], " ") + " ")
        hour, minute = (0 if "midnight" in t else 12, 0) if noon else (hour, minute)
        return {"repeat": "monthly", "day": int(m[1]), "time": f"{hour:02}:{minute:02}", "timezone": zone}, None
    if noon and noon[1] == "midnight" and re.search(r"\b(today|tomorrow|" + "|".join(when.DAYS + when.MONTHS) + r")", t) and "every" not in t:
        return None, FULL                                    # midnight at the start or at the end of this day?
    try:
        r = when.resolve(t, now)
    except ValueError:
        r = None
    if not r or r.get("exact") is False or "date" in r or "seconds" in r:
        return None, FULL
    if "repeat" in r:
        left = re.sub(r"\b(every|day|weekday|on|at|and|the|noon|midnight|[ap]m|\d{1,2}:\d{2}|" + "|".join(when.DAYS) + r")\b", " ", t).strip()
        if left or "time" not in r["repeat"] or len(re.findall(r"\bevery\b", t)) > 1:
            return None, REPEAT if "month" in left or "week" in left else FULL       # when.py does not tell which words it did not read
        days = [d[:3] for d in r["repeat"]["days"]]
        return {"repeat": "daily" if len(days) == 7 else "weekly", **({} if len(days) == 7 else {"days": days}), "time": r["repeat"]["time"], "timezone": zone}, None
    at = datetime.fromisoformat(r["at"])
    if at <= now:
        return None, OVER
    if at.date() > now.date() and re.search(rf"\b{when.DAYS[now.weekday()]}\b", t) and now.replace(hour=at.hour, minute=at.minute, second=0, microsecond=0) > now:
        return None, f"Today or on {at:%d %B}? Please say the date and the time."
    return {"at": r["at"]}, None


def schedule(text, now, zone, answers=()):
    """(the schedule for the engine, None) or (None, the question). answers: what the user said to the questions before"""
    got = one_time(text, now, zone)
    for answer in answers:
        if got[0]:
            break
        a = clocks(simple(answer) or "")
        old = clocks(simple(text) or "")
        half, at = re.fullmatch(r"(?:in the |at |on the |the )?(?:(morning)|afternoon|evening|(am)|pm)", a), re.search(CLOCK, old)
        if got[1] == AMPM and half and at and not re.search(r"\b12\b", at[0]):       # the answer to "morning or evening?"
            a = at[0].removeprefix("at ") + (" am" if half[1] or half[2] else " pm")
        both = f"{re.sub(CLOCK, ' ', old) if re.search(CLOCK, a) else old} {a}"
        got = one_time(both, now, zone) if a and old else (None, FULL)
        day = r"\b(today|tomorrow|tonight|every|" + "|".join(when.DAYS + when.MONTHS) + ")"
        if not got[0] and a and (re.search(day, a) or not re.search(day, old)):
            alone = one_time(answer, now, zone)
            got = alone if alone[0] else got
        text = both if a and old else answer
    return got


def seconds(text, answers=()):
    for t in [text, *answers][::-1]:
        n = length(simple(t) or "")
        if n:
            return n, None
    return None, LONG


def local_zone():
    """The name of the time zone of this PC, for example Asia/Kolkata. Windows has it in icu.dll"""
    if sys.platform == "darwin":
        import mac
        return mac.local_zone()
    name, error = ctypes.create_unicode_buffer(128), ctypes.c_int(0)
    ctypes.WinDLL("icu.dll").ucal_getDefaultTimeZone(name, 128, ctypes.byref(error))
    if error.value > 0 or not name.value:
        raise OSError("Windows does not tell the time zone")
    return name.value
