# Veronica: how it works, what it can do, how you use it

Veronica does things on your Windows PC when you type a short sentence. Example: you type `open notepad and set the volume to 30`, and both happen.

It works without internet. Your commands and files stay on your PC. You type to Veronica, it does not listen to your voice.

## 1. Start in 1 minute

1. Double-click the file `Veronica-Setup-...exe`. If Windows says "Windows protected your PC", click **More info**, then **Run anyway**. The file is not signed yet, so do this only if you got it directly from its maker.
2. Press **Ctrl + Alt + Space**. A small search box opens at the top right.
3. Type `open notepad` and press **Enter**.
4. Read the answer under the box: "Notepad is open."

The same keys, **Escape** or a click into another app close the box. Veronica goes on working as a **blue flower** next to the Windows clock (maybe behind the little arrow), so your alarms can ring.

**To end it:** right-click the blue flower, then Quit.

## 2. How it works

1. **You type** what you want.
2. **Veronica understands** the sentence and makes steps from it.
3. **It checks** every step. Is something risky? Then it asks you first. Is it forbidden? Then it says no.
4. **It does** the steps, one after the other.
5. **It tells you** what happened. Many things can be taken back with **Undo**.

## 3. On which Windows it works

| Windows | Does it work? |
|---|---|
| Windows 11 | Yes. It is made and tested here (version 23H2). The clear glass look needs version 22H2 or newer |
| Windows 10, 64 bit | It can be installed, but it was **not tested** on a real Windows 10 PC. The box is dark and plain, without glass |
| Windows 7, 8 and 32 bit | No |
| Mac, Linux, phones | No |

You need about 180 MB on the disk and no administrator rights. Every Windows user on the PC has an own Veronica with own data. A second screen and enlarged display (scaling) are not tested yet.

## 4. How it works in the windows of other apps

Press **Ctrl + Alt + Space** in any app, and the box opens on top of it. Clicking, typing and keys then go to **the app you used just before**. To be sure, say the app first: `switch to notepad`.

| App | Click buttons by name | Type text |
|---|---|---|
| Notepad | Yes | Yes, and it checks the text |
| Edge, Brave | Yes, also buttons on a page | Yes. Checked in Brave |
| Word | Yes | Yes, and it checks the text |
| Excel | Yes | Yes, but it can't check the text in a cell |
| VS Code | Yes | Yes, but it can't check the text |
| File Explorer, Settings | Yes | Not tested |
| Android Studio | **No**, it tells no button names | Not tested |
| Task Manager and other apps with administrator rights | **No** | **No** |
| Terminal, Run box | - | **Never**, for your safety |

Opening and closing works with the apps that are in your Start menu. Other apps than these may work too, but they were not tested. Not sure what you can click? Type `what buttons are there`.

## 5. What it can do

### Apps and windows

| Type this | What happens |
|---|---|
| `open notepad` | The app opens |
| `close notepad` | The app closes. The app itself asks if something is not saved |
| `switch to notepad` | The window comes to the front |
| `put notepad on the left` | The window fills the left half |
| `minimize all windows` | You see the desktop |

### Files

| Type this | What happens |
|---|---|
| `find the budget plan` | It looks for the file by its name |
| `open the ticket pdf` | The file opens |
| `copy the budget plan to the desktop` | A copy is on the desktop |
| `rename the todo file to shopping` | The file has a new name |
| `make a folder called Trip` | A new folder in Documents |
| `delete the old draft` | It **asks**, then the file goes to the Recycle Bin |

### Sound and screen

| Type this | What happens |
|---|---|
| `volume 40` | The volume is 40 |
| `brightness 70` | The brightness is 70 |
| `play the music` | The music goes on |
| `next song` | The next song plays |
| `take a screenshot` | A picture of the screen is saved |

### Time and notes

| Type this | What happens |
|---|---|
| `set a timer for 10 minutes` | It rings after 10 minutes |
| `wake me up at 7 am` | An alarm at 7 |
| `remind me tomorrow at 5 pm to call the bank` | A message tomorrow at 5 |
| `add a note buy milk` | The note is saved |
| `show my notes` | You see your notes |

### Information

| Type this | What happens |
|---|---|
| `how much battery do I have` | The battery in percent |
| `what time is it in Tokyo` | The time there |
| `15% of 2400` | The result |
| `how much space is left on D` | The free space of the drive |

### Typing and keys in other apps

| Type this | What happens |
|---|---|
| `type hello` | "hello" is typed into the app you used before |
| `press ctrl s` | These keys are pressed, for example to save |
| `click Cancel` | The button is clicked |
| `scroll down` | The page moves down |

### Settings and power

| Type this | What happens |
|---|---|
| `is my wifi on` | It tells you |
| `turn off wifi` | Wi-Fi is off |
| `open sound settings` | The page of the Windows settings opens |
| `restart my pc` | It **asks**, then you still have 10 seconds to stop it |

### More in one sentence

- Two things: `open notepad and set the volume to 25`
- Only if something is true: `if the battery is below 30 set the brightness to 40`
- Later: `play music tomorrow at 7 am`

English, Hindi in Latin letters, and a mix of both work.

## 6. When it asks you

| The box says | You type |
|---|---|
| Type yes to do it, or no | The full word **yes** (or haan). "y" is not enough. Read the question first: what you type in the first second does not count |
| Type Y or N | y or n |
| Type a number from 1 to 5, or no | The number of the right file |
| Type your answer | Your own words |

Then press **Enter**. Escape, Stop, or no answer in 2 minutes mean **no**.

It always asks before it deletes, restarts, shuts down or puts the PC to sleep, and before it clicks buttons such as Send, Pay, Buy or Delete. It also asks if it can't read which button a key would press.

**It does not ask** before it closes an app, types, moves or renames. Moving and renaming can be undone.

## 7. What it never does

Also not if you say yes:

- delete files for good or empty the Recycle Bin
- change Windows or program folders
- start programs from files, such as setup.exe
- type into a terminal or the Run box
- change many files at once

## 8. The buttons

| Button | What it does |
|---|---|
| **Stop** | Ends the command. The next steps do not start |
| **Undo** | Takes back the last command. Click again for the one before. Typed text and closed apps can't be taken back |
| **Gear** | Settings, Later plans, Files, Forget my history, Quit |

## 9. Tips and help

| Problem | What to do |
|---|---|
| "I'm not capable of this right now." | Say it shorter, or one thing at a time |
| A number for volume or brightness does not work | Use 30, 35 or 40. It does not know every number yet |
| It can't find a file | Use one word from the file name |
| "Copy it" does not work | Say the file name every time. It does not remember the command before |
| It did the wrong thing | Click Stop, then Undo |
| An alarm did not ring | The PC must be on and awake, Veronica must be running, and the sound must be on. For important alarms, use your phone too |
| The box does not open | Click the blue flower, or start Veronica from the Start menu |
| Letters are hard to read on the glass | Gear, Settings, Glass strength, Frosted |

**Remove Veronica:** Windows Settings, Apps, Veronica, Uninstall. It asks if your data should be deleted too.

More details: [HOW_TO_USE.md](HOW_TO_USE.md).
