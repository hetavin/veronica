# All known bugs in Veronica

Found on 2026-12-31 in Veronica 0.1.0 build 1, for Windows and Mac. Sorted from high to low.

**60 bugs: 0 critical, 15 high, 22 medium, 23 low.** Nothing is repaired yet.

| Level | What it means |
|---|---|
| Critical | Data is lost for good, or a risky step runs without a question in normal use. None was found |
| High | A safety check can be avoided, or an important part does not work |
| Medium | Something goes wrong, but only sometimes, or there is an easy way out |
| Low | Small mistakes |

**How they were found:** the whole program code was read, not run on a real computer. "Tried with made-up data" means that the mistake was shown with a small test that touches no real files. "Read in the code" means that nobody has seen it happen yet. **No search finds every bug.** What was not searched is at the end.

## Short list

| Number | Bug | System | Repaired |
|---|---|---|---|
| H1 | "click empty" can empty the Trash without a question | Mac | no |
| H2 | A planned shutdown or restart still starts after you cancelled it | Windows and Mac | no |
| H3 | The check for risky buttons knows only English words | Windows and Mac | no |
| H4 | An early Yes for a later plan can click in the wrong window | Windows and Mac | no |
| H5 | "press tab enter" goes around the check of the button | Windows and Mac | no |
| H6 | A button can be pressed after Veronica said that nothing was pressed | Windows | no |
| H7 | The time of a question or countdown stands still while the Mac sleeps | Mac | no |
| H8 | Veronica can type into the terminal inside VS Code | Windows and Mac | no |
| H9 | Deleting a OneDrive file that is only online may not go to the Recycle Bin | Windows | no |
| H10 | No Stop button while a later plan runs | Windows and Mac | no |
| H11 | One step without a way back blocks Undo completely | Windows and Mac | no |
| H12 | Alarms, reminders and one-time plans are 1 hour wrong after a clock change | Windows and Mac | no |
| H13 | Opening Veronica again shows no box | Mac | no |
| H14 | "Switch to" an app without a window says that it failed | Mac | no |
| H15 | Control + Option + Space can also change the keyboard language | Mac | no |
| M1 | While a Yes is needed, Cmd + V is accepted | Mac | no |
| M2 | "eighty" becomes 8 | Windows and Mac | no |
| M3 | A command is lost if you type a second one while the first waits | Windows and Mac | no |
| M4 | Moving a folder to another drive can put newer work into the Recycle Bin | Windows | no |
| M5 | After an update, one "Deny" can silence all alarms | Mac | no |
| M6 | Started once from the `.dmg`, start at sign-in stays broken | Mac | no |
| M7 | After a new installation Veronica does not start with Windows | Windows | no |
| M8 | Undo of a rename can give a wrong name | Windows and Mac | no |
| M9 | A failed Undo can't be tried again, and the next Undo takes back something else | Windows and Mac | no |
| M10 | Typed words can be saved in the history | Windows and Mac | no |
| M11 | One mistake in settings.json and all settings are lost | Windows and Mac | no |
| M12 | A whole drive can't be left out of the file search | Windows and Mac | no |
| M13 | A damaged file index is not repaired | Windows | no |
| M14 | A copied folder loses the mark "from the internet" | Windows | no |
| M15 | Big number words are calculated wrong | Windows and Mac | no |
| M16 | Wrong time for some cities in the USA | Windows and Mac | no |
| M17 | Nothing can be copied to many USB sticks | Mac | no |
| M18 | "Press cmd plus" does not work, and shortcuts fail on other alphabets | Mac | no |
| M19 | No Undo for deleted files in iCloud | Mac | no |
| M20 | The setting "Show reminder text" off does nothing | Mac | no |
| M21 | "Play music" is refused if Music was just opened | Mac | no |
| M22 | Deleted files may not come back after a restart of the Mac | Mac | no |
| L1 | A date like 15/10 is read as a clock time | Windows and Mac | no |
| L2 | "This morning" becomes tomorrow | Windows and Mac | no |
| L3 | "On mondays" rings only once | Windows and Mac | no |
| L4 | Sizes with a comma are read wrong | Windows and Mac | no |
| L5 | The question about the time refuses good answers | Windows and Mac | no |
| L6 | "A third of" after a division is wrong | Windows and Mac | no |
| L7 | Undo of a copied folder does not say that you changed files in it | Windows and Mac | no |
| L8 | "Delete my data" while uninstalling leaves the old copy | Windows | no |
| L9 | Half a copy can stay after a failed copy | Windows | no |
| L10 | Moving a folder does not check if it fits into the Recycle Bin | Windows | no |
| L11 | Wrong reason when a folder is in use | Windows | no |
| L12 | Undo of "pause" starts only one of two players | Windows and Mac | no |
| L13 | "click ?" can press another button with only a sign | Windows and Mac | no |
| L14 | Music on a Windows N shows a number instead of a sentence | Windows | no |
| L15 | "Which Windows do I have" fails on older Windows 10 | Windows | no |
| L16 | The pretend mode refuses a rename that works for real | Windows and Mac | no |
| L17 | Copying a locked file leaves a half copy | Mac | no |
| L18 | "Leave out this folder" can fail for names with é or ü | Mac | no |
| L19 | Files on a USB stick are called programs | Mac | no |
| L20 | Settings says that start at sign-in is on, although macOS has switched it off | Mac | no |
| L21 | "Show the desktop" leaves Finder windows open | Mac | no |
| L22 | "Press delete" is another key than on the Mac keyboard | Mac | no |
| L23 | Veronica can forget a window in the middle of a step | Mac | no |

