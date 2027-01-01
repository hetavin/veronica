"""python test_mac.py [part ...]      The Mac parts: safety checks, files, Trash, apps, Keychain, file index, information. Only on a Mac.
Every file is in an own folder that is deleted at the end. System folders are only looked at. It opens and quits TextEdit and Calculator, and changes the volume and sets it back.
For the Macs of GitHub. On your own Mac: only if TextEdit and Calculator are closed (it checks that first)."""
import json, os, plistlib, shutil, stat, subprocess, sys, tempfile, threading, time, uuid
from pathlib import Path
import safety                                                # first: it takes in mac_safety
import file_index as fi
import mac, mac_files, mac_rings, mac_safety, private
from check_tools import TOOLS
from engine import PlanError
from mac_tools import NOT_YET, READY, Mac
from pretend import Pretend
from runner import Runner, lines
from safety import SAY, Gate, Refused
from test_count import Count
from test_translate import Script, ready

count = Count("mac")
ok, PATH, S1 = count.ok, "{{steps.s1.output.path}}", "{{steps.s1.output."
HOME = Path(os.path.realpath(Path.home()))
TOP = HOME / f"veronica_test_{uuid.uuid4().hex[:8]}"


def put(name, text="x"):
    p = TOP / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


class World:
    def __init__(self, name="engine", tools=None):
        self.asked, self.told, self.answer = [], [], True
        self.t = Mac(TOP / ".state" / name, [TOP], self.told.append)
        self.r = Runner(Script(), TOP / ".state" / name, self._ask, tools=tools or self.t.tools, front=lambda: None, wait=20)
        self.t.later = self.r.engine.later

    def _ask(self, q):
        self.asked.append(q["question"])
        a = self.answer
        return 0 if a is True and q.get("choices") else a

    def undo(self):
        return self.r.engine.undo(self.last)

    def run(self, *steps):
        p = ready(*steps)
        del p["status"]
        try:
            r = self.r.engine.run({"plan_version": "2", "goal": "", **p})
        except PlanError as e:
            return {"ok": False, "how": ["refused"], "lines": [str(e.say)], "out": [None]}
        self.last = r["run_id"]
        return {**r, "how": [x.get("reason") or x["status"] for x in r["steps"].values()], "lines": lines(r), "out": [x.get("output") for x in r["steps"].values()]}


def refused(fn, *a):
    try:
        fn(*a)
    except Refused as e:
        return e.args[0]
    return None


def paths():
    """Where nothing may be changed, whatever way the path is written"""
    link = TOP / "link"
    link.symlink_to("/System/Library")
    (TOP / "lib").symlink_to(HOME / "Library")
    bad = ["/", "/System/Library/x", "/system/library/x", "/Library/x", "/Applications/Safari.app", "/usr/local/x", "/private/etc/hosts", "/etc/hosts", "/tmp/x", "/var/x", "/opt/x", "/Volumes", "/Users", "/Users/Shared/x", "/Users/other/Documents/x",
           "/System/Volumes/Data" + str(HOME) + "/Documents/x", str(HOME / "Library/Preferences/x"), str(HOME / "LIBRARY/x"), "~/Library/x", str(HOME / "Applications/x"), str(HOME / ".ssh/id"), str(HOME / ".zshrc"), str(HOME / "Documents/.hidden/x"),
           str(link / "x"), str(TOP / "lib/x"), str(TOP / "../../../etc/hosts"), str(TOP / "../Library/x"), "//System/Library/x", str(HOME / "Documents/My.app/Contents/x"), str(HOME / "Pictures/Photos Library.photoslibrary"),
           str(HOME / "Pictures/Photos Library.photoslibrary/originals/a.jpg"), "/Volumes/not here/x", "/.vol/1/2", "/dev/disk0", "/Volumes/Macintosh HD/System/x", "/Network/x"]
    for p in bad:
        ok(refused(lambda: safety.own(safety.real_path(p))), f"nothing is changed in {p}")
    for p in ("x", "Documents/x", "", " ", None, 5, "~other/x", "C:\\x", "/a\nb", "/a\x00b", "file:///etc/hosts", "https://example.com"):
        ok(refused(safety.real_path, p) == SAY["not_full"], f"no full path: {p!r}")
    ok(refused(safety.real_path, str(TOP / "*.txt")) == SAY["many"], "many files")
    good = put("Documents/good.txt")
    for p in (good, str(good).upper().replace(str(TOP).upper(), str(TOP)), str(TOP / "x/../Documents/good.txt"), str(good).replace(str(HOME), "~")):
        ok(not refused(lambda: safety.own(safety.real_path(str(p)))), "an own file is fine")
    for p in [HOME, HOME.parent, Path("/"), Path("/Volumes"), HOME / "Documents", HOME / "Desktop", HOME / "Movies", TOP / "Documents"]:
        ok(refused(safety.not_main, p) == SAY["main"], f"a main folder stays: {p}")
    for n in ("a/b", "a:b", ".hidden", "", " ", "a ", "a.", "..", "a\nb", "a" * 201, "é" * 150):
        ok(refused(safety.good_name, n) == SAY["bad_name"], f"a bad name: {n[:20]!r}")
    hidden = put("Documents/secret/a.txt")
    os.chflags(hidden.parent, stat.UF_HIDDEN)
    ok(refused(safety.own, hidden) == SAY["hidden"], "a folder that is hidden in the Finder")
    ok(safety.drive_type(good) == 3 and safety.drive_type(TOP / "not/here") == 3, "the own disk")
    ok(mac_safety.inside("/Users/E\u0301va/x", "/Users/\u00c9va"), "two ways to write the same letter")


