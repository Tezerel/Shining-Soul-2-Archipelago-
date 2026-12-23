"""
Player-facing YAML options for the Shining Soul 2 Archipelago world.

Every option here reflects a decision already made in design discussion --
see the project notes for rationale. Defaults are chosen to match what was
agreed as the "sane default" experience.
"""
from dataclasses import dataclass
from Options import Toggle, DefaultOnToggle, Choice, DeathLink, PerGameCommonOptions, Range


class ClassRandomization(Toggle):
    """Randomize the player's starting class instead of choosing it.

    Off by default -- most players will want to pick their class the normal way.
    """
    display_name = "Class Randomization"
    default = False


class StartingClass(Choice):
    """Which class to play as. ONLY used when Class Randomization is off --
    if Class Randomization is on, this is ignored and a class is rolled at
    generation time instead.

    The skill items are made for this class, so the client gives you this
    class in a New Game, whatever character you pick on the screen.
    """
    display_name = "Starting Class"
    option_warrior = 0
    option_sorceress = 1
    option_archer = 2
    option_dragonute = 3
    option_priestess = 4
    option_brawler = 5
    option_dark_wizard = 6
    option_ninja = 7
    default = 0


class SpellPrimaryAllowed(DefaultOnToggle):
    """Allow spell-type core skills to be selected as a class's guaranteed
    primary skill (not just weapon-type skills).
    """
    display_name = "Spell Primary Allowed"
    default = True


class ExpandedCoreSpells(Toggle):
    """Widen each class's primary-skill candidate list to include ALL of that
    class's damaging spells, not just the hand-picked "core" ones.

    Off by default. The extra (expanded) spells are intentionally less
    reliable/weaker primary-skill picks than the curated core list, so this
    trades some primary-skill viability for more seed variety. This is a
    single global toggle, not per-class.
    """
    display_name = "Expanded Core Spells"
    default = False


class IncludeBossLocations(DefaultOnToggle):
    """Include boss defeats as checks."""
    display_name = "Include Boss Locations"
    default = True


class IncludeColosseumLocations(Toggle):
    """Include the 10 Royal Colosseum ranks as checks. Each Colosseum Rank
    Unlock item opens the next rank; winning a rank no longer does. The
    Colosseum stays closed until you have its Location Unlock and one rank.

    Off by default -- the colosseum is optional side content and not every
    player wants arena grinding tied to their check count.
    """
    display_name = "Include Colosseum Locations"
    default = False


class SkillFixes(DefaultOnToggle):
    """Fix the two class skills that are broken in the original game, and put
    them in the item pool: the Warrior's Counter (extra damage when you catch
    a monster at the right moment) and the Brawler's Evade (5% chance per
    level to dodge a melee hit).

    Needs a patched ROM: the seed comes with a .apss2 patch to open with the
    Archipelago Launcher. With this and all three shuffles off, no patch
    is needed, and the two skills stay out of the pool.

    The fixes are by RandomNelly; the original Counter fix is by 聆听红蓝."""
    display_name = "Skill Fixes"


class WarriorCounterInPool(Toggle):
    """Include the Warrior's Counter skill in the item pool.

    Only matters with Skill Fixes off (with it on, Counter is fixed and
    always in). Off by default: Counter is bugged in the base game.
    """
    display_name = "Warrior Counter Skill In Pool"
    default = False


class BrawlerEvadeInPool(Toggle):
    """Include the Brawler's Evade skill in the item pool.

    Only matters with Skill Fixes off (with it on, Evade is fixed and
    always in). Off by default: Evade does nothing in the base game.
    """
    display_name = "Brawler Evade Skill In Pool"
    default = False


class ExpFarm(Toggle):
    """How Level Up items work.

    Off (default): a Level Up item gives its levels immediately -- no
    grinding needed, you just need the item to drop. Killing monsters never
    levels you up on its own.

    On: a Level Up item only raises your level cap; you still earn the
    levels by killing monsters as normal, up to that cap. Any level gained
    past the cap is taken back.
    """
    display_name = "EXP Farm"
    default = False


