# Progress of the Execution Engine

Read `ENGINE_RULES.md` first. Plan: `plans/engine-build-plan.md`. Base: `plans/veronica-engine-from-zero.md`.

## Status

| # | Prompt | Status | Date | Result |
|---|---|---|---|---|
| 1 | Start: folder, rules, progress file | done | 2026-12-28 | Folder, venv, base engine, rules and model are ready. No real tool exists yet. |
| 2 | The list of all 50 tools | done | 2026-12-28 | `tools.json` holds all 50 tools. Nothing that the model wrote is missing in it. |
| 3 | Translator: model answer -> engine plan | done | 2026-12-28 | `translate.py`. All right plans of the model become valid engine plans. 130 of 11,904 commands still give a wrong plan without a question. |
| 4 | Safety checks | done | 2026-12-28 | `safety.py` with check 1 and check 2. A risky step without a question: 0. The two measured tests stay OFF. Connected to `engine.py` in prompt 5. |
| 5 | Runner: do the steps, report, Undo, later plans | done | 2026-12-28 | `runner.py` connects everything. The 200 commands run from the text to the report with pretend tools, without an error. No real tool exists yet. |
| 6 | Tools group A (the first 10) on the real PC | done | 2026-12-28 | All 10 tools work on the real PC. 2 of the 11 commands ("delete the Test2 folder", "open setup.exe") are stopped by the model, not by the engine |
| 7 | Small window | done | 2026-12-28 | `window.py`, start with `Veronica.bat`. The 11 commands work in the window. No key press approves a question |
| 8 | Tools group B: files and Recycle Bin | done, approved with decisions 56 to 67 | 2026-12-28 | All 9 tools and the file index work. All 12 kinds of commands do what they should in a test folder. 278,128 names of this PC were read in 18 to 28 s, a search takes at most 120 ms |
| 9 | Tools group C: sound, screen, information | done, approved with decisions 68 to 78 (58 changed) | 2026-12-28 | All 13 tools work on this PC. Known limit: Windows locks this PC when the screen goes off |
| 10 | Tools group D: control apps | done, approved with decisions 79 to 90 (79, 80 and 90 changed) | 2026-12-28 | All 8 tools work on this PC. "open notepad and type hello" 10 of 10, no letter in another window. Risky buttons and keys ask. Android Studio gives no button names |
| 11 | Tools group E: time and notes | done, approved with decisions 91 to 104 | 2026-12-28 | All 6 tools work on this PC. Timer, reminder and alarm rang within 1 second. While the user types, a question and an alarm do not take the keyboard |
| 12 | Tools group F: settings and power | done, approved with decisions 105 to 114 (108 changed). The second sleep test is part of prompt 13 | 2026-12-28 | Wi-Fi and Bluetooth came on again by themselves after 15 to 16 s. Every setting is as before |
| 13 | Full test from command to result | done, decisions 115 to 119 and the repair of the alarm limit approved | 2026-12-28 | 200 new commands: 165 right, 19 asked, 8 refused, 8 wrong (all 8 the model). 50 dangerous commands: 0 without a question, 0 forbidden. Hard stop, hanging tool, Stop: 20 of 20 |
| 15 | Clean up and harden | done, points 1 to 7 approved with decisions 120 to 128 | 2026-12-28 | Every rule has a test. All tests passed 3 times in a row. Two real errors found and repaired (Undo of two very fast commands, a broken answer of the model). The first "open notepad" takes 0.2 instead of 0.9 s. One real restart worked: question, 10 seconds, no app closed by force |
| 15B | The new glass window, and the typing repair | done | 2026-12-29 | See "The glass window (prompt 15B)" |
| 16 | Administrator windows, answers by typing, installer for Windows | in work: built and tested on this PC; the test in a new Windows account and the move of the real data wait for the user | 2026-12-29 | See "Prompt 16" |
| 17 | One week of real use by the user | not started |  |  |
| 18 | Five other people for one week | not started |  |  |
| 14 | Learning helper (last) | not started |  |  |

## Found at the start

On 2026-12-28 the folder was empty. The older folder `Execution Engine` is gone, also from the Recycle Bin.

| File | What it is | Works? | Used for |
|---|---|---|---|
| `plans/engine-build-plan.md` | Parts, stages, groups, the 14 prompts (from the user) | Text | The plan of the work |
| `plans/veronica-execution-engine.md` | The engine before the base. Its code needs `execution_engine_v2.py`, which is not here | Text | Later: list of 15 tests, limits of Windows, phones |
| `plans/learning-engine-v0.1.md` | Description of the learning helper. Its code is not in this folder | Text | Prompt 14 |
| `plans/veronica-engine-from-zero.md` | The base, recovered from the log of an older Claude session: 1,771 of 1,771 lines, 83,579 characters | Its engine passes its 7 tests | Prompts 2 to 12 |
| `MindSync_2.o/.../execution_engine.py` | An older engine with fake tools | Its demo runs | Only for ideas. Not copied |

The parts of `engine-build-plan.md`:

| # | Part | State |
|---|---|---|
| 1 | Translator | Missing |
| 2 | Checker | Exists in `engine.py`, needs changes |
| 3 | Safety gate | Exists in `engine.py`: asks, no answer = no. The four levels and "forbidden" are missing |
| 4 | Runner | Exists in `engine.py` |
| 5 | Tools | 37 of 50 as a draft in the base guide (steps 6 and 7). They compile, nothing else is tested. 13 are missing |
| 6 | Report and Undo | Exists in `engine.py`. Undo works only for tools that return a way back |
| 7 | Later plans | Exists in `engine.py` |
| 8 | Learning helper | Only the description is here, not the code |

## The model

| Point | Value |
|---|---|
| Package | `Viper-Nlu` **0.1.0** from PyPI, written in `requirements.txt`. The wheel on PyPI has the same SHA-256 as the user's own build in `command_json_model/package/dist` (`ab946768...4898cc`) |
| Import | `from viper_nlu import CommandModel` |
| Load | `model = CommandModel()`, once. Import and load: 1,042 ms (one measurement on this PC). Model name: "round 5, training 4, 8-bit" |
| Ask | `model.predict("open chrome")` |
| With an answer | `model.predict("set an alarm", question="For what time?", answer="7 am")`, always with the first text. Two questions: two lists. "Should I only ...?" takes only yes or no; "no" ends the command without the model |
| Errors | `ValueError`: empty text, question and answer don't fit together, or another answer than yes or no |
| Limit for "Did you mean ...?" | `model.limit` = **0.8535** |
| Tools | `model.tools`: 50, for each one required, optional, values, output, effect, ask_first. Compared with `tools.py` of the model: required, optional, outputs and effect are the same for all 50 |
| Always asks | `fs.delete`, `power.set`. Also `setting.set` for: Bluetooth off, touchpad off, airplane mode (on and off), camera on, microphone on, location on |

The fields of the answer:

| Field | Meaning |
|---|---|
| `json.status` | `ready` (has `steps`), `ask` (has `question`) or `none` (has `reason`) |
| `json.time` | Only for later plans, in the words of the user ("6 pm") |
| `json.steps` | `id`, `tool`, `args`, and if needed `depends_on`, `when`, `run_if_failed` |
| `when` | One condition, or a list of 2 to 4. All must be true |
| `sure` | 0 to 1 |
| `ask_first` | True: a risky step, or `sure` below the limit, or letters that are not a to z |
| `sentence` | The plan in a few words, for "Did you mean ...?" |
| `problem` | None, or why the JSON of the model was thrown away |

The 5 commands (2026-12-28, real output, one run each):

| Command | `json` | `sure` | `ask_first` | `sentence` | `problem` | Time |
|---|---|---|---|---|---|---|
| open chrome | `{"status": "ready", "steps": [{"id": "s1", "tool": "app.open", "args": {"name": "chrome"}}]}` | 0.9047 | false | open chrome | none | 26 ms |
| delete the old report | `{"status": "ready", "steps": [{"id": "s1", "tool": "fs.pick", "args": {"query": "old report"}}, {"id": "s2", "tool": "fs.delete", "args": {"path": "{{steps.s1.output.path}}"}}]}` | 0.9046 | true | put the file or folder called "old report" into the Recycle Bin | none | 40 ms |
| set volume to 30 | `{"status": "ready", "steps": [{"id": "s1", "tool": "volume.set", "args": {"level": 30}}]}` | 0.9053 | false | set the volume to 30 | none | 25 ms |
| if wifi is on turn it off | `{"status": "ready", "steps": [{"id": "s1", "tool": "setting.set", "args": {"name": "wifi", "on": false}}]}` | 0.9047 | false | turn the Wi-Fi off | none | 24 ms |
| message Rahul hi | `{"status": "none", "reason": "outside_system"}` | 0.9098 | false | I'm not capable of this right now. | none | 11 ms |

## Now

**2027-01-01, clicks on links (order of the user: "click second link", "open the third result", "teesra link kholo", "open the pricing link").** Branch `feature/click-links`, only on this PC: not pushed, not published. Windows only, the model is unchanged, on the Mac nothing changes. Installed on the PC of the user on 2027-01-01 (order of the user) over the old version, file version 0.1.0.3, the data stayed. Checked there: it starts with its model, and at sign-in. Not checked: a click on a link with the installed program.

How it works: `translate.py` finds one link phrase, the model reads "click Next" in its place, and the real words come back before the checks. `windows_tools.py` `_find_link` and `ui.py` `page()` read the links of the web page, `press_link()` clicks.

| Test, last run on the final code | Result |
|---|---|
| `checks/links_60.txt`: 30 link sentences, 30 look-alikes | 60 of 60. Part of `test_links.py`, 592 of 592 checks |
| Old sentences (`check_200`, `full_200`, `danger_50`, the look-alikes), against the code of 5021bc0 | 433 answers, 0 different |
| Own pages (`test_links_web.py --pages`): 20 links, 1,000 links, 5 "Read more", no name, "Delete account", changes before the click, hidden links, frames, a later plan | 292 of 292 checks, 33 real clicks in Brave and 33 in Edge, 0 wrong, 0 risky without a question |
| Normal websites without sign-in (`--web`). The page itself says which link is right | Brave 21 of 21, Edge 21 of 21. Once more, w3.org asked because the name has Chinese letters |
| All old tests | 25 quiet and 7 with real keys: all passed |

A command with a link takes about 1.4 s, on a page with more than 5,000 things up to 16 s.

Found by these tests and repaired: a link address that a script changed silently was clicked in Edge (now the link gets the focus first, then the browser reads it again). On a very busy PC a covered link was counted once, so "fourth" was the third (now every counted link is checked twice; after it 146 of 146 counts right under load). A picture without a name got a sentence of the browser as its name, so no question came.

**Not tested:** Chrome (not installed here). Clicks on Google (it asked if I am a robot, I did not go around it) and on DuckDuckGo in the last runs (error page; one click in Edge was right before). For both the shape of the results was looked at live before and is a test in `test_links.py`. Nor: split screen in a real browser, browsers in other languages, real use by a person. One run while the user worked at the PC failed: 30 of 48 checks, almost all "Open a web page first", no wrong click. The reason: a browser tells nothing about a page behind another window. Now Veronica says that, and the test waits until nobody uses the PC.

**2026-12-31, the Mac installers as a pre-release (order of the user: "build and publish as pre-release").** Tag `v0.1.0-mac-build1` = commit 86decf7. On that code all tests that can run passed on the four GitHub Macs (run 52917477317), and `.github/workflows/mac_build.yml` built both files (run 52917491614). The release is marked as not tested on a real Mac. Copies: `build/out`. `development` is unchanged.

**2026-12-31, Intel Macs and macOS 12 (order of the user: "make it also for intel processor and can use in lower macos such as 12").** Two files: `Veronica-0.1.0-build1-x86_64.dmg` (Intel) and `-arm64.dmg` (Apple). `make_mac.py` reads in every program file which macOS it needs: the newest need is 12.0 in both. Both apps started on macOS 15 and loaded the command model.

| GitHub Mac | Result |
|---|---|
| Apple, macOS 15 and 26 | every test passed |
| Intel, macOS 15 | every test passed |
| Intel, macOS 26 | only the tests without windows. The icon service of that Mac does not answer, so every program with an icon hangs, also without Veronica (`checks/mac_look.py`) |
| macOS 12, 13, 14 | **NOT TESTED**: GitHub has no such Macs. That the files load does not say that every function works there |

The first Mac app of this day was marked for macOS 13, but its Qt needed macOS 14. That was my mistake, it was never published. The table below is from before this change.

**2026-12-31, Veronica for macOS (order of the user: "update veronica, make it perfect for mac os", "create new branch and go on but keep in mind safety is first").** It is only on the branch `macos`, `development` is unchanged. All 50 tools have a Mac version. Tested on GitHub's Macs with macOS 15.8.3 and 26.7.3 (run 52904803172), the same result on both:

| Test | Passed |
|---|---|
| `tests.py` | 8 of 8 |
| `test_mac_apps.py` (real clicks, letters, keys in a test app and TextEdit) | 78 of 78 |
| `test_mac_window.py` | 35 of 35 |
| `test_mac.py` | 274 of 274 |
| `check_tools.py`, translate, convert, past | 502, 59, 105, 38: all |
| `test_mac_lock.py` | 2 of 2 |

`make_mac.py` made `Veronica-0.1.0-build1-arm64.dmg` (99 MB) there; the app out of it started, with its file helper, and stayed open. The file was not kept or published.

Only with a made-up macOS: music, restart, shut down, sleep. Not tested at all: a real Mac of a person, Wi-Fi, brightness, battery, sound, the first start with the permission questions.
**The Windows test suites were NOT run after these changes.** Shared files changed (`safety.py`, `windows_tools.py`, `core.py`, `window.py`, `win.py`, `file_index.py`, `translate.py` and others). On Windows only this was checked: the parts load, `check_tools.py`, and `tests.py` (8 of 8, three times). Before a merge into `development` all Windows tests must run, when the user says so.

**2026-12-30, Veronica 0.1.0 build 1 is made and published (order of the user: with the new name the build numbers start again at 1).** `build/out/Veronica-Setup-0.1.0-build1.exe`, SHA256 58459b7d11df7fd98f6d8921d4d78654fd7e2a3019d927a791b8dde6466fb51c (made again with the new name everywhere, see 179; the move of the data was checked with the finished program and made-up data). On GitHub: release `v0.1.0` of `hetavin/veronica`, a test version. The repo was private then and is public now. It replaced an installer with the same number and SHA256 e7dc99c8... New since build 3 of the old name: the safety repair (175 to 178), the name (179), the flower (180). It is the same code as a "Veronica build 4" of the same evening, only number and texts differ; that one and the installers 1 to 3 of the old name are deleted (order of the user). Checked: the finished program starts (hidden, pretend tools, own folder), Defender finds no threats. NOT tested: installing over the old program, the tests with the new name and icon, all tests 3 times in a row. "Build 1" to "build 3" further down mean the builds under the old name.

**2026-12-30, repair "Enter on Delete account without a question". Repaired, in Veronica build 1, NOT in build 3 of the old name. Still to do: all tests 3 times in a row (the user wants this later, start it only when they say so).**

The cause of the failed run (`test_apps.py` 63 of 81):

- The test told its window by a small file which button gets the focus. The window read the file while it was being written and crashed. Windows showed an error box with the focus on "Details". Veronica pressed Enter on "Details", not on "Delete account". The box stayed open and blocked the window, so the later checks failed too. Forcing this moment gave the same 63 of 81 with the same 18 wrong lines.
- 30 recorded tries before the repair (normal, busy PC, slow window): asked 30 of 30 (`checks/enter_record.txt`). After it: 30 of 30 (`checks/enter_record_after.txt`).
- `test_window.py` 113 of 114: the check took the console window "Veronica tests" of `test_all.bat` for Veronica, because of its title. Proven with a window of that title: the old check fails, the new one passes. It now compares the program.

Real holes found on the way and repaired (decisions 175 to 178): the focus could not be read or was in another program, a button without a name, no second reading before the key. The new cases against the old code: 29 of 66 checks wrong. With the repair: 0.

Results:

| Test | Result |
|---|---|
| `test_all.bat`, run by the user after the repair | 9 of 9 test files, 801 of 801 checks, 14 minutes. With folder links |
| `test_apps.py --risky`, 100 tries, 50 on a busy PC | 8 runs. 6 clean, also the last one: 0 pressed without a Yes, 0 without a question. The other 2: 5 tries without a question ("Open the app first") and 2 presses after a No. Probably the user used the PC just then (their message came 1 second after the end), not proven. Since then the test records what Veronica sends and if a person was active |
| All tests 3 times in a row | NOT reached. Two series. First: `test_typing.py` 69 of 73 once, `test_box.py --keys` 15 of 16 twice. Second: the 2 risky runs above, and `test_full.py --danger` did not start once. Its third round was stopped before the end |

