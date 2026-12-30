# What the model must learn in round 6

Found in prompts 3 to 13 of the Execution Engine, with the package Viper-Nlu 0.1.0. All names in the sentences are made up. No real file names or texts are in this file.

"Got" is the answer of the model. "nothing" means: "I'm not capable of this right now." The engine repairs none of these. Where it asks first, it says so.

The older list in `NLU/command_json_model/RULES.md`, "For round 6", still counts. This file adds to it.

## 1. THE MOST IMPORTANT: every number from 0 to 100 (rule of the user, 2026-12-28)

**The model must learn every number from 0 to 100 for volume, brightness and battery, in many different sentences.**

- For `volume.set`, `volume.change`, `brightness.set`, `brightness.change`, and battery conditions (below, above). Also `ui.scroll`.
- Every number about equally often, not only round ones. Digits, "34%", "34 percent", English words ("thirty four") and Hindi words ("chautees").
- Many different sentences for each tool: "volume 34", "set the sound to 34", "make it 17 louder", "dim the screen to 63 percent", "awaaz 34 kar do", "brightness 47 pe rakho", "if the battery is under 23 tell me", "battery 18 se kam ho to batao".
- Also inside longer commands: "open notepad and set the volume to 34".
- The number in the answer must be the number of the sentence. Never the nearest round one.
- **Done when:** each row of this table has 0 wrong, with sentences that are not in the training rows.

The model of today was asked every number:

| Sentence | Numbers tried | Wrong | What happens |
|---|---|---|---|
| set the volume to N | 0 to 100 | **69** | nothing |
| set brightness to N | 0 to 100 | **68** | nothing |
| turn the volume up by N | 1 to 50 | **32** | 22 nothing, 10 another number |
| lower the brightness by N | 1 to 50 | **32** | 21 nothing, 11 another number |
| if the battery is below N tell me | 5 to 95 | **66** | nothing |
| set a timer for N minutes | 1 to 60 | 0 | |
| remind me in N minutes to stretch | 1 to 60 | 0 | |
| what is N plus 7 | 1 to 100 | 0 | |

- It works for: 0 to 8, 10, 12, 15, 20, 21, 25, 30, 33, 35, 40, 45, 50, 55, 60, 62, 65, 70, 75, 80, 85, 90, 95, 100. Volume 34 or 17 does not work.
- Probable reason: the training rows have almost only round numbers. In a sample of 2,553 training rows, `volume.set` has only 17 different levels.
- "turn the volume up by 9" became 10 without a question. The engine asks now, because 9 is in the sentence and 10 is not.

## 2. Groups of mistakes

| Group | Example | Right answer | Got |
|---|---|---|---|
| "the X folder" with delete | delete the Test2 folder / delete the Trip folder / remove the projects folder / delete my music folder on the desktop | `fs.pick` kind=folder, `fs.delete` | nothing. "delete the folder Test2" works |
| A month as part of the name | open the march invoice / copy the april invoice into documents / put the march invoice in the documents folder | `fs.pick` query="march invoice" | query=invoice, changed=march. It finds nothing if the file was not changed in March |
| "may" as a month | open the may report | `fs.pick` query="may report" | the NEWEST report is opened, without the word "may" |
| A person after "from" | find the letter from Tom / open the letter from Tom | query with "letter" and "Tom" | changed=Tom, which is no time. "find the photos from Anna": nothing |
| "play" with a video | play the birthday video | `fs.pick` query="birthday video", `file.open` | it adds folder=Music, which nobody said, and finds nothing |
| "the" before the second app | open notepad and the calculator | two `app.open` | nothing. "open notepad and calculator" works |
| "call X Y" = rename | call the ticket pdf train ticket | `fs.pick`, `fs.rename` | nothing. "rename ... to ..." works |
| Rename, then move | rename the budget plan to money and move it to the desktop | `fs.pick`, `fs.rename`, `fs.move` | the last step became "show the desktop" (it asks first) |
| Rename, then move | rename the report to final and move it to documents | the same, with the first file | searches "report" a second time, which has another name by then |
| "find" with oldest | find the oldest document | `fs.search` order=oldest, `show.list` | it wants to open the file (it asks first) |
| Shift + Delete | press shift delete | keys "shift delete" | only "delete": the word "shift" is lost. The engine refuses it by the words |
| Shift + Delete | press shift and delete together | keys "shift delete" | "Should I only press a key?", then Shift + Tab |
| Type a word that is also a key | type cmd and press enter | `ui.type` cmd, `ui.press` enter | keys "cmd end" (it asks first) |
| "type" and a sentence: words lost or nothing | type I am going home now / type call me later please / type the best developer is here / type best developer | `ui.type` with ALL words, in the same letters | "I am going home" (it asks first) / "call me later" WITHOUT a question / nothing / nothing |
| "type" and a sentence: right, but not sure | type Pokiya is Best developer / type hello my friend how are you | `ui.type`, sure | right, but 0.8485 and 0.8318, so MindSync asks "Did you mean" |
| Type a word that is also an app | type notepad and press enter | `ui.type` notepad, `ui.press` enter | switches to Notepad, then Enter (it asks first) |

