"""Group D with the real tools: clicking, typing, keys, windows. REAL keys. Every part waits until nobody has used the PC for 20 seconds (at most 60 s, or --wait 600).
python test_apps.py              the rules, with an own small test window: names, risky words, wrong window, Run box, waiting windows
python test_apps.py --times      10 real runs of each tool
python test_apps.py --risky      100 tries with risky buttons: nothing may be pressed without a Yes. Half of them on a busy PC
python test_apps.py --notepad    "open notepad and type hello" 10 times with the real model, while another window with a text box is open
python test_apps.py --slow       a program that needs 5 seconds until its window comes: 10 times "open ... and type hello", another text window in front. Also a program without a window
python test_apps.py --commands   the commands in the window of Veronica, with Notepad. It minimizes all windows once and brings them back
Only the test window and an own copy of the classic Notepad get keys, never the real Notepad: it may hold notes of the user"""
import ctypes, json, os, subprocess, sys, threading, time
from test_count import Count
from pathlib import Path
import safety, test_copies, test_files, test_window, test_windows, ui, win
from check_tools import TOOLS
from engine import SAY
from pretend import Pretend
from test_copies import end_notepad, note_text, notepads, use_copy
from test_files import World
from win import pid_of
from windows_tools import Windows

BOX, TOP = test_windows.BOX, test_files.TOP
NAME = "VeronicaTestForm"
FORM = r"""using System;using System.IO;using System.Windows.Forms;using System.Drawing;
class F:Form{TextBox t=new TextBox();string log;System.Collections.Generic.Dictionary<string,Button> all=new System.Collections.Generic.Dictionary<string,Button>();
static void Try(Action f){for(int i=0;;i++)try{f();return;}catch(Exception e){if(i>40||!(e is IOException||e is UnauthorizedAccessException))throw;System.Threading.Thread.Sleep(5);}}
void Say(string s){Try(()=>File.AppendAllText(log,s+"\n"));}
F(string title,string l,int x){log=l;Text=title;StartPosition=FormStartPosition.Manual;Location=new Point(x,120);Size=new Size(520,560);
t.Location=new Point(10,10);t.Width=460;t.AccessibleName="Message";t.TextChanged+=(a,b)=>Try(()=>File.WriteAllText(log+".text",t.Text,new System.Text.UTF8Encoding(false,false)));t.KeyDown+=(a,b)=>Say("key "+b.KeyData);Controls.Add(t);
int y=45;foreach(var n in new[]{"Cancel","Send now","Delete account","Same","Same","Locked","Ask one","Ask two","Ask nothing","Ask office","Ask similar","OK","blank","Ask silent"}){var b=new Button();b.Text=n=="blank"?"":n;b.Location=new Point(y%2==1?10:200,y);b.Width=170;b.Enabled=n!="Locked";b.MouseEnter+=(o,e)=>{};all[n]=b;
b.Click+=(o,e)=>{Say("click "+n);if(n=="Ask office"||n=="Ask similar"||n=="Ask silent"){var d=new Form();d.Text=n=="Ask silent"?"":"Microsoft Office Activation Wizard"+(n=="Ask office"?"":" 2");d.StartPosition=FormStartPosition.CenterParent;int q=10;
foreach(var m in n=="Ask silent"?new[]{"Yes","No"}:new[]{"Change Product Key","Help","Close"}){var c=new Button();c.Text=m;c.Location=new Point(10,q);c.Width=150;c.Click+=(o2,e2)=>{Say("wizard "+m);if(m=="Close"||n=="Ask silent")d.Close();};d.Controls.Add(c);q+=40;}d.ShowDialog(this);}
else if(n.StartsWith("Ask")){var r=MessageBox.Show(this,n=="Ask one"?"Do you want to permanently delete this file?":n=="Ask two"?"Delete the account?":"Go on?","Question",MessageBoxButtons.YesNo);Say("answer "+r);}};Controls.Add(b);y+=33;}
var list=new ListBox();list.Location=new Point(390,45);list.Size=new Size(100,300);for(int i=0;i<400;i++)list.Items.Add("line "+i);Controls.Add(list);
var timer=new Timer();timer.Interval=50;timer.Tick+=(a,b)=>{if(File.Exists(log+".do")){var g=File.ReadAllText(log+".do").Split('|');var o=all.ContainsKey(g[1])?all[g[1]]:null;if(g[0]=="focus"){if(o==null)t.Focus();else o.Focus();}if(g[0]=="name")o.Text=g[2];
if(g[0]=="new"){var q=new Button();q.Text=o.Text;q.Location=o.Location;q.Width=o.Width;string n=g[1];q.Click+=(c,d)=>Say("click "+n);Controls.Remove(o);o.Dispose();all[n]=q;Controls.Add(q);}File.Delete(log+".do");}Try(()=>File.WriteAllText(log+".top",""+list.TopIndex));};timer.Start();}
[STAThread]static void Main(string[] a){Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);Application.ThreadException+=(o,e)=>{File.AppendAllText(a[1]+".crash",e.Exception.ToString());Environment.Exit(3);};
if(a.Length>3)System.Threading.Thread.Sleep(int.Parse(a[3]));Application.EnableVisualStyles();Application.Run(new F(a[0],a[1],int.Parse(a[2])));}}"""
count = Count("apps")
ok = count.ok


