"""The old window (tkinter), only in the source code: window.py --old-window. All that is not look is in core.py.
It can't see who has pressed a key, so nobody can say yes to a risky step here: checks_keys"""
import tkinter as tk
from pathlib import Path
from tkinter import ttk
import home, log, win
from core import QUICK, Core

FONT, SMALL, BACK, PAPER, INK, GREY, GREEN, RED = ("Segoe UI", 11), ("Segoe UI", 9), "#f3f3f5", "#ffffff", "#1b1b1f", "#6b6b73", "#1f7a3d", "#a32a2a"
COLORS = {"ink": INK, "grey": GREY, "red": RED}


class App(Core):
    checks_keys = False

    # ---- the look ----
    def _build(self, title):
        self.panel = self.files_window = self.settings_window = self.bell_row = None
        self.warn_rows, self.plan_buttons = {}, []
        r = self.root = tk.Tk()
        r.iconbitmap(default=str(home.HERE / "veronica.ico"))
        r.title(title)
        r.report_callback_exception = lambda kind, e, _: self._went_wrong("a button", e)           # Tk would only print it
        r.configure(bg=BACK, padx=14, pady=12)
        r.geometry(f"560x600+{(r.winfo_screenwidth() - 560) // 2}+{r.winfo_screenheight() // 6}")
        r.minsize(420, 440)
        r.attributes("-topmost", True)                      # the report and the questions stay visible when an app opens
        r.protocol("WM_DELETE_WINDOW", self.hide)
        r.bind("<Escape>", lambda e: self.escape())
        r.bind("<Return>", lambda e: e.widget is self.box or self.enter_outside())
        top = tk.Frame(r, bg=BACK)
        top.pack(fill="x")
        self.box = tk.Entry(top, font=("Segoe UI", 14), relief="solid", bd=1, bg=PAPER, fg=INK)
        self.box.pack(side="left", fill="x", expand=True, ipady=5)
        self.box.bind("<Return>", lambda e: self.enter())
        self.status = tk.Label(r, font=FONT, bg=BACK, fg=GREY, anchor="w", justify="left", wraplength=520)
        self.status.pack(fill="x", pady=(6, 4))
        self.bell = tk.Frame(r, bg=BACK)                    # here an alarm rings
        self.bell.pack(fill="x")
        self.place = tk.Frame(r, bg=BACK)                   # here the questions come
        self.place.pack(fill="x")
        bottom = tk.Frame(r, bg=BACK)
        bottom.pack(side="bottom", fill="x", pady=(8, 0))
        for text, do in (("Quit", self.quit), ("Settings", self.show_settings), ("Forget my history", self.forget), *([("Files", self.files)] if not self.pretend and not self.only else [])):
            ttk.Button(bottom, text=text, command=do, takefocus=0).pack(side="right", padx=(6, 0))
        self.note = tk.Label(bottom, font=SMALL, bg=BACK, fg=GREY)
        self.note.pack(side="left")
        self.later = tk.Frame(r, bg=BACK)
        self.later.pack(side="bottom", fill="x")
        row = tk.Frame(r, bg=BACK)
        row.pack(side="bottom", fill="x", pady=(8, 0))
        self.stop_button, self.undo_button = (ttk.Button(row, text=t, command=c, takefocus=0) for t, c in (("Stop", None), ("Undo", self.undo)))
        self.stop_button.bind("<ButtonPress-1>", lambda e: self.stop())              # at once, not when the mouse button goes up: a slipping mouse must not miss it
        self.stop_button.pack(side="left")
        self.undo_button.pack(side="left", padx=6)
        self.report = tk.Text(r, font=FONT, bg=PAPER, fg=INK, relief="flat", wrap="word", padx=10, pady=8, height=5, state="disabled", takefocus=0)
        self.report.tag_configure("command", foreground=GREY, spacing1=8)
        self.report.pack(fill="both", expand=True)
        self.box.focus_set()

    def run(self):
        self.root.mainloop()

    def _destroy(self):
        self.root.destroy()

    def draw(self):
        self.root.update()

    def after(self, ms, fn):
        self.root.after(ms, fn)

    def typed(self):
        return self.box.get()

    def set_box(self, text):
        self.box.delete(0, "end")
        self.box.insert(0, text)

    def focus(self):
        try:
            x = self.root.focus_get()
        except KeyError:
            return "other"
        return "box" if x is self.box else ""

    def _cursor(self):
        self.box.focus_force()

    def _to_box(self):
        self.set_box("")
        self.box.focus_set()

    def _line(self, text, tag):
        self.report.configure(state="normal")
        self.report.insert("end", text + "\n", tag)
        if int(self.report.index("end-1c").split(".")[0]) > 1000:
            self.report.delete("1.0", "200.0")
        self.report.configure(state="disabled")
        self.report.see("end")

    def _status(self, text, color):
        self.status.configure(text=text, fg=COLORS[color])

    def _note(self, text):
        self.note.configure(text=text)

    # ---- alarms and warnings ----
    def _bar(self, text, color, button, do):
        row = tk.Frame(self.bell, bg=PAPER, highlightthickness=2, highlightbackground=color, padx=12, pady=8)
        row.pack(fill="x", pady=(0, 8))
        tk.Label(row, text=text, font=("Segoe UI", 12, "bold"), bg=PAPER, fg=INK, anchor="w", justify="left", wraplength=330).pack(side="left")
        b = ttk.Button(row, text=button, takefocus=0, command=do)
        b.pack(side="right")
        return row, b

    def _bell(self, texts):
        if self.bell_row:
            self.bell_row.destroy()
        self.bell_row, self.quiet_button = self._bar("\n".join(texts), GREEN, "Stop ringing", self.stop_ringing)

    def _bell_end(self):
        self.bell_row.destroy()
        self.bell_row = None

    def _warning(self, sid, text):
        self.warn_rows[sid], self.warn_button = self._bar(text, RED, "Cancel", lambda: self._skip(sid))

    def _warning_end(self, sid):
        self.warn_rows.pop(sid).destroy()

    # ---- questions ----
    def _panel(self, text):
        p = self.panel = tk.Frame(self.place, bg=PAPER, highlightthickness=2, highlightbackground="#d08a00", padx=12, pady=10)
        p.pack(fill="x", pady=(0, 8))
        self.title = tk.Label(p, text=text, font=("Segoe UI", 12, "bold"), bg=PAPER, fg=INK, wraplength=480, justify="left", anchor="w")
        self.title.pack(fill="x")
        self.row = tk.Frame(p, bg=PAPER)
        self.row.pack(fill="x", pady=(8, 4))
        self.count = tk.Label(p, font=SMALL, bg=PAPER, fg=GREY, anchor="w")
        self.count.pack(fill="x")

    def _panel_end(self):
        if self.panel:
            self.panel.destroy()
        self.panel = None

    def _count_text(self, seconds):
        self.count.configure(text=f"No answer in {seconds} seconds means no.")

    def _hint(self):
        tk.Label(self.row, text=self.how(), font=FONT, bg=PAPER, fg=INK).pack(side="left")

    def _question(self, q):
        self._panel(q.text)
        self._hint()
        if q.choices:
            files = tk.Listbox(self.panel, font=FONT, height=min(9, len(q.choices)), activestyle="none", exportselection=False, takefocus=0)
            files.insert("end", *(f"{i}   {x}" for i, x in enumerate(q.choices, 1)))
            files.pack(fill="x", before=self.count)
            files.bind("<Double-Button-1>", lambda e: files.curselection() and self.answer(q, files.curselection()[0]))

    def _reply(self, a):
        self._panel(a["question"])
        if self.buttons:
            return self._hint()
        for i, t in enumerate(QUICK.get(a["question"], [])):
            ttk.Button(self.row, text=t, takefocus=0, command=lambda t=t: self.reply(t.lower() if t.startswith("In ") else t)).grid(row=i // 3, column=i % 3, padx=(0, 6), pady=(0, 4), sticky="ew")

    def _countdown(self, text):
        self._panel(text)
        self.cancel_button = ttk.Button(self.row, text="Cancel", takefocus=0)
        self.cancel_button.bind("<ButtonPress-1>", lambda e: self.cancel_count())
        self.cancel_button.pack(side="left")

    def _countdown_text(self, text):
        self.title.configure(text=text)

    def _plans(self):
        for x in self.later.winfo_children():
            x.destroy()
        self.plan_buttons, plans = [], self.plans
        if plans:
            tk.Label(self.later, text="Later", font=("Segoe UI", 10, "bold"), bg=BACK, fg=INK, anchor="w").pack(fill="x", pady=(8, 0))
        for p in plans[:6]:
            row, now = tk.Frame(self.later, bg=BACK), None
            row.pack(fill="x", pady=1)
            cancel = ttk.Button(row, text="Cancel", takefocus=0, command=lambda i=p["id"]: self._with_plan(self.runner.cancel, i))
            cancel.pack(side="right")
            if p["missed"]:
                now = ttk.Button(row, text="Run it now", takefocus=0, command=lambda i=p["id"]: self._with_plan(self.runner.run_now, i))
                now.pack(side="right", padx=4)
            self.plan_buttons.append((cancel, now))
            tk.Label(row, text=("Missed: " if p["missed"] else "") + f"{p['when']}: {p['what']}", font=SMALL, bg=BACK, fg=RED if p["missed"] else INK, anchor="w", justify="left", wraplength=330).pack(side="left", fill="x")
        if len(plans) > 6:
            tk.Label(self.later, text=f"and {len(plans) - 6} more", font=SMALL, bg=BACK, fg=GREY, anchor="w").pack(fill="x")

    # ---- the button Files ----
    def files(self):
        """Which folders to leave out, and the index itself"""
        if not self.ready:
            return self._on_broken() if self.broken else self.say("The model is still loading.")
        if self.files_window:
            self.files_window.destroy()
        from tkinter import filedialog
        f = self.files_window = tk.Toplevel(self.root, bg=BACK, padx=14, pady=12)
        f.title("Veronica: files")
        f.attributes("-topmost", True)
        f.protocol("WM_DELETE_WINDOW", self._files_end)
        tk.Label(f, text="Veronica keeps a list with the names of your files, only on this PC.\nIt never reads what is in a file. System, program and hidden folders are not in it.", font=SMALL, bg=BACK, fg=GREY, justify="left").pack(anchor="w")
        tk.Label(f, text="Also leave out these folders:", font=FONT, bg=BACK, fg=INK).pack(anchor="w", pady=(8, 2))
        box = tk.Listbox(f, font=SMALL, height=6, width=70, activestyle="none", takefocus=0)
        box.insert("end", *self.settings.get("leave_out"))
        box.pack(fill="x")
        row = tk.Frame(f, bg=BACK)
        row.pack(fill="x", pady=8)

        def change(folder, out):
            if folder and self.user(lambda: self.submit(lambda: self.index_out(folder, out))):
                self._files_end()

        def add():
            folder = filedialog.askdirectory(parent=f, mustexist=True)
            change(folder and str(Path(folder)), True)
        ttk.Button(row, text="Add a folder", command=add, takefocus=0).pack(side="left")
        ttk.Button(row, text="Take it off the list", takefocus=0, command=lambda: box.curselection() and change(box.get(box.curselection()[0]), False)).pack(side="left", padx=6)
        if not self.settings.get("file_index"):
            ttk.Button(row, text="Make the file index", takefocus=0, command=lambda: self.user(lambda: self.submit(self.index_make)) and self._files_end()).pack(side="right")
            return
        self.index_button = ttk.Button(row, text="Delete the file index", takefocus=0, command=lambda: (self._files_end(), self.ask_index()))
        self.index_button.pack(side="right")

    def _files_end(self):
        if self.files_window:
            self.files_window.destroy()
        self.files_window = None

    # ---- show and hide ----
    def hwnd(self):
        return int(self.root.wm_frame(), 16)

    def show(self):
        """Ctrl + Alt + Space. The app in front was noted before"""
        self.root.deiconify()
        self.root.lift()
        self.root.update_idletasks()
        win.to_front(self.hwnd())
        self.root.focus_force()
        self.box.focus_set()
        self.box.select_range(0, "end")

    def hide(self):
        """Only out of sight. Later plans still run"""
        self.root.withdraw()

    def is_shown(self):
        return self.root.state() == "normal"

    def _visible(self):
        """A question of a later plan or an alarm comes while the window is hidden: show it. deiconify() would take the keyboard for a moment, state() does not"""
        if self.root.state() != "normal":
            self.root.state("normal")
            self.root.update_idletasks()

    # ---- settings ----
    def show_settings(self):
        if self.settings_window:
            self.settings_window.destroy()
        f = self.settings_window = tk.Toplevel(self.root, bg=BACK, padx=14, pady=12)
        f.title("Veronica: settings")
        f.attributes("-topmost", True)
        f.protocol("WM_DELETE_WINDOW", self._settings_end)
        on, note = self.sign_in()

        def button(text, value, change, about):
            var = tk.BooleanVar(f, value)

            def do():
                now, say = change(var.get())
                var.set(now)
                self.settings_note.configure(text=say)
            b = tk.Checkbutton(f, text=text, variable=var, command=do, font=FONT, bg=BACK, activebackground=BACK, takefocus=0, anchor="w")
            b.pack(fill="x")
            b.on = var.get
            tk.Label(f, text=about, font=SMALL, bg=BACK, fg=GREY, anchor="w").pack(fill="x", padx=(24, 0), pady=(0, 8))
            return b
        self.sign_button = button("Start Veronica when I sign in", on, self.sign_in, "Only the tray icon comes. Alarms and reminders ring only while Veronica runs.")
        self.office_button = button("Close the Office activation window", self.settings.get("close_office"), lambda x: self.set_setting("close_office", x), 'Only "Microsoft Office Activation Wizard", only its button "Close".')
        self.text_button = button("Show reminder text in notifications", self.settings.get("reminder_text"), lambda x: self.set_setting("reminder_text", x), 'Off: the notification only says "Reminder from Veronica".')
        self.settings_note = tk.Label(f, text=note, font=SMALL, bg=BACK, fg=RED, anchor="w", wraplength=420, justify="left")
        self.settings_note.pack(fill="x")
        tk.Label(f, text="The other settings", font=("Segoe UI", 11, "bold"), bg=BACK, fg=INK, anchor="w").pack(fill="x", pady=(4, 2))
        tk.Label(f, text="\n".join(f"{name}: {value}.  {about}" for name, value, about in self.other_settings()), font=SMALL, bg=BACK, fg=INK, anchor="w", justify="left", wraplength=520).pack(fill="x", padx=(24, 0))
        tk.Label(f, text=f"They are in this file, each with an explanation:\n{self.settings.file}\nFixed: no answer in {self.wait:.0f} seconds means no. Restart, shut down and sleep have a countdown.\nVeronica {log.VERSION}", font=SMALL, bg=BACK, fg=GREY, anchor="w", justify="left", wraplength=540).pack(fill="x", pady=(8, 0))

    def _settings_end(self):
        self.settings_window.destroy()
        self.settings_window = None
