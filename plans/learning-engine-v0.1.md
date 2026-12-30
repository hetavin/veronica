# Learning engine, version 0.1 (tiny)

25 December 2026. An engine that learns how to do tasks on a computer. It works with any NLU model and has no list of allowed tasks.

## How it works

1. **NLU answer -> goal.** `nlu.py` reads your command-JSON model, intent + entities (Rasa), intent + slots, tool calls, or plain text. A goal is only: words for the task, and values.
2. **Look.** The engine reads the names of the buttons and boxes in the front window. It takes no picture.
3. **Choose.** A small network (140,384 numbers, 0.6 MB) scores every possible action: click, type, press a key, use a direct call, finish, or "ask".
4. **Not sure? It asks you to show it once.** You type the steps, it does them and learns them.
5. **Learn.** It trains at once, on your computer. A new lesson is kept only if ALL old lessons are still right. If not, the network goes back.
6. **Repair.** If a button gets a new name after an update, it takes the most similar harmless button. It learns this only if the known result appears.

Only the user, or a result it can check, can teach it. Silence is never a lesson.

## Fixed, never learned

- Delete, send, pay, restart and similar words always ask you first, also after 100 times yes.
- Delete means Recycle Bin or Trash. Only your own files, no hidden or system folders. It starts no programs from files.
- Parts of a plan it can't do yet ("at 8 pm", "if that fails") are refused. They are not done now instead.
- The values you give are not saved, only their names. But a lesson keeps up to 12 names that were on the screen at the end, for example a window title. Everything stays on your computer.

## Start

Windows (not tested yet, see below):

    pip install numpy send2trash uiautomation pycaw
    python tests.py
    python run.py --pretend      practise first: nothing real happens
    python run.py                the real computer

Linux (X11): `apt install xdotool wmctrl python3-gi gir1.2-atspi-2.0`, `pip install numpy send2trash`, then the same.

Example, with an answer in your model's format:

    > {"tool":"ui.type","args":{"text":"hello"}}
    I don't know how to do: ui.type ...
      step: type {text}
      step:
    > {"tool":"ui.type","args":{"text":"next time it knows"}}

Steps you can use: `click <name on the screen>`, `type {value}`, `press mod s` (mod = Ctrl), `use app.open name={name}`.
Other words: `wrong` = the last one was wrong, `lessons` = what it learned.

## Connect your model

    from engine import Engine
    engine = Engine(Computer(), approve=ask_yes_no, show_me=ask_for_steps)
    engine.run(json_from_your_model)

Ask "Did you mean ...?" BEFORE engine.run when your model is below its limit (0.861 in round 4). The engine can't see that the NLU understood something wrong.

## Results (python exam.py)

Pretend computer, invented apps that were not in the training. "Asked" = it stopped and asked.

| Test | Right | Asked | Wrong |
|---|---|---|---|
| 300 tasks, known words, new apps, first try | 256 | 43 | 1 |
| 300 tasks, words it never saw, first try | 135 | 164 | 1 |
| 300 direct calls with new names | 44 | 256 | 0 |
| 40 nonsense tasks, before they were shown | 0 | 34 | 6 |
| The same 40, shown once each, all tested at the end | 39 | 1 | 0 |
| The same without the check of old lessons | 5 | 31 | 4 |
| The 40 apps after an update with new button names | 38 | 1 | 1 |

"Wrong" also counts one useless click. One lesson takes 1.4 seconds on average, 5.4 at most.

Real Linux desktop (virtual screen, the editor Mousepad): opened the app, typed, learned "store_document" from one showing, saved a second file with another name alone, created a folder, moved a file to the Trash after asking.

## What is not done

- **Windows: written, not tested.** The function names were compared with the package code.
- **Mac: not written. Linux with Wayland: not possible with these tools.**
- 8 direct calls. Your model has about 50 tools. The others must be shown once, or added in `abilities.py`.
- `power.set`, settings, brightness, timers and later plans need a direct call. They can't be learned by clicking.
- Apps that give no names (games, some drawing apps): only keys work.
- It learns a way for each task. It does not plan long new tasks by itself.

## Next steps

| Version | Work | Done when |
|---|---|---|
| 0.1 | Test on your Windows PC with Notepad | The example above works, also after a restart |
| 0.2 | Your 50 tool names in the base training, direct calls for power, settings, sound, timers | 200 commands of your model: 90% right, 0 risky without asking |
| 0.3 | Watch and learn: record your clicks instead of typing steps. "Later" and "if that fails" | 20 tasks learned by watching |
| 0.4 | Mac, Wayland, one download without Python | The same tests pass on all three |
| 0.5 | Bigger network, trained on lessons from real people who said yes | Never seen tasks: 45% -> 70% at the first try, wrong stays below 1% |

## Files

`engine.py` look, choose, do, learn. `brain.py` the network. `nlu.py` any NLU. `abilities.py` direct calls. `computer_windows.py`, `computer_linux.py`, `computer_sim.py` eyes and hands. `train.py` base training (2 minutes). `exam.py` results. `tests.py` safety.
