"""Words that only a Mac user says. The command model was trained with Windows words, so it does not know "restart my mac", "press cmd n" or the app Messages.
This file runs nothing. It only proposes, like the model: every step still goes through the same checks and questions.

    propose(text, apps)   "open messages" -> an answer like one of the model, only if the command is exactly one app or exactly some keys. Else None: then the model is asked
    plain(text)           the command in words that the model knows: "restart my mac" -> "restart my pc"
    keys(list)            keys of Windows -> keys of a Mac: ctrl c -> cmd c"""
import re
from check_tools import TOOLS

START = r"(?:(?:hey |ok )?veronica,? )?(?:please |can you |could you |kindly )*"
END = r"(?: please| for me| now)*"
VERB = {"open": "app.open", "launch": "app.open", "start": "app.open", "switch to": "window.switch", "go to": "window.switch", "close": "app.close", "quit": "app.close", "exit": "app.close"}
SENTENCE = {"app.open": "open", "window.switch": "switch to", "app.close": "close"}
OWN = {"settings", "the settings"}                           # the model knows these, with their pages
SOUND = {"music", "spotify"}                                 # "start music" and "close music" can mean the sound, so the model is asked
SAME = {"control": "ctrl", "command": "cmd", "\u2318": "cmd", "option": "alt", "opt": "alt", "\u2325": "alt", "escape": "esc", "return": "enter", "del": "delete", "windows": "win", "spacebar": "space", "pageup": "page up", "pagedown": "page down", "+": "plus", "-": "minus"}
HOLD = ("ctrl", "cmd", "alt", "shift", "win")
COMPUTER = r"(?:mac ?book(?: pro| air)?|mac ?mini|mac|imac)"


def _clean(text):
    return " ".join(text.split()).strip(" .!?")


def _name(text):
    return re.sub(r"[\s\u00ad]+", " ", text.replace("\u00ad", "")).strip().casefold()


def _answer(tool, args, sentence):
    return {"json": {"status": "ready", "steps": [{"id": "s1", "tool": tool, "args": args}]}, "sure": 1.0, "ask_first": False, "sentence": sentence, "problem": None}


def _keys(text):
    m = re.fullmatch(START + r"(?:press|hit)(?: the)? (.+?)" + END, text, re.I)
    if not m:
        return None
    text = re.sub(r"(?<=\S)\+(?=\S)", " ", m[1].lower())                 # "cmd+s", but "cmd +" and "cmd ++" keep the sign
    text = re.sub(r"(?<=[\u2318\u2325])(?=\S)", " ", text)
    out = []
    for x in re.sub(r"\b(?:keys?|button|arrow|bar|and)\b", " ", text).split():
        out += SAME.get(x, x).split()
    allowed = TOOLS["ui.press"]["inputs"]["keys"]["values"]
    rest = [k for k in out if k not in HOLD and k != "page"]
    if not out or set(out) - set(allowed) or len(set(out)) != len(out) or len(rest) != 1 or "page" in out and rest[0] not in ("up", "down"):
        return None                                          # several keys one after the other: the model
    return [k for k in HOLD if k in out] + ["page"] * ("page" in out) + rest


def propose(text, apps):
    """apps: the names of all installed apps, and the other names that Veronica knows for them"""
    text = _clean(text)
    k = _keys(text)
    if k:
        return _answer("ui.press", {"keys": " ".join(k)}, "press " + " + ".join(x.capitalize() for x in keys(k)))
    m = re.fullmatch(START + rf"({'|'.join(VERB)})(?: up)? (.+?)" + END, text, re.I)
    back = re.fullmatch(START + r"(.+?) (?:kholo|khol do|open karo)", text, re.I)
    if not m and not back:
        return None
    verb, name = (m[1].lower(), m[2]) if m else ("open", back[1])
    short = re.sub(r"(?i)^(?:the|my) | (?:app|application|program)$", "", name)
    sure = short != name and re.search(r"(?i) (?:app|application|program)$", name)                    # "close the music app"
    known = {_name(a) for a in apps}
    said = next((n for n in (name, short, re.sub(r"(?i)^(?:the|my) ", "", short)) if _name(n) in known), None)
    if not said or _name(said) in OWN or _name(said) in SOUND and verb != "open" and not sure and VERB[verb] != "window.switch":
        return None
    return _answer(VERB[verb], {"name": said}, f"{SENTENCE[VERB[verb]]} {said}")


def plain(text):
    # only at the start of the command: in "type restart my mac" the words belong to the user
    text = re.sub(rf"(?i)^({START}(?:restart|reboot|shut ?down|shut|turn off|switch off|power off|sleep|lock)(?: down)?(?: my| the| this)?) {COMPUTER}\b", r"\1 pc", text)
    text = re.sub(rf"(?i)^({START}put(?: my| the| this)?) {COMPUTER}(?= to sleep\b)", r"\1 pc", text)
    text = re.sub(rf"(?i)^((?:mera |mere )?){COMPUTER}(?= (?:ko )?(?:restart|band|lock|sleep|shut ?down)\b)", r"\1pc", text)
    return re.sub(r"(?i)^((?:please )?open )(?:my|the) (documents|downloads|pictures|movies|desktop)(?= ?$)", r"\1the \2 folder", text)


def sentence(text):
    """The question "Did you mean: press Ctrl + W?" with the key that is really pressed"""
    return re.sub(r"\b(press .*?)Ctrl \+ (?=[A-Z0-9](?:\b|$))", r"\1Cmd + ", text)


def keys(ks):
    """Habits of Windows. ctrl with a letter, a number, + or - is cmd on a Mac. Keys that macOS keeps for itself stay, and are refused later with a sentence"""
    ks = ["cmd" if k == "mod" else k for k in ks]
    rest = [k for k in ks if k not in HOLD]
    if set(ks) == {"alt", "f4"}:
        return ["cmd", "w"]
    if ks == ["f5"]:
        return ["cmd", "r"]
    if set(ks) == {"alt", "tab"}:
        return ["cmd", "tab"]
    if "ctrl" in ks and not {"cmd", "win", "alt"} & set(ks) and len(rest) == 1 and (len(rest[0]) == 1 or rest[0] in ("plus", "minus", "enter")):
        ks = ["cmd" if k == "ctrl" else k for k in ks]
    return ["cmd", "shift", "z"] if set(ks) == {"cmd", "y"} else ks
