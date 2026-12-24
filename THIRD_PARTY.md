# Third-party credits and licence scope

The [MIT licence](LICENSE) covers the original code in this repository. It does **not** cover:

## maodus' Rock Band Unplugged tools

This project started from reading [UnpluggedDeluxe](https://github.com/maodus/UnpluggedDeluxe),
[ATMTool](https://github.com/maodus/ATMTool) and [mid2rbu](https://github.com/maodus/mid2rbu) by **maodus**, who worked out
how custom songs could work in this game. The code here is our own implementation, but three short pieces closely follow
theirs. Those repositories had no licence when this was written (December 2026), so the MIT licence does not extend to them:

| Here | Follows |
|---|---|
| `tools/atm.py`: `init_vector()` and the constants in `secret_key()` | ATMTool, `src/atm/atm_header.c` |
| `plugin/hook.S`: `hk_song_init` | UnpluggedDeluxe, `src/hook_game_init.S` |
| `plugin/main.c`: the line that fills the gem info table | UnpluggedDeluxe, `src/custom_loader.c` |

The `.rbu` v2 file format also comes from mid2rbu and UnpluggedDeluxe.

## Software and models used by the portable version

These keep their own licences: Python and its packages (PyTorch, Demucs and others), and
[atracdenc](https://github.com/dcherednik/atracdenc) (LGPL), the ATRAC3 encoder. The RoFormer separation weights are not
included: they are downloaded the first time you import a song.

The licence of atracdenc (LGPL 2.1) is next to it, in `tools/atracdenc/LICENSE`. The on-screen text of the `rbmulti` plugin uses
[Noto Sans](https://github.com/notofonts/latin-greek-cyrillic), under the SIL Open Font License 1.1.

The start screen sound of `rbmulti` (`intro.snd`) uses "439280 schots angry-tiger.wav" by schots (CC0), and "Thunder and
rain on a v.ogg" and "Rain thunder and birds.ogg" (public domain), all from Wikimedia Commons.

## The game

*Rock Band Unplugged*, its songs, charts and artwork (including what appears in the screenshots) belong to their owners.