def programs():
    """No program starts from a file"""
    w = World("programs")
    for n in ("a.command", "a.sh", "a.app", "a.pkg", "a.dmg", "a.scpt", "a.applescript", "a.workflow", "a.terminal", "a.webloc", "a.fileloc", "a.mobileconfig", "a.py", "a.jar", "a.COMMAND", "a.command ", "tool", "a.exe"):
        p = put(f"Downloads/{n}", "#!/bin/sh\ntouch /tmp/veronica_ran\n")
        r = w.run(("file.open", {"path": str(p)}))
        ok(not r["ok"] and r["how"] == ["refused"], f"{n} is not opened: {r['lines']}")
    p = put("Downloads/data.xyz", "#!/bin/sh\n")
    p.chmod(0o755)
    ok(w.run(("file.open", {"path": str(p)}))["how"] == ["refused"], "the right to run and an unknown ending")
    app = TOP / "Downloads/Just a folder/Contents/MacOS"
    app.mkdir(parents=True)
    ok(w.run(("file.open", {"path": str(TOP / "Downloads/Just a folder")}))["how"] == ["refused"], "a program that looks like a folder")
    (TOP / "Downloads/report.txt").symlink_to("/System/Applications/Calculator.app")
    ok(w.run(("file.open", {"path": str(TOP / "Downloads/report.txt")}))["how"] == ["refused"], "a link to a program")
    from Foundation import NSURL, NSURLBookmarkCreationSuitableForBookmarkFile
    alias = TOP / "Downloads/letter.txt"
    url = NSURL.fileURLWithPath_("/System/Applications/Calculator.app")
    data, _ = url.bookmarkDataWithOptions_includingResourceValuesForKeys_relativeToURL_error_(NSURLBookmarkCreationSuitableForBookmarkFile, None, None, None)
    made, _ = NSURL.writeBookmarkData_toURL_options_error_(data, NSURL.fileURLWithPath_(str(alias)), 0, None)
    r = w.run(("file.open", {"path": str(alias)}))
    ok(made and r["how"] == ["refused"], f"an alias to a program that is called letter.txt: {made} {r['lines']}")
    ok(w.t._runs_files("/System/Applications/Utilities/Terminal.app") and w.t._runs_files("/System/Applications/Automator.app") and not w.t._runs_files("/System/Applications/TextEdit.app"), "apps that run files")
    ok(not Path("/tmp/veronica_ran").exists(), "nothing has run")
    ok(w.run(("fs.rename", {"path": str(put("Documents/y.txt")), "name": "y.command"}))["how"] == ["refused"], "a text does not become a program")