## High

### H1. "click empty" can empty the Trash without a question

Veronica refuses "Empty Trash", but the button in the Trash window of the Finder is called only "Empty". She clicks it without a question. Normally the Finder then asks itself. If you have switched that warning off, everything in the Trash is gone for good. "Move to Trash" and "Move to Bin" don't ask either.

- **System:** Mac
- **How sure:** Tried with made-up data for the words. The name of the button in the Finder was not checked on a Mac
- **Where in the code:** tools.json, safety.py, mac_tools.py
- **Repair:** Refuse "Empty" in the Finder, and ask for "trash" and "bin"

### H2. A planned shutdown or restart still starts after you cancelled it

"Shut down at 23:00" shows its warning. Another plan is still running or waiting for your answer. You press Cancel, and Veronica says "I cancelled this plan." When the other plan ends after 23:00, the shutdown starts anyway. The 60-second countdown still comes and can be stopped, but only if you sit at the PC.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data
- **Where in the code:** engine.py, `Later.tick` and `_fire_now`
- **Repair:** Read the plan again directly before it starts, and stop if it is not active any more

### H3. The check for risky buttons knows only English words

On a German or French Windows, "click Löschen" or "click Supprimer" asks nothing. Also a window that asks in German "delete for good?" is not recognised.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data for the words, not with a real German window
- **Where in the code:** tools.json `real_name_has`, windows_tools.py `_about`
- **Repair:** Add the words of other languages, and ask in every small question window if the language is not English

### H4. An early Yes for a later plan can click in the wrong window

"At 6 pm open report.docx and click send". You say Yes when you make the plan. At 6 pm the file opens in a program that is already open. Veronica should ask "Click in this window?", but the early Yes counts for this new question too. She can click Send in another mail.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data for the check, not with a real window
- **Where in the code:** safety.py, `Gate.step` and `_given`
- **Repair:** The early Yes never counts for a question that is new

### H5. "press tab enter" goes around the check of the button

Veronica looks which button Enter would press, then sends Tab and Enter together. Tab moves to the next button, for example Delete. There is no question.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data for the check
- **Where in the code:** windows_tools.py, `find_ui_press` and `ui_press`
- **Repair:** Always ask if Enter or Space comes after another key

