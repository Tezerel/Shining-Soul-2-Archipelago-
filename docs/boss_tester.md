# Boss tester

Fight any boss of Shining Soul II at the level the randomizer expects you to have when you meet it, scaled the way
Boss Shuffle scales it. It's a script for BizHawk, for trying out classes, skills and balance. You don't need it to play
the randomizer, and it doesn't use Archipelago.

You need Windows, [BizHawk](https://github.com/TASEmulators/BizHawk) 2.10 and your own copy of the USA version of
Shining Soul II. **There is no ROM in the download.**

## Start it

1. Download `boss_tester.zip` from the [Releases page](https://github.com/Tezerel/Shining-Soul-2-Archipelago-/releases)
   and unzip it to a folder of its own.
2. Open your Shining Soul II ROM in BizHawk.
3. Open **Tools > Lua Console**, then **Script > Open Script**, and pick `boss_tester.lua`.
4. The first time, it sets itself up. This takes about half a minute. Don't press anything until it says **Ready**.
5. Press **Retry boss** to start the fight it shows, or pick another one.

During the setup it copies your ROM into its folder with some empty space added, opens that copy, plays the start of a new
game on it and makes a savestate. Your own ROM and your saves aren't changed.

**Never share the ROM copy or the savestate it makes.** They contain the game.

## The buttons

| Button | What it does |
|---|---|
| Previous / Retry / Next boss | Goes through the 23 fights of the stage |
| Change class | The next of the 8 classes |
| Change main skill | The next main skill of that class |
| Stat points | Leaves the points of your level unspent, puts them all in one stat, or spreads them evenly |
| Fast-forward | Speeds the game up, for the boss speeches |
| Previous / Next stage | Changes your level and how strong the bosses are |
| Full heal + 10 Herbs | Refills your HP, SP and Herbs |

You have your class's starting weapons, no armour, and only your main skill. Your level and EXP stay the same during a
fight.

## The stages

| Stage | Dungeon | Level | Main skill |
|---|---|---|---|
| 1 | Goblin Fort | 2 | 1 |
| 2 | Fairy Spring | 15 | 2 |
| 3 | Koldazhek Cave | 25 | 3 |
| 4 | Hottazhek Volcano | 35 | 4 |
| 5 | Goblin Fort (Advanced) | 51 | 4 |
| 6 | Fairy Spring (Advanced) | 64 | 5 |
| 7 | Koldazhek Cave (Advanced) | 74 | 6 |
| 8 | Hottazhek Volcano (Advanced) | 84 | 7 |

These are the lowest levels the randomizer's logic allows there, so in a real game you're often stronger.

## If something goes wrong

- **"This isn't an unchanged Shining Soul II (USA) ROM":** it only works with the USA version, without any patches.
- **The setup stopped or didn't work:** close the script and open it again.
- **It still doesn't work:** delete `boss_tester_start.State` and the ROM copy from its folder, and start over.
- **Wizari doesn't take damage:** that's normal. She only takes damage through her portrait.

Tell us about anything else on the [issues page](https://github.com/Tezerel/Shining-Soul-2-Archipelago-/issues).
