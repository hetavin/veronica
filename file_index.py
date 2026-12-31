"""The file index: name, folder, kind, size and date of the files on this PC, in one SQLite file. Never what is inside of a file, and it never leaves the PC.

    Index(db).search("budget", kind="sheet") -> ([{"path", "name", "folder", "size", "date"}], how many)       used by the tools
    Helper(db)                                  starts   python file_index.py DB   as an own program with the lowest priority:
                                                it reads all drives once, later only what is different, and then listens to Windows for changes
A pen drive is known by its number, not by its letter. Without the drive its files stay in the index, but are not shown."""
import ctypes, json, os, queue, re, sqlite3, stat, string, subprocess, sys, threading, time, unicodedata
from ctypes import wintypes as w
from pathlib import Path
import home, log
from common import near
from settings import Settings

HERE = Path(__file__).resolve().parent
DOC = json.loads((HERE / "tools.json").read_text(encoding="utf-8"))
KINDS = {"archive": ".zip .rar .7z .tar .gz", "document": ".doc .docx .odt .rtf .txt .md", "music": ".mp3 .wav .flac .m4a .aac .ogg .wma", "pdf": ".pdf", "picture": ".png .jpg .jpeg .gif .bmp .webp .heic .tif .tiff .svg",
         "sheet": ".xls .xlsx .xlsm .csv .ods", "slides": ".ppt .pptx .odp", "video": ".mp4 .mkv .avi .mov .wmv .webm", "program": ".exe .msi"}
NUMBER = {k: i for i, k in enumerate(["", "folder", *KINDS])}
KIND_OF = {e: NUMBER[k] for k, v in KINDS.items() for e in v.split()}
MAC = sys.platform == "darwin"
if MAC:
    import mac_files
    KIND_OF.update({e: NUMBER[k] for e, k in {".pages": "document", ".numbers": "sheet", ".key": "slides", ".app": "program", ".dmg": "program", ".pkg": "program"}.items()})
    KINDS = {k: " ".join(e for e, n in KIND_OF.items() if n == NUMBER[k]) for k in KINDS}
SYSTEM = {n.lower() for n in DOC["safety"]["system_folders"]}
SKIP = {n.lower() for n in DOC["safety"]["system_anywhere"]} | {n.lower() for n in DOC["index"]["leave_out"]}
PLACES = {os.path.realpath(os.environ[v]).lower() for v in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "ProgramData", "APPDATA", "LOCALAPPDATA") if os.environ.get(v)} | {str(HERE / "data").lower()}
if MAC:
    SLASH, NEXT, cut, letter_of, root_of = "/", "0", mac_files.cut, lambda root: root, lambda letter: letter
else:
    SLASH, NEXT, cut, letter_of, root_of = "\\", "]", lambda path: (path[:3], path[3:]), lambda root: root[0].upper(), lambda letter: f"{letter}:\\"       # NEXT: the sign after the slash. cut: (the root of the drive, the rest)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.restype, kernel32.CreateFileW.argtypes = w.HANDLE, [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p, w.DWORD, w.DWORD, w.HANDLE]
    kernel32.GetCurrentProcess.restype = w.HANDLE
    kernel32.SetPriorityClass.argtypes = [w.HANDLE, w.DWORD]
    kernel32.CloseHandle.argtypes = [w.HANDLE]
    kernel32.DeviceIoControl.argtypes = [w.HANDLE, w.DWORD, ctypes.c_void_p, w.DWORD, ctypes.c_void_p, w.DWORD, ctypes.c_void_p, ctypes.c_void_p]
    kernel32.ReadDirectoryChangesW.argtypes = [w.HANDLE, ctypes.c_void_p, w.DWORD, w.BOOL, w.DWORD, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]

