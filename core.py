"""The window of Veronica without its look: commands, questions, Stop, later plans, alarms, the countdown, the file index. The looks are window.py (glass) and old_window.py.

Three rules for this file:
1. Only ONE other thread works: model, engine, later plans, one job after the other. So the window never freezes and two questions never come at once.
2. Every answer is typed into the command box: type_answer(). A step that asks needs the full word yes (or haan), and only keys count that a person has pressed after the question was visible for 1 second.
3. Every question ends: with an answer, with Stop, or after 2 minutes. All but Yes is a no.

A look is a class App(Core). It needs:
    _build(title)            makes the window, not shown yet         run(), _destroy()        the loop of the window, and its end
    after(ms, fn)            calls fn later in the thread of the window. An error in fn goes to _went_wrong()
    show(), hide(), _visible(), is_shown(), hwnd()                   _visible() shows it without taking the keyboard
    typed(), set_box(text), focus()                                  the command box. focus(): "box", "" = nothing
    _cursor()                                                        the cursor blinks in the command box, its text stays
    _to_box()                                                        the letters go into the command box, if this window is in front. Never takes the keyboard from another app
    While counts(time of the key, real) says no, the look throws the key away. Without this check it must set checks_keys = False: then nobody can say Yes to a risky step there
    _line(text, tag), _status(text, color), _note(text), _count_text(text)
    _panel(text, q), _question(q), _reply(a), _panel_end()           the card with a question. q: the question of the engine, else None
    _countdown(c), _countdown_text(text), _bell(texts), _bell_end(), _warning(sid, text, when), _warning_end(sid), _plans()"""
import ctypes, queue, sys, threading, time
from ctypes import wintypes as w
from datetime import datetime
from pathlib import Path
import home, log
from common import load, save, steady
from settings import ALL, Settings
MAC = sys.platform == "darwin"
if MAC:
    import mac as win, mac_rings as rings
else:
    import rings, win

HERE, WAIT = Path(__file__).resolve().parent, 120
GREY, INK, RED = "grey", "ink", "red"                       # kinds of text. Each look has its own colors for them
YES, FULL, NO, CANCEL = ("y", "yes", "haan"), ("yes", "haan"), ("n", "no", "nahi"), ("n", "no", "nahi", "cancel")
Y_N, TYPE_YES, FREE = "Type Y or N", "Type yes to do it, or no.", "Type your answer and press Enter, or no."
ONLY_YES, OLD, STOP_IT = "For this step, type the full word yes.", "This old window can't approve this. Please use the new one, or type no.", "Type no, or press Cancel, to stop it."
X = "Veronica keeps running in the tray, so alarms can ring. Quit it from the tray icon."
KEYS = f"Ctrl + Option + {win.hot_key()[1]}" if MAC else "Ctrl + Alt + Space"
if MAC:
    X = "Veronica keeps running, so alarms can ring. Quit it from its icon in the menu bar."
READ = 1000                                                 # ms. So long a risky question must be visible before an answer counts
QUICK = {"In the morning or in the evening?": ["In the morning", "In the evening"], "On or off?": ["On", "Off"], "Which folder?": ["Desktop", "Documents", "Downloads", "Pictures", "Music", "Videos"]}      # for these questions the answers are known
DOUBLE = ("set", "put", "get", "run", "stop", "shut")

def ing(text):
    """"open chrome" -> "Opening chrome ..." """
    verb, _, rest = text.partition(" ")
    verb = verb[:-1] if verb.endswith("e") and not verb.endswith("ee") else verb + verb[-1] * (verb in DOUBLE)
    return f"{verb.capitalize()}ing {rest} ..."


class Question:
    """A question of the engine: the engine thread waits for it, the window answers. Or of the window itself: do() is called after a Yes"""

    def __init__(self, q, wait, do=None, full=True):
        self.do, self.full = do, full                        # full: only the full word yes counts
        self.text, self.choices, self.answer, self.over, self.end = q["question"], q.get("choices"), None, threading.Event(), steady() + wait
        self.tool = q.get("tool")                            # None: a question that belongs to no step


