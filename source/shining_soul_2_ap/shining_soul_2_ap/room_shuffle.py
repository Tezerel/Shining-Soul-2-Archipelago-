"""
Room shuffle (docs/room_randomizer_plan.md in the research repo).

A main dungeon is a line of rooms. A SLOT is a place in that line, a ROOM is
what stands there; both are named (location, room), counted from 1. The number
of slots never changes, so every dungeon keeps its length.

 - First rooms and rooms with a quest or scene stay (data/rooms.py, kind).
 - The other ordinary rooms trade places across the ten dungeons, and on request also
   with those of four side areas (SIDE_AREAS). A pair of
   side-by-side rooms (a visit goes through one of them) trades with a pair.
 - Mini-boss arenas trade places with each other, and so do final boss arenas.
   Who fights there is up to the boss shuffle; without it, the dungeon's own boss.
 - Every dungeon keeps exactly its number of chest checks. A check keeps its
   name and ID wherever its room goes; in logic it belongs to the dungeon the
   room is in now.

What the room brings along: its map, monsters, chests and events. What the slot
decides: where the exit leads, monster levels, what monsters and chests drop
and how tough the chests are.
"""
from __future__ import annotations

import random
import struct
from collections import Counter

from .boss_shuffle import OWN_ROOM, ROOM_BY_DUNGEON
from .data.rooms import CHEST_BASE, LOOT, NAMES, PAIRS, ROOMS
from .data.spawn_groups import SPAWN_GROUPS
from .dungeon_order import DUNGEON_LEVELS, LOCATION, level_factor, levels, place_number
from .enemy_shuffle import CASTER_IDS, MIN_CASTER_SPOT_LEVEL, monster_id
from .side_boss_shuffle import CHAOS_DRAGON, SIDE_BY_BOSS, transition

Slot = tuple[int, int]
SINGLES = [slot for slot, room in ROOMS.items() if room.kind == "room" and slot[0] <= 10]
SIDE_SINGLES = [slot for slot, room in ROOMS.items() if room.kind == "room" and slot[0] > 10]
SIDE_AREAS = [name for loc, name in NAMES.items() if loc > 10]
MID_PLACES = [boss for boss, room in SIDE_BY_BOSS.items() if room.kind == "mid"]
MAX_ENTRIES = 8   # a door block's size
ENTRY = 0x24


# --- doors ------------------------------------------------------------------------
def _exits(entry: str) -> list[tuple[int, int]]:
    """(next area, transition word) of a door entry's one or two exits."""
    words = struct.unpack("<18H", bytes.fromhex(entry))
    return [(words[k + 2], words[k + 3]) for k in (4, 8) if k == 4 or any(words[k:k + 4])]


def slot_exits(slot: Slot) -> list[tuple[int, int]]:
    """Where a slot leads: one next area, or two before a side-by-side pair."""
    out: dict[int, int] = {}
    for entry in ROOMS[slot].entries:
        for target, word in _exits(entry):
            out.setdefault(target, word)
    return list(out.items())


def fits(room: Slot, slot: Slot) -> bool:
    if slot[0] == 1 and room in CASTER_ROOMS:
        return False
    return all(transition(word, there) is not None for _n, there in slot_exits(slot)
               for entry in ROOMS[room].entries for _t, word in _exits(entry))


# A spell takes a starting character's whole HP bar even at its weakest
# (enemy_shuffle.MIN_CASTER_SPOT_LEVEL), so these rooms don't go to Goblin Fort.
CASTER_ROOMS = {(LOCATION[dungeon], area) for _g, dungeon, area, members in SPAWN_GROUPS if dungeon in LOCATION
                for _off, word in members if monster_id(word) in CASTER_IDS}


# --- the plan ---------------------------------------------------------------------
def plan_rooms(rng: random.Random, side_areas: bool = False) -> dict[Slot, Slot]:
    """{slot: room} for every slot that can change (some keep their own room)."""
    slots = SINGLES + SIDE_SINGLES if side_areas else SINGLES
    pairs = rng.sample(PAIRS, len(PAIRS))
    plan = {s: r for there, here in zip(PAIRS, pairs) for s, r in zip(there, here)}
    size = {slot: len(room.checks) for slot, room in ROOMS.items()}
    off = Counter()   # chest checks too many per dungeon
    for slot, room in plan.items():
        off[slot[0]] += size[room] - size[slot]
    # A random order, then random swaps that don't make things worse, until every
    # dungeon has its own number of checks and no room is where it can't be.
    order = rng.sample(slots, len(slots))
    wrong = [not fits(r, s) for s, r in zip(slots, order)]
    for s, r in zip(slots, order):
        off[s[0]] += size[r] - size[s]
    for _ in range(200000):
        if not any(wrong) and not any(off.values()):
            return plan | dict(zip(slots, order))
        i, j = rng.sample(range(len(slots)), 2)
        a, b = slots[i], slots[j]
        change = size[order[j]] - size[order[i]]
        now = (not fits(order[j], a), not fits(order[i], b))
        worse = 4 * (sum(now) - wrong[i] - wrong[j])
        if a[0] != b[0]:
            worse += (abs(off[a[0]] + change) - abs(off[a[0]]) + abs(off[b[0]] - change) - abs(off[b[0]]))
        if worse <= 0:
            order[i], order[j] = order[j], order[i]
            wrong[i], wrong[j] = now
            off[a[0]] += change
            off[b[0]] -= change
    raise RuntimeError("room shuffle: no fair layout found")