TABLES = """
CREATE TABLE IF NOT EXISTS state(key TEXT PRIMARY KEY, value);
CREATE TABLE IF NOT EXISTS drives(id INTEGER PRIMARY KEY, number TEXT UNIQUE, letter TEXT, usb INTEGER);
CREATE TABLE IF NOT EXISTS folders(id INTEGER PRIMARY KEY, drive INTEGER, path TEXT COLLATE NOCASE, UNIQUE(drive, path));
CREATE TABLE IF NOT EXISTS files(id INTEGER PRIMARY KEY, folder INTEGER, name TEXT, kind INTEGER, size INTEGER, date INTEGER, words INTEGER);
CREATE INDEX IF NOT EXISTS f_folder ON files(folder);
CREATE INDEX IF NOT EXISTS f_kind ON files(kind);
CREATE INDEX IF NOT EXISTS f_date ON files(date);
CREATE INDEX IF NOT EXISTS f_size ON files(size);
CREATE TABLE IF NOT EXISTS words(id INTEGER PRIMARY KEY, word TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS posts(word INTEGER, file INTEGER, PRIMARY KEY(word, file)) WITHOUT ROWID;
"""


# ---- names ----
def split(text):
    """The words of a name. _ - . and other signs only separate them"""
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text).lower())


def stem(name):
    """Without a known ending. "report v1.2" has none"""
    ending = Path(name).suffix
    return name[:-len(ending)] if re.fullmatch(r"\.[A-Za-z0-9]{1,8}", ending) and not ending[1:].isdigit() else name


def fits(asked, name, inner=False):
    """How well a name fits to the words of the user, in any order: 4 exactly, 3 all words, 2 words that begin so, 1.5 inside of a word (only with inner), 1 with a small spelling mistake, 0 not"""
    a, b = split(asked), split(name)
    if not a or not b:
        return 0
    if a == b or a == split(stem(name)):
        return 4
    for points, same in ((3, lambda x, y: x == y), (2, lambda x, y: len(x) >= 3 and y.startswith(x)), (1.5, lambda x, y: inner and len(x) >= 4 and x in y), (1, near)):
        if all(any(same(x, y) or points <= 1.5 and y.startswith(x) and len(x) >= 3 or points == 1 and inner and len(x) >= 4 and x in y for y in b) for x in a):
            return points
    return 0


def free_name(p):
    """A name that is not taken: "report (2).pdf" """
    n, q = 2, Path(p)
    while os.path.lexists(q):
        q, n = Path(p).with_name(f"{Path(p).stem} ({n}){Path(p).suffix}"), n + 1
    return q


def renamed(p, name):
    """The new path. The ending stays if the user says none: "budget v1.2" has none"""
    ending = Path(name).suffix.lower()
    return p.with_name(name if p.is_dir() or not p.suffix or ending and (ending in KIND_OF or ending == p.suffix.lower()) else name + p.suffix)


def slips(word):
    """All words that near() calls the same: one letter missing, too much, different or swapped. For long words two"""
    letters = set(string.ascii_lowercase + string.digits) | set(word)

    def one(x):
        out = {x[:i] + x[i + 1:] for i in range(len(x))} | {x[:i] + x[i + 1] + x[i] + x[i + 2:] for i in range(len(x) - 1)}
        for c in letters:
            out |= {x[:i] + c + x[i + 1:] for i in range(len(x))} | {x[:i] + c + x[i:] for i in range(len(x) + 1)}
        return out
    if len(word) < 4:
        return {word}
    found = one(word)
    if len(word) >= 8:
        for i in range(len(word)):
            found |= one(word[:i] + word[i + 1:])
    return {x for x in found if len(x) >= 4 and near(word, x)}


# ---- drives ----
if MAC:
    from mac_files import Watch, drive_number, drives, is_usb, starts as places_to_read
