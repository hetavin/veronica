"""All settings of Veronica in one file: data/settings.json. Each one has its value and a short explanation there. The button Settings shows them.
A value that is missing, broken or outside of its limits counts as the start value. Rules of ENGINE_RULES.md are no settings: they are not in this file."""
from pathlib import Path
import log
from common import load, save

ABOUT = "The settings of Veronica. Change only the word or number after \"value\". A value that is not possible counts as the start value. \"Start Veronica when I sign in\" is not here: Windows keeps it."
# name: (the start value, the explanation, the limits of a number or the possible words)
ALL = {
    "close_office": (True, "Close the Office activation window: only \"Microsoft Office Activation Wizard\", only its button \"Close\".", None),
    "glass_strength": ("clear", "How much the glass of the window shows of what is behind it.", ("clear", "normal", "frosted")),
    "reminder_text": (True, "Show the text of a reminder in the notification. false: it only says \"Reminder from Veronica\".", None),
    "file_index": (True, "Keep a list with the names of your files, so Veronica can find them. The button Files makes or deletes it.", None),
    "leave_out": ([], "Folders that are not in this list. The button Files changes them.", None),
    "alarm_minutes": (5, "So many minutes an alarm rings, if nobody stops it.", (1, 60)),
    "timer_minutes": (1, "So many minutes a timer rings, if nobody stops it.", (1, 60)),
    "late_minutes": (15, "If the PC was off or asleep: up to so many minutes late a plan still runs by itself. Later Veronica asks.", (1, 60)),
    "keep_days": (30, "After so many days the files of finished commands are deleted. Then Undo is not possible for them.", (1, 3650)),
    "ask_opposite": (False, "Ask if your words sound like the opposite of the plan (on and off). It finds only a third of these mistakes.", None),
    "ask_dont": (False, "Ask if you said \"don't\" and the plan does it anyway.", None),
}


def good(name, value):
    start, _, limits = ALL[name]
    if type(value) is not type(start):
        return False
    if isinstance(value, str):
        return value in limits
    return all(isinstance(x, str) for x in value) if isinstance(value, list) else not limits or limits[0] <= value <= limits[1]


class Settings:
    def __init__(self, folder):
        self.file = Path(folder) / "settings.json"

    def all(self):
        data, out = load(self.file), {}
        if data is None and self.file.exists():
            log.line("settings.json can't be read, the start values count")
        for name, (start, _, _) in ALL.items():
            x = (data or {}).get(name)
            value = x.get("value") if isinstance(x, dict) else None
            if x is not None and not good(name, value):
                log.line(f"settings.json: the value of {name} is not possible, the start value counts")
            out[name] = value if good(name, value) else list(start) if isinstance(start, list) else start
        return out

    def get(self, name):
        return self.all()[name]

    def _keep(self):
        """The user has edited the file and it can't be read any more: it stays as a copy, and nobody writes over it"""
        if self.file.exists() and load(self.file) is None:
            copy, n = None, 1
            while copy is None or copy.exists():
                copy, n = self.file.with_name(f"settings_not_readable{'' if n == 1 else f'_{n}'}.json"), n + 1
            self.file.replace(copy)
            log.line("settings.json can't be read. It is kept as a copy")
            return copy.name

    def broken(self):
        """The sentence for the user if the file can't be read, or None"""
        return "Your file settings.json has a mistake, so the start values count now. Please correct it, or change a setting here: then the old file stays as settings_not_readable.json." if self.file.exists() and load(self.file) is None else None

    def set(self, name, value):
        if not good(name, value):
            raise ValueError(name)
        self._keep()
        self._write({**self.all(), name: value})

    def make(self):
        """The file with all start values, if there is none"""
        if not self.file.exists():
            self._write(self.all())

    def _write(self, values):
        self.file.parent.mkdir(parents=True, exist_ok=True)
        save(self.file, {"about": ABOUT, **{name: {"value": values[name], "about": about + (f" One of: {', '.join(limits)}." if isinstance(start, str) else f" From {limits[0]} to {limits[1]}." if limits else ""), "start value": start} for name, (start, about, limits) in ALL.items()}})
