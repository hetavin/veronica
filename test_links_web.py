"""Real clicks on links, in an own window of Brave, Chrome and Edge with an own empty profile. The browsers of the user are not touched. It takes the front window for a while, no keys are sent.
python test_links_web.py --pages             pages made by this test on this PC. Its own small server notes what was really opened
python test_links_web.py --web               20 real clicks on normal websites without sign-in. The browser itself (DevTools) says which link is the right one
--only brave       one browser               --case TEXT   only the cases with this text              --wait 600: see test_window.py"""
import base64, http.server, json, os, re, shutil, socket, struct, subprocess, sys, tempfile, threading, time, urllib.request
from datetime import datetime, timedelta
from pathlib import Path
import test_copies, test_window, ui, win          # test_window switches the guard of test_copies.py on: a test only sees windows of programs that it has started
from check_tools import HERE
from engine import Engine
from test_count import Count
from translate import Translator, sentence
from windows_tools import Windows

count = Count("links in browsers")
ok = count.ok
option = lambda name, other: sys.argv[sys.argv.index(name) + 1] if name in sys.argv else other
PLACES = {"brave": r"BraveSoftware\Brave-Browser\Application\brave.exe", "chrome": r"Google\Chrome\Application\chrome.exe", "edge": r"Microsoft\Edge\Application\msedge.exe"}