else:
    def drive_number(root):
        """The number of the disk, or None if nothing is in the drive"""
        n = w.DWORD()
        old = kernel32.SetErrorMode(1)                           # no Windows box "please insert a disk"
        good = kernel32.GetVolumeInformationW(w.LPCWSTR(root), None, 0, ctypes.byref(n), None, None, None, 0)
        kernel32.SetErrorMode(old)
        return f"{n.value:08X}" if good else None

    def is_usb(root):
        """Pen drive, memory card or an outside disk: it can be pulled out, so its folder is never held open"""
        if kernel32.GetDriveTypeW(w.LPCWSTR(root)) == 2:
            return True
        h = kernel32.CreateFileW("\\\\.\\" + root[:2], 0, 3, None, 3, 0, None)
        if h in (None, w.HANDLE(-1).value):
            return False
        ask, out, n = (ctypes.c_uint32 * 3)(0, 0, 0), ctypes.create_string_buffer(1024), w.DWORD()
        good = kernel32.DeviceIoControl(h, 0x2D1400, ask, 12, out, 1024, ctypes.byref(n), None)
        kernel32.CloseHandle(h)
        return bool(good) and int.from_bytes(out.raw[28:32], "little") in (4, 7, 12, 13)      # FireWire, USB, SD, MMC

    def drives():
        """The roots of all disks of this PC, without network and CD"""
        mask = kernel32.GetLogicalDrives()
        return [f"{c}:\\" for i, c in enumerate(string.ascii_uppercase) if mask >> i & 1 and kernel32.GetDriveTypeW(w.LPCWSTR(f"{c}:\\")) in (2, 3)]

    def places_to_read():
        """What the index reads: every drive. On a Mac only the folder of the user and the other disks"""
        return drives()


def same(path):
    """One way of writing for comparing: a Mac has two for "é" """
    return unicodedata.normalize("NFC", os.path.normpath(path)).lower()


def settings(db):
    """The settings of Veronica. db: data/index/files.db"""
    return Settings(Path(db).parent.parent)