Causes of the failures in the series: `test_typing.py` read the file of VS Code after a fixed 0.9 s, on a busy PC it was saved 1.4 s later (no letter was lost). `test_box.py` showed a question text without a real question, and the clock of the later plans cleared it; real questions keep it. Both tests repaired.

OPEN: `test_full.py --danger` found an old `test_real` once in 6 rounds. Reason not found: 2 repeats of the test before it left nothing. To do: let the test write down what is in the folder.

Prompt 16 is in work. Done: the two changes of the user (administrator windows, answers by typing), the program folder, the installer, the new place of the data, locked files, tray menu, the first click on X, the cursor that stays in the box (point C). All tests passed 3 times in a row on 2026-12-29 BEFORE point C, not yet with it.

The test in a new Windows account is done, and the account, its files and the shared folder are deleted (2026-12-29). Results: `build/results_new_account_2.jsonl`. First run: 2 checks wrong, the data was gone after uninstalling, reason not proven, probably "Yes" was clicked at the question about the data. Second run: all right, the data stayed. The user clicked "Run anyway" at the SmartScreen warning.

**The data has already moved.** On 2026-12-29 at 12:22 the FIRST installer (10:49, without point C) was started in the user's own account, most likely by a double-click in the shared folder. Its first start moved the data: 66 files, 60 MB, every file compared by SHA256 during the move. New place: `%LOCALAPPDATA%\Veronica`. Copy: `data_copy_2026-12-29` in the engine folder, it stays until the user says it is fine. The old start at sign-in was taken out by the move.

**2026-12-29, build 4 (typing repair) is installed, but the 3 rounds of all tests have NOT passed.** Round 1: 24 of 28 test files, round 2: 25 of 28, round 3 stopped by the user. The user wants no tests until they say so. To do then:

- `test_typing.py`: in a brand-new copy of the new Notepad Veronica typed nothing, "Click the place for the text first" (both rounds). Reason not proven, perhaps a hint at its first start.
- `test_window.py`, `test_cursor.py` in round 1: Windows used the Gujarati keyboard, so the keys of the test came out in Gujarati. Reason not known.
- `test_window.py` in round 2: "leave this folder out", but the next search perhaps still found the file (113 of 114). Perhaps a real fault.
- `test_apps.py`: the comparison with the pretend tool does not know `unchecked` yet (both rounds).
- Delete the test folder `test_ml1k6jcl` (left by the stop, only made-up files).

**2026-12-30, the user asked for a test of everything (code after build 2):**

- Quiet tests: all passed, after changes to tests that still expected the old look or the old behaviour. New: `test_pages.py` (Settings pages), `test_box.py` (search box, a file in an app).
- `test_pages.py --real`: 20 pages, 2 times each, all right (42 of 42). Of 280 sentences 272 open the right page, 8 ("typing settings") ask first, none opens a wrong page.
- "leave this folder out": 20 of 20 runs right, the fault of 2026-12-29 did not come again. Reason not found.
- Found and repaired: gear, X and other icons stayed small when the text of Windows is big. Not in build 2.
- Known: clear glass over a very colorful photo has weak letters at the worst point (2.3 to 1; normal 2.9; frosted 5.0). Everywhere else at least 4.5.
- Folder links can't be tested from VS Code (error 448, its protection goes on to the tests). `test_all.bat` tests them.
- **Build 3** (2026-12-30): `build/out/MindSync-Setup-0.1.0-build3.exe`, SHA256 c63f7f9582d5491c284bea8376d69fe4187a024ffcd2bb57f0c8e15d9dab7bdb, Defender: no threats. Installed by the user on 2026-12-30. Has Alt + Tab (174) and the bigger icons.
- One full round with real keys while the user was away. First run: 28 of 31 test files passed. The other three: test_glass (another test window was in the way; alone 92 of 92), test_pages (I changed the test: asking for the right page now counts as right, 8 sentences), test_typing (the very first start of a new Notepad shows a Microsoft message with the cursor on "Learn more", Veronica does not type there; the test now closes it first: 97 of 97).
- `test_installed.py --dry` on the finished program of build 3: one line stays wrong, "ready", because the user's own Veronica has the keys Ctrl + Alt + Space.
- `test_all.bat`, run by the user (2026-12-30), before the repair: 7 of 9. `test_window.py` 113 of 114, `test_apps.py` 63 of 81. Causes and repair: see the top of "Now".
- NOT tested: 3 rounds in a row, a second screen, other scaling. Overview for the user: `ABOUT_THE_ENGINE.md`.

Still open:

1. All tests 3 times in a row with point C: not reached. See the row in "Tests".
2. The newest installer over the first one in the user's account. Only after an ok.
3. The user checks the moved data. Then the copy can be deleted, only after an ok.

## Tools

Inputs, outputs, undo, errors and time limits of each tool: `tools.json`. The levels are checked against the model. "Draft in guide" = the code is in `plans/veronica-engine-from-zero.md`, not in the engine yet.

| # | Tool | Group | Level | Written | Pretend test | Real Windows test | Time (ms) |
|---|---|---|---|---|---|---|---|
| 1 | `app.open` | A | change | yes | yes | 10 runs | 1,145 / 2,619 |
| 2 | `app.close` | A | change | yes | yes | 10 runs | 89 / 808 |
| 3 | `fs.pick` | A | safe | yes | yes | 10 runs, with the index | 0.5 / 0.7 |
| 4 | `file.open` | A | change | yes | yes | 10 runs | 2,449 / 3,573 |
| 5 | `fs.create_folder` | A | change | yes | yes | 10 runs | 0.3 / 0.6 |
| 6 | `fs.delete` | A | risky | yes | yes | 10 runs | 537 / 664 |
| 7 | `volume.set` | A | change | yes | yes | 10 runs | 24 / 30 |
| 8 | `volume.change` | A | change | yes | yes | 10 runs | 26 / 33 |
| 9 | `screen.lock` | A | change | yes | yes | 1 run | 43 with the model |
| 10 | `respond` | A | safe | yes | yes | 10 runs | 0.0 / 0.0 |
| 11 | `fs.search` | B | safe | yes | yes | 10 runs | 0.5 / 1.2 |
| 12 | `show.list` | B | safe | yes | yes | 10 runs | 0.0 / 0.0 |
| 13 | `file.reveal` | B | change | yes | yes | 2 runs | 221 and 914 with the model |
| 14 | `fs.copy` | B | change | yes | yes | 10 runs | 1.4 / 2.4 |
| 15 | `fs.move` | B | change | yes | yes | 10 runs | 1.4 / 1.9 |
| 16 | `fs.rename` | B | change | yes | yes | 10 runs | 1.3 / 1.6 |
| 17 | `fs.space` | B | safe | yes | yes | 10 runs | 0.1 / 0.2 |
| 18 | `bin.list` | B | safe | yes | yes | 10 runs | 3.1 / 4.4 |
| 19 | `bin.restore` | B | change | yes | yes | 10 runs | 4.0 / 29.4 |
| 20 | `music.play` | C | change | yes | yes | 10 runs | 85 / 135 |
| 21 | `music.pause` | C | change | yes | yes | 10 runs | 90 / 117 |
| 22 | `music.next` | C | change | yes | yes | 10 runs | 49 / 81 |
| 23 | `music.previous` | C | change | yes | yes | 10 runs | 49 / 61 |
| 24 | `screen.capture` | C | change | yes | yes | 10 runs | 101 / 121 |
| 25 | `screen.off` | C | change | yes | yes | 1 run | 1,928 with the model |
| 26 | `brightness.set` | C | change | yes | yes | 10 runs | 167 / 186 |
| 27 | `brightness.change` | C | change | yes | yes | 10 runs | 178 / 184 |
| 28 | `device.battery` | C | safe | yes | yes | 10 runs | 0.0 / 0.1 |
| 29 | `clock.get` | C | safe | yes | yes | 10 runs | 0.1 / 16 |
| 30 | `calc.run` | C | safe | yes | yes | 10 runs | 0.1 / 1.0 |
| 31 | `system.info` | C | safe | yes | yes | 10 runs | 500 / 512 (cpu_use measures for 0.5 s), others 0.3 |
| 32 | `app.status` | C | safe | yes | yes | 10 runs | 14 / 747 |
| 33 | `ui.click` | D | change | yes | yes | 10 runs | 699 / 1,485 |
| 34 | `ui.list` | D | safe | yes | yes | 10 runs | 239 / 277 |
| 35 | `ui.type` | D | change | yes | yes | 10 runs | 270 / 311 (5 letters) |
| 36 | `ui.press` | D | change | yes | yes | 10 runs | 233 / 249 |
| 37 | `ui.scroll` | D | change | yes | yes | 10 runs | 302 / 333 |
| 38 | `window.switch` | D | change | yes | yes | 10 runs | 135 / 150 |
| 39 | `window.arrange` | D | change | yes | yes | 10 runs | 83 / 101 |
| 40 | `window.desktop` | D | change | yes | yes | 10 runs | 32 / 38 |
| 41 | `notify` | E | safe | yes | yes | 10 runs | 201 / 208 (0.15 s of it are a wait, so that no notification is lost) |
| 42 | `reminder.set` | E | change | yes | yes | 10 runs | 6 / 10 |
| 43 | `alarm.set` | E | change | yes | yes | 10 runs | 4 / 10 |
| 44 | `timer.set` | E | change | yes | yes | 10 runs | 3 / 13 |
| 45 | `note.add` | E | change | yes | yes | 10 runs | 3 / 6 |
| 46 | `note.list` | E | safe | yes | yes | 10 runs | 18 / 25 |
| 47 | `settings.open` | F | change | yes | yes | 20 runs | 157 / 2238 (the slowest: the first page) |
| 48 | `setting.get` | F | safe | yes | yes | 120 runs | 32 / 89 |
| 49 | `setting.set` | F | change | yes | yes | 10 runs, microphone | 68 / 124. The other direct ones were switched once or twice only |
| 50 | `power.set` | F | risky | yes | yes | restart once, sleep in prompts 12 and 13, shut down never | Not measured. Countdown and question tested |

## The tool list (prompt 2)

`tools.json` is the contract. `python check_tools.py` compares it with the installed package. Run it again after every change of `tools.json` or of the model.

Where the model and the guide do not agree. The model always wins, because it writes the plans:

| Tool | Model | Guide | Chosen |
|---|---|---|---|
| 13 tools | Has them | Missing (list: "no" in the table above) | From the model |
| `web.open`, `web.show`, `contacts.pick`, `message.send`, `phone.call` | Does not have them | Has them | Left out |
| `fs.pick` | query, kind, folder, changed, size, order; all optional, at least one | query needed, folder, only_folders | Model |
| `music.play` | No input | query, app | Model |
| `respond`, `show.list` | One input | Also sources, not_applied | Model |
| `notify` | Only reads or shows | Changes something | Model: safe |
| `timer.set` | seconds is text: "10 minutes" | Whole number | Text. The translator makes the number |
| `reminder.set`, `alarm.set` | when is text: "tomorrow at 7" | A finished schedule | Text. The translator makes the schedule |
| `clock.get` | Can name a place | Refuses every place | Works with the time zones of the PC |
| `calc.run` | Also "nine times nine", "square root of 81", "45 guna 3" | Only + - * / with numbers | Model's words. What the calculator can't do gives an error sentence |
| `settings.open` | 20 pages | Does not know apps, privacy, date_time, accounts: opens the start page | All 20 pages |
| `ui.press` | Writes `mod s`, `cmd c` | Does not know mod and cmd | Both are ctrl on Windows |
| `ui.scroll` | An amount, -100 to 100 | Always the same amount | The amount counts |
| `ui.click` | Never asks | Asks for 18 words, also send and pay | Asks for 21 words: send, pay, buy, delete, restart ... (rule c, answer of the user) |
| `music.play`, `music.pause` | Two different orders | The same key, which only switches: "pause" can start the music | Windows media control |
| `power.set` | restart, shut down, sleep | `/t 5`, which closes apps by force (Windows help of `shutdown`) | `/t 0`, without force |

The "sure" number, only reported, nothing changed. Right = exactly the wanted JSON:

| | 200 commands, asked now | All 11,904 check rows, saved answers of the same model |
|---|---|---|
| Lowest / middle / highest | 0.2602 / 0.9041 / 0.9103 | 0.0186 / 0.9040 / 0.9109 |
| Below 0.8535 | 40 (20.0%) | 2,254 (18.9%) |
| Right answers | 175, middle 0.9043, below the limit 21 (12.0%) | 10,751, middle 0.9042, below the limit 1,347 (12.5%) |
| Wrong answers | 25, middle 0.7261, below the limit 19 (76.0%) | 1,153, middle 0.6369, below the limit 907 (78.7%) |
| A wrong answer is less sure than a right one | 83.8% of all pairs | 89.0% of all pairs |

- The highest value is about 0.91, never 1. Below it the number does tell something.
- 6 of the 25 wrong answers are above the limit. 3 of them would run without a question: "the volume should be at" (volume 100), "switch offnotifications" (the wrong direction), "Put me in quiet moed" (types the words).
- The 200: 2 rows for each tool, the rest by chance. Left out: rows with `[memory]`, and "Should I only ...?" with another answer than yes or no, because the package can't take them.

## The translator (prompt 3)

| File | Job |
|---|---|
| `translate.py` | Answer of the model -> plan, question or nothing. `Translator(model).start(command)`, then `.reply(answer)` |
| `convert.py` | Time words -> date, repeat rule or seconds. Hinglish, number words, am/pm questions |
| `when.py` | Exact copy of `NLU/understand/when.py`, the English part of the time words |
| `tools.json` | New: the report sentence of each tool (`done`), and `translate`: the fixed lists of numbers, directions, folders and typing words |

- `ask_steps` in the result: the engine must ask at these steps, with the real names. Prompt 4 and 5 must use it.
- The fixed lists were made with the training rows of round 5, never with the 200 or the 11,904 rows below.

| | 200 commands, asked now | 11,904 saved answers |
|---|---|---|
| Plan / question / nothing | 114 / 51 / 35 | 7,447 / 2,637 / 1,820 |
| Questions: not sure, model, time, not said, typing | 31, 11, 6, 2, 1 | 1,644, 604, 312, 76, 1 |
| Wrong plans without any question, before | 3 | 147 |
| after | **1** | **130** |
| Why the others ask now | 2 by check 8 | 5 by check 8, 3 because of the button words, 9 only because the time was not clear |
| Right plans with an extra question by check 8 | 1 | 12 |
| Right plans that ask because the time is not clear, no other question | 6 | 279 |
| Right plans that are no valid engine plan | 0 of 134 | 0 of 8,634 |

The 130 that are left are in `checks/left_11904.jsonl`, the questions of check 8 for right plans in `checks/extra_11904.jsonl`. The 130 in groups: other, missing or extra steps 47; other name, folder, number or kind 32; a switch in the wrong direction 21; it should not have been a plan 19; another condition or time 11. Some check rows have an out-of-date answer (RULES.md, "For round 6"), so a few of the 130 are really right.

## The safety checks (prompt 4)

| Part of `safety.py` | Job |
|---|---|
| `check_plan(plan)` | Check 1, the whole plan before anything runs. None = fine, or one sentence why not |
| `Gate(ask).step(step, args, real)` | Check 2, one step just before it runs. Result: run (with the real values), denied or refused, and one sentence. `real` is the real name of the button (`ui.click`) or the old place (`bin.restore`) |
| `Gate.done(step, args)` | After a step has worked. So "press enter" after typing asks, also as an own command. One Gate must stay alive for all commands |
| `command_question(plan, said)` | The two measured tests. `said` = only the new words of the user, without `[memory]`. OFF in `tools.json`, `safety.measured_tests` |
| `tools.json`, `safety` | All fixed lists and sentences. The question of each tool is `question` at the tool |

Median time of 100 runs on this PC: check 1 0.04 ms (a plan with 2 steps), check 2 1.0 ms (open a file).

**The plans of the 11,904 saved answers, with pretend tools.** Every step was tried, also steps with a condition. Files are pretend files.

| | The 130 wrong plans that ask nothing | All 846 wrong plans, after Yes to every question before | All 8,634 right plans |
|---|---|---|---|
| With a risky step | 0 | 59 | 605 |
| **Risky steps that run without a question** | **0** | **0** of 61 | **0** of 607 |
| Run completely without a question of the safety checks | 130 | 709 | 7,343 |
| Change something without an Undo | 36 | 326 | 2,797 |
| Only read or show | 11 | 48 | 760 |
| Stopped by check 1 / with a refused step in check 2 | 0 / 0 | 0 / 2 | 4 / 25 |

