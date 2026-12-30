"""The file index, only in a test folder that is deleted at the end.
python test_index.py           small folder: names, spelling, what is left out, changes, a pulled out drive
python test_index.py --big     100,000 empty files: time to build, to search, memory, and changes
python test_index.py --real    a real index of this PC in the test folder. It only reads names. Prints how long, how many, how big, and how much slower the PC was"""
import ctypes, os, random, shutil, statistics, subprocess, sys, tempfile, time
from test_count import Count
from datetime import datetime
from pathlib import Path
import file_index as fi
from check_tools import HERE

count = Count("index")
ok = count.ok
WORDS = "invoice budget report resume holiday photo contract meeting notes project plan summary draft final client offer letter tax salary school recipe music video screenshot backup design logo price list order bill ticket passport insurance health garden travel family birthday party".split()
ENDS = "pdf docx xlsx jpg png txt mp4 mp3 pptx zip".split()


class Memory(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_ulong), ("faults", ctypes.c_ulong)] + [(x, ctypes.c_size_t) for x in ("peak", "now", "a", "b", "c", "d", "page", "peakpage")]


def memory(pid):
    """(MB now, MB at most)"""
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype, k.K32GetProcessMemoryInfo.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
    h, m = k.OpenProcess(0x1000, False, pid), Memory()
    m.cb = ctypes.sizeof(m)
    k.K32GetProcessMemoryInfo(h, ctypes.byref(m), m.cb)
    k.CloseHandle(ctypes.c_void_p(h))
    return round(m.now / 2 ** 20), round(m.peak / 2 ** 20)


def child(pid):
    """The python of a venv starts the real one"""
    r = subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-CimInstance Win32_Process -Filter 'ParentProcessId={pid} AND Name LIKE \"python%\"').ProcessId"], capture_output=True, text=True).stdout.split()
    return int(r[0]) if r else pid


def wait(fn, seconds=60):
    start = time.perf_counter()
    while time.perf_counter() - start < seconds:
        if fn():
            return time.perf_counter() - start
        time.sleep(0.02)
    return None


def size(folder):
    return sum(f.stat().st_size for f in Path(folder).iterdir()) / 2 ** 20


def names(x, *a, **k):
    return sorted(y["name"] for y in x.search(*a, **k)[0])


