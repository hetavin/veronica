# Veronica 0.1.0 build 1

The first version that you can install. You type what you want, and Veronica does it on your Windows PC.

## What it can do

- Open and close apps, open, find, copy, move and rename files, delete them into the Recycle Bin
- Volume, brightness, music, screenshots, screen off, lock
- Alarms, timers, reminders and notes
- Click buttons, type and press keys in other apps
- Wi-Fi, Bluetooth and other settings, restart, shut down and sleep

It understands English, and Hindi in Latin letters. It works without internet, and nothing leaves your PC.

## How to install

1. Double-click `Veronica-Setup-0.1.0-build1.exe`. You need no administrator rights and no Python.
2. Windows may show "Windows protected your PC", because the file is not signed yet. Click "More info", then "Run anyway". Do this only if the file came to you directly from the maker of Veronica.
3. Is an older version still running? Quit it first: right-click its icon next to the Windows clock, then Quit.
4. Veronica is in the Start menu. **Ctrl + Alt + Space** opens it from everywhere.

It needs Windows 10 or 11 (64 bit) and about 180 MB on the disk.

## Good to know

- Before it deletes, restarts or shuts down, Veronica asks. Type the full word **yes**. Everything else is a no.
- After every command the cursor is in the Veronica box again. Click another app when you want to work there.
- Closing the box does not end Veronica. It keeps running, so alarms can ring. To quit: right-click the blue flower next to the Windows clock, then Quit.
- "Start Veronica when I sign in" is on. You can switch it off under the gear, Settings.
- It can't control apps that run as administrator, for example Task Manager.
- Uninstall: Windows Settings, Apps. It asks if your data should be deleted too.

## New in this build

- New name: **Veronica**, and a new icon, a blue flower. Your notes, alarms and settings move to the new folder, and the old folder stays as a copy.
- Safer keys and clicks: if a button can't be read, has no name, or changes at the last moment, Veronica asks and presses nothing without a yes.
- Alt + Tab with the box open: the box closes and Windows jumps to your next window, with one press.
- The gear and the X grow with the text size of Windows.
- New look: glass like water. Every piece floats alone, is clear, and bends what is behind it at its edge. The letters turn white or black, whatever can be read better.
- For this glass, Veronica looks at the part of the screen behind its own box, only while the box is open. This picture stays in memory for a moment. It is never saved or sent.
- Your own screenshots don't show the Veronica box.
- Ctrl + Alt + Space opens only a search box. The answer comes under it. The same keys, Escape or a click into another app close it.
- No button in the taskbar and not in Alt + Tab.
- Veronica starts hidden when you sign in.
- The window opens in the top right corner of the screen.
- An app that was started by Veronica no longer blocks an update of Veronica.
- "Open the NLU folder in VS Code" gives the file or folder to the app. Before, the app opened empty.
- Typing into other apps: every letter waits until the one before has arrived. Before, letters were wrong in the new Notepad of Windows 11.
- After typing, Veronica reads the text back. It says "I typed ..." only if the text is really there.

## Known limits

- Some apps do not tell what is written in them, for example VS Code and a cell of Excel. Then Veronica says "I typed it, but I can't check it in this app."
- The model does not know every number yet. Round numbers such as 30 or 40 work best for volume and brightness.
- "I'm not capable of this right now." means that Veronica did not understand. Say it shorter or in other words.
- An alarm rings only while the PC is on and awake.
- Windows 10: the window is dark and plain, without glass. This version was not tested on a real Windows 10 PC.
- An answer to a question must be typed on a keyboard. Pasted text and keys from other programs do not count.
