"""Time words -> an exact time. "tomorrow at 6 AM" -> {"at": "2026-12-24T06:00:00+05:30"}.  "every Monday at 9 am" -> {"repeat": ...}.
None when the words do not give an exact time ("later", "one day before the interview"): the other system must ask or work it out."""
import re
from datetime import datetime, timedelta

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
NUMBERS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())} | {"a": 1, "an": 1, "half an": 0.5, "fifteen": 15, "twenty": 20, "thirty": 30, "forty five": 45}
UNIT = {"sec": 1, "min": 60, "hour": 3600, "hr": 3600, "day": 86400, "week": 604800}
NUM = r"(\d+(?:\.\d+)?|half an|forty five|" + "|".join(k for k in NUMBERS if " " not in k) + ")"
PART = {"morning": 9, "noon": 12, "afternoon": 15, "evening": 18, "tonight": 20, "night": 20, "midnight": 0}


def clock(t):
    """(hour, minute, rest of the text, exact). An hour with no am or pm is not exact."""
    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*([ap])\.?\s?m\b\.?", t)
    if m and 1 <= int(m[1]) <= 12 and int(m[2] or 0) < 60:
        return int(m[1]) % 12 + 12 * (m[3] == "p"), int(m[2] or 0), t.replace(m[0], " "), True
    m = re.search(r"\b(\d{1,2}):(\d{2})\b", t)
    if m and int(m[1]) < 24 and int(m[2]) < 60:
        return int(m[1]), int(m[2]), t.replace(m[0], " "), int(m[1]) > 12 or m[1][0] == "0"
    m = re.search(r"\bat (\d{1,2})\b", t)
    if m and int(m[1]) < 24:
        return int(m[1]), 0, t.replace(m[0], " "), int(m[1]) > 12
    return None, 0, t, False


def resolve(text, now):
    t = " " + text.lower().strip() + " "
    m = re.fullmatch(rf"\s*(?:in|after|for)?\s*{NUM}\s*(sec|min|hour|hr|day|week)\w*(?: from now| later)?\s*", t)
    if m:
        n = NUMBERS[m[1]] if m[1] in NUMBERS else float(m[1])
        if "in" in t.split() or "after" in t.split() or "from now" in t or "later" in t:
            return {"at": (now + timedelta(seconds=n * UNIT[m[2]])).isoformat(timespec="seconds")}
        return {"seconds": int(n * UNIT[m[2]])}
    hour, minute, rest, exact = clock(t)
    part = next((p for p in PART if re.search(rf"\b{p}\b", rest)), None)
    if hour is not None and not exact and part and part not in ("noon", "midnight"):
        hour, exact = hour % 12 + (12 if part != "morning" else 0), True
    guess = hour is None
    if guess and part:
        hour, guess = PART[part], part not in ("noon", "midnight")
    m = re.search(rf"\bevery {NUM} (min|hour|hr|day|week)", rest)
    if m:
        return {"repeat": {"every_seconds": int((NUMBERS[m[1]] if m[1] in NUMBERS else float(m[1])) * UNIT[m[2]])}}
    if re.search(r"\b(every|each|daily|weekly|hourly)\b", rest):
        if re.search(r"\b(hourly|(every|each) hour)\b", rest):
            return {"repeat": {"every_seconds": 3600}}
        days = [d for d in DAYS if re.search(rf"\b{d}s?\b", rest)] or (DAYS[:5] if re.search(r"\bweekdays?\b", rest) else DAYS[5:] if "weekend" in rest else None)
        if not days and not re.search(r"\b(day|daily|morning|evening|night|afternoon)\b", rest):
            return None                              # "every month", "every 1st": not here yet
        out = {"repeat": {"days": days or DAYS, "time": f"{hour:02}:{minute:02}" if hour is not None else None}}
        return {**out, "exact": False} if guess or not exact and not part else out
    day = None
    if "day after tomorrow" in rest:
        day = now + timedelta(days=2)
    elif re.search(r"\b(tomorrow|tmrw|tmr)\b", rest):
        day = now + timedelta(days=1)
    elif re.search(r"\b(today|tonight|this (morning|afternoon|evening))\b", rest):
        day = now
    else:
        d = next((i for i, d in enumerate(DAYS) if re.search(rf"\b{d}\b", rest)), None)
        if d is not None:
            day = now + timedelta(days=(d - now.weekday() - 1) % 7 + 1)
        m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?(?: of)? (" + "|".join(MONTHS) + r")[a-z]*(?: (\d{4}))?|\b(" + "|".join(MONTHS) + r")[a-z]* (\d{1,2})(?:st|nd|rd|th)?\b(?:,? (\d{4}))?", rest)
        if m:
            try:
                day = now.replace(year=int(m[3] or m[6] or now.year), month=MONTHS.index(m[2] or m[4]) + 1, day=int(m[1] or m[5]))
            except ValueError:
                return None
            if not (m[3] or m[6]) and day.date() < now.date():
                day = day.replace(year=now.year + 1)
    left = re.sub(r"\b(on|at|by|the|this|next|of|around|before|sharp|in|until|till)\b|[^\w]", " ", rest)
    left = re.sub(r"\b(day after tomorrow|tomorrow|tmrw|tmr|today|tonight|morning|noon|afternoon|evening|night|midnight|" + "|".join(DAYS) + r"|\d{1,2}(st|nd|rd|th)?|\d{4}|(" + "|".join(MONTHS) + r")[a-z]*)\b", " ", left).strip()
    if left or re.search(r"\b(before|after|next)\b", t) or day is None and hour is None:
        return None                                  # words that were not read: do not guess
    if hour is None:
        return {"date": day.date().isoformat()}
    at = (day or now).replace(hour=hour, minute=minute, second=0, microsecond=0)
    if not exact and not part and day is None and at <= now and hour < 12:
        at += timedelta(hours=12)
    if day is None and at <= now:
        at += timedelta(days=1)
    out = {"at": at.isoformat(timespec="seconds")}
    return out if exact or part in ("noon", "midnight") else {**out, "exact": False}
