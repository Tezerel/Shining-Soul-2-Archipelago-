"""
Enemy shuffle: which monster species each spawn-group member spawns.

Done at generation time and applied as a ROM patch (rom.py): a member's
species is a u16 in ROM (data/spawn_groups.py; research notes,
"How spawning works"). The spawned monster then has that species' sprite,
palette, behaviour, stats and EXP; this was tested in-game with an Orc and a
Fire Paste patched into Goblin Fort. enemy_scaling.py then fits each moved
monster to its new spot; without it the shuffle puts late monsters in early
areas at full strength.

Modes (options.EnemyShuffle; user, 2026-12-17: all across the whole game,
none within one dungeon). Large monsters only ever trade with large ones.
  shuffle: the species of all eligible members are shuffled. Every species
      keeps its number of spots.
  randomizer: every spot gets a random species of its size. A species can
      vanish, so the card quests are off (as with group).
  group: one swap per species for the whole seed (a one-to-one mapping
      within its size): every Orc becomes the same new monster, and so on.
The card quests follow species_placement() in every mode.
"""
from __future__ import annotations

import random
from collections import defaultdict

from .data.monster_stats import MONSTER_STATS
from .data.spawn_groups import BESTIARY_IDS, SPAWN_GROUPS

# Species that never move, and are never placed somewhere else:
#  - story monsters / mini-bosses (ids >= 0x97: Captain Gully, Giant,
#    Haunted Armor, Yeti King, ...);
#  - anything else without a bestiary entry (the Goblin Fort gate and army
#    goblins, ids 0x0B-0x11);
# Large monsters only trade places with each other (user, 2026-12-17), so none
# lands in a narrow corridor. The user's list: the three Dragons, Holy Giant,
# Blue Giant, Titan, the Giant (user: OK to move) and the Yeti King (a story
# monster, never moved: the princess scene hangs on him). The Chimera from the Chaos Castle egg has no
# bestiary entry or spawn group (a script makes it) and is never touched.
# tests/large_sprite_test.lua put each in Goblin Fort: all spawn two at a
# time with their own HP and level. Ordinary spots: Dragon (Volcano 11, Chaos
# Castle 4, Ancient Ruins 6 x2), Soul Dragon (Chaos Castle 13), Holy Giant and
# Blue Giant (Chaos Castle 11 and 14, Ancient Ruins 3, Forgotten Dungeon 3).
# White Dragon and Titan appear only in boss fights and scripted spots.
STORY_IDS = set(range(0x97, 0x100))
LARGE_IDS = {
    0x82,  # Dragon
    0x83,  # White Dragon
    0x84,  # Soul Dragon
    0x8E,  # Holy Giant
    0x8F,  # Blue Giant
    0x90,  # Titan
    0x99,  # Giant (Giant's Graveyard area 6: two ordinary spots, one scripted)
    0xA9,  # Yeti King (his own spot is in the shuffle: YETI_KING_SPOT)
}
# Story ids that may move anyway (user, 2026-12-17): the Giant (Giant's
# Graveyard area 6) and the Haunted Armor (Armor of Curse in the ROM; five
# spots in Wizari's Palace area 10).
MOVABLE_STORY_IDS = {0x99, 0x9B}
FIXED_IDS = (STORY_IDS - MOVABLE_STORY_IDS) | (set(range(0x100)) - BESTIARY_IDS)
# Areas whose spawns stay vanilla (the Colosseum's ranks are a fixed
# progression of one dungeon's monsters each).
UNSHUFFLED_AREAS = {"Royal Colosseum"}
# Final fights made (partly) of ordinary monsters: (dungeon, area). Listed by
# place so they stay fixed even once a large sprite above is cleared to move.
BOSS_AREAS = {
    ("Grandma Colita's Well", 6),      # the five slimes (quest)
    ("Mushroom Forest", 5),            # Forest Eye + Evil Druids
    ("Unknown Derelict", 6),           # Dark Spirit + Wraiths
    ("Forgotten Dungeon", 5),          # Dragon + Dark Minotaurs
    ("Ancient Ruins of Heroes", 10),   # Soul Dragon, Sunmoon, Kitten Champ
    ("Underground Labyrinth", 7),      # Titan, Envoy of Death, Vampire Lord
    ("Beast Mountain", 4), ("Beast Mountain", 8),  # Dragon / White Dragon
}
# Scripted encounters: story scenes (the Goblin Fort entrance goblins, the
# Graveyard area 5 Mummies, the Fairy Spring area 7 Hobbits), boss rooms and
# Colosseum ranks. The whole group stays fixed: quests and scenes hang on them.
# Key monsters (flag 0x8000: the room's exit opens when they die) that may be
# moved, by member ROM offset. Tested 2026-12-17 (tests/key_swap_test.lua,
# key_swap_rest.lua): with an Orc in every key spot of these 88 rooms (Chaos Castle 5 has two),
# each room still opened, so the exit follows the spot, not the species. Bosses and
# mid-bosses that are keys (ids 0x97+ except the Giant), and the Goblin Fort gate goblins (0x0B,
# no bestiary entry) stay fixed. YETI_KING_SPOT: Koldazhek room 5, in a scripted encounter group;
# a Dragon, Holy Giant or Orc there still frees Camille (tests/yeti_swap_test.lua).
MOVABLE_KEY_SPOTS = frozenset({
    0x4f4f38,  # the Giant, Giant's Graveyard room 6 (a movable story monster)
    0x4f3fb0, 0x4f42c0, 0x4f4570, 0x4f48e0, 0x4f4cb0, 0x4f53a8, 0x4f5600, 0x4f5728,
    0x4f5990, 0x4f5bc8, 0x4f5ca0, 0x4f5d80, 0x4f5fe0, 0x4f63d8, 0x4f66e8, 0x4f6868,
    0x4f6a68, 0x4f6b80, 0x4f6c28, 0x4f6e58, 0x4f70c0, 0x4f7130, 0x4f7360, 0x4f7478,
    0x4f7910, 0x4f7bb0, 0x4f7e18, 0x4f80b8, 0x4f85b0, 0x4f8888, 0x4f94a8, 0x4f9f80,
    0x4fa2a8, 0x4facd8, 0x4fb0c8, 0x4fb310, 0x4fb468, 0x4fb998, 0x4fbe90, 0x4fc050,
    0x4fc210, 0x4fc4c8, 0x4fc7c8, 0x4fca38, 0x4fcde8, 0x4fdc88, 0x4fe078, 0x4fe388,
    0x4fe440, 0x4fe520, 0x4fe638, 0x4fe890, 0x4fead0, 0x4fecd0, 0x4fef20, 0x4ff010,
    0x4ff1c0, 0x500e68, 0x5010a8, 0x501318, 0x501b50, 0x501c68, 0x501e28, 0x501fe8,
    0x5021a8, 0x5023d8, 0x502560, 0x502658, 0x5027a8, 0x5029d8, 0x502b80, 0x502ce0,
    0x502e68, 0x502fe0, 0x503248, 0x5034e8, 0x503688, 0x503830, 0x503a28, 0x503b80,
    0x503d48, 0x503f30, 0x5043c8, 0x5046a0, 0x504860, 0x504ae0, 0x504e48, 0x504fa8,
})
YETI_KING_SPOT = 0x4FB140

