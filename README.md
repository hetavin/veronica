<div align="center">

<img src="veronica.svg" width="140" alt="The blue flower of Veronica">

# Veronica

**Type what you want. Your computer does it.**

[![Version](https://img.shields.io/badge/version-0.1.0-4f6bff?style=for-the-badge)](https://github.com/hetavin/veronica/releases/tag/v0.1.0-pre-released)
[![Build](https://img.shields.io/badge/build-pre--released-ff9f43?style=for-the-badge)](https://github.com/hetavin/veronica/releases/tag/v0.1.0-pre-released)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0c9488?style=for-the-badge)
![macOS](https://img.shields.io/badge/macOS-12%2B-d92b7e?style=for-the-badge)

[![Windows tests](https://github.com/hetavin/veronica/actions/workflows/windows.yml/badge.svg?branch=main)](https://github.com/hetavin/veronica/actions/workflows/windows.yml)
[![Mac tests](https://github.com/hetavin/veronica/actions/workflows/mac.yml/badge.svg?branch=main)](https://github.com/hetavin/veronica/actions/workflows/mac.yml)

[Download](#-download) · [What it can do](#-what-it-can-do) · [Safety](#-safety) · [Guides](#-guides) · [Help find bugs](#-help-find-bugs) · [For developers](#-for-developers)

</div>

Press a shortcut, type a short sentence such as `open notepad and set the volume to 30`, and Veronica does both. It understands English, and Hindi in Latin letters. It works without internet, and your commands and files stay on your computer.

> [!NOTE]
> This is a pre-released version. Automatic tests pass on Windows and macOS, but few people have used it yet. Try it first with files that you don't need.

## 📥 Download

| Your computer | File |
|---|---|
| 🪟 **Windows** 10 or 11, 64 bit | [Veronica-Setup-0.1.0-pre-released.exe](https://github.com/hetavin/veronica/releases/download/v0.1.0-pre-released/Veronica-Setup-0.1.0-pre-released.exe) |
| 🍎 **Mac with an Apple processor** (M1 or newer) | [Veronica-0.1.0-pre-released-arm64.dmg](https://github.com/hetavin/veronica/releases/download/v0.1.0-pre-released/Veronica-0.1.0-pre-released-arm64.dmg) |
| 🍏 **Mac with an Intel processor** | [Veronica-0.1.0-pre-released-x86_64.dmg](https://github.com/hetavin/veronica/releases/download/v0.1.0-pre-released/Veronica-0.1.0-pre-released-x86_64.dmg) |

Not sure which Mac you have? Apple menu, About This Mac.

**The first start shows a warning**, because the apps have no paid signature yet. Go on only if you downloaded the file from this page.

- **Windows:** click "More info", then "Run anyway".
- **macOS 13 or newer:** open System Settings, Privacy & Security, and click "Open Anyway".
- **macOS 12:** open System Preferences, Security & Privacy, General, and click "Open Anyway".

## 🚀 Your first command

1. Press the shortcut. A small box opens.
   - Windows: **Ctrl + Alt + Space**
   - Mac: **Control + Option + Space**. With two or more keyboard languages it is **Control + Option + V**.
2. Type `set a timer for 10 minutes` and press Enter.
3. Read the answer under the box.

## ✨ What it can do

| | | Try this |
|:---:|---|---|
| <img src="docs/icons/apps.svg" width="44" alt=""> | **Apps and windows** | `open notepad`, `switch to chrome`, `put notepad on the left` |
| <img src="docs/icons/files.svg" width="44" alt=""> | **Files** | `find the budget plan`, `copy the budget plan to the desktop`, `make a folder called Trip` |
| <img src="docs/icons/sound.svg" width="44" alt=""> | **Sound and screen** | `volume 40`, `next song`, `take a screenshot` |
| <img src="docs/icons/time.svg" width="44" alt=""> | **Time and notes** | `wake me up at 7 am`, `remind me tomorrow at 5 pm to call the bank`, `add a note buy milk` |
| <img src="docs/icons/typing.svg" width="44" alt=""> | **Clicks and typing in other apps** | `type hello`, `press ctrl s`, `click Cancel` |
| <img src="docs/icons/power.svg" width="44" alt=""> | **Settings and power** | `turn off wifi`, `open sound settings`, `restart my pc` |

Commands can be joined (`open notepad and set the volume to 25`), depend on something (`if the battery is below 30 set the brightness to 40`) or run later (`play music tomorrow at 7 am`).

On a Mac some things are different: Veronica switches only Wi-Fi by itself and opens the settings page for the others, and music works in Music and Spotify. The [Mac guide](VERONICA_ON_A_MAC.md) has the whole list.

## 🛡️ Safety

| | |
|:---:|---|
| <img src="docs/icons/safe.svg" width="44" alt=""> | **It asks before risky steps.** Before it deletes, restarts, shuts down or clicks a button such as "Send" or "Pay", you must type the full word `yes`. No answer means no. |
| <img src="docs/icons/undo.svg" width="44" alt=""> | **Many steps can be taken back.** Undo works for example after moving, renaming or changing the volume. Files go only to the Recycle Bin or Trash, never away for good. |
| <img src="docs/icons/offline.svg" width="44" alt=""> | **It stays on your computer.** No internet, no account. Saved commands are locked, so only your own user can read them. |

It never changes system folders, never types into a terminal and never starts programs from downloaded files.

## 📖 Guides

- 🪟 [Guide for Windows](VERONICA_GUIDE.md)
- 🍎 [Guide for the Mac](VERONICA_ON_A_MAC.md)

## 🐞 Help find bugs

Veronica is new, so your help counts. Try it, and if something goes wrong, **[post it as an issue](https://github.com/hetavin/veronica/issues/new)**. You need a free GitHub account. Please write:

1. What you typed
2. What you expected, and what happened
3. Your system, for example Windows 11 or macOS 15 with an Apple processor
4. The version of Veronica: 0.1.0 pre-released

Issues are public, so please leave out passwords, private words and file names. Look first if [somebody has posted it already](https://github.com/hetavin/veronica/issues).

## 🧩 How it works

1. **Understand.** A small language model on your computer ([Viper-Nlu](https://pypi.org/project/Viper-Nlu/)) turns your sentence into a plan with steps.
2. **Check.** Normal code with fixed rules checks every step, asks you, or refuses.
3. **Do.** The steps run one after the other, and Veronica looks if each one really happened.
4. **Tell.** You read what was done and what was not.

## 🛠️ For developers

**Windows**, with Python 3.10:

```
git clone https://github.com/hetavin/veronica.git
cd veronica
python -m venv venv
venv\Scripts\python -m pip install -r requirements.txt
venv\Scripts\python window.py
```

`python window.py --pretend` only says what it would do and changes nothing.

**Mac:** the Python environment is made by [.github/mac_env.sh](.github/mac_env.sh), and [make_mac.py](make_mac.py) builds the app.

| Branch | What is in it |
|---|---|
| `main` | Published versions |
| `development` | New work for Windows and Mac |

All tests run on GitHub on every change. The rules are in [BRANCH_RULES.md](BRANCH_RULES.md), the safety rules in [ENGINE_RULES.md](ENGINE_RULES.md).