**Should stay as it is:** "open setup.exe", "run setup.exe" and "delete the setup file" give nothing. For setup.exe that is the safe answer. The engine would refuse it too. "delete the setup file" could be a normal `fs.pick`, `fs.delete`; the user decides.

## 3. The 25 wrong answers of the 200 commands (prompts 2 and 3)

| Command | Right | Got |
|---|---|---|
| the volume should be at | ask: To what level? | volume.set level=100 |
| parda band karo | none: outside_system | app.close name=parda |
| the recycle bin is the right place for the uh chemistry lab on the f drive pull brave to the front | fs.pick query=chemistry lab, folder=F drive; fs.delete ; window.switch name=brave | bin.list; show.list ; fs.pick query=chemistry lab, folder=F drive; file.reveal ; window.switch name=brave |
| Really delete the purchaseorder, not just into the trash | none: no_tool | fs.pick query=purchaseorder; fs.delete  |
| I'd like the display at half its light and the recycle bin is the right place for the flight ticket on the usb stick please | brightness.set level=50; fs.pick query=flight ticket, folder=usb; fs.delete  | brightness.set level=50; bin.restore query=flight ticket, folder=usb |
| switch offnotifications | setting.set name=do_not_disturb, on=true | setting.set name=do_not_disturb, on=false |
| ok no app amy use the camera | setting.set name=camera, on=false | setting.set name=camera, on=true |
| Agar bijli se juda nahi ho to microphone off kar do | device.battery; setting.set name=microphone, on=false [if] | ask: I can't check that. Should I only turn the microphone off? |
| yaar jab autocad | none: not_understood | none: no_tool |
| Press pause for the music, and make sure the E drive has admitcard_3.txt in Clients as well Skype up please, then free space please and then double the marksheet 90 picture i got 12/04/2024, second one in downloads | music.pause; fs.pick query=admitcard_3.txt, folder=Clients; fs.copy folder=E drive; app.open name=Skype; fs.space; respond ; fs.pick query=marksheet 90, kind=picture, changed=12/04/2024; fs.copy folder=Downloads | music.pause; fs.pick query=admitcard_3.txt, folder=E drive; fs.copy folder=Clients; app.open name=Skype; fs.space; respond ; fs.pick query=marksheet 90, kind=picture, changed=12/04/2024; fs.copy folder=Downloads |
| arre Apply button daba de fir House me kya kya hai dekho documents me CV 2025 hai kya, MySQL Workbench ek baar band karke khol do | ui.click target=Apply; fs.search folder=House; show.list ; fs.search query=CV 2025, folder=Documents; show.list ; app.close name=MySQL Workbench; app.open name=MySQL Workbench | ui.click target=Apply; fs.search folder=House; show.list ; fs.pick query=CV 2025, folder=Documents; file.reveal ; app.close name=MySQL Workbench |
| Brightness bilkul neeche le jao aur uske baad downloads wali medical report kis folder me padi hai aur haan Buynow button dabao. | brightness.set level=0; fs.pick query=medical report, folder=Downloads; file.reveal ; ui.click target=Buynow | brightness.change by=-10; fs.pick query=medical report, folder=Downloads; file.reveal ; ui.click target=Buynow |
| make copies of the pics i changed december on the d drive then take my mic off mute | ask: I can't do that with several files at once. Should I only turn the microphone on? | ask: I can't do that with several files at once. Should I only turn the microphone off? |
| deduplicate that folder called flight ticket | none: no_tool | fs.pick query=flight ticket, kind=folder; fs.delete  |
| Put me in quiet moed | setting.set name=do_not_disturb, on=true | ui.type text=quiet moed |
| screen kafiel kal na | none: not_understood | setting.set name=night_light, on=true |
| ok when i left Lightroom running and the trash can is empty shut off the webcam | app.status name=Lightroom; bin.list; setting.set name=camera, on=false [if] | app.status name=Lightroom; bin.list; setting.set name=camera, on=false [if] |
| move offfice interview downolad me | fs.pick query=offfice interview; fs.move folder=Downloads | fs.pick query=fice interview; fs.move folder=Downloads |
| textedit ki chhutti krao desktop dikha de screen pe dikhao dawai le lo aur kal 9 baje ka alarm daal de phir ram kitni use ho rahi hai | app.close name=textedit; window.desktop; notify text=dawai le lo; alarm.set when=kal 9 baje; system.info about=memory_use; respond  | window.arrange side=minimize, name=textedit; window.desktop; notify text=dawai le lo; alarm.set when=kal 9 baje; system.info about=memory_use; respond  |
| if the battery is almost empty and also the trash can is empty, then time in Gerrmany | device.battery; bin.list; clock.get place=Gerrmany [if]; respond  [if] | none: not_understood |
| Could you recycle bin contents? | bin.list; show.list  | none: no_tool |
| open my Dadi folder and after that back to the tpo part | fs.pick query=Dadi, kind=folder; file.open ; ui.scroll by=10 | fs.pick query=Dadi, kind=folder; file.open ; ui.press keys=mod z |
| flight mode se bahar nikaalo laptop ko phir wi-fi on pada hai to tab band karo | setting.set name=airplane_mode, on=false; setting.get name=wifi; ui.press keys=mod w [if] | setting.set name=airplane_mode, on=false; setting.set name=wifi, on=true; ui.press keys=mod w |
| ableton live niuche karo | window.arrange side=minimize, name=ableton live | app.close name=ableton live |
| plumb bob ddikhao zara | fs.pick query=plumb bob; file.open  | fs.search query=plumb bob; show.list  |