def small(box):
    top = box / "files"
    for f in ("Documents/My_Resume-2024.docx", "Documents/budget 2026.xlsx", "Documents/old budget.xlsx", "Documents/budget-old final.pdf", "Downloads/KrupalResume.pdf", "Downloads/report v1.2", "Trip/photo_1.JPG", "Trip/new/photo_2.jpg", "a/Trip/x.txt",
              "node_modules/budget.js", "app/node_modules/budget.txt", "AppData/budget.txt", ".git/budget", "x/Cache/budget.txt", "~$budget 2026.xlsx", "બજેટ 2026.txt", "Rechnung Käse.pdf"):
        (top / f).parent.mkdir(parents=True, exist_ok=True)
        (top / f).write_text(f, encoding="utf-8")
    (top / "hidden").mkdir()
    (top / "hidden/budget hidden.txt").write_text("x")
    subprocess.run(["attrib", "+h", str(top / "hidden")])
    subprocess.run(["cmd", "/c", "mklink", "/J", str(top / "link"), str(top / "Documents")], capture_output=True)
    os.utime(top / "Documents/old budget.xlsx", (time.time() - 40 * 86400,) * 2)
    x = fi.Index(box / "db/files.db", [top])
    x.sync(str(top))
    ok(names(x, "budget") == ["budget 2026.xlsx", "budget-old final.pdf", "old budget.xlsx"], f"budget, without the folders that are left out: {names(x, 'budget')}")
    ok(names(x, "budget old") == ["old budget.xlsx"] and names(x, "old final budget") == ["budget-old final.pdf"], "other word order, _ and -")
    for q in ("resme", "resuem", "resumee", "rsume"):
        ok("My_Resume-2024.docx" in names(x, q), f"spelling: {q} {names(x, q)}")
    ok(names(x, "resume") == ["My_Resume-2024.docx"] and "KrupalResume.pdf" in names(x, "krupal resume"), f"a whole word is better than a part: {names(x, 'resume')}")
    ok(names(x, "resume 2024") == ["My_Resume-2024.docx"] and names(x, "krupalresume") == ["KrupalResume.pdf"], "two words, one glued word")
    ok(names(x, "budget xlsx") == ["budget 2026.xlsx", "old budget.xlsx"], f"with the ending: {names(x, 'budget xlsx')}")
    ok(names(x, "બજેટ") == ["બજેટ 2026.txt"] and names(x, "KÄSE") == ["Rechnung Käse.pdf"], "other letters")
    ok(names(x, "report") == ["report v1.2"], "a dot in the name")
    ok(names(x, kind="picture") == ["photo_1.JPG", "photo_2.jpg"] and names(x, kind="picture", folders=[top / "Trip/new"]) == ["photo_2.jpg"], "kind and folder")
    ok(x.search("budget", order="oldest")[0][0]["name"] == "old budget.xlsx" and names(x, "budget", when=(datetime.fromtimestamp(time.time() - 41 * 86400), datetime.fromtimestamp(time.time() - 39 * 86400))) == ["old budget.xlsx"], "order and time")
    ok(names(x, big=("above", 27)) == ["My_Resume-2024.docx", "budget-old final.pdf"], f"size: {names(x, big=('above', 27))}")
    ok(names(x, "trip", "folder") == ["Trip", "Trip"] and names(x, "nothing", "folder") == [], f"folders: {names(x, 'trip', 'folder')}")
    ok(names(x, "zzzz") == [] and names(x, "%") == [] and names(x, "a' OR 1=1 --") == [], "nothing, and strange signs")
    (top / "Documents/budget 2026.xlsx").unlink()
    ok(names(x, "budget 2026") == [], "a file that is gone is not shown, also if the index does not know it yet")
    (top / "Trip").rename(top / "Goa")
    x.update(top / "Trip"), x.update(top / "Goa", True)
    ok({y["folder"] for y in x.search("photo")[0]} == {str(top / "Goa"), str(top / "Goa/new")}, "a folder with another name, with all things in it")
    count = lambda: tuple(x.con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("files", "folders", "posts"))
    before = count()
    x.sync(str(top))
    ok(count() == before, f"reading again changes nothing: {before} {count()}")
    fi.settings(x.db).set("leave_out", [str(top / "Goa")])
    x.leave_out(str(top / "Goa"))
    x.sync(str(top))
    ok(names(x, "photo") == [] and names(x, "Goa") == [], f"a folder that the user does not want: {names(x, 'photo')}")
    ok(x.con.execute("SELECT count(*) FROM posts WHERE file NOT IN (SELECT id FROM files)").fetchone()[0] == 0 and x.con.execute("SELECT count(*) FROM files WHERE folder NOT IN (SELECT id FROM folders)").fetchone()[0] == 0, "nothing is left of deleted files")
    x.con.execute("UPDATE drives SET number = 'PENDRIVE'")
    ok(names(x, "resume") == [], "a drive that is not connected is not shown")
    x.con.execute("UPDATE drives SET number = ?", (fi.drive_number(str(top)[:3]),))
    ok(names(x, "resume") != [], "connected again: it is there at once")
    x.close()

    # ---- the helper program ----
    fi.settings(box / "db/files.db").set("leave_out", [])
    h = fi.Helper(box / "db/files.db", [top])
    h.start()
    x = fi.Index(box / "db/files.db", [top])
    ok(wait(lambda: x.state("ready")) and names(x, "photo") != [], "the helper has read everything")
    (top / "Documents/fresh letter.docx").write_text("x")
    a = wait(lambda: names(x, "fresh letter"), 10)
    (top / "Documents/fresh letter.docx").rename(top / "Downloads/moved letter.docx")
    b = wait(lambda: names(x, "moved letter") and not names(x, "fresh letter"), 10)
    (top / "Downloads/moved letter.docx").unlink()
    c = wait(lambda: x.con.execute("SELECT count(*) FROM files WHERE name = 'moved letter.docx'").fetchone()[0] == 0, 10)
    ok(a and b and c, f"a new, a moved and a deleted file: {a} {b} {c} s")
    os.rename(top / "Goa/new", top / "Documents/holiday")
    ok(wait(lambda: [y["folder"] for y in x.search("photo 2")[0]] == [str(top / "Documents/holiday")], 10), "a moved folder")
    real = child(h.program.pid)
    h.program.kill()
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = ctypes.c_void_p
    ok(wait(lambda: not (p := k.OpenProcess(0x100000, False, real)) or k.WaitForSingleObject(ctypes.c_void_p(p), 0) == 0, 10) is not None, "the helper ends when Veronica is gone")
    h.program.stdin.close()
    x.close()


