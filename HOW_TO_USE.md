# How to use Veronica

## Start

1. Press **Ctrl + Alt + Space**. Only a search box opens. The same keys, Escape or a click into another app close it. (The very first time: open the Start menu and click **Veronica**. After that it starts hidden when you sign in.) The model is ready after about one second. (From the source code: double-click `Veronica.bat`.)
2. The first time, Veronica makes a list of the names of your files (about half a minute). It never reads what is in a file.
3. Write a command and press Enter. **Ctrl + Alt + Space** brings the window to the front from everywhere.
4. The window is one small bar of glass. A card opens under it for a question, the progress and the result, and closes again. Then the last line shows "Last: ...". Move the window by pulling an empty place with the mouse.
5. Escape hides the window. (An **X** is only there when the window came by itself, for example for a reminder.) An open question then gets a No, and a countdown is cancelled. Veronica goes on working: look for the blue flower next to the Windows clock. To really end it, right-click the blue flower, then **Quit**. The gear has Quit too. A right-click on the blue flower also has **Open**.

## The cursor stays here

The Veronica window always comes in the top right corner of the screen. You can drag it to another place. The next time it opens, it is in the corner again.

After every command the cursor blinks in the Veronica box again, so you can type the next command at once. This also happens when a new app opens or Veronica types into another app. It ends when you click another app, use Alt + Tab, press Esc or close the window. Alt + Tab closes the box and jumps to your next window, with one press. If Windows does not give the keyboard back, press Ctrl + Alt + Space.

## How to answer

You answer every question by typing into the command box and pressing Enter. The card says how:

| The card says | Type |
|---|---|
| Type Y or N | y, yes or haan. Or n, no or nahi |
| Type yes to do it, or no | The full word **yes** (or haan). "y" is not enough. Read first: what you type in the first second does not count |
| Type a number from 1 to 5, or no | The number of the file you mean |
| Type your answer | Your own words |

Escape, Stop, the X and no answer in 2 minutes all mean no. If a question comes while you work in another app, Veronica does not take your keyboard. You get the message "I need your answer". Press Ctrl + Alt + Space and type there.

Only keys that you press yourself count, no pasted text and no keys from another program.

English, Hindi in Latin letters, and a mix of both work.

## What it can do

| Group | Examples |
|---|---|
| Apps and files | open notepad / close chrome / open the ticket pdf / make a folder called Trip / delete the old draft |
| Find and sort files | find the budget plan / copy the budget plan to the desktop / move the ticket to documents / rename the todo file to shopping / how much space is left on D / restore the old draft |
| Sound and screen | volume 40 / mute / brightness 70 / play the music / next song / take a screenshot / turn the screen off |
| Information | how much battery do I have / what time is it in Tokyo / 15% of 2400 / how much memory is used |
| Control apps | click Cancel / type hello / press ctrl s / scroll down / show the desktop / put this window on the left |
| Links on a web page (only on Windows. Tested in Brave and Edge, Chrome not yet) | click second link / open the third result / teesra link kholo / open the pricing link |
| Time and notes | wake me up at 7 am / set a timer for 10 minutes / remind me tomorrow at 5 pm to call the bank / add a note buy milk / show my notes |
| Settings and power | is my wifi on / turn off bluetooth / open sound settings / restart my pc / put the pc to sleep |

You can put several things in one sentence: "open notepad and set the volume to 25". Every command stands alone: "copy it" does not know the file of the command before. You can also use a condition: "if the battery is below 30 set the brightness to 40".

- **Links:** say the word "link" or "result". Veronica counts only the links that you can see now, from top to bottom and then from left to right, first to tenth and last. On Google, Bing, DuckDuckGo and Brave Search she counts only results, no menu and no advertisement. If only a part of the name fits, if the link has no name, or if it sounds risky, she asks first. In a later plan she asks at that time.
- **8 settings must be clicked by you:** airplane mode, camera, location, night light, dark mode, do not disturb, battery saver and touchpad. Veronica opens the right page and tells you what to click.
- **Alarms, timers and reminders only ring while the PC is on and awake and Veronica runs.** If one was missed, Veronica asks later: "I missed this ... Run it now?"

## What always asks first

- Delete. It shows the real name of the file. Delete always means the Recycle Bin.
- Restart, shut down and sleep. After your yes there are 10 seconds to stop it: type no or cancel, press Escape, or click Cancel or Stop. For a planned restart or shut down there is a message 5 minutes before, and 60 seconds at the end.
- Buttons such as Send, Pay, Buy, Delete or Uninstall.
- "Press enter" right after typing, and typing into an app that already has text in it.
- Bluetooth off, airplane mode on, touchpad off, camera on, microphone on.
- "Did you mean ...?" if Veronica is not sure what you want.