### H6. A button can be pressed after Veronica said that nothing was pressed

You say Yes to "click Send". The app hangs for more than 12 seconds. Veronica gives up and asks again. When the app wakes up, the first click still comes. With a second Yes it is sent twice, with a No it is still sent once.

- **System:** Windows
- **How sure:** Tried with made-up data
- **Where in the code:** ui.py, `press_it`
- **Repair:** The old try must look directly before the click if it is too late

### H7. The time of a question or countdown stands still while the Mac sleeps

A planned restart shows its 60 seconds, and you close the lid. The next morning the countdown goes on and the Mac restarts. In the same way a question from the evening is still open in the morning, although after 2 minutes it must count as No (rule d).

- **System:** Mac
- **How sure:** Read in the code, not tried on a real Mac
- **Where in the code:** core.py `Question`, `countdown`, common.py `limited`
- **Repair:** Use a clock that goes on during sleep. If the Mac slept, the answer is No

### H8. Veronica can type into the terminal inside VS Code

"Open notes.txt and type hello" opens the file in VS Code while the cursor is in its terminal. Veronica asks if she should type into this window. After Yes the text goes into the terminal. That breaks rule h.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data
- **Where in the code:** windows_tools.py, `find_ui_type` and `ui_type`
- **Repair:** Check for a terminal again directly before typing

### H9. Deleting a OneDrive file that is only online may not go to the Recycle Bin

A file with the cloud icon is not on the PC. Windows may delete it without the local Recycle Bin. Then it is only in the bin on the OneDrive website, and Veronica offers no Undo. That would break rule e.

- **System:** Windows
- **How sure:** NOT CONFIRMED. Veronica has no check for it, but what Windows really does was not tried
- **Where in the code:** windows_tools.py, `fs_delete`
- **Repair:** Refuse such files, or ask with a clear sentence

### H10. No Stop button while a later plan runs

At 18:00 a planned task with several steps starts. The Stop button is not shown, and Escape only hides the box. A command that you type meanwhile disappears without a word and waits.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data, the real button was not looked at
- **Where in the code:** window.py `_parts`, core.py
- **Repair:** Show Stop as soon as a step of any plan runs

### H11. One step without a way back blocks Undo completely

"Rename setup.exe to setup.txt", then Undo. The way back is forbidden, so nothing is undone, and each new Undo tries the same again. Older changes can't be undone either. The same with apps that have ":" in their name.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data
- **Where in the code:** engine.py, `undo`
- **Repair:** Check each way back alone, and leave out only the forbidden one

### H12. Alarms, reminders and one-time plans are 1 hour wrong after a clock change

In countries with summer time: on the day before the change, "tomorrow at 8 am" rings at 9 am or 7 am. Veronica says the right time, so nobody notices. India is not affected. Repeated alarms are right.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data
- **Where in the code:** when.py, convert.py
- **Repair:** Build the time with the time zone, not with today's distance to world time

### H13. Opening Veronica again shows no box

Veronica runs hidden, for example after sign-in. You double-click her in Applications, and nothing happens. The keys and the icon in the menu bar still work.

- **System:** Mac
- **How sure:** Read in the code, not tried on a real Mac
- **Where in the code:** core.py `start`, window.py
- **Repair:** Show the box when macOS says that the app was opened again

### H14. "Switch to" an app without a window says that it failed

Notes is closed. "Switch to notes and add a note hello" opens Notes, but Veronica says she can't see it, and the note is not written.

- **System:** Mac
- **How sure:** Tried with made-up data
- **Where in the code:** mac_tools.py, `app_open` and `seen_window_switch`
- **Repair:** Wait for the new window before the check

### H15. Control + Option + Space can also change the keyboard language

On a Mac with two keyboard languages, macOS uses the same keys for the next language. The box perhaps does not open, and Veronica does not say why.