ENCOUNTER_FLAG = 0x4000
SCRIPTED_FLAG = 0x8000   # members spawned by scripts (e.g. the Goblin Fort gate goblin): left alone


# The weakest spell a monster can cast still takes a starting character's
# whole HP bar (seen in BizHawk with a scaled Vampire), and scaling can't go
# lower than spell level 1. So with scaling on, spellcasters stay off spots
# below the level of the original game's weakest one (Fire Paste, LV 9).
MIN_CASTER_SPOT_LEVEL = 9
CASTER_IDS = {i for i, (normal, _advanced) in MONSTER_STATS.items() if normal[1]}


def monster_id(word: int) -> int:
    return (word & 0x0FFF) - 1


def _eligible_members(dungeon: str, area: int, members) -> list[tuple[int, int]]:
    """The members of one group that may be shuffled. A group containing any
    fixed monster stays whole (its other members are that boss's helpers), and
    so does a scripted encounter."""
    extra = [(off, word) for off, word in members if off == YETI_KING_SPOT]
    if (dungeon in UNSHUFFLED_AREAS or (dungeon, area) in BOSS_AREAS
            or any(word & ENCOUNTER_FLAG or monster_id(word) in FIXED_IDS for _off, word in members)):
        return extra
    return [(off, word) for off, word in members if not word & SCRIPTED_FLAG or off in MOVABLE_KEY_SPOTS]


def _spot_level(member, levels) -> int:
    """The level fought at on a spot: the original monster's, unless the room shuffle
    (room_shuffle.spot_levels) moved the room to another dungeon."""
    off, word = member
    return levels[off][0] if off in levels else MONSTER_STATS[monster_id(word)][0][0][5]