class Core:
    checks_keys = True

    def __init__(self, folder, pretend=False, wait=WAIT, make=None, name="Veronica", started=None, only=False, tray=False):
        """make(app) -> a Runner. Only for tests. only: files only in the folder to try"""
        self.only, self.windows, self.helper, self.starts, self.db = only, None, None, None, Path(folder) / "index/files.db"      # starts: only for tests, folders instead of all drives
        self.times_file, self.broken = None, False
        log.start(folder)
        self.stopped_at, self.wanted = 0.0, None             # for the log: when Stop was pressed, and the command that comes after it: [time, letters, has it started]
        self.folder, self.pretend, self.wait, self.make, self.started = Path(folder), pretend, wait, make or self._make, started
        self.news, self.jobs, self.before = queue.Queue(), queue.Queue(), win.Before()
        self.hand, self.back, self.used, self.away = win.Hand(), [], False, None
        self.tab_on, self.tabs = False, win.TabKeys(lambda: self.news.put(("alt_tab", None)))          # is Alt + Tab ours just now?
        self.active, self.been, self.gone, self.told_at = False, False, None, -99.0          # active: the box was opened for the keyboard. been: it really had it since it came. gone: since when another app is in front. told_at: the last new line
        self.stay = False                                    # stay: the user has given a command here, so the keyboard comes back to this window: keep_cursor()
        self.pending = 1                                     # jobs of the other thread that are not finished. The first one is loading the model
        self.no_key = MAC                                    # the user has to know if macOS does not give the key of the saved data
        self.right_until = self.right_look = 0.0             # only a Mac: until when Veronica looks if the user has given the permission "Accessibility"
        self.remade = -9999.0                                # when a damaged file index was made new
        self.secret = []                                     # reminders whose words are not shown before the user opens the box
        self.idle, self.quiet = steady(), True         # quiet: the other thread works, but not for a command of the user
        self.runner, self.engine, self.busy, self.ready, self.quitting, self.gap, self.last_tick, self.times = None, None, True, False, False, 0.0, steady(), {}
        self.question, self.reply_end, self.waiting, self.plans, self.counting = None, None, None, None, None
        self.seen, self.buttons = None, False                # seen: since when the question is visible, in the clock of the keys. buttons: the question of the model wants yes or no
        self.alive, self.lines, self.status_text, self.card_text, self.title_text, self.note_text = True, [], "", "", f"{name} {log.VERSION}", ""         # lines: all that the window has told
        self.before.note()
        self.settings, self.ring_end, self.ringing = Settings(self.folder), None, []
        self.warnings = {}                                    # {id of the plan: when it comes}
        self.login = {"command": rings.start_command(self.folder)}                   # tests give another place in the registry
        self._build(self.title_text)
        self.say("Loading the model ...")
        self._on_note("Pretend mode: nothing real happens." if pretend else "Files: only in the folder to try." if only else "")
        self.tray = rings.Tray(name, lambda: self.news.put(("show", None)), lambda: self.news.put(("leave", None))) if tray else None
        threading.Thread(target=self._work, daemon=True).start()
        self._poll()

    def tell(self, text, tag=""):
        self.told_at = steady()
        self.lines.append(text)
        del self.lines[:-1000]
        self._line(text, tag)

    def say(self, text, color=GREY):
        self.status_text = text
        self._status(text, color)

    # ---- the other thread ----
    def _make(self, app):
        """These imports need about half a second, so they are not at the top"""
        from viper_nlu import CommandModel
        import try_folder
        from pretend import Pretend
        from runner import Runner
        if MAC:
            from mac_tools import Mac as Windows
        else:
            from windows_tools import Windows
        if self.pretend:
            (self.folder / "pretend").mkdir(parents=True, exist_ok=True)
            tools = Pretend(self.folder / "pretend").tools
        else:
            if self.only:
                try_folder.make(self.folder / "files")
            self.windows = Windows(self.folder / "engine", [self.folder / "files"] if self.only else None, lambda text: self.news.put(("tell", text)), before=self.before)
            self.windows.stopped = lambda: bool(self.engine and self.engine.halt.is_set())
            if not self.only:
                self.open_index()
            self.windows.bell, self.windows.count, self.windows.close_office = self.ring, self.countdown, lambda: self.settings.get("close_office")
            tools = self.windows.tools
        r = Runner(CommandModel(), self.folder / "engine", self._ask, lambda e: self.news.put(("event", e)), self.wait, tools=tools, front=self.before if self.pretend else self.windows.front)
        if self.windows:
            self.windows.later = r.engine.later
            if MAC:
                r.apps, self.windows.needs_right = self.windows.app_names, lambda: self.news.put(("right", None))
        return r

    # ---- alarms, timers, reminders. ring() is called from other threads ----
    def ring(self, kind, text):
        """The notification of Windows, the sound, and a line in the window. Never takes the keyboard"""
        title, words = (rings.TITLE[kind], text) if kind != "reminder" or self.settings.get("reminder_text") else ("Veronica", "Reminder from Veronica")
        shown = bool(self.tray) and self.tray.message(title, words)
        if MAC and self.tray and not shown:                  # no notification of macOS: the box itself comes with the words, without the keyboard
            self.news.put(("see", None))
            shown = True
        if kind in rings.LOUD or not self.ringing:           # one more reminder does not end the sound of an alarm
            shown = rings.sound(kind) and shown
        self.news.put(("ring", (kind, text)))
        if kind != "notify":
            try:
                self.news.put(("plans", self.runner.plans()))
            except Exception as e:                          # only the list in the window
                log.error("the list of plans", e)
        return shown

    def _on_see(self, _):
        self._visible()

    def _on_ring(self, data):
        kind, text = data
        if MAC and kind == "reminder" and not self.settings.get("reminder_text") and not self.active:
            self.secret.append(text)                         # the box comes by itself, and somebody else may look at the screen
            return self.tell("Reminder from Veronica. Open the box to read it.")
        self.tell(f"{rings.TITLE[kind]}: {text}")
        if kind not in rings.LOUD:
            return
        self.ringing.append(text)
        self.ring_end = max(self.ring_end or 0, steady() + 60 * self.settings.get(f"{kind}_minutes"))
        self._bell(self.ringing[-4:])
        self._visible()

    def stop_ringing(self):
        if self.ringing:
            rings.quiet()
            self._bell_end()
            self.ringing, self.ring_end = [], None

    # ---- 5 minutes before a later restart or shut down. warn() is called from another thread ----
    def warn(self, sid, text, when):
        if self.tray:
            self.tray.message("Veronica", text)
        if not self.ringing:
            rings.sound("notify")
        self.news.put(("warn", (sid, text, when)))

    def _on_warn(self, data):
        sid, text, when = data
        self._warn_end(sid)
        self.warnings[sid] = when
        self._warning(sid, text)
        self._visible()

    def _warn_end(self, sid):
        if self.warnings.pop(sid, None):
            self._warning_end(sid)

    def _skip(self, sid):
        """At once, also while a command runs or a question is open"""
        self._warn_end(sid)
        self.tell(self.engine.later.skip(sid))
        self._on_plans(self.runner.plans())

    # ---- the countdown before restart, shut down and sleep ----
    def countdown(self, text, seconds):
        """Called from the engine thread. True only if the window has shown it to its end. Cancel, Stop, Escape, or a window that does not answer: False"""
        c = {"text": text, "seconds": seconds, "end": None, "over": threading.Event(), "go": False}
        self.news.put(("countdown", c))
        last = steady() + seconds + 3
        while not c["over"].wait(0.05):
            if self.engine.halt.is_set() or steady() > last:
                self.news.put(("countdown_end", c))
                return False
        return c["go"] and not self.engine.halt.is_set()

    def _on_countdown(self, c):
        if self.engine.halt.is_set():
            return c["over"].set()
        text = c["text"].replace("{n}", str(c["seconds"]))
        self._close()
        self.card_text = text
        self._countdown(text)
        self._visible()
        self.counting, c["end"], c["shown"] = c, steady() + c["seconds"], text
        self._to_box()
        self.say(STOP_IT, RED)
        if self.tray and win.front() != self.hwnd():            # a later plan: the user may be in another app
            self.tray.message("Veronica", text)
        if not self.ringing:
            rings.sound("notify")

    def _on_countdown_end(self, c):
        if self.counting is c:
            self._close()

    def cancel_count(self):
        c = self.counting
        if c:
            self._close()
            c["over"].set()

    def _count(self, now):
        c = self.counting
        if now >= c["end"]:
            self._close()
            c["go"] = now < c["end"] + 2                    # much too late: the PC slept, or the window stood still. Then nothing happens
            return c["over"].set()
        text = c["text"].replace("{n}", str(max(1, round(c["end"] - now))))
        if text != c["shown"]:
            c["shown"] = self.card_text = text
            self._countdown_text(text)

    # ---- the file index. All this runs in the other thread ----
    def open_index(self):
        import file_index
        if self.settings.get("file_index"):
            self.helper = file_index.Helper(self.db, self.starts)
            self.helper.start()
            try:
                self.windows.index = file_index.Index(self.db, self.starts)
            except Exception as e:                          # broken or busy: the helper program makes a new one
                log.error("the file index", e)
                self.windows.index = None

    def index_note(self):
        """One short line for the window: how far is the index?"""
        import file_index
        if self.helper and self.windows.index is None:
            self.open_index()
        if self.helper and self.helper.program and self.helper.program.poll() == file_index.BROKEN and steady() - self.remade > 600:
            self.remade = steady()                          # at most every 10 minutes, if it does not help
            log.line("the file index is damaged, I make it new")
            if self.windows.index:
                self.windows.index.close()
            self.windows.index = self.helper.program = None
            try:
                file_index.delete(self.db)
            except OSError as e:
                log.error("the file index", e)
            self.open_index()
        if self.helper and self.helper.program and self.helper.program.poll() is not None and steady() - self.helper.began > 60:
            log.line("the program of the file index has ended by itself, I start it again")
            self.helper.start()                             # it has stopped by itself
        x = self.windows.index
        if not x:
            return "" if self.helper else "No file index."
        about = x.about()
        return f"{about['files']:,} files and folders known." if about["ready"] else f"Reading the names of your files: {about['building'] or 0:,} so far."

    def index_out(self, folder, out):
        import file_index
        from engine import SAY
        self.settings.set("leave_out", [x for x in self.settings.get("leave_out") if file_index.same(x) != file_index.same(folder)] + [folder] * out)
        if self.windows.index:
            self.windows.index.leave_out(folder) if out else self.windows.index.reload()
            self.helper.again()
        return {"kind": "done", "say": SAY["folder_out" if out else "folder_in"].replace("{folder}", folder)}

    def index_delete(self):
        import file_index
        from engine import SAY
        self.settings.set("file_index", False)
        if self.helper:
            self.helper.stop()
        if self.windows.index:
            self.windows.index.close()
        self.windows.index = self.helper = None
        file_index.delete(self.db)
        return {"kind": "done", "say": SAY["index_gone"]}

    def index_make(self):
        from engine import SAY
        self.settings.set("file_index", True)
        self.open_index()
        return {"kind": "done", "say": SAY["index_made"]}

    def _work(self):
        if self.settings.broken():
            self.news.put(("tell", self.settings.broken()))
        try:
            self.settings.make()
        except OSError as e:                                # then the start values count
            log.error("settings.json", e)
        try:
            self.runner = self.make(self)
            self.engine = self.runner.engine
            self.engine.stop_stays = True
            import runner
            self.do = runner.do
            if not self.pretend:
                self.engine.later.lock_old()
                self.engine.later.start_rings(self.ring, self.warn)
            self.news.put(("ready", None))
        except Exception as e:
            log.error("the start", e)
            self.news.put(("broken", None))
            return
        if self.windows:
            self.windows.get_ready()
        job = lambda: self.runner.start()                  # asks about plans that a crash has stopped
        while True:
            try:
                result = job()
            except Exception as e:                          # one bad command must not stop Veronica
                log.error("a command", e)
                result = {"kind": "error", "say": "Something went wrong, so I stopped."}
            try:
                plans = self.runner.plans()
            except Exception as e:
                log.error("the list of plans", e)
                plans = []
            if self.windows:
                self.windows.using = False                  # the command is over: the keyboard may come back
            self.news.put(("result", (result, plans)))
            if self.windows and not self.only:
                try:
                    self.news.put(("note", self.index_note()))
                except Exception as e:                      # only a line for information
                    log.error("the file index", e)
            job = self.jobs.get()

    def _ask(self, q):
        """The engine thread waits here. The engine itself ends a question after Stop or after 2 minutes, a later Yes is worth nothing"""
        question = Question(q, self.wait)
        self.news.put(("question", question))
        while not question.over.wait(0.05):
            if self.engine and self.engine.halt.is_set() or steady() > question.end + 0.2:
                self.news.put(("close", question))
                return None
        return question.answer

    def note_stop(self, why):
        """One line about "the next command after Stop did not run". The words of the user are not in it"""
        state = {"after stop": f"{steady() - self.stopped_at:.1f} s", "busy": self.busy, "quiet": self.quiet, "ready": self.ready, "waiting": bool(self.waiting), "jobs": self.jobs.qsize(), "news": self.news.qsize(), "halt": bool(self.engine and self.engine.halt.is_set()),
                 "question": bool(self.question), "reply": bool(self.reply_end), "letters in the box": len(self.typed()), "focus": self.focus(), "in front": self.before.note(), "longest pause": round(self.gap, 2), "command": self.wanted and [round(steady() - self.wanted[0], 1), *self.wanted[1:]]}
        log.line(f"{why} | " + ", ".join(f"{k}: {v}" for k, v in state.items()))
        self.wanted, self.stopped_at = None, 0.0            # one line is enough

    def submit(self, job, quiet=False):
        """Gives the other thread one job. An old Stop ends here, a new one counts from now on"""
        self.engine.begin()
        self.busy, self.quiet, self.pending = True, quiet, self.pending + 1
        if not quiet:
            self.say("Thinking ...")
        self.jobs.put(job)

    def user(self, do):
        """Something that the user wants: now, or in a moment, or not while a command is running. False = not"""
        if self.broken:
            self._on_broken()
            return False
        if not self.ready or self.busy and self.quiet and not self.question:
            if self.waiting:                                # two things can't wait: the first one would be lost
                self.say("One command is waiting already. Please press Enter again in a moment.", RED)
                return False
            self.waiting = do                               # the model is loading, or the clock looks at the later plans for some milliseconds
            if not self.ready:
                self.say("The model is still loading. Your command comes next.")
        elif self.busy:
            self.say(self.how() if self.question else "I am still working. Press Stop to end it.", RED)
            return False
        else:
            self._close()                                   # a new command ends the question of the old one
            do()
        return True

    # ---- news from the other thread, every 30 ms ----
    def _poll(self):
        try:
            self._news()
        except Exception as e:                              # a mistake here must not stop the window for good
            self._went_wrong("the window", e)
            if self.alive:
                if self.question:                           # what can't be shown is a no
                    self.answer(self.question, None)
        finally:
            if self.alive:
                self.after(30, self._poll)

    @property
    def stay(self):
        return self.hand.active.is_set()

    @stay.setter
    def stay(self, yes):
        self.hand.on(self.hwnd()) if yes else self.hand.off()

    def here(self):
        """The user has just given a command or an answer in this window: from now on the cursor stays in the command box"""
        if win.front() == self.hwnd():
            self.stay, self.back = True, []

    def keep_cursor(self, mine, now=False):
        """mine: is this window in front? now: don't wait first. After a command the keyboard comes back here, until the user goes to another app, presses Esc or closes the window.
        A step that needs another window has it for this step. Nobody else gets the keyboard back from the user: if they have clicked elsewhere, stay is False"""
        if not self.stay:
            return
        if self.windows and self.windows.using:
            if steady() - self.hand.mouse < 0.7:                          # a click into another app during the step
                self.stay = False
            self.used = True
            return
        if self.used:                                        # keys like alt + f4 came from the step, not from the user
            self.used, self.hand.keys = False, -99.0
        front = win.front()
        if mine or not front:                                # nothing in front: Windows is just changing, or the PC is locked
            self.away = None
            return
        kind, clock = win.kind(front), steady()
        self.away = self.away or clock
        if kind == "ForegroundStaging" or not now and clock - self.away < 0.08:        # a click is reported in this time
            return
        if self.hand.left() or kind in win.Before.PASS and "Tray" not in kind:       # the user has gone, or the Start menu, the search or the lock screen is open
            self.stay = False
            return
        self.back = [t for t in self.back if clock - t < 10] + [clock]
        import ui
        if len(self.back) > 8 or ui.admin(win.pid_of(front)) or win.user32.IsHungAppWindow(w.HWND(front)) or not win.to_front(self.hwnd()) and len(self.back) > 3:
            self.stay = False                                # Windows refuses, or another program wants to be in front all the time: no fight
            win.flash(self.hwnd())
        elif win.front() == self.hwnd():
            self.away = None
            self._cursor()

    def outside(self, mine, now):
        """Like the search box of a Mac: a click into another app closes the box. Not while Veronica works, asks, rings or counts, and a new answer stays at least 6 seconds"""
        if not self.is_shown():
            self.active, self.been, self.gone = False, False, None
            return
        if mine:
            self.been, self.gone = True, None
            if not self.active:
                self.active = True
                self._secrets()
                self._active()
            return
        front = win.front()
        if self.active and not self.been:                    # Windows did not give it the keyboard: it stays, with the X
            self.gone = self.gone or now
            if now - self.gone > 1:
                self.active, self.gone = False, None
                self._active()
            return
        if not self.been or not front or self.stay or self.busy and not self.quiet or self.card_text or self.ringing or self.warnings or self.waiting or win.kind(front) == "ForegroundStaging":
            self.gone = None
            return
        self.gone = self.gone or now
        if now - self.gone > 0.25 and now - self.told_at > 6:
            self.hide()

    tab_wait = 120                                           # ms
    takes_tab = False                                        # the old window leaves Alt + Tab to Windows

    def _on_alt_tab(self, _):
        """Alt + Tab while the box is in front: the box closes, and Windows switches from the app before to the next window, as if the box had never been there"""
        before = self.before.window()
        self.stay = False
        self.hide()
        if before:
            win.to_front(before)

        def go():
            import ui
            tab = [ui._vk(0x09), ui._vk(0x09, True)]
            ui._send(tab if win.user32.GetAsyncKeyState(0x12) & 0x8000 else [ui._vk(0x12), *tab, ui._vk(0x12, True)])         # Alt is still held: the list of windows opens as always
        self.after(self.tab_wait, go)                        # Windows needs a moment to see that the app before is in front, else its list begins with it

    def _tab_keys(self, on):
        if on != self.tab_on and self.takes_tab:
            self.tab_on = on
            self.tabs.on() if on else self.tabs.off()

    def _active(self):
        pass

    def _went_wrong(self, where, e):
        log.error(where, e)
        try:
            self.say("Something went wrong in the window. Please try it again.", RED)
        except Exception:                                   # the window is just going away
            pass

    def end(self):
        self.stop_ringing()
        if self.tray:
            self.tray.remove()
        self.tabs.off()
        self.alive = False
        self._destroy()

    def _news(self):
        now = steady()
        self.gap, self.last_tick = max(self.gap, now - self.last_tick), now
        mine = self.before.note()
        self.keep_cursor(mine)
        self.outside(mine, now)
        # not while Veronica works, asks or rings: then Alt + Tab is only Alt + Tab, and the box stays
        self._tab_keys(mine and self.is_shown() and not (self.card_text or self.ringing or self.warnings or self.busy and not self.quiet))
        try:
            while self.alive:
                kind, data = self.news.get_nowait()
                getattr(self, "_on_" + kind)(data)
        except queue.Empty:
            pass
        if not self.alive:
            return
        if self.card_text and not self.counting:
            if not self.is_shown():
                self.seen = None
            elif self.seen is None:                          # now it is on the screen. What was typed before is no answer
                self.seen = win.tick()
                self.set_box("")
        if self.counting:
            self._count(now)
        elif self.question:
            self._count_text(max(0, round(self.question.end - now)))
            if self.question.do and now > self.question.end:
                self.answer(self.question, None)
        elif self.reply_end:
            self._count_text(max(0, round(self.reply_end - now)))
            if now > self.reply_end and not self.busy:
                self._no_reply()
        if self.ready and not self.busy and not self.reply_end and not self.question and now - self.idle > 5:             # the clock of the later plans
            self.submit(self.runner.tick, True)
        for sid in [s for s, when in self.warnings.items() if datetime.now().astimezone() >= when]:           # now the countdown comes
            self._warn_end(sid)
        if self.no_key and rings.refused:
            self.no_key = False                              # once is enough
            self.tell(rings.NO_KEY)
        if self.ring_end and now > self.ring_end:
            self.stop_ringing()
        if MAC and now < self.right_until and now > self.right_look:
            self._look_right(now)
        if self.wanted and not self.wanted[2] and now - self.wanted[0] > 3:
            self.note_stop("the command after Stop has not started")

    # ---- only on a Mac: the permission to click, type and move windows ----
    def _on_right(self, _=None):
        """macOS has just asked the user. It can be given at any time in the next minutes"""
        self.right_until, self.right_look = steady() + 600, steady() + 1

    def _look_right(self, now):
        import mac_ui
        self.right_look = now + 2
        if mac_ui.allowed():
            self.right_until = 0.0
            return self.tell("Thank you. Now I can click, type and move windows.")
        if getattr(self, "right_asks", None) is None:        # macOS can tell a running program the old answer. So a second one is asked, in its own thread
            self.right_asks = threading.Thread(target=lambda: self.news.put(("right_there", mac_ui.allowed_for_a_new_start())), daemon=True)
            self.right_asks.start()

    def _on_right_there(self, yes):
        import mac_ui
        self.right_asks, self.right_look = None, steady() + 5
        if yes and self.right_until and not mac_ui.allowed():
            self.right_until = 0.0
            self.tell("The permission is there. Please start me once more: right-click the blue flower at the top, Quit, then open Veronica again.")

    def ask_right(self):
        """At the first start, and not in the middle of the first command. After an update macOS keeps an old permission that does not count any more: this own old entry is taken out first"""
        import mac_ui
        file, mine = self.folder / "rights.json", {"program": Path(sys.executable).stat().st_mtime_ns}
        if mac_ui.allowed() or load(file) == mine:
            return
        try:
            save(file, mine)
        except OSError as e:
            return log.error("rights.json", e)
        mac_ui.forget_old()
        self.tell('One permission is missing: to click, type and move windows for you. In the window of macOS click "Open System Settings" and switch Veronica on.')
        mac_ui.ask_allowed()
        self._on_right()

    def _on_ready(self, _):
        self.ready = True
        if self.waiting is None:
            self.say("Ready.")
        self._time("model")

    def _on_broken(self, _=None):
        self.broken, self.waiting = True, None
        self.say("Something is missing or broken, so Veronica can't work. Please quit and start it again.", RED)

    def _on_show(self, _):
        self.stop_ringing()                                 # a click on the notification or on the tray icon
        self.show()
        self._secrets()

    def _secrets(self):
        while self.secret:
            self.tell(f"{rings.TITLE['reminder']}: {self.secret.pop(0)}")

    def _on_keys(self, _):
        """Ctrl + Alt + Space: opens the box. Is it open and has the keyboard? Then the same keys close it, but never while something works, asks or rings"""
        if self.is_shown() and win.front() == self.hwnd() and not (self.card_text or self.ringing or self.warnings or self.busy and not self.quiet):
            return self.escape()
        self._on_show(None)

    def _on_leave(self, _):
        self.quit()
        if self.alive and self.question and self.question.do:
            self.show()                                     # the user has just clicked Quit in the tray: the answer is typed here

    def _on_taken(self, _):
        self.tell(f"Another program uses {KEYS}, so these keys don't open Veronica.")

    def _on_note(self, text):
        if text != self.note_text:
            self.note_text = text
            self._note(text)

    def _on_tell(self, text):
        self.tell(text)

    def _on_call(self, fn):                                 # only for tests
        fn()

    def _on_event(self, e):
        if e.get("status") == "running" and "plan" in e:
            if self.quiet:                                  # a later plan really does something now: the user must be able to stop it
                self.quiet = False
                getattr(self, "_parts", lambda: None)()
            step = next(s for s in e["plan"]["steps"] if s["id"] == e["step"])
            if step["tool"].startswith("app.") and step["args"]["name"].islower():
                step = {**step, "args": {**step["args"], "name": step["args"]["name"].capitalize()}}
            self.say(ing(self.do({**e["plan"], "steps": [step if s["id"] == e["step"] else s for s in e["plan"]["steps"]]}, step, e["results"])), INK)

    def _on_result(self, data):
        result, plans = data
        if self.wanted and self.wanted[2]:
            if self.engine.halt.is_set() and self.stopped_at < self.wanted[0]:
                self.note_stop("the command after Stop was stopped, but nobody pressed Stop again")
            elif isinstance(result, dict) and result["kind"] == "error":
                self.note_stop("the command after Stop ended with an error")
            self.wanted = None
        self.pending = max(0, self.pending - 1)
        self.busy, self.idle = self.pending > 0, steady()    # only the last job ends it: the clock of the later plans can finish while a command already waits
        own = bool(self.question and self.question.do)       # a question of the window itself, for example "Quit now?": it stays
        if not own:
            self._close()
        self._on_plans(plans)
        if self.quitting:
            return self.end()
        for a in result if isinstance(result, list) else [result]:
            if a["kind"] == "question":
                self._reply_panel(a)
            else:
                for line in a.get("lines") or [a["say"]]:
                    self.tell(line)
        if self.busy:
            return
        if not self.reply_end and not (own and self.question) and (not self.quiet or result):
            self.say("Ready.")
        if self.waiting:
            do, self.waiting = self.waiting, None
            self.user(do)

    # ---- questions ----
    def _close(self):
        """The card with the question goes"""
        self.question = self.reply_end = self.counting = self.seen = None
        if self.card_text:
            self.card_text = ""
            self._panel_end()

    def _on_question(self, q):
        """From the engine: yes or no, or a list of files"""
        if q.over.is_set() or self.engine.halt.is_set():
            return
        self._close()
        self.question, self.card_text = q, q.text
        self._question(q)
        self._visible()
        self.say("I need your answer.", INK)
        self._to_box()
        if self.windows:
            self.windows.using = False                      # the step waits for the answer. After a Yes it takes its window again
        self.keep_cursor(self.before.note(), True)
        if self.tray and win.front() != self.hwnd():            # the user is in another app, for example a later plan asks. Veronica never takes the keyboard: Ctrl + Alt + Space gives it
            self.tray.message("Veronica", "I need your answer.")                     # without the names of files: Windows keeps old notifications
            rings.sound("notify") if not self.ringing else None

    def _own(self, text, do, full=True):
        """A question of the window itself. do(): after a Yes"""
        self._close()
        q = self.question = Question({"question": text}, self.wait, do, full)
        self.card_text = text
        self._question(q)
        self._visible()
        self._to_box()
        self.say("I need your answer.", INK)

    def answer(self, q, value):
        if q is self.question and not q.over.is_set():
            self._close()
            q.answer = value
            q.over.set()
            self.say("Working ..." if self.busy else "Ready.")
            if q.do and value is True:
                q.do()

    def _on_close(self, q):
        """The engine does not wait any more"""
        if q is self.question:
            self._close()

    def _reply_panel(self, a):
        """From the model or the translator: yes or no, or a free answer"""
        self._close()
        self.buttons = bool(a.get("buttons"))
        self.card_text, self.reply_end = a["question"], steady() + self.wait
        self._reply(a)
        self._visible()
        self.say("I need your answer.", INK)
        self._to_box()

    def strict(self):
        """Is a yes or no wanted now? Then only pressed letters count, no pasted text"""
        return bool(self.card_text) and not self.counting and (self.question is not None or self.buttons)

    def full(self):
        return bool(self.question and (self.question.full or self.question.choices))

    def counts(self, when, real):
        """May a key be part of an answer? when: the time of its message. real: a person has pressed it. The look throws away all others while a question is open"""
        if not self.card_text or self.counting:
            return True
        return real and self.seen is not None and win.later(when, self.seen) >= (READ if self.full() else 0)

    def how(self):
        """How to answer the question that is open now"""
        if self.counting:
            return STOP_IT
        if self.question:
            return f"Type a number from 1 to {len(self.question.choices)}, or no." if self.question.choices else TYPE_YES if self.question.full else Y_N
        return Y_N if self.buttons else FREE

    def type_answer(self, text):
        """Enter while a question is open. The only way to a Yes"""
        self.set_box("")
        word, q = text.lower().strip(" .!"), self.question
        if not word or not self.counts(win.tick(), True):   # too early: thrown away
            return
        if q and q.choices:
            if word in NO:
                return self.answer(q, None)
            if word.isascii() and word.isdigit() and 1 <= int(word) <= len(q.choices):
                return self.answer(q, int(word) - 1)
        elif word in NO:
            return self.answer(q, False) if q else self.reply("no") if self.buttons else self._no_reply(True)
        elif q:
            if q.full and word in FULL and not self.checks_keys:
                return self.say(OLD, RED)
            if word in (FULL if q.full else YES):
                return self.answer(q, True)
            if q.full and word in YES:
                return self.say(ONLY_YES, RED)
        elif not self.buttons:
            return self.reply(text)
        elif word in YES:
            return self.reply("yes")
        self.say(self.how(), RED)

    def reply(self, text):
        if text.strip() and self.reply_end and not self.busy:
            self._close()
            self.tell(f"> {text}", "command")
            self.submit(lambda: self.runner.reply(text))

    def _no_reply(self, said=False):
        """said: the user has said no. Else there was no answer"""
        self._close()
        self.submit(lambda: self.runner.give_up(said))

    # ---- what the user does ----
    def enter(self):
        text = self.typed().strip()
        if text:
            self.here()
        if self.counting:
            if text.lower().strip(" .!") in CANCEL:
                self.set_box("")
                return self.cancel_count()
            return self.say(STOP_IT, RED)
        if self.card_text:
            return self.type_answer(text)
        if not text:
            return
        if steady() - self.stopped_at < 60:         # the first command after Stop is watched
            self.wanted, self.stopped_at = [steady(), len(text), False], self.stopped_at if self.busy else 0.0
        if self.user(lambda: self.command(text)):
            self.set_box("")
        elif self.wanted:
            self.note_stop("Enter after Stop, but Veronica was still working")

    def command(self, text):
        self.tell(f"> {text}", "command")
        if self.wanted:
            self.wanted[2] = True
        self.submit(lambda: self.runner.command(text))

    def stop(self):
        """Ends the question as a no, and starts no new step"""
        self.waiting = None
        if self.question and self.question.do:
            self.answer(self.question, False)
        if self.busy and self.ready:
            self.engine.stop()
            self.stopped_at = steady()
            self._close()
            self.say("Stopping ...", INK)
        elif self.reply_end:
            self._no_reply()

    def undo(self):
        self.here()

        def do():
            self.tell("> Undo", "command")
            self.submit(self.runner.undo)
        self.user(do)

    def forget(self):
        self.user(lambda: self.submit(self.runner.forget_history))

    def enter_outside(self):
        """Enter runs the command also if the box has lost the focus"""
        if not self.card_text and self.typed().strip():
            if steady() - self.stopped_at < 60:
                self.note_stop("Enter after Stop, but the box had no focus. I run it now")
            self.enter()

    def escape(self):
        self.stay = False
        if self.counting:
            self.cancel_count()
        elif self.question:
            self.answer(self.question, None if self.question.choices else False)
        elif self.reply_end:
            self._no_reply(True)
        else:
            self.hide()

    def first_x(self):
        """The first click on the X of this user: says once that Veronica goes on. True: it was said just now"""
        file = self.folder / "window.json"
        if file.exists():
            return False
        try:
            save(file, {"x_told": True})
        except OSError as e:                                # a full disk: then it says it again the next time
            log.error("window.json", e)
        self.tell(X)
        return True

    def _on_plans(self, plans):
        if plans != self.plans:
            self.plans = plans
            self._plans()

    def ask_index(self):
        """The button that deletes the file index"""
        self._own("Delete the file index? Then I can't find files until you make it again. Your files stay.", lambda: self.user(lambda: self.submit(self.index_delete)))

    def _with_plan(self, fn, sid):
        self.user(lambda: self.submit(lambda: fn(sid)))

    # ---- settings ----
    def other_settings(self, also=()):
        """[(name, value, explanation)] of the settings without a button"""
        values = self.settings.all()
        shown = lambda v: ("on" if v else "off") if isinstance(v, bool) else f"{len(v)} folder{'s' * (len(v) != 1)}" if isinstance(v, list) else str(v)
        return [(name, shown(values[name]), about) for name, (_, about, _) in ALL.items() if name not in ("close_office", "reminder_text", *also)]

    def set_setting(self, name, value):
        """-> (its value now, a sentence if it did not work)"""
        try:
            self.settings.set(name, value)
            return value, ""
        except OSError as e:
            log.error("settings.json", e)
            return self.settings.get(name), "I can't save this setting."

    def sign_in(self, on=None):
        """The start at sign-in. on None: only look. -> (is it on, a sentence if something is wrong)"""
        note = ""
        if on is not None:
            try:
                rings.sign_in(on, **{k: v for k, v in self.login.items() if k != "approved"})
            except OSError as e:
                log.error("the start at sign-in", e)
                note = f"{'macOS' if MAC else 'Windows'} did not let me change this."
        state = rings.signs_in(**self.login)
        if state == "off in Windows" and on is not False:
            note = "Windows has switched this off: Task Manager, Startup apps, Veronica. Please switch it on there."
        if state == "off in macOS" and on is not False:
            note = "macOS has switched this off: System Settings, General, Login Items. Please switch Veronica on there."
        return state is True, note

    def start_by_itself(self):
        """Once for each user: Veronica starts hidden at sign-in, so that the keys always open the box. Is it switched off in Settings later, then it stays off"""
        file = self.folder / "sign_in.json"
        if MAC and rings.not_installed():
            return self.tell("Please move Veronica to the folder Applications first: quit it, drag it there, and open it from there. Until then it does not start when you sign in, and alarms ring only while it is open.")
        if MAC:
            try:
                if rings.repair(**{k: v for k, v in self.login.items() if k != "approved"}):
                    self.tell("Veronica has a new place, so I repaired the start when you sign in.")
            except OSError as e:
                log.error("the start at sign-in", e)
        if file.exists():
            return
        try:
            self.folder.mkdir(parents=True, exist_ok=True)   # at the very first start the other thread makes it at the same moment, sometimes later than this
            save(file, {"set": True})
        except OSError as e:
            return log.error("sign_in.json", e)
        if self.sign_in()[0]:
            return
        on, note = self.sign_in(True)
        self.tell(note or "Veronica now starts when you sign in. You can switch it off: the gear, Settings.")

    # ---- quit ----
    def _leave_question(self, plans):
        names = "\n".join(f"{p['when']}: {p['what']}" for p in plans[:5]) + (f"\nand {len(plans) - 5} more" if len(plans) > 5 else "")
        self.leave_text = f"If I quit, this can't run until you start Veronica again:\n\n{names}\n\nQuit now?"
        self._own(self.leave_text, lambda: self.quit(True), False)

    def quit(self, sure=False):
        """Later plans don't run any more until the next start, so the window says that first. A step that is running still finishes. An open question gets a No"""
        if self.counting or self.question and not self.question.do:
            self.stop()
        waiting = [p for p in self.plans or [] if not p["missed"]]
        if waiting and not sure and not self.quitting:
            return self._leave_question(waiting)
        if not self.busy or not self.ready or self.quitting:
            return self.end()
        self.quitting = True
        self.stop()

    def _time(self, what):
        if self.started:
            self.times[what] = round((time.time() - self.started) * 1000)
            if len(self.times) == 2 and self.times_file:
                with open(self.times_file, "a") as f:
                    f.write(f"{self.times['window']} {self.times['model']} {round(self.gap * 1000)}\n")