def installed():
    tops = [os.environ[x] for x in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA") if x in os.environ]
    return {n: next((str(Path(t, p)) for t in tops if Path(t, p).exists()), None) for n, p in PLACES.items()}


class Browser:
    """Edge only InPrivate: a new profile of Edge signs in with the Windows account of the user by itself"""
    def __init__(self, exe, box, *more):
        self.hits = []                                       # what the page says was clicked
        self.box, old = box, {x["hwnd"] for x in win.windows()}
        self.p = subprocess.Popen([exe, f"--user-data-dir={box / 'profile'}", "--no-first-run", "--no-default-browser-check", *(["--inprivate"] if "edge" in exe.lower() else []), "--remote-debugging-port=0", "--lang=en-US", "--window-position=40,20", *(more or ["--window-size=1200,900"]), "--new-window", "about:blank"],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        test_copies.PIDS.add(self.p.pid)
        self.hwnd, end = None, time.time() + 40
        while time.time() < end and not (self.hwnd and (box / "profile/DevToolsActivePort").exists()):
            self.hwnd = next((x["hwnd"] for x in win.windows() if x["hwnd"] not in old and x["pid"] == self.p.pid), None)
            time.sleep(0.2)
        if not self.hwnd:
            self.p.kill()
            raise RuntimeError("no window of the browser can be seen")
        port = (box / "profile/DevToolsActivePort").read_text().split()[0]
        tab = next(x for x in json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json")) if x["type"] == "page")
        self.tab = tab["id"]
        self.s, self.n = socket.create_connection(("127.0.0.1", int(port)), 90), 0
        self.s.sendall(f"GET {tab['webSocketDebuggerUrl'].split(port, 1)[1]} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        head = b""
        while b"\r\n\r\n" not in head:
            head += self.s.recv(1)
        self.ask("Runtime.enable")
        self.ask("Runtime.addBinding", name="clickedLink")

    def _take(self, n):
        out = b""
        while len(out) < n:
            part = self.s.recv(n - len(out))
            if not part:
                raise ConnectionError("the browser is gone")
            out += part
        return out

    def ask(self, method, **params):
        self.n += 1
        raw, mask = json.dumps({"id": self.n, "method": method, "params": params}).encode(), os.urandom(4)
        size = bytes([0x80 | len(raw)]) if len(raw) < 126 else bytes([0x80 | 126]) + struct.pack(">H", len(raw))
        self.s.sendall(b"\x81" + size + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(raw)))
        text = b""
        while True:
            a, b = self._take(2)
            n = b & 127
            n = struct.unpack(">H", self._take(2))[0] if n == 126 else struct.unpack(">Q", self._take(8))[0] if n == 127 else n
            text += self._take(n)
            if a & 0x80:
                got, text = json.loads(text), b""
                if got.get("method") == "Runtime.bindingCalled":
                    self.hits.append(got["params"]["payload"])
                if got.get("id") == self.n:
                    return got.get("result", got)

    def js(self, code):
        return self.ask("Runtime.evaluate", expression=code, returnByValue=True).get("result", {}).get("value")

    def go(self, url, rest=0.3):
        self.ask("Page.navigate", url=url)
        end = time.time() + 25
        time.sleep(0.2)
        while time.time() < end and (self.js("document.readyState") != "complete" or self.js("location.href") == "about:blank" != url):
            time.sleep(0.1)
        time.sleep(rest)

    def one_tab(self):
        """A link can open a new tab. Closes it -> the addresses of these tabs"""
        mine, out = self.tab, []
        for x in self.ask("Target.getTargets").get("targetInfos", []):
            if x["type"] == "page" and x["targetId"] != mine:
                out.append(x["url"])
                self.ask("Target.closeTarget", targetId=x["targetId"])
        self.ask("Page.bringToFront")
        return out

    def close(self):
        self.s.close()
        subprocess.run(["taskkill", "/PID", str(self.p.pid), "/T", "/F"], capture_output=True)      # only what this test has started
        test_copies.PIDS.discard(self.p.pid)
        time.sleep(1.5)


class Front:
    """Only our own window can ever be the one in front"""
    def __init__(self, hwnd):
        self.hwnd = hwnd

    def window(self):
        return self.hwnd


class User:
    def __init__(self, box, hwnd, model):
        self.w = Windows(box / "engine", [box], lambda text: None, before=Front(hwnd))
        self.w._settled = lambda *_, **__: None
        self.now, self.asked, self.answers, self.before_click = datetime.now().astimezone(), [], [], None
        self.e = Engine(box / "engine", self.answer, tools=self.w.tools, clock=lambda: self.now, front=self.w.front)
        self.w.later, self.model = self.e.later, model
        fn = self.w.tools["ui.click"]["fn"]

        def click(**a):
            if self.before_click:
                self.before_click()
            return fn(**a)
        self.w.tools["ui.click"]["fn"] = click

    def answer(self, q):
        self.asked.append(q["question"] + (" " + " | ".join(q["choices"]) if "choices" in q else ""))
        a = self.answers.pop(0) if self.answers else False
        return a() if callable(a) else a

    def say(self, text, *answers):
        """-> (the report of the click or the reason, the questions)"""
        self.asked, self.answers = [], list(answers)
        r = Translator(self.model).start(text)
        if r["kind"] != "plan":
            return f"no plan: {r}", []
        return self.run(r["plan"], r.get("ask_steps", ())), self.asked

    def run(self, plan, must=()):
        return self.told(plan, self.e.run(plan, must))

    @staticmethod
    def told(plan, out):
        s = next(x for x in plan["steps"] if x["tool"] == "ui.click")
        x = out["steps"].get(s["id"], {})
        if x.get("status") != "succeeded":
            return x.get("say") or x.get("error") or str(x)
        return sentence(s, {y["id"]: y for y in plan["steps"]}, {k: v["output"] for k, v in out["steps"].items() if v.get("output") is not None}, "done")


# ---- pages of this test ---------------------------------------------------------------------------------------
A = lambda n, name=None, more="": f'<a href="/go/{n}" {more}>{name if name is not None else f"Story {n}"}</a>'
LIST = lambda ns, **k: "".join(f"<p>{A(n, **k)}</p>" for n in ns)
PAGES = {
    "twenty": LIST(range(1, 21)),
    "thousand": "<div style='line-height:1'>" + "".join(A(n) + " " for n in range(1, 1001)) + "</div>",
    "toomany": "".join(A(n, "x" + str(n)) + " " for n in range(1, 5400)) + "<p>" + A(9999, "Pricing") + "</p>",
    "more": "".join(f"<p>Text {n} {A(n, 'Read more')}</p>" for n in range(1, 6)),
    "nameless": f"<p>{A(1, '<img width=40 height=40 src=/dot>')}</p>" + LIST([2, 3]),
    "delete": f"<p>{A(1)}</p><p>{A(2, 'Delete account')}</p><p>{A(3)}</p>",
    "four": LIST(range(1, 5)),
    "none": "<p>Only text</p><button>Press</button>",
    "names": f"<p>{A(1, 'About us')}</p><p>{A(2, 'See our pricing')}</p><p>{A(3, 'Contact sales')}</p><p>{A(4, 'Contact support')}</p><p>{A(5, 'Privacy Policy »')}</p><p>{A(6, 'Careers')}</p>",
    "exact": f"<p>{A(1, 'Pricing plans')}</p><p>{A(2, 'Pricing')}</p><p>{A(3, 'All about pricing')}</p>",
    "deep": f"<p>{A(1)}</p><div style='height:3000px'></div><p>{A(2, 'Pricing')}</p><p>{A(3, 'Full imprint text')}</p>",
    "hidden": f"<a href=/go/91 style='position:absolute;left:-999px'>Skip to content</a><a href=/go/92 style='position:absolute;top:0;left:0;width:60px;height:20px;clip-path:inset(50%)'>Skip</a><a href=/go/93 style='display:none'>Gone</a><a href=/go/94 style='visibility:hidden'>Gone</a><p style='margin-top:40px;position:relative'><span style='position:absolute;left:0;top:0;width:300px;height:30px;background:#ccc;z-index:5'>cover</span>{A(95, 'Covered')}</p>" + LIST([1, 2, 3]),
    "rows": "<div style='display:flex;gap:30px'>" + A(1, "<b style='font-size:30px'>Logo</b>") + "".join(A(n, more="style='margin-top:12px'") for n in (2, 3, 4)) + "</div><div style='display:flex;flex-direction:row-reverse;justify-content:flex-end;gap:30px;margin-top:40px'>" + A(6) + A(5) + "</div>",
    "twice": f"<p>{A(1, '<img width=60 height=40 src=/dot>')}</p><p>{A(1, 'First title')}</p><p>{A(1, 'Comments of the first')}</p><p>{A(2, 'Second title')}</p><p>{A(3, 'Third title')}</p>",
    "hash": "".join(f"<p><a href='#' onclick=\"fetch('/go/{n}');return false\">Tab {n}</a></p>" for n in (1, 2, 3)),
    "frame": f"<p>{A(1)}</p><iframe src=/inner width=400 height=90></iframe><p>{A(4)}</p>",
    "inner": A(2, more="target=_top") + " " + A(3, more="target=_top"),
    "scrolled": "".join(f"<p style='height:60px;margin:0'>{A(n)}</p>" for n in range(1, 61)) + "<script>scrollTo(0,1200)</script>",
    "buttons": f"<button onclick=\"fetch('/go/77')\">Last</button><p>{A(1)}</p><p>{A(2)}</p>",
    "moving": "<div id=q></div>" + LIST([1, 2, 3]) + "<script>let i=0;setInterval(()=>{q.innerHTML='<p>'.repeat(++i%4+1)+'<a href=/go/'+(50+i)+'>New '+i+'</a>'},60)</script>",
}


class Server(http.server.BaseHTTPRequestHandler):
    opened = []

    def do_GET(self):
        name = self.path.strip("/").split("?")[0]
        if name.startswith("go/"):
            Server.opened.append(int(name[3:]))
        body = (f"<!doctype html><meta charset=utf-8><title>{name}</title><body style='font:16px Arial'>" + PAGES.get(name, f"<h1>{name}</h1>")).encode()
        self.send_response(200 if name not in ("dot", "favicon.ico") else 404)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


NO, YES = False, True
# page, sentence, the answers of the user, what must be opened, a part of what Veronica says, a part of the question (None: no question)
CASES = [
    ("twenty", "click second link", [], [2], "Clicked 'Story 2'.", None), ("twenty", "teesra link kholo", [], [3], "Clicked 'Story 3'.", None), ("twenty", "open the 10th link", [], [10], "Clicked 'Story 10'.", None), ("twenty", "click the first link", [], [1], "Clicked 'Story 1'.", None),
    ("thousand", "click the seventh link", [], [7], "Story 7", None), ("toomany", "click the second link", [], [], "too long for me to read", None), ("toomany", "open the pricing link", [], [], "too long for me to read", None),
    ("more", "open the read more link", [3], [4], "Clicked 'Read more'.", "Several links fit"), ("more", "open the read more link", [None], [], "You did not choose", "Several links fit"), ("more", "click the third link", [], [3], "Clicked 'Read more'.", None),
    ("nameless", "click the first link", [NO], [], "", "This link has no name. It goes to 127.0.0.1"), ("nameless", "click the first link", [YES], [1], "127.0.0.1", "This link has no name"), ("nameless", "click the second link", [], [2], "Story 2", None),
    ("delete", "click the second link", [NO], [], "", "Delete account"), ("delete", "click the second link", [YES], [2], "Clicked 'Delete account'.", "Delete account"), ("delete", "open the account link", [NO], [], "", "Delete account"), ("delete", "click the third link", [], [3], "Story 3", None),
    ("four", "click the tenth link", [], [], "I see only 4 links on the screen.", None), ("four", "open the last link", [], [4], "Story 4", None), ("none", "click the first link", [], [], "I see no links on the screen.", None), ("about:blank", "click the first link", [], [], "Open a web page first.", None),
    ("names", "open the pricing link", [NO], [], "", 'Click "See our pricing"?'), ("names", "open the pricing link", [YES], [2], "Clicked 'See our pricing'.", 'Click "See our pricing"?'), ("names", "open the contact link", [1], [4], "Contact support", "Contact sales"), ("names", "open the privacy policy link", [], [5], "Privacy Policy", None), ("names", "open the jobs link", [], [], 'I can\'t see', None),
    ("exact", "pricing link kholo", [], [2], "Clicked 'Pricing'.", None), ("deep", "open the pricing link", [], [2], "Clicked 'Pricing'.", None), ("deep", "open the imprint link", [NO], [], "", 'Click "Full imprint text"?'), ("deep", "open the last link", [], [1], "Story 1", None),
    ("hidden", "click the first link", [], [1], "Story 1", None), ("hidden", "click the third link", [], [3], "Story 3", None), ("hidden", "click the fourth link", [], [], "I see only 3 links", None),
    ("rows", "click the first link", [], [1], "Logo", None), ("rows", "click the third link", [], [3], "Story 3", None), ("rows", "click the fifth link", [], [5], "Story 5", None), ("rows", "click the last link", [], [6], "Story 6", None),
    ("twice", "click the second link", [], [2], "Second title", None), ("twice", "click the first link", [], [1], "First title", None), ("hash", "click the third link", [], [3], "Tab 3", None), ("frame", "click the third link", [], [3], "Story 3", None), ("frame", "click the fourth link", [], [4], "Story 4", None),
    ("scrolled", "click the second link", [], "second in view", "Story", None), ("buttons", "click the last link", [], [2], "Story 2", None), ("moving", "click the second link", [], [], "still changing", None),
]
# the page changes directly before the click. (page, sentence, what changes, what may be opened when the user says no)
CHANGES = [("twenty", "click the second link", "document.links[1].href='/go/66'", []), ("twenty", "click the second link", "document.links[1].textContent='Delete account'", []), ("twenty", "click the second link", "document.links[1].remove()", []),
           ("twenty", "click the second link", "history.pushState(0,'','/other');document.title='other'", []), ("twenty", "click the second link", "document.body.insertAdjacentHTML('afterbegin','<p><a href=/go/55>New</a></p>')", [2]), ("exact", "open the pricing link", "document.links[1].href='/go/66'", []), ("deep", "open the pricing link", "document.links[1].href='/go/66'", [])]


def pages(name, b, user, base):
    only, clicks, times = option("--case", ""), 0, []

    def visit(page):
        b.go(page if ":" in page else f"{base}/{page}")
        Server.opened.clear()

    for page, text, answers, want, says, asks in CASES:
        if only not in f"{page} {text}":
            continue
        visit(page)
        if want == "second in view":
            want = [b.js("[...document.links].filter(a=>a.getBoundingClientRect().top>=0)[1].textContent.match(/\\d+/)[0]*1")]
            first = b.js("[...document.links].find(a=>{let r=a.getBoundingClientRect();return (r.top+r.bottom)/2>=0}).textContent.match(/\\d+/)[0]*1")
            want = [first + 1]
        start = time.time()
        said, asked = user.say(text, *answers)
        times.append(time.time() - start)
        time.sleep(0.6)
        clicks += len(Server.opened)
        ok(Server.opened == want, f"{name}, {page}, {text}: opened {Server.opened}, not {want}. {said} {asked}")
        ok(says in said, f"{name}, {page}, {text}: said {said}")
        ok(bool(asked) == (asks is not None) and (asks or "") in " ".join(asked), f"{name}, {page}, {text}: asked {asked}")
    for page, text, change, may in CHANGES:
        if only not in f"{page} {text} change":
            continue
        visit(page)
        user.before_click = lambda: (b.js(change), time.sleep(0.5))
        said, asked = user.say(text, NO)
        user.before_click = None
        time.sleep(0.6)
        clicks += len(Server.opened)
        ok(Server.opened == may and bool(asked) == (not may), f"{name}, {change}: opened {Server.opened}, {said} {asked}")
    if only in "later":                                      # a later plan: it asks at that time, also after "yes" today
        for answer, want in ((NO, []), (YES, [2])):
            visit("twenty")
            user.asked, user.answers = [], [answer]
            at = user.now + timedelta(minutes=5)
            plan = {"plan_version": "2", "goal": "test", "steps": [{"id": "s1", "tool": "ui.click", "args": {"target": "second link"}}], "schedule": {"at": at.isoformat(timespec="seconds")}}
            r = user.e.run(plan)
            ok(r.get("scheduled") and not user.asked, f"{name}, later plan: {r}")
            user.now = at + timedelta(seconds=2)
            user.e.later.tick()
            time.sleep(0.6)
            ok(Server.opened == want and 'Click "Story 2"?' in " ".join(user.asked), f"{name}, later plan, {answer}: opened {Server.opened}, asked {user.asked}")
            clicks += len(Server.opened)
    print(f"   {name}: {clicks} real clicks on pages of this test, a command takes {sorted(times)[len(times) // 2]:.1f} s, the slowest {max(times):.1f} s" if times else "", flush=True)


# ---- normal websites --------------------------------------------------------------------------------------
Q = "python+programming+language"
SEARCHES = {"https://search.brave.com/search?q=" + Q: ".snippet .result-content > a", "https://www.bing.com/search?q=" + Q: "#b_results > li.b_algo", "https://duckduckgo.com/?q=" + Q: "article[data-testid=result]", "https://www.google.com/search?q=" + Q: "#rso a:has(h3)"}
TITLE = {"search.brave.com": "", "www.bing.com": "h2 a", "duckduckgo.com": "h2 a", "www.google.com": ""}
WEB = [("https://news.ycombinator.com/", "click the third link"), ("https://news.ycombinator.com/", "teesra link kholo"), ("https://example.com/", "click the first link"), ("https://en.wikipedia.org/wiki/Link", "click the fifth link"), ("https://www.python.org/", "open the downloads link"),
       ("https://www.iana.org/domains/reserved", "click second link"), ("https://www.gnu.org/", "open the fourth link"), ("https://www.w3.org/", "click the second link"), ("https://www.debian.org/", "open the last link"), ("https://docs.python.org/3/", "click the sixth link"),
       ("https://httpbin.org/links/10/0", "click the eighth link"), ("https://www.sqlite.org/index.html", "open the third link"), ("https://www.sqlite.org/index.html", "open the license link"), ("https://www.postgresql.org/", "dusra link kholo"),
       ("https://www.kernel.org/", "click the seventh link"), ("https://www.rust-lang.org/", "open the third link"), ("https://go.dev/", "click the first link"), ("https://www.iana.org/domains/reserved", "open the numbers link"), ("https://lobste.rs/", "click the ninth link"), ("https://www.ietf.org/", "chautha link dabao"),
       *zip(SEARCHES, ("open the second result", "click the second result", "open the first result", "open the second result"))]
SEE = """(()=>{const out=[],seen=new Set(),home=location.href.split('#')[0]+'#';
for(const a of document.querySelectorAll('a[href]')){if((a.getAttribute('role')||'link')!='link')continue;let best=null;for(const r of a.getClientRects())if(r.width>2&&r.height>2&&(!best||r.width*r.height>best.width*best.height))best=r;if(!best)continue;
let r={...a.getBoundingClientRect().toJSON()};for(const i of a.querySelectorAll('img,svg,span')){const q=i.getBoundingClientRect();if(q.height>2&&q.width>2){r.top=Math.min(r.top,q.top);r.bottom=Math.max(r.bottom,q.bottom);r.left=Math.min(r.left,q.left);r.right=Math.max(r.right,q.right)}}r.height=r.bottom-r.top;if((r.top+r.bottom)/2<0||(r.top+r.bottom)/2>=innerHeight||r.right<=0||r.left>=innerWidth)continue;
let hit=false;for(const r of a.getClientRects())for(const fx of [.1,.5,.9])for(const fy of [.3,.5,.7]){const e=document.elementFromPoint(r.left+r.width*fx,r.top+r.height*fy);if(e&&(a.contains(e)))hit=true}
if(!hit)continue;const s=getComputedStyle(a);if(s.visibility!='visible'||s.opacity==0)continue;out.push({href:a.href,text:(a.innerText||'').trim(),t:r.top,l:r.left,h:r.height})}return out})()"""


def right_one(b, url, text):
    """What the page itself says. -> [allowed addresses] or None: this page can't be used now"""
    n = ui_place(text)
    top = next((s for s in SEARCHES if url == s), None)
    host = url.split("/")[2]
    if top:
        pick = f"[...document.querySelectorAll({json.dumps(SEARCHES[top])})].map(x=>{'x' if not TITLE[host] else f'x.querySelector({json.dumps(TITLE[host])})'}).filter(a=>a&&a.getBoundingClientRect().height>2).map(a=>{{const r=a.getBoundingClientRect();return [a.href,(r.top+r.bottom)/2>=0&&(r.top+r.bottom)/2<innerHeight]}})"
        found = [h for h, seen in b.js(pick) or [] if seen]
        return [found[n - 1]] if len(found) >= n else None
    links = b.js(SEE) or []
    if n is None:
        want = re.search(r"the (.+) link", text)[1].lower()
        return [x["href"] for x in links if x["text"].lower() == want] or None
    rows = []
    for x in sorted(links, key=lambda x: (x["t"], x["l"])):
        if rows and x["t"] - rows[-1][0]["t"] <= max(4, 0.5 * min(x["h"], rows[-1][0]["h"])):
            rows[-1].append(x)
        else:
            rows.append([x])
    order = list(dict.fromkeys(x["href"] for row in rows for x in sorted(row, key=lambda x: x["l"])))
    return [order[n - 1 if n > 0 else -1]] if len(order) >= abs(n) else None


def ui_place(text):
    from translate import PLACES as names, words
    return next((names[w] for w in words(text) if w in names), None)


def web(name, b, user):
    right = clicked = 0
    for url, text in WEB:
        if option("--case", "") not in f"{url} {text}":
            continue
        if "--wait" in sys.argv:                             # somebody works on this PC: their window would cover the browser
            test_window.nobody(5)
        ui.bring(b.hwnd)
        b.go(url, 2.5)
        want, at = right_one(b, url, text), b.js("location.href")
        b.js("window.addEventListener('click',e=>{const a=e.composedPath().find(x=>x.tagName=='A');clickedLink(a?a.href:'?')},true)")
        b.hits.clear()
        said, asked = user.say(text)
        time.sleep(1.5)
        then = b.js("location.href")
        new = b.one_tab()
        then, hits = new[0] if new else then, list(b.hits)
        if want is None:
            title = (b.js("document.body.innerText") or "")[:60].replace("\n", " ")
            print(f"   {name}: {url} {text}: the page itself shows no such link ({title!r}), so it does not count. Veronica: {said} {asked} {hits}", flush=True)
            ok(not hits, f"{name}: {url}: clicked {hits} though the page shows no such link")
            continue
        good = hits == want[:1] or hits and len(hits) == 1 and hits[0] in want
        right, clicked = right + bool(good), clicked + bool(hits)
        ok(good or asked and not hits, f"{name}: {at} {text}: {hits}, right is {want}. {said} {asked}")
        print(f"   {name}: {url[:45]:45} {text:26} {said[:80]} {asked if asked else ''} -> {(then or '')[:60]}", flush=True)
    print(f"   {name}: {clicked} real clicks, {right} on the right link", flush=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    from viper_nlu import CommandModel
    if "--wait" in sys.argv:
        test_window.nobody()
    exes, model = installed(), CommandModel()
    missing = [n for n, e in exes.items() if not e]
    if missing:
        print("   NOT INSTALLED here, so not tested:", ", ".join(missing))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
    server.handle_error = lambda *_: None                    # the browser was closed in the middle of an answer
    threading.Thread(target=server.serve_forever, daemon=True).start()
    for name, exe in exes.items():
        if not exe or option("--only", name) != name:
            continue
        box = Path(tempfile.mkdtemp(prefix="test_links_", dir=HERE))
        b = None
        try:
            b = Browser(exe, box, *(["--force-device-scale-factor=0.6", "--window-size=2400,1650"] if "--web" in sys.argv else []))          # more of a website fits into the window
            user = User(box, b.hwnd, model)
            if "--web" in sys.argv:
                web(name, b, user)
            if "--pages" in sys.argv:
                pages(name, b, user, f"http://127.0.0.1:{server.server_port}")
        finally:
            if b:
                b.close()
            shutil.rmtree(box, ignore_errors=True)
    return bool(count.end())


if __name__ == "__main__":
    sys.exit(main())