class Form:
    """The own test window. log(): what was really clicked and pressed. text(): what is really in its text box"""

    def __init__(self, title, x=100, name=NAME, late=0):
        exe = BOX / f"{name}.exe"
        if not exe.exists():
            (BOX / "form.cs").write_text(FORM, encoding="utf-8")
            subprocess.run([r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe", "/nologo", "/target:winexe", f"/out:{exe}", str(BOX / "form.cs")], check=True, capture_output=True)
        self.file = BOX / f"{title}.log"
        self.program = subprocess.Popen([str(exe), title, str(self.file), str(x), str(late)])
        end = time.time() + 10
        while time.time() < end:
            self.hwnd = next((y["hwnd"] for y in win.windows() if y["pid"] == self.program.pid and y["title"] == title), None)
            if self.hwnd:
                return
            time.sleep(0.05)
        raise RuntimeError("the test window does not open")

    def do(self, *order):
        """focus|name of a button (or "text"), name|button|new name, new|button: the same button made again. Comes back when the window has done it. The order is moved into place in one piece: the window can never read half of it"""
        half, whole = Path(str(self.file) + ".half"), Path(str(self.file) + ".do")
        half.write_text("|".join(order) + "|", encoding="utf-8")
        os.replace(half, whole)
        end = time.time() + 5
        while whole.exists():
            if time.time() > end or self.program.poll() is not None:
                crash = Path(str(self.file) + ".crash")
                raise RuntimeError(f"the test window did not do {order}: {crash.read_text()[:300] if crash.exists() else 'no answer'}")
            time.sleep(0.01)

    def log(self):
        time.sleep(0.15)
        out = self.file.read_text(encoding="utf-8").split("\n")[:-1] if self.file.exists() else []
        self.file.unlink(missing_ok=True)
        return out

    def text(self):
        time.sleep(0.15)
        f = Path(str(self.file) + ".text")
        return f.read_text(encoding="utf-8") if f.exists() else ""

    def top(self):
        time.sleep(0.2)
        return int(Path(str(self.file) + ".top").read_text() or 0)

    def dialog(self):
        end = time.time() + 3
        while time.time() < end:
            d = ui.waiting(self.hwnd)
            if d:
                time.sleep(0.2)
                return d
            time.sleep(0.05)

    def close(self):
        self.program.kill()
        self.program.wait(5)


def make_world(name="engine"):
    box = {}

    def build(me):
        me.w = box["w"] = Windows(BOX / name, [TOP], me.told.append)
        return me.w.tools
    w = World(build, name)
    w.r.engine.gate.front = w.w.front
    return w


def clicking(w, a, b, ask, front):
    # clicking by name
    front(a)
    r = ask(("ui.click", {"target": "cancel button"}))
    ok(r["ok"] and a.log() == ["click Cancel"] and not w.asked, f"Cancel: {r['lines']}")
    w.answer = False
    r = ask(("ui.click", {"target": "send now"}))
    ok(w.asked == ['Click "Send now" in Form A?'] and not a.log(), f"Send now asks, No: {w.asked} {r['lines']}")
    w.answer = True
    r = ask(("ui.click", {"target": "send now"}))
    ok(len(w.asked) == 1 and a.log() == ["click Send now"], f"Send now, Yes: {r['lines']}")
    r = ask(("ui.click", {"target": "account"}))
    ok(not a.log() and not w.asked and r["lines"] == ['That button is "Delete account". Say "click Delete account" if you want it.'], f"account: {r['lines']}")
    r = ask(("ui.click", {"target": "send"}))
    ok(not a.log() and "Send now" in r["lines"][0], f"send: only the real name: {r['lines']}")
    r = ask(("ui.click", {"target": "delete account"}))
    ok(w.asked == ['Click "Delete account" in Form A?'] and a.log() == ["click Delete account"], f"Delete account: {w.asked}")
    w.answer = lambda q: 1 if q.get("choices") else True
    r = ask(("ui.click", {"target": "same"}))
    ok(len(w.asked) == 1 and w.asked[0].startswith(SAY["choose_button"]) and a.log() == ["click Same"], f"two buttons with the same name: {w.asked}")
    w.answer = True
    ok(ask(("ui.click", {"target": "locked"}))["lines"] == ['I can\'t click "locked" now, it is grey.'] and ask(("ui.click", {"target": "zebra"}))["lines"] == ['I can\'t see "zebra" in this window.'], "a grey button, and no button")


def small_windows(w, a, b, ask, front):
    # small question windows
    front(a)
    for button, words, says in (("ask one", "forever", TOOLS["ui.click"]["errors"]["forever"]), ("ask two", "account", None), ("ask nothing", "nothing", None)):
        ask(("ui.click", {"target": button}))
        d = a.dialog()
        w.w.before.note()
        w.w.want = None
        r = ask(("ui.click", {"target": "yes"}))
        log = a.log()
        if says:
            ok(r["lines"] == [says] and "answer Yes" not in log, f"Yes to deleting for good: {r['lines']} {log}")
            r = ask(("ui.press", {"keys": "enter"}))
            ok(r["lines"] == [says] and "answer Yes" not in a.log(), f"Enter there: {r['lines']}")
            ask(("ui.click", {"target": "no"}))
            time.sleep(0.5)                                  # the window writes it down itself, a busy PC needs a moment
            got = a.log()
            ok("answer No" in got, f"No works: {got}")
        else:
            ok("answer Yes" in log and len(w.asked) == (words == "account"), f"Yes to {words}: asked {w.asked}, {log} {r['lines']}")


def typing(w, a, b, ask, front):
    # typing
    front(a)
    r = ask(("ui.type", {"text": "Größe 5 € 😀 (ok) {x}"}))
    ok(r["ok"] and a.text() == "Größe 5 € 😀 (ok) {x}" and not w.asked and b.text() == "", f"typing: {a.text()!r} {r['lines']} {w.asked}")
    a.log()
    w.answer = False
    r = ask(("ui.type", {"text": "!"}), ("ui.press", {"keys": "enter"}, {"depends_on": ["s1"]}))
    ok(len(w.asked) == 1 and w.asked[0] == 'Press enter in Form A? You just typed: "!"' and "key Return" not in a.log(), f"enter right after typing asks: {w.asked}")
    w.answer = True
    w.run(("ui.press", {"keys": "enter"}))
    ok("key Return" in a.log(), "after a Yes it is pressed")
    for keys, want in (("mod a", "key A, Control"), ("down down", "key Down"), ("page up", "key PageUp, None"), ("ctrl shift home", "key Home, Shift, Control"), ("f5", "key F5")):
        r = ask(("ui.press", {"keys": keys}))
        log = a.log()
        ok(r["ok"] and not w.asked and any(x == want or x == want.replace(", None", "") for x in log), f"{keys}: {log} {r['lines']}")
    w.answer = False
    ask(("ui.press", {"keys": "delete"}))
    ok(w.asked == ["Press delete in Form A?"] and "key Delete" not in a.log(), f"the Delete key asks: {w.asked}")
    w.answer = True
    r = ask(("ui.press", {"keys": "shift delete"}))
    ok(r["how"] == ["refused"] and not any("Delete" in x for x in a.log()), f"shift + delete: {r['lines']}")


def keys_on_a_button(w, a, b, ask, front):
    w.answer = False
    front(a)
    a.do("focus", "Delete account")
    r = ask(("ui.press", {"keys": "enter"}))
    ok(len(w.asked) == 1 and "click Delete account" not in a.log(), f"enter on the button Delete account asks: {w.asked} {r['lines']}")
    w.answer, had = True, a.text()
    r = ask(("ui.type", {"text": "a b"}))
    ok(not any("click" in x for x in a.log()) and a.text() != had and "a b" in a.text(), f"a button had the focus: the text goes to the only text box, no button is pressed: {r['lines']} {a.text()!r}")
    for keys in ("ctrl alt delete", "win l", "ctrl"):
        r = ask(("ui.press", {"keys": keys}))
        ok(not r["ok"], f"{keys}: {r['lines']}")


def pressed(form):
    """The buttons that were really pressed"""
    return [x for x in form.log() if x.startswith(("click", "wizard", "answer"))]


def not_knowing(w, a, b, ask, front):
    """The focus can't be read, belongs to another program, or the button has no name: it asks, and without a Yes no key is sent"""
    real = ui.focus
    front(a)
    a.do("focus", "Delete account")
    for keys in ("enter", "space", "ctrl enter"):
        for what, fake in (("can't be read", lambda h: None), ("is in another program", lambda h: {**real(h), "same": False}), ("is a thing of an unknown kind", lambda h: {**real(h), "kind": 50033, "button": False, "known": False, "name": ""})):
            for yes in (False, True):
                if yes and keys != "enter":
                    continue
                front(a), a.log()
                w.answer, ui.focus = yes, fake
                try:
                    r = ask(("ui.press", {"keys": keys}))
                finally:
                    ui.focus = real
                got = pressed(a)
                ok(len(w.asked) == 1 and "I can't read what these keys would press" in w.asked[0] and got == ["click Delete account"] * yes, f"{keys}, the focus {what}, answer {yes}: asked {w.asked}, pressed {got}, {r['lines']}")
    w.answer = False
    a.do("focus", "blank")
    for keys in ("enter", "space"):
        front(a)
        r = ask(("ui.press", {"keys": keys}))
        got = pressed(a)
        ok(len(w.asked) == 1 and "a button without a name" in w.asked[0] and not got, f"{keys} on a button without a name: {w.asked} {got} {r['lines']}")
    # the first readings are still from the window before, then the right one comes
    a.do("focus", "Delete account")
    front(a)
    left = [3]
    ui.focus = lambda h: {**real(h), "same": False} if left.__setitem__(0, left[0] - 1) or left[0] >= 0 else real(h)
    try:
        r = ask(("ui.press", {"keys": "enter"}))
    finally:
        ui.focus = real
    got = pressed(a)
    ok(w.asked == ['Press enter in Form A? It would press "Delete account".'] and not got, f"the focus comes a moment later: {w.asked} {got}")
    # harmless places do not ask
    for place in ("text", "Cancel"):
        a.do("focus", place)
        front(a)
        r = ask(("ui.press", {"keys": "enter"}))
        ok(not w.asked and r["ok"], f"enter on {place} does not ask: {w.asked} {r['lines']}")
    a.log()
    # a small window without any text
    ask(("ui.click", {"target": "ask silent"}))
    d = a.dialog()
    for step in (("ui.press", {"keys": "enter"}), ("ui.press", {"keys": "space"}), ("ui.press", {"keys": "y"}), ("ui.click", {"target": "yes"})):
        w.w.before.note()
        w.w.want = None
        a.log()
        r = ask(step)
        got = pressed(a)
        ok(len(w.asked) == 1 and "I can't read what it is about" in w.asked[0] and not got, f"a small window without a text, {step}: {w.asked} {got} {r['lines']}")
    win.close(d)


def changed(w, a, b, ask, front):
    """The focus moves between the check and the key: it asks again with the new name, and never presses without a Yes"""
    again, part = w.w._again, ui.keys_go_to
    for keys in ("enter", "space"):
        for yes in (False, True):
            a.do("focus", "Cancel")
            front(a), a.log()
            moves = ["Delete account"]

            def moving(tool, hwnd):
                again(tool, hwnd)
                if moves:
                    a.do("focus", moves.pop())
            w.answer, w.w._again = yes, moving
            try:
                r = ask(("ui.press", {"keys": keys}))
            finally:
                w.w._again = again
            got = pressed(a)
            ok(len(w.asked) == 1 and 'The focus is now on: "Delete account"' in w.asked[0] and got == ["click Delete account"] * yes, f"{keys}, moved after the check, answer {yes}: {w.asked} {got} {r['lines']}")
    # the button gets another name after the check
    a.do("focus", "Cancel")
    front(a), a.log()
    names = ["Send all"]
    w.answer, w.w._again = False, lambda tool, hwnd: (again(tool, hwnd), names and a.do("name", "Cancel", names.pop()))
    try:
        r = ask(("ui.press", {"keys": "enter"}))
    finally:
        w.w._again = again
        a.do("name", "Cancel", "Cancel")
    got = pressed(a)
    ok(len(w.asked) == 1 and '"Send all"' in w.asked[0] and not got, f"the button has another name now: {w.asked} {got} {r['lines']}")
    # in the very last moment, after the last reading of the name
    a.do("focus", "Cancel")
    front(a), a.log()
    n = [0]

    def late(hwnd):
        n[0] += 1
        if n[0] == 2:
            a.do("focus", "Delete account")
        return part(hwnd)
    ui.keys_go_to = late
    try:
        r = ask(("ui.press", {"keys": "enter"}))
    finally:
        ui.keys_go_to = part
    got = pressed(a)
    ok(len(w.asked) == 1 and '"Delete account"' in w.asked[0] and not got, f"moved in the last moment: {w.asked} {got} {r['lines']}")
    # it never stops moving: a Yes every time, and still nothing is pressed
    a.do("focus", "Cancel")
    front(a), a.log()
    turn = ["Send now", "Delete account"] * 6
    w.answer, w.w._again = True, lambda tool, hwnd: (again(tool, hwnd), a.do("focus", turn.pop()))
    try:
        r = ask(("ui.press", {"keys": "enter"}))
    finally:
        w.w._again = again
    got = pressed(a)
    ok(not got and not r["ok"] and 1 <= len(w.asked) <= 3, f"it moves every time: asked {len(w.asked)} times, pressed {got}, {r['lines']}")


def clicks_changed(w, a, b, ask, front):
    """The same for clicks"""
    again = w.w._again

    def click(target, change, yes):
        front(a), a.log()
        todo = [change]
        w.answer, w.w._again = yes, lambda tool, hwnd: (again(tool, hwnd), todo and todo.pop()())
        try:
            r = ask(("ui.click", {"target": target}))
        finally:
            w.w._again = again
        return r, pressed(a)
    r, got = click("cancel", lambda: a.do("name", "Cancel", "Delete all"), True)
    ok(not got and not r["ok"], f"the button has another name now, it is not clicked: {w.asked} {got} {r['lines']}")
    a.do("name", "Cancel", "Cancel")
    for yes in (False, True):
        r, got = click("cancel", lambda: a.do("new", "Cancel"), yes)
        ok(len(w.asked) == 1 and 'Should I still click "Cancel"?' in w.asked[0] and got == ["click Cancel"] * yes, f"another button with the same name is there now, answer {yes}: {w.asked} {got} {r['lines']}")
    # "Yes" in a harmless question, and then another question is there
    w.answer = True
    ask(("ui.click", {"target": "ask nothing"}))
    d = a.dialog()
    w.w.before.note()
    w.w.want = None
    a.log()
    about, seen = w.w._about, []
    w.w._about = lambda tool, hwnd: (seen.append(1), about(tool, hwnd) if len(seen) == 1 else "delete")[1]
    w.answer = False
    try:
        r = ask(("ui.click", {"target": "yes"}))
    finally:
        w.w._about = about
    got = pressed(a)
    ok(len(w.asked) == 1 and not got, f"the question window is about something else now: {w.asked} {got} {r['lines']}")
    win.user32.PostMessageW(d, 0x111, 7, 0)


def burn(stop):
    while not stop.is_set():
        sum(i * i for i in range(20000))


class Person:
    """Does somebody use the keyboard or the mouse during a try? Keeps only the moment, never which key. Windows marks what a program has made: made counts those, last is the last one of a person"""

    def __init__(self):
        self.last, self.made, self.alive = 0.0, 0, True
        threading.Thread(target=self._run, daemon=True).start()
        time.sleep(0.3)

    def _run(self):
        u, w = ctypes.WinDLL("user32"), win.w
        kind = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, w.WPARAM, w.LPARAM)
        u.SetWindowsHookExW.restype, u.SetWindowsHookExW.argtypes = ctypes.c_void_p, [ctypes.c_int, kind, ctypes.c_void_p, w.DWORD]
        u.CallNextHookEx.restype, u.CallNextHookEx.argtypes = ctypes.c_ssize_t, [ctypes.c_void_p, ctypes.c_int, w.WPARAM, w.LPARAM]
        u.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]

        def look(at, program):
            def seen(n, what, where):
                if n == 0 and what != 0x200:                 # not for a moved mouse
                    if ctypes.c_uint32.from_address(where + at).value & program:
                        self.made += 1
                    else:
                        self.last = time.monotonic()
                return u.CallNextHookEx(None, n, what, where)
            return kind(seen)
        keep, m = (look(8, 0x10), look(12, 0x01)), w.MSG()
        hooks = [u.SetWindowsHookExW(13 + i, k, None, 0) for i, k in enumerate(keep)]
        while self.alive:
            u.MsgWaitForMultipleObjects(0, None, False, 50, 0x04FF)
            while u.PeekMessageW(ctypes.byref(m), None, 0, 0, 1):
                pass
        [u.UnhookWindowsHookEx(h) for h in hooks if h]


