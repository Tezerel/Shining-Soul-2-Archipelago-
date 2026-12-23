# Shining Soul II for Archipelago

A multiworld randomizer for **Shining Soul II** (Game Boy Advance, USA version), made for
[Archipelago](https://archipelago.gg).

Your dungeons, levels, skills and loot are shuffled into a shared pool with the other players' games. A chest in Goblin
Fort might hold someone else's sword, and your key to Wizari's Palace might be in their world. You can also play it
alone.

> **Early test version.** Its parts were tested one by one in the real game, but nobody has played a whole seed from
> start to finish yet. Expect bugs, and please [report them](#found-a-bug).

## Get started

1. Download the files from the [Releases page](https://github.com/Tezerel/Shining-Soul-2-Archipelago-/releases).
2. Make your settings file on the **[settings page](https://tezerel.github.io/Shining-Soul-2-Archipelago-/)**.
3. Follow the **[setup guide](docs/setup_en.md)**.
4. Read the **[game info page](docs/game_info.md)** to see what changes in the game and where the checks are.

| File | What it is |
|---|---|
| `shining_soul_2_ap.apworld` | Adds the game to Archipelago. Everyone who plays this game needs it, and so does whoever generates the multiworld. |
| `ss2_ap.zip` | Optional tracker pack for [PopTracker](https://github.com/black-sliver/PopTracker). |
| `tracker_icons.html` | Optional: gives the tracker the game's own icons, cut from your own ROM, plus pixel icons we drew for the skills that have none. [How to use it](docs/setup_en.md#game-icons-in-the-tracker) |
| `boss_tester.zip` | Optional [boss tester](docs/boss_tester.md): fight any boss at the randomizer's levels, without Archipelago. |
| [`Shining Soul 2.yaml`](Shining%20Soul%202.yaml) | The settings file, with every option explained. |

You also need your own copy of the USA version of Shining Soul II. **There is no ROM here, and we can't help you find
one.**

## How it plays

- **Checks:** chests, bosses and Klantol's side quests, 192 in all with the default options.
- **Dungeons** open with Location Unlock items. Only Goblin Fort is open from the start.
- **Levels** come from Level Up items. If you'd rather earn them by fighting, turn on EXP Farm.
- **Skills** come from items too. You start with one main skill of your class at level 1, random or your pick.
  [How skills work](docs/game_info.md#how-do-skills-work)
- **Goal:** beat Chaos in Normal mode. For a short game, beat the boss of Wizari's Palace instead. For a long one,
  beat Chaos and then the whole game again in Advanced mode, with its own checks.
  [More about the goals](docs/game_info.md#what-is-the-goal)

## Options

| Option | What it does | Default |
|---|---|---|
| Random Class / Set Class | Get a random class, or pick one of the 8 | Your pick |
| Extended Spellbook | Your main skill can include weaker spells | Off |
| Set Main Skill | Pick your main skill yourself, instead of a random one | Do Not Set |
| Skill Fixes | Repairs the Warrior's Counter and the Brawler's Evade, which don't work in the original game, and adds them to the pool. The Dragonute's Magic Res also works against boss blasts | On |
| EXP Farm | Fight for your levels, up to a limit that Level Up items raise | Off |
| Level Up Percentage | The difficulty, 50 to 200: how many levels the Level Up items give in total. 150 is easier, 75 is harder | 100 |
| Include Colosseum Locations | The 10 Royal Colosseum ranks count as checks | Off |
| Zavi Card Quest, Klantol Times Quest, Collect All Monster Cards | Extra checks that need rare monster drops | Off |
| Enemy Shuffle | Moves monsters around the whole game, gives every spot a random monster, or swaps each kind of monster for another | Off |
| Boss Shuffle | Moves the bosses around. Chaos stays at the end | Off |
| Room Shuffle | Mixes the rooms of the ten main dungeons, or of four side areas too. Each keeps its length and its number of checks | Off |
| Dungeon Order Shuffle | Mixes which main dungeon comes when, with monsters, bosses and loot to match. Goblin Fort stays first, Chaos Castle last | Off |
| Goal | Chaos, the much shorter Wizari, or Advanced Chaos (Normal, then Advanced mode) | Chaos |
| Trap Percentage | How many filler items become [traps](docs/game_info.md#what-do-the-traps-do) | 0 |
| Death Link | When you die, everyone else with it on dies too, and the other way around | Off |
| On-Screen Messages | Shows what you find and receive on the game screen | On |

Shuffled enemies, bosses and rooms are scaled to the place where they end up. The settings file explains every option,
including a few that aren't listed here.

## Tracker

The PopTracker pack has a map of the world, and connects to Archipelago to show your items and which checks you can
reach. It follows the checks that the shuffles move. Advanced mode has a map tab of its own.

## Found a bug?

Look at the [known issues](docs/setup_en.md#known-issues) first. If it isn't there,
[open an issue](https://github.com/Tezerel/Shining-Soul-2-Archipelago-/issues). The guide lists
[what to send](docs/setup_en.md#report-a-problem). Never attach a ROM, patched or not.

## Credits

- Made by Tezerel.
- [RandomNelly](https://github.com/RandomNelly/Shining-Soul-2-Mods), for the Warrior Counter, Brawler Evade and Dragonute Magic Res fixes.
  The original Counter fix, for the Chinese version, is by 聆听红蓝. In this randomizer Evade gives 5% per level.
- [Archipelago](https://github.com/ArchipelagoMW/Archipelago), [BizHawk](https://github.com/TASEmulators/BizHawk) and
  [PopTracker](https://github.com/black-sliver/PopTracker), which this runs on.
- [RPGClassics' Shining Soul II shrine](https://tartarus.rpgclassics.com/ss2/), for its item codes, bestiary and
  walkthrough.
- Alex_Ngo's side quest guide on GameFAQs.

## License

This project is free software under the [GNU General Public License, version 3](LICENSE). You may use, change and share
it. If you share it or your own version of it, do that under the same license and with the source code. The source is in
[`source`](source/README.md).

This is a fan project. It isn't affiliated with or endorsed by Sega or the Archipelago team. Shining Soul II belongs to
its owners.
