"""The calculator: a sum in the words of the user -> the number. No eval: only numbers, + - * / ^ and brackets.
    calculate("nine times nine") -> "81"      calculate("15% of 2400") -> "360"
BadSum: it can't be calculated. ZeroDivisionError: divided by zero."""
import math, re
from common import near

HINDI = {"ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "panch": 5, "paanch": 5, "chhe": 6, "che": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10, "gyarah": 11, "barah": 12, "pandrah": 15, "bees": 20, "tees": 30, "chalis": 40, "pachas": 50, "sau": 100, "hazar": 1000, "hazaar": 1000}
ONES = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * i + 20 for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
BIG = {"hundred": 100, "thousand": 1000, "lakh": 100_000, "million": 1_000_000, "crore": 10_000_000, "billion": 1_000_000_000}
SMALL = {k: v for k, v in HINDI.items() if v < 100}
BIG.update({k: v for k, v in HINDI.items() if v >= 100})
SIGN = {"plus": "+", "add": "+", "added": "+", "minus": "-", "less": "-", "subtract": "-", "times": "*", "multiplied": "*", "multiply": "*", "into": "*", "guna": "*", "x": "*", "divided": "/", "divide": "/", "over": "/", "percent": "%", "point": "point", "and": "and", "aur": "aur",
        "by": "by", "of": "of", "to": "to", "the": "the", "a": "a", "an": "a", "power": "power", "square": "square", "root": "root", "squared": "squared", "cubed": "cubed", "cube": "cube", "half": "half", "third": "third", "quarter": "quarter", "ka": "ka", "ke": "ka", "ki": "ka", "jod": "jod",
        "is": "", "what": "", "whats": "", "calculate": "", "equals": "", "rupees": "", "dollars": "", "euros": "", "bhag": "/", "ghata": "-"}
WORDS = {**ONES, **TENS, **BIG, **SMALL, **SIGN}
PATTERN = re.compile(r"\d[\d,]*(?:\.\d+)?|\.\d+|\*\*|[a-z]+|\S")


class BadSum(ValueError):
    pass


def word(w):
    """A word that is known, also with one small mistake. Two words glued together are taken apart. Else BadSum"""
    if w in WORDS:
        return [w]
    for i in range(2, len(w) - 1):                          # "dividedby", "nine timesnine"
        if w[:i] in WORDS and w[i:] in WORDS and len(w) > 5:
            return [w[:i], w[i:]]
    if len(w) >= 4:
        found = {k for k in WORDS if len(k) >= 4 and near(w, k)}
        if len(found) == 1:
            return [found.pop()]
    raise BadSum(w)


def tokens(text):
    out = []
    text = text.lower().replace("×", "*").replace("÷", "/").replace("−", "-").replace("–", "-").replace("√", " square root of ").replace("²", " squared ").replace("³", " cubed ")
    text = re.sub(r"[?=$€£₹'\"]|\.(?!\d)", " ", text)
    for t in PATTERN.findall(text):
        if t[0].isdigit() or t[0] == ".":
            digits = t.rstrip(",")
            if "," in digits and not re.fullmatch(r"\d{1,3}(,\d{2})*,\d{3}(\.\d+)?|\d{1,3}(,\d{3})+(\.\d+)?", digits):
                raise BadSum(t)                             # "3,5": 3.5 or 35? never guess
            digits = digits.replace(",", "")
            out.append(float(digits) if "." in digits else int(digits))
        elif t.isalpha():
            out += [w for w in word(t) if WORDS[w] != ""]
        elif t in "+-*/%^()":
            out.append(t)
        elif t == "**":
            out.append("^")
        else:
            raise BadSum(t)
    return out


def spoken(ts):
    """"three hundred and fifty five" -> 355, "two point five" -> 2.5"""
    out, i = [], 0
    while i < len(ts):
        t = ts[i]
        if not (t in ONES or t in TENS or t in SMALL or t in BIG):
            out.append(SIGN.get(t, t) if isinstance(t, str) else t)
            i += 1
            continue
        chunks, part, last = [], 0, None                     # chunks: [(how much, its big word)]
        if t in BIG and out and isinstance(out[-1], (int, float)):                 # "2 lakh"
            part = out.pop()
        while i < len(ts):
            t = ts[i]
            if t == "and" and last in BIG and i + 1 < len(ts) and (ts[i + 1] in ONES or ts[i + 1] in TENS or ts[i + 1] in SMALL):
                i += 1
                continue
            v = {**ONES, **TENS, **SMALL}.get(t)
            if v is not None:
                if last is not None and not (last in BIG or last in TENS and 0 < v < 10):
                    raise BadSum(t)                         # "nine nine"
                part += v
            elif t in BIG:
                if BIG[t] == 100:
                    part = (part or 1) * 100
                else:
                    if last in BIG and BIG[last] != 100 and BIG[last] >= BIG[t]:
                        raise BadSum(t)                     # "million thousand"
                    while chunks and chunks[-1][1] < BIG[t]:                       # "5 thousand crore": the thousand belongs to the crore
                        part += chunks.pop()[0]
                    chunks.append(((part or 1) * BIG[t], BIG[t]))
                    part = 0
            else:
                break
            last, i = t, i + 1
        out.append(sum(n for n, _ in chunks) + part)
    done, i = [], 0
    while i < len(out):                                      # "two point five"
        if out[i] == "point":
            digits = []
            while i + 1 < len(out) and type(out[i + 1]) is int and 0 <= out[i + 1] < 10:
                digits.append(str(out[i + 1]))
                i += 1
            if not digits or not done or type(done[-1]) is not int:
                raise BadSum("point")
            done[-1] = float(f"{done[-1]}.{''.join(digits)}")
        else:
            done.append(out[i])
        i += 1
    return done


def signs(ts):
    """The words of a sum -> only numbers and signs"""
    s = " ".join(f"{t}" if isinstance(t, str) else f"<{t!r}>" for t in ts)
    n = r"<[^>]+>"
    s = re.sub(rf"^({n}) aur ({n})(?: ka)? jod$", r"\1 + \2", s)
    s = re.sub(rf"^({n}) (?:ka|of) ({n}) %$", r"\2 % of \1", s)                  # "2400 ka 15%"
    s = re.sub(r"\b(?:to )?(?:the )?power(?: of)?\b", "^", s)
    s = re.sub(r"\b(?:the )?square root(?: of)?\b", "root", s)
    s = re.sub(rf"\bsquare of ({n})", r"\1 squared", s)
    s = re.sub(rf"\bcube of ({n})", r"\1 cubed", s)
    s = s.replace("squared", "^ <2>").replace("cubed", "^ <3>")
    part = {"half": "<0.5>", "third": "<1> / <3>", "quarter": "<0.25>"}
    what = rf"(?:the )?((?:root )?(?:{n}|\( [^()]* \))(?: \^ {n})?(?: %)?)"          # one number, or one simple bracket
    while (new := re.sub(rf"\b(?:a )?(half|third|quarter) of {what}", lambda m: f"( {part[m[1]]} * {m[2]} )", s)) != s or (new := re.sub(rf"({n}) % (?:of|ka) {what}", r"( \1 % * \2 )", s)) != s:
        s = new                                              # brackets: "100 divided by a third of 30" is 100 / 10
    s = re.sub(r"\b(?:a )?half of\b", "<0.5> *", s)
    s = re.sub(r"\b(?:a )?third of\b", "<1> / <3> *", s)
    s = re.sub(r"\b(?:a )?quarter of\b", "<0.25> *", s)
    s = re.sub(r"([*/]) by\b", r"\1", s)
    s = re.sub(rf"% (?:of|ka) ({n}|\()", r"% * \1", s)
    out = [float(t[1:-1]) if "." in t or "e" in t else int(t[1:-1]) if t[0] == "<" else t for t in s.split()]
    if any(isinstance(t, str) and t not in ("+", "-", "*", "/", "%", "^", "(", ")", "root") for t in out):
        raise BadSum(s)
    return out


class Sum:
    """Reads the signs from left to right: first brackets, then root and power, then times and divided, then plus and minus"""

    def __init__(self, ts):
        self.ts, self.i, self.deep = ts, 0, 0

    def next(self):
        return self.ts[self.i] if self.i < len(self.ts) else None

    def take(self, *signs):
        if self.next() in signs and isinstance(self.next(), str):
            self.i += 1
            return self.ts[self.i - 1]
        return None

    def all(self):
        v = self.plus()
        if self.next() is not None:
            raise BadSum(str(self.next()))
        return v

    def plus(self):
        self.deep += 1
        if self.deep > 50:
            raise BadSum("too many brackets")
        v = self.times()[0]
        while sign := self.take("+", "-"):
            right, percent = self.times()
            right = v * right if percent else right          # "200 + 10%" is 220, as on every pocket calculator
            v = v + right if sign == "+" else v - right
        self.deep -= 1
        return v

    def times(self):
        """(the value, is it only "10%")"""
        v, percent = self.signed()
        while sign := self.take("*", "/"):
            right, percent = self.signed()[0], False
            v = v * right if sign == "*" else v / right
        return v, percent

    def signed(self):
        n = 0
        while self.take("-"):
            n += 1
        v, percent = self.power()
        return (-v if n % 2 else v), percent

    def power(self):
        v = self.one()
        if self.take("^"):
            right = self.signed()[0]
            if abs(right) > 1000 or abs(v) > 1e15:
                raise BadSum("too big")
            v = v ** right
            if isinstance(v, complex):
                raise BadSum("no real number")
        percent = False
        while self.take("%"):
            v, percent = v / 100, True
        return v, percent

    def one(self):
        if self.take("("):
            v = self.plus()
            if not self.take(")"):
                raise BadSum("(")
            return v
        if self.take("root"):
            v = self.one()
            if v < 0:
                raise BadSum("root")
            return math.isqrt(v) if type(v) is int and v < 1e30 and math.isqrt(v) ** 2 == v else math.sqrt(v)
        v = self.next()
        if v is None or isinstance(v, str):
            raise BadSum(str(v))
        self.i += 1
        return v


def nice(v):
    """At most 10 digits, never 0.30000000000000004"""
    if isinstance(v, float) and (math.isinf(v) or math.isnan(v)):
        raise BadSum("too big")
    if v == int(v) and abs(v) < 1e15:
        return f"{int(v):,}"
    if abs(v) >= 1e15:
        return f"{v:.6g}"
    text = f"{v:,.10g}" if abs(v) >= 1e-4 else f"{v:.6g}"
    return text


def calculate(text):
    if len(text) > 300:
        raise BadSum("too long")
    ts = signs(spoken(tokens(text)))
    if len([t for t in ts if not isinstance(t, str)]) < 1 or len(ts) < 2:
        raise BadSum("no sum")
    try:
        return nice(Sum(ts).all())
    except OverflowError:
        raise BadSum("too big")