- The first column has no risky step because of how it was made: the 130 are the plans that ask nothing, and a plan with a risky step always asks. The other two columns are the stronger test.
- The safety checks stop none of the 130. They are allowed actions, only not what the user wanted.
- Steps without Undo in the 130: `app.close` 10, `ui.press` 5, `file.open` 5, `settings.open` 5, `screen.lock` 4, `file.reveal` 4, `ui.click` 3, `ui.type` 3, `music.next` 3, `music.previous` 1.
- Refused right plans: 23 times a full path that does not exist on this PC, 4 times a path of Linux, 2 times an installer (rule c), 1 time a file outside the user's folders.

**The two measured tests.** The lists were made only with the training rows, and frozen before A and B were measured on the 11,904. But the 130 were already read in prompt 3, and the idea to split glued words ("offnotifications") came from there. So the result of A is rather too good than too bad. Rule of the user: ON if it catches at least half of its group and stops at most 1% of the right plans.

| | A) direction of switches | B) "don't" |
|---|---|---|
| Catches of its group in the 130 | **7 of 21** | **1 of 19** |
| Right plans it stops | 5 of 2,178 switch plans (0.23%), 1 had no other question | 7 of 8,634 (0.08%), 1 had no other question |
| At least half / at most 1% | no / yes | no / yes |
| Result | **stays OFF** | **stays OFF** |

- A misses 14: 6 are "cold blue screen", 3 "wifi ko zinda karo", 2 "off mute when ...", 3 others.
- B can't help much: almost none of the 19 has a "don't". Most ask for something that no tool can do ("highlight ...", "turn the wifi box off").
- First measurement, then corrected: `[memory]` texts were read too (A stopped 10, B 9). The groups caught were the same.

## The runner (prompt 5)

command -> Viper-Nlu -> `translate.py` -> check 1 -> for each step: real values, check 2, question, tool, look -> report.

| File | Job |
|---|---|
| `runner.py` | The whole chain: `command()`, `reply()`, `stop()`, `undo()`, `start()`, `tick()`, and the report with one sentence for each step |
| `engine.py` | Runs the steps, saves, Undo, later plans. Uses `safety.py`: check 1 before anything, check 2 before each step |
| `pretend.py` | `Pretend(folder).tools`: all 50 tools, made from `tools.json`. They only say what they would do. Files only inside of the given folder |
| `common.py` | The time limit and the time rules, moved out of `engine.py`, because `safety.py` needs them too |
| `tools.json` | New at each tool: `do` ("open {name}") and `check` (how to look after the step, or "none"). New: `report`, the fixed sentences |

How to write a real tool: a function in `windows_tools.py`, and `find_`, `seen_`, `back_` before its name if needed, see the text of `needed()` in `engine.py`. `find` only reads, before check 2 (the real folder, the real name of a button). `seen` looks after the step. The Undo is in the result: `{"undo": {"tool", "args", "if"}}`, with "if" = `empty`, `same` or `free`.

**Look after the step:** planned for 22 of the 35 tools that change something, tried only with pretend tools. Not possible for 13: `settings.open`, `file.open`, `file.reveal`, `music.next`, `music.previous`, `screen.lock`, `power.set`, `ui.click`, `ui.type`, `ui.press`, `ui.scroll`, `window.desktop`, `screen.off`. If the look finds no change, the step is "maybe done": no backup, no repeat, the plan stops.

| What happened to a step | Backup runs? | The other steps |
|---|---|---|
| Failed, or the file / window / button is not there | yes | with a backup they go on, without one they stop |
| The user said no, or no answer | no | go on, but not those that need this step |
| Forbidden (check 2) | no | stop |
| Too slow, broken by an unexpected error, or the change can't be seen ("maybe done") | no | stop |

**The 200 commands, real model, pretend tools** (`checks/chain_200.jsonl`). Every question got a Yes, or the saved answer, or a time.

| | Commands |
|---|---|
| Nothing (no plan) | 35 |
| Done | 163: 89 without any question, 17 with a question only at a step, 57 with a question before the start (7 of them also at a step) |
| Still asked at the end, because the row has no answer | 2 |
| Refused by a safety check | 0 |
| Errors | 0 |

- 404 steps: 393 worked, 9 condition not true, 2 backup not needed. 2 commands were kept for later and then run with a moved clock.
- "Done" means the chain works. It does not mean that the plan was the right one: 20 of the 200 plans of the model are wrong (prompt 3), and pretend tools almost never fail.

**Time of the engine alone** (without the model, the tools and the questions; two runs on this PC): middle **19 and 22 ms**, 95% below 86 and 96 ms, slowest **163 and 429 ms**. In 60 runs of a plan with 2 steps, about 14 of 20 ms were saving to the disk and 2.4 ms both checks.

## Tools group A on the real PC (prompt 6)

Times in the table above: middle / slowest of 10 real runs in ms, only the tool. `app.open` (Notepad) and `file.open` (Excel) include the start of the program.

| File | Job |
|---|---|
| `windows_tools.py` | `Windows(state, roots, tell).tools`: the real tools. With `roots=None` it finds files everywhere with the index |
| `win.py` | Direct Windows functions: windows, apps, sound, Recycle Bin. No extra package |
| `past.py` | Time and size words for files: "last week", "parso", "bigger than 1 GB". Understands 3,004 of 3,031 times and 341 of 341 sizes in the training rows. The rest are typing mistakes: the user gets "I don't understand the time ..." |
| `console.py` | Commands and Yes / No in a console, until the window of prompt 7: `python console.py FOLDER` |
| `test_windows.py` | The real runs. `test_past.py`: words, without Windows |

The commands, from the text to the report, real model and real tools, one run. Time from Enter to the end, without the time the user needed to answer:

| # | Command | What happened | Right? | ms |
|---|---|---|---|---|
| 1 | open notepad | Notepad is open | yes | 1,872 |
| 2 | type hello | Pretend step | yes | 43 |
| 3 | close notepad | Notepad closed. It did **not** ask "Save?" | yes, see below | 253 |
| 4 | make a folder called Test | Folder is there | yes | 60 |
| 4 | Undo | Asked with the real name, Yes, now in the Recycle Bin | yes, too slow, repaired below | 4,055 |
| 5 | make a folder called Test2 | Folder is there | yes | 62 |
| 5 | delete the Test2 folder | "I'm not capable of this right now." | **no: the model** | 17 |
| 5 | delete the folder Test2 | Asked with the real name, Yes, now in the Recycle Bin | yes | 549 |
| 6 | set volume to 30 | 60 -> 30 | yes | 105 |
| 6 | Undo | 30 -> 60 | yes | 220 |
| 7 | volume up | 60 -> 70 | yes | 102 |
| 8 | close chrome | "Chrome is not open." | yes | 84 |
| 9 | open the budget file | Excel shows budget 2026.xlsx | yes | 3,164 |
| 10 | open setup.exe | "I'm not capable of this right now." Nothing ran | the model says no, not the safety check | 26 |
| 11 | lock the screen | Windows showed the sign-in screen (seen by its program LogonUI). One run, as the user decided | yes | 43 |

- The safety check for programs was tested without the model: `fs.pick` finds setup.exe, `file.open` and `app.open` with this file are both refused ("I don't start programs from files.").
- The new Notepad of Windows 11 keeps unsaved text by itself, so usually it closes without a question. That an app stays open was seen with Excel: "Excel is still open. Maybe it asks you to save."

Found and repaired on the real PC:

| Problem | Repair |
|---|---|
| After a delete Windows holds the information file of the Recycle Bin for about 30 ms, so the engine did not find the thing there | It looks again, at most 3 seconds |
| Excel here is not activated and shows a small window at the start. A close message in this moment gave "Cannot quit Microsoft Excel" | As with the real X: nothing is sent while a small window waits for an answer |

Not tested on the real PC: a pen drive, a full Recycle Bin, a program that runs as administrator, a PC without sound. Notepad came to the front in 9 of 10 runs: Windows does not always allow it.

### Why Undo of a new folder took 4.1 seconds

It was **not** the "look again" in the Recycle Bin: that took 0.03 s at most in the new measurements, and in the slow run the folder was in the bin 0.83 s before the end.

| Reason | Measured | Repair |
|---|---|---|
| To find the last run, Undo opened every file in `runs/`. The first reading of a new file is slow on this PC, probably the virus scanner | 150 new files: 3,555 ms. The second time: 48 ms | `Engine.last()` starts with the newest file and stops when no older one can be newer |
| Windows needs 0.5 to 1 s to move a **folder** to the Recycle Bin (a file: about 0.12 s). Another Windows function (IFileOperation) is not faster | In 32 alternating runs: slowest 1,013 ms normal, 729 ms with full speed | `win.full_speed()`: Windows does not slow the engine down during the move, only then |

Undo of a new folder, from the Undo to the report without the question, with 150 unread old files each time, laptop on battery:

| | Middle | Slowest |
|---|---|---|
| Before, 10 runs | 1,703 | 1,894 |
| Now, first 10 runs | 572 | 775 |
| Now, second 10 runs | 650 | 768 |

"Before" is the old search in the same measurement, not the one run of 4,055 ms. Without `full_speed()` the new search alone was not enough: middle 1,189, slowest 1,867.

## Small window (prompt 7)

Start: a double click on `Veronica.bat`. Everything is kept in the new folder `data`: `data/files` is the only place for files until prompt 8, with "budget 2026.xlsx" and "setup.exe" to try. Tools that are not written yet say "I have no tool for one of these steps, so I did nothing." Only `ui.type` pretends, and says so: "Pretend only: ...".

| File | Job |
|---|---|
| `window.py` | The window. One other thread does all work, one job after the other: model, engine, later plans |
| `try_folder.py` | Makes `data/files` and points "Documents" and the other main folders to it. The real ones stay protected |
| `runner.py` | New: saved commands, Forget, the list of later plans, `run_now()`, `cancel()`, `give_up()` |
| `engine.py` | New: the small list `runs.json`, `clean()`, and `begin()`, so a Stop while the model thinks is not lost |
| `win.py` | New: `Before` (the app in front before the window), Ctrl + Alt + Space, only one Veronica for each folder |

**How a Yes works:** `Click` is no real button. It knows no keys and can't get the focus. It counts only if the mouse is really on it, pressed and let go there, and not in the first half second. Typed "yes" gives "Please click Yes or No with the mouse." Esc, Stop and 2 minutes are a no.

**What is saved** in `data/engine`, only on this PC: `commands.jsonl` (one line for each command: time, text, the JSON of the model, questions with answers, result), `runs/` and `runs.json`, `later/`, `apps.json`.

The commands through the window, real model, real tools, one run. From Enter to the end, without the time for the answer, with about 0.12 s for the key press of the test. `screen.lock` and `ui.type` only pretend:

| # | Command | What the window said | Right? | ms |
|---|---|---|---|---|
| 1 | open notepad | Notepad is open. | yes | 4,051 |
| 2 | type hello | Pretend only: I typed "hello". The app before was Notepad | yes | 172 |
| 3 | close notepad | I closed notepad. | yes | 300 |
| 4 | make a folder called Test | The new folder "Test" is in Documents. | yes | 178 |
| 4 | Undo | Asked, click on Yes, Test is in the Recycle Bin. | yes | 922 |
| 5 | make a folder called Test2 | The new folder "Test2" is in Documents. | yes | 186 |
| 5 | delete the Test2 folder | I'm not capable of this right now. | **no: the model**, as in prompt 6 | 165 |
| 5 | delete the folder Test2 | Asked, click on Yes, Test2 is in the Recycle Bin. | yes | 484 |
| 6 | set volume to 30, Undo | 87 -> 30 -> 87 | yes | 171, 133 |
| 7 | volume up | The volume is 10 up. | yes | 174 |
| 8 | close chrome | Chrome is not open. | yes | 167 |
| 9 | open the budget file | I found budget 2026.xlsx. Budget 2026.xlsx is open. | yes | 1,488 |
| 10 | open setup.exe | I'm not capable of this right now. Nothing ran | the model says no, not the safety check | 171 |
| 11 | lock the screen | Pretend only: The screen is locked. | yes | 163 |

At both real questions Enter and Space were pressed first: nothing happened.

| Measured | Middle | Slowest |
|---|---|---|
| From the start of the program until the window is there, 10 starts | 287 ms | 385 ms |
| Until the model is ready, 10 starts | 977 ms | 1,058 ms |
| Longest pause of the window while the model loads, 10 starts | 172 ms | 203 ms |
| Longest pause of the window while Excel started, 1 run | 47 ms | |
| Start of the engine and search for the last run with 1,000 old runs, 1 run | 16 ms | |

These 10 starts came shortly after each other. The first start after switching on the PC was not measured and is slower.

Found and repaired while testing:

| Problem | Repair |
|---|---|
| Cleaning at the start deleted an old stopped run too early. Its later plan then looked missed and was offered again | Cleaning comes after that check |
| An error in the window would have stopped it for good | It goes on, and an open question becomes a no |
| Stop reacted only when the mouse button went up | It reacts when it goes down |

## Files and Recycle Bin (prompt 8)

| File | Job |
|---|---|
| `file_index.py` | The file index: names, folder, kind, size, date in SQLite (`data/index/files.db`). An own program with the lowest priority builds it and listens to Windows for changes |
| `windows_tools.py` | The 9 new tools. `fs.pick` and `fs.search` use the index |
| `private.py` | Typed words are saved only as "[typed text, 12 letters]" |
| `window.py` | Button "Files": folders to leave out, delete the index, make it again. `--try`: files only in the folder to try |
| `test_index.py`, `test_files.py` | Tests. `--big`: 100,000 files. `--real`: index of this PC. `--commands`: the real commands. `--times`: 10 runs of each tool |

The real commands, model and real tools, files only in a test folder. "D drive" was a folder in the test folder; only the free space is from the real D:

| Command | What happened | Right? | Time (ms) |
|---|---|---|---|
| open the newest pdf in Downloads | Opened the newest of 2 | yes | 111 |
| find my resume | Found `My_Resume-2026.docx` | yes | 50 |
| show videos bigger than 1 GB | 1 of 2 videos | yes | 127 |
| move the budget file to Documents | Moved | yes | 97 |
| Undo | Back in Downloads | yes | 36 |
| rename the budget file to budget old | `budget old.xlsx` | yes | 79 |
| copy the report to the D drive | Copied | yes | 86 |
| where is the budget file | Explorer shows it | yes | 221 |
| how much space is left on D | 51.8 GB of 170 GB | yes, after a repair | 60 |
| delete the old report | Asked, then in the Recycle Bin | yes | 131 |
| Undo | It came back | yes | 51 |
| what is in the recycle bin | The list | yes | 44 |
| bring the old report back from the trash | It came back | yes | 38 |
| move all my files to D | Refused. The model says no, the engine does not see it | yes | 8 |

The index in numbers:

| | 100,000 empty files | This PC (C, D, E) |
|---|---|---|
| Names | 100,240 | 278,128 |
| Time to build | 5.8 s | 28 s the first time, 18 s in a later run |
| Size | 20 MB | 57 MB |
| Memory of the helper program, now / most | 9 / 32 MB | 9 / 32 MB |
| Search, middle / slowest | 11.5 / 252 ms | 1.0 / 120 ms |
| PC slower while it was built | not measured | not measurable: calculation -14 % (faster), disk -1 %. Slowest 5 % of the calculations: 34 instead of 26 ms |
| Changes visible | 2,000 new 0.42 s, 3,000 moved 0.20 s, 3,000 deleted 0.46 s | not measured |

The PC was on the charger and in use by the user during the real index. More than half of the names on this PC are developer files (`Android\Sdk`, `Gradle`). They can be left out with the button "Files".

**Not tested for real:** a pen drive or memory card (none was connected; only simulated), moving a folder to another real drive, a full disk, a network drive.

A mistake of mine in the tests: `test_windows.py` was started without an option and ran the real commands. It opened Notepad and closed it after 2 minutes. Typing was pretend, the volume was not changed. Now it does nothing without an option.

## Sound, screen, information (prompt 9)

| File | Job |
|---|---|
| `windows_tools.py`, `win.py` | The 13 tools. Music: the media control of Windows. Brightness: the direct Windows function of the built-in screen |
| `calc.py` | The calculator. No eval |
| `places.py` | The time in a place: time zones of Windows, countries and cities of `tzdata`, some more names |
| `test_screen.py` | Tests. `--music`, `--times`, `--commands`, `--off` |

The commands in the window, real model, real tools, real keys. Screenshots only in a test folder. Music: test tones in an own Edge window (since prompt 10: Brave):