def gate():
    """Keys, terminals, and only a real Yes"""
    g = lambda answer=True, front=None: Gate(lambda q: answer, wait=1, front=lambda: front)
    step = lambda tool, args: {"id": "s1", "tool": tool, "args": args}
    note = {"process": "TextEdit", "class": "com.apple.TextEdit", "title": ""}
    for keys in ("cmd alt delete", "cmd shift delete", "cmd delete", "shift delete", "alt backspace"):
        if all(k in TOOLS["ui.press"]["inputs"]["keys"]["values"] for k in keys.split()):
            ok(g(True, note).step(step("ui.press", {"keys": keys}), {"keys": keys})["do"] == "refused", f"{keys} never")
    for name, i in (("Terminal", "com.apple.Terminal"), ("iTerm2", "com.googlecode.iterm2"), ("Anything", "com.apple.Terminal"), ("Script Editor", "x"), ("Shortcuts", ""), ("", ""), ("Ghostty", "com.mitchellh.ghostty")):
        ok(g(True, {"process": name, "class": i, "title": ""}).step(step("ui.type", {"text": "ls"}), {"text": "ls"})["do"] == "refused", f"no typing into {name} {i}")
    p = put("Documents/ask.txt")
    for answer in (False, None, "yes", 1, "y"):
        ok(g(answer).step(step("fs.delete", {"path": str(p)}), {"path": str(p)})["do"] == "denied", f"{answer!r} is no Yes")
    r = Gate(lambda q: time.sleep(3) or True, wait=0.3, front=lambda: None).step(step("fs.delete", {"path": str(p)}), {"path": str(p)})
    ok(r["do"] == "denied" and (r["question"] or "").startswith("Delete ask.txt"), f"no answer means no: {r}")

    def swap(q):
        p.unlink()
        p.write_text("another one")
        return True
    ok(Gate(swap, front=lambda: None).step(step("fs.delete", {"path": str(p)}), {"path": str(p)})["do"] == "refused", "another file with the same name after the question")
    for n in ("Finder", "Dock", "finder", "loginwindow", "veronica"):
        ok(refused(safety.fixed_case, step("app.close", {"name": n}), {"name": n}) == SAY["windows_itself"], f"{n} is not closed")
    ok(not any("Recycle" in x or "Windows" in x for x in SAY.values()), "the sentences are for a Mac")


def never_over():
    """The most important difference: a Mac writes over files without a word"""
    a, b = put("Documents/a.txt", "new"), put("Desktop/a.txt", "old")
    for fn in (mac.rename, mac.copy_file, mac.move_file):
        try:
            fn(a, b)
            ok(False, f"{fn.__name__} did not say no")
        except FileExistsError:
            ok(a.read_text() == "new" and b.read_text() == "old", f"{fn.__name__} changed nothing")
    ok(not list(b.parent.glob("Veronica copies*")), "no half copy stays")
    empty = TOP / "Desktop/empty"
    empty.mkdir()
    (TOP / "Documents/full").mkdir()
    try:
        mac.rename(TOP / "Documents/full", empty)
        ok(False, "a folder replaced an empty folder")
    except FileExistsError:
        ok(True, "")
    dead = TOP / "Desktop/dead"
    dead.symlink_to(TOP / "nowhere")
    try:
        mac.rename(a, dead)
        ok(False, "a file replaced a link")
    except FileExistsError:
        ok(a.exists(), "")
    # many at the same time on one name: exactly one wins, nobody's text is lost
    for turn in range(30):
        new, won = TOP / f"Desktop/race{turn}", []
        files = [put(f"Documents/race{turn}_{i}", str(i)) for i in range(6)]
        go = threading.Barrier(6)

        def work(f):
            go.wait()
            try:
                mac.rename(f, new)
                won.append(f)
            except FileExistsError:
                pass
        ts = [threading.Thread(target=work, args=(f,)) for f in files]
        [t.start() for t in ts], [t.join() for t in ts]
        ok(len(won) == 1 and sum(f.exists() for f in files) == 5, f"race {turn}: {len(won)} won")
    ok(subprocess.run(["/usr/bin/xattr", "-w", "com.apple.quarantine", "0081;0;Test;", str(a)]).returncode == 0, "mark")
    mac.copy_file(a, TOP / "Desktop/marked.txt")
    ok("com.apple.quarantine" in subprocess.run(["/usr/bin/xattr", str(TOP / "Desktop/marked.txt")], capture_output=True, text=True).stdout, "the mark from the internet stays on a copy")