class Index:
    def __init__(self, db, starts=None):
        """starts: only these folders, for tests. None = all drives"""
        self.db, self.starts, self.lock = Path(db), starts and [str(s) for s in starts], threading.RLock()
        self.letters = {}                                    # {the row of a drive: its letter}
        self.db.parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(self.db, timeout=10, isolation_level=None, check_same_thread=False)
        try:
            self.con.execute("PRAGMA journal_mode=WAL")
            self.con.execute("PRAGMA synchronous=NORMAL")
            self.con.execute("PRAGMA cache_size=-16000")
            self.con.executescript(TABLES)
        except sqlite3.Error:                                # an open file can't be deleted
            self.con.close()
            raise
        self.word_ids, self.began, self.count, self.after = {}, 0.0, 0, None
        self.reload()

    def close(self):
        with self.lock:
            self.con.close()

    def reload(self):
        self.out = {same(x) for x in settings(self.db).get("leave_out")}

    def state(self, key, value=None):
        if value is not None:
            self.con.execute("INSERT OR REPLACE INTO state VALUES(?, ?)", (key, value))
        row = self.con.execute("SELECT value FROM state WHERE key = ?", (key,)).fetchone()
        return row and row[0]

    # ---- writing: many small changes go into one transaction, but never longer than 0.3 seconds: the other program wants to write too ----
    def _begin(self):
        if not self.con.in_transaction:
            self.con.execute("BEGIN IMMEDIATE")
            self.word_ids.clear()                            # the other program may have changed the words
            self.began = time.monotonic()

    def _commit(self, now=False):
        if self.con.in_transaction and (now or time.monotonic() - self.began > 0.3):
            self.con.execute("COMMIT")

    def _drive(self, root):
        """The row of this drive: (id, letter)"""
        number = drive_number(root)
        if not number:
            return None
        self._begin()
        self.con.execute("INSERT INTO drives(number, letter, usb) VALUES(?, ?, ?) ON CONFLICT(number) DO UPDATE SET letter = excluded.letter", (number, letter_of(root), is_usb(root)))
        return self.con.execute("SELECT id FROM drives WHERE number = ?", (number,)).fetchone()[0]

    def _folder_id(self, drive, path, make=False):
        row = self.con.execute("SELECT id FROM folders WHERE drive = ? AND path = ?", (drive, path)).fetchone()
        return row[0] if row else self.con.execute("INSERT INTO folders(drive, path) VALUES(?, ?)", (drive, path)).lastrowid if make else None

    def _word(self, word):
        n = self.word_ids.get(word)
        if n is None:
            row = self.con.execute("SELECT id FROM words WHERE word = ?", (word,)).fetchone()
            n = self.word_ids[word] = row[0] if row else self.con.execute("INSERT INTO words(word) VALUES(?)", (word,)).lastrowid
        return n

    def _add(self, folder, name, is_folder, size, date):
        words = set(split(name if is_folder else stem(name)))
        n = self.con.execute("INSERT INTO files(folder, name, kind, size, date, words) VALUES(?, ?, ?, ?, ?, ?)", (folder, name, NUMBER["folder"] if is_folder else KIND_OF.get(os.path.splitext(name)[1].lower(), 0), size, date, len(words))).lastrowid
        self.con.executemany("INSERT OR IGNORE INTO posts VALUES(?, ?)", [(self._word(x), n) for x in words])
        self.count += 1

    def _remove(self, rows):
        """rows: [(id, name, is it a folder)]"""
        self.con.executemany("DELETE FROM posts WHERE word = ? AND file = ?", [(self._word(x), i) for i, name, is_folder in rows for x in set(split(name if is_folder else stem(name)))])
        self.con.executemany("DELETE FROM files WHERE id = ?", [(i,) for i, _, _ in rows])

    def _below(self, path):
        """A condition for a folder and everything in it"""
        return ("(d.path = ? OR d.path >= ? AND d.path < ?)", [path, path + SLASH, path + NEXT]) if path else ("1", [])

    def _remove_below(self, drive, path):
        """Everything in a folder that is gone"""
        rule, values = self._below(path)
        while True:
            self._begin()
            rows = self.con.execute(f"SELECT f.id, f.name, f.kind = 1 FROM files f JOIN folders d ON d.id = f.folder WHERE d.drive = ? AND {rule} LIMIT 5000", [drive, *values]).fetchall()
            self._remove(rows)
            self._commit()
            if len(rows) < 5000:
                break
        self._begin()
        self.con.execute(f"DELETE FROM folders AS d WHERE d.drive = ? AND {rule}", [drive, *values])

    # ---- which files belong into the index ----
    def _skip(self, parent, name, s):
        """parent: the full path of the folder"""
        if MAC:
            return mac_files.hidden(name, s) or stat.S_ISDIR(s.st_mode) and (name.lower().startswith("node_modules") or name.lower() in SKIP or os.path.join(parent, name).lower() in PLACES or same(os.path.join(parent, name)) in self.out)
        if s.st_file_attributes & (stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM) or name.startswith((".", "~$", "$")) or getattr(s, "st_reparse_tag", 0) in (stat.IO_REPARSE_TAG_SYMLINK, stat.IO_REPARSE_TAG_MOUNT_POINT):
            return True
        if not stat.S_ISDIR(s.st_mode):
            return False
        low, full = name.lower(), os.path.join(parent, name).lower()
        return low in SKIP or low.startswith("node_modules") or len(parent) <= 3 and low in SYSTEM or full in PLACES or same(full) in self.out

    def _is_folder(self, name, s):
        """A package of a Mac, for example a photo library, counts as one file: nobody looks into it"""
        return stat.S_ISDIR(s.st_mode) and not (MAC and os.path.splitext(name)[1].lower() in mac_files.PACKAGES)

    def _read(self, folder):
        """{name: (is folder, size, date)} of one folder. None: Windows does not let us in, {}: it is gone"""
        out = {}
        try:
            with os.scandir(folder) as entries:
                for e in entries:
                    try:
                        s = e.stat(follow_symlinks=False)
                        if not self._skip(folder, e.name, s):
                            is_folder = self._is_folder(e.name, s)
                            out[e.name] = (is_folder, 0 if is_folder else s.st_size, int(s.st_mtime))
                    except (OSError, ValueError):
                        pass
        except FileNotFoundError:
            return {}
        except OSError:
            return None
        return out

    # ---- reading the disk ----
    def _one_folder(self, drive, path):
        """Compares one folder with the index. Returns the folders in it: [(path, is it new)]"""
        root = root_of(self.letters[drive])
        disk = self._read(root + path)
        if disk is None:
            return []
        for name in disk:
            try:
                name.encode("utf-8")
            except UnicodeEncodeError:                       # half of a sign: Windows allows it, SQLite does not
                disk = {k: v for k, v in disk.items() if k.isprintable()}
                break
        self._begin()
        fid = self._folder_id(drive, path, True)
        known, gone, inner = {}, [], path + SLASH if path else ""
        for i, name, kind, size, date in self.con.execute("SELECT id, name, kind, size, date FROM files WHERE folder = ?", (fid,)).fetchall():
            now = disk.get(name)
            if now is None or now[0] != (kind == 1) or name in known:
                gone.append((i, name, kind == 1))
            else:
                known[name] = True
                if now[1:] != (size, date):
                    self.con.execute("UPDATE files SET size = ?, date = ? WHERE id = ?", (now[1], now[2], i))
        self._remove(gone)
        for _, name, is_folder in gone:
            if is_folder:
                self._remove_below(drive, inner + name)
        self._begin()
        for name, (is_folder, size, date) in disk.items():
            if name not in known:
                self._add(fid, name, is_folder, size, date)
        self._commit()
        return [(inner + name, name not in known) for name, x in disk.items() if x[0]]

    def sync(self, start, step=lambda: None):
        """Everything below a folder: only what is different is written"""
        root = cut(start)[0]
        drive = self._drive(root)
        if drive is None:
            return False
        self.letters = {**self.letters, drive: letter_of(root)}
        if same(start) in self.out:      # a whole drive that the user has left out
            self._remove_below(drive, cut(os.path.normpath(start))[1])
            self._commit(True)
            return True
        stack = [cut(os.path.normpath(start))[1]]
        while stack:
            stack += [p for p, _ in self._one_folder(drive, stack.pop())]
            step()
        self._commit(True)
        return True

    def update(self, path, new=False):
        """One file or folder was made, changed or deleted. new: a folder that may have other things in it now"""
        path = os.path.normpath(path)
        parent, name = os.path.split(path)
        with self.lock:
            drive = self._drive(cut(path)[0])
            fid = drive and self._folder_id(drive, cut(parent)[1])
            if not name or not fid:                          # its folder is not in the index, so it is not either
                return self._commit(True)
            self.letters = {**self.letters, drive: letter_of(cut(path)[0])}
            try:
                s = os.lstat(path)
                real = None if self._skip(parent, name, s) else (self._is_folder(name, s), s.st_size, int(s.st_mtime))
            except (OSError, ValueError):
                real = None
            self._begin()
            rows = self.con.execute("SELECT id, name, kind = 1 FROM files WHERE folder = ? AND name = ? COLLATE NOCASE", (fid, name)).fetchall()
            same = real and len(rows) == 1 and rows[0][2] == real[0] and not (real[0] and new)
            if same:
                self.con.execute("UPDATE files SET size = ?, date = ? WHERE id = ?", (0 if real[0] else real[1], real[2], rows[0][0]))
            else:
                self._remove(rows)
                for _, old, is_folder in rows:
                    if is_folder:
                        self._remove_below(drive, cut(path)[1])
                if real:
                    self._begin()
                    self._add(fid, name, real[0], 0 if real[0] else real[1], real[2])
                    if real[0]:
                        self.sync(path)
            self._commit(True)

    def leave_out(self, path):
        """The user does not want this folder any more"""
        path = os.path.normpath(path)
        with self.lock:
            self.reload()
            drive = self._drive(cut(path)[0])
            if drive:
                self._remove_below(drive, cut(path)[1])
                if MAC and not path.isascii():               # it can be in the index in the other way of writing
                    for (x,) in self.con.execute("SELECT path FROM folders WHERE drive = ?", (drive,)).fetchall():
                        if same(x) == same(cut(path)[1]):
                            self._remove_below(drive, x)
            self._commit(True)
        self.update(path)

    # ---- searching ----
    def _here(self):
        """The drives that are connected now: {id: letter}"""
        out = {}
        numbers = {drive_number(r): letter_of(r) for r in drives()}
        for i, number, letter in self.con.execute("SELECT id, number, letter FROM drives").fetchall():
            if number in numbers:
                out[i] = numbers[number]
        return out

    def search(self, query=None, kind=None, folders=None, when=None, big=None, order=None, most=50):
        """([{"path", "name", "folder", "size", "date"}], how many). Only files that exist now. when: (from, to), big: ("above" or "below", bytes). Best names first, then newest first
        Only the best kind of fitting counts: if a name fits exactly, small spelling mistakes are not looked for"""
        with self.lock:
            here = self._here()
            rules, values = [f"d.drive IN ({','.join(map(str, here)) or 'NULL'})"], []
            if kind:
                rules.append(f"f.kind = {NUMBER[kind]}")
            if when:
                rules.append("f.date >= ? AND f.date < ?")
                values += [when[0].timestamp(), when[1].timestamp()]
            if big:
                rules.append(f"f.kind != 1 AND f.size {'>' if big[0] == 'above' else '<'} ?")
                values.append(big[1])
            if folders is not None:
                parts = []
                for f in folders:
                    drive = next((i for i, c in here.items() if c == letter_of(cut(str(f))[0])), None)
                    if drive is not None:
                        rule, v = self._below(cut(os.path.normpath(str(f)))[1])
                        parts.append(f"f.folder IN (SELECT id FROM folders d WHERE d.drive = {drive} AND {rule})")
                        values += v
                rules.append("(" + (" OR ".join(parts) or "0") + ")")
            words = split(query) if query else []
            if query and not words:
                return [], 0
            endings = [x for x in words if "." + x in KIND_OF and len(words) > 1]            # "budget xlsx": the ending is not in the words of the index
            words = [x for x in words if x not in endings] or words
            rules += ["lower(f.name) LIKE ?"] * len(endings)
            values += ["%." + x for x in endings]
            for level in (4, 3, 2, 1.5, 1) if words else (0,):
                more, extra = [], []
                for x in dict.fromkeys(words):
                    which, v = self._words(x, level)
                    more.append(f"f.id IN (SELECT file FROM posts WHERE word IN ({which}))")
                    extra += v
                if level == 4:
                    more.append(f"f.words = {len(set(words))}")
                found, total = self._get(rules + more, values + extra, here, when, big, order, most)
                if found:
                    return found, total
            return [], 0

    def _words(self, x, level):
        if level >= 3:
            return "SELECT id FROM words WHERE word = ?", [x]
        rule, v = "word = ?", [x]
        if len(x) >= 3:
            rule, v = "word >= ? AND word < ?", [x, x + "\U0010ffff"]
        if level <= 1.5 and len(x) >= 4:
            rule, v = "word LIKE ?", [f"%{x}%"]
        if level == 1:
            other = sorted(slips(x))
            rule, v = f"({rule}) OR word IN ({','.join('?' * len(other))})", v + other
        return f"SELECT id FROM words WHERE {rule}", v

    def _get(self, rules, values, here, when, big, order, most):
        sort = {"newest": "f.date DESC", "oldest": "f.date", "biggest": "f.size DESC", "smallest": "f.size"}.get(order, "f.date DESC")
        if order in ("biggest", "smallest"):
            rules = rules + ["f.kind != 1"]
        base, good, skip, stale = f"FROM files f JOIN folders d ON d.id = f.folder WHERE {' AND '.join(rules)}", [], 0, []
        total = self.con.execute(f"SELECT count(*) {base}", values).fetchone()[0]
        while len(good) < most and skip < min(total, 5000):
            rows = self.con.execute(f"SELECT d.drive, d.path, f.name, f.kind, f.size, f.date {base} ORDER BY {sort} LIMIT ? OFFSET ?", [*values, most * 2, skip]).fetchall()
            if not rows:
                break
            skip += len(rows)
            for drive, folder, name, kind, size, date in rows:
                path = os.path.join(root_of(here[drive]) + folder, name)
                try:                                         # does it still exist, and is it still like that?
                    s = os.lstat(path)
                except (OSError, ValueError):
                    stale.append(path)
                    continue
                size, new = 0 if kind == 1 else s.st_size, int(s.st_mtime)
                if (new, size) != (date, size) or new != date:
                    stale.append(path)
                if when and not when[0].timestamp() <= s.st_mtime < when[1].timestamp() or big and (size > big[1]) != (big[0] == "above"):
                    continue
                good.append({"path": path, "name": name, "folder": os.path.dirname(path), "size": size, "date": s.st_mtime})
        gone = sum(not os.path.lexists(p) for p in stale)
        good.sort(key=lambda x: x["size"] if order in ("biggest", "smallest") else x["date"], reverse=order not in ("oldest", "smallest"))
        for p in stale[:20]:
            try:
                self.update(p)
            except sqlite3.OperationalError:                 # the other program writes just now: the next time
                break
        return good[:most], max(len(good[:most]), total - gone)

    def about(self):
        """For the window"""
        with self.lock:
            return {"files": self.con.execute("SELECT count(*) FROM files").fetchone()[0], "ready": self.state("ready"), "building": self.state("building")}