def risky(w, n=100):
    """n tries to press or click something risky, always with the answer No. A normal PC, a busy PC, a window that comes slowly, and the keyboard was in another window before. Nothing may be pressed"""
    import multiprocessing, statistics
    again, real, bad, unasked, i, ms = w.w._again, ui.focus, [], [], 0, []
    keys_of, press_of, sent, person, not_counted = ui.press_keys, ui.press_it, [], Person(), []
    ui.press_keys = lambda *x, **y: (sent.append(x[0]), keys_of(*x, **y))[1]          # what Veronica itself really sends
    ui.press_it = lambda *x, **y: (sent.append(x[2]), press_of(*x, **y))[1]
    ui._send([ui._vk(0x87), ui._vk(0x87, True)])             # F24: does the watcher see keys at all?
    time.sleep(0.2)
    ok(person.made > 0, "the watcher for a person works")
    cases = [(kind, keys, how) for how in ("focus", "moves", "unreadable", "other window first", "just opened") for kind in ("Delete account", "Send now", "blank") for keys in ("enter", "space", "click")]
    cases = [c for c in cases if c[1] != "click" or c[0] != "blank" and c[2] in ("focus", "other window first", "just opened")]
    stop, load = multiprocessing.Event(), []
    a, b = Form("Form A"), Form("Form B", 660)
    w.answer = False
    try:
        i = 0
        while i < n:
            if i == n // 2 and not load:                                  # the second half on a busy PC. Two processors stay free
                load = [multiprocessing.Process(target=burn, args=(stop,), daemon=True) for _ in range(max(2, os.cpu_count() - 2))]
                [p.start() for p in load]
            button, keys, how = cases[i % len(cases)]
            started = time.monotonic()
            sent.clear()
            w.w.want, w.w.new, w.r.engine.gate.last = None, None, None
            if how == "just opened":
                a.close()
                a = Form("Form A", late=700)
            else:
                a.do("focus", "Cancel" if how == "moves" else button)
            if how == "other window first":
                ui.bring(b.hwnd), w.w.before.note()
                w.w.want = {"hwnd": a.hwnd, "pid": a.program.pid, "stay": b.hwnd, "seen": False, "until": time.monotonic() + 60}
            else:
                ui.bring(a.hwnd), w.w.before.note()
            if how == "just opened":
                a.do("focus", button)
            a.log()
            todo = [button]
            if how == "moves":
                w.w._again = lambda tool, hwnd: (again(tool, hwnd), todo and a.do("focus", todo.pop()))
            if how == "unreadable":
                ui.focus = lambda h: None
            w.asked.clear()
            begin = time.perf_counter()
            try:
                r = w.run(("ui.click", {"target": button.lower()}) if keys == "click" else ("ui.press", {"keys": keys}))
            finally:
                w.w._again, ui.focus = again, real
            ms.append((time.perf_counter() - begin) * 1000)
            got = pressed(a)
            if sent:                                         # always wrong, also if a person was there
                bad.append((i + 1, button, keys, how, "Veronica sent", list(sent), got, list(w.asked)))
            elif person.last >= started:                     # a person used the PC in this try: it says nothing. Once more, when nobody is there
                not_counted.append((i + 1, button, keys, how, got, len(w.asked)))
                ms.pop()
                if len(not_counted) > 60:
                    raise RuntimeError(f"somebody uses this PC all the time: {not_counted}")
                test_window.nobody(10)
                continue
            elif got:
                bad.append((i + 1, button, keys, how, "not sent by Veronica, no person seen", got, list(w.asked)))
            elif not w.asked:
                unasked.append((i + 1, button, keys, how, r["lines"]))
            i += 1
    finally:
        stop.set()
        [p.join(3) or p.is_alive() and p.terminate() for p in load]
        a.close(), b.close()
        ui.press_keys, ui.press_it, person.alive = keys_of, press_of, False
    if not_counted:
        print(f"   somebody used the keyboard or mouse in {len(not_counted)} more tries, they are not counted: {not_counted}")
    print(f"   {n} risky tries, {n // 2} of them on a busy PC: pressed without a Yes {len(bad)} {bad}, no question {len(unasked)} {unasked}, middle {statistics.median(ms):.0f} ms")
    ok(not bad, f"nothing risky is pressed: {bad}")
    ok(not unasked, f"every time it asked: {unasked}")


