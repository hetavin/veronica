"""python test_convert.py     Time words -> exact time, with a fixed clock: Monday 2026-12-28, 10:00."""
from datetime import datetime
from zoneinfo import ZoneInfo
from test_count import Count
import convert as c

NOW, Z = datetime.fromisoformat("2026-12-28T10:00:00+05:30"), "Asia/Kolkata"
at = lambda d, t: {"at": f"2026-12-{d}T{t}:00+05:30"}
rep = lambda t, *days: {"repeat": "weekly", "days": list(days), "time": t, "timezone": Z} if days else {"repeat": "daily", "time": t, "timezone": Z}
hours = lambda n: {"repeat": "hourly", "every": n, "from": NOW.isoformat(timespec="seconds"), "timezone": Z}
GOOD = {"every hour": hours(1), "har ghante": hours(1), "every 2 hours": hours(2), "every twelve hours": hours(12), "tomorrow at 8 pm": at(29, "20:00"), "in 20 minutes": at(28, "10:20"), "10 minute mein": at(28, "10:10"), "ek ghante baad": at(28, "11:00"), "aadhe ghante baad": at(28, "10:30"), "in half an hour": at(28, "10:30"),
        "raat 9 baje": at(28, "21:00"), "kal subah 9 baje": at(29, "09:00"), "kal saade paanch baje shaam": at(29, "17:30"), "subah saade paanch baje": at(29, "05:30"), "four am": at(29, "04:00"), "5 am on sunday": {"at": "2027-01-03T05:00:00+05:30"},
        "tonight at 9": at(28, "21:00"), "9 tonight": at(28, "21:00"), "3 in the afternoon": at(28, "15:00"), "6 in the morning": at(29, "06:00"), "18:30": at(28, "18:30"), "noon": at(28, "12:00"), "midnight": at(29, "00:00"),
        "8 am tomorrow": at(29, "08:00"), "five pm tuesday": at(29, "17:00"), "tuesday 6:15 am": at(29, "06:15"), "12:45 p.m.": at(28, "12:45"), "tomorrow at noon": at(29, "12:00"), "tomrrow at 8 pm": at(29, "20:00"),
        "every day at 9 am": rep("09:00"), "roz subah 6 baje": rep("06:00"), "every morning at 7": rep("07:00"), "every night at 10:30": rep("22:30"), "6 am every monday": rep("06:00", "mon"), "7 am on weekdays": rep("07:00", "mon", "tue", "wed", "thu", "fri"),
        "every day at noon": rep("12:00"), "har somvar ko subah 9 baje": rep("09:00", "mon"), "the first of every month at 9 am": {"repeat": "monthly", "day": 1, "time": "09:00", "timezone": Z}, "do ghante baad": at(28, "12:00"),
        "parso 8 am": at(30, "08:00"), "after 5 minutes": at(28, "10:05"), "in 1 hour 20 minutes": at(28, "11:20"), "31 december at 11 pm": at(31, "23:00")}
ASK = {"tomorrow at 7": c.AMPM, "half past six": c.AMPM, "9": c.AMPM, "7:30": c.AMPM, "every weekday at 9": c.AMPM, "kal 9 baje": c.AMPM, "6 o'clock": c.AMPM, "seven thirty": c.AMPM, "this evening": c.EXACTLY, "tomorrow morning": c.EXACTLY,
       "friday": c.EXACTLY, "kal": c.EXACTLY, "every monday": c.EXACTLY, "12 march": c.EXACTLY, "next week": c.FULL, "after lunch": c.FULL, "next friday at 4 pm": c.FULL, "the 20th": c.FULL, "too early today": c.FULL, "every 5 minutes": c.TOO_OFTEN, "every half hour": c.TOO_OFTEN, "every 13 hours": c.REPEAT, "every 0 hours": c.REPEAT, "every hour at 9": c.REPEAT,
       "8 am today": c.OVER, "raat 2 baje": c.FULL, "12 at night": c.FULL, "25:00": c.FULL, "13 pm": c.FULL, "every other monday at 9 am": c.FULL, "every monday at 9 am and 5 pm": c.FULL, "tomorrow at midnight": c.FULL,
       "at 5 pm before the meeting": c.FULL, "PyCharm": c.FULL, "30 february at 9 am": c.FULL, "monday at 9 pm": "Today or on 04 January? Please say the date and the time."}
ANSWERS = {("tomorrow at 7", "evening"): at(29, "19:00"), ("tomorrow at 7", "8 pm"): at(29, "20:00"), ("friday", "8 am"): {"at": "2027-01-01T08:00:00+05:30"}, ("this evening", "7"): at(28, "19:00"), ("kal 9 baje", "subah"): at(29, "09:00"),
           ("after lunch", "today at 2 pm"): at(28, "14:00"), ("every monday at 8", "morning"): rep("08:00", "mon"), ("next week", "4 january at 9 am"): {"at": "2027-01-04T09:00:00+05:30"}, ("monday at 9 pm", "today"): at(28, "21:00")}
LONG = {"10 minutes": 600, "dedh ghanta": 5400, "das minute": 600, "half an hour": 1800, "an hour and a half": 5400, "a quarter of an hour": 900, "2 hours and 30 minutes": 9000, "45 min": 2700, "30 second": 30, "twenty minutes": 1200, "aadha ghanta": 1800,
        "3 hhours": 10800, "a minute": 60, "soon": None, "papewrork hour": None, "minutes": None}


def main():
    count = Count("convert")
    ok = lambda got, want, what: count.ok(got == want, f"{what}\n   got  {got}\n   want {want}")
    for t, want in GOOD.items():
        ok(c.schedule(t, NOW, Z), (want, None), t)
    for t, want in ASK.items():
        ok(c.schedule(t, NOW, Z), (None, want), t)
    for (t, a), want in ANSWERS.items():
        ok(c.schedule(t, NOW, Z, [a]), (want, None), f"{t} + {a}")
    for t, want in LONG.items():
        ok(c.seconds(t)[0], want, t)
    ok(datetime.now(ZoneInfo(c.local_zone())).utcoffset(), datetime.now().astimezone().utcoffset(), "time zone of this PC")
    return bool(count.end(f". Time zone of this PC: {c.local_zone()}"))


if __name__ == "__main__":
    raise SystemExit(main())