class ZaviCardQuest(Toggle):
    """Add Zavi's monster-card quest (Klantol tavern) as 5 checks, one per
    Normal-mode step: Goblin, Gizmo, Viking, Yeti and Cerberus cards.

    Off by default: it means farming monster card drops."""
    display_name = "Zavi's Card Quest"
    default = False


class KlantolTimesQuest(Toggle):
    """Add the Klantol Times trades as 4 checks: Goblin Axe, Leather Hood,
    Bone Shield and China Dress (rare drops)."""
    display_name = "Klantol Times Quest"
    default = False


class CollectAllMonsterCards(Toggle):
    """Add collecting all 145 monster cards (the Librarian's reward) as one
    check. Only logically expected once every area is open.

    Off by default: it's a huge grind."""
    display_name = "Collect All Monster Cards"
    default = False


class EnemyShuffle(Choice):
    """Change which monsters spawn where (needs a patched ROM: the seed comes
    with a .apss2 patch to open with the Archipelago Launcher). Every mode works
    across the whole game. Large monsters only trade places with other large
    ones. Keep Enemy Scaling on unless you want late-game monsters at full
    strength in Goblin Fort.

    Off: the original monsters, no patch needed.
    Shuffle: the game's monsters are moved around. Each kind keeps its number
    of spawn spots.
    Randomizer: every spawn spot gets a random monster.
    Group Randomizer: each kind of monster is swapped for another kind for the
    whole seed, for example every Orc becomes a Lightning Paste.
    With both randomizers, Zavi Card Quest and Collect All Monster Cards are
    turned off.

    Bosses, scripted fights and the Colosseum never change. A room's exit still
    opens once whatever stands in for its key monster is beaten."""
    display_name = "Enemy Shuffle"
    option_off = 0
    option_shuffle = 2
    option_randomizer = 3
    option_group_randomizer = 4
    alias_global = 2
    alias_within_dungeon = 2
    default = 0


class EnemyScaling(DefaultOnToggle):
    """Scale shuffled monsters to the spot they land on: each one takes the
    level of the monster it replaces, with stats and spells to match, but
    stays tougher, weaker or faster than others in its own way. Spellcasters
    also stay out of the very first areas, where one spell would kill you.

    Only matters when Enemy Shuffle is on."""
    display_name = "Enemy Scaling"


class BossShuffle(Toggle):
    """Shuffle the bosses (needs a patched ROM: the seed comes with a .apss2
    patch). Two separate groups trade places:

    - the final bosses of the ten main dungeons
    - Captain Robert, the Desert Worm, the Clones, Gillespie's three fights,
      the Chaos Dragon (which then also appears in Normal mode),
      and the monster groups at the end of the side areas

    The new boss waits in the place's usual arena, and beating it clears that
    place and gives its checks. Kraken, Dark Angel and the Holy Guardian of
    Fire need their own rooms, so those come along with them; the arena they
    push out is used in the place they left. The spoiler log
    lists every boss and arena.

    Captain Gully, the Yeti King, Beast Mountain's bosses and Chaos never
    move."""
    display_name = "Boss Shuffle"
    default = False


class BossScaling(DefaultOnToggle):
    """Scale shuffled bosses to the dungeon they land in: HP, attack,
    defense, special attacks, level and EXP match the boss they replace,
    within about 20%.

    Only matters when Boss Shuffle is on."""
    display_name = "Boss Scaling"


class RoomShuffle(Toggle):
    """Shuffle the rooms of the ten main dungeons (needs a patched ROM: the seed
    comes with a .apss2 patch). Works with or without Enemy Shuffle and Boss
    Shuffle.

    Every dungeon keeps its first room, its number of rooms and its number of
    chest checks; the rooms in between come from all ten dungeons. Monsters are
    always scaled to the dungeon their room is in now, and drop what is usual
    there. A chest keeps its name: "Chaos Castle Area 3 - Bronze Chest 1" can be
    in Goblin Fort. The tracker shows each chest in the dungeon it is in.

    Mini bosses and final bosses are fought in another mini boss's or final
    boss's arena, at the usual place in the dungeon. Kraken, Dark Angel and the
    Holy Guardian of Fire keep their own arena. Rooms with a quest or a story
    scene stay where they are, and side areas are not part of this."""
    display_name = "Room Shuffle"
    default = False