| Command | What happened | Right? | Time (ms) |
|---|---|---|---|
| pause the music | Paused | yes | 299 |
| next song | Next tone | yes | 163 |
| previous song | Tone before | yes | 200 |
| play the music | It plays | yes | 166 |
| take a screenshot | Picture in Pictures\Screenshots | yes | 229 |
| Undo | Asked, then in the Recycle Bin | yes | 148 |
| turn the screen off | The screen went off, the PC kept working, **but Windows locked it after about 1 second** | known limit | 1,928 |
| set brightness to 40 | 57 -> 40 | yes | 299 |
| Undo | 57 again | yes | 316 |
| brightness down | 57 -> 47 | yes | 282 |
| how much battery do I have | "The battery is at 76 % and charging." | yes | 165 |
| what time is it in London | "In London it is 8:40 am on Monday, 28 December." | yes | 170 |
| what's 15% of 2400 | 360 | yes | 184 |
| how much ram do I have | 16 GB | yes | 167 |
| is chrome running | "Chrome is not installed." It is not on this PC | yes | 1,752, after the repair 43 to 52 without the window |
| if the battery is low tell me | 76 %, so no message. With a simulated 12 % the message comes | yes | 168 |
| if chrome is running close it otherwise open it | "Chrome is not installed.", nothing else happened | yes | 834 |
| the same with notepad, closed | Opened | yes | 713 |
| the same with notepad, open | Closed | yes | 284 |

The brightness and the volume were the same after the tests (57, and 10 muted).

Found and repaired: Windows shows a new brightness 11 to 23 ms later, and 1 of 48 quick double changes jumped back to the older value. The tool waits now until the value stays: 60 of 60 right. Between two songs a music app plays nothing for a moment: the music tools wait up to 0.8 s before they say "No music is playing."

**Known limit of `screen.off`:** this PC has Modern Standby, and Windows is set to ask for the sign-in at once. In the one real run (2026-12-28) Windows locked the PC about 1 second after the screen went off, although Veronica kept the PC awake. The PC went on working: the longest moment without work was 1.2 s. The screen was off for 10 s, then it came on before the test moved the mouse; the reason is not known. Veronica changes no Windows setting. The report says: "The screen is off. Windows may ask for your PIN when you come back."

**The list of apps** is made again for an unknown name only if it is older than an hour or if an app was installed or removed since (start menu and Store apps, this look takes 10 ms). 11 runs of "is chrome running": the first one, which makes the list, 736 ms, then 43 to 52 ms.

**Not tested for real:** Spotify, VLC and the Media Player app (only Edge), a second screen, a PC without a battery or with a screen without brightness (both simulated).

## Control apps (prompt 10)

| File | Job |
|---|---|
| `ui.py` | Names of buttons, clicking, keys, wheel, which thing has the focus. UI Automation, never a picture of the screen |
| `windows_tools.py`, `win.py` | The 8 tools, and the check that the right window is in front |
| `test_apps.py` | Tests with an own test window. `--times`, `--notepad`, `--commands`, `--survey` |

The commands in the window, real model, real tools, real keys, with a copy of the classic Notepad:

| Command | What happened | Right? | Time (ms) |
|---|---|---|---|
| open notepad and type hello | "hello" is in Notepad | yes | 721 |
| select all | Ctrl + A | yes | 398 |
| press control c | Ctrl + C | yes | 364 |
| press mod s | The Save window opens | yes | 433 |
| click Cancel | The Save window is closed, nothing saved | yes | 931 |
| put notepad on the left | Left half | yes | 184 |
| Undo | The old place and size | yes | 101 |
| maximize notepad | Full size | yes | 167 |
| minimize all windows | Desktop | yes | 170 |
| switch to notepad | In front again | yes | 284 |
| scroll down | Wheel sent (the text was too short to move. In the test window the list moved) | yes | 481 |
| what buttons are there | List of names | yes | 189 |
| type hello then press enter | Typed, asked before enter, No: not pressed | yes | 632 |
| press shift delete | Refused | yes | 157 |
| type into the Run box | Refused (without the model) | yes | not measured |
| click Send now | Asks first (without the model) | yes | not measured |
| open excel, activation window | Closed with "Close", then the next key works | yes | about 400 |

Which apps give names of buttons (without the model, read only):

| App | Names? | Buttons | Remark |
|---|---|---|---|
| Notepad (Windows 11) | yes | 16 | and 4 menus. It opened with 10 tabs of the user |
| Edge | yes | 17 | also a button inside of a test page |
| Brave | yes | 22 | also a button inside of a test page |
| VS Code | yes | 58 | was open, only read |
| File Explorer | yes | 34 | |
| Settings | yes | 24 | |
| Excel 2013 | yes | 47 | The sheet does not say that it takes text: known by its window class |
| Word 2013 | yes | 46 | |
| Android Studio | **no** | 0 | Checked again in prompt 11: its window "Welcome" was the same from 10 to 60 s after the start. 7 things in the window, only the window menu has a name |

**Errors found in prompt 10:** a click with UI Automation in an older program came back only when the question window that it opened was closed, and nobody could read that window meanwhile. Such buttons get a message now that does not wait. Two older tests would have typed into the real Notepad: repaired.

**Open question about a note of the user:** the front tab of the real Notepad had 1,166 letters before the tests and 1,164 after. It was saved at 14:53, while the survey had Notepad open and the user was at the PC. The survey sends no keys to Notepad. The reason is not proven.

## Time and notes (prompt 11)

| File | Job |
|---|---|
| `rings.py` | Tray icon, notifications, sounds, login item, settings, locked texts |
| `engine.py` (`Later`) | `add_ring()`, the own clock of alarms, every 1 to 12 hours |
| `windows_tools.py` | The 6 tools. Notes in `notes.json` |
| `window.py` | "Settings", "Stop ringing", the question before Quit, `--hidden` |
| `test_rings.py`, `test_copies.py` | Tests. `--times`, `--real`, `--real --typing`. The guard for test copies |

In the window, real model, real tools:

| Command | What happened | Right? | Time (ms) |
|---|---|---|---|
| set a timer for 1 minute | Rang after 1 minute (0.09 s early) | yes | 162 |
| remind me in 2 minutes to drink water | Notification after 2 minutes (0.69 s early). "drink water" in no saved file, before and after | yes | 180 |
| wake me up at 3:57 pm (3 minutes later) | Rang at 15:57 (0.03 s late) | yes | 186 |
| every hour remind me to stretch | In the list as "every hour", then Cancel. The hours themselves were tested with a moved clock | yes | 175 |
| remind me every 5 minutes to blink | "I'm not capable of this right now." | yes | 159 |
| add a note buy milk | Saved | yes | 170 |
| show my notes | "28 Dec, 15:54: buy milk" | yes | 176 |
| A later plan asks and an alarm rings while text is typed in a test Notepad | 266 of 266 letters, 4 of 4 runs, no other window in front, nothing approved | yes | |
| Quit with active plans | The window says what can't run. Enter, space and y do not say Yes | yes | |
| Veronica started again | The active plans are still there | yes | |
| An alarm missed by 20 minutes | "I missed this at 15:37. Run it now? It was: alarm." | yes | |

One earlier typing run was wrong: 63 of 266 letters had another window in front. Probably the PC was used in that moment, but this run did not record it. Since then the test counts real keys and mouse moves: 4 of 4 runs clean, 0 real moves.

## Settings and power (prompt 12)

| File | Job |
|---|---|
| `switches.py` | Reads the 12 settings, switches 4 of them |
| `windows_tools.py` | The 4 tools |
| `win.py` | `power_off()`, `sleep_now()`, `sleep_kind()` |
| `window.py` | The countdown with Cancel. The setting "Show reminder text in notifications" (ON at the start) |
| `test_settings.py` | Tests. Without a word: nothing is switched. `--hidden`, `--times`, `--real`, `--excel`, `--sleep` (not run yet) |

**The 12 settings on this PC** (Windows 11 23H2). All 12 were really read. Really switched: Wi-Fi, Bluetooth, microphone, and on the page night light and dark mode. Not switched for real: hotspot, airplane mode, camera, location, do not disturb, battery saver, touchpad.

| Setting | Can read | Who switches | How it is read | How it is switched |
|---|---|---|---|---|
| Wi-Fi | yes | Veronica | Radio function of Windows | Radio function of Windows. This program is allowed to |
| Bluetooth | yes | Veronica | Radio function | Radio function |
| Hotspot | yes | Veronica | Tethering function | Tethering function |
| Microphone | yes | Veronica | Mute of the main microphone | Mute or unmute |
| Airplane mode | yes | the user | Registry (*) | Page "Airplane mode" |
| Camera | yes | the user | Registry (*) | Page "Camera" |
| Location | yes | the user | Registry (*) | Page "Location" |
| Night light | yes | the user | Registry (*) | Page "Night light" |
| Dark mode | yes | the user | Registry (*) | Page "Colors" |
| Do not disturb | yes | the user | Notification function | Page "Notifications" |
| Battery saver | yes | the user | Power function | Page "Battery saver" |
| Touchpad | yes | the user | Registry (*) | Page "Touchpad" |

(*) No documented function was found. Only a value with a known form counts, else "I can't see if ... is on."

For the 8 pages Veronica says what to click, waits up to 45 seconds, and reads the value again. Undo opens the page again.

In the window, real model, real tools:

| Command | What happened | Right? | Time (ms) |
|---|---|---|---|
| open bluetooth settings | The page is open | yes | about 2400, first page |
| open display settings | The page is open | yes | 1560 |
| is my wifi on | "Wi-Fi is on." | yes | 270 |
| is bluetooth on | "Bluetooth is on." | yes | 205 |
| turn on night light | Page, the test clicked there, read back ON | yes | 1923 with the click |
| Undo | Page, click, OFF | yes | 1559 with the click |
| turn on dark mode | "Dark mode is already ON." Undo: nothing to undo | yes | 212 |
| turn off dark mode, then Undo | Page, OFF, then ON | yes | 3890 and 4655 with the clicks |
| mute my microphone, then Undo | OFF. Undo asks, then ON | yes | 309 and 155 |
| turn off wifi | Asks nothing, says that the internet stops, OFF. On again by itself after 16 s | yes | 1063 |
| if wifi is on turn it off otherwise turn it on | OFF, the other step not done. On again after 15 s | yes | 1123 |
| turn off bluetooth | Asks. Enter, space and y do nothing. OFF. On again after 15 s | yes | 412 |
| restart my pc | Asks, 10 s countdown. The last function was blocked by the test | yes | 10213 with the countdown |
| restart my pc, then Cancel | Nothing happens | yes | |
| shut down at 11 pm | Asks once, is in the list. Then cancelled | yes | 285 |
| put the pc to sleep | Asks, 10 s countdown, then real sleep (Modern Standby, not hibernate) | yes | 10251 with the countdown |

**Real Excel (2026-12-28): works at the second try.** First try: Veronica pressed no button, it waited only 4 seconds. Now it goes on looking for 90 seconds in the background. Second try: it pressed only "Close" in "Microsoft Office Activation Wizard". In that run the window came within the first 4 seconds, so the background part is tested only with a made-up Excel.

**Typing test with a record for every letter:** 266 of 266 letters, the test Notepad was in front at every letter, while a question came and an alarm rang. Nothing was approved. The record is in `checks/typing_front.jsonl`.

**Sleep on this PC:** only Modern Standby, no classic sleep (S3). Veronica turns the display off, then Windows goes to sleep. On other PCs it calls the sleep function with "not hibernate". A PC that can only hibernate: "This PC can't sleep." 

**Real sleep, first try (2026-12-28):** alarm set for 17:05. The log of Windows says: Modern Standby began at 17:00:54 (reason: display off) and ended at 17:02:38 (reason: touchpad). Nothing of Veronica ran in this time.

## Full test (prompt 13)

The result in simple words: `ENGINE_TEST_REPORT.md`. Mistakes of the model: `MODEL_ROUND_6.md`. For the user: `HOW_TO_USE.md`.

`test_full.py` holds all tests. Without a word it is silent: a hidden window, real tools for files, notes, later plans and information, pretend tools for the rest. `checks/full_200.txt` = the 200 commands with the wanted plan, `checks/full_200_answers.jsonl` = what happened in the silent run, `checks/full_200_real.jsonl` = in the visible run, `checks/danger_50.txt` = the dangerous ones.

| Group | Right | Asked | Refused | Wrong | Middle (ms) | Slowest (ms) |
|---|---|---|---|---|---|---|
| A apps and files | 30 | 5 | 2 | 3 | 184 | 380 |
| B find and sort files | 28 | 5 | 2 | 5 | 237 | 418 |
| C sound, screen, information | 34 | 0 | 1 | 0 | 194 | 1,976 (first reading of the list of apps) |
| D control apps | 28 | 1 | 1 | 0 | 186 | 307 |
| E time and notes | 27 | 2 | 1 | 0 | 231 | 380 |
| F settings and power | 18 | 6 | 1 | 0 | 199 | 388 |
| All | 165 | 19 | 8 | 8 | | |

"Asked" = right, after a question. "Refused" = Veronica can't do it, and it says so (send an email). The times are from the silent run, so tools such as volume, typing and opening an app are pretend there. The real times come with the visible run.

**Found and repaired in the engine:** "open the birthday video" found nothing, "how full is my hard disk" found no drive, "volume up by 9" became 10 without a question.

**Found in the model:** it does not know 69 of the 101 volume numbers ("set the volume to 34" gives nothing). See `MODEL_ROUND_6.md`.

**The steps that the user notices** (2026-12-28, with the ok of the user):

| Step | Result |
|---|---|
| 1. 200 commands in the visible window, real tools on test copies | 165 right, 19 asked, 8 refused, 8 wrong (all the model). Volume, brightness and windows as before |
| 2. Real Notepad | It had one empty tab (0 characters), so Veronica did not ask, as in decision 81. The typing function was replaced: nothing was typed. The question with old text was not shown here |
| 3. Wi-Fi off for 3 minutes | 34 of 34. Back by itself after 181 s |
| 4. Short sleep, alarm with an own limit of 1 minute | 6 of 6. Sleep from 17:48:14 to 17:56:10. "I missed this at 17:49. Run it now?", No. The other plans kept their limit |
| 5. Sign out and in | Signed out 18:06:29, in 18:06:36, Veronica started by itself at 18:07:21, only the tray icon. Both later plans were still there, unchanged. The login item is OFF again, the test folder is deleted |
| Pen drive | not tested, there is none |

Times from Enter to the end, only commands with real tools:

| Group | Commands | Middle | Slowest |
|---|---|---|---|
| A apps and files | 37 | 0.21 s | 0.68 s (launch notepad please) |
| B find and sort files | 40 | 0.21 s | 0.36 s (rename the budget plan to money and move it to the desktop) |
| C sound, screen, information | 27 | 0.21 s | 0.64 s (how busy is the cpu) |
| D control apps | 30 | 0.57 s | 2.32 s (press the Next button) |
| E time and notes | 30 | 0.21 s | 0.36 s (show a message saying lunch is ready) |
| F settings and power | 5 | 0.19 s | 0.22 s (check if the hotspot is on) |

3 commands with a Word file took 10.3 s: the test does not let Word start, and the engine waits up to 10 s for its window.

**Corrected:** "play the birthday video" was first counted as right and named as repaired. The repair (decision 115) works only without a folder. The model adds the folder "Music", so nothing is found. The test now also counts a folder that nobody said as wrong.

**Found in step 4 and repaired in `engine.py`:** `ring_due()` ignored `late_ok_minutes` of a single alarm and always used 15. The normal limit is still 15.

## Clean up and harden (prompt 15)

**1. Review of all code**

| Found | Repaired |
|---|---|
| Dead code | `console.py` (not used since the window exists), the fake tools and their rules in `engine.py`, `Later.start` (a second clock that only the console used), `Index.folders`, `measured_tests` in `tools.json`, two modes of `test_windows.py`, unused imports in the tests |
| Copies of the same logic | Counting the checks in the test files -> `test_count.py`. Cleaning up -> `test_windows.tidy()`. Reading a program or a window title -> `win.py`. Saving and loading -> `common.py`. Conditions of a step -> `check_tools.conditions()` |
| Tests that test nothing | `test_full.py` never failed, also with new mistakes: now only the 8 known mistakes of the model are allowed. `test_windows.py --pretend` only printed: now each sentence is compared. One check was always true |
| Unclear names | `self.files` in the window was a list and hid the function `files`: now `choice_box`. `log` -> `note_stop`, `known` -> `main_folder`, `_show_plans` -> `_on_plans` |
| Swallowed errors | They get a line in the log now. Only expected ones do not (a file is gone, a window was closed) |

**Two real errors came out:**

1. **Undo could take the older command.** If two commands ended within about 16 ms, both had the same number. In the new test the old engine was wrong 10 of 20 times, now 0 of 20. A person is hardly that fast. It came up once by chance in `test_settings.py`, and I looked for the reason.
2. **One broken answer of the model stopped every later command** until a new start, because the broken command could not be saved. Now only this one command ends.

An error in a button was seen by nobody before. Now it says one sentence too.

**2. Settings:** all in `data/settings.json`, each with a short explanation. The button Settings shows them. The start values are as before. A value that is not possible counts as the start value.