# ---- the helper program ----------------------------------------------------------------------------------------------------------

if not MAC:
    class Watch(threading.Thread):
        """Listens to one drive. It only puts names into the queue, so it is fast enough for many changes at once"""

        def __init__(self, start, news):
            super().__init__(daemon=True)
            self.start_folder, self.news = start, news
            self.handle = kernel32.CreateFileW(start, 1, 7, None, 3, 0x02000000, None)
            self.good = self.handle not in (None, w.HANDLE(-1).value)

        def run(self):
            buffer, n = ctypes.create_string_buffer(1 << 20), w.DWORD()
            while self.good:
                if not kernel32.ReadDirectoryChangesW(self.handle, buffer, len(buffer), True, 0x1 | 0x2 | 0x8 | 0x10 | 0x4, ctypes.byref(n), None, None):
                    self.good = False
                    self.news.put(("lost", self.start_folder))
                    return
                if not n.value:                                  # too many changes at once: Windows has thrown them away
                    self.news.put(("all", self.start_folder))
                    continue
                raw, at = buffer.raw[:n.value], 0
                while True:
                    following, action, size = (int.from_bytes(raw[at + i:at + i + 4], "little") for i in (0, 4, 8))
                    name = raw[at + 12:at + 12 + size].decode("utf-16-le", "replace")
                    if not any(p in SKIP or p.startswith((".", "$", "~$")) for p in name.lower().split("\\")):
                        self.news.put((action, os.path.join(self.start_folder, name)))
                    if not following:
                        break
                    at += following


