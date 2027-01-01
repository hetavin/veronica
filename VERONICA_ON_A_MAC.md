# Veronica on a Mac

This is a test version for Macs. It passed its tests on GitHub's Macs, but no person has used it on their own Mac yet. Try it first with files that you don't need.

## What you need

- macOS 12 or newer. It is tested on macOS 15 and 26. On macOS 12, 13 and 14 nobody has tried it yet.
- A Mac with an Apple processor (M1 or newer) or with an Intel processor. Each has its own file.

To see which one you have: Apple menu, About This Mac. "Chip: Apple M..." means Apple, "Processor: ... Intel" means Intel.

## Install

1. Download the right file from https://github.com/hetavin/veronica/releases, open it and pull Veronica into the folder Applications:
   - Apple processor: `Veronica-0.1.0-pre-released-arm64.dmg`
   - Intel processor: `Veronica-0.1.0-pre-released-x86_64.dmg`
2. Open Veronica. macOS stops it the first time, because the app has no paid signature of Apple.
3. Allow it:
   - macOS 13 or newer: open System Settings, Privacy & Security, scroll down and click "Open Anyway" next to Veronica.
   - macOS 12: open System Preferences, Security & Privacy, General, and click "Open Anyway".

   Do this only if you got the file from the GitHub page of Veronica.
4. Press **Control + Option + Space**. The box opens. (If your Mac has two or more keyboard languages, macOS uses these keys itself. Then it is **Control + Option + V**. The box and Settings show the right one.) Type a command, for example `open safari`, and press Return.

Veronica has no icon in the Dock. The blue flower in the menu bar has "Open" and "Quit".

## Permissions

macOS asks you for each one. Without it, only that part does not work.

- **At the first start** Veronica asks for Accessibility. Click "Open System Settings" and switch Veronica on. She tells you when it works. Sometimes macOS needs a new start of Veronica, then she says that too.
- **At the first `play music`** macOS asks if Veronica may control Music. Click "Allow". She waits up to one minute for it.

| Permission | For what |
|---|---|
| Accessibility | Click, type, press keys, and move windows in other apps |
| Screen Recording | Screenshots |
| Automation | Music, restart, shut down |
| Files and Folders | Files in Desktop, Documents and Downloads |

After a new version you have to allow Accessibility again. Veronica takes her old entry out of the list by herself and asks once.

## What it can do

- Open, close and switch apps, arrange windows
- Find, open, copy, move and rename files, and put them into the Trash
- Volume, screenshot, brightness (only on screens that allow it)
- Notes, timers and reminders
- Click, type and press keys in other apps
- Music, but only in the apps Music and Spotify, and only while they are open
- Lock, screen off, sleep, restart, shut down
- Open the pages of System Settings (macOS 12: System Preferences)

## What is different from Windows

- Shortcuts of Windows are changed to the ones of a Mac: `press ctrl c` presses Cmd + C, `redo` presses Cmd + Shift + Z, `press alt f4` closes the window, `press f5` loads the page again.
- `open notes` opens Apple's app Notes. Your notes in Veronica: `show my notes`.
- Veronica can switch only Wi-Fi by itself. For Bluetooth, dark mode, night light and the others it opens the right page, and you click the switch. She can read if Bluetooth is on.
- Music in a browser, for example YouTube, can't be controlled.
- Reminders come in Veronica's own box, not as a notification of macOS.
- The box has a plain look, without the water glass.

## Safety

- Before a risky step Veronica asks, and you must type the full word `yes`. Keys sent by another program do not count.
- It never deletes for good. Files go only to the Trash, and it never empties the Trash.
- It never writes over a file that is already there.
- It does not type into Terminal or other command windows.
- It does not change files of macOS, or the inside of apps and photo libraries.
- Restart, shut down and sleep need your yes and then wait with a countdown that you can stop.

## Not tested on a real Mac yet

macOS 12, 13 and 14, windows and clicks on an Intel Mac with macOS 26, Wi-Fi, brightness, sound that a person hears, battery, a real restart, shut down and sleep, a person typing `yes`, two screens, keyboards of other languages, and a person who gives the permissions (the test did it with a script).
