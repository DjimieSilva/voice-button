<!-- TEXTO PROPOSTO: por rever pelo Jaime antes de o repositório passar a público -->
# Voice Button

**Português: [LEIA-ME.md](LEIA-ME.md)**

A small red button that stays on your screen. Click it, talk, click again: what you said is typed where your cursor was, in any app. A yellow sticker in the corner keeps your notes, typed or spoken.

Free, open source, and it can work with no internet at all.

![Talking and seeing the text appear](docs/talk.gif)

## Get it

| | |
|---|---|
| **Windows 10 or 11** | [Download Voice-Button-Setup.exe](https://github.com/DjimieSilva/voice-button/releases/latest/download/Voice-Button-Setup.exe) and open it |
| **Mac with Apple chip** | [Download Voice-Button-Mac.zip](https://github.com/DjimieSilva/voice-button/releases/latest/download/Voice-Button-Mac.zip), open it and move the app to Applications. **Experimental: not yet tried on a person's Mac.** Allow Microphone and Accessibility when it asks |

The app is not signed (that costs money every year), so the first time your computer will warn you:

- **Windows:** "Windows protected your PC". Click **More info**, then **Run anyway**.
- **Mac:** try to open it, then go to **System Settings, Privacy & Security** and click **Open Anyway**.

Prefer not to trust a file? Everything is here to read, and you can [run it from the code](#run-it-from-the-code).

## The first time

It asks how your voice becomes text:

- **On this computer.** Free and private, works offline. It looks at your computer and picks a model that fits it. No graphics card needed.
- **On the internet, with Groq.** Fast on any computer, even an old one. Your voice is sent to Groq. Needs a free account there.

OpenAI, Google Gemini and your own server also work, in the menu under Model.

## Use it

| What | How |
|---|---|
| Talk | Click the red button, talk, click again |
| Menu | Point at the button and click the arrow: model, transcripts, prompts, folder, settings |
| Notes | Point at the yellow sticker. Type, or click Speak. Drag notes between Ideas, To do and Quick notes |
| Reminders | Point at a note and click the clock |
| All your notes | Click Board |
| Windows: two apps | Voice Button and Notes each have an icon next to the clock (click the small arrow). Click it for its menu: settings, close, and **Always on** |
| Always on | Off until you turn it on. The app opens with the computer and comes back within seconds if it stops. Close still closes it, until the next start |
| Prompts | Texts you use a lot. Click one to type it, or give it a key |
| Mouse side buttons | In Settings: one to talk, one for Enter |

![Notes](docs/notes.png)

## Your data

- Everything is in one folder, `Voice Button`, inside your user folder: notes as plain `.md` files, recordings, texts and settings. Delete the folder and it is gone.
- With a local model, your voice never leaves the computer. If it fails, it does not try the internet.
- No account, no tracking, no updates behind your back. The app only goes online to download a model or to use a service you chose.
- "Tidy new notes with AI" is off. If you turn it on, new notes are sent to Groq to get a title and a column.
- Keys are kept in Windows Credential Manager or the Mac Keychain, never in a file.
- It listens to the keyboard only if you gave a prompt a key, and only for that key. Nothing you type is saved.

## What was tested

On each release, GitHub opens the app on a clean Windows and a clean Mac and uses it with a real mouse and keyboard: choose and download a model, click, talk, see the text land in another app, use a prompt key, open and write notes, ring an alarm.

| | Computer | Time to write about 6 seconds of speech |
|---|---|---|
| Windows | GitHub, Windows Server 2025, 2 cores, 8 GB, no graphics card | tiny about 1 s, base 2 to 2.5 s, small 6 to 8 s |
| Mac | GitHub, macOS 15, Apple chip, 5 cores, 14 GB | tiny 0.7 s, base 1.3 s, small 4.4 s |

On Windows the installer and uninstaller are tested too.

**Not tested yet:** a real microphone (the tests feed it a computer voice, in English), other languages, Windows 10, a person's Mac, the Always on start after a real restart, Macs with Intel (there is no download for them), several screens, the Whisper turbo model, the online services, and screen recording. If you try one of these, [tell me how it went](https://github.com/DjimieSilva/voice-button/issues).

## Run it from the code

Install [Python 3.11 or newer](https://www.python.org/downloads/), download this repository, and open `Start.cmd` (Windows) or `Start.command` (Mac).

It is plain Python, made to be changed. Open the folder in an AI coding tool and ask for what you want. Comments are in Portuguese, names and screens in English.

| File in `app/` | What it does |
|---|---|
| `ditado.py` | Start here. Records, saves, types the text |
| `sistema/windows.py`, `sistema/mac.py` | Everything that depends on the system, with the same names on both sides |
| `modelos.py`, `local.py` | Models and services; the local model in its own process |
| `botao.py`, `painel.py` | The button and its panels |
| `notas.py`, `folha.py`, `quadro.py`, `colunas.py`, `avisos.py`, `arrumar.py` | Notes, board, reminders, tidying |
| `notepad.py`, `bloco.py` | The notes as an app of their own on Windows; on the Mac they live inside the button |
| `bandeja.py`, `sempre.py` | Windows only: the icons next to the clock, and Always on |

Tests are in `tests/`, and [build.yml](.github/workflows/build.yml) shows exactly how the downloads are made.

Screen recording (Windows only) appears in the menu if you have [ffmpeg](https://ffmpeg.org/download.html).

## Licence

[MIT](LICENSE): use it, change it, share it, sell it. The parts made by others are listed in [THIRD-PARTY.md](THIRD-PARTY.md).

Made by [Jaime Silva](https://jaimesilva.pt).