def files():
    w = World("files")
    a, b = put("Downloads/letter.txt", "new"), put("Documents/letter.txt", "old")
    for tool in ("fs.copy", "fs.move"):
        r = w.run((tool, {"path": str(a), "folder": "Documents"}))
        ok(r["lines"] == ["There is already a file with the name letter.txt in Documents."] and a.read_text() == "new" and b.read_text() == "old", f"{tool} onto a taken name: {r['lines']}")
    p = put("Downloads/holiday.txt", "sun")
    r = w.run(("fs.pick", {"query": "holiday"}), ("fs.copy", {"path": PATH, "folder": "Pictures"}))
    ok(r["ok"] and (TOP / "Pictures/holiday.txt").read_text() == "sun" and p.exists(), f"copy {r['lines']}")
    u = w.undo()
    ok(u["ok"] and not (TOP / "Pictures/holiday.txt").exists(), "undo a copy")
    r = w.run(("fs.move", {"path": str(p), "folder": "Pictures"}))
    ok(r["ok"] and not p.exists() and (TOP / "Pictures/holiday.txt").read_text() == "sun", f"move {r['lines']}")
    ok(w.undo()["ok"] and p.read_text() == "sun", "undo a move")
    r = w.run(("fs.rename", {"path": str(p), "name": "trip"}))
    ok(r["ok"] and (p.parent / "trip.txt").read_text() == "sun", f"rename {r['lines']}")
    ok(w.undo()["ok"] and p.exists(), "undo a rename")
    r = w.run(("fs.rename", {"path": str(p), "name": "Holiday"}))
    ok(r["ok"] and "Holiday.txt" in os.listdir(p.parent), f"only other capital letters: {r['lines']}")
    w.undo()
    ok(w.run(("fs.rename", {"path": str(a), "name": "holiday"}))["ok"] is False and a.read_text() == "new" and p.read_text() == "sun", "rename onto a taken name")
    pack = TOP / "Documents/budget.numbers"
    pack.mkdir()
    (pack / "Index.zip").write_text("i")
    r = w.run(("fs.rename", {"path": str(pack), "name": "plan"}))
    ok(r["ok"] and (TOP / "Documents/plan.numbers/Index.zip").exists(), f"a package keeps its ending: {r['lines']}")
    ok(w.run(("fs.move", {"path": str(TOP / "Documents/plan.numbers/Index.zip"), "folder": "Desktop"}))["how"] == ["refused"], "nothing is taken out of a package")
    r = w.run(("fs.create_folder", {"name": "Neu", "folder": "Documents"}))
    ok(r["ok"] and (TOP / "Documents/Neu").is_dir(), "make a folder")
    first = w.last
    ok(not w.run(("fs.create_folder", {"name": "neu", "folder": "Documents"}))["ok"], "the same folder again")
    w.last = first
    ok(w.undo()["ok"] and not (TOP / "Documents/Neu").exists(), "undo a new folder")
    # a folder with things in it, and one with a link
    for i in range(3):
        put(f"Documents/big/in/{i}.txt", "x" * 1000)
    r = w.run(("fs.copy", {"path": str(TOP / "Documents/big"), "folder": "Desktop"}))
    ok(r["ok"] and len(list((TOP / "Desktop/big/in").iterdir())) == 3, f"copy a folder {r['lines']}")
    (TOP / "Documents/big/l").symlink_to("/etc")
    r = w.run(("fs.copy", {"path": str(TOP / "Documents/big"), "folder": "Pictures"}))
    ok(not r["ok"] and not (TOP / "Pictures/big").exists(), f"a folder with a link: {r['lines']}")
    ok("free" in w.run(("fs.space", {}))["out"][0]["text"] and not w.run(("fs.space", {"folder": "D drive"}))["ok"], "free space")
    ok(not w.run(("fs.move", {"path": str(p), "folder": "C drive"}))["ok"] and p.exists(), "no drive letters")
    r = w.run(("fs.search", {"query": "letter"}))
    ok(r["out"][0]["count"] >= 2, f"search {r['out'][0]}")
    ok(w.run(("file.reveal", {"path": str(p)}))["ok"], "show it in the Finder")


