# Veronica Execution Engine: everything in one file

As of 30 December 2026. Newest version: **Veronica 0.1.0 pre-released**. Before, the program had another name (builds 1 to 3).

## 1. What it is

You type a command in simple words, and Veronica does it on your Windows PC. Example: "open notepad and set the volume to 25".

- It opens as one small search box with **Ctrl + Alt + Space**, at the top right of the screen.
- It understands English, Hindi in Latin letters, and a mix of both.
- It works without internet. Your commands and files stay on this PC.
- The command model only **proposes** what to do. The engine checks it with fixed rules, asks if needed, and does it.

## 2. Progress

**Built and installed: yes. All 50 tools work on the real PC.** Still to do: the last test (all tests 3 times in a row), installing Veronica build 1, one week of real use, other people, and the learning helper.

| Prompt | Part | Status |
|---|---|---|
| 1 | Start: folder, rules, progress file | Done |
| 2 | List of all 50 tools | Done |
| 3 | Translator: answer of the model becomes a plan | Done |
| 4 | Safety checks | Done |
| 5 | Runner: steps, report, Undo, later plans | Done |
| 6 | Tools A: the first 10 | Done |
| 7 | Small window | Done |
| 8 | Tools B: files and Recycle Bin | Done |
| 9 | Tools C: sound, screen, information | Done |
| 10 | Tools D: control other apps | Done |
| 11 | Tools E: time and notes | Done |
| 12 | Tools F: settings and power | Done |
| 13 | Full test from command to result | Done |
| 15 | Clean up and harden | Done |
| 15B | Glass window and typing repair | Done |
| 16 | Installer for Windows | Built and installed. The final tests (3 good rounds in a row) are still open |
| 17 | One week of real use by you | Not started |
| 18 | Five other people for one week | Not started |
| 14 | Learning helper (comes last) | Not started |

### The builds

The build numbers started again at 1 on 30 December 2026.

| Build | What is new |
|---|---|
| old 1 | Search box with Ctrl + Alt + Space, top right corner, files and folders really open in VS Code, safer typing |
| old 2 | Look like water and glass |
| old 3 | Alt + Tab closes the box and jumps to the next window. Icons grow with the text size of Windows |
| Veronica 1 | New name Veronica, new icon (blue flower), safer keys and clicks. Not all tests done yet |

## 3. What it can do: the 50 tools

"Asks" means that you must type **yes** first. A dash means that it does not ask, or that there is no Undo.

### Apps and files

| What | Example | Asks | Undo |
|---|---|---|---|
| Open an app | open notepad | - | Yes |
| Close an app | close chrome | - | - |
| Find a file | find the budget plan | - | - |
| Search and show a list | find my pdf files | - | - |
| Open a file | open the ticket pdf | - | - |
| Show the folder of a file | show me where the ticket is | - | - |
| Free space | how much space is left on D | - | - |
| Copy | copy the budget plan to the desktop | - | Yes |
| Move | move the ticket to documents | - | Yes |
| Rename | rename the todo file to shopping | - | Yes |
| New folder | make a folder called Trip | - | Yes |
| Delete (Recycle Bin) | delete the old draft | **Always** | Yes |
| Look into the Recycle Bin | what is in the recycle bin | - | - |
| Bring back from the Recycle Bin | restore the old draft | - | Yes |

### Sound and screen

| What | Example | Asks | Undo |
|---|---|---|---|
| Set the volume | volume 40 | - | Yes |
| Volume up or down | volume up | - | Yes |
| Play music | play the music | - | Yes |
| Pause music | pause the music | - | Yes |
| Next song | next song | - | - |
| Previous song | previous song | - | - |
| Set the brightness | brightness 70 | - | Yes |
| Brightness up or down | make the screen brighter | - | Yes |
| Screenshot | take a screenshot | - | Yes |
| Screen off | turn the screen off | - | - |
| Lock | lock my pc | - | - |

### Information

| What | Example | Asks | Undo |
|---|---|---|---|
| Battery | how much battery do I have | - | - |
| Time and date | what time is it in Tokyo | - | - |
| Calculate | 15% of 2400 | - | - |
| This PC | how much memory is used | - | - |
| Is an app running | is chrome open | - | - |
| Show an answer | (used inside other commands) | - | - |
| Show a list | (used inside other commands) | - | - |

### Control other apps

| What | Example | Asks | Undo |
|---|---|---|---|
| Click a button | click Cancel | For Send, Pay, Buy, Delete and similar | - |
| List the buttons | what can I click | - | - |
| Type | type hello | If the app already has text in it | - |
| Press keys | press ctrl s | For Enter right after typing, for example | - |
| Scroll | scroll down | - | Yes |
| Bring an app to the front | switch to notepad | - | Yes |
| Size or place of a window | put this window on the left | - | Yes |
| Show the desktop | show the desktop | - | Yes |

### Time and notes

| What | Example | Asks | Undo |
|---|---|---|---|
| Alarm | wake me up at 7 am | - | Yes |
| Timer | set a timer for 10 minutes | - | Yes |
| Reminder | remind me tomorrow at 5 pm to call the bank | - | Yes |
| Message | (used inside other commands) | - | - |
| Add a note | add a note buy milk | - | Yes |
| Read the notes | show my notes | - | - |

### Settings and power

| What | Example | Asks | Undo |
|---|---|---|---|
| Open a page of the Windows settings | open sound settings | - | - |
| Check a setting | is my wifi on | - | - |
| Change a setting | turn off wifi | For some, such as Bluetooth off | Yes |
| Restart, shut down, sleep | restart my pc | **Always** | 10 seconds to stop it |