class Goal(Choice):
    """What you have to do to win.

    Chaos: beat Chaos in Normal mode. The whole game.

    Wizari: beat the boss of Wizari's Palace, the third dungeon. Much
    shorter: only Klantol, Goblin Fort, Grandma Colita's Well, Giant's
    Graveyard and Wizari's Palace have checks, plus the first 3 Colosseum
    ranks if those are on. With Boss Shuffle, whichever boss is in Wizari's
    Palace counts.

    Advanced Chaos: beat Chaos in Normal mode, then go on in Advanced mode
    (load the save and pick Advanced) and beat Chaos there. Advanced is the
    whole game again with much stronger monsters, and it has its own
    checks: every chest, boss and quest a second time, with their own
    Advanced Location Unlocks, plus more Level Ups (up to level 100) and
    skill levels (up to 7). About twice as long as Chaos."""
    display_name = "Goal"
    option_chaos = 0
    option_wizari = 1
    option_advanced_chaos = 2
    default = 0


class TrapPercentage(Range):
    """How many of the filler items (consumables, gold, ores) become traps,
    in percent. A trap only goes off in a dungeon, one at a time:

    - Near Death: your HP drops to 1.
    - Exhaustion: your SP drops to 0.
    - Weakness: your main skill is level 1 for a minute.
    - Poison: you lose about a third of your HP.
    - Darkness: your attacks miss a lot for a few seconds.
    - Freeze: you walk slowly for a few seconds.
    - Stun: you can't move for 2 seconds."""
    display_name = "Trap Percentage"
    range_start = 0
    range_end = 100
    default = 0


class OnScreenMessages(DefaultOnToggle):
    """Show a line on the game screen when you find something or receive
    something from another player, when a dungeon unlocks and when a trap
    goes off. The client window shows the same either way."""
    display_name = "On-Screen Messages"


class ShiningSoul2DeathLink(DeathLink):
    """When you die, everyone else with Death Link on dies too. When one of
    them dies, so do you: you wake up in Klantol, as after any other death.

    You're safe in Klantol and on the world map."""


@dataclass
class ShiningSoul2Options(PerGameCommonOptions):
    # NOTE: "local_items" is NOT declared here -- PerGameCommonOptions
    # already provides it automatically for every AP world, as an ItemSet
    # where players type exact item names (e.g. "Warrior Sword Skill") to
    # force those specific items to stay in their own world. An earlier
    # draft redefined it as a plain on/off Toggle here, which not only
    # duplicated something already free but would have collided by name
    # with the real one. Removed -- no per-world code needed for this at all.
    class_randomization: ClassRandomization
    starting_class: StartingClass
    spell_primary_allowed: SpellPrimaryAllowed
    expanded_core_spells: ExpandedCoreSpells
    include_boss_locations: IncludeBossLocations
    include_colosseum_locations: IncludeColosseumLocations
    skill_fixes: SkillFixes
    warrior_counter_in_pool: WarriorCounterInPool
    brawler_evade_in_pool: BrawlerEvadeInPool
    exp_farm: ExpFarm
    zavi_card_quest: ZaviCardQuest
    klantol_times_quest: KlantolTimesQuest
    collect_all_monster_cards: CollectAllMonsterCards
    enemy_shuffle: EnemyShuffle
    enemy_scaling: EnemyScaling
    boss_shuffle: BossShuffle
    boss_scaling: BossScaling
    room_shuffle: RoomShuffle
    death_link: ShiningSoul2DeathLink
    goal: Goal
    trap_percentage: TrapPercentage
    on_screen_messages: OnScreenMessages