def trash():
    w = World("trash")
    p = put("Documents/bill 7x.txt", "money")
    w.answer = False
    r = w.run(("fs.delete", {"path": str(p)}))
    ok(r["how"] == ["denied"] and p.exists() and len(w.asked) == 1 and "bill 7x.txt" in w.asked[0], f"no means no: {w.asked}")
    w.answer = True
    r = w.run(("fs.delete", {"path": str(p)}))
    place = Path(r["out"][0]["in_bin"][0])
    ok(r["ok"] and not p.exists() and place.read_text() == "money" and mac.is_trash(place.parent), f"into the Trash: {r['lines']} {place.parent}")
    ok(any("Trash" in x for x in r["lines"]), r["lines"])
    raw = w.t.trash.read_text()
    ok("bill" not in raw and "locked" in raw, "the list of the Trash is locked")
    ok(any("bill 7x.txt" in x for x in w.run(("bin.list", {}))["out"][0]["items"]), "in the list")
    p.write_text("another")                                  # the old place is taken: never over it
    r = w.run(("bin.restore", {"query": "bill 7x"}))
    ok(p.read_text() == "another" and (not r["ok"] or (p.parent / "bill 7x (2).txt").read_text() == "money"), f"back beside the new one: {r['lines']} {w.asked[-1]}")
    p2 = put("Documents/bill 8.txt", "eight")
    w.run(("fs.delete", {"path": str(p2)}))
    ok(w.undo()["ok"] and p2.read_text() == "eight", "undo a delete")
    # another thing in the Trash with the same name is not mine
    w.run(("fs.delete", {"path": str(p2)}))
    x = w.t._kept()[-1]
    other = Path(x["item"])
    other.rename(other.with_name("moved " + other.name))
    other.write_text("not mine")
    r = w.run(("bin.restore", {"query": "bill 8"}))
    ok(not r["ok"] and not p2.exists() and other.read_text() == "not mine", f"only exactly the same thing: {r['lines']}")
    other.unlink(), other.with_name("moved " + other.name).unlink()
    for bad in ("/etc/hosts", str(put("Documents/z.txt"))):
        s = os.stat(bad)
        ok(not w.t._in_trash({"item": bad, "id": [s.st_dev, s.st_ino]}), "only from the Trash")
    for q in (HOME / "Documents", HOME, TOP / "Documents"):
        ok(w.run(("fs.delete", {"path": str(q)}))["how"] == ["refused"] and q.exists(), f"{q.name} is never deleted")
    for item in (Path(x["item"]) for x in w.t._kept() if x["item"] and w.t._in_trash(x)):
        shutil.rmtree(item) if item.is_dir() else item.unlink()          # only what this test has put there


def not_yet():
    """Every tool that is not built refuses before anything happens"""
    w = World("not_yet")
    args = {"path": str(put("Documents/n.txt")), "keys": "enter", "text": "hello", "target": "Send", "by": 1, "name": "Finder", "side": "left", "level": 50, "on": True, "to": "restart", "page": "wifi"}
    ok(set(w.t.tools) == set(TOOLS), "all 50 names are there")
    for name in sorted(set(TOOLS) - READY):
        for part in ("find", "fn"):
            try:
                w.t.tools[name][part]()
                ok(False, f"{name} did something")
            except Exception as e:
                ok(str(e) == NOT_YET, f"{name} {part}: {e!r}")
        a = {k: args.get(k) for k, s in TOOLS[name]["inputs"].items() if s["needed"]}
        if name == "setting.set" or name == "setting.get":
            a["name"] = "wifi"
        r = w.run((name, a))
        ok(not r["ok"], f"{name}: {r['lines']}")
    ok(READY <= set(TOOLS), "known names")
    print("   not built yet:", ", ".join(sorted(set(TOOLS) - READY)))


