"""python test_links.py              the 60 sentences of checks/links_60.txt with the real model, and made-up pages. Nothing is opened or clicked
python test_links.py --quick      without the model. Real clicks: test_links_web.py
python test_links.py --old FILE   writes the answers for the old sentences (check_200, full_200, danger_50, links_60) into FILE, to compare two versions of the code"""
import base64, json, re, shutil, sys, tempfile
from pathlib import Path
import translate, ui, win
from check_tools import HERE
from engine import ToolError
from test_count import Count
from test_translate import NOW, ZONE
from translate import Translator, link_phrase, link_target
from windows_tools import Windows

count = Count("links")
ok = count.ok


def say(r):
    """What the user would see, without the time it took"""
    return json.dumps({k: v for k, v in r.items()}, ensure_ascii=False, sort_keys=True, default=str)


def without(model, text):
    """The answer as it was before the rule for links"""
    real, translate.with_link = translate.with_link, lambda *_: None
    try:
        return Translator(model, now=lambda: NOW, zone=ZONE).start(text)
    finally:
        translate.with_link = real


def old_sentences():
    out = [json.loads(x)["text"] for x in (HERE / "checks/check_200.jsonl").read_text(encoding="utf-8").splitlines()]
    for f in ("full_200.txt", "danger_50.txt"):
        for line in (HERE / "checks" / f).read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                out.append(line.split(" | ")[1 if f == "full_200.txt" else 0].split("=>")[0].strip())
    return out