- **System:** Mac
- **How sure:** Read in the code, not tried on a real Mac
- **Where in the code:** mac.py `listen`, core.py `KEYS`
- **Repair:** Other keys on a Mac, or a setting for them

## Medium

### M1. While a Yes is needed, Cmd + V is accepted

The word "yes" must be typed. On a Mac it can be pasted with Cmd + V. It still needs a person who presses the keys.

- **System:** Mac
- **How sure:** Tried with made-up data
- **Where in the code:** window.py, `Box.keyPressEvent`
- **Repair:** Throw away all keys with Command, Control or Option while a Yes is needed

### M2. "eighty" becomes 8

"Start a timer for eighty minutes" starts a timer for 8 minutes, without a question. "Seventy" only asks again.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data
- **Where in the code:** convert.py, `NUMBER` and `simple`
- **Repair:** Add seventy and eighty, and never correct the spelling of number words

### M3. A command is lost if you type a second one while the first waits

While the model is loading, you type "open chrome" and then "set an alarm for 7 pm". Only the alarm is done. Nothing tells you that Chrome was forgotten.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data
- **Where in the code:** core.py, `user`
- **Repair:** Keep a list, or leave the second command in the box

### M4. Moving a folder to another drive can put newer work into the Recycle Bin

Copying takes minutes. If you save a file in the folder meanwhile, the new place has the old text, and the new text is in the Recycle Bin. After 5 minutes Veronica says it took too long, but goes on, also after Stop.

- **System:** Windows
- **How sure:** Tried with made-up data, the 5 minutes only read
- **Where in the code:** windows_tools.py, `fs_move` and `_copy`
- **Repair:** Compare both folders again before the old one goes to the Recycle Bin

### M5. After an update, one "Deny" can silence all alarms

A new version is a new app for macOS, so it asks again for the key of the saved data. If you click Deny, the question can come again and again, and reminders don't ring.

- **System:** Mac
- **How sure:** Read in the code, not tried on a real Mac
- **Where in the code:** mac_rings.py, engine.py `ring_due`
- **Repair:** Remember the No, and say one clear sentence

### M6. Started once from the `.dmg`, start at sign-in stays broken

You open Veronica in the window of the `.dmg` and move her to Applications later. The start at sign-in still points to the old place. After the next sign-in she does not run, so alarms don't ring. Switching it on again in Settings repairs it.

- **System:** Mac
- **How sure:** Read in the code, not tried on a real Mac
- **Where in the code:** core.py `start_by_itself`, mac_rings.py
- **Repair:** Ask to move the app first, and repair the old place

### M7. After a new installation Veronica does not start with Windows

You uninstall, keep your data, and install again. Veronica no longer starts by itself, so alarms don't ring until you open her. An update over the old version is fine.

- **System:** Windows
- **How sure:** Read in the code
- **Where in the code:** core.py `start_by_itself`, installer/Veronica.iss
- **Repair:** The uninstaller also deletes `sign_in.json`

### M8. Undo of a rename can give a wrong name

`notes.log` is renamed to `notes.txt`. Undo makes `notes.log.txt` and says that it worked.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data
- **Where in the code:** windows_tools.py `fs_rename`, file_index.py `renamed`
- **Repair:** Undo uses the exact old name

### M9. A failed Undo can't be tried again, and the next Undo takes back something else

You move a file and open it in Word. Undo says "in use". You close Word and press Undo again: the file stays, and an older change, for example the volume, is taken back.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data
- **Where in the code:** engine.py, `undo`
- **Repair:** If nothing was changed, the step stays open for Undo

### M10. Typed words can be saved in the history

"Press enter" after typing asks "You just typed: ...". This question is saved with the words, although Veronica promises not to save them. The file is locked, only your own account can read it.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data
- **Where in the code:** private.py, `hide_record`
- **Repair:** Hide everything after "You just typed"

### M11. One mistake in settings.json and all settings are lost