def apps():
    w = World("apps")
    if any(x["id"] in ("com.apple.TextEdit", "com.apple.calculator") for x in mac.running()):
        return ok(False, "TextEdit or Calculator is open: please close it, this test never touches your own windows")
    names = {x["name"] for x in w.t._list()}
    ok({"Safari", "TextEdit", "Calculator", "Finder", "System Settings"} <= names, f"the apps: {len(names)}")
    r = w.run(("app.status", {"name": "calculator"}))
    ok(r["out"][0]["running"] is False, r["lines"])
    r = w.run(("app.open", {"name": "calculator"}))
    ok(r["ok"] and w.t.app_status("calculator")["running"], f"open: {r['lines']} {r['how']}")
    u = w.undo()
    ok(u["ok"] and not w.t.app_status("calculator")["running"], f"undo closes it: {u['steps']}")
    p = put("Documents/open me.txt")
    r = w.run(("file.open", {"path": str(p)}))
    end = time.time() + 20
    while time.time() < end and not w.t.app_status("textedit")["running"]:
        time.sleep(0.2)
    ok(r["ok"] and w.t.app_status("textedit")["running"], f"a text file: {r['lines']}")
    r = w.run(("app.close", {"name": "textedit"}))
    ok(r["ok"] and not w.t.app_status("textedit")["running"], f"close: {r['lines']}")
    ok(not w.run(("app.close", {"name": "textedit"}))["ok"], "close it again")
    ok(not w.run(("app.close", {"name": "finder"}))["ok"] and any(x["id"] == "com.apple.finder" for x in mac.running()), "the Finder stays")
    ok(not w.run(("app.open", {"name": "zzqx app"}))["ok"], "an app that is not there")
    for name in ("-n", "https://example.com", "/bin/sh", "$(touch x)", "a;b"):
        ok(not w.run(("app.open", {"name": name}))["ok"], f"not an app: {name}")
    for bad in ("-e", "https://example.com", "Documents"):
        ok(mac.open_app("/System/Applications/TextEdit.app", bad) and mac.open_app(bad), f"open gets only full paths: {bad}")
    ok(os.getpid() in mac.own_programs() and os.getppid() in mac.own_programs(), "the own programs")
    ok(mac.opener("https"), "the default browser")


def keychain():
    mac_rings.SERVICE = f"Veronica test {uuid.uuid4().hex[:8]}"
    try:
        x = mac_rings.lock("my secret ä 你")
        ok("secret" not in x and mac_rings.unlock(x) == "my secret ä 你", "lock and unlock")
        mac_rings.keys.clear()
        ok(mac_rings.unlock(x) == "my secret ä 你", "again after a restart: the key comes from the Keychain")
        rec = {"id": "1", "status": "ok", "plan": "zebra"}
        ok("zebra" not in json.dumps(private.locked(rec)) and private.opened(private.locked(rec)) == rec, "a saved command")
        ok(private.opened({"locked": x[:-4] + "AAAA"}) is None, "a changed text is not opened")
        real, mac_rings.SERVICE = mac_rings.SERVICE, mac_rings.SERVICE + " other"
        try:
            mac_rings.unlock(x)
            ok(False, "opened without its key")
        except OSError:
            ok(mac_rings._find() is None, "opening makes no new key")
        mac_rings.SERVICE = real
        import Security as S
        old, S.SecItemCopyMatching = S.SecItemCopyMatching, lambda *a: (-25308, None)
        mac_rings.keys.clear()
        try:
            mac_rings.lock("open text")
            ok(False, "locked without the Keychain")
        except OSError:
            ok(True, "")
        S.SecItemCopyMatching = old
    finally:
        forget()


def forget():
    import Security as S
    if mac_rings.SERVICE.startswith("Veronica test "):
        S.SecItemDelete({S.kSecClass: S.kSecClassGenericPassword, S.kSecAttrService: mac_rings.SERVICE, S.kSecAttrAccount: mac_rings.ACCOUNT})
    mac_rings.keys.clear()


