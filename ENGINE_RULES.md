# Rules of the Execution Engine

Given by the user on 2026-12-28. **They never change without the user's yes.**

a) **The model only proposes. The engine decides.**

b) **Nothing runs before two checks:** the whole plan, then each step with its real values.

c) **Four levels:**

| Level | What | What the engine does |
|---|---|---|
| safe | Reads only (find, battery, time) | Runs |
| change | Can be undone (open, volume, move) | Runs, keeps a way back |
| risky | Delete, restart, shut down, sleep | Always asks, shows the real name. **Needs the typed word yes, after 1 second** |
| forbidden | Delete for good, system folders, programs from files, many files at once | Never, also not after yes. The user gets one simple sentence why |

**Clicking a button (`ui.click`) also always asks first** if the real name of the button holds a word such as send, pay, buy, submit, order, delete, remove, confirm or uninstall, also inside a longer name ("Send now"). The full list is in `tools.json`. (Added with the user's yes, 2026-12-28.)

**A risky step needs the typed word yes, after 1 second.** Only the full word "yes" or "haan" approves it, typed into Veronica after the question was visible for 1 second. "y" is not enough. What was typed before does not count, and keys that another program makes never count. This is for every step that asks. Other questions ("Did you mean ...?") also take "y" and "n". (Changed by the user on 2026-12-29. Before: only a mouse click.)

d) **No answer to a question in 2 minutes means no.**

e) **Delete always means Recycle Bin.**

f) **Find files everywhere. Change only the user's own files**, never system or program folders, also not through a link or "..".

g) **A step that changes something is never repeated by itself.** Save before acting.

h) **The words of the user never go into a terminal.** A terminal only with fixed text.

i) **No picture of the screen.** Buttons are found by their names (UI Automation). One exception (yes of the user, 2026-12-30): for its glass, Veronica looks at the area behind its own box, only while the box is open. This picture stays in memory for a moment. It is never saved, never sent and never used for commands.

j) **Windows first.** Mac, Linux and phones later.