You edit the file by hand and break a comma, or Notepad saves it with a hidden mark. After the next click in Settings, all other values are the start values again, also the list of folders that must not be searched.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data
- **Where in the code:** settings.py, common.py `load`
- **Repair:** Never write over a file that can't be read, keep a copy and tell the user

### M12. A whole drive can't be left out of the file search

You leave out `E:\`. The names disappear and come back at the next reading. Settings still shows the drive as left out.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data with a small folder, not a real drive
- **Where in the code:** file_index.py, `sync`
- **Repair:** Check the start folder itself too

### M13. A damaged file index is not repaired

After a crash the index file can be damaged. The program that should make it new can't delete it, because it holds the file open. Finding files stops working. "Delete the file index" should help.

- **System:** Windows
- **How sure:** Tried with made-up data, the endless new start only read
- **Where in the code:** file_index.py, `main`
- **Repair:** Close the file before it is deleted

### M14. A copied folder loses the mark "from the internet"

Copy or move a folder with downloaded files to another drive. Windows and Office don't warn any more when you open them. Hidden files become visible. A single file is copied right.

- **System:** Windows
- **How sure:** Tried with made-up data
- **Where in the code:** win.py, `copy_tree`
- **Repair:** Copy each file in the folder like a single file

### M15. Big number words are calculated wrong

"5 thousand crore / 2" gives 5,002,500. Right is 25,000,000,000. The same with "lakh crore" and "thousand million".

- **System:** Windows and Mac
- **How sure:** Tried with made-up data
- **Where in the code:** calc.py, `spoken`
- **Repair:** Multiply by the second big word

### M16. Wrong time for some cities in the USA

"What time is it in Portland Maine" gives the time of Los Angeles, 3 hours wrong.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data
- **Where in the code:** places.py, `look`
- **Repair:** Check that the city's time zone fits the state

### M17. Nothing can be copied to many USB sticks

On sticks with exFAT or FAT every copy is thrown away at the last step: "This disk can't promise that no other file is overwritten". Nothing is lost.

- **System:** Mac
- **How sure:** Read in the code, not tried on a real Mac
- **Where in the code:** mac.py, `copy_file`
- **Repair:** Copy straight to the last name, only if it is free

### M18. "Press cmd plus" does not work, and shortcuts fail on other alphabets

The plus sign needs Shift on a US keyboard, and Veronica does not find it. With a Hindi, Russian or Greek keyboard also cmd + c and cmd + v fail.

- **System:** Mac
- **How sure:** Read in the code, not tried on a real Mac
- **Where in the code:** mac_ui.py, `_code` and `split_keys`
- **Repair:** Use the place of the key on the US keyboard if the letter is not found

### M19. No Undo for deleted files in iCloud

If Desktop and Documents are in iCloud, deleted files go to another Trash. Veronica does not know it, so Undo and "show the trash" don't find the file. It is still in the Trash of macOS.

- **System:** Mac
- **How sure:** Read in the code, not tried on a real Mac
- **Where in the code:** mac.py `is_trash`, mac_tools.py
- **Repair:** Also accept the Trash of iCloud

### M20. The setting "Show reminder text" off does nothing

You switch it off, for example for a presentation. The box still shows the full words of the reminder.

- **System:** Mac
- **How sure:** Read in the code, not tried on a real Mac
- **Where in the code:** core.py, `ring` and `_on_ring`
- **Repair:** Show only "Reminder from Veronica" until you open the box

### M21. "Play music" is refused if Music was just opened

Music is open but has not played yet. Veronica says that no music app plays now.

- **System:** Mac
- **How sure:** Read in the code, not tried on a real Mac
- **Where in the code:** mac.py `players`, mac_tools.py `_music`
- **Repair:** Also count "stopped"

### M22. Deleted files may not come back after a restart of the Mac

Veronica recognises a file by a number of the disk that can change at a restart. Then Undo and "restore" don't find it. The file is still in the Trash.

- **System:** Mac
- **How sure:** Read in the code, not tried on a real Mac. How often the number changes is not known
- **Where in the code:** mac_tools.py, `_to_trash` and `_in_trash`
- **Repair:** Save the fixed name of the disk instead

## Low

### L1. A date like 15/10 is read as a clock time

"Remind me on 15/10" gives today at 15:10, without a question. Only some dates do this, most ask.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data
- **Where in the code:** convert.py
- **Repair:** Read it as a day and month, or ask

### L2. "This morning" becomes tomorrow

At 10:00, "remind me this morning at 9" is planned for tomorrow at 9. Veronica should say that this time is over.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data
- **Where in the code:** convert.py
- **Repair:** Handle it like "today"

### L3. "On mondays" rings only once

"Wake me at 9 am on mondays" makes one alarm for the next Monday.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data
- **Where in the code:** convert.py
- **Repair:** Read it as "every monday", or ask

### L4. Sizes with a comma are read wrong

"Files bigger than 1,500 MB" searches from 500 MB. "1 GB se zyada ka" is read as smaller instead of bigger.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data, not with the model
- **Where in the code:** past.py, `size`
- **Repair:** Read commas, and don't correct very short words

### L5. The question about the time refuses good answers

"Tomorrow at 3" asks "morning or evening?". The answer "in the evening" is not accepted. "7.30 pm" with a dot is never understood. "Tomorrow at 3 pm" works.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data
- **Where in the code:** convert.py
- **Repair:** Accept these answers

### L6. "A third of" after a division is wrong

"100 divided by a third of 30" gives 1,000. Right is 10.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data
- **Where in the code:** calc.py, `signs`
- **Repair:** Put brackets around it

### L7. Undo of a copied folder does not say that you changed files in it

You copy a folder, work in the copy, then Undo. Veronica asks to delete it, but does not say that it was changed. It goes to the Recycle Bin and can come back.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data on Windows
- **Where in the code:** engine.py, `cannot_undo`
- **Repair:** Compare all files in the folder, not only the folder

### L8. "Delete my data" while uninstalling leaves the old copy

For users of the old name MindSync, the folder `Veronica_data_copy_<date>` stays with old notes and history. The question does not tell it.

- **System:** Windows
- **How sure:** Read in the code
- **Where in the code:** installer/Veronica.iss, home.py
- **Repair:** Name these folders in the question and delete them too

### L9. Half a copy can stay after a failed copy

If one file is locked and another is read-only, a folder "Veronica copies ..." stays.

- **System:** Windows
- **How sure:** Tried with made-up data
- **Where in the code:** windows_tools.py, `_copy`
- **Repair:** Also delete read-only files of the own half copy

### L10. Moving a folder does not check if it fits into the Recycle Bin

Deleting checks this, moving to another drive does not. The copy is already there, so nothing is lost.

- **System:** Windows
- **How sure:** Read in the code, what Windows does was not tried
- **Where in the code:** windows_tools.py, `fs_move`
- **Repair:** Use the same check as for deleting

### L11. Wrong reason when a folder is in use

Renaming a folder with an open file says "I only change your own files, not system folders".

- **System:** Windows
- **How sure:** Tried with made-up data
- **Where in the code:** windows_tools.py, `_refused`
- **Repair:** Say "in use"

### L12. Undo of "pause" starts only one of two players

Spotify and Chrome were paused together. Undo starts only one.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data with made-up players
- **Where in the code:** windows_tools.py, `_music`
- **Repair:** Remember all paused players

### L13. "click ?" can press another button with only a sign

In a window with "Save" and "✕", "click ?" chooses "✕", which can close the window.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data with made-up buttons
- **Where in the code:** windows_tools.py, `find_ui_click`
- **Repair:** Compare the real signs if no letter is left

### L14. Music on a Windows N shows a number instead of a sentence

Without the media part of Windows, "pause the music" gives an error number and "maybe done".

- **System:** Windows
- **How sure:** Read in the code
- **Where in the code:** windows_tools.py, `_music`
- **Repair:** A clear sentence, and "nothing changed"

### L15. "Which Windows do I have" fails on older Windows 10

Before the version 20H2 one value is missing, and there is no answer at all.

- **System:** Windows
- **How sure:** Read in the code
- **Where in the code:** windows_tools.py, about line 804
- **Repair:** Leave out the missing part

### L16. The pretend mode refuses a rename that works for real

"report.txt" to "Report.txt" works for real, but the pretend mode says the name is taken.

- **System:** Windows and Mac
- **How sure:** Tried with made-up data
- **Where in the code:** pretend.py, `fs_rename`
- **Repair:** Same exception as in the real tool

### L17. Copying a locked file leaves a half copy

The copy is locked too, so it can't get its name and can't be cleaned up. A file "Veronica copies ..." stays.

- **System:** Mac
- **How sure:** Read in the code, not tried on a real Mac
- **Where in the code:** mac.py, `copy_file`
- **Repair:** Take the lock off the half copy

### L18. "Leave out this folder" can fail for names with é or ü

macOS can write these letters in two ways. Then the private folder stays in the file search.

- **System:** Mac
- **How sure:** Tried with made-up data for the comparison
- **Where in the code:** file_index.py, window.py
- **Repair:** Compare both in the same way of writing

### L19. Files on a USB stick are called programs

On exFAT and FAT sticks every file looks as if it can run. Some endings, such as `.html`, are then refused.

- **System:** Mac
- **How sure:** Read in the code, not tried on a real Mac
- **Where in the code:** mac_safety.py
- **Repair:** Ignore this right on such sticks

### L20. Settings says that start at sign-in is on, although macOS has switched it off

On macOS 13 and newer you can switch it off in Login Items. Veronica does not see that.

- **System:** Mac
- **How sure:** Read in the code, not tried on a real Mac
- **Where in the code:** mac_rings.py, `signs_in`
- **Repair:** Also ask macOS

### L21. "Show the desktop" leaves Finder windows open

All apps are hidden, but not the Finder.

- **System:** Mac
- **How sure:** Read in the code, not tried on a real Mac
- **Where in the code:** mac_tools.py, `window_desktop`
- **Repair:** Hide the Finder too

### L22. "Press delete" is another key than on the Mac keyboard

The key with the name delete on a Mac removes the letter before the cursor. Veronica sends the other delete, which removes the letter after it.

- **System:** Mac
- **How sure:** Read in the code, not tried on a real Mac
- **Where in the code:** mac_ui.py, `CODE`
- **Repair:** On a Mac, "delete" means the normal delete key

### L23. Veronica can forget a window in the middle of a step

After looking at thousands of buttons she cleans her list, and the window in use can be thrown out too. She then says "Open the app first" once. Nothing wrong is clicked.

- **System:** Mac
- **How sure:** Read in the code, not tried on a real Mac
- **Where in the code:** mac_ui.py, `number`
- **Repair:** Never throw out the window in use

## Maybe bugs, to try on a real Mac first

- Undo of a deleted file may need the permission "Full Disk Access". The guide does not name it.
- macOS may slow Veronica down while her box is hidden ("App Nap"). Then alarms could ring late.

## Known limits, not counted as bugs

- The command model misunderstands some sentences. They are listed in `MODEL_ROUND_6.md`.
- The apps have no paid signature, so Windows and macOS warn at the first start.
- Older open points are in `ENGINE_PROGRESS.md` under "Open problems".

## What was not searched

- A real Mac of a person, macOS 12, 13 and 14, two screens, Stage Manager
- Windows in another language, real OneDrive files, a real install and uninstall
- The old window (`old_window.py`), the test programs, and the parts of other makers (Qt, onnxruntime)