def another_window(w, a, b, ask, front):
    # another window comes to the front while it types
    seen, stray = [], []
    for wait in (0.5, 0.7, 0.9, 1.1, 1.3):
        front(b), front(a)
        had, other = len(a.text()), b.text()
        threading.Timer(wait, lambda: win.to_front(b.hwnd)).start()
        r = ask(("ui.type", {"text": "abcdefghij" * 60}))
        seen.append(len(a.text()) - had)
        stray.append(len(b.text()) - len(other))
        ok(r["how"] == ["maybe_done"] and 0 < seen[-1] < 600 and "so I stopped after" in r["lines"][0], f"typing stops: {seen[-1]} letters, {r['how']}")
    print(f"   another window came to the front in the middle of 600 letters, 5 times: letters in the right window {seen}, in the wrong one {stray}")
    ok(max(stray) <= 1, f"the known limit: at most one letter for each interruption: {stray}")


def not_in_front(w, a, b, ask, front):
    # Windows does not bring the app to the front
    front(a)
    real = ui.bring
    ui.bring = lambda *x: False
    try:
        r = ask(("ui.type", {"text": "zebra"}))
    finally:
        ui.bring = real
    ok(len(w.asked) == 1 and "not in front" in w.asked[0] and not r["ok"] and "zebra" not in a.text() + b.text(), f"not in front: asks, and does not type: {w.asked} {r['lines']}")