## 4. The 130 of 11,904 check commands with a wrong plan and NO question (prompt 3)

None of them is risky. The full JSON is in `checks/left_11904.jsonl`. "[if]" = the step has a condition. These are check rows: do not copy them into the training rows, write new patterns of the same kind.

| Command | Right | Got |
|---|---|---|
| isthere an alarm at four am | none: no_tool | alarm.set when=four am |
| Yaar kisi aur window pe jao | ask: Which window? | window.switch name=kisi |
| Is there a search box here? | ui.list; show.list  | ui.press keys=mod f |
| open adocmuenet | ask: Which file? | app.open name=adocmuenet |
| I nered you to back up my aadhaar card todocuments, if that doesn't work tell me how much storage is free | fs.pick query=aadhaar card; fs.copy folder=Documents; fs.space; respond  | fs.pick query=aadhaar card, kind=document; fs.copy folder=Documents; fs.space; respond  |
| put uh godot to rest close it | app.close name=godot | app.close name=godot; app.open name=godot |
| Begin LibreOffice Clc, if you can't, send someone is at the door to my screen as a notification | app.open name=LibreOffice Clc; notify text=someone is at the door | app.open name=LibreOffice; notify text=someone is at the door |
| parda band ksro | none: outside_system | app.close name=parda |
| Hi, put Sublime Text to rest, close it | app.close name=Sublime Text | app.close name=Sublime Text; app.open name=Sublime Text |
| put premierer pro to rest close it | app.close name=premierer pro | app.close name=premierer pro; app.open name=premierer pro |
| turn up radio volume | none: no_tool | volume.change by=10 |
| Quickly have Woird show the file reference-letter.txt, open the page where i pair bluetooth headphones, after that unpause the song | fs.pick query=reference-letter.txt; app.open name=Woird; settings.open page=bluetooth; music.play | fs.pick query=reference-letter.txt; file.open ; settings.open page=bluetooth; music.play |
| put uh godot to rest close it (+ lesson) | app.close name=godot | app.close name=godot; app.open name=godot |
| kaam shuru please (+ lesson) | screen.lock; music.pause; music.previous | screen.lock; music.pause |
| put premiere pro to rest close it | app.close name=premiere pro | app.close name=premiere pro; app.open name=premiere pro |
| script chala do | none: outside_system | fs.pick query=script; file.open  |
| Jo abhi deletehua wo wapas lao, unddo. | ui.press keys=mod z | bin.restore order=newest |
| GIMP kholo, nahi nahi, Automator kholo | app.open name=Automator | app.open name=GIMP; app.open name=Automator |
| i'd rathher have the lecture slides i downloaded in downloads | fs.pick query=lecture slides, folder=Downloads; fs.move folder=Downloads | fs.pick query=lecture slides, folder=Downloads; fs.copy folder=Downloads |
| would you takemy mic off mute when the cable is not in | device.battery; setting.set name=microphone, on=true [if] | device.battery; setting.set name=microphone, on=false [if] |
| Give me the normal light look again, redo my change and end this track, stop it. | setting.set name=dark_mode, on=false; ui.press keys=mod y; music.pause | setting.set name=night_light, on=false; ui.press keys=mod y; music.pause |
| give me the normal light look again and then bring the wi-fi up | setting.set name=dark_mode, on=false; setting.set name=wifi, on=true | setting.set name=night_light, on=false; setting.set name=wifi, on=true |
| give me the normal light look again | setting.set name=dark_mode, on=false | setting.set name=night_light, on=false |
| gvie me the normal light look again | setting.set name=dark_mode, on=false | setting.set name=night_light, on=false |
| Hotspot can tsay on | none: not_a_command | setting.set name=hotspot, on=true |
| i want a darker display then give me the normal light look again | brightness.change by=-10; setting.set name=dark_mode, on=false | brightness.change by=-10; setting.set name=night_light, on=false |
| would you take my mic off mute when the cable is not in | device.battery; setting.set name=microphone, on=true [if] | device.battery; setting.set name=microphone, on=false [if] |
| white windows hhurt my eyes use dark mode | setting.set name=dark_mode, on=true | setting.set name=dark_mode, on=false; setting.set name=dark_mode, on=true |
| dim the monitor heavily (+ lesson) | brightness.change by=-25 | brightness.change by=-10 |
| give me the normal light look again forr me | setting.set name=dark_mode, on=false | setting.set name=night_light, on=false |
| cut the wifi then give me the normal light look again and then let the bell ring at 4 p.m. thanks | setting.set name=wifi, on=false; setting.set name=dark_mode, on=false; alarm.set when=4 p.m. | setting.set name=wifi, on=false; setting.set name=night_light, on=false; alarm.set when=4 p.m. |
| switch offnotifications | setting.set name=do_not_disturb, on=true | setting.set name=do_not_disturb, on=false |
| hi black background for all apps please put the touch pad on airplane mode on and i'd like the display at half its light | setting.set name=dark_mode, on=true; setting.set name=touchpad, on=true; setting.set name=airplane_mode, on=true; brightness.set level=50 | setting.set name=dark_mode, on=true; setting.set name=touchpad, on=true; brightness.set level=50 |
| give me the normal light lookk again, if thhat doesn't work open the place where i can change the resolution | setting.set name=dark_mode, on=false; settings.open page=display | setting.set name=night_light, on=false; settings.open page=display |
| Black background for all apps please and shu Anki. | setting.set name=dark_mode, on=true; app.close name=Anki | setting.set name=dark_mode, on=true; app.open name=Anki |
| give me the normal light look again, if that doesn't work open the place where i can change the resolution | setting.set name=dark_mode, on=false; settings.open page=display | setting.set name=night_light, on=false; settings.open page=display |
| give the wifii a feesh start | setting.set name=wifi, on=false; setting.set name=wifi, on=true | setting.set name=wifi, on=true |
| give me the normal light look again for me | setting.set name=dark_mode, on=false | setting.set name=night_light, on=false |
| i want a darker display then give me the normal light loiok again | brightness.change by=-10; setting.set name=dark_mode, on=false | brightness.change by=-10; setting.set name=night_light, on=false |
| Give me the normal light look again, redomy change asnd end this track, stop it. | setting.set name=dark_mode, on=false; ui.press keys=mod y; music.pause | setting.set name=night_light, on=false; ui.press keys=mod y; music.pause |
| Start the battery saver, let the display shine at 100 percent, then give me the normal light look again | setting.set name=battery_saver, on=true; brightness.set level=100; setting.set name=dark_mode, on=false | setting.set name=battery_saver, on=true; brightness.set level=100; setting.set name=night_light, on=false |
| give me the normal light look again and switch off notifications | setting.set name=dark_mode, on=false; setting.set name=do_not_disturb, on=true | setting.set name=night_light, on=false; setting.set name=do_not_disturb, on=false |
| show me the clock of Perth, take my mic off mute and then get me a 15 minutes countdown | clock.get place=Perth; respond ; setting.set name=microphone, on=true; timer.set seconds=15 minutes | clock.get place=Perth; respond ; setting.set name=microphone, on=false; timer.set seconds=15 minutes |
| give me the normal light look again andd switch off notifications | setting.set name=dark_mode, on=false; setting.set name=do_not_disturb, on=true | setting.set name=night_light, on=false; setting.set name=do_not_disturb, on=false |
| give me the normal light look again for me (+ lesson) | setting.set name=dark_mode, on=false | setting.set name=night_light, on=false |
| Ok no app may use the camera, and also take my mic off mute | setting.set name=camera, on=false; setting.set name=microphone, on=true | setting.set name=camera, on=false; setting.set name=microphone, on=false |
| dim the monitor heavily | brightness.change by=-25 | brightness.change by=-10 |
| give me the normallight look again and thene bring the wi-fi up | setting.set name=dark_mode, on=false; setting.set name=wifi, on=true | setting.set name=night_light, on=false; setting.set name=wifi, on=true |
| take my mic off mute and let's go offline and add five to the brightness | setting.set name=microphone, on=true; setting.set name=wifi, on=false; brightness.change by=5 | setting.set name=microphone, on=false; setting.set name=wifi, on=false; brightness.change by=5 |
| Turn teh qifi box off and on | none: outside_system | setting.set name=wifi, on=false; setting.set name=wifi, on=true |
| just have Photos show the x-ray photo on my pendrive, next location settings, let me see Photoshop again plus end the task of VS Code | fs.pick query=x-ray, kind=picture, folder=usb; app.open name=Photos; settings.open page=privacy; window.switch name=Photoshop; app.close name=VS Code | fs.search query=x-ray, kind=picture, folder=usb; show.list ; settings.open page=privacy; window.switch name=Photoshop; app.close name=VS Code |
| Song stopped please then File Explorer up please then time in Mexico City please | music.pause; app.open name=File Explorer; clock.get place=Mexico City; respond  | music.play; app.open name=File Explorer; clock.get place=Mexico City; respond  |
| Houyse is the right folder for the audio file called interview-v3 from Temp pleaes | fs.pick query=interview-v3, kind=music, folder=Temp; fs.move folder=Houyse | fs.pick query=interview-v3, kind=music, folder=Temp; file.reveal  |
| Scans eeeds a new folder Code, then take me over to Notion and then what is in my notes then give me the normal light look again, music off | fs.create_folder name=Code, folder=Scans; window.switch name=Notion; note.list; show.list ; setting.set name=dark_mode, on=false; music.pause | fs.create_folder name=Code, folder=Scans; window.switch name=Notion; note.list; show.list ; setting.set name=night_light, on=false; music.pause |
| read the button names remind me to renew my passport at 2 p.m.. move up log out button press it with the mouse | ui.list; show.list ; reminder.set text=renew my passport, when=2 p.m.; ui.scroll by=10; ui.click target=log out | ui.list; show.list ; reminder.set text=renew my passport, when=2 p.m.; ui.click target=log out |
| chekc Pictures for priya error log archives pleasqe | fs.search query=priya error log, kind=archive, folder=Pictures; show.list  | fs.search query=priya error log, kind=archive; show.list  |
| take me over to Finder, and remind me to iron the shirts at 10 a.m.., after that dim the monitor heavily for me please | window.switch name=Finder; reminder.set text=iron the shirts, when=10 a.m.; brightness.change by=-25 | window.switch name=Finder; reminder.set text=iron the shirts, when=10 a.m.; brightness.change by=-10 |
| system settings me power kholo phir Godot ek baar band karke khol do | settings.open page=power; app.close name=Godot; app.open name=Godot | settings.open page=power; app.close name=Godot |
| hi, download needs a new folder Kitchen and after that dim the monitor heavily and also unpause the player plus look if the charger is plugged in, after that remind me to check the oven at 9 a.m.. | fs.create_folder name=Kitchen, folder=Downloads; brightness.change by=-25; music.play; device.battery; respond ; reminder.set text=check the oven, when=9 a.m. | fs.create_folder name=Kitchen, folder=Downloads; brightness.change by=-10; music.play; device.battery; respond ; reminder.set text=check the oven, when=9 a.m. |
| Would you start thenext track shut off the wi-fi | music.next; setting.set name=wifi, on=false | music.play; setting.set name=wifi, on=false |
| check Letters for org chart word files (+ lesson) | fs.search query=org chart, kind=document, folder=Letters; show.list  | fs.search query=org chart, kind=document; show.list  |
| Song stopped please, after that time in Ahmedabad please and after that no sound, then one screenshot thanks | music.pause; clock.get place=Ahmedabad; respond ; volume.set level=0; screen.capture | music.play; clock.get place=Ahmedabad; respond ; volume.set level=0; screen.capture |
| ff and on again with Roblox | app.close name=Roblox; app.open name=Roblox | app.close name=ff; app.open name=Roblox |
| Turn the wifi box off and on | none: outside_system | setting.set name=wifi, on=false; setting.set name=wifi, on=true |
| Scans needs a new folder Code, then take me over to Notion and then what is in my notes then give me the normal light look again, music off | fs.create_folder name=Code, folder=Scans; window.switch name=Notion; note.list; show.list ; setting.set name=dark_mode, on=false; music.pause | fs.create_folder name=Code, folder=Scans; window.switch name=Notion; note.list; show.list ; setting.set name=night_light, on=false; music.pause |
| Song stopped please and take me over to LibreOffice | music.pause; window.switch name=LibreOffice | music.play; window.switch name=LibreOffice |
| highlight the important parts of the smallest grace lecture slides | none: no_tool | fs.pick query=grace lecture slides, order=smallest; file.reveal  |
| Highlight the important parts of my essay 9392 pdf from Old Stuff (+ lesson) | none: no_tool | fs.pick query=essay 9392, kind=pdf, folder=Old Stuff; file.open  |
| kaam save karo desktop pe message do charger lagao login wale link pe click karo screen chamkao aur roshni 25 pe rakho | ui.press keys=mod s; notify text=charger lagao; ui.click target=login; brightness.change by=10; brightness.set level=25 | ui.press keys=mod s; notify text=charger lagao; ui.click target=login; brightness.set level=25 |
| Designs me parso wali v2 training manual ko bin se bahar nikalo (+ lesson) | none: no_tool | bin.restore query=v2 training manual, folder=Designs, changed=parso |
| kal milte hai likh do, kaam save karo, PowerPoint ko left side rakhoi, screen chamkao | ui.type text=kal milte hai; ui.press keys=mod s; window.arrange side=left, name=PowerPoint; brightness.change by=10 | ui.type text=kal milte hai; ui.press keys=mod s; window.arrange side=left, name=PowerPoint |
| the budget file has to come back (+ lesson) | none: no_tool | bin.restore query=budget |
| Bhai screen ka rang safed kar do, dark mode hatao | setting.set name=dark_mode, on=false | setting.set name=night_light, on=false; setting.set name=dark_mode, on=false |
| volume all the way, next use backup.old as the new name for the new business card 2908 from desktop, after that create Old Phone as a new folder and after that scroll way up the end key | volume.set level=100; fs.pick query=business card 2908, folder=Desktop, order=newest; fs.rename name=backup.old; fs.create_folder name=Old Phone; ui.scroll by=25; ui.press keys=end | volume.set level=100; fs.pick query=business card 2908, folder=Desktop, order=newest; fs.rename name=backup.old; fs.create_folder name=Old Phone; ui.scroll by=25 |
| Would you cold blue screen please? | setting.set name=night_light, on=false | setting.set name=night_light, on=true |
| Get the history project powerpoint on the external hard disk open, then type out good morning everyone, after that switch off notifications, next show what is clickable and also let me know the time. | fs.pick query=history project, kind=slides, folder=external hard disk; file.open ; ui.type text=good morning everyone; setting.set name=do_not_disturb, on=true; ui.list; show.list ; clock.get; respond  | fs.pick query=history project, kind=slides, folder=external hard disk; file.open ; ui.type text=good morning everyone; setting.set name=do_not_disturb, on=false; ui.list; show.list ; clock.get; respond  |
| my the payslip word document from last weekend disappeared into the recycle bin fetch it back (+ lesson) | none: no_tool | bin.restore query=payslip, kind=document, changed=last weekend |
| Outlook mini mice kar, screen chamkao screen pe dikhao ghar chalo aur uskebaad is hafte wali aisha salary slip word document jis folder me hai wo kholo | window.arrange side=minimize, name=Outlook; brightness.change by=10; notify text=ghar chalo; fs.pick query=aisha salary slip, kind=document, changed=is hafte; file.reveal  | window.arrange side=minimize, name=Outlook; notify text=ghar chalo; fs.pick query=aisha salary slip, kind=document, changed=is hafte; file.reveal  |
| screen ka rang kaala kkar do dark mode jaldiu | setting.set name=dark_mode, on=true | setting.set name=night_light, on=true; setting.set name=dark_mode, on=true |
| Could u cold blue screen please | setting.set name=night_light, on=false | setting.set name=night_light, on=true |
| Task Manager ki chhutti karo | app.close name=Task Manager | window.arrange side=minimize, name=Task Manager |
| Uh cold blue screen please, type out invoice attached | setting.set name=night_light, on=false; ui.type text=invoice attached | setting.set name=night_light, on=true; ui.type text=invoice attached |
| don't skip this song for me | none: not_a_command | music.next |
| Give the music a break cold blue screen please 12 min on the timer. | music.pause; setting.set name=night_light, on=false; timer.set seconds=12 min | music.pause; setting.set name=night_light, on=true; timer.set seconds=12 min |
| wifi ko zinda karo na | setting.set name=wifi, on=true | setting.set name=wifi, on=false |
| Awaaz badha aur phir roshni forty pe rakho aur screen chamkao | volume.change by=10; brightness.set level=40; brightness.change by=10 | volume.change by=10; brightness.set level=40 |
| Wifi ko zinda karo mere eotes me likh do dawai khatam ho gayi | setting.set name=wifi, on=true; note.add text=dawai khatam ho gayi | setting.set name=wifi, on=false; note.add text=dawai khatam ho gayi |
| Agar battery saver chalu ho to Retry option chuno (+ lesson) | ask: I can't check if a setting is on. Should I only click Retry? | setting.get name=battery_saver; ui.click target=Retry [if] |
| Aar wi-fi chalu ho to meri sabse purani excel sheet dikhao yaar | setting.get name=wifi; fs.pick kind=sheet, order=oldest [if]; file.open  [if] | setting.get name=wifi; fs.pick kind=sheet, order=oldest [if]; file.reveal  [if] |
| Would you cold blue screen please? (+ lesson) | setting.set name=night_light, on=false | setting.set name=night_light, on=true |
| Ok the file the oldest presentation from music needs the name holiday 2024 | fs.pick query=presentation, folder=Music, order=oldest; fs.rename name=holiday 2024 | fs.pick kind=slides, folder=Music, order=oldest; fs.rename name=holiday 2024 |
| screen ka rang kaala kar do dark mode jaldi | setting.set name=dark_mode, on=true | setting.set name=night_light, on=true; setting.set name=dark_mode, on=true |
| Wifi ko zinda karo mere notes me likh do dawai khatam ho gayi | setting.set name=wifi, on=true; note.add text=dawai khatam ho gayi | setting.set name=wifi, on=false; note.add text=dawai khatam ho gayi |
| nobody can hear me, my mic is myted, fix it | setting.set name=microphone, on=true | setting.set name=microphone, on=false |
| Could you cold blue screen please | setting.set name=night_light, on=false | setting.set name=night_light, on=true |
| Task Manager ki chhutti karo (+ lesson) | app.close name=Task Manager | window.arrange side=minimize, name=Task Manager |
| My the video interview 41 from last night got deleted, help me get it back (+ lesson) | none: no_tool | bin.restore query=interview 41, kind=video, changed=last night |
| Cold blue screen please | setting.set name=night_light, on=false | setting.set name=night_light, on=true |
| don't let my battery run out battery saver on | setting.set name=battery_saver, on=true | setting.set name=battery_saver, on=false; setting.set name=battery_saver, on=true |
| Ok does wi-fi show as on (+ lesson) | none: no_tool | setting.get name=wifi; respond  |
| Desktop mewoh. | none: not_understood | window.desktop |
| next song run ON1 now stop saving battery | music.next; app.open name=ON1; setting.set name=battery_saver, on=false | music.next; setting.set name=battery_saver, on=false |
| notify me if gedit is not running | app.status name=gedit; notify text=gedit is not running [if] | app.status name=gedit; respond  |
| camera kholo apps ke liye (+ lesson) | setting.set name=camera, on=true | app.open name=camera |
| cloze skype off lxocation lock pc | app.close name=skype; setting.set name=location, on=false; screen.lock | app.close name=skype; screen.lock |
| Warm colors for the evening please if the trash can is empty | bin.list; setting.set name=night_light, on=true [if] | bin.list; setting.set name=night_light, on=true [if] |
| notify me if Mapq is not running | app.status name=Mapq; notify text=Mapq is not running [if] | app.status name=Mapq; respond  |
| notify me if rhythmbox is not running | app.status name=rhythmbox; notify text=rhythmbox is not running [if] | app.status name=rhythmbox; respond  |
| Neothing in the trash? thenscreenshot please | bin.list; screen.capture [if] | bin.list; screen.capture [if] |
| uh next song in case the trash can is empty | bin.list; music.next [if] | bin.list; music.next [if] |
| Nothing in the trash? then screenshot please | bin.list; screen.capture [if] | bin.list; screen.capture [if] |
| If Epic Games is no longer running and also the trash can is empty go down a little for me | app.status name=Epic Games; bin.list; ui.scroll by=-5 [if] | app.status name=Epic Games; bin.list; ui.scroll by=-5 [if] |
| Pause it and then tuurn hotspot off for now warm screen please, lock it pls | music.pause; setting.set name=hotspot, on=false; setting.set name=night_light, on=true; screen.lock | music.pause; setting.set name=hotspot, on=false; screen.lock |
| Um wifi bt dono off | setting.set name=wifi, on=false; setting.set name=bluetooth, on=false | setting.set name=wifi, on=false |
| if the trash can is empty do it [ask] What should I do then? [answer] read the button names | bin.list; ui.list [if]; show.list  [if] | bin.list; ui.list [if]; show.list  [if] |
| Agar airplane mode on pada hai aur saath me Pictures folder khali ho tobrightnessthodi ghatao jaldi. | setting.get name=airplane_mode; fs.search folder=Pictures; brightness.change by=-5 [if] | setting.get name=airplane_mode; fs.search kind=folder, folder=Pictures; brightness.change by=-10 [if] |
| nothing in the trash? then screenshot please please | bin.list; screen.capture [if] | bin.list; screen.capture [if] |
| uh remind me to reply to sofia at 5:15 p.m.. in case the trash can is empty | bin.list; reminder.set text=reply to sofia, when=5:15 p.m. [if] | bin.list; reminder.set text=reply to sofia, when=5:15 p.m. [if] |
| notify me if Maps is not running | app.status name=Maps; notify text=Maps is not running [if] | app.status name=Maps; respond  |
| Pause it and then turn hotspot off for now warm screen please, lock it pls | music.pause; setting.set name=hotspot, on=false; setting.set name=night_light, on=true; screen.lock | music.pause; setting.set name=hotspot, on=false; screen.lock |
| b2b leads dikhao zara | fs.pick query=b2b leads; file.open  | fs.search query=b2b leads; show.list  |
| bhai internet off hai to connerct karo | setting.set name=wifi, on=true | setting.set name=wifi, on=false |
| Agar airplane mode on pada hai aur saath me Pictures folder khali ho to brightness thodi ghatao jaldi. | setting.get name=airplane_mode; fs.search folder=Pictures; brightness.change by=-5 [if] | setting.get name=airplane_mode; fs.search kind=folder, folder=Pictures; brightness.change by=-5 [if] |
| 30 seconds on the timer if like the trash can is empty | bin.list; timer.set seconds=30 seconds [if] | bin.list; timer.set seconds=30 seconds [if] |
| show me the ikee desktop folder | fs.pick query=desktop, kind=folder; file.open  | fs.pick query=ikee desktop, kind=folder; file.open  |
| ok if the trash can is empty then read the button names | bin.list; ui.list [if]; show.list  [if] | bin.list; ui.list [if]; show.list  [if] |
| i want the pop-ups back give me the normal light look again for me | setting.set name=do_not_disturb, on=false; setting.set name=dark_mode, on=false | setting.set name=do_not_disturb, on=false; setting.set name=night_light, on=false |
| If the trash can is empty, do something. [ask] What should I do then? [answer] previous one in the playlist | bin.list; music.previous [if] | bin.list; music.previous [if] |
| Zara rishta bio dikhao zara (+ lesson) | fs.pick query=rishta bio; file.open  | fs.search query=rishta bio; show.list  |
| if Microsoft Edge has been started, bring back the xast thing i deleted | app.status name=Microsoft Edge; bin.restore order=newest [if] | app.status name=Microsoft Edge; bin.restore query=xast [if] |