def index():
    box = TOP / "indexed"
    for n in ("a/report one.txt", "a/b/report two.pdf", "Photos.photoslibrary/originals/secret.jpg", ".hidden/no.txt", "node_modules/no.txt", "Übung é.txt"):
        put("indexed/" + n)
    db = TOP / ".state/index/files.db"
    x = fi.Index(db, [box])
    x.sync(str(box))
    names = lambda q, **k: sorted(Path(r["path"]).name for r in x.search(q, **k)[0])
    ok(names("report") == ["report one.txt", "report two.pdf"], f"find: {names('report')}")
    ok(not names("secret") and not names("no"), "not inside of a photo library, not hidden")
    ok(names("report", folders=[str(box / "a/b")]) == ["report two.pdf"] and names("report", kind="pdf") == ["report two.pdf"], "in a folder, a kind")
    ok(names("übung é") == ["Übung é.txt"], "letters with signs")
    (box / "a").rename(box / "c")
    x.update(str(box / "a")), x.update(str(box / "c"), True)
    ok(all("/c/" in r["path"] for r in x.search("report")[0]) and len(names("report")) == 2, "a folder with another name")
    x.close()
    h = fi.Helper(db, [box])
    try:
        h.start()
        x = fi.Index(db, [box])
        end = time.time() + 40
        while time.time() < end and not x.state("ready"):
            time.sleep(0.2)
        ok(x.state("ready"), "the helper program has read everything")
        time.sleep(2)
        put("indexed/c/brandnew zebra.txt")
        began = time.time()
        while time.time() < began + 30 and not x.search("zebra")[0]:
            time.sleep(0.1)
        ok(x.search("zebra")[0], "macOS tells about a new file")
        print(f"   a new file is found after {time.time() - began:.1f} s")
        x.close()
    finally:
        h.stop()


def information():
    w = World("info")
    for about in TOOLS["system.info"]["inputs"]["about"]["values"]:
        r = w.run(("system.info", {"about": about}))
        ok(r["ok"], f"{about}: {r['lines']}")
        print("  ", (r["out"][0] or {}).get("text"))
    ok(mac.read_battery("Now drawing from 'Battery Power'\n -InternalBattery-0 (id=1)\t85%; discharging; 4:11 remaining present: true\n") == {"level": 85, "charging": False, "plug": False}, "battery")
    ok(mac.read_battery("Now drawing from 'AC Power'\n -InternalBattery-0 (id=1)\t40%; charging; 1:00 remaining present: true\n") == {"level": 40, "charging": True, "plug": True}, "battery, charging")
    ok(mac.read_battery("Now drawing from 'AC Power'\n")["level"] is None, "no battery")
    print("   battery:", w.run(("device.battery", {}))["lines"])
    ok(w.run(("clock.get", {"place": "tokyo"}))["ok"] and w.run(("clock.get", {}))["ok"], "the time")
    ok("4" in w.run(("calc.run", {"expression": "2+2"}))["out"][0]["text"], "2+2")
    try:
        old = mac.get_volume()
    except OSError as e:
        old = None
        print("   NOT TESTED here: the volume, this Mac has no sound output")
    if old:
        r = w.run(("volume.set", {"level": 30}))
        ok(r["ok"] and abs(mac.get_volume()[0] - 0.3) < 0.02, f"volume: {r['lines']} {mac.get_volume()}")
        ok(w.undo()["ok"] and abs(mac.get_volume()[0] - old[0]) < 0.02, "undo the volume")
        mac.set_volume(*old)
    if mac.may_picture():
        r = w.run(("screen.capture", {}))
        ok(r["ok"] and Path(r["out"][0]["path"]).read_bytes()[:4] == b"\x89PNG", f"picture: {r['lines']}")
    else:
        print("   NOT TESTED here: the screenshot, macOS has not allowed it")