def program_start():
    """When Windows has started this program, in seconds"""
    if MAC:
        return time.time()
    t = [ctypes.c_uint64() for _ in range(4)]
    win.kernel32.GetProcessTimes.argtypes = [w.HANDLE] + [ctypes.c_void_p] * 4
    win.kernel32.GetProcessTimes(win.kernel32.GetCurrentProcess(), *(ctypes.byref(x) for x in t))
    return t[0].value / 1e7 - 11644473600


def first_start(given=None):
    """The first start under the new name. Is there data of the old name? Then it is moved. Returns the text for the user, "" = nothing to do, None = don't start"""
    old = Path(given) if given else home.OLD_DATA
    if not home.can_move(old):
        return ""
    ask = lambda text: win.box(text, True)
    while any(win.is_running(home.event_name(old.resolve(), name)) for name in ("Veronica", home.OLD_NAME)):
        if not ask("The old version is still running. Please quit it first: right-click its icon next to the Windows clock, then Quit.\n\nThen click OK, and I move your data to the new place."):
            return None
    while True:
        try:
            return home.moved_text(home.move_old(old))
        except OSError:
            if not ask("I could not move your data to the new place. Nothing is lost, it is still in the old folder. Maybe another program uses it.\n\nClick OK to try it again."):
                return None


