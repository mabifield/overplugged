# 🎸 Overplugged

**English** · [Español](README.es.md)

**Your own songs, a chart editor and multiplayer for *Rock Band Unplugged* (PSP), on PPSSPP.**

*Rock Band Unplugged* came out on PSP in 2009: you play drums, bass, guitar and vocals on your own, jumping from one to
another. Its song store is long gone, and it never let two people play the same song together. This project adds both:

- 🎵 **New songs:** drop in an mp3 and the program writes the chart for all four instruments.
- ✏️ **An editor** to polish that chart, or write one from scratch.
- 🎮 **Two-player multiplayer**, as a team (**COOP**) or against each other (**VERSUS**), over your home network, inside the game's own menu.
- 🔁 **Practice mode:** loop the part that keeps beating you.

![The game's main menu, with the MULTIJUGADOR row](docs/img/menu.jpg)

> *Overplugged* used to be called **RBU Custom Songs**. It's the same project, and the old links still work.
>
> ⚠️ **The tool and the in-game screens are in Spanish for now.** This page gives the Spanish label next to each option,
> so you can find your way around.

**[⬇️ Download the latest version](https://github.com/mabifield/overplugged/releases/latest)**

---

## Contents

- [What you need](#what-you-need)
- [Installation](#installation)
- [Your first song](#your-first-song)
- [The importer](#the-importer)
- [The editor](#the-editor)
- [Multiplayer](#multiplayer)
- [Practice mode](#practice-mode)
- [Troubleshooting](#troubleshooting)
- [How it works](#how-it-works)
- [Licence and credits](#licence-and-credits)
- [Disclaimer](#disclaimer)

## What you need

| | To play | To create songs |
|---|---|---|
| **The game**, **European version (ULES01243)** | ✅ | ✅ |
| **PPSSPP** (Windows, Steam Deck or Linux) | ✅ | To try them out |
| **64-bit Windows 10 or 11** | | ✅ |
| **At least one official DLC song** installed, on every console | ✅ For custom songs | ✅ |
| **The "Constant Motion" DLC** (Dream Theater), used as a template | | ✅ |
| **Internet** | | First time only |

- **There is no game and no music here.** You have to bring your own.
- Other versions, such as the American one, do **not** work.
- A graphics card is optional but makes a big difference: 1-2 minutes per song instead of 20-30.
- On Android you can copy songs over by hand, but this hasn't been tested thoroughly.

## Installation

The [download page](https://github.com/mabifield/overplugged/releases/latest) has two files. Pick one depending on what you want to do:

| File | Who it's for |
|---|---|
| `Overplugged-v….zip` | You want to **create songs**. This is the full tool, plugins included. |
| `Plugins-PPSSPP-….zip` | You only want to **play**: songs someone gave you, multiplayer and practice. |

### A) The full tool (Windows)

1. Right-click the `.zip` → **Properties** → tick **Unblock** → OK.
2. Extract it to a **short** path, such as `C:\RBU`. Windows fails if the path gets too long.
3. Open **`Abrir Overplugged.bat`**. A page opens in your browser and checks whether your PC has everything it needs.
   If Windows shows a warning, click *More info* → *Run anyway*.

Nothing gets installed: everything stays in that folder. The first time you import an audio file it downloads the
instrument separator (~700 MB) and, if your graphics card is supported, what it needs to use it (1-2.5 GB).

### B) Just the plugins (Steam Deck, Linux or another PC)

1. Extract the `.zip` and **close PPSSPP**.
2. Run the installer:
   - **Windows:** double-click `Instalar en Windows.bat`.
   - **Steam Deck or Linux:** in Desktop Mode, right-click `Instalar en Steam Deck o Linux.sh` → *Run in Konsole*. You can
     also run `bash "Instalar en Steam Deck o Linux.sh"` in a terminal.
3. Start the game. If the main menu says **MULTIJUGADOR** where the store used to be, you're all set.

The installer copies the plugins and turns on plugins and networking in PPSSPP. To do it by hand, extract
`Plugins (instalar una vez).zip` into PPSSPP's *memstick* folder and enable *Settings → System → Enable plugins* and
*Settings → Networking → Enable networking/WLAN*.

### Updating

Close the program and drag the new `.zip` onto **`Actualizar.bat`**. Your songs and projects are kept. On your consoles,
run the plugin installer again.

## Your first song

1. Name the file **`Artist - Title.mp3`**: that's where the names shown in the game come from.
2. Drag it onto the page and wait for it to finish.
3. If you like, open it in the editor and polish it.
4. Click **Pasar a PPSSPP** (send to PPSSPP). If you play on another device, extract the song's `.zip`, found in the
   `RELEASES` folder, into its *memstick*.
5. Start the game from the menu, **not from a save state**. The song shows up in the list with a "C" icon.

To remove a song, delete its `PSP/GAME/ULES01243/MUSIC/Z<NAME>` folder.

## The importer

![The song import page](docs/img/importador.jpg)

It turns a song into something the game understands. It accepts:

- **A plain audio file** (mp3, ogg, flac, wav): it separates the instruments and writes the chart by listening to them.
- **A Clone Hero or Rock Band song** (a folder with `notes.chart` or `notes.mid`): it uses that chart. If an instrument is
  missing, the program writes it.
- **A Rock Band 3 package** (`rb3con`).
- **A song already made for this game**, so you can edit it.

It creates all four difficulties (Easy, Medium, Hard and Expert) and the preview clip for the song list. You can adjust:

| Option | What it does |
|---|---|
| **Separar instrumentos** (separation) | *Preciso* (RoFormer) sounds better. *Rápido* (Demucs) takes ~2 min on any PC, but the guitar comes out worse. |
| **Exigencia** (strictness) | How many notes you get. `1` is the default, `1,2` gives fewer (good for metal) and `0,8` gives more. |
| **Dificultad de cada pista** (track difficulty) | Simpler or fuller, instrument by instrument. |
| **Uso del procesador** (CPU usage) | Lower it if your PC runs too hot. |

The automatic chart is a good starting point, but it's **not perfect**. That's what the editor is for.

## The editor

![The editor in highway view](docs/img/editor-autopista.jpg)

It opens in your browser when you click one of your songs. When you save, the song is ready for the game.

- **Three views:** flat, highway (same camera and speed as the game) and multitrack.
- **Notes:** click to place, drag to move or stretch, right-click to delete. With undo, copy and paste.
- **Amount and variety:** one slider removes the least important notes, another changes repeated buttons.
- **Generate** (*Generar*): write a track again, or bring one in from another chart (the piano onto guitar, for example).
- **Fast mode** (*Modo rápido*): record notes by playing along, with the keyboard (`E R I O`) or a controller.
- **Play mode** (*Jugar*, `J`): try the track with your keyboard or a controller and get a score from 0 to 100.
- **Animated help:** rest the mouse on an option and a short animation shows what it does.
- **Solos and effects:** mark the solos and place the game's screen effects wherever you like.
- **Song** (*Canción*): title, artist, genre, list difficulty, preview and volume.

![The editor in multitrack view](docs/img/editor-multipista.jpg)

The shortcuts are listed in the editor's **Atajos** tab. The ones you'll use most: `Space` (play), `V` (change view),
`Ctrl+Z` (undo) and `Ctrl+S` (save).

## Multiplayer

Two people play the same song at the same time, each with their own instruments on their own console: as a team (**COOP**) or
against each other (**VERSUS**).

**Getting started**

1. Both consoles need **the same version** of the plugins (1.1 doesn't connect with 1.0) and must be on the **same Wi-Fi network**. There are no IP
   addresses to type in. It doesn't work over the internet.
2. In the main menu choose **MULTIJUGADOR**. One player picks **CREAR PARTIDA** (create game) and the other
   **UNIRSE A UNA PARTIDA** (join game).
3. The host picks the song and difficulty, and you split the instruments between you.
4. If the other player is missing a custom song, **it's sent automatically**. Afterwards they choose whether to keep it.
   Songs from the game and its DLC are not sent: both of you need to have them.

![Splitting the instruments, with COOP and VERSUS at the top](docs/img/reparto.jpg)

**COOP or VERSUS** (the host switches with **L** and **R** on that screen)

| | COOP | VERSUS |
|---|---|---|
| **Score, multiplier and stars** | Shared: if one of you slips, you both lose the streak | Each player has their own |
| **If someone fails** (with *SIN FALLO* off) | The song ends for both | Whoever fails loses, and the other keeps playing |
| **Solos** | The owner of the instrument plays them | Same, and the other player carries on with their own notes |
| **At the end** | The team's score and what each of you contributed | Who won and why |

| End of a COOP song | End of a VERSUS song |
|---|---|
| ![COOP summary with five diamond stars](docs/img/final-coop.jpg) | ![VERSUS summary showing the winner](docs/img/final-versus.jpg) |

**Diamond stars** (COOP, Expert): beat the gold stars by 5 % and all five turn to diamond. They also show in the summary and,
while you're connected, in the song list.

**What else you can choose on that screen**

| Option | What it does |
|---|---|
| **Modo normal** (normal) | The usual game, shared between two. With *SIN FALLO* (no fail) you can't lose. |
| **Calentamiento** (warm-up) | No phrases: you both play all of your notes. You can't lose. |
| **Supervivencia** (survival) | COOP only. You can lose, and you can jump to any instrument that is free. |
| **Duelo de solos** (solo duel) | You both play the same solos, and the higher percentage wins. |
| **Caos** (chaos) | A random effect every so often: fog, turbo, reversed buttons, a bomb you pass back and forth… |
| **Setlist por turnos** (taking turns) | One of you picks a song, then the other picks the next. |

**While you play**

![The SELECT help panel](docs/img/ayuda.jpg)

In COOP, tap **SELECT** and choose with the D-pad (in VERSUS it only shows the score):

- **►** swap instruments.
- **▼** give your partner some of your overdrive (*éxtasis*).
- **◄** count down to activate overdrive together. At full multiplier, it's worth **×20**.
- **▲** call for help.

**START** pauses both players. You can also change your controls from the pause menu. At the end you get a summary with the
score and accuracy.

## Practice mode

![The practice mode panel](docs/img/practica.jpg)

If you fail a song in single player, choose **PRÁCTICA** on that same screen. Pick a section (by default, where you failed)
and it loops, with no way to lose. **SELECT** changes the section, and **START** exits from that panel.

## Troubleshooting

- **There's no MULTIJUGADOR row.** Enable *plugins* in PPSSPP, check that your game is the European version and start it
  fresh, without loading a save state.
- **The song isn't in the list.** Its `Z…` folder must be inside `PSP/GAME/ULES01243/MUSIC`.
- **The consoles can't find each other.** They must be on the same Wi-Fi. Guest networks often isolate devices from each
  other. On Windows, allow PPSSPP through the firewall.
- **"No tienes esta canción"** (you don't have this song). It's a DLC song that one of you is missing.
- **"Canción dañada"** (damaged song). Your copy is broken: accept, and it's deleted and downloaded again from the host.
- **"Te falta un DLC oficial"** (you're missing an official DLC). The game only lists custom songs if that console has at least one
  official DLC song installed.
- **Extraction error.** Use a shorter folder (`C:\RBU`) or 7-Zip.
- **The template can't be found.** The "Constant Motion" DLC is missing. The page tells you which file to copy and where.

## How it works

1. **Separate:** the song is split into drums, bass, guitar and vocals.
2. **Transcribe:** a model trained on the game's own charts decides where each note goes.
3. **Adapt:** the notes are spread over four buttons and four difficulties, within the limits of the official songs.
4. **Compile:** the files the game reads are generated.

In PPSSPP, the `rbcustoms` plugin loads the songs and `rbmulti` provides multiplayer and practice. No game files are
modified.

| Folder | Contents |
|---|---|
| `tools/` | The importer, the editor and the scripts that build the portable version |
| `plugin/` | `rbcustoms` source code (C) |
| `lab/` | Automated tests with PPSSPP |

The multiplayer code lives in [its own repository](https://github.com/mabifield/overplugged-multiplayer).

## Licence and credits

The original code is under the [MIT licence](LICENSE). Thanks to **maodus**, whose
[UnpluggedDeluxe](https://github.com/maodus/UnpluggedDeluxe), [ATMTool](https://github.com/maodus/ATMTool) and
[mid2rbu](https://github.com/maodus/mid2rbu) opened the way for custom songs in this game. What the licence doesn't cover is
listed in [THIRD_PARTY.md](THIRD_PARTY.md).

## Disclaimer

A non-profit fan project, not affiliated with Harmonix, MTV Games, Electronic Arts, Sony or PPSSPP. *Rock Band* is a
trademark of its owners. The game, its DLC and songs are not included. Use your own copies, and music you have the right to
use.

Made with the help of AI (Claude).
