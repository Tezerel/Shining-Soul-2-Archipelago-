# Shining Soul 2 Multiworld Setup Guide

This is an early test version. Expect rough edges, and please report them (see the end of this page).

## What you need

- [Archipelago](https://github.com/ArchipelagoMW/Archipelago/releases). Tested with 0.6.5 on Windows.
- `shining_soul_2_ap.apworld` from our [Releases page](https://github.com/Tezerel/Shining-Soul-2-Archipelago-/releases). It adds this game to Archipelago.
- [BizHawk](https://github.com/TASEmulators/BizHawk/releases). Tested with 2.10.
- Your own copy of the **USA** version of Shining Soul II. The European and Japanese versions don't work. We can't
  help you find one. The file's MD5 checksum must be `f4a655e23638e79eacf44a456faee6a4`.
- Optional: [PopTracker](https://github.com/black-sliver/PopTracker/releases) and the
  `ss2_ap.zip` tracker pack, also from our Releases page.

## Install

1. Install Archipelago, then open the Archipelago Launcher.
2. Click **Install APWorld** and pick `shining_soul_2_ap.apworld`.
3. Close the Launcher and open it again.

## Make your settings file

The easiest way is the [settings page](https://tezerel.github.io/Shining-Soul-2-Archipelago-/): enter your name, pick your
settings and download the file. Put it in Archipelago's `Players` folder.

Or make it by hand:

1. In the Launcher, click **Generate Template Options**. A folder opens with one file per game.
2. Copy `Shining Soul 2.yaml` into Archipelago's `Players` folder.
3. Open the copy in a text editor, change `name`, and choose your options. Each one is explained in the file.

For a first test, keep the default options and only choose your class (`starting_class`). You can also use our
[`Shining Soul 2.yaml`](https://github.com/Tezerel/Shining-Soul-2-Archipelago-/blob/main/Shining%20Soul%202.yaml),
which lists every option with a short explanation.

Your starting skill is random. The game info page explains
[how skills work](https://github.com/Tezerel/Shining-Soul-2-Archipelago-/blob/main/docs/game_info.md#how-do-skills-work)
and which options change it.

## Make and host a game

1. Put every player's settings file in the `Players` folder. Every game used needs its package installed on this
   computer.
2. Click **Generate** in the Launcher. The result is a zip file in the `output` folder.
3. To host it yourself, click **Host** and pick that zip file. You can also upload it at
   [archipelago.gg](https://archipelago.gg/uploads), but we haven't tested that with this game yet.

## Start playing

Which way depends on your options.

**With Skill Fixes (on by default), Enemy Shuffle, Boss Shuffle, Room Shuffle or Dungeon Order Shuffle, the zip file has a `.apss2` patch file for you:**

1. Extract the `.apss2` file from the zip.
2. In the Launcher, click **Open Patch** and pick it. The first time, Archipelago asks for your Shining Soul II ROM
   and for `EmuHawk.exe` in your BizHawk folder.
3. It makes a new ROM next to the patch file, then opens BizHawk and the client. Your original ROM isn't changed.

**With all three off, there is no patch file:**

1. Open your Shining Soul II ROM in BizHawk.
2. In BizHawk, choose **Tools > Lua Console**, then **Script > Open Script**. Pick
   `data/lua/connector_bizhawk_generic.lua` in your Archipelago folder. Leave the Lua Console open.
3. In the Launcher, click **BizHawk Client**.

**Then, both ways:**

1. At the top of the client, type the server address (`localhost:38281` if you host on the same computer) and click
   **Connect**. Type your player name when it asks.
2. Wait until the client says it's connected, **then** start a **New Game**.

## Important

- **Use a new save. Never connect with a save you want to keep:** the client changes your level, skills and open
  areas to match the multiworld. Without a patch, BizHawk uses your normal Shining Soul II save, so first make a copy
  of your files in BizHawk's `GBA/SaveRAM` folder.
- **Your class comes from the seed.** Pick any character in the game: you get the class from your settings file, or the
  rolled one with Random Class on. Only the suggested name is that of the character you picked.
- **Keep the client open while you play.** If the server connection drops, keep playing: the client remembers your
  checks and sends them when it's back. Chests you open while the client itself is closed don't count, but every chest
  is closed again on your next visit to the dungeon, so you can go back for them.
- **Play in Normal mode.** Only with the Advanced Chaos goal do you go on in Advanced mode, after beating Chaos in
  Normal: load your save and pick Advanced. With the other goals the client leaves Advanced mode alone.
- **Don't close the game during the ending.** The goal is sent when the ending reaches Klantol castle, a few minutes
  after Chaos falls.

## What level should I be?

The randomizer expects you to be at least this strong before it counts on you going to a main dungeon. Nothing stops
you from going in sooner once it's unlocked.

| Dungeon | Your level | Main skill |
|---|---|---|
| Goblin Fort | 1 | 1 |
| Giant's Graveyard | 1 | 1 |
| Wizari's Palace | 1 | 1 |
| Fairy Spring | 15 | 2 |
| Robert's Pirate Ship | 15 | 2 |
| Driazhek Desert | 15 | 2 |
| Koldazhek Cave | 25 | 3 |
| Demons' Tower | 25 | 3 |
| Hottazhek Volcano | 35 | 4 |
| Chaos Castle | 35 | 4 |
| Chaos (final boss) | 35 | 4 |

With the Advanced Chaos goal, Advanced mode asks for the same again, with more: level 51 and main skill 4 for its
first dungeons, then 64 and 5, 74 and 6, and 84 and 7 for its Chaos.

The highest level you can reach is 51, 18 with the short Wizari goal, or 100 with the Advanced Chaos goal (at the default
Level Up Percentage). The side dungeons are on the
[game info page](https://github.com/Tezerel/Shining-Soul-2-Archipelago-/blob/main/docs/game_info.md#when-should-i-go-where).

## Tracker (optional)

1. Put `ss2_ap.zip` in PopTracker's `packs` folder. Don't extract it.
2. Open PopTracker and load **Shining Soul II AP Tracker**.
3. Click **AP** at the top, then enter the server address, your player name and the password (empty if there is none).

Items, checks and what you can reach now update by themselves.

### Game icons in the tracker

The pack has drawn icons, because the game's art can't be shared. `tracker_icons.html` from the Releases page cuts the
real ones out of your own ROM: 31 of the 49 skills and all 8 classes. For the other 18 skills it adds icons we drew in the
same style. Download it, open it in your browser and follow the steps on it. Nothing is uploaded.

## Known issues

- Some rooms have more than one layout, so a chest can stand in another place on your next visit. The number and kind of
  chests don't change, and neither do the checks. A map from a website may show another layout.
- Winning a Colosseum rank counts once you walk out of the arena at the bottom, not when the last monster falls.
- The Colosseum's rank 8 reward can be the Dungeon Map, which opens the Forgotten Dungeon before you have its unlock
  item.
- The Warrior's Counter and the Brawler's Evade only work on the patched ROM. If the client says your ROM isn't patched
  for this seed, open the `.apss2` file with the Launcher and play the ROM it makes.
- "Location Unlock: The Last Battle / Chaos' Domain" does nothing by itself. To reach Chaos, beat Chaos Castle and then
  talk to the bartender in the Klantol tavern, between the two parts of the bar.
- Difficulty with Enemy Shuffle, Boss Shuffle or Room Shuffle on has had very little real play.
- Room Shuffle is new in 0.1.10. Every kind of room was tested automatically, but nobody has played a whole game with it yet.
- With Room Shuffle, a closed exit shows the gate of the dungeon you are in, for example a wooden gate in a castle room.
- With Boss Shuffle, the music may not match the boss. The tracker doesn't show which boss is where, but the spoiler
  log does.
- Only BizHawk is supported, not flash carts or other emulators.

## Report a problem

[Open an issue](https://github.com/Tezerel/Shining-Soul-2-Archipelago-/issues), or tell whoever gave you this test version. Please send:

- What you were doing, what happened, and what you expected.
- The dungeon and area, and your class.
- Your settings file (`.yaml`) and the spoiler log from the zip file.
- The newest `BizHawkClient_....txt` from the `logs` folder in your Archipelago folder.
- A screenshot. For a check that wasn't sent, a BizHawk savestate from just before it helps a lot.

Never send the ROM, patched or not.