def sentences(model):
    for line in (HERE / "checks/links_60.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            continue
        kind, text, *want = (x.strip() for x in line.split(" | "))
        r = Translator(model, now=lambda: NOW, zone=ZONE).start(text)
        if kind == "N":
            ok(say(r) == say(without(model, text)) and link_phrase(text) is None, f"{text}: must not change: {link_phrase(text)} {say(r)[:200]}")
            continue
        steps = r["plan"]["steps"] if r["kind"] == "plan" else []
        clicks = [s["args"]["target"] for s in steps if s["tool"] == "ui.click"]
        ok(clicks == want or r["kind"] == "question" and r["why"] == "not sure" and want[0] in r["question"], f"{text}: {say(r)[:300]}")
        rest = {"volume": "volume.set", "scroll": "ui.scroll", "brave": "app.open"}
        ok(r["kind"] != "plan" or all(any(s["tool"] == tool for s in steps) for w, tool in rest.items() if w in text), f"{text}: the rest is lost: {steps}")
        if r["kind"] == "question":
            print("   asks:", text, "->", r["question"])
    for text in old_sentences():
        got = Translator(model, now=lambda: NOW, zone=ZONE).start(text)
        ok(say(got) == say(without(model, text)), f"an old sentence has changed: {text}")


def targets():
    for t, want in {"second link": ("place", 2), "teesra link": ("place", 3), "aakhri result": ("place", -1), "the 10th link": ("place", 10), "first search result": ("place", 1), "pricing link": ("name", "pricing"), "Pricing wala link": ("name", "Pricing"), "11th link": None, "second last link": None, "this link": None, "link": None, "second": None, "Next": None, "my exam result": None}.items():
        ok(link_target(t) == want, f"{t}: {link_target(t)}")


# what the pages really looked like on 2027-01-01, in Brave: name, address, rect. True: a heading is at the same place
def page_of(*rows):
    links, heads = [], []
    for name, address, rect, head in rows:
        links.append({"name": name, "address": address, "to": ui.leads_to(address), "rect": rect})
        heads += [rect] if head else []
    return [x["name"][:12] for x in ui.results(links, heads)]


def search_pages():
    google = page_of(("Images", "https://www.google.com/search?q=python&udm=2", (200, 150, 260, 180), False), ("Python Ad https://ads.example", "https://www.googleadservices.com/pagead/aclk?x=1", (200, 200, 700, 250), True),
                     ("Welcome to Python.org Python https://www.python.org", "https://www.python.org/", (200, 300, 700, 360), True), ("Downloads", "https://www.python.org/downloads/", (220, 400, 320, 420), True), ("Python (programming language) Wikipedia https://en.wikipedia.org › wiki", "https://en.wikipedia.org/wiki/Python", (200, 500, 700, 560), True),
                     ("More results", "https://www.google.com/search?q=python&start=10", (200, 900, 300, 920), False))
    ok(google == ["Welcome to P", "Python (prog"], f"Google: {google}")
    brave = page_of(("News", "https://search.brave.com/news?q=python", (226, 88, 300, 124), False), ("Ad https://shop.example", "https://search.brave.com/a/redirect?x", (175, 200, 823, 260), False), ("🌐 Wikipedia https://en.wikipedia.org › wiki", "https://search.brave.com/go/v1#AW9", (175, 393, 823, 461), False), ("History", "https://en.wikipedia.org/wiki/History_of_Python", (190, 480, 260, 500), False), ("🌐 Python https://python.org", "https://python.org/", (175, 597, 823, 665), False))
    ok(brave == ["🌐 Wikipedia ", "🌐 Python htt"], f"Brave Search: {brave}")
    code = "https://www.bing.com/ck/a?!&&p=d7&u=a1" + base64.urlsafe_b64encode(b"https://www.python.org/").decode().rstrip("=") + "&ntb=1"
    bing = page_of(("Images", "https://www.bing.com/ck/a?!&&p=af&u=a1L2ltYWdlcw", (307, 84, 380, 114), False), ("Python for Beginners", "https://www.bing.com/aclk?ld=e8", (114, 245, 500, 270), True), ("Python.org https://www.python.org", code, (114, 710, 400, 750), False), ("Welcome to Python.org", code, (114, 758, 322, 780), True), ("Downloads", "https://www.python.org/downloads/", (114, 850, 700, 890), False))
    ok(bing == ["Welcome to P"] and ui.leads_to(code) == "https://www.python.org/", f"Bing: {bing} {ui.leads_to(code)}")
    duck = page_of(("Videos", "https://duckduckgo.com/?q=python&iax=videos", (222, 69, 280, 107), False), ("https://ad.example", "https://duckduckgo.com/y.js?ad=1", (150, 170, 400, 190), False), ("Ad", "https://duckduckgo.com/y.js?ad=1", (150, 195, 500, 220), True),
                   ("https://www.python.org", "https://www.python.org/", (150, 300, 400, 320), False), ("Welcome to Python.org", "https://www.python.org/", (150, 325, 500, 350), True), ("About", "https://www.python.org/about/", (160, 400, 220, 420), False))
    ok(duck == ["Welcome to P"], f"DuckDuckGo: {duck}")
    for a, yes in {"https://www.google.com/search?q=a": 1, "https://www.google.co.in/search?q=a": 1, "https://duckduckgo.com/?q=a": 1, "https://www.bing.com/search?q=a": 1, "https://search.brave.com/search?q=a": 1, "https://www.google.com/maps": 0, "https://evilgoogle.com/search?q=a": 0, "https://example.com/?u=https://www.google.com/search": 0}.items():
        ok(bool(re.match("(?i)https?://(" + ui.SEARCH + ")", a)) == bool(yes), f"a search page? {a}")
    ok(ui.leads_to("https://www.google.com/url?q=https://a.example/x&sa=D") == "https://a.example/x" and ui.leads_to("https://duckduckgo.com/l/?uddg=https%3A%2F%2Fa.example") == "https://a.example" and ui.leads_to("https://www.bing.com/ck/a?u=a1%%%") , "counting links")
    for a, site in {"https://www.python.org:8080/a?b": "python.org:8080", "https://google.com@evil.example/x": "evil.example", "HTTPS://EXAMPLE.com": "example.com", "https://duckduckgo.com/l/?uddg=https%3A%2F%2Fa.example%2Fq%3Fx%3D%25&rut=1": "a.example", "javascript:x": "", "mailto:a@b.example": "", "": "", "https://www.bing.com/ck/a?u=a1/w": "bing.com"}.items():
        ok(ui.website(a) == site, f"the website of {a}: {ui.website(a)}")


def what_it_says():
    """The sentences for pages that can't be counted, without a browser"""
    box = Path(tempfile.mkdtemp(prefix="test_links_", dir=HERE))
    real = ui.page, ui.names
    try:
        w = Windows(box / "engine", [box], lambda text: None)
        w._ready, browser = lambda tool: {"real": {"hwnd": 1}}, [True]
        w._browser, ui.names, found = lambda hwnd: browser[0], lambda hwnd: found, []
        link = lambda n, name="Story", to="https://a.example/": {"name": name, "address": to + str(n), "to": to + str(n), "id": [1, n], "rect": (0, n, 9, n + 1)}
        good = {"address": "https://a.example/", "two": False, "cut": False, "busy": False, "search": False, "links": [link(1), link(2)], "more": [], "unsure": False}

        def says(target, page):
            ui.page = lambda hwnd, place=None, want=None: page and {**page, "links": [x for x in page["links"] if not want or want(x["name"])]}
            try:
                return json.dumps(w.find_ui_click(target), ensure_ascii=False)
            except ToolError as e:
                return str(e)
        for more, target, want in (({}, "third link", "I see only 2 links on the screen."), ({"links": [link(1)]}, "third link", "I see only 1 link on the screen."), ({"links": [link(1)], "search": True}, "third result", "I see only 1 result on the screen."), ({"links": []}, "first link", "I see no links on the screen."), ({"two": True}, "first link", "two web pages side by side"), ({"busy": True}, "first link", "still changing"),
                                   ({"cut": True}, "first link", "too long for me to read"), ({"cut": True}, "story link", "too long for me to read"), ({}, "second link", '"id": [1, 2]'), ({"unsure": True}, "second link", 'Click \\"Story\\"?'), ({"links": [link(1), link(2, "Story two")]}, "two link", 'Click \\"Story two\\"?'), ({"links": [link(1, "")]}, "first link", "This link has no name. It goes to a.example. Click it?"), ({"links": [link(1, "", "javascript:x")]}, "first link", "an address that it does not tell")):
            got = says(target, {**good, **more})
            ok(want in got, f"{more}, {target}: {got}")
        front, win.user32 = win.user32, type("User32", (), {"GetForegroundWindow": staticmethod(lambda: at[0])})
        try:
            at = [1]
            ok(says("first link", None) == "Open a web page first.", "no web page")
            at = [2]
            ok("Another window covers the web page" in says("first link", None) and "covers the web page" in says("pricing link", None), "the browser is behind another window")
        finally:
            win.user32 = front
        browser[0] = False                                   # another app is in front
        ok(says("first link", good) == "Open a web page first." and says("pricing link", good) == "Open a web page first.", "another app in front")
        found.append({"name": "Pricing", "kind": "link", "id": [3], "on": True, "where": "left"})
        ok('"Pricing"' in says("pricing link", good) and "page" not in json.loads(says("pricing link", good))["real"], "a link of another app is clicked as before")
    finally:
        ui.page, ui.names = real
        shutil.rmtree(box, ignore_errors=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    from viper_nlu import CommandModel
    if "--old" in sys.argv:
        model, out = CommandModel(), {}
        lines = [x.split(" | ")[1].strip() for x in (HERE / "checks/links_60.txt").read_text(encoding="utf-8").splitlines() if x.startswith("N")]
        for text in old_sentences() + lines:
            out[text] = say(Translator(model, now=lambda: NOW, zone=ZONE).start(text))
        open(sys.argv[sys.argv.index("--old") + 1], "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=0))
        return 0
    targets()
    search_pages()
    what_it_says()
    if "--quick" in sys.argv:
        return bool(count.end())
    sentences(CommandModel())
    return bool(count.end())


if __name__ == "__main__":
    sys.exit(main())