def plan_final_arenas(rng: random.Random, placement: dict[str, str]) -> dict[str, str]:
    """{dungeon: home dungeon of its final arena}. Kraken, Dark Angel and the Holy
    Guardian of Fire keep their own; the other arenas are dealt out at random."""
    others = [d for d, home in placement.items() if home not in OWN_ROOM]
    arenas = rng.sample([d for d in placement if d not in OWN_ROOM], len(others))
    return {d: home for d, home in placement.items() if home in OWN_ROOM} | dict(zip(others, arenas))


def plan_mid_arenas(rng: random.Random, dragon: bool) -> dict[str, str]:
    """{mid place: place whose arena it has}. The Chaos Dragon's room is only in the
    game's path with the boss shuffle on."""
    places = [p for p in MID_PLACES if dragon or p != CHAOS_DRAGON]
    return dict(zip(places, rng.sample(places, len(places))))


def moved(rooms: dict[Slot, Slot]) -> dict[Slot, Slot]:
    return {slot: room for slot, room in rooms.items() if slot != room}


def check_regions(rooms: dict[Slot, Slot]) -> dict[str, str]:
    """{chest location: dungeon it is in now}, for the ones in another dungeon."""
    return {name: NAMES[slot[0]] for slot, room in rooms.items() if slot[0] != room[0] for name in ROOMS[room].checks}


def dungeon_now(rooms: dict[Slot, Slot]) -> dict[tuple[str, int], str]:
    """{(home dungeon, room): dungeon it is in now} for enemy_shuffle.species_placement."""
    return {(NAMES[room[0]], room[1]): NAMES[slot[0]] for slot, room in rooms.items()}


# --- monster levels ---------------------------------------------------------------
def spot_levels(rooms: dict[Slot, Slot], order: dict[str, str]) -> dict[int, tuple[int, int]]:
    """{ROM offset of a spawn member's species: (Normal, Advanced) level} in rooms that
    are in another dungeon, or whose dungeon takes another's place (dungeon_order.py).
    A spot that was above its old dungeon's average is above the new one's by the same
    factor, within the levels found there."""
    home = {room: slot for slot, room in rooms.items()}
    out = {}
    for _g, dungeon, area, members in SPAWN_GROUPS:
        room = (LOCATION.get(dungeon), area)
        if room not in ROOMS or ROOMS[room].kind in ("mid", "final"):
            continue   # bosses: boss_shuffle, side_boss_shuffle
        place = place_number(order, home.get(room, room)[0])
        if place == room[0]:
            continue
        for off, word in members:
            if levels(word) is None:
                continue
            new = []
            for mode, level in enumerate(levels(word)):
                _average, low, high = DUNGEON_LEVELS[place][mode]
                new.append(min(max(round(level * level_factor(room[0], place, mode)), low), high))
            if monster_id(word) in CASTER_IDS:
                new[0] = max(new[0], MIN_CASTER_SPOT_LEVEL)
            out[off] = tuple(new)
    return out


# --- ROM writes -------------------------------------------------------------------
def door_writes(slot: Slot, room: Slot, entrances: dict[int, int]) -> list[tuple[int, bytes]]:
    """The room's door block for its new slot. Before a side-by-side pair a visit goes
    to one of the two: the room's second exit leads to the second room, or, with one
    exit, the game picks a door entry at random as it does for Fairy Spring's.
    entrances: {next area: its room's number of entrances}, where it isn't the original room."""
    block, exits = ROOMS[room], []
    for target, word in slot_exits(slot):
        # High byte: a certain entrance of the next room, if that's still the room meant.
        exits.append((target, word & 0xFF if target in entrances else word))
    entries = [list(struct.unpack("<18H", bytes.fromhex(e))) for e in block.entries]
    two = len(_exits(block.entries[0])) == 2
    if len(exits) == 2 and not two:
        if len(entries) * 2 > MAX_ENTRIES or len({_exits(e)[0][0] for e in block.entries}) == 2:
            half = len(entries) // 2   # the room led to a pair before: one half of its entries each
        else:
            half = len(entries)
            entries += [list(e) for e in entries]
        ways = [[exits[k >= half]] for k in range(len(entries))]
    else:
        ways = [[exits[0], exits[-1]]] * len(entries)
    out = b""
    for words, way in zip(entries, ways):
        for k, (target, word) in zip((4, 8) if two else (4,), way):
            words[k + 2], words[k + 3] = target, transition(words[k + 3], word)
        out += struct.pack("<18H", *words)[:0x20] + bytes.fromhex(ROOMS[slot].entries[0])[0x20:]
    return [(block.doors + 2, struct.pack("<H", len(entries)) + out)]