def helper(db, starts):
    """The own program. It ends when Veronica ends"""
    background = os.nice(10) < 0 if MAC else kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), 0x00100000)        # lowest priority for the processor, the disk and the memory
    news = queue.Queue()

    def orders():
        for line in sys.stdin:
            news.put(("order", line.strip()))
        os._exit(0)                                          # Veronica is gone
    threading.Thread(target=orders, daemon=True).start()
    x = None
    try:
        x = Index(db, starts)
        x.con.execute("SELECT count(*) FROM (SELECT 1 FROM files LIMIT 1)")
    except sqlite3.DatabaseError as e:                       # broken: it can be made again
        log.error("the file index", e)
        if x:
            x.close()
        delete(db)                                           # PermissionError: the window has it open too, see main()
        x = Index(db, starts)
    watches, seen, all_again = {}, {}, {}

    def note():
        if time.monotonic() - note.last > 1:
            note.last = time.monotonic()
            x._begin()
            x.state("building", x.count)
            x._commit(True)
    note.last = 0.0

    def read_all(places):
        began = time.time()
        for start in places:
            root = cut(start)[0]
            if start not in watches and not is_usb(root):
                watches[start] = Watch(start, news)          # first listen, then read: nothing is lost between
                if watches[start].good:
                    watches[start].start()
            try:
                x.sync(start, note)
            except sqlite3.OperationalError:                 # the other program was busy for 10 seconds
                all_again[start] = time.monotonic() + 30
            seen[start] = (drive_number(root), time.monotonic())
        return time.time() - began
    now = lambda: [s for s in starts or places_to_read() if drive_number(cut(s)[0])]
    seconds = read_all(now())
    x._begin()
    if not x.state("first seconds"):
        x.state("first seconds", round(seconds, 1))
        x.con.execute("ANALYZE")
    x.state("ready", time.time())
    x.state("building", 0)
    x._commit(True)
    if background:
        kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), 0x00200000)
        kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), 0x00004000)                 # still below normal
    looked = time.monotonic()
    while True:
        paths, end = {}, None
        while end is None or time.monotonic() < end:
            try:
                kind, path = news.get(timeout=2 if end is None else max(0.01, end - time.monotonic()))
            except queue.Empty:
                break
            end = end or time.monotonic() + 0.3
            if kind == "order":
                x.reload()
                all_again.update({s: 0 for s in now()})
            elif kind == "all":
                all_again.setdefault(path, time.monotonic() + 5)
            elif kind == "lost":
                watches.pop(path, None)
                all_again[path] = time.monotonic() + 5
            else:
                paths[path] = paths.get(path) or kind in (1, 5)
        many = {}
        for p in paths:
            many.setdefault(os.path.dirname(p), []).append(p)
        try:
            for folder in sorted(many, key=len):
                if len(many[folder]) > 200:                  # quicker to compare the whole folder
                    with x.lock:
                        drive = x._drive(cut(folder)[0])
                        if drive and x._folder_id(drive, cut(folder)[1]):
                            x.letters = {**x.letters, drive: letter_of(cut(folder)[0])}
                            fresh = x._one_folder(drive, cut(folder)[1])
                            for path, new in fresh:
                                if new or paths.get(os.path.join(folder, os.path.basename(path))):
                                    x.sync(cut(folder)[0] + path)
                        x._commit(True)
                else:
                    for p in sorted(many[folder], key=len):
                        x.update(p, paths[p])
        except sqlite3.OperationalError:
            if x.con.in_transaction:
                x.con.execute("ROLLBACK")
            all_again.update({s: time.monotonic() + 10 for s in now()})
        t = time.monotonic()
        if t - looked > 3:                                   # a new drive, or one that can't be listened to
            looked = t
            here = now()
            for s in [s for s in seen if s not in here]:
                seen.pop(s)
                watches.pop(s, None)
            for s in here:
                if s not in seen or seen[s][0] != drive_number(cut(s)[0]) or s not in watches and t - seen[s][1] > 300:
                    all_again.setdefault(s, 0)
        due = [s for s, when in all_again.items() if when <= t]
        for s in due:
            del all_again[s]
        if due:
            read_all([s for s in due if drive_number(cut(s)[0])])
            x._begin()
            x.state("building", 0)
            x._commit(True)