def big(box):
    top, r, names_ = box / "files", random.Random(1), []
    start = time.perf_counter()
    for d in range(200):
        folder = top / r.choice(WORDS) / f"{r.choice(WORDS)} {d}"
        folder.mkdir(parents=True)
        for i in range(500):
            name = r.choice("_- ").join(r.sample(WORDS, r.randint(1, 3))) + f" {d * 500 + i}.{r.choice(ENDS)}"
            open(folder / name, "w").close()
            names_.append(folder / name)
    print(f"100,000 files made in {time.perf_counter() - start:.0f} s")
    h, db = fi.Helper(box / "db/files.db", [top]), box / "db/files.db"
    start = time.perf_counter()
    h.start()
    x = fi.Index(db, [top])
    print(f"build: {wait(lambda: x.state('ready'), 300):.1f} s with the start of the helper, {x.state('first seconds')} s alone, {x.about()['files']} files and folders, file of the index {size(box / 'db'):.0f} MB")
    pid = child(h.program.pid)
    print("memory of the helper (MB now, at most):", memory(pid))
    before, queries = memory(os.getpid())[0], [("budget",), ("resme",), ("final contract",), ("invoice 777",), ("screnshot holday",), ("zzzzzz",), ("e",), (None, "pdf"), (None, "video"), ("report", "sheet")]
    ms = []
    for q in queries * 5:
        start = time.perf_counter()
        found = x.search(*q, order=random.choice(["newest", "biggest", None]))
        ms.append((round((time.perf_counter() - start) * 1000), q, found[1]))
    print(f"one search: middle {statistics.median(m[0] for m in ms)} ms, slowest {max(ms, key=lambda m: m[0])}. More memory in Veronica: {memory(os.getpid())[0] - before} MB")
    count = lambda: x.con.execute("SELECT count(*) FROM files WHERE kind != 1").fetchone()[0]
    ok(count() == 100000, f"all files are in the index: {count()}")
    for i in range(2000):
        open(top / f"added number {i}.txt", "w").close()
    print(f"2,000 files added: in the index after {wait(lambda: count() == 102000)} s")
    some = names_[:3000]
    (top / "target").mkdir()
    for p in some:
        p.rename(top / "target" / p.name)
    print(f"3,000 files moved: {wait(lambda: x.con.execute('SELECT count(*) FROM files f JOIN folders d ON d.id = f.folder WHERE d.path LIKE ?', ('%target',)).fetchone()[0] == 3000 and count() == 102000)} s")
    for p in (top / "target").iterdir():
        p.unlink()
    print(f"3,000 files deleted: {wait(lambda: count() == 99000)} s")
    h.stop()
    for p in names_[5000:5100]:
        p.unlink()
    h.start()
    print(f"100 files deleted while Veronica was closed: right after {wait(lambda: count() == 98900)} s after the next start")
    ok(count() == 98900, f"{count()}")
    h.stop()
    x.close()