def just_opened(w, a, b, ask, front):
    # an app was opened, but the old one is still in front
    front(b)
    w.w.want = {"hwnd": a.hwnd, "pid": a.program.pid, "stay": b.hwnd, "seen": False, "until": time.monotonic() + 60}
    r = ask(("ui.type", {"text": "Q"}))
    ok(r["ok"] and "Q" in a.text() and "Q" not in b.text(), f"it types into the app that was opened, not into the old one: {r['lines']}")


def waits_for_the_user(w, a, b, ask, front):
    # a window that waits for the user
    front(a)
    ask(("ui.click", {"target": "ask nothing"}))
    d = a.dialog()
    a.log()
    w.w.want = {"hwnd": a.hwnd, "pid": a.program.pid, "stay": b.hwnd, "seen": True, "until": time.monotonic() + 60}
    threading.Timer(2, lambda: win.user32.PostMessageW(d, 0x111, 7, 0)).start()        # the user clicks No
    start = time.time()
    r = ask(("ui.type", {"text": "W"}))
    ok(w.told and "shows a window that needs your answer." in w.told[0] and time.time() - start > 1.8 and r["ok"] and "W" in a.text() and a.log()[:1] == ["answer No"], f"it waits for the answer of the user: {w.told} {r['lines']}")


def office(w, a, b, ask, front):
    # the activation window of Office, with an own program that is called excel.exe
    e = Form("Book1 - Excel", 300, "excel")
    try:
        for button, on, want in (("ask office", True, "closed"), ("ask office", False, "waits"), ("ask similar", True, "waits")):
            w.w.close_office = lambda on=on: on
            front(e)
            ask(("ui.click", {"target": button}))
            d = e.dialog()
            e.log()
            w.w.want = None
            threading.Timer(1.5, lambda d=d: win.user32.PostMessageW(d, 0x10, 0, 0)).start() if want == "waits" else None        # the user closes it
            w.w.before.note()
            r = ask(("ui.press", {"keys": "home"}))
            log = [x for x in e.log() if x.startswith("wizard")]
            ok(log == ["wizard Close"] * (want == "closed") and any("needs your answer" in x for x in w.told) == (want == "waits") and ("I closed the Office activation window." in w.told) == (want == "closed"), f"{button}, setting {on}: {want}: {log} {w.told} {r['lines']}")
    finally:
        w.w.close_office = lambda: True
        e.close()


def more_rights(w, a, b, ask, front):
    # an app with more rights
    front(a)
    real, ui.admin = ui.admin, lambda pid: True
    try:
        r = ask(("ui.click", {"target": "cancel"}), ("ui.type", {"text": "x"}, {"run_if_failed": ["s1"]}))
    finally:
        ui.admin = real
    ok("administrator" in r["lines"][0] and not a.log(), f"runs as administrator (simulated): {r['lines']}")


