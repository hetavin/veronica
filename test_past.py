"""python test_past.py      time and size words for files, and which name fits. Changes nothing, looks at no file"""
import sys
from datetime import datetime
from file_index import fits
from past import past, size
from test_count import Count

NOW, count = datetime(2026, 12, 28, 10), Count("past")                     # a Monday
TIMES = {"today": ("12-28 00", "12-28 10"), "kal": ("12-27 00", "12-28 00"), "parso": ("12-26 00", "12-27 00"), "do din pehle": ("12-26 00", "12-27 00"), "last week": ("12-21 00", "12-28 00"), "pichle hafte": ("12-21 00", "12-28 00"), "last weekend": ("12-26 00", "12-28 00"),
         "last monday": ("12-21 00", "12-22 00"), "last friday": ("12-25 00", "12-26 00"), "is mahine": ("12-01 00", "12-28 10"), "last month": ("11-01 00", "12-01 00"), "last quarter": ("07-01 00", "10-01 00"), "march": ("03-01 00", "04-01 00"), "june 3rd": ("06-03 00", "06-04 00"),
         "5 may": ("05-05 00", "05-06 00"), "the last hour": ("12-28 09", "12-28 10"), "yesterdday": ("12-27 00", "12-28 00"), "last tuesdat": ("12-22 00", "12-23 00")}
checks = [(f"time {t}", tuple(f"{x:%m-%d %H}" for x in past(t, NOW) or ()), want) for t, want in TIMES.items()]
checks += [("the year 2023", [x.year for x in past("2023", NOW)], [2023, 2024]), ("day first", past("12/04/2024", NOW)[0], datetime(2024, 4, 12)), ("not a day", past("31 february", NOW), None), ("not a time", past("blue", NOW), None), ("empty", past("", NOW), None)]
checks += [(f"size {t}", size(t), want) for t, want in {"bigger than 1 GB": ("above", 2 ** 30), "5 mb se kam": ("below", 5 * 2 ** 20), "smallerthan 100 kb": ("below", 100 * 1024), "over 100 megabytes": ("above", 100 * 2 ** 20), "big": None}.items()]
checks += [(f"{a} / {b}", fits(a, b), want) for a, b, want in (("budget", "budget 2026.xlsx", 3), ("budget", "budget.txt", 4), ("Test2", "Test2", 4), ("Test", "Test2", 2), ("chrome", "Google Chrome", 3), ("notepd", "Notepad", 1), ("word", "WordPad", 2), ("word", "Word 2013", 3), ("budget", "photo.png", 0), ("", "x", 0))]
for what, got, want in checks:
    count.ok(got == want, f"{what} {got} wanted {want}")
sys.exit(bool(count.end()))