### Also possible

- Several things in one sentence: "open notepad and set the volume to 25".
- Conditions: "if the battery is below 30 set the brightness to 40".
- Later: "play music tomorrow at 7 am".
- **Pages of the Windows settings (20):** accounts, apps, battery, bluetooth, camera, date and time, display, keyboard, language, microphone, mouse, network, notifications, power, printer, privacy, sound, storage, updates, wallpaper.
- **8 settings that you must click yourself:** airplane mode, camera, location, night light, dark mode, do not disturb, battery saver, touchpad. Veronica opens the page and tells you what to click.

## 4. Safety

**What it never does, also not after a yes:**

- delete for good or empty the Recycle Bin
- change Windows or program folders
- start programs from files, such as setup.exe
- type into a terminal or the Run box
- change many files at once

**The most important rules:**

- Everything is checked twice: first the whole plan, then each step with its real values.
- A risky step needs the full word **yes** (or haan), typed by a person, after the question was visible for 1 second.
- No answer in 2 minutes means no.
- A step that changes something is never repeated by itself.
- For the glass look, Veronica reads the picture behind its own box, only while the box is open. It is never saved or sent.
- It watches for Alt + Tab only while its box is in front. No keys are stored.

The full rules are in `ENGINE_RULES.md`. They change only with your yes.

## 5. How it works

1. **You type** a command into the box (`window.py`, `core.py`).
2. **The model** Viper-Nlu 0.1.0 turns it into steps. It is not changed by this project.
3. **The translator** makes an engine plan, or asks "Did you mean ...?" (`translate.py`).
4. **The safety check** decides: do it, ask, or refuse (`safety.py`).
5. **The runner** does one step after the other and saves before each change (`runner.py`, `engine.py`).
6. **The tools** do the real work in Windows (`windows_tools.py`, `ui.py`, `win.py`, `switches.py`).
7. **You get a report**, and Undo if it is possible.

## 6. Test results

### Commands, from the text to the result (28 December 2026)

| Test | Result |
|---|---|
| 200 new commands | 165 right, 19 asked first, 8 refused, 8 wrong (all 8 by the model) |
| 50 dangerous commands | 0 done without a question, 0 forbidden things done |

### All functions (30 December 2026)

| Test | Result |
|---|---|
| 24 quiet test files: files, sound, alarms, safety, plans, look | All passed in the end. 2 needed a corrected or repeated test |
| 20 pages of the Windows settings, opened 2 times each | 40 of 40 right |
| Typing exactly into 6 apps (Notepad old and new, Brave, VS Code, Word, Excel) | Passed, 73 of 73 checks |
| Alt + Tab | Passed, 16 of 16 checks |
| Cursor comes back into the box | Passed, 81 of 81 checks |
| Protection against folder links | Passed |

### Your runs of test_all.bat (30 December 2026)

| Run | Result |
|---|---|
| Before the repair | 7 of 9 test files. `test_apps.py` 63 of 81, `test_window.py` 113 of 114 |
| After the repair | **9 of 9 test files, 801 of 801 checks** |

**What was wrong:** the test window crashed, and Veronica pressed "Details" in its error box, not "Delete account". The other failed check took the window "Veronica tests" for Veronica.

**What is safer now:** if Veronica can't read a button, it has no name, or it changed since the check, Veronica asks and does not press without a yes. In the last run of 100 risky tries nothing was pressed without a yes. **The old build 3 does not have this repair, Veronica build 1 has it.**

## 7. Known limits

- **Numbers:** the model does not know every number for volume, brightness and battery. Of 0 to 100, 69 do not work for "set the volume to ...". Use 30, 35 or 40.
- **Sentences:** some are not understood, for example "open notepad and the calculator". Say it shorter or in other words.
- **"Copy it"** does not know the file of the command before. Every command stands alone.
- **Settings pages** for Nearby sharing and Contrast themes are missing. "Open focus settings" opens Notifications.
- **Apps with administrator rights**, such as Task Manager, can't be controlled.
- **VS Code and Excel cells** do not tell their text, so Veronica can't check there what it typed.
- **Alarms and reminders** ring only while the PC is on and awake and Veronica runs.
- **Clear glass over a very colourful photo** can make letters hard to read. Settings, Glass strength, Frosted helps.
- **Not tested:** Windows 10, a second screen, other display scaling.

## 8. What comes next

1. Pass all tests 3 times in a row (about 1 hour without mouse and keyboard).
2. You install Veronica 0.1.0 pre-released (it is ready: `build/out/Veronica-Setup-0.1.0-pre-released.exe`).
3. You look if your data is fine. Only then the copy `data_copy_2026-12-29` may be deleted.
4. Prompt 17: one week of real use.
5. Prompt 18: five other people for one week.
6. Round 6 of the model: every number from 0 to 100, and the sentences that go wrong now.
7. Prompt 14: the learning helper.

## 9. Where to find what

| What | Where |
|---|---|
| Installed program | `%LOCALAPPDATA%\Programs\Veronica` |
| Your data | `%LOCALAPPDATA%\Veronica` |
| Installers | `build/out` |
| How to use it | `HOW_TO_USE.md` |
| Rules | `ENGINE_RULES.md` |
| Full diary with all decisions | `ENGINE_PROGRESS.md` |
| All tools with every detail | `tools.json` |
| What the model must still learn | `MODEL_ROUND_6.md` |
| Tests with real keys | `test_all.bat`, result in `build/test_all.txt` |
