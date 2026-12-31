"""python test_mac_lock.py      The last test on a Mac of GitHub: the screen goes off and is locked. On your own Mac you must sign in again after it."""
import sys
import mac
from test_count import Count

count = Count("mac lock")
count.ok(not mac.locked(), "not locked before")
try:
    print("   screen off:", mac.screen_off())
except OSError as e:
    print("   screen off:", e)
count.ok(mac.lock() and mac.locked(), "locked")
sys.exit(bool(count.end()))
