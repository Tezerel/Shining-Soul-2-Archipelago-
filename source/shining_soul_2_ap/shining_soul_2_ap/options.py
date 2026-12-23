"""
Player-facing YAML options for the Shining Soul 2 Archipelago world.

Every option here reflects a decision already made in design discussion --
see the project notes for rationale. Defaults are chosen to match what was
agreed as the "sane default" experience.
"""
from dataclasses import dataclass
from .data.spheres import MAX_LEVEL_PERCENT
from Options import Toggle, DefaultOnToggle, Choice, DeathLink, PerGameCommonOptions, Range


class ClassRandomization(Toggle):
    """Get a random class, rolled when the game is generated. Set Class and
    Set Main Skill do nothing then."""
    display_name = "Random Class"
    default = False


class StartingClass(Choice):
    """The class you play. Ignored when Random Class is on.

    The skill items are made for this class, so the client forces it in a New
    Game, whatever character you pick on the screen.
    """
    display_name = "Set Class"
    option_warrior = 0
    option_sorceress = 1
    option_archer = 2
    option_dragonute = 3
    option_priestess = 4
    option_brawler = 5
    option_dark_wizard = 6
    option_ninja = 7
    default = 0


class ExpandedCoreSpells(Toggle):
    """Your main skill can also be one of your class's weaker spells, the ones
    that are harder to play with.

    Off: only a weapon skill, or Blaze or Blast (Sorceress), or Demon Breath
    or Dagger Dance (Dark Wizard)."""
    display_name = "Extended Spellbook"
    default = False


class MainSkill(Choice):
    """The skill you start with, which the logic counts on. do_not_set picks
    one of your class's main skills at random. Ignored when Random Class is on.

    It has to be a main skill of the class in Set Class:
    Warrior: sword, spear, axe. Sorceress: rod, blaze, blast.
    Archer: bow, spear. Dragonute: axe, flail. Priestess: rod, flail.
    Brawler: claws, knife. Dark Wizard: rod, demon_breath, dagger_dance.
    Ninja: sword, knife.
    Only with Extended Spellbook: freeze, spark, inferno (Sorceress), summon
    (Archer), shining_aura (Priestess), venom, darkness, morph, drain (Dark
    Wizard), debris (Ninja)."""
    display_name = "Set Main Skill"
    option_do_not_set = 0
    option_sword = 1
    option_spear = 2
    option_axe = 3
    option_rod = 4
    option_bow = 5
    option_flail = 6
    option_claws = 7
    option_knife = 8
    option_blaze = 9
    option_blast = 10
    option_demon_breath = 11
    option_dagger_dance = 12
    option_freeze = 13
    option_spark = 14
    option_inferno = 15
    option_summon = 16
    option_shining_aura = 17
    option_venom = 18
    option_darkness = 19
    option_morph = 20
    option_drain = 21
    option_debris = 22
    default = 0

    @classmethod
    def from_text(cls, text: str) -> "MainSkill":
        # Archipelago's own "random" would pick any class's skill.
        return super().from_text("do_not_set" if text.lower() == "random" else text)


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
    """Fix the class skills that are broken in the original game. The
    Warrior's Counter (extra damage when you catch a monster at the right
    moment) and the Brawler's Evade (5% chance per level to dodge a melee hit)
    go in the item pool. The Dragonute's Magic Res also protects from the
    fire and dark blasts of some bosses, which it ignored before.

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


class LevelUpPercentage(Range):
    """The difficulty: how many levels the Level Up items give in total, in
    percent of the usual amount. Monsters stay the same.

    100: 49 levels by the end, 98 with the Advanced goal. You arrive at about
    level 15, 25 and 35 in the second, third and fourth group of dungeons.
    150: easier, about level 21, 36 and 51 there. 200: much easier.
    75: harder, about level 11, 19 and 26 there. 50: much harder.

    More levels take more items, so there is less filler. The logic expects
    the higher or lower levels, so you can't get stuck either way."""
    display_name = "Level Up Percentage"
    range_start = 50
    range_end = MAX_LEVEL_PERCENT
    default = 100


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


class RoomShuffle(Choice):
    """Shuffle the rooms of the dungeons (needs a patched ROM: the seed comes
    with a .apss2 patch). Works with or without Enemy Shuffle and Boss Shuffle.

    Off: every room is in its own dungeon.
    Main Dungeons: the rooms of the ten main dungeons are mixed.
    With Side Areas: Grandma Colita's Well, the Unknown Derelict, the Forgotten
    Dungeon and the Ancient Ruins of Heroes join in.

    Every dungeon keeps its first room, its number of rooms and its number of
    chest checks; the rooms in between come from all of them. Monsters are
    always scaled to the dungeon their room is in now, and drop what is usual
    there. A chest keeps its name: "Chaos Castle Area 3 - Bronze Chest 1" can be
    in Goblin Fort. The tracker shows each chest in the dungeon it is in.

    Mini bosses and final bosses are fought in another mini boss's or final
    boss's arena, at the usual place in the dungeon. Kraken, Dark Angel and the
    Holy Guardian of Fire keep their own arena. Rooms with a quest or a story
    scene stay where they are."""
    display_name = "Room Shuffle"
    option_off = 0
    option_main_dungeons = 1
    option_with_side_areas = 2
    alias_true = 1
    alias_false = 0
    default = 0


class DungeonOrderShuffle(Toggle):
    """Shuffle which main dungeon comes when (needs a patched ROM: the seed comes
    with a .apss2 patch). Works with or without the other shuffles.

    Goblin Fort stays first and Chaos Castle last; the eight dungeons between
    them trade places. A dungeon in an early place has weak monsters and bosses
    and cheap loot, one in a late place strong ones, always. The logic goes by the
    new order. The client's window lists it when you connect.

    Side areas and the Colosseum stay as they are. Turned off with the short goal."""
    display_name = "Dungeon Order Shuffle"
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
    expanded_core_spells: ExpandedCoreSpells
    main_skill: MainSkill
    include_colosseum_locations: IncludeColosseumLocations
    skill_fixes: SkillFixes
    warrior_counter_in_pool: WarriorCounterInPool
    brawler_evade_in_pool: BrawlerEvadeInPool
    exp_farm: ExpFarm
    level_up_percentage: LevelUpPercentage
    zavi_card_quest: ZaviCardQuest
    klantol_times_quest: KlantolTimesQuest
    collect_all_monster_cards: CollectAllMonsterCards
    enemy_shuffle: EnemyShuffle
    enemy_scaling: EnemyScaling
    boss_shuffle: BossShuffle
    boss_scaling: BossScaling
    room_shuffle: RoomShuffle
    dungeon_order_shuffle: DungeonOrderShuffle
    death_link: ShiningSoul2DeathLink
    goal: Goal
    trap_percentage: TrapPercentage
    on_screen_messages: OnScreenMessages
