"""Words of the user about a file -> numbers. past("last week", now) -> (from, to). size("bigger than 1 GB") -> ("above", bytes). None = not understood"""
import re
from datetime import datetime, timedelta
from convert import NUMBER, one_off

MONTHS = "january february march april may june july august september october november december".split()
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
HINDI = {"aaj": "today", "kal": "yesterday", "parso": "2 days ago", "subah": "morning", "raat": "night", "pichle": "last", "pichli": "last", "is": "this", "hafte": "week", "mahine": "month", "saal": "year", "din": "day", "pehle": "ago"}
WORDS = [*MONTHS, *DAYS, *HINDI, "today", "yesterday", "morning", "night", "last", "this", "week", "weekend", "month", "year", "quarter", "summer", "hour", "past", "days", "weeks", "months", "years", "hours"]


def clean(text):
    out = []
    for w in re.findall(r"[\w/.-]+", text.lower()):
        if w not in WORDS and w not in NUMBER and len(w) >= 4 and not w[0].isdigit():
            w = next((k for k in WORDS if len(k) >= 4 and one_off(w, k)), w)
        out.append(HINDI.get(w, str(NUMBER[w]) if w in NUMBER else w))
    return re.sub(r"\b(the|in|from) ", "", " ".join(out)).strip()


def first(year, month):
    """The first day of a month. month may be 0 or 13"""
    return datetime(year + (month - 1) // 12, (month - 1) % 12 + 1, 1)


def past(text, now):
    now = now.replace(tzinfo=None)
    today, t = datetime(now.year, now.month, now.day), clean(text)
    day, week = timedelta(days=1), datetime(now.year, now.month, now.day) - timedelta(days=now.weekday())
    y, m = now.year, now.month
    fixed = {"today": (today, now), "yesterday": (today - day, today), "this morning": (today, today + day / 2), "today morning": (today, today + day / 2), "last night": (today - day / 4, today + day / 4), "yesterday night": (today - day / 4, today + day / 4),
             "this week": (week, now), "last week": (week - 7 * day, week), "last weekend": (week - 2 * day, week), "this month": (first(y, m), now), "last month": (first(y, m - 1), first(y, m)), "this year": (first(y, 1), now), "last year": (first(y - 1, 1), first(y, 1)),
             "last quarter": (first(y, (m - 1) // 3 * 3 - 2), first(y, (m - 1) // 3 * 3 + 1)), "last summer": (first(y - (m < 9), 6), first(y - (m < 9), 9)), "last hour": (now - day / 24, now)}
    if t in fixed:
        return fixed[t]
    if g := re.fullmatch(r"(\d+) (day|week|month|year)s? ago", t):
        n = int(g[1])
        if g[2] == "day":
            return today - n * day, today - (n - 1) * day
        return {"week": (week - 7 * n * day, week - 7 * (n - 1) * day), "month": (first(y, m - n), first(y, m - n + 1)), "year": (first(y - n, 1), first(y - n + 1, 1))}[g[2]]
    if g := re.fullmatch(r"(?:last|past) (\d+) (hour|day|week|month|year)s?", t):
        return now - int(g[1]) * {"hour": day / 24, "day": day, "week": 7 * day, "month": 30 * day, "year": 365 * day}[g[2]], now
    if g := re.fullmatch(rf"last ({'|'.join(DAYS)})", t):
        d = today - ((now.weekday() - DAYS.index(g[1]) - 1) % 7 + 1) * day
        return d, d + day
    try:
        if re.fullmatch(r"(19|20)\d\d", t):
            return first(int(t), 1), first(int(t) + 1, 1)
        if g := re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", t):                 # day first, as in India
            d = datetime(int(g[3]), int(g[2]), int(g[1]))
            return d, d + day
        if g := re.fullmatch(rf"({'|'.join(MONTHS)})(?: (\d{{4}}))?", t):
            n = MONTHS.index(g[1]) + 1
            year = int(g[2]) if g[2] else y - (n > m)
            return first(year, n), first(year, n + 1)
        if g := re.fullmatch(rf"({'|'.join(MONTHS)}) (\d{{1,2}})(?:st|nd|rd|th)?|(\d{{1,2}})(?:st|nd|rd|th)? ({'|'.join(MONTHS)})", t):
            n, d = MONTHS.index(g[1] or g[4]) + 1, int(g[2] or g[3])
            found = datetime(y, n, d)
            found = found if found <= now else datetime(y - 1, n, d)
            return found, found + day
    except ValueError:                                       # the 31st of february
        return None
    return None


def size(text):
    g = re.search(r"(\d[\d,]*(?:\.\d+)?)\s*(kb|mb|gb|tb|kilo\w*|m+ega\w*|giga\w*|tera\w*)", text.lower())
    if not g or "," in g[1] and not re.fullmatch(r"\d{1,3}(,\d{2})*,\d{3}(\.\d+)?|\d{1,3}(,\d{3})+(\.\d+)?", g[1]):         # "1,5 gb": never guess
        return None
    less = ("smaller", "less", "under", "below", "chhoti", "chhota", "kam")
    return "below" if any(w == k or len(w) >= 4 and len(k) >= 4 and one_off(w, k) for w in re.findall(r"[a-z]+", text.lower()) for k in less) or "smaller" in text.lower() else "above", float(g[1].replace(",", "")) * 1024 ** ("kmgt".index(g[2][0]) + 1)
