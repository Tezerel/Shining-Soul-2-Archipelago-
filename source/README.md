# Source code

This is everything the release files are made from. It's under the [GNU GPL, version 3](../LICENSE).

| Folder | What it is |
|---|---|
| `shining_soul_2_ap/shining_soul_2_ap` | The Archipelago world, the same files as inside `shining_soul_2_ap.apworld` |
| `tools` | The scripts that make its generated files, the tracker pack and the boss tester's data |
| `boss_tester` | The boss tester's script |

## Build it

`python tools/build_apworld.py` makes `dist/shining_soul_2_ap.apworld`. It only needs Python.

The other scripts read your own USA ROM, which isn't here. Put it at
`Shining Soul II (USA)/Shining Soul II (USA).gba` in this folder.

| Script | Makes |
|---|---|
| `tools/find_spawn_groups.py --write` | `data/spawn_groups.py` |
| `tools/build_enemy_scaling_data.py` | `data/monster_stats.py`, `data/scaling_hook.py` |
| `tools/build_boss_visual_hook.py` | `data/boss_visual_hook.py` |
| `tools/build_boss_data.py` | `data/boss_rooms.py` |
| `tools/build_side_boss_data.py` | `data/side_boss_rooms.py` |
| `tools/build_poptracker.py` | The tracker pack. It runs in Archipelago's Python environment and doesn't need the ROM. |
| `tools/build_room_data.py` | `data/rooms.py` |
| `tools/build_icon_page.py` | `web/icons.html`, released as `tracker_icons.html`. Build the tracker pack first; it doesn't need the ROM. |
| `tools/build_yaml_page.py` | The settings page, `docs/index.html`. Run it from an Archipelago source folder that has this world in `worlds`. |
| `tools/build_boss_tester.py` | `boss_tester/boss_tester_data.lua`. Run it from an Archipelago source folder that has this world in `worlds`. |

## Code from others

`data/skill_fixes.py` holds the Warrior Counter, Brawler Evade and Dragonute Magic Res fixes from
[RandomNelly's mods](https://github.com/RandomNelly/Shining-Soul-2-Mods), also GPL version 3. The original Counter fix is
by 聆听红蓝. The file says what was changed.
