"""
Location definitions for the Shining Soul 2 AP world.

Naming scheme (locked in from design discussion):
  - Chests: "{Dungeon} Area {N} - {Tier} Chest {n}". Tier is one of
    Bronze/Silver/Gold/Purple. Real per-sub-area breakdowns aren't available
    yet for most dungeons (see data/dungeons.py) -- until that data is
    filled in, unconfirmed dungeons use a single placeholder "Area 1" and
    should be treated as provisional, not final, location names.
  - Boss defeats: "{Dungeon} - Defeat {Boss}", with repeat fights (Gillespie)
    disambiguated by overall fight order: "Hottazhek Volcano - Defeat
    Gillespie (1)", "Hottazhek Volcano - Defeat Gillespie (2)",
    "Chaos Castle - Defeat Gillespie (3)".
  - No-boss dungeons: "{Dungeon} - Clear".
  - Side quests: "Quest - {Quest Name}".
  - Colosseum ranks: "Royal Colosseum - Rank {N}".

Excluded entirely (not locations, per design decisions):
  - Multiplayer-only chests/puzzles (e.g. Force Ring-gated Gold Chests).
  - Chests only solo-achievable by one specific class/weapon type
    (e.g. Unknown Derelict's Flail-only Gold Chest).
  - Anything tied to the bestiary/monster card drop system.
"""
from dataclasses import dataclass

from .data.dungeons import DUNGEONS, SIDE_QUESTS, REPEAT_BOSS_LOCATIONS
from .data.spheres import ADV_PREFIX


CHAOS_EGG_LOCATION = "Chaos Castle - Destroy the Egg"
CHAOS_DRAGON_LOCATION = "Chaos Castle - Defeat Chaos Dragon"
# Only in Normal mode: Advanced goes past the egg room.
NORMAL_ONLY_LOCATIONS = {CHAOS_EGG_LOCATION}


@dataclass
class LocationDef:
    name: str
    dungeon: str  # for region assignment


def chest_location_names(dungeon) -> list[str]:
    """Generate chest location names using real per-area data."""
    names = []
    for area in sorted(dungeon.chests_by_area.keys()):
        counts = dungeon.chests_by_area[area]
        tier_labels = [
            ("Bronze", counts.bronze),
            ("Silver", counts.silver),
            ("Gold", counts.gold),
            ("Purple", counts.purple),
        ]
        for tier, count in tier_labels:
            for n in range(1, count + 1):
                names.append(f"{dungeon.name} Area {area} - {tier} Chest {n}")
    return names


def boss_location_names(dungeon) -> list[str]:
    names = []
    for boss in dungeon.bosses:
        if boss.fight_index is not None:
            names.append(f"{dungeon.name} - Defeat {boss.name} ({boss.fight_index})")
        else:
            names.append(f"{dungeon.name} - Defeat {boss.name}")
    return names


# Only main-story dungeons (Dungeon.required) get a post-boss gold chest.
# Side areas don't seem to (Grandma's Well has none, seen in play; Beast
# Mountain / Mushroom Forest bosses drop quest items instead, per the user),
# and beating Chaos ends the game.
NO_BOSS_GOLD_CHEST = ("The Last Battle / Chaos' Domain",)


def boss_gold_chest_location_names(dungeon) -> list[str]:
    """One Gold Chest per dungeon: it spawns in the boss room after the
    dungeon's FINAL boss dies (confirmed for Goblin Fort's Colonel Gobovich;
    per the user, mid-bosses don't drop one and Chaos doesn't either --
    UNCONFIRMED for the other main dungeons; side areas get none, see
    NO_BOSS_GOLD_CHEST). Named after that final boss, since
    boss rooms aren't part of chests_by_area. bosses[-1] is the final fight
    (list order follows in-game fight order, see rules.py)."""
    if not dungeon.bosses or not dungeon.required or dungeon.name in NO_BOSS_GOLD_CHEST:
        return []
    boss = dungeon.bosses[-1]
    label = f"{boss.name} ({boss.fight_index})" if boss.fight_index is not None else boss.name
    return [f"{dungeon.name} - {label} Gold Chest"]


def clear_location_name(dungeon) -> str:
    return f"{dungeon.name} - Clear"


def quest_location_name(quest_name: str) -> str:
    return f"Quest - {quest_name}"