def start(Look):
    a = sys.argv
    option = lambda name, other: a[a.index(name) + 1] if name in a else other
    folder = Path(option("--folder", home.DATA)).resolve()
    moved = first_start(option("--move-from", None)) if home.FROZEN and "--folder" not in a else ""
    if moved is None:
        return
    log.start(folder)
    log.catch_all()
    event = win.only_one(home.event_name(folder), folder)
    if not event:
        return
    app = Look(folder, "--pretend" in a, float(option("--wait", WAIT)), started=program_start() if "--times" in a else None, only="--try" in a, tray=True)
    app.times_file = option("--times", None)
    if home.FROZEN:
        win.name_program("VeronicaIsRunning")               # the installer and the uninstaller look for it
    app.hide() if "--hidden" in a and not moved else app.show()
    if moved:
        app.tell(moved)
    if home.FROZEN and "--folder" not in a:
        app.start_by_itself()
        if MAC and not rings.not_installed():
            app.ask_right()
    app.draw()
    app._time("window")
    listen = lambda: win.listen(event, lambda: app.news.put(("show", None)), lambda: app.news.put(("taken", None)), lambda: app.news.put(("keys", None)))
    listen() if MAC else threading.Thread(target=listen, daemon=True).start()          # macOS tells it to the main thread
    app.run()


def main(Look):
    """The program. Look: the class of the window"""
    try:
        start(Look)
    except Exception as e:                                  # there is no window that could say it
        log.error("the start", e)
        win.box("Something is missing or broken, so Veronica can't start. Please start it again.")