These steps need the typed word **yes**. Only "Did you mean ...?" also takes "y".

## What it never does

Delete for good, empty the Recycle Bin, change Windows or program folders, start programs from files (setup.exe), type into a terminal or the Run box, or change many files at once. A Yes does not change this.

It also can't control an app that runs as administrator, for example Task Manager. It says so at once, and you do it yourself.

After typing into another app, Veronica reads the text back:

- **I typed "..."**: the text is there, exactly.
- **I typed it, but I can't check it in this app.** The app does not tell its text, for example VS Code or a cell of Excel. Please look yourself.
- **The text did not arrive correctly. It shows: "..."** Veronica stops there. Please correct the text.

These things do not ask, so be careful: closing an app (the app itself asks if something is not saved), typing, moving and renaming files. Moving and renaming can be undone.

## Buttons

- **Stop** ends the command. The part that is just running is finished, the next one does not start.
- **Undo** takes back the last command. Click again for the one before. Some things can't be undone, for example typed text or a closed app. Veronica says so.
- **The gear** opens Settings, Later plans, Files, Forget my history and Quit. The arrow or Escape goes back.
- **Files:** folders that Veronica should leave out of its list of names.
- **Forget my history** deletes the finished commands from this PC for good. After that they can't be undone. Your files, notes, active alarms and reminders stay.
- **Later plans:** everything that is planned, each with a Cancel button.

## Settings

| Setting | At the start | What it does |
|---|---|---|
| Start Veronica when I sign in | on (installed program) | Veronica starts by itself, only as an icon next to the clock. Useful for alarms. It can take about a minute after signing in until the blue flower is there, maybe behind the little arrow |
| Close the Office activation window | on | Clicks "Close" in the activation window of Excel, Word and PowerPoint, nothing else |
| Glass strength | clear | How much you see through the window: clear, normal or frosted. Text stays readable with all three. Without glass (dark and plain): if "Transparency effects" of Windows is off, if battery saver is on, or on Windows 10 |
| Show reminder text in notifications | on | Off: the message only says "Reminder from Veronica" |

The page Settings also shows all other settings, for example how long an alarm rings, and the version of Veronica. All of them are in one file, `settings.json`, each with a short explanation. To change one of the others: quit Veronica, open the file with Notepad, change only the word or number after "value", save, start Veronica. A value that is not possible counts as the start value.

## When something goes wrong

| What you see | What to do |
|---|---|
| "I'm not capable of this right now." | Say it in other words, shorter, one thing at a time. "delete the folder Trip" works, "delete the Trip folder" does not yet |
| Volume or brightness does not work with a number such as 34 | Use a round number: 30, 35, 40. The model does not know all numbers yet |
| "play the ... video" finds nothing | Say "open the ... video" |
| "I can't find ..." | Use one word that is in the name of the file, without a month. "open the march invoice" is read as "changed in March", "find invoice" works |
| It did the wrong thing | Stop, then Undo |
| "I was stopped in the middle of this step ..." | The PC or Veronica ended while it was working. Look if the step is already done. yes does it now, no leaves it |
| "I don't know if I could ..." | An app did not answer in time. Look at the result yourself. Veronica does not try again |
| An alarm made no sound | Veronica does not change the volume. Switch the sound on |
| Veronica does not come | Click the blue flower next to the Windows clock, or start Veronica again from the Start menu |
| "Something went wrong, so I stopped." | An error in Veronica. Try the next command. One line about it is in `log.txt`: the time, the place in the code and the kind of error, never your words or names of files |
| Veronica hangs | End "Veronica" in the Task Manager and start it again. It asks before it goes on with something |

Everything stays on this PC. The model needs no internet.

## Where things are

- **The program:** `%LOCALAPPDATA%\Programs\Veronica`. **Your data:** `%LOCALAPPDATA%\Veronica`. Type these into the address line of the File Explorer. Every Windows user has their own.
- Your saved commands and the files for Undo are locked by Windows: only your Windows account can read them. Your notes are plain text.
- **Uninstall:** Settings of Windows, Apps, Veronica, Uninstall. It asks if your data should be deleted too. The normal answer is No.
- From the source code: the program is the folder "Execute Engine", your data is the folder `data` in it.