def probe(box, seconds, going=lambda: True):
    """Two small jobs again and again, as a program of the user would do them: a calculation, and writing and reading a file of 4 MB. Returns the ms"""
    calc, disk, f, data = [], [], box / "probe.bin", os.urandom(4 * 2 ** 20)
    end = time.perf_counter() + seconds
    while time.perf_counter() < end and going():
        t = time.perf_counter()
        sum(i * i for i in range(300_000))
        calc.append((time.perf_counter() - t) * 1000)
        t = time.perf_counter()
        with open(f, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        f.read_bytes()
        disk.append((time.perf_counter() - t) * 1000)
        time.sleep(0.05)
    f.unlink()
    return calc, disk


def real(box):
    """All drives of this PC. Only names are read; the numbers are printed, never a name"""
    h, x = None, None
    say = lambda what, r: print(f"   {what:<14} calculation: middle {statistics.median(r[0]):.1f} ms, slowest 5 %: {sorted(r[0])[int(len(r[0]) * .95)]:.1f}   disk: middle {statistics.median(r[1]):.1f} ms, slowest 5 %: {sorted(r[1])[int(len(r[1]) * .95)]:.1f}   ({len(r[0])} times)")
    try:
        first = probe(box, 12)
        h, start = fi.Helper(box / "db/files.db"), time.perf_counter()
        h.start()
        time.sleep(0.5)
        x = fi.Index(box / "db/files.db")
        during = probe(box, 900, lambda: not x.state("ready"))
        took = time.perf_counter() - start
        ok(x.state("ready"), "the index is ready")
        pid = child(h.program.pid)
        print(f"   ready after {took:.0f} s, reading alone {x.state('first seconds')} s, {x.about()['files']:,} files and folders, index {size(box / 'db'):.0f} MB, helper memory (now, most) {memory(pid)} MB, drives {fi.drives()}")
        time.sleep(3)
        last = probe(box, 12)
        say("before", first), say("during", during), say("after", last)
        both = [first[i] + last[i] for i in (0, 1)]
        print("   slower while it was built: " + ", ".join(f"{name} {100 * (statistics.median(during[i]) / statistics.median(both[i]) - 1):+.0f} %" for i, name in enumerate(("calculation", "disk"))))
        ms = []
        for q in [{"query": w} for w in WORDS + ["resme", "bugdet report", "final clent offer", "screnshot holday"]] + [{"kind": "pdf", "order": "newest"}, {"kind": "video", "big": ("above", 2 ** 30)}, {"order": "biggest"}, {"query": "report", "folders": ["C:\\"]}]:
            t = time.perf_counter()
            x.search(**q)
            ms.append((round((time.perf_counter() - t) * 1000), str(q)))
        print(f"   {len(ms)} searches: middle {statistics.median(m for m, _ in ms)} ms, the slowest: {sorted(ms, reverse=True)[:3]}")
        ok(max(ms)[0] < 500, "every search takes below 0.5 seconds")
        tops = {(d, p.split("\\")[0].lower()) for d, p in x.con.execute("SELECT drive, path FROM folders") if p}
        ok(not {t for _, t in tops} & {"windows", "program files", "program files (x86)", "programdata", "$recycle.bin"}, "no system or program folder is in it")
        ok(not x.con.execute("SELECT count(*) FROM folders WHERE path LIKE '%\\node_modules%' OR path LIKE '%\\AppData%' OR path LIKE '%\\site-packages%'").fetchone()[0], "no AppData, node_modules or site-packages")
    finally:
        if h:
            h.stop()
        if x:
            x.close()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    box = Path(tempfile.mkdtemp(prefix="test_index_", dir=HERE))
    try:
        real(box) if "--real" in sys.argv else big(box) if "--big" in sys.argv else small(box)
        return count.end()
    finally:
        for _ in range(20):
            subprocess.run(["cmd", "/c", "rmdir", str(box / "files/link")], capture_output=True)       # only the link, not what it points to
            shutil.rmtree(box, ignore_errors=True)
            if not box.exists():
                break
            time.sleep(0.3)


if __name__ == "__main__":
    sys.exit(bool(main()))