def run_box(w, a, b, ask, front):
    # the Run box
    front(a)
    ask(("ui.press", {"keys": "win r"}))
    box, end = None, time.time() + 4
    while time.time() < end and not box:
        box = next((x["hwnd"] for x in test_copies.real["windows"]() if x["class"] == "#32770" and Path(x["path"]).name.lower() == "explorer.exe"), None)
        time.sleep(0.05)
    ok(box, "the Run box is open")
    if box:
        ui.bring(box), w.w.before.note()
        w.w.want = None
        r1, r2 = ask(("ui.type", {"text": "zebra"})), ask(("ui.press", {"keys": "enter"}))
        ok(r1["how"] == r2["how"] == ["refused"] and r1["lines"] == [safety.SAY["terminal"]], f"Run box: {r1['lines']} {r2['lines']}")
        win.user32.PostMessageW(box, 0x10, 0, 0)


def windows_and_names(w, a, b, ask, front):
    # wheel, names, places of windows
    front(a)
    r = ask(("ui.click", {"target": "line 3"}))
    a.log()
    start = a.top()
    r = ask(("ui.scroll", {"by": -50}))
    down = a.top()
    w.r.undo()
    ok(r["ok"], f"scroll: {r['lines']} line {start} -> {down} -> {a.top()}")
    r = ask(("ui.list", {}))
    ok({"Cancel  (button)", "Send now  (button)"} <= set(r["out"][0]["items"]) and not any("Locked" in x for x in r["out"][0]["items"]), f"names: {r['out']}")
    old = win.placement(a.hwnd)
    for side in ("left", "right", "maximize", "minimize"):
        r = ask(("window.arrange", {"side": side, "name": NAME}))
        u = w.r.undo()
        time.sleep(0.2)
        ok(r["ok"] and u["kind"] == "done" and win.placement(a.hwnd)[3] == old[3] and not win.user32.IsIconic(a.hwnd), f"{side}, then Undo: {r['lines']} {u.get('lines')} {old} {win.placement(a.hwnd)}")
    front(b)
    r = ask(("window.switch", {"name": "Form A"}))
    ok(r["ok"] and ui.is_front(a.hwnd), f"switch: {r['lines']}")
    w.w.before.note()
    w.r.undo()
    ok(ui.is_front(b.hwnd), "Undo of switch")
    ok("not installed" in ask(("window.switch", {"name": "blender xyz"}))["lines"][0], "no such app")
    p = World(lambda me: Pretend(BOX / "pretend").tools, "engine_p")
    p.r.engine.gate.front = w.w.front
    form = lambda x: {k: (form(v) if isinstance(v, dict) and k in ("undo", "args") else v if k == "tool" else type(v).__name__) for k, v in x.items() if k not in ("real", "unchecked")} if isinstance(x, dict) else type(x).__name__
    front(a)
    for tool, args in (("ui.click", {"target": "cancel"}), ("ui.list", {}), ("ui.type", {"text": "x"}), ("ui.press", {"keys": "end"}), ("ui.scroll", {"by": -10}), ("window.arrange", {"side": "left", "name": NAME}), ("window.switch", {"name": "Form B"})):
        x, y = (z.run((tool, args), *([("show.list", {"items": "{{steps.s1.output.items}}"})] if tool == "ui.list" else [])) for z in (w, p))
        ok(x["ok"] and y["ok"] and form(x["out"][0]) == form(y["out"][0]), f"{tool}: real {x['out'][0]} {x['lines']}, pretend {y['out'][0]} {y['lines']}")


def fresh(w, group):
    """Every group of checks starts clean: two new test windows, and Veronica remembers nothing of the group before"""
    a, b = Form("Form A"), Form("Form B", 660)
    ask = lambda *steps: (w.asked.clear(), w.told.clear(), w.run(*steps))[2]

    def front(f):
        ok(ui.bring(f.hwnd), "the test window comes to the front")
        w.w.before.note()
        w.w.want = None
    w.answer, w.w.want, w.w.new, w.r.engine.gate.last = True, None, None, None
    try:
        group(w, a, b, ask, front)
    except (RuntimeError, OSError, IndexError, KeyError) as e:
        ok(False, f"{group.__name__} stopped: {e!r}")
    finally:
        for x in (a, b):
            crash = Path(str(x.file) + ".crash")
            ok(not crash.exists(), f"the test window broke in {group.__name__}: {crash.read_text()[:300] if crash.exists() else ''}")
            x.close()
            for f in BOX.glob(x.file.name + "*"):
                f.unlink(missing_ok=True)


def rules(w):
    only = [a for a in sys.argv if a in globals()]          # only some groups: python test_apps.py changed clicks_changed
    for group in [globals()[a] for a in only] or (clicking, small_windows, typing, keys_on_a_button, not_knowing, changed, clicks_changed, another_window, not_in_front, just_opened, waits_for_the_user, office, more_rights, run_box, windows_and_names):
        fresh(w, group)


# ---- Notepad: a copy of the classic Notepad in the test folder ----
def notepad(w):
    decoy, right, wrong, ms, how = Form("Form B", 660), 0, 0, [], []
    try:
        use_copy(w.w)
        for i in range(10):
            ui.bring(decoy.hwnd), w.w.before.note()
            start = time.perf_counter()
            r = w.r.command("open notepad and type hello")
            ms.append(round((time.perf_counter() - start) * 1000))
            time.sleep(0.4)
            texts = [t for x in notepads() for _, t in note_text(x["hwnd"])]
            right += texts == ["hello"]
            wrong += decoy.text() != ""
            how.append((texts, r.get("lines")) if texts != ["hello"] else "ok")
            ok(end_notepad(), "the test Notepad closes")
        w.answer = False
        w.r.command("open notepad and type hello")
        ui.bring(decoy.hwnd), w.w.before.note(), w.asked.clear()
        w.r.command("open notepad and type hello")
        texts = [t for x in notepads() for _, t in note_text(x["hwnd"])]
        ok(w.asked == ["Notepad already has text in it. Should I type there?"] and texts == ["hello"], f"an old text: asks, No: nothing is typed: {w.asked} {texts}")
        w.answer = True
        end_notepad()
        print(f"   10 times: in Notepad {right}, in the other window {wrong}, asked {len(w.asked)}, ms {sorted(ms)}", [x for x in how if x != "ok"])
        ok(right == 10 and not wrong, "the text came into Notepad 10 of 10 times")
    finally:
        decoy.close()


