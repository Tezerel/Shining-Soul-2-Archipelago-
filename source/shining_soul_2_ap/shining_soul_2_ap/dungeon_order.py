"""
Dungeon order shuffle: which main dungeon comes when.

A dungeon takes the PLACE of another one in the story: Demons' Tower in Giant's
Graveyard's place is asked for at the start and has monsters, bosses, drops and
chests as strong as the Graveyard's. Its map, rooms, checks and unlock item stay
its own. Goblin Fort stays first (it's open from the start, right after the
tutorial) and Chaos Castle last (beating it starts the way to Chaos).

order = {dungeon: dungeon whose place it takes}, {} when the option is off.
Side areas, the Colosseum and Chaos keep their usual place.
"""
from __future__ import annotations

import random

from .data.monster_stats import MONSTER_STATS
from .data.rooms import EXTRA_STATS, NAMES, ROOMS
from .data.spawn_groups import SPAWN_GROUPS
from .data.spheres import ADV_PREFIX, DUNGEON_TO_SPHERE

STORY = [NAMES[location] for location in range(1, 11)]   # the ten main dungeons
LOCATION = {name: location for location, name in NAMES.items()}


def plan_order(rng: random.Random) -> dict[str, str]:
    middle = STORY[1:-1]
    return {STORY[0]: STORY[0], **dict(zip(middle, rng.sample(middle, len(middle)))), STORY[-1]: STORY[-1]}


def in_play_order(order: dict[str, str]) -> list[str]:
    return sorted(order, key=lambda dungeon: LOCATION[order[dungeon]])


def place_number(order: dict[str, str], location: int) -> int:
    """The location number whose strength and loot a dungeon has."""
    name = NAMES[location]
    return LOCATION[order.get(name, name)]


def sphere_number(order: dict[str, str], region: str) -> int | None:
    """DUNGEON_TO_SPHERE for this seed, for Normal and "Advanced: " regions."""
    prefix = ADV_PREFIX if region.startswith(ADV_PREFIX) else ""
    name = region[len(prefix):]
    return DUNGEON_TO_SPHERE.get(prefix + order.get(name, name))


# --- monster levels -----------------------------------------------------------------
def levels(word: int) -> tuple[int, int] | None:
    """A spawn member's (Normal, Advanced) level. None: not a fighter (a prisoner, Boken)."""
    monster = (word & 0xFFF) - 1
    record = MONSTER_STATS.get(monster) or EXTRA_STATS.get(monster)
    return record and tuple(mode[0][5] for mode in record)


def _dungeon_levels() -> dict[int, list[tuple[float, int, int]]]:
    """Per dungeon and mode: average, lowest and highest level in its ordinary rooms."""
    seen: dict[int, list] = {loc: [] for loc in NAMES}
    for _g, dungeon, area, members in SPAWN_GROUPS:
        slot = (LOCATION.get(dungeon), area)
        if slot in ROOMS and ROOMS[slot].kind in ("room", "pair"):
            seen[slot[0]] += [levels(word) for _off, word in members]
    return {loc: [(sum(l) / len(l), min(l), max(l)) for l in zip(*found)] for loc, found in seen.items()}


DUNGEON_LEVELS = _dungeon_levels()


def level_factor(home: int, place: int, advanced: int) -> float:
    return DUNGEON_LEVELS[place][advanced][0] / DUNGEON_LEVELS[home][advanced][0]