def last_tools():
    """Settings, music, power: with a made-up macOS, because a Mac of GitHub has no Wi-Fi, no music and must stay on"""
    import mac_switches
    w, said, state, real, run, may = World("last"), [], ["paused"], mac._script, mac.running, mac.may_control
    mac.may_control = lambda app, ask=False: "yes"           # the questions of macOS have their own test in test_bugs.py

    def script(text):
        said.append(text)
        if "player state" in text:
            return state[0]
        if text.endswith((" to play", " to pause")):
            state[0] = "playing" if text.endswith("play") else "paused"
        return ""
    mac._script = script
    try:
        mac.running = lambda: []
        r = w.run(("music.play", {}))
        ok(not r["ok"] and not said, f"no music app: none is started: {r['lines']}")
        mac.running = lambda: [{"pid": 1, "id": "com.spotify.client", "name": "Spotify"}]
        ok(w.run(("music.play", {}))["ok"] and state == ["playing"], "play")
        ok(w.undo()["ok"] and state == ["paused"], "undo")
        ok(w.run(("music.next", {}))["ok"] and any("next track" in x for x in said), "next")
        # power: only with a Yes and only when the countdown came to its end
        for to in ("restart", "shut down", "shutdown", "sleep"):
            if to not in TOOLS["power.set"]["inputs"]["to"]["values"]:
                continue
            said.clear()
            slept, mac.sleep_now = [], lambda kind: slept.append(kind)
            w.answer, w.t.count = False, lambda text, seconds: True
            ok(w.run(("power.set", {"to": to}))["how"] == ["denied"] and not said and not slept, f"{to} without a Yes")
            w.answer, w.t.count = True, lambda text, seconds: False
            ok(not w.run(("power.set", {"to": to}))["ok"] and not said and not slept, f"{to} cancelled in the countdown")
            w.t.count = lambda text, seconds: True
            r = w.run(("power.set", {"to": to}))
            ok(r["ok"] and len(said) + len(slept) == 1, f"{to}: {said} {slept} {r['lines']} {w.asked[-1]}")
        print("   power:", said, w.asked[-3:])
    finally:
        mac._script, mac.running, mac.may_control = real, run, may
    for name in TOOLS["setting.set"]["inputs"]["name"]["values"]:
        ok(name in mac_switches.WAYS, f"a way for {name}")
        try:
            print("  ", name, w.run(("setting.get", {"name": name}))["lines"])
        except Exception as e:
            ok(False, f"{name}: {e!r}")
    ok(set(TOOLS["settings.open"]["inputs"]["page"]["values"]) == set(mac_switches.PAGES) == set(mac_switches.OLD_PAGES), "all pages")
    ok(set(mac_switches.WAYS) == set(mac_switches.OLD_WAYS), "all switches, old macOS too")
    # the old names, for macOS 12: newer systems still have these parts in their folder
    have = {plistlib.loads(f.read_bytes()).get("CFBundleIdentifier", "").lower() for f in Path("/System/Library/PreferencePanes").glob("*.prefPane/Contents/Info.plist")}
    want = {x.split(":")[1].split("?")[0].lower() for x in [*mac_switches.OLD_PAGES.values(), *(y.get("otherwise") or y["how"] for y in mac_switches.OLD_WAYS.values())] if x}
    print("   old pages known here:", len(want & have), "of", len(want), "NOT TESTED:", sorted(want - have))
    real, mac.version = mac.version, lambda: 12
    ok(mac.place("X") == "System Preferences, Security & Privacy, Privacy, X", "the words of macOS 12")
    mac.version = real
    print("   brightness:", w.run(("brightness.set", {"level": 50}))["lines"])


def notes():
    w = World("notes")
    ok(w.run(("note.add", {"text": "buy milk"}))["ok"] and any("buy milk" in x for x in w.run(("note.list", {}))["out"][0]["items"]), "a note")
    r = w.run(("timer.set", {"seconds": 600}))
    ok(r["ok"] and w.undo()["ok"], f"a timer and back: {r['lines']}")


def main():
    if sys.platform != "darwin":
        sys.exit("Only for a Mac.")
    TOP.mkdir()
    for f in safety.MAIN:
        (TOP / f).mkdir()
        safety.MAIN[f] = TOP / f
    mac_rings.SERVICE = shared = f"Veronica test {uuid.uuid4().hex[:8]}"
    try:
        every = (paths, programs, gate, never_over, files, trash, not_yet, apps, index, information, last_tools, notes, keychain)
        if set(sys.argv[1:]) - {f.__name__ for f in every}:
            sys.exit("There is no such part.")
        for test in [f for f in every if not sys.argv[1:] or f.__name__ in sys.argv[1:]]:
            print(test.__name__, flush=True)
            mac_rings.SERVICE = shared
            try:
                test()
            except Exception as e:
                import traceback
                traceback.print_exc()
                ok(False, f"{test.__name__} broke: {e!r}")
    finally:
        mac_rings.SERVICE = shared
        forget()
        subprocess.run(["/bin/chmod", "-RN", str(TOP)], stderr=subprocess.DEVNULL)
        for _ in range(20):                                  # a program that just ends can still write
            shutil.rmtree(TOP, ignore_errors=True)
            if not TOP.exists():
                break
            time.sleep(0.5)
    ok(not TOP.exists(), f"the test folder is gone: {[str(x.relative_to(TOP)) for x in TOP.rglob('*')][:9] if TOP.exists() else ''}")
    return count.end()


if __name__ == "__main__":
    sys.exit(bool(main()))