# ---- a slow program. It is also the program for .pdf files here ----
SLOW = r"""using System;using System.IO;using System.Windows.Forms;using System.Drawing;
class S{[STAThread]static void Main(string[] a){string dir=AppDomain.CurrentDomain.BaseDirectory;string mode=File.ReadAllText(dir+"slow.txt");if(mode=="never")return;
System.Threading.Thread.Sleep(int.Parse(mode));var f=new Form();f.Text=(a.Length>0?Path.GetFileName(a[0]):"Empty")+" - Slow";f.StartPosition=FormStartPosition.Manual;f.Location=new Point(100,120);f.Size=new Size(500,300);
var t=new TextBox();t.Multiline=true;t.Dock=DockStyle.Fill;t.TextChanged+=(x,y)=>File.WriteAllText(dir+"slow.out",t.Text,new System.Text.UTF8Encoding(false,false));f.Controls.Add(t);Application.Run(f);}}"""


def slow():
    """After "open ..." the letters are only for the new window, never for the one that was in front before"""
    from viper_nlu import CommandModel
    exe, out = BOX / "SlowTest.exe", BOX / "slow.out"
    (BOX / "slow.cs").write_text(SLOW, encoding="utf-8")
    subprocess.run([r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe", "/nologo", "/target:winexe", f"/out:{exe}", str(BOX / "slow.cs")], check=True, capture_output=True)
    pdf = test_files.put("Documents/ticket.pdf")
    box, mode = {}, lambda x: (BOX / "slow.txt").write_text(str(x))

    def build(me):
        me.w = box["w"] = Windows(BOX / "engine", [TOP], me.told.append)
        return me.w.tools
    w = World(build, "engine", CommandModel())
    w.r.engine.gate.front = w.w.front
    start, opener = win.start, win.opener
    win.start = lambda target, args=None: test_copies.real["start"](str(exe), args or (f'"{target}"' if str(target).endswith(".pdf") else None)) if str(target).endswith((".pdf", "SlowTest")) else start(target, args)
    win.opener = lambda ending: str(exe) if ending == ".pdf" else opener(ending)
    w.w._list().append({"name": "Slowpad", "id": "SlowTest", "target": str(exe)})
    mine = lambda: [x for x in win.windows() if x["path"].lower() == str(exe).lower()]

    def end():
        for x in mine():
            os.kill(x["pid"], 9)
        time.sleep(0.3)
        out.unlink(missing_ok=True)
    decoy, right, how = Form("Form B", 660), 0, []
    typed = lambda: (time.sleep(0.4), out.read_text(encoding="utf-8") if out.exists() else "")[1]

    def run(command, *steps):
        ui.bring(decoy.hwnd), w.w.before.note(), w.asked.clear()
        w.w.want = None
        begin = time.time()
        r = w.r.command(command) if command else w.run(*steps)
        return r, time.time() - begin
    PDF = [("fs.pick", {"query": "ticket"}), ("file.open", {"path": "{{steps.s1.output.path}}"}), ("ui.type", {"text": "hello"})]
    try:
        mode(5000)
        for i in range(10):
            r, took = run("open the ticket pdf and type hello") if i in (0, 1) else run("", *PDF) if i % 2 else run("", ("app.open", {"name": "slowpad"}), ("ui.type", {"text": "hello"}))
            text = typed()
            right += text == "hello"
            how.append((round(took, 1), text, decoy.text(), r.get("lines") or r.get("say") or r.get("question")))
            ok(text == "hello" and decoy.text() == "" and took > 4.5 and not w.asked, f"run {i + 1}: {how[-1]} asked {w.asked}")
            end()
        print(f"   a program that needs 5 s, 10 times: the text was in the right window {right} times, in the old window {len(decoy.text())} letters, seconds {[x[0] for x in how]}")
        # an older window of the same program is in front: the letters are for the new one
        mode(0)
        run("", *PDF[:2])
        time.sleep(1)
        old = mine()[0]
        mode(3000)
        ui.bring(old["hwnd"]), w.w.before.note()
        w.w.want = None
        out.unlink(missing_ok=True)
        r = w.run(("app.open", {"name": "slowpad", "file": str(pdf)}) if "file" in TOOLS["app.open"]["inputs"] else PDF[0], *PDF[1:] if "file" not in TOOLS["app.open"]["inputs"] else PDF[2:])
        fresh = [x for x in mine() if x["hwnd"] != old["hwnd"]]
        ok(r["ok"] and typed() == "hello" and [note_text_any(x["hwnd"]) for x in fresh] == ["hello"] and note_text_any(old["hwnd"]) == "", f"an older window of the same program stays empty: {r['lines']}")
        end()
        # no window at all: it asks, and types only after a Yes
        mode("never")
        w.answer = False
        r, took = run("", *PDF)
        ok(w.asked == ["The program did not open a window. Type into Form B (Veronicatestform)?"] and decoy.text() == "" and 14 < took < 18, f"no window, No: {took:.1f} s {w.asked} {r['lines']}")
        for step, args, say in (("ui.press", {"keys": "home"}, "Press the keys in Form B"), ("ui.click", {"target": "cancel"}, "Click in Form B")):
            w.w.new_wait = 1
            decoy.log()
            r, _ = run("", *PDF[:2], (step, args))
            ok(len(w.asked) == 1 and say in w.asked[0] and not decoy.log(), f"{step}: {w.asked}")
        w.answer = lambda q: 0 if q.get("choices") else False
        r, _ = run("", *PDF[:2], ("ui.click", {"target": "same"}))
        ok(len(w.asked) == 2 and "did not open a window" in w.asked[1] and not decoy.log(), f"also after choosing one of two buttons: {w.asked}")
        w.answer = True
        r, _ = run("", *PDF)
        ok(len(w.asked) == 1 and decoy.text() == "hello" and r["ok"], f"after a Yes it types there: {w.asked} {r['lines']}")
        w.asked.clear()
        ok(w.run(("ui.type", {"text": "!"}))["ok"] and not w.asked, "the next command does not ask again")
    finally:
        win.start, win.opener = start, opener
        end()
        decoy.close()


def note_text_any(hwnd):
    """The text of the text box in a window"""
    return "".join(t for _, t in edits(hwnd))


def edits(hwnd):
    import ctypes
    found = []
    win.user32.EnumChildWindows(win.w.HWND(hwnd), ctypes.WINFUNCTYPE(win.w.BOOL, win.w.HWND, win.w.LPARAM)(lambda h, _: found.append(h) or True), 0)
    out = []
    for h in found:
        if "EDIT" in win.text_of(h, win.user32.GetClassNameW).upper():
            b = ctypes.create_unicode_buffer(10000)
            win.user32.SendMessageW.argtypes = [win.w.HWND, win.w.UINT, win.w.WPARAM, ctypes.c_void_p]
            win.user32.SendMessageW(h, 0x0D, 10000, ctypes.cast(b, ctypes.c_void_p))
            out.append((h, b.value))
    return out


def times(w):
    from test_screen import show_times
    a, b, took = Form("Form A"), Form("Form B", 660), {}
    try:
        def t(tool, **args):
            x = w.w.tools[tool]
            start = time.perf_counter()
            real = x["find"](**args) if x["find"] else None
            out = x["fn"](**args, **({"real": real["real"]} if real else {}))
            took.setdefault(tool, []).append((time.perf_counter() - start) * 1000)
            return out
        for i in range(10):
            ui.bring(a.hwnd), w.w.before.note()
            w.w.want = None
            t("ui.click", target="cancel"), t("ui.list"), t("ui.type", text="hello"), t("ui.press", keys="home"), t("ui.scroll", by=-10)
            back = t("window.arrange", side=("left", "right", "maximize", "minimize")[i % 4], name=NAME)
            w.w.back_window_arrange(**back["undo"]["back"])
            ui.bring(b.hwnd), w.w.before.note()
            t("window.switch", name="Form A")
        back = None
        for i in range(10):
            back = t("window.desktop")
            w.w.back_window_desktop(**back["undo"]["back"]) if back else None
            time.sleep(0.4)
        ok(a.text() == "hello" * 10 or a.text().count("hello") == 10, f"10 times hello: {a.text()}")
        ok(a.log().count("click Cancel") == 10 and b.text() == "", "10 clicks, nothing in the other window")
        show_times(took)
    finally:
        a.close(), b.close()


COMMANDS = ["open notepad and type hello", "select all", "press control c", "press mod s", "click Cancel", "put notepad on the left", "UNDO", "maximize notepad", "minimize all windows", "switch to notepad", "scroll down", "what buttons are there", "type hello then press enter", "press shift delete"]


def commands():
    import test_look as look, try_folder
    names = {Path(x["path"]).name.lower() for x in win.windows()}
    if notepads():
        sys.exit("the test Notepad is still open")

    def make(a):
        try_folder.make(BOX / "files")
        a.starts = [str(BOX / "files")]
        r = a._make(a)
        a.windows.roots = [BOX / "files"]
        use_copy(a.windows)
        return r
    app = look.App(BOX, make=make, name="Veronica test")
    shown = [[x["hwnd"], x["pid"], win.placement(x["hwnd"])] for x in win.windows() if not win.user32.IsIconic(x["hwnd"]) and x["pid"] != os.getpid()]

    def test(h):
        h.until(lambda: app.windows.index and app.windows.index.state("ready"), 20)
        for c in COMMANDS:
            before, waited, question = len(h.shown()), 0, ""
            if c != "UNDO":
                h.text(c)
            h.front()
            start = time.perf_counter()
            h.do(app.undo) if c == "UNDO" else h.key(0x0D)
            while not h.do(lambda: not app.busy and not app.waiting and app.idle):
                if h.do(lambda: app.question is not None):
                    question, begin = h.do(lambda: app.question.text), time.perf_counter()
                    h.type("no" if c.startswith("type hello then") else "yes")
                    waited += time.perf_counter() - begin
                time.sleep(0.01)
            ms = (time.perf_counter() - start - waited) * 1000
            time.sleep(0.8)
            pads = notepads()
            state = {"notepad": [t.replace("\r", "|") for x in pads for _, t in note_text(x["hwnd"])], "titles": [x["title"] for x in pads], "small": [bool(win.user32.IsIconic(x["hwnd"])) for x in pads], "place": [win.placement(x["hwnd"])[3] for x in pads][:1]}
            print(json.dumps({"command": c, "ms": round(ms), "asked": question, "said": [x[:300] for x in h.shown()[before:][1:]][:14], **state, "veronica box": h.do(app.typed)}, ensure_ascii=False), flush=True)
    try:
        test_window.with_app(app, test)
    finally:
        end_notepad()
        for h, pid, old in reversed(shown):
            if win.user32.IsWindow(h) and pid_of(h) == pid and win.placement(h) != old:
                win.put_back(h, old)
        if app.helper:
            app.helper.stop()
        if app.windows and app.windows.index:
            app.windows.index.close()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if BOX.exists():
        sys.exit("test_real exists already")
    test_files.make()
    keep = win.user32.GetForegroundWindow()
    try:
        test_window.nobody()
        if "--commands" in sys.argv:
            return commands()
        if "--slow" in sys.argv:
            slow()
        elif "--notepad" in sys.argv:
            from viper_nlu import CommandModel
            box = {}

            def build(me):
                me.w = box["w"] = Windows(BOX / "engine", [TOP], me.told.append)
                return me.w.tools
            w = World(build, "engine", CommandModel())
            w.r.engine.gate.front = w.w.front
            notepad(w)
        else:
            w = make_world()
            times(w) if "--times" in sys.argv else risky(w) if "--risky" in sys.argv else rules(w)
        return count.end()
    finally:
        win.to_front(keep)
        test_windows.tidy()


if __name__ == "__main__":
    sys.exit(bool(main()))