def colosseum_location_name(rank: int) -> str:
    return f"Royal Colosseum - Rank {rank}"


def build_locations(include_chests: bool, include_bosses: bool,
                     include_quests: bool, include_colosseum: bool,
                     optional_quests=None, quest_regions=None, boss_shuffle=None) -> list[LocationDef]:
    """optional_quests: the enabled optional quest groups
    (data.dungeons.OPTIONAL_QUEST_GROUPS); None = all of them (the ID
    tables, tests and the tracker want the full set). quest_regions:
    {quest name: region} overrides (the enemy shuffle moves card quests, the
    boss shuffle moves Captain Robert and his "Defeat Robert Again"), and
    {chest location: region} for the rooms the room shuffle moved."""
    locations = []

    for dungeon in DUNGEONS:
        if dungeon.name in ("Klantol",):
            continue  # hub town, not a location-bearing dungeon itself

        if include_chests and dungeon.chests_by_area:
            for name in chest_location_names(dungeon):
                locations.append(LocationDef(name, (quest_regions or {}).get(name, dungeon.name)))

        if include_bosses and dungeon.bosses:
            for name in boss_location_names(dungeon):
                locations.append(LocationDef(name, dungeon.name))

        if dungeon.no_boss and dungeon.name not in ("The First Battle", "Klantol", "Royal Colosseum", "Temple of Light"):
            # No-boss dungeons get a Clear marker instead of boss defeats.
            # Temple of Light is excluded: it's a non-combat item-fusion
            # hub with nothing to "clear", not an area to complete.
            locations.append(LocationDef(clear_location_name(dungeon), dungeon.name))

    if include_quests:
        for quest in SIDE_QUESTS:
            if quest.group is None or optional_quests is None or quest.group in optional_quests:
                region = (quest_regions or {}).get(quest.name, quest.region)
                locations.append(LocationDef(quest_location_name(quest.name), region))

    if include_colosseum:
        for rank in range(1, 11):
            locations.append(LocationDef(colosseum_location_name(rank), "Royal Colosseum"))

    # Post-boss Gold Chests (added 2026-10-12). Appended LAST so every
    # earlier location keeps its ID (id_assignment.py numbers this list in
    # order). They're chests, so they follow include_chests, not bosses.
    if include_chests:
        for dungeon in DUNGEONS:
            for name in boss_gold_chest_location_names(dungeon):
                locations.append(LocationDef(name, dungeon.name))

    # Repeat boss fights (added 2026-10-12), appended after everything else
    # for the same ID-stability reason. Boss checks, so they follow
    # include_bosses.
    if include_bosses:
        for name, region in REPEAT_BOSS_LOCATIONS:
            locations.append(LocationDef(name, (quest_regions or {}).get(name, region)))

    # Chaos Castle's egg room (added 2026-12-17). Without the boss shuffle the egg
    # (room 18, Normal only) is a check; with it, room 17 leads past the egg to the
    # Chaos Dragon's room, and beating the dragon is a boss check.
    # boss_shuffle=None: both (the ID tables and the tracker want every name).
    if boss_shuffle is not True:
        locations.append(LocationDef(CHAOS_EGG_LOCATION, "Chaos Castle"))
    if include_bosses and boss_shuffle is not False:
        locations.append(LocationDef(CHAOS_DRAGON_LOCATION, "Chaos Castle"))

    return locations


def build_advanced_locations(include_bosses: bool, include_colosseum: bool,
                             optional_quests=None, quest_regions=None,
                             retired=(), boss_shuffle=None) -> list[LocationDef]:
    """Goal "Chaos in Advanced": every Normal location again, in Advanced mode.
    Name and region carry ADV_PREFIX ("Advanced: Goblin Fort Area 2 - Bronze
    Chest 1" in the region "Advanced: Goblin Fort"). Advanced has its own
    completed bits, story flags and Colosseum results; chests and bosses sit in
    the same rooms (research repo tests/adv_rooms.lua, adv_quest_turnins.lua)."""
    normal = build_locations(True, include_bosses, True, include_colosseum, optional_quests, quest_regions, boss_shuffle)
    return [LocationDef(ADV_PREFIX + loc.name, ADV_PREFIX + loc.dungeon) for loc in normal
            if loc.name not in retired and loc.name not in NORMAL_ONLY_LOCATIONS]