def _move_casters_off_low_spots(members, species: list[int], rng: random.Random, levels) -> None:
    """Swap every caster on a low-level spot with a random non-caster on a
    higher one (in place). Always possible: the original layout obeys this."""
    def low(k):
        return _spot_level(members[k], levels) < MIN_CASTER_SPOT_LEVEL

    def caster(k):
        return species[k] - 1 in CASTER_IDS
    wrong = [k for k in range(len(members)) if low(k) and caster(k)]
    partners = [k for k in range(len(members)) if not low(k) and not caster(k)]
    for k, other in zip(wrong, rng.sample(partners, len(wrong))):
        species[k], species[other] = species[other], species[k]


def _low_spots(members, levels) -> list[bool]:
    return [_spot_level(member, levels) < MIN_CASTER_SPOT_LEVEL for member in members]


def _is_caster(sp: int) -> bool:
    return sp - 1 in CASTER_IDS


def _randomize(members, rng: random.Random, casters_off_low: bool, levels) -> list[int]:
    """A random species of the pool for every spot. A kind can vanish: the
    card quests are off in this mode (__init__.generate_early)."""
    kinds = sorted({word & 0x0FFF for _off, word in members})
    safe = [kind for kind in kinds if not _is_caster(kind)]
    low = _low_spots(members, levels) if casters_off_low else [False] * len(members)
    return [rng.choice(safe if low[k] else kinds) for k in range(len(members))]


def _group_map(members, rng: random.Random, casters_off_low: bool, levels) -> list[int]:
    """One-to-one swap of species: every spot of a species gets the same new
    one. A species standing on any low spot only maps to a non-caster."""
    kinds = sorted({word & 0x0FFF for _off, word in members})
    low = _low_spots(members, levels) if casters_off_low else [False] * len(members)
    on_low = sorted({members[k][1] & 0x0FFF for k in range(len(members)) if low[k]})
    targets = set(kinds)
    mapping = {}
    for kind in rng.sample(on_low, len(on_low)):
        mapping[kind] = rng.choice(sorted(t for t in targets if not _is_caster(t)))
        targets.discard(mapping[kind])
    rest = [kind for kind in kinds if kind not in mapping]
    for kind, target in zip(rest, rng.sample(sorted(targets), len(targets))):
        mapping[kind] = target
    return [mapping[word & 0x0FFF] for _off, word in members]


def plan_shuffle(mode: str, rng: random.Random, scaling: bool = False,
                 levels: dict[int, tuple[int, int]] | None = None) -> dict[int, int]:
    """{ROM offset of a member's species u16: new u16} for every member that
    changes, for mode "shuffle", "randomizer" or "group". Each slot keeps its
    own flag bits (0xF000); only the species changes. levels: room_shuffle.spot_levels."""
    levels = levels or {}
    pools: dict[bool, list[tuple[int, int]]] = defaultdict(list)
    for _goff, dungeon, area, members in SPAWN_GROUPS:
        for off, word in _eligible_members(dungeon, area, members):
            pools[monster_id(word) in LARGE_IDS].append((off, word))
    changes = {}
    for large, members in sorted(pools.items()):
        casters_off_low = scaling and not large
        if mode == "randomizer":
            species = _randomize(members, rng, casters_off_low, levels)
        elif mode == "group":
            species = _group_map(members, rng, casters_off_low, levels)
        else:
            species = [word & 0x0FFF for _off, word in members]
            rng.shuffle(species)
            if casters_off_low:
                _move_casters_off_low_spots(members, species, rng, levels)
        for (off, word), sp in zip(members, species):
            new = (word & 0xF000) | sp
            if new != word:
                changes[off] = new
    return changes


def species_placement(changes: dict[int, int], room_dungeon: dict[tuple[str, int], str] | None = None) -> dict[int, set[str]]:
    """Monster id -> dungeons it spawns in after the shuffle (Colosseum
    excluded). Only monsters with a bestiary entry, i.e. with a card.
    room_dungeon: where the room shuffle put rooms (room_shuffle.dungeon_now)."""
    where: dict[int, set[str]] = defaultdict(set)
    for _goff, dungeon, area, members in SPAWN_GROUPS:
        if dungeon in UNSHUFFLED_AREAS:
            continue
        for off, word in members:
            mid = monster_id(changes.get(off, word))
            if mid in BESTIARY_IDS:
                where[mid].add((room_dungeon or {}).get((dungeon, area), dungeon))
    return where
