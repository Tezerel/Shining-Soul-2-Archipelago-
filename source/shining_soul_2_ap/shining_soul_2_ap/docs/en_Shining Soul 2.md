# Shining Soul 2

The randomizer is for Shining Soul II on the Game Boy Advance, USA version.

## What does the randomizer change?

Chests, bosses and Klantol's side quests are **checks**: each one gives an item that can belong to any player in the
multiworld. In return, the things you normally get by progressing now come to you as items:

- **Dungeons:** a **Location Unlock** item opens each one. Beating a boss no longer opens the next dungeon.
- **Levels:** **Level Up** items raise your level by 1, 2 or 3. You reach level 2 by yourself, from your first
  kills. After that, monsters don't level you up by default. With the EXP Farm option on, the items raise your
  level limit instead, and you earn the levels by fighting. Either way, you still choose where your stat points go.
- **Skills:** a **Skill** item raises one of your class's skills by 1. You don't get skill points. You start with one
  skill at level 1. [More about skills](#how-do-skills-work).

The rest of the pool is food, healing items, gold and ores, and [traps](#what-do-the-traps-do) if you turn them on.

## What is the goal?

Beat Chaos in Normal mode, then watch the ending until it reaches Klantol castle.

For a much shorter game, set **Goal** to Wizari: you win by beating the boss of Wizari's Palace, the third dungeon, and
going back to Klantol. With Boss Shuffle on, that can be another boss. Only Klantol, Goblin Fort, Grandma Colita's Well,
Giant's Graveyard and Wizari's Palace have checks then: 50 with the other options at their defaults.

For a much longer game, set **Goal** to Advanced Chaos. Once you have beaten Chaos in Normal mode, load your save and
pick Advanced at the title screen: the whole game starts again with much stronger monsters, and you win by beating
Chaos there. Advanced mode has checks of its own, named "Advanced: ..." (every chest, boss, quest and Colosseum rank
again), and its own items: Advanced Location Unlocks and an Advanced Colosseum Rank Unlock. Normal unlocks don't open
anything in Advanced, or the other way round. Your character, level and skills are the same in both modes, and you
can still go back to Normal mode for checks you missed there. The pool also has more Level Ups (up to level 100) and
skill levels (your main skill up to 7). In the tracker, Advanced mode has a map tab of its own.

To get to Chaos, beat Chaos Castle and talk to the bartender in the Klantol tavern, between the two parts of the bar.

## Where do I start?

Play the opening battle, then walk up to reach Klantol. Goblin Fort is open from the start.

## Where are the checks?

There are 192 with the default options:

| Checks | How many | Notes |
|---|---|---|
| Chests | 142 | Bronze, silver, gold and purple ones. Crates don't count, nor does the purple one in Demons' Tower that needs three rare keys. |
| Boss gold chests | 10 | The chest that appears after the final boss of each main dungeon. |
| Bosses | 28 | Mid bosses and side areas too, and beating Captain Robert a second time. Ipa's Palace Shop has no boss: reaching Ipa counts. |
| Side quests | 12 | See below. |

The side quests are Wanby's Toy Ring, the Missing Red Shoe, Rescue Boken, Grandma Colita's Well, the Missing Umbrella,
Ipa's Shop Quest, Rescue Grandson, Rescue Grandpa, Flowers for the Sick Girl, Snow for the Girl, and rescuing
Princess Camille twice.

**Princess Camille** is first in the prison in Wizari's Palace, area 5. The Prison Key is in
Goblin Fort, area 5, where Captain Gully is. If you missed it, go back: it's there on every visit until you've used it. Later she's in Koldazhek Cave, area 5, with the Yeti King.

For **Wanby's Toy Ring**, wait in the castle courtyard for about five and a half minutes. The check counts when the ring
drops.

You can turn on more checks:

- The Royal Colosseum's 10 ranks. **Colosseum Rank Unlock** items open them one by one.
- Zavi's five monster card trades in the tavern.
- The four Klantol Times trades.
- Collecting every monster card.

Chests that need more than one player, or one particular weapon, aren't checks.

## How do skills work?

Skills are always randomized. You start with one skill at level 1: your **main skill**, picked at random for each game.
The other skills stay at 0 until you find them. A game has 21 skill items for your class. Found all together, they
bring your main skill to level 4 or 5, and the others to between 2 and 4. Which skills can go highest is random, so it's
different in every game. The spoiler log shows where each item is.

Your main skill matters most, because the harder dungeons expect it to be at a certain level
(see [below](#when-should-i-go-where)). Two options decide which skills it can be:

- **Spell Primary Allowed** (on by default): it can be a spell. Turn it off to always start with a weapon skill.
- **Expanded Core Spells** (off by default): it can also be one of the spells that are weaker or harder to play with.
  It only works with Spell Primary Allowed on.

| Class | Weapon skills | Spells | Added by Expanded Core Spells |
|---|---|---|---|
| Warrior | Sword, Spear, Axe | | |
| Sorceress | Rod | Blaze, Blast | Freeze, Spark, Inferno |
| Archer | Bow, Spear | Summon | |
| Dragonute | Axe, Flail | | |
| Priestess | Rod, Flail | | Shining Aura |
| Brawler | Claws, Knife | | |
| Dark Wizard | Rod | Demon Breath, Dagger Dance | Venom, Darkness, Morph, Drain |
| Ninja | Sword, Knife | Debris | |

The Warrior's **Counter** and the Brawler's **Evade** don't work in the original game. **Skill Fixes** (on by default)
repairs them and puts them in the item pool:

- **Counter:** hitting a monster just as it starts its own attack does more damage.
- **Evade:** each level gives a 5% chance to dodge a melee hit. It doesn't help against spells and projectiles.
- **Magic Res** (Dragonute) works in the original game, except against the blasts of some bosses, like the Chaos
  Dragon's fire. With Skill Fixes it protects you from those too.

The fixes are by [RandomNelly](https://github.com/RandomNelly/Shining-Soul-2-Mods), and the original Counter fix is by
聆听红蓝. With Skill Fixes off, both skills stay out of the pool. **Warrior Counter Skill In Pool** and **Brawler Evade
Skill In Pool** then put them in anyway, still broken.

## What happens when I get an item?

- Dungeons, levels and skills change right away.
- Other items go into your bag. If it's full, they land at your feet.
- The game screen shows a line for what you find and receive, and when a dungeon unlocks. **On-Screen Messages** turns
  that off. The BizHawk Client window shows it too.

## What do the traps do?

They're off by default. **Trap Percentage** sets how many of the filler items become traps:

| Trap | What happens |
|---|---|
| Near Death | Your HP drops to 1. |
| Exhaustion | Your SP drops to 0. |
| Weakness | Your main skill is level 1 for a minute. If it's still level 1, you get Exhaustion instead. |
| Poison | You lose about a third of your HP over 10 to 15 seconds. It doesn't kill you by itself. |
| Darkness | Your attacks miss a lot for about 12 seconds. |
| Freeze | You walk slowly for about 4 seconds. |
| Stun | You can't move for about 2 seconds. |

Traps only go off in dungeons, one at a time, with at least 20 seconds between them. The ones you get in Klantol wait
for you.

## How does Death Link work?

It's off by default. With **Death Link** on, your death also kills everyone else who has it on, and theirs kills you:
you wake up in Klantol, as after any other death.

- In Klantol and on the world map you're safe.
- Some rooms don't let you die, for example a boss room after the fight. The death then waits for the next room where
  you can.
- Losing in the Royal Colosseum counts as a death.

## When should I go where?

An unlocked dungeon can still be too hard. The randomizer only expects you to go there once you have the main skill you
started with, and your character, at these levels:

| Dungeons | Main skill | Level |
|---|---|---|
| Goblin Fort, Giant's Graveyard, Wizari's Palace, Grandma Colita's Well | 1 | 1 |
| Fairy Spring, Robert's Pirate Ship, Driazhek Desert, Ipa's Palace Shop, Unknown Derelict | 2 | 15 |
| Koldazhek Cave, Demons' Tower, Beast Mountain, Mushroom Forest | 3 | 25 |
| Hottazhek Volcano, Chaos Castle, Underground Labyrinth, Forgotten Dungeon, Ancient Ruins of Heroes | 4 | 35 |

It also expects you to finish the main dungeons of the earlier rows first. You're free to try sooner.

**Level Up Percentage** (50 to 200) sets the difficulty: how many levels the Level Up items give in total. The levels in
these tables go up or down with it, but the monsters stay the same. At 150 it's about 21, 36 and 51 instead of 15, 25 and
35. At 75 it's 11, 19 and 26.

With the Advanced Chaos goal, Advanced mode has the same rows, once Chaos in Normal mode is beaten:

| Advanced dungeons | Main skill | Level |
|---|---|---|
| Goblin Fort, Giant's Graveyard, Wizari's Palace, Grandma Colita's Well | 4 | 51 |
| Fairy Spring, Robert's Pirate Ship, Driazhek Desert, Ipa's Palace Shop, Unknown Derelict | 5 | 64 |
| Koldazhek Cave, Demons' Tower, Beast Mountain, Mushroom Forest | 6 | 74 |
| Hottazhek Volcano, Chaos Castle, Underground Labyrinth, Forgotten Dungeon, Ancient Ruins of Heroes | 7 | 84 |

## Can enemies and bosses be shuffled?

Yes, with Enemy Shuffle and Boss Shuffle. Both are off by default and need a patched ROM, which Archipelago makes from
your own. By default, a moved monster or boss is scaled to the place where it ends up. Chaos always stays at the end.

With Boss Shuffle on, Chaos Castle also has the Chaos Dragon fight in Normal mode, which the game normally keeps for
Advanced. The room with the egg is skipped, so its ores are gone. The dragon's room can hold another boss, and the
dragon can turn up somewhere else. Beating whatever is in the dragon's room is a check (with boss checks on). Without
Boss Shuffle, breaking the egg is a check instead.

Enemy Shuffle has three modes, all across the whole game:

- **Shuffle:** the game's own monsters are moved around. Each kind keeps its number of spots.
- **Randomizer:** every spot gets a random monster.
- **Group Randomizer:** each kind is swapped for another kind for the whole seed. For example, every Orc becomes a
  Lightning Paste.

With either randomizer, the Zavi Card Quest and Collect All Monster Cards are turned off.

## Can the rooms be shuffled?

Yes, with Room Shuffle. It's off by default, needs a patched ROM too, and works with or without the other shuffles.

- **Main Dungeons:** the rooms of the ten main dungeons are mixed, so Goblin Fort's second room can be from Chaos Castle.
- **With Side Areas:** Grandma Colita's Well, the Unknown Derelict, the Forgotten Dungeon and the Ancient Ruins of Heroes
  join in. The other side areas don't change.
- Each dungeon keeps its first room, its number of rooms and its number of chest checks.
- Rooms with a quest or a story scene stay where they are. Princess Camille is still in Wizari's Palace.
- Monsters, their drops and the chests fit the dungeon you are in, not the one the room is from. This is always on with
  Room Shuffle, whatever Enemy Scaling says.
- Mini bosses and final bosses are fought in another boss's arena, at the usual place in the dungeon. Without Boss
  Shuffle it's still the dungeon's own boss. Kraken, Dark Angel and the Holy Guardian of Fire keep their own arena.
- **A chest keeps its name wherever its room goes.** "Chaos Castle Area 3 - Bronze Chest 1" can be in Goblin Fort. The
  tracker shows it in the dungeon where it is now, and the spoiler log lists every room.

## Can the order of the dungeons be shuffled?

Yes, with Dungeon Order Shuffle. It's off by default, needs a patched ROM too, and works with or without the other shuffles.

- Goblin Fort stays first and Chaos Castle last. The eight main dungeons between them trade places, so Demons' Tower can
  come second.
- Monsters, bosses, drops and chests fit the new place: a dungeon that comes early is easy there. This is always on with
  Dungeon Order Shuffle, whatever the scaling options say.
- The table under "When should I go where?" is for the usual order. Yours is in the client's window when you connect, the
  tracker goes by it, and the spoiler log has it too.
- Side areas, the Colosseum and Chaos stay as they are. The short goal turns it off.

Large monsters (the dragons, the giants, the Titan and the Yeti King) only trade places with each other. The monsters
you must beat to open a room's exit can be swapped too: the exit still opens once whatever stands in their place is
beaten. Bosses and scripted fights stay as they are.