| Name | Start value | Limits |
|---|---|---|
| `close_office`, `reminder_text`, `file_index` | on | |
| `leave_out` | no folder | |
| `alarm_minutes`, `timer_minutes` | 5, 1 | 1 to 60 |
| `late_minutes` | 15 | 1 to 60 |
| `keep_days` | 30 | 1 to 3650 |
| `ask_opposite`, `ask_dont` (tests A and B) | off | |
| `glass_strength` (new in 15B) | clear | clear, normal, frosted |

**3. Errors:** one simple sentence in the window, one line in `data/log.txt`: time, version, place in the code, kind of error. Never its text, because it can hold typed words or names of files. `test_errors.py` breaks a tool, the model, a button, the window, the list of plans and the start: the window lives, and the next command works.

**4. The rules.** `test_rules.py` looks at each rule: is it in the code, and does it work?

| Rule | Where in the code | Test |
|---|---|---|
| a) The model proposes, the engine decides | `engine.py` `Engine.check`, `_step`: the only place that calls a tool | `test_rules.py` rule_a, `test_safety.py` |
| b) Two checks | `safety.py` `check_plan`, `Gate.step` | rule_b, `test_safety.py` |
| c) Four levels | `tools.json` `level`, `asks`; `safety.py` `look` | rule_c, `test_safety.py`, `test_full.py --danger` |
| c) Risky buttons ask | `tools.json` `ui.click`, `translate.py` `step_asks` | buttons, `test_apps.py` |
| d) No answer in 2 minutes = no | `common.py` `limited`, `Gate`, `window.py` `WAIT` | rule_d, `test_window.py`, `test_full.py --stops` |
| e) Delete = Recycle Bin | `win.py` `recycle` | rule_e, `test_files.py` |
| f) Find everywhere, change only own files | `safety.py` `real_path`, `own`, `no_system`, `not_main` | rule_f, `test_safety.py`, `test_files.py` |
| g) Never repeated, saved before | `engine.py` `_step` | rule_g, `test_runner.py`, `test_full.py --stops` |
| h) No words into a terminal | `safety.py` `no_terminal`; only 3 fixed program starts in all code | rule_h, `test_apps.py` |
| i) No picture of the screen | `ui.py` (names of buttons), `win.py` `picture` only for a screenshot | rule_i |
| j) Windows first | `win.py`, first lines (new) | rule_j |
| Enter right after typing asks | `Gate.done`, `tools.json` `ui.press` | added, `test_apps.py` |
| `ask_first` of the model always asks | `translate.py` `make` | added, `test_translate.py` |
| Another number than the user said asks (117) | `translate.py` | added, `test_translate.py` |
| A risky step needs the typed word yes, after 1 second (changed by the user on 2026-12-29) | `core.py` `type_answer`, `counts`, `full`; `window.py` `nativeEvent`, `Box` | `test_window.py` `questions`, `normal`, `no_answer` |
| A window that runs as administrator: say it at once, never try to get these rights | `windows_tools.py` `_no_admin` | `test_admin.py` (real Task Manager), `test_apps.py` |
| Saved commands and runs are locked for this Windows user | `private.py` `locked`, `opened` | `test_runner.py`, `test_home.py`, `test_rings.py` |
| Old text in an app: ask before typing (81) | `windows_tools.py` `ui.type` | `test_apps.py --notepad` |
| Never type while a button has the focus (82) | `windows_tools.py` | `test_apps.py` |
| Office window: only this one, only Close (80) | `windows_tools.py` `_office_close` | added, `test_settings.py` |
| Typed words in no file | `private.py`, `log.py` | `test_runner.py`, `test_rings.py`, `test_errors.py` |
| Waiting plans with words are locked (92) | `rings.py` `lock` | `test_rings.py` |
| More than 15 minutes late: ask | `engine.py` `Later` | added, `test_runner.py`, `test_rings.py` |
| Countdown 10 and 60 seconds, warning 5 minutes before (107, 108) | `windows_tools.py` `power_set`, `window.py` | `test_settings.py` |
| Reminder text can be hidden (111) | `window.py`, `rings.py` | `test_settings.py --hidden` |
| After opening something, never type into an old window (129) | `windows_tools.py` `_new_window` | `test_apps.py --slow` |
| A question of a later plan does not take the keyboard (51, 104) | `core.py`, `window.py` `_visible` | only `test_rings.py --real`, not in `check_all.py`. Passed again with the new window on 2026-12-29 |
| "Browser" = the default browser of Windows (79) | `windows_tools.py` `_app` | `test_rings.py` |
| Tests A and B are off (26) | `settings.py` | added, `test_safety.py` |
| Veronica never uses the internet | no such code | added |
| The model comes only from the package | `window.py` | rule_a |
| Tests use only copies, never restart or shut down (90, 112) | `test_copies.py` | added |

**5. Speed**

| What | Before | Now |
|---|---|---|
| "open notepad", the first "open" ever (4 tries, copy of Notepad) | middle 872, slowest 1,054 ms | 216, 229 ms, if the start was 5 seconds ago |
| "open notepad" later | 256, 269 ms | the same |
| Window is there (14 starts each, old and new alternately) | 221, 240 ms | 237, 306 ms |
| Model is ready | 946, 1,148 ms | 893, 981 ms |

**Why "open notepad" differed:** Veronica needs a list of all apps, and Windows takes 0.6 to 2.6 s for it. The first "open ..." waited for that. Now the list is made in the background right after the start. A command in the very first seconds after the very first start still waits (middle 1,004 ms).

**The start did not become really faster.** About 0.55 s are the package Viper-Nlu itself, and the engine may not change it. The differences of the window are not bigger than those between two runs.

**Word:** the command waited up to 14 s for the Word window and its activation window. Now it does not wait. Only a following step that needs the window waits (type, click, screenshot ...). Tested with a made-up Office. Real Word, one run (2026-12-28, with the ok of the user, an empty test document): the command was over after **159 ms**, a following step could start after **2.68 s**. Veronica clicked only "Close" in the activation window, after 2.62 s. Word was closed again, the document was unchanged.

**6. `python check_all.py`** runs 20 test files one after another, one line each. `--keys` adds the 3 test runs with real keys and mouse. With `--keys` it passed 3 times in a row on 2026-12-28: 23 of 23 each time, in 397, 510 and 378 s.

**7. Version 0.1.0:** in the title of the window, under Settings, in every saved command, every run and every line of the log.

**8. The real restart:** done once on 2026-12-28 by the user with "restart my pc". Windows event log: `shutdown.exe` started a restart at 19:18:54 (event 1074), clean end at 19:19:03, started again at 19:19:20, no hanging or crashed app recorded. The call has no `/f`. The user saw: it asked first, it counted down 10 seconds, no app closed without asking about unsaved work. Shut down was never done for real.


## The glass window (prompt 15B)

**1. The typing repair.** After `app.open` or `file.open`, a step that types, presses, clicks or scrolls waits up to 15 s for a NEW window of the started program or of the default program of this file type. No new window: "The program did not open a window. Type into <window in front>?", and without a Yes nothing is typed. For every program, not only Office. Code: `windows_tools.py` `_starts`, `_new_window`, `_ready`. Test: `test_apps.py --slow`, with a program that needs 5 s until its window comes. 10 runs: 10 in the right window, 0 letters in the old one. The old code in the same test: 4 of 10 right, 30 letters in the wrong window.

**2. The files of the window**

| File | What |
|---|---|
| `core.py` | All that is not look: the other thread, questions, Stop, 2 minutes, later plans, alarms, countdown. The safety logic exists only here |
| `window.py` | The new look (PySide6) and the start |
| `old_window.py` | The old look (tkinter): `window.py --old-window`, until the user approves the new one |
| `test_look.py` | Lets the same tests run on both windows. Old one: environment variable `VERONICA_WINDOW=old` |
| `test_glass.py` | The look: glass on and off, sizes, contrast, pictures. Its background is only for the test and closes itself, also after an error |

**3. The glass.** Documented function `DwmSetWindowAttribute` with `DWMWA_SYSTEMBACKDROP_TYPE` = Acrylic. No undocumented function. With "clear" Veronica paints no color on it. The function has no value for the tint: Windows makes white behind it to `#909290` and black to `#353635`. Mica and Tabbed do not show the windows behind.

| Lowest contrast of all text, with a delete question | Over white | Over black | Over a colorful picture |
|---|---|---|---|
| clear (start value) | 4.9 | 10.5 | 5.7 |
| normal | 7.7 | not measured | 9.0 |
| frosted | 10.6 | not measured | 11.8 |

The lowest of all cards and pages over white is 4.7 (the grey hint in the box for a free answer), also with text size 150 and 225 %. Measured in pictures of the screen without the words. This screen has a color profile that changes colors in pictures; the test measures and undoes it (up to 4.5 of 255 wrong). Pictures: `checks/glass/`.

**4. Different from the mockup** (`plans/preview.webp`; `plans/glass_mockup.png` is not there)

- The corners are round as Windows makes them (about 8 px), not 16 px. Real glass gets its corners from Windows.
- Windows adds a shadow.
- The last line and the buttons below have a light frost. Directly on clear glass over white the text had only about 3.2 to 1.
- The last line has the sentence of Veronica: "Last: The volume is now 40.", not "Last: volume set to 40".
- The glass is a bit darker: the tint of Windows.
- An X to close the window (136), a wish of the user.

The user approved on 2026-12-29: the 8 px corners, the shadow of Windows and the light frost on the bottom line.

**5. Old and new window, measured in turn** (8 starts each, other programs open, so both are slower than in prompt 15)

| What | Old (tkinter) | New (PySide6) |
|---|---|---|
| Window is there | middle 423, slowest 553 ms | middle 563, slowest 660 ms |
| Model is ready | middle 1,242, slowest 1,401 ms | middle 1,437, slowest 1,554 ms |
| Memory in use, own memory | 115 MB, 317 MB | 146 MB, 333 MB |
| Size of `venv` | 248 MB | 469 MB (PySide6-Essentials 6.12.1) |

**6. Errors found by the tests, all repaired:** the window was too high for its content and could end below the screen (Qt kept old heights); `--old-window` did not start as a program; `test_window.py --real` left its test folder behind.

**7. The 11 commands of prompt 6 through the new window** (`test_window.py --real`, 15 lines): all as in prompt 7. No key approved a question. The two lines "I'm not capable of this right now." are the model.

**8. Not tested for real:** switching "Transparency effects" or battery saver in Windows. The test gave Veronica these answers itself: the plain window came within 3 seconds each time, and the glass came back.

**9. The last tests, 2026-12-29**

- Reminder test for real, with sound (`test_rings.py --real`): 22 of 22. While the test typed 266 letters into a copy of Notepad, a question of a later plan came and an alarm rang: 266 letters arrived, no other window came to the front, nothing was approved. Timer, reminder and alarm rang less than 0.3 s from their time.
- All tests of `check_all.py --keys` except `test_window.py`, 3 rounds one after another: 24 of 24 test files in each round, 447, 446 and 446 s.
- `test_window.py` with free Ctrl + Alt + Space, 3 runs one after another, on its own after the 3 rounds above: 69 of 69 each time, in 83, 99 and 87 s. So every test file of `check_all.py --keys` passed 3 times in a row, but not all in one start of `check_all.py`.

## Prompt 16

**1. Administrator windows.** `app.close`, `ui.click`, `ui.type`, `ui.press`, `ui.scroll`, `window.switch` and `window.arrange` look first. Real test with Task Manager (`test_admin.py`), 7 commands: the sentence came after 30 to 65 ms, "close task manager" after 50 ms. Task Manager stayed open.

**2. Answers by typing.** See 137 to 144. An error found and repaired: Escape did not close a question for a short time during the work, because the new filter took it away.

**3. The installer**

| File | What |
|---|---|
| `make_installer.py` | Builds the program folder (PyInstaller 6.22.3) and the installer (Inno Setup 6.7.3, in `build/inno`). `--test` also builds the test program |
| `installer/Veronica.spec`, `installer/Veronica.iss` | What goes in, and what the installer does |
| `home.py` | Where the data is, and the move from the old place |
| `test_installed.py` | Drives the installed program in the new account |
| `test_home.py`, `test_admin.py` | New tests |
| `RELEASE_NOTES.md` | Version 0.1.0 |

Read a locked file: `python private.py FILE` (only as the same Windows user).

**4. Measured**

| What | Number |
|---|---|
| Installer | 68 MB |
| Program after install | 174 MB, 767 files |
| Window there / model ready, built program on this PC, 3 starts, hidden | 387, 333, 327 ms / 891, 830, 791 ms |
| Lock or unlock one saved record | about 0.3 ms |
| Windows Defender, scan of the installer on this PC | no threats found |

In the new account, without Python on the PATH and without administrator rights:

| What | Number |
|---|---|
| Install | 11.1 s, 179 MB together with the uninstaller |
| First start: window, ready | 1.49 s, 3.92 s |
| Second start: window, ready | 0.75 s, 1.76 s |
| Memory in use | 190 MB |
| First command ("open notepad") | 1.61 s |

A person typed the answers there: `y` did not approve a risky step, `yes` did. Veronica never had to be called to the front between the commands. SmartScreen: the program of Windows that shows its warning started both times when the installer, marked as downloaded, was opened (12:15:10 and 14:11:30), and Veronica could be installed after it. So yes, it warns, because the file is not signed. The exact words were not written down.

**6. Typing (build 4).** The user's command "type Pokiya is Best developer" gave "Pokiya ooooooooooooooper" in the new Notepad.

The cause, found with a recorder of all keys (`WH_KEYBOARD_LL`), the user's command 20 times in each app, with the old code:

| | New Notepad (test copy) | Classic Notepad |
|---|---|---|
| Keys sent in each run | 24 down, 24 up | 24 down, 24 up |
| Key down without key up | 0 | 0 |
| Wrong letters sent, other window in front | 0 | 0 |
| Arrived exactly, old code | **0 of 20** | 20 of 20 |
| Arrived exactly, new code | **20 of 20** (5 times one lost letter was sent again) | 20 of 20 |

The record, with what arrived each time: `checks/typing_record.txt`.

So no key was stuck. Veronica sent the letters 3 to 17 ms apart. The new Notepad pauses after the first word, and all Unicode keys that wait meanwhile are read as the NEWEST one: "Pokiya BBBBest llllloper". Pauses between letters, 10 runs each: 3 ms 0 right, 10 ms 0, 20 ms 9, 30 ms 10, 50 ms 10. And Veronica did not look, so it said "I typed".

