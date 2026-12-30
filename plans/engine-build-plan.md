# Execution Engine: build plan

27 December 2026. Planning only, no code. Status: proposal, not yet agreed by the user.

## Assumptions (change them if wrong)
- Windows first. Mac, Linux and phones later.
- The main engine (`mindsync-engine-from-zero.md`) is the base. The learning engine only helps when no tool exists.
- Files: search everywhere, change only the user's own files. The engine of 23 December allows only 6 folders, so this is a change.

## The parts
| # | Part | Its job | Today |
|---|---|---|---|
| 1 | Translator | Turns the model's answer into an engine plan | Missing |
| 2 | Checker | Refuses a wrong plan before anything runs | Exists, needs changes |
| 3 | Safety gate | Asks the user before risky steps | Exists |
| 4 | Runner | Runs steps in order, with conditions, time limits, Stop | Exists |
| 5 | Tools | Do the real work on the PC | 37 of 50 written, not tested on real Windows |
| 6 | Report and Undo | Says what happened, goes back if possible | Exists |
| 7 | Later plans | Runs plans at a set time | Exists |
| 8 | Learning helper | Learns a task that has no tool | v0.1, separate |

## Stages
1. **Tool list.** For each of the 50 tools: inputs, outputs, risk, undo, error message. Done when nothing in the list is open.
2. **Translator.** Handles ready, ask and none. Turns time words into dates and seconds. Knows "mod". Asks "Did you mean ...?" when the model is below its limit (0.8535, small version). Done when every correct model answer in a set of 200 becomes a valid plan.
3. **Checker and runner.** Add "if A and B" and the new file values (kind, changed, size, order). Done when all old tests and the new ones pass.
4. **Tools, group by group.** Test each group on the real Windows PC before the next one.
5. **Window.** Command box, question, Yes / No, report, Stop, Undo. Start it small after group A.
6. **Learning helper.** Its steps go through the same safety gate.
7. **Other people.** 5 people use it for a week. Their failed commands are the next work and the next training data.
8. **Other systems.** Mac, Linux, then phones.

## Tool groups (50)
| Group | Tools |
|---|---|
| A. First 10 | app.open, app.close, fs.pick, file.open, fs.create_folder, fs.delete, volume.set, volume.change, screen.lock, respond |
| B. Files (9) | fs.search, show.list, file.reveal, fs.copy, fs.move, fs.rename, fs.space, bin.list, bin.restore |
| C. Sound, screen, information (13) | music.play, music.pause, music.next, music.previous, screen.capture, screen.off, brightness.set, brightness.change, device.battery, clock.get, calc.run, system.info, app.status |
| D. Control apps (8) | ui.click, ui.list, ui.type, ui.press, ui.scroll, window.switch, window.arrange, window.desktop |
| E. Time and notes (6) | notify, reminder.set, alarm.set, timer.set, note.add, note.list |
| F. Settings and power (4) | settings.open, setting.get, setting.set, power.set |

## Safety rules that never change
1. The model only proposes. The engine decides.
2. Delete, restart, shut down and sleep always ask, and show the real file name.
3. No answer means no.
4. Delete always means Recycle Bin.
5. No change in system folders. No program is started from a file.
6. A step that changes something is never repeated by itself.
7. The user's words never go into a command line.

## Risks
- The model still chooses a wrong action in about 7.5% of the check rows. So the question before risky steps, "Did you mean ...?" and Undo are needed from the start.
- Windows does not let a normal app switch every setting. Do not disturb is one example. For these, the engine opens the right settings page and the user does the last click. Check each of the 12 settings in group F.
- "Press enter" can send a message without a question. Decide in group D.
- Apps that give no button names can only be controlled with keys.

## Open decisions
1. Are the three assumptions right?
2. Should "press enter" ask first?

## The 14 prompts (prompts-engine-build.txt)
1 Start: folder, rules, progress file. 2 The list of all 50 tools. 3 Translator: model answer -> engine plan. 4 Safety checks. 5 Runner: do the steps, report, Undo, later plans. 6 Tools group A (the first 10) on the real PC. 7 Small window. 8 Tools group B: files and Recycle Bin. 9 Tools group C: sound, screen, information. 10 Tools group D: control apps. 11 Tools group E: time and notes. 12 Tools group F: settings and power. 13 Full test from command to result. 14 Learning helper (later).