BROKEN = 3


class Helper:
    """Starts and stops the helper program"""

    def __init__(self, db, starts=None):
        self.db, self.starts, self.program, self.began = Path(db), starts, None, 0.0

    def start(self):
        if not self.program or self.program.poll() is not None:
            self.db.parent.mkdir(parents=True, exist_ok=True)
            self.began = time.monotonic()
            self.program = subprocess.Popen(home.command("file_index.py", str(self.db), *map(str, self.starts or [])), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0 if MAC else 0x08000000, cwd=str(HERE))

    def again(self):
        """The settings are different"""
        try:
            self.program.stdin.write(b"again\n")
            self.program.stdin.flush()
        except (OSError, AttributeError, ValueError):
            self.start()

    def stop(self):
        if self.program:
            try:
                self.program.stdin.close()
                self.program.wait(5)
            except (OSError, subprocess.TimeoutExpired):
                self.program.kill()
                self.program.wait(5)
            self.program = None


def delete(db):
    """The whole index, for good"""
    for end in ("", "-wal", "-shm"):
        Path(str(db) + end).unlink(missing_ok=True)


def main(args):
    log.start(Path(args[0]).parent.parent)
    log.catch_all()
    try:
        helper(Path(args[0]), args[1:] or None)
    except (sqlite3.DatabaseError, PermissionError) as e:
        if isinstance(e, sqlite3.OperationalError):          # only busy
            raise
        log.error("the file index", e)
        os._exit(BROKEN)                                     # the window closes its own connection, deletes the file and starts this again


if __name__ == "__main__":
    main(sys.argv[1:])