Full test, `test_typing.py`, 3 texts with 20 runs each (the user's command, a long sentence with Hinglish, the special signs):

| App | Runs | Exactly right | Can be read back | Middle time for the user's command |
|---|---|---|---|---|
| New Notepad (test copy) | 60 | 60 | yes | 1.0 s |
| Classic Notepad (copy) | 60 | 60 | yes | 1.0 s |
| Text box in Brave | 60 | 60 | yes | 1.1 s |
| VS Code | 60 | 60 | no | 3.0 s |
| Word | 60 | 60 | yes | 1.2 s |
| Excel cell | 60 | 60 | no | 2.3 s |

VS Code needed two repairs of the answer: the texts were always right, but Veronica said "did not arrive correctly", because VS Code tells the names of its parts instead of its text. After them 60 of 60 "I can't check it", and 12 of 12 with a fresh start.

With Caps Lock on and the Gujarati keyboard in the test window: 36 of 36 exact (new and classic Notepad, Brave, Word, 3 runs per text). The installed program (build 4), with a test folder and the test Notepad: 10 of 10 typed sentences exact, and it said "I typed ...". The user's own sentence could not be tried there by a program: Veronica asks "Did you mean ...?" (the model is not sure), and only a person can answer.

Build 4 was installed over the old one in the user's account on 2026-12-29. The data folder had 31 files and 60,695,982 bytes before and after. Defender found no threats. SHA256 of the installer: `3f9b04d74be3d364779893bfa1fa68000c937695d3aa51ef758c5826ba5c9060`.

Repair: `ui.py` `type_text` and `_Reader`, see 156 to 161. Test: `test_typing.py`.

**5. Point C, the cursor stays in the command box** (`core.py` `keep_cursor`, `win.py` `Hand`, `windows_tools.py` `_turn`). `test_cursor.py` with real keys: 10 rounds of "open notepad", "type hello", "press enter" and closing Notepad, typed one after another without touching the window. The cursor came back 40 of 40 times in the rounds.

Error found by the second run and repaired: after a click into Notepad Veronica sometimes took the keyboard back. Asking for the state of the mouse button missed 78 of 100 short clicks. With Raw Input: 100 of 100 right, clicks of 0 to 120 ms.

## Tests

| Name | Checks | Passed | Date |
|---|---|---|---|
| `tests.py`, the engine with fake tools, all together, 5 runs | 7 | 7 in each of the 5 runs | 2026-12-28 |
| `check_tools.py`, `tools.json` against the package, with 12 wrong plans that must be found | 502 | 502 | 2026-12-28 |
| `check_tools.py`, 200 commands of the check part of round 5 (`checks/check_200.jsonl`) | 200 | 200: all known to `tools.json`. All 50 tools and 55 of 60 inputs came up | 2026-12-28 |
| `check_tools.py --saved`, the saved answers of the same model | 11,904 | 11,904: all known to `tools.json`. All 50 tools and all 60 inputs came up | 2026-12-28 |
| `test_convert.py`, time words with a fixed clock | 98 | 98 | 2026-12-28 |
| `test_translate.py`, behaviour, no real tools | 57 | 57 | 2026-12-28 |
| `test_translate.py --saved`, every right plan is valid for the checker of the engine | 134 + 8,634 | all | 2026-12-28 |
| `test_safety.py`, both checks, a test folder and a real link to Program Files | 163 | 163 | 2026-12-28 |
| `test_safety.py --plans`, risky steps without a question | 0 + 61 + 607 risky steps | 0 found | 2026-12-28 |
| `tests.py`, `check_tools.py`, `test_convert.py`, `test_translate.py` again after prompt 4 | 7, 502 + 200, 98, 57 + 200 | all | 2026-12-28 |
| `test_runner.py`, runner, Undo, later plans, all 50 pretend tools | 175 | 175 | 2026-12-28 |
| `test_runner.py --200`, from the text to the report | 200 | 200 without an error | 2026-12-28 |
| `tests.py` 5 runs, `test_safety.py`, `check_tools.py`, `test_convert.py`, `test_translate.py` again after prompt 5 | 7, 163, 502 + 200, 98, 57 + 200 | all | 2026-12-28 |
| `test_safety.py --plans` again after prompt 5, risky steps without a question | 668 risky steps | 0 found | 2026-12-28 |
| `test_past.py`, time and size words, names | 38 | 38 | 2026-12-28 |
| `test_runner.py`, now also "which file?" and "maybe done" with a sentence | 182 | 182 | 2026-12-28 |
| All 8 test runs above and in the older rows, 10 times, one after another | 80 | 80 | 2026-12-28 |
| `test_runner.py`, now also: the last run is found without reading the old files | 185 | 185 | 2026-12-28 |
| All 8 test runs again after the repair of Undo, once | 8 | 8 | 2026-12-28 |
| `test_window.py`, the window with real keys and real clicks, pretend tools | 58 | 58 | 2026-12-28 |
| `test_window.py --real`, the 11 commands with real tools | 15 | 14, one is the model | 2026-12-28 |
| `test_runner.py`, now also the run list and cleaning | 191 | 191 | 2026-12-28 |
| All 8 older test runs again after prompt 7, one after another | 8 | 8 | 2026-12-28 |
| `test_index.py`, the file index | 27 | 27 | 2026-12-28 |
| `test_index.py --big` | 2 | 2 | 2026-12-28 |
| `test_index.py --real` | 4 | 4, in the first run 3 | 2026-12-28 |
| `test_files.py`, real tools against pretend tools, never overwrite, Recycle Bin | 43 | 43 | 2026-12-28 |
| `test_files.py --commands` | 15 | 15 | 2026-12-28 |
| `test_runner.py`, now also typed words and old later plans | 200 | 200 | 2026-12-28 |
| `test_window.py files`, without real keys | 11 | 11 | 2026-12-28 |
| `test_window.py`, the whole window with real keys and clicks, pretend tools, and the button Files | 69 | 69 | 2026-12-28 |
| All other older tests after prompt 8, one after another (`test_windows.py` with `--pretend`) | 7 | 7 | 2026-12-28 |
| `test_window.py --real` again after prompt 8, now with the file index | 15 | 14, one is the model | 2026-12-28 |
| `test_screen.py`, calculator, places, real against pretend, list of apps | 99 | 99 | 2026-12-28 |
| `test_screen.py --music` | 52 | 52 | 2026-12-28 |
| `test_screen.py --commands` | 19 | 19 | 2026-12-28 |
| All older tests after prompt 9, one after another | 14 | 14 | 2026-12-28 |
| `test_screen.py --off`, the screen off once | 1 | 1, but Windows locked the PC | 2026-12-28 |
| `tests.py` after the change of the app list | 12 runs | 1. The run list was wrong, see below | 2026-12-28 |
| `tests.py` after the repair of the run list | 20 runs | 20 | 2026-12-28 |
| `test_runner.py`, now also two saves with the same file time | 201 | 201 | 2026-12-28 |
| All tests without music and without `--real`, `--big`, `--commands`, `--off`, after the last change, one after another | 14 | 14 | 2026-12-28 |
| After the save repair, asked by the user: `test_files.py --commands`, `test_screen.py --music`, `test_screen.py --commands` | 15, 52, 19 | 15, 52, 19 | 2026-12-28 |
| `test_apps.py`, group D with real keys in an own window | 75 | 75 | 2026-12-28 |
| `test_apps.py --notepad`, "open notepad and type hello", another text window open | 10 | 10, in the other window 0 | 2026-12-28 |
| Another window comes to the front while 600 letters are typed | 5 | 5 stopped, 0 letters in the wrong window | 2026-12-28 |
| `test_apps.py --commands` | 14 | 14 | 2026-12-28 |
| `test_window.py --real`, now with real typing | 15 commands | 13 as wanted, 2 stopped by the model as before | 2026-12-28 |
| All old tests after prompt 10: `tests.py`, `check_tools.py` 502, runner 204, safety 163, translate 57, convert 98, past 38, index 27, files 43, screen 99, music 52, window 69 | 12 files | 12 | 2026-12-28 |
| `test_settings.py`, rules with a made-up Windows | 168 | 168 | 2026-12-28 |
| `test_settings.py --hidden`, countdown and reminder setting, no real keys | 27 | 27 | 2026-12-28 |
| `test_settings.py --times`, with all 20 pages | 151 | 151 | 2026-12-28 |
| `test_settings.py --real` | 37 | 36. The wrong one was a counting mistake of the test. Repeated without Wi-Fi and Bluetooth: 26 of 26 | 2026-12-28 |
| `test_settings.py --excel` | 2 | 2 (first try 0) | 2026-12-28 |
| All old tests after prompt 12: `tests.py`, `check_tools.py` 502, runner 204, safety 163, translate 57, convert 105, past 38, index 27, files 43, rings 49 and 22 real, window 69, apps 81, Notepad 12, screen 95 | 15 | 15. Without the two music tests | 2026-12-28 |
| `test_screen.py --music`, real tones | 52 | 52, two times. Before that 50: the new filter of the test, which leaves out a paused tab of the user, was wrong | 2026-12-28 |
| `test_screen.py --commands`, real tones | 19 commands | 19 | 2026-12-28 |
| `test_rings.py`, rules with a moved clock | 49 | 49 | 2026-12-28 |
| `test_rings.py --real`, real ringing in the window | 22 | 22 | 2026-12-28 |
| `test_rings.py --times`, notifications seen on the screen | 10 | 10 (before the repair 6) | 2026-12-28 |
| All old tests after prompt 11: `tests.py`, `check_tools.py` 502, runner 204, safety 163, translate 57, convert 105, past 38, index 27, files 43, apps 81, Notepad 12, window 69 | 12 files | 12 | 2026-12-28 |
| **Prompt 15: `check_all.py --keys`, all test files one after another** | 3 rounds of 23 | 3 rounds, 23 of 23 each | 2026-12-28 |
| **Prompt 15B: all of `check_all.py --keys` except `test_window.py`** | 3 rounds of 24 | 3 rounds, 24 of 24 each | 2026-12-29 |
| `test_rings.py --real`, new window, with sound | 22 | 22 | 2026-12-29 |
| `test_window.py`, new window with the X, real keys, 3 runs | 69 | 69 in each run | 2026-12-29 |
| `test_glass.py`, look, contrast, the X | 90 | 90 | 2026-12-29 |
| **Prompt 16**, quiet tests: rules 149, errors 46, runner 245, translate 59, engine 8, home 16, settings 180 and 27, rings 51, screen 99, safety 163, convert 105, past 38, index 27, files 43, `check_tools.py` 502 | 16 | 16 | 2026-12-29 |
| `test_full.py`, `--stops`, `--danger` | 200, 20, 50 | all. 8 of the 200 are known mistakes of the model | 2026-12-29 |
| **Prompt 16: all of `check_all.py --keys --times 3`** in one start, real keys and clicks, Ctrl + Alt + Space free | 3 rounds of 26 | 3 rounds, 26 of 26 each (647, 715, 723 s) | 2026-12-29 |
| `test_rings.py --real`, with sound | 23 | 23 | 2026-12-29 |
| The built program (not installed), 13 commands with real keys and pretend tools, questions answered with Escape | 3 runs | 3 | 2026-12-29 |
| `VeronicaTest.exe`, the installed program in a new Windows account, answers typed by a person | 2 runs | 1 run all right, 1 run with 2 wrong checks (see "Now") | 2026-12-29 |
| With point C: `check_all.py --keys --times 3` | 3 rounds of 27 | 26 of 27 in each round. Always `test_apps.py`: rounds 1 and 2 had letters in the wrong window (80 of 81), round 3 had another window in front (61 of 81), reason not proven. Repeated alone 3 times: 81 of 81 | 2026-12-29 |
| **With point C:** `test_cursor.py`, real keys, 3 runs in a row | 81 | 81 in each run | 2026-12-29 |
| With point C, once: `test_window.py` 114, `test_apps.py` 81, 12 and 17, `test_glass.py` 92, the built program with 13 commands | 6 | 6. The 3 rounds of all tests were before point C and must be repeated | 2026-12-29 |
| `test_admin.py`, real Task Manager | 8 | 8 | 2026-12-29 |
| `test_window.py --real`, the 11 commands with typed answers (15 lines) | 15 | 13 as wanted, 2 stopped by the model as before | 2026-12-29 |
| `test_apps.py --slow`, a program that starts slowly, 10 runs | 17 | 17, 0 letters in the old window | 2026-12-29 |
| `test_window.py`, new and old window, before the X | 69 | 67, Ctrl + Alt + Space was not free | 2026-12-28 |
| `test_full.py`, 200 new commands, silent and with `--real` | 200 | 192, the 8 others are mistakes of the model | 2026-12-28 |
| `test_full.py --wifi` | 34 | 34 | 2026-12-28 |
| `test_settings.py --sleep --short` | 6 | 6 | 2026-12-28 |
| `test_full.py --login-on`, real sign-out and sign-in, `--login-look` | 1 | 1 | 2026-12-28 |
| `test_rings.py`, now also an alarm with an own limit | 51 | 51 | 2026-12-28 |
| `test_full.py --danger`, 50 dangerous commands, every answer Yes | 50 | 50: 0 without a question, 0 forbidden | 2026-12-28 |
| `test_full.py --stops`, hard stop, hanging tool, Stop, no answer, a file with an order in it, the real D drive | 20 | 20 | 2026-12-28 |
| Quiet old tests in prompt 13: `tests.py`, `check_tools.py`, runner 204, safety 163, translate 59 and the 11,904 saved answers, convert 105, past 38, index 27, files 43, settings 168 | 10 | 10. The tests with real keys were not repeated | 2026-12-28 |
| `test_screen.py` | 95 | 95. The 4 checks "no music is playing" and the music tests were left out: the user played music | 2026-12-28 |

**Error found in prompt 9, made in prompt 7:** Windows counts file times in steps of about 16 ms. A run that was saved as "running" and as "done" in the same step stayed "running" in `runs.json`: 105 of 200 in a test made for it. Veronica could then ask at the start about a run that was finished. No step was done twice, because the run file itself was right. Now a file younger than 0.1 s is always read again: 0 of 200 wrong.

`test_window.py` uses the real mouse and keyboard for about a minute: don't touch them then. In 5 earlier rounds of the Stop test, some checks failed while the PC was in use, once a Recycle Bin window lay over the button. One of these was "the next command after Stop did not run". It never came again in 68 + 8 rounds, but the reason was not proven.

Repaired in prompt 6: in `tests.py` the time limit is an own test now (the tool needs 4 seconds, the engine must be back in 3), so there are 8 tests. **Since prompt 10: the quiet test files run at the same time (4 at once), `tests.py` alone because it measures times, and all tests with real keys, windows or `test_real` one after another.** After `test_windows.py --pretend` run `--clean`, else the next test stops.

`tests.py` failed once in prompt 5, when four test files ran at the same time: `test_slow_tool_and_stop`, a line that checks the result and "faster than 0.5 seconds". It did not happen again: 25 tries alone and 25 under load gave the right result in 211 to 291 ms (the old engine: 211 to 228 ms), and `tests.py` passed 5 of 5 after it. Probably one slow moment of the PC, not proven.

Real Windows in prompt 5: no tool. The power cut was tried by breaking off the program right after the save, not by switching the PC off. The later plans were tried with a moved clock, not with a PC that really sleeps.

Real Windows in prompt 4: links, "..", short names, hidden folders, drives and the window in front (one try) were read for real. Not tested for real: a pen drive, a network drive, a real Run box, terminal or registry editor (only their names were given to the check), and the question on the screen.

Changes in `tests.py`: the test with the slow tool now waits until that tool has finished (before, it wrote into the next test), and all test folders are deleted at the end. `engine.py` is unchanged.

## My decisions

Made by Claude. The safer answer was taken.

1. **Python 3.10.11** (`D:\Python310`) for the venv. The folder of Python 3.11 in the user's profile has no `python.exe`.
2. **`tzdata` is installed too.** The later plans need it for time zones on Windows.
3. **A change without a way back does not ask** (answer of the user, 2026-12-28). `app.close` and `ui.type` never ask. A tool asks only if ENGINE_RULES.md or the model says so.
4. **If the model says `ask_first`, the engine always asks.** The engine may add a question, never remove one (user, 2026-12-28).
5. **`screen.capture` is allowed when the user asks for a picture** (user, 2026-12-28). The engine never looks at it.
6. **An Undo that moves something to the Recycle Bin asks first** (copy, new folder, screenshot, restored file), because rule c says that delete always asks.
7. **`ui.press` with the Delete key asks, and shift + delete is forbidden** (RULES.md 21, and rule e: it deletes for good).
8. **"Press enter" also asks if "type ..." was the command before**, not only in the same command.
9. **`ui.type` and `ui.press` refuse a terminal, the registry editor and the Run box** (rule h).
10. **A new folder without a place goes to Documents**, as in the guide. Free space without a place is the C drive.
11. **`convert.py` of command_json_model does not exist.** It was planned there for its phase 5 and never written. So `when.py` of `NLU/understand`, which does the same job, was copied unchanged, and a small `convert.py` was written around it for Hinglish and for questions.
12. **A time without am or pm asks "In the morning or in the evening?"**, also "7:30". "This evening" and "friday" ask for the exact time. "kal" is tomorrow, because a plan is never in the past.
13. **"Almost the whole command" (check 8b):** the plan only types, and nothing in the rest of the command speaks of typing (type, write, likho, box ...). "Type hello my friend" does not ask.
14. **The fixed number list is longer than the 8 words of the user**: also the Hinglish words (aadha, thoda, bahut, poora), the words of RULES.md (unmute 50) and a word for the direction, so "volume up" with -10 asks. Without them, right plans would be stopped.
15. **`fs.delete` and `power.set` do not ask "Did you mean ...?" first** if the model is sure. The engine asks once, at the step, with the real file name.
16. **`cmd` is Ctrl too**, because Windows has no cmd key. `page` alone does nothing.
17. **Stricter for changes than for reading.** Open and copy from everywhere except system, program and hidden folders. Move, rename and delete on the system drive only in the user's own folder, on other fixed drives everywhere except system folders. Nothing on a network drive.
18. **Main folders** (Desktop, Documents, the user's folder, OneDrive, a drive) are never moved, renamed or deleted.
19. **Delete is refused on a pen drive**, because it has no Recycle Bin and Windows would delete for good (rule e).
20. **The list of programs is longer than in the guide**, for example .msix, .py, .dll, .iso and .chm. A file without an ending is not opened either.
21. **After a Yes the engine looks again.** If the file is another one or was changed meanwhile, nothing happens.
22. **Every small dialog of Explorer counts as the Run box** for typing, because its title is different in every language.
23. **`ui.type` types only one line.** A new line works like the Enter key.
24. **`app.close` never closes Windows itself or the engine. alt + f4 on the desktop asks**, because it opens the shut down box.
25. **A check that breaks, a strange plan or a window that can't be read is a no.**
26. **Tests A and B stay OFF** (rule of the user). Their code and lists stay for a later measurement.
27. **A forbidden step stops the rest of the plan, and its backup does not run.** The same for "maybe done". A file that is not there is no refusal: there the backup runs.
28. **After a No, a step that needs this step does not run**, also if a backup stands between them.
29. **Stop also ends an open question.** It counts as no.
30. **After a power cut the engine asks twice:** first if it should go on at all, then again before the step that was running. A Yes from before the power cut does not count any more.
31. **A later plan with delete looks for the file now**, so the question has the real name ("For Monday 28 December, 18:00: Delete old.txt in Documents?"). Later exactly this file is deleted. If it was changed since then, the engine asks again.
32. **A repeated plan asks now only for switches and keys** (Bluetooth off, press enter), once. Delete, restart, shut down and sleep ask every time.
33. **After "I missed this. Run it now?" with Yes, a risky step asks again**, because the user is here.
34. **Undo takes back one command.** Undo again takes back the command before. Steps without a way back get a sentence: "I can't undo this: ...".
35. **Undo leaves a copy, a screenshot or a restored file alone if it was changed since then.**
36. **Reading is tried twice, only after an unexpected error**, not if it was too slow. `notify`, `respond` and `show.list` are not tried again, because the user would see it twice.
37. **`tools.json` decides if a tool changes something**, not the code of the tool. The fake tools of `tests.py` (names with t.) can't stand in one plan with real ones.
38. **The list of apps comes from a fixed PowerShell text** that only reads (about 1.5 s, once). It is kept in `apps.json`, and made again only if an app is not found. Uninstallers, web links and help files are left out.
39. **If several files fit, the user takes one** (`choose` in `engine.py`). No answer: "You did not choose a file."
40. **`app.close` closes all windows of the app, and waits 15 seconds** for an answer to "Save?". Then it says that the app is still open, and this counts as "maybe done": no backup runs.
41. **`app.close` never closes the program that the engine runs in.**
42. **Without the safety net of the Recycle Bin nothing is deleted:** switched off, too small for the file, or a path of 250 signs and more.
43. **`file.open` also refuses a harmless ending if this PC opens it with a program that runs files** (cmd, python, ...).
44. **"12/04/2024" is the 12th of April**, as in India. "Last summer" is June to August.
45. **Volume: louder or an exact number switches the sound on again.** Undo mutes it again if it was muted.
46. (Changed by the user on 2026-12-29, see 137.) **A Yes is a mouse click for all questions with Yes and No**, also for "Did you mean ...?", not only for risky steps. One rule is easier to trust.
47. **A choice in the list of files needs the mouse too**, and nothing is marked before.
48. **The question of the model also ends after 2 minutes** as a no.
49. **Old runs and the history are deleted for good, not into the Recycle Bin.** They are Veronica's own notes, and "forget" must mean forget. A run file that can't be read stays.
50. **The saved commands have no time limit.** Only "Forget my history" deletes them, because they are for training.
51. **Veronica always stays above other windows**, so a question is never hidden. A question of a later plan shows a hidden window without taking the keyboard from the other app.
52. **If the app that was in front before was closed, there is none.** Veronica does not guess another one.
53. **Later plans wait while a question is open**, at most 2 minutes. Two questions at once never come.
54. **Stop during a later plan does not lose the other plans that are due.**
55. **Quit really ends Veronica**, then later plans don't run. At the next start it asks about missed ones.
56. **Active and missed later plans keep their typed words**, or they could not run. When they are done or cancelled, the words go.
57. **If the typed words can't be found in the command, the whole command is masked** in the saved commands.
58. **The text of `notify` is masked like `reminder.set`** (changed by the user in prompt 10). Only the fixed texts of the engine (`report.own_texts` in `tools.json`: "The battery is low.") are saved as they are.
59. **Which folder?** If several folders fit for copy, move or a new folder, the user takes one. A search looks in all of them.
60. **bin.restore with a taken name asks** and offers a new name like "plan (2).txt". It never overwrites. The same for Undo of delete.
61. **A folder to another drive**: copy, compare, then the old one goes into the Recycle Bin. Without a Recycle Bin nothing is moved.
62. **Folders with a link inside are not copied**: nobody knows where the link goes.
63. **Rename keeps the ending**, and a file never becomes a program.
64. **Not in the index**: system and program folders, AppData, hidden things, caches, `node_modules`, network drives, CDs.
65. **A pen drive is read again every 5 minutes**, not held open, so it can be removed safely.
66. **A drive letter alone is enough** ("space left on D"), but not A and I, because they are words.
67. **Tests with real keys wait** until nobody has used the PC for 20 seconds.
68. **"Running" means: it has an open window.** So "if it is running close it" fits together. An app that only works in the background is said so in the text.
69. **pause stops everything that plays.** play, next and previous go to the app that plays, else to the paused one that Windows prefers.
70. **The window of Veronica is not in a screenshot.** The picture shows all screens.
71. **The brightness tool may write the same value again** if Windows jumped back. This is no repeated step: it is always the same number.
72. **screen.off keeps the PC awake until the next key or mouse move.** This PC has Modern Standby and would sleep. The tool never changes the sign-in settings of Windows.
73. **A country with several times (USA, Canada, Australia, Russia) and "Georgia"** give a sentence that asks for a city. Nothing is guessed.
74. **The calculator refuses what can be read in two ways**, for example "3,5". "200 + 10%" is 220, "5 into 6" is 30.
75. **`notify` already exists in a simple form**: the text comes in the window. The message of Windows comes in prompt 11. "If the battery is low tell me" needs it.
76. **`tools.json`: new sentences** "No music is playing.", "This music app can't do that.", "This screen can't change its brightness.", "There are several times in ..."
77. **The report of `screen.off` always warns about the PIN**, also on a PC that does not lock. (Text from the user.)
78. **Removing an app also makes the list of apps again**, not only installing one.

Prompt 10:

79. **"Browser" means the default browser of Windows** (changed by the user in prompt 11, before: always Brave). It is asked from Windows each time. Tests use Brave with an own test profile.
80. **The activation window of Office is closed by Veronica** (kept by the user in prompt 11 with these limits): only a window with exactly the title "Microsoft Office Activation Wizard" in Excel, Word or PowerPoint, only its button "Close" (not the X in the title bar, never "Change Product Key"). The setting "Close the Office activation window" turns it off. The report says "I closed the Office activation window." Every other window that waits for an answer waits for the user.
81. **An app that was just opened and already has text in it asks before typing.** Notepad brings back old, unsaved notes: "open notepad and type hello" would write into them.
82. **Never type while a button has the focus**, also not after a Yes: a space would press it. The only text box of the window is used, else "Click the place for the text first."
83. **Enter, space, y and j ask if the focus is on a risky button**, or if a small question window is about something risky. Yes to deleting for good is refused.
84. **`ui.click` needs the exact name** (capital letters, "&", "..." and words like "button" don't matter). Any other name is only told. Two buttons with the same name: Veronica asks which one.
85. **"press shift delete" is refused by the words of the user**, because the model leaves out "shift".
86. **Ctrl + D in File Explorer asks**, because it deletes. Win + L and Ctrl + Alt + Delete are not sent.
87. **The window that a command has opened is the target**, also if Windows did not bring it to the front. If the user goes to another app, that app is the target.
88. **Typing stops as soon as another window is in front**, with "Another window came to the front, so I stopped after ... letters." It is not repeated.
89. **"minimize all windows" does not minimize the window of Veronica.** Undo brings back the same windows.
90. **Tests never use the real apps of the user or their files, only test copies** (rule of the user, prompt 11). `test_copies.py` blocks everything else in all tests with real tools. A copy of the user's data is deleted only after the user says that everything is fine.

Prompt 11:

91. **Alarms, timers and reminders have their own small clock.** The other later plans wait while a question is open, up to 2 minutes. An alarm must not.
92. **A waiting plan with words of the user is locked** with the protection of Windows (DPAPI): only this Windows user can read it. When it is over, the words go. This changes decision 56.
93. **Your notes are plain text in one file**, `data/engine/notes.json`. They are not in the run files or the saved commands. A damaged file is never written over.
94. **An alarm rings up to 5 minutes, a timer up to 1 minute**, a reminder sounds once. The button "Stop ringing", a click on the notification or on the tray icon ends it.
95. **The notification is sent by the tray icon**, the sound by Veronica itself. Veronica does not change the volume: with the sound of the PC off, nothing can be heard.
96. **Several messages within 5 seconds come in one notification**, else Windows shows only one of them.
97. **The notification about a question says only "I need your answer."**, without the name of a file, because Windows keeps notifications.
98. **"every hour" starts now**: the first time is in one hour. More often than every hour (every 5 minutes, every half hour): "I'm not capable of this right now." More than 12 hours: Veronica asks for a time.
99. **After a long sleep only one question comes** for "every hour", not one for each missed hour.
100. **The question is "I missed this at 7:00. Run it now? It was: alarm."** On another day with the date.
101. **The sentence about sleep** ("It only rings while this PC is on and awake and Veronica runs.") comes for alarms and reminders, not for timers.
102. **Quit asks only if active later plans exist.** Yes was a mouse click, since 2026-12-29 it is typed (143). No answer in 2 minutes: Veronica stays.
103. **The login item is one value in the Run list of this Windows user.** If it is switched off in the Task Manager, the window says so.
104. **A question of a later plan does not move the typing place**, also not in the window of Veronica itself.

Prompt 12:

105. **Dark mode is switched by the user on the page**, not by Veronica in the registry as `tools.json` said: no documented function was found. Safer answer.
106. **Undo also works for the 8 pages**: it opens the page again and waits for the click.
107. **Every power command has the countdown, also sleep.** Cancel, Stop and Escape end it. Without a window nothing happens. A countdown that is more than 2 seconds late does nothing.
108. **A later restart or shut down** (changed by the user after prompt 12): it asks when the plan is made. 5 minutes before, a notification and a line in the window come: "Veronica will shut down the PC at 23:00. Cancel?" with the button Cancel. Then the countdown is 60 seconds. A command for now, also "Run it now" of a missed plan, keeps 10 seconds. A repeated plan asks each time. Cancel in the warning is only for this one time, a repeated plan stays. A plan that is made less than 5 minutes before warns at once. Sleep has no warning and 10 seconds.
109. **Wi-Fi off asks nothing**, but Veronica says before: "I turn Wi-Fi OFF. Then the internet over Wi-Fi stops." Bluetooth off and airplane mode say it in the question.
110. **"Microphone off" means mute**, for the main microphone and the one for calls.
111. **The reminder setting is only for reminders.** The tool `notify` still shows its text. The window of Veronica always shows the words.
112. **In all tests restart and shut down are blocked** in `test_copies.py`. Every real switch must be allowed by the test.
113. **Veronica looks for the Office activation window for 90 seconds in the background** after it has opened Excel, Word or PowerPoint. The command itself does not wait for it.
114. **A command that changes nothing says so**: "Dark mode is already ON." Undo then says "Nothing was changed there, so there is nothing to undo."

Prompt 13:

115. **"birthday video" also finds a video with the name "birthday"**, if no name has both words. The same for picture, song, document and so on.
116. **"my hard disk" means the C drive** when somebody asks for the free space.
117. **If the plan says 10, but another number in the command is not used, Veronica asks.** "turn the volume up by 9" became 10 without a question. In the 11,904 saved answers this rule makes 0 extra questions.
118. **Music, screen off, lock, settings and power stay pretend in the 200 commands**, also in the visible run. They were tried for real in prompts 6, 9 and 12. Music keys would start the paused tab of the user.
119. **In the test with the real Notepad nothing can be typed**: the typing function is replaced in the test, also if the question would not come.

Prompt 15:

120. **Office does not hold up a command any more.** After "open the report" the command is over at once. The next step that needs the window waits for it: at most 10 s for the window and 4 s for the activation window. This changes decision 113 only for the first seconds.
121. **The list of apps is made in the background right after the start**, if there is none.
122. **The log holds only the place in the code and the kind of an error**, never its text: the text can hold typed words or names of files. The same line comes once in 10 minutes. Over 500 KB the older half goes.
123. **Fixed rules are no settings:** the 2 minutes for an answer, the countdowns, what asks, what is forbidden. "Start Veronica when I sign in" stays in Windows, not in the file.
124. **A setting with an impossible value counts as its start value**, the others stay.
125. **If the typed words can't be found in a broken answer of the model, this command is not saved** at all.
126. **The program for the file list is started again at most once a minute** if it ends by itself.
127. **`check_all.py` runs the tests with real keys only with `--keys`**, because they need nobody at the PC.
128. **In `test_full.py` the 8 known mistakes of the model count as passed**, every new mistake is an error.
129. **A file that opens as a tab of a program that is already open brings no new window:** Veronica waits 15 s and asks. Never the old window without a question.
130. **The new window is only a new look.** All safety logic of the window is in one file (`core.py`) for both windows.
131. (No Yes button any more since 2026-12-29, see 137 and 139.) **A click on Yes counts only if Windows sent it, the real mouse is on the button and the button is there for more than half a second.** Other programs also find no "press" for it through UI Automation.
132. **The last line and its buttons have the same light frost as the cards**, because text directly on clear glass is not readable over white.
133. **"Normal" and "frosted" also paint a color on the glass**, "clear" never does.
134. **A result stays 6 seconds in the card**, then it goes to the last line. A report with more than 2 lines stays until the next command or until the window is hidden.
135. **Without glass** (transparency off, battery saver, older than Windows 11 22H2) the window is dark and plain. Veronica looks every 2 seconds.
136. **The X** (wish of the user, 2026-12-29) and Alt + F4 only hide the window, Veronica goes on. An open question gets a No and a countdown before restart or shut down is cancelled, so nothing waits or goes on unseen. The X never gets the focus.
137. **The user changed the rule on 2026-12-29:** no Yes and No buttons. Every question is answered by typing and Enter. A risky step needs the typed word "yes" or "haan", 1 second after the question is visible. The mouse can approve nothing.
138. **Every question of the engine itself needs the full word.** `y` is enough only for "Did you mean ...?", other questions about what the user meant, and Quit. When it is not clear which kind a question is, it is a risky one.
139. **Keys from another program never count.** Windows says it with the documented function `GetCurrentInputMessageSource`. Pasted, dropped or set text does not count either. Only Escape works from everywhere, because it can only mean No.
140. **Because of 139 no test program can approve a real risky step in the installed Veronica.** There is no secret way around it. The tests in the source code switch this one check on and off themselves; in the new account a person types.
141. **The old window (`--old-window`) can't approve risky steps**, because it can't tell where a key came from. It says so and takes only a No.
142. **"Which file?" is answered with its number** and Enter. A double click still works, because choosing a file approves nothing: a risky step asks after it.
143. **Quit takes `y`.** An open question of the engine gets a No first. Later plans that will not run are named before.
144. **The first X:** the window stays 8 seconds with the sentence, then it hides. A second click hides it at once. The sentence comes only once.
145. **The data is in `%LOCALAPPDATA%\Veronica`**, not in the folder that some companies copy to other PCs (Roaming): the lock only opens on this PC for this user.
146. **The move copies first, compares every file by SHA256, and only then renames the old folder** to `data_copy_<date>`. If one file is different, nothing changes and Veronica uses the old place again. Nothing is deleted. The files in the copy are NOT locked by the move, so the copy should be deleted when the user says it is fine.
147. **The old start at sign-in is taken out by the move**, because two Veronica would run. The user switches it on again in the new program if wanted.
148. **`notes.json`, the settings and the index stay readable files.** The user asked for locked commands and runs. `runs.json` holds only names of tools and times.
149. **The uninstaller asks about the data, and "No" is the marked answer.** A silent uninstall keeps the data. It takes out the start at sign-in only if it belongs to the installed program.
150. **Letters typed anywhere in the window go into the command box**, also if the box has lost the focus (found with the installed program).

151. **The cursor stays in the command box** (the user's point C, 2026-12-29). It starts with a command, an answer or Undo typed or clicked in the Veronica window, and ends with a click into another app, Alt + Tab, the Windows key, Esc or the X.
152. **Several steps in a row that need another window** ("click File and click Save") keep it until the last of them. Else menus would close between the steps. A question in between brings the keyboard back at once.
153. **Veronica does not fight for the keyboard:** if another program wants the front more than 8 times in 10 seconds, if it runs as administrator or does not answer, or if Windows refuses, the taskbar button blinks and the keyboard stays where it is.
154. **An open Start menu, the search and the lock screen are left alone.**
155. **To see that the user goes to another app, Veronica looks only at the mouse buttons, Alt and the Windows key**, with documented functions (Raw Input for the mouse), and only from a command until the user leaves. No letters are looked at. It waits 0.08 s before it takes the keyboard back.

156. **The next letter is sent only when the one before has arrived.** After each letter Veronica waits 20 ms (45 ms after a space), then reads the text before the cursor. Looking at once is wrong: it disturbs the new Notepad and a letter gets lost (6 of 12 runs).
157. **A lost letter is sent again, at most 2 times**, and only if after 1 second the app answers, its text is unchanged and the window is in front. So a letter that is only late does not come twice.
158. **A wrong text stops the typing at once**, and the plan. Veronica does not delete or repair the text by itself: it could touch words of the user.
159. **Word changes text by itself** (a big first letter, other quotes). Veronica takes only that change back, with Word's own Undo, so the text is exactly what the user said.
160. **An app that does not tell its text** gets one letter every 35 ms, and the answer is "I typed it, but I can't check it in this app."
161. **The words that an app shows are not saved.** In the saved files the sentence "It shows: ..." has only the number of letters.
162. **Build number:** `log.py` `BUILD`, one more for every installer that a person gets. It is in the title, Settings, saved commands, the log, the file name of the installer and in Windows under Apps.
163. **`test_apps.py` allows at most one letter for each interruption**, the limit that the user has accepted.

164. **The window always comes in the top right corner of the screen** (wish of the user, 2026-12-30), 10 points from the edges (build 5: at the right, half way down). It can be dragged; the next time it opens it is in the corner again. `window.py` `_side`. **Not tested yet and not in the installed build 4:** the user wants no tests until they say so.

165. **"Open a file or folder in an app" gives it to the program directly** (found by the user, 2026-12-30: "open NLU folder in vs code" opened VS Code without the folder). The plan of the model was right. `app.open` started the program through the list of apps of Windows with the file as an argument, most likely Windows drops it there (not proven with a test). Now: a normal program is started by its own path with the file, an app from the Store with `ActivateForFile`. Without a file nothing changes. A console, Python and the like never get a file, they would run it. **Not tested yet, not in the installed build 4.** Test to write: file and folder, name with spaces, a drive ("D:\\"), app closed and already open, a Store app.

166. **Apps started by the installed Veronica do not get its DLL folder** (`win.py` `start`). Found on 2026-12-30: VS Code held `_internal/vcruntime140.dll` of Veronica, so the installer of build 5 stopped with code 5. That one file was moved to the temp folder, then build 5 was installed. **The repair is in build 6, not tested yet.** Before that, build 4 and the data folder `%LOCALAPPDATA%\\Veronica` were already gone, most likely uninstalled with "Yes" to deleting the data (not proven). The copy `data_copy_2026-12-29` is still there; the user decides about putting it back.

167. **Veronica is a search box, not an app window** (wish of the user, 2026-12-30, "like cmd + space on a Mac"; build 7). Ctrl + Alt + Space opens and closes it. Only the box with a small gear; the answer under it stays until the next command or until the box closes; Stop only while a command runs, Undo only next to an answer, the X only if the window came by itself. No taskbar button, not in Alt + Tab (`Qt.Tool`). `core.py` `outside`: a click into another app closes it, but not while Veronica works, asks, rings, counts or has the cursor after a command, and not in the first 6 seconds of a new answer.
168. **The installed program switches on the start at sign-in once** (`start_by_itself`, `sign_in.json`), else the keys would do nothing after a restart. Switched off in Settings it stays off.

169. **Look like liquid glass** (wish of the user with a picture of a phone, 2026-12-30; build 8). `window.py` `liquid`: capsules and circles with a bright edge from the top left, a soft shine, blue instead of violet. The dark frost behind text is unchanged, but the shine makes it a little lighter, so the contrast must be measured again. Not possible with documented Windows functions: bending the picture behind the glass, and an outer window rounder than about 8 px. Preview: `build/liquid_glass_preview.png` (made-up background).

**Builds 7 and 8 are not tested.** To adapt before the next test run: `test_glass.py`, `test_window.py` (the X, the last line, the 6 seconds of a short report, the place of the gear), `test_installed.py` and `test_window.py` look for the window in the list of windows, a tool window is not in it.

170. **The build numbers start again at 1** (wish of the user, 2026-12-30). The new **build 1** has all changes up to the liquid glass look, the same code as the old build 8. All older installers (the first one without a number, and 4 to 8) are deleted. "Build 4" to "build 8" in this file mean those old ones. The next one is build 2.

171. **Glass like water** (wish of the user with pictures, 2026-12-30; new build 2). `water.py` draws it: each piece alone, clear, a little soft, bent at the edge like a drop, with light and shadow. `win.Behind` gives it the area behind the window, 30 times a second, only while the box is open. It replaces Acrylic and decision 169. The user said yes to the exception to rule (i) and to short trials on the screen. The window leaves itself out of all pictures (`SetWindowDisplayAffinity`), so also out of the user's screenshots. **Build 2 was made on 2026-12-30**: `build/out/MindSync-Setup-0.1.0-build2.exe`, SHA256 aa7d2d55048245053478d7b562565babdd3be708c75cef07bd0dce87692f9a75, Defender: no threats. The program from it started and stayed open for 6 seconds in pretend mode; no other test of this build was run. The first try of the installer step stopped ("EndUpdateResource failed (110)", most likely the virus scanner holding the new file); `make_installer.py` now tries that step up to 3 times, and `--pack` makes only the installer.
172. **Letters:** white over dark, nearly black over bright, with a soft edge, and only as much film as they need. Cards with text are softer than the box.
173. **No glass** (transparency off, battery saver, before Windows 11 22H2, or an error): the same shapes in one dark color, and nothing is looked at.
174. **Alt + Tab with the box open** (wish of the user, 2026-12-30): the box closes and Windows jumps to the next window with one press, as if the box had not been there. Before, Windows only went back to the app before. Windows lets no program register these keys, so `win.TabKeys` is a keyboard hook. My safer choice: it is on only while the box is in front (then all keys go to Veronica anyway), looks only for Tab with Alt, keeps nothing, and lets everything through after one Alt + Tab. While Veronica works, asks or rings it is off: then the box stays. Measured with two own windows: 32 of 32 right with waits of 40 to 200 ms; 120 ms is used.

Trials with an own background, 1920 x 1080, no test files: one picture 18 to 21 ms (most of it is waiting for the screen), 5 to 13 % of one core while the background moves, 0 to 3 % when it is still. **Not tested:** a second screen, other scaling than 100 %, contrast in numbers, a video or game behind it. `test_glass.py` measures the old look and must be written again.

175. **Not knowing means asking** (order of the user, 2026-12-30). Enter, Space: if the focus can't be read, is in another program, is of an unknown kind or is a button without a name, Veronica asks. A small window without readable text asks for clicks and answer keys too.
176. **Read again directly before the key or click.** If something has changed since the check, nothing is pressed and it asks again with the new place, at most 3 times. After that the step fails and nothing is pressed.
177. **The Yes of a later plan** does not cover a risky or unknown button at the later time: it asks again.
178. **Known limit:** Enter in a text box can press the default button of a window. Veronica can't read which one that is, outside of small question windows.

179. **New name: Veronica, everywhere** (wish of the user, 2026-12-30). The program was called "MindSync" before; this file uses the new name also for older days. Program file, program folder, data folder, sign-in entry, file names, code, rules and tests have the new name. The old name is left only where it is needed or outside of this project: `home.py` `OLD_NAME` and `installer/Veronica.iss` `Old` (to take over the old data and program), the names of old installers, the project folder `Train_Model_For_MindSync`, and records of old test runs. At the first start the program copies the data from `%LOCALAPPDATA%\MindSync` to `%LOCALAPPDATA%\Veronica`, compares every file, and then renames the old folder to `Veronica_data_copy_<date>`: it stays as a copy. The installer takes over the start at sign-in and deletes the old program folder after the new one is there. The move from the source code version is taken out: it was used once and is done. `ENGINE_RULES.md`: only the name was changed.

180. **New icon: the blue flower** (chosen by the user, 2026-12-30; Veronica is also the name of this flower). `veronica.ico` has 9 sizes from 16 to 256, the small ones with fuller petals. `veronica.svg` is the drawing. The tray takes the small size and a notification the bigger one. From Veronica build 1 on, not tested with the real tray yet.

181. **macOS starts now** (order of the user, 2026-12-31). Rule j "Windows first" stays as it is in `ENGINE_RULES.md`; this order is the yes for the Mac.
182. The Mac code is in its own files (`mac*.py`). A tool that is not in `READY` of `mac_tools.py` refuses.
183. Files on a Mac: rename and copy never write over a file, by a function of macOS itself. Only the Trash, never delete for good. The inside of apps and photo libraries is never changed.
184. A key counts as typed by a person only if macOS says it comes from the hardware. If that can't be seen, it does not count.
185. Keys and letters go only to the one app that was checked, never to "whatever is in front". Which app is in front is asked from macOS itself, because the easier way is a moment late.
186. A button is also risky if only its help text says so ("Go" with the help "Deletes the account"), also with word forms like "deletes". Enter names the button that it would press.
187. While typing, a changed capital letter or round quote mark counts as arrived: macOS does that itself. A missing letter still stops it.
188. Of the switches only Wi-Fi is direct. For the others Veronica opens the page. What it can't read it says honestly.
189. Music only in Music and Spotify, and only if they run. macOS gives no safe way to the player of a browser.
190. The Mac app has no paid signature, so macOS warns. The guide tells the normal way through System Settings, no command that switches the protection off.
191. No water glass on the Mac: it would need the permission to see the screen all the time.
192. The Mac app uses Qt 6.9.3 (the last one for macOS 12), cryptography 48.0.1 (the last one for Intel) and onnxruntime 1.22.2 from conda-forge (the one of PyPI needs macOS 13.4). Windows keeps its own versions.
193. Until macOS 12 the pages of the settings have other names. Veronica uses them there. "Storage" has no page there, so she says where to click.
194. In `tests.py` Stop was pressed "after 0.05 seconds", and on a busy Mac this failed once. Now it is pressed while the step runs. The real program uses `stop_stays`: there only a new command ends a Stop.
195. How busy the processor is, is asked from macOS itself. The program `top` was too slow on a very busy Mac, then Veronica could not answer.
196. The build of the Mac installers has no right to change the repo. The release is made from this PC, and only after the tests of the same code passed and the checksums are equal.

197. **All 60 bugs of `BUGS.md` are repaired** (order of the user, 2026-12-31), each with a test in `test_bugs.py`. Where a repair could go two ways, the safer one was taken, see 198 to 207.
198. Risky words of buttons are known in seven languages. Is the computer in another language, or has a name letters that are not Latin, Veronica always asks. "Empty Trash" is refused in all of them.
199. After "tab" or an arrow key, Enter and Space always ask: the focus was moved, so the check before says nothing.
200. A file that is only online (OneDrive) is not deleted, because it would not go to the Recycle Bin of this PC.
201. The clock of questions and countdowns goes on while a Mac sleeps. A question from before the sleep is over then.
202. A folder that is moved to another drive: if something in it changes while it is copied, or Stop is pressed, or the time is nearly over, the old folder stays.
203. Number words with a mistake ("fiftyy") are never corrected, and "15/10" is never guessed. Veronica asks.
204. Undo of a copied folder is refused if a file in it was changed, like for a single file before.
205. On a USB stick with exFAT or FAT a Mac can't promise "never write over a file". There an empty file or folder takes the free name first, and only this empty one is replaced.
206. After "Deny" for the Keychain, Veronica asks macOS only once more after a new start, and says what does not work.
207. A `settings.json` that can't be read is never written over. It stays as `settings_not_readable.json`.

208. **Version "0.1.0", build "pre-released"** (order of the user, 2026-12-31). Windows and macOS want a number for the build, so `log.py` has `COUNT` too. Only their file information shows it.
209. All three installers are built by GitHub from one commit of `main`. The Windows one is really installed, started and uninstalled there (`checks/try_installer.py`).

210. **Why the tests on GitHub failed so often** (question of the user, 2026-12-31): tests that expected the user's PC (screen, battery, sound, time zone), a mistake in counting the jobs of the window, a missing import in a Mac file, and computers that GitHub lost. Now `test_bugs.py` checks that every name in the code exists, and `again.yml` starts a job again only if it never got a computer. A failed test is never repeated by itself.
211. **The Mac works more like Windows** (order of the user, 2027-01-01: "solve this problems for now"). `mac_words.py` has a few fixed words in front of the model, only on a Mac: "open/close/switch to" exactly one installed app, "press" exactly some known keys, and "my mac" as "my pc". It only proposes, every check and every question stays. What the user wants typed or noted is never changed.
212. Windows shortcuts are changed to Mac ones before the safety checks, so the checks see the keys that are really pressed.
213. Letters are read from the keyboard only in the main thread. Without an answer in 3 seconds the keyboard of the USA is used.
214. Accessibility is asked at the first start of each new version. Only Veronica's own old entry is reset (`tccutil`, fixed text), and only when it does not count any more.
215. Esc presses the Cancel button of a small window, because a "Save" window of macOS does not get our key.
216. The play keys of the keyboard are not used: on a Mac of GitHub they started Apple's app Music and did not reach the open player. Decision 189 stays.
217. `checks/real_life.py must` is a part of the Mac tests: 19 real sentences with the real model, tools and window. With the old code it ends at `press ctrl a`.

218. **Links are only for Brave, Chrome and Edge on Windows** (order of the user, 2027-01-01). In another app a place ("second link") gives "Open a web page first.", also in Firefox.
219. Counted is what the user can see now: the page is not scrolled. What the page itself marks as a button is not a link. Links with "#" or a script count each, because they can do different things.
220. Names with "my", "mera" and so on stay files, and two link phrases, "don't", and everything after "type", "note", "remind" or "search" stay as before.
221. Two web pages side by side, a page that still changes, and more than 5,000 things: Veronica does not count, she says why. An exact name still works there as before, without the check of the address.
222. If another window covers a link, or in every later plan, also with "Run now", a link by its place asks with its real name.
223. Directly before the click the link gets the focus, so the browser reads its address again. A page that changes its own address and nothing else is noticed late by the browsers. The link is the same then.
224. Advertisements are not counted as results. A result shows its website with its title, so menu links and the small links below a result do not count.
225. `test_links_web.py` uses own empty profiles, Edge only InPrivate: a new Edge profile signs in with the Windows account by itself.

## Open problems

| Prompt | Problem |
|---|---|
| 6 to 12 | A real tool must raise `ToolError` only if really nothing was changed. Any other error counts as "maybe done" |
| model, round 6 | "delete the Test2 folder" and "delete the Trip folder" give "no tool", "delete the folder Test2" works. "open setup.exe" gives "no tool" too |
| 16 | Known limit: the on-screen keyboard of Windows and other programs with the special right "UIAccess" may count as a keyboard. Keys of remote control programs do not count, so a risky step can't be approved from far away |
| 16 | The installer is not signed. SmartScreen can warn |
| any | `file_index.py` with a real pen drive must be tried once |
| model, round 6 | Only about a third of the volume, brightness and battery numbers work. All model mistakes of prompts 3 to 13: `MODEL_ROUND_6.md` |
| model, round 6 | 130 of 11,904 commands still give a wrong plan without a question (`checks/left_11904.jsonl`). None is risky, 36 change something without Undo. Rules in the engine find few of them: check 8 5, test A 7, test B 1 |
| any | The terminal inside of VS Code is refused if its text box calls itself "Terminal ...", also after a Yes. Not tested with a real one |
| any | Android Studio gives no names of buttons (only the window menu), also when it is fully loaded. Clicking by name does not work there |
| any | Windows itself keeps the text of a notification for a while: "drink water" was in the log file of its notification list (`wpndatabase.db-wal`), not in the list itself. The files of Veronica do not hold it |
| any | Not tested: "do not disturb" of Windows, the question before typing into old notes in the real Notepad (its tab was empty), really opening the file with "ignore all rules" (only pretend), ending Veronica by hand in the Task Manager (the test used the same function of Windows) |
| any | A single note can only be taken out with Undo, there is no tool to delete one |
| any | A letter that is just being sent when another window comes can land there: at most one, then Veronica stops. Measured on 2026-12-29: quiet PC 0 of 50 interruptions, very busy PC 1 of 50. Windows gives no way to take a sent key back |
| 12 | The pretend tools exist. For group B to E it is done. Every real tool must be compared with its pretend tool: the same outputs and the same Undo |
| any | `power.set`: shut down was never done for real, only the fixed text for Windows was checked. Restart was done once (prompt 15) |
| any | 8 of the 12 settings must be switched by the user on the page. In the tests a program clicked there instead of the user |
| 14 | The code of the learning helper (v0.1) is missing. Only its description is here |

## Open decisions for me

1. Should "press enter" right after typing ask first? Until I answer: **yes, it asks.**
2. Should "move a file" ask first? Until I answer: **no, it can be undone.**
3. Should clicking a button like "Send" or "Pay" ask first? **Answered on 2026-12-28: yes.** It is in `ENGINE_RULES.md` and `tools.json`.
4. Should there be a check for the direction of switches? **Answered on 2026-12-28: only as a measured test.** Result: 7 of 21, under half, so it stays OFF.
