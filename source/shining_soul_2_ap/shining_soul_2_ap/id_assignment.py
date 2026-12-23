"""
Static item/location numeric ID assignment.

AP requires every item and location name to map to a stable, unique-within-
this-world integer ID, assigned ONCE and never changed thereafter --
existing seeds and clients depend on IDs staying put. The enumeration
functions below are APPEND-ONLY: adding a new item or location later must
add it to the END of its respective list -- never reorder, remove, or
insert into the middle, or every existing ID after that point shifts and
breaks anything already generated with the old numbering.

Covers the MAXIMAL set of names that could ever appear across every
class/sphere/option combination, since a stable ID must exist regardless
of which options a given seed actually turns on (e.g. Warrior's Counter
skill needs an ID even though warrior_counter_in_pool defaults off, and
every Colosseum rank location needs one even though Colosseum defaults off).

TODO: ITEM_ID_BASE / LOCATION_ID_BASE are placeholders. Before this world
is ever registered or shared, these need to be checked against other
registered Archipelago worlds' ID ranges to avoid collisions -- not
verifiable in this sandbox (no registry access).
"""
from .data.skills import CLASSES, SKILLS_BY_CLASS
from .data.dungeons import DUNGEONS
from .data.spheres import SPHERES
from .items import (
    skill_item_name, location_unlock_item_name, COLOSSEUM_PROGRESSIVE_ITEM,
    gold_item_name, LEVEL_UP_ITEM_NAMES, TRAP_ITEMS,
    advanced_location_unlock_item_name, ADVANCED_COLOSSEUM_ITEM,
)
from .data.spheres import ADVANCED_SPHERES, ADV_PREFIX
from .locations import build_locations, CHAOS_EGG_LOCATION, CHAOS_DRAGON_LOCATION

# Append-only; see _build_full_location_name_list.
LATE_ADDED_LOCATIONS = ["Giant's Graveyard Area 7 - Bronze Chest 1",
                        "Giant's Graveyard Area 6 - Silver Chest 1",
                        "Quest - Rescue Princess Camille",
                        "Quest - Free Princess Camille from the Ice"]

# Locations no longer used, and the one each used to follow. They keep their ID, so
# the others don't shift and the client can still report them in older seeds.
RETIRED_LOCATIONS = {"Demons' Tower Area 17 - Purple Chest 1": "Demons' Tower Area 17 - Bronze Chest 1"}

ITEM_ID_BASE = 0xEE0000
LOCATION_ID_BASE = 0xEE0000 + 0x10000


def _build_full_item_name_list() -> list[str]:
    """Every item name that could ever be created, in a fixed append-only
    order: skills (by class, then by skill), Level Up chunks, Location
    Unlocks (by dungeon), the Colosseum item, then filler (gold, then
    materials, then consumables -- each by sphere)."""
    names = []

    # 1. Skill items -- every class, every skill, INCLUDING Counter (needs
    # a stable ID even though warrior_counter_in_pool defaults off).
    for class_name in CLASSES:
        for skill in SKILLS_BY_CLASS[class_name]:
            names.append(skill_item_name(class_name, skill.name))

    # 2. Level Up chunk items -- fixed set of 3, reused across all spheres.
    for value in sorted(LEVEL_UP_ITEM_NAMES.keys()):
        names.append(LEVEL_UP_ITEM_NAMES[value])

    # 3. Location Unlock items -- matches build_location_unlock_items'
    # exclusion rule (Klantol, The First Battle, Goblin Fort don't get one).
    for dungeon in DUNGEONS:
        if dungeon.name in ("Klantol", "The First Battle", "Goblin Fort"):
            continue
        names.append(location_unlock_item_name(dungeon.name))

    # 4. Colosseum progressive item (needs an ID even though Colosseum
    # defaults off).
    names.append(COLOSSEUM_PROGRESSIVE_ITEM)

    # 5. Filler -- gold denominations, then materials, then consumables,
    # each iterated sphere by sphere.
    for sphere in SPHERES:
        names.append(gold_item_name(sphere.filler_gold_amount))
    for sphere in SPHERES:
        for material in sphere.filler_materials:
            names.append(material)
    for sphere in SPHERES:
        for consumable in sphere.consumables:
            names.append(consumable)

    # 6. Traps (added 2026-12-16).
    names += TRAP_ITEMS

    # 7. The Advanced part of the "Chaos in Advanced" goal (added 2026-12-17):
    # its unlocks, its Colosseum item, and its gold. Its other filler is Normal's.
    for dungeon in DUNGEONS:
        if dungeon.name in ("Klantol", "The First Battle", "Goblin Fort"):
            continue
        names.append(advanced_location_unlock_item_name(dungeon.name))
    names.append(ADVANCED_COLOSSEUM_ITEM)
    for sphere in ADVANCED_SPHERES:
        if gold_item_name(sphere.filler_gold_amount) not in names:
            names.append(gold_item_name(sphere.filler_gold_amount))

    return names


def _build_full_location_name_list() -> list[str]:
    """Every location name that could ever exist -- the maximal
    configuration (every option on) gives the full set in one deterministic
    pass, since build_locations' internal ordering is itself fixed
    (DUNGEONS list order, then SIDE_QUESTS, then Colosseum ranks 1-10)."""
    locations = build_locations(include_chests=True, include_bosses=True,
                                 include_quests=True, include_colosseum=True)
    names = [loc.name for loc in locations]
    for retired, before in RETIRED_LOCATIONS.items():
        names.insert(names.index(before) + 1, retired)
    # Locations added inside a dungeon's chest list later on: pulled to the
    # end so that every earlier location keeps its ID.
    names = [n for n in names if n not in LATE_ADDED_LOCATIONS] + LATE_ADDED_LOCATIONS
    # Chaos Castle's egg and dragon (added 2026-12-17, after the Advanced copies).
    newest = [CHAOS_EGG_LOCATION, CHAOS_DRAGON_LOCATION]
    names = [n for n in names if n not in newest]
    # The Advanced copies (added 2026-12-17), in the same order, retired ones left out.
    # Locations added later go after these.
    return (names + [ADV_PREFIX + n for n in names if n not in RETIRED_LOCATIONS]
            + newest + [ADV_PREFIX + CHAOS_DRAGON_LOCATION])


def _assign_ids(names: list[str], base: int) -> dict[str, int]:
    if len(names) != len(set(names)):
        seen = set()
        dupes = [n for n in names if n in seen or seen.add(n)]
        raise ValueError(f"Duplicate names found during ID assignment (would silently drop an ID): {dupes}")
    return {name: base + i for i, name in enumerate(names)}


ITEM_NAME_TO_ID: dict[str, int] = _assign_ids(_build_full_item_name_list(), ITEM_ID_BASE)
LOCATION_NAME_TO_ID: dict[str, int] = _assign_ids(_build_full_location_name_list(), LOCATION_ID_BASE)