def room_rom_writes(rooms: dict[Slot, Slot], mid_arenas: dict[str, str]) -> list[tuple[int, bytes]]:
    """Every ROM write for the ordinary rooms (arenas: boss_shuffle, side_boss_shuffle)."""
    changed = moved(rooms) if rooms else {}
    new_arena = {SIDE_BY_BOSS[p].place for p, a in mid_arenas.items() if p != a}
    writes = []
    for slot, room in rooms.items():
        entrances = {target: 1 for target, _w in slot_exits(slot)
                     if (slot[0], target + 1) in changed or (slot[0], target) in new_arena}
        if slot == room and not (entrances and any(w >> 8 for _t, w in slot_exits(slot))):
            continue
        writes += door_writes(slot, room, entrances)
        if slot == room:
            continue
        for (offset, _old), (_offset, value) in zip(ROOMS[slot].cells, ROOMS[room].cells):
            writes.append((offset, struct.pack("<I", value)))
    return writes


def loot_writes(rooms: dict[Slot, Slot], mid_arenas: dict[str, str], final_arenas: dict[str, str],
                order: dict[str, str]) -> list[tuple[int, bytes]]:
    """What monsters and chests drop, and how tough the chests are, goes by the dungeon a
    room is in and by that dungeon's place. (Bosses' own drops: boss_shuffle, side_boss_shuffle.)"""
    arenas = {_place(p): _place(a) for p, a in mid_arenas.items()}
    arenas |= {_final(d): _final(a) for d, a in final_arenas.items()}
    writes = []
    for slot in ROOMS:
        boss_room = ROOMS[slot].kind in ("mid", "final")
        room = (arenas if boss_room else rooms).get(slot, slot)
        place = place_number(order, slot[0])
        if place != room[0]:
            if not boss_room:
                writes += [(group + 0x32, struct.pack("<H", LOOT[place])) for group in ROOMS[room].groups]
            writes += [(offset, struct.pack("<H", CHEST_BASE[place] + tier)) for offset, tier in ROOMS[room].chests]
    return writes


def _place(mid: str) -> Slot:
    location, area = SIDE_BY_BOSS[mid].place
    return location, area + 1


def _final(dungeon: str) -> Slot:
    return next(slot for slot, room in ROOMS.items() if slot[0] == LOCATION[dungeon] and room.kind == "final")


def visual_rows(rooms: dict[Slot, Slot], mid_arenas: dict[str, str]) -> list[tuple[int, int, int, int]]:
    """(location, area, home location, home area) for boss_shuffle.visual_writes; areas from 0."""
    rows = [(slot[0], slot[1] - 1, room[0], room[1] - 1) for slot, room in moved(rooms).items()]
    return rows + [(*SIDE_BY_BOSS[p].place, *SIDE_BY_BOSS[a].place) for p, a in mid_arenas.items() if p != a]


def spoiler_lines(rooms: dict[Slot, Slot], mid_arenas: dict[str, str], final_arenas: dict[str, str]) -> list[str]:
    lines = []
    arena = {SIDE_BY_BOSS[p].place: SIDE_BY_BOSS[a] for p, a in mid_arenas.items()}
    for loc, name in NAMES.items():
        if not any(slot[0] == loc for slot in rooms):
            continue
        lines.append(f"{name}:")
        for slot in (s for s in ROOMS if s[0] == loc):
            room = rooms.get(slot, slot)
            if slot in rooms:
                what = f"{NAMES[room[0]]} {room[1]}"
            elif (slot[0], slot[1] - 1) in arena:
                there = arena[slot[0], slot[1] - 1]
                what = f"mini-boss arena of {there.boss} ({there.dungeon})"
            elif ROOMS[slot].kind == "final":
                what = f"boss arena of {ROOM_BY_DUNGEON[final_arenas[name]].dungeon}"
            else:
                what = "unchanged"
            lines.append(f"  Room {slot[1]}: {what}")
    return lines
