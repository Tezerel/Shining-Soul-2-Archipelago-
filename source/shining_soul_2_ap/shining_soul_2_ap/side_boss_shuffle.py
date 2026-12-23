"""
The second boss pool: mid-dungeon bosses and side-area mob bosses
(docs/boss_randomizer_plan.md in the research repo). Part of boss_shuffle.

Thirteen fights trade places. A fight always happens in the arena it lands in.

The Chaos Dragon (Chaos Castle room 19) is in the pool too. Without the boss
shuffle the game shows room 18 (the egg) in Normal and room 19 (the dragon, only
if the egg was left whole) in Advanced. With it, room 17 always leads to room 19
and its fight is always there: CHAOS_DRAGON_WRITES.

Not in the pool: Captain Gully, Yeti King (Frozen Camille's rescue is in the
same fight), Beast Mountain (its boss guards a quest item) and Chaos.

Fights are named by their boss, and places by the boss that is there
originally: placement = {place: boss}.

Two kinds of room. A mid boss is started by its room's script, which then leads
to the next area. Mob bosses just spawn, and their room's script marks the
dungeon as completed. So the script follows both the boss and the place:

                 mid place                        side-area place
  mid boss       its script, with the place's     a small script that starts the
                 room table                       boss and then does the usual
  mob boss       the dungeon's corridor script    the usual side-area script
"""
from __future__ import annotations

import math
import struct
from dataclasses import replace
from functools import lru_cache

from .boss_shuffle import curve as final_boss_curve
from .data.monster_stats import MONSTER_STATS
from .data.side_boss_rooms import SIDE_ROOMS, SIDE_SCRIPT, SideRoom
from .data.rooms import LOOT
from .dungeon_order import LOCATION, level_factor
from .enemy_scaling import raw_entry, scale_spells

SIDE_BY_BOSS = {room.boss: room for room in SIDE_ROOMS}
# A clone copies the player's stats; its code adds VIT (HP / 3) with a `movs` and
# an `lsls` and sets its level (for EXP): (ROM offsets, register, level) per mode.
CLONE_CODE = ((0xAE3AC, 4, 0xADD34, 40), (0xAE37A, 3, 0xADD1C, 85))
# Its ATK = the player's STR + a built-in weapon per class (up to 76), meant for Demons'
# Tower: at level 2 it killed most classes in one hit. The call that sets ATK goes to
# CLONE_ATK_CODE instead, which scales the weapon's part. The mages' clones use spells:
# damage follows the square root of INT + 15 (INT copied from the player), so a call
# that comes once, after the copying, goes to CLONE_INT_CODE.
CLONE_ATK_CALL, CLONE_ATK_CODE = 0xAE436, 0x33B640   # unused space, before shadow_fix.py's; until 0.1.9 it was on top of skill_fixes.py's Evade code
CLONE_INT_CALL, CLONE_INT_CODE = 0xAE3C6, 0x33B6C0
SET_ATK, IS_ADVANCED, AFTER_COPY = 0x0801C52C, 0x0800C814, 0x08068168
NO_ORDER: dict[str, str] = {}   # dungeon_order.py: the usual order
NEARBY = ((-4, 3), (4, 3), (-4, -3), (4, -3))   # spots for helpers around an arena's main spot
START_TASKS = 0x080161C8
BOSS_ROOM_FLAG = 0x0800C780   # sets it, as mid-boss rooms do before loading
ROOM_STATE = 0x03005E44
ATK, DEX, INT, VIT, DEF, LV = range(6)
CHAOS_DRAGON = "Chaos Dragon"
NOP = struct.pack("<H", 0x46C0)
# The door code (0x08024C66) sends room 17 (area 16) to room 19 (area 18) only in
# Advanced mode: without its mode test, in both.
SKIP_EGG_ROOM = [(0x24C8C, NOP)]
# The dragon's room script switches to Advanced mode and skips the fight if the
# egg was broken (story flag 27). Both go; only while that script is used.
DRAGON_SCRIPT_FIXES = [(0x8E7DE, NOP * 2), (0x8E7F0, NOP)]


def plan_side_bosses(rng) -> dict[str, str]:
    places = [room.boss for room in SIDE_ROOMS]
    bosses = list(places)
    rng.shuffle(bosses)
    return dict(zip(places, bosses))


def transition(room: int, slot: int) -> int | None:
    """An exit's transition word: how it looks and works comes from the room, what
    comes next (low digit: 0 the final boss, 1 a room, 4 a mini boss or scene) from
    the slot. None: the game has no such exit (a tombstone exit before a final boss)."""
    kind = {0: 0, 1: 1, 4: 4, 8: 0, 9: 1, 0xC: 4, 0xA: 1, 0xE: 4}[slot & 0xF]
    if room & 0xF in (0xA, 0xE):
        if not kind:
            return None
        return slot & 0xFF00 | room & 0xF0 | (0xA if kind == 1 else 0xE)
    return slot & 0xFF00 | room & 0xF0 | kind | room & 8


# --- rooms ----------------------------------------------------------------------------
def _bl(at: int, target: int) -> bytes:
    distance = (target & ~1) - (at + 4)
    return struct.pack("<HH", 0xF000 | distance >> 12 & 0x7FF, 0xF800 | distance >> 1 & 0x7FF)


def side_place_script(boss: SideRoom) -> bytes:
    """Start the boss, otherwise behave like the usual side-area script.
    Written over the boss's own script, which is bigger and not needed then."""
    at = boss.script & ~1
    code = struct.pack("<7H", 0xB510, 0x1C04, 0x480A, 0x6800, 0x8A00, 0x2800, 0xD10A)
    #                  push {r4,lr}; r4 = room; r0 = [ROOM_STATE]; visited already? -> leaving
    code += _bl(at + 0x0E, BOSS_ROOM_FLAG) + struct.pack("<H", 0x1C20) + _bl(at + 0x14, SIDE_SCRIPT)
    code += struct.pack("<2H", 0x4806, 0x4907) + _bl(at + 0x1C, START_TASKS)
    code += struct.pack("<3H", 0x2000, 0xE002, 0x1C20) + _bl(at + 0x26, SIDE_SCRIPT)
    code += struct.pack("<3H", 0xBC10, 0xBC02, 0x4708)   # pop {r4}; pop {r1}; bx r1
    assert len(code) == 0x30
    return code + struct.pack("<3I", ROOM_STATE, *boss.tasks)


def member_spots(boss: SideRoom, place: SideRoom) -> tuple[tuple[int, int], ...]:
    if boss == place:
        return boss.spots
    x, y = place.spots[0]
    if boss.kind == "mid":   # keep its formation; (0, 0) = placed by its code
        bx, by = boss.spots[0]
        return tuple((sx - bx + x, sy - by + y) if (sx, sy) != (0, 0) else (0, 0) for sx, sy in boss.spots)
    spots = [(x, y)]
    if place.kind == "mob":
        spots += place.spots[1:]
    spots += [(x + dx, y + dy) for dx, dy in NEARBY]
    return tuple(spots[:len(boss.spots)])


def room_writes(place: SideRoom, boss: SideRoom, arena: SideRoom) -> list[tuple[int, bytes]]:
    """A boss in a place. arena: the room it fights in, the place's own unless the
    room shuffle moved another mid place's arena there."""
    spawn_entry, event_entry = (offset for offset, _old in place.entries[2:])
    if boss.kind == "mob":
        script = place.corridor_script if place.kind == "mid" else SIDE_SCRIPT
    else:
        script = boss.script
    values = [(spawn_entry, boss.entries[2][1]), (event_entry, boss.entries[3][1])]
    writes = []
    if boss.kind == "mid":
        if place.kind == "mid":
            values.append((boss.script_table, 0x08000000 + place.table))
        else:
            writes.append((boss.script & 0x1FFFFFE, side_place_script(boss)))
            # Rooms spawn their list when the player comes near. Boss rooms of the main
            # dungeons skip that, side areas don't: the boss would appear a second time
            # as an ordinary monster (looking like an Orc). So: an empty list.
            spawn_list = boss.entries[2][1]   # [group, 0]
            values.append((spawn_list & 0x1FFFFFF, spawn_list + 4))
    for offset, _target, word in arena.exits:   # one block per entrance
        values.append((offset + 0x14, script))
        if arena != place:   # leads where the place leads (room_shuffle.transition)
            _offset, target, there = place.exits[0]
            writes.append((offset, struct.pack("<2H", target, transition(word, there))))
    if arena != place:
        values += [(old[0], new[1]) for old, new in zip(place.entries[:2], arena.entries[:2])]
    writes.append((boss.group, struct.pack("<4H", *arena.zone)))
    for k, spot in enumerate(member_spots(boss, arena)):
        writes.append((boss.group + 10 + 8 * k, struct.pack("<HH", *spot)))
    return writes + [(offset, struct.pack("<I", value)) for offset, value in values]


def side_rom_writes(placement: dict[str, str], arenas: dict[str, str] | None = None,
                    order: dict[str, str] | None = None) -> list[tuple[int, bytes]]:
    """arenas: {place: place whose arena it has}, from the room shuffle. order: dungeon_order.py."""
    writes = []
    # Without the dragon in the pool (boss shuffle off) the egg room stays. Until 0.1.9
    # every patched seed skipped it.
    if CHAOS_DRAGON in placement:
        writes += SKIP_EGG_ROOM
    # The dragon's own script runs at home and in other mid places; in a side area
    # side_place_script is written over it.
    dragon_place = next((place for place, boss in placement.items() if boss == CHAOS_DRAGON), CHAOS_DRAGON)
    if CHAOS_DRAGON in placement and SIDE_BY_BOSS[dragon_place].kind == "mid":
        writes += DRAGON_SCRIPT_FIXES
    for place, boss in placement.items():
        arena = (arenas or {}).get(place, place)
        if not place == boss == arena:
            writes += room_writes(SIDE_BY_BOSS[place], SIDE_BY_BOSS[boss], SIDE_BY_BOSS[arena])
        # Loot follows the place, and the place its dungeon has.
        level, dungeon = SIDE_BY_BOSS[place].item_level, SIDE_BY_BOSS[place].dungeon
        if (order or {}).get(dungeon, dungeon) != dungeon:
            level = LOOT[LOCATION[order[dungeon]]]
        if level != SIDE_BY_BOSS[boss].item_level:
            writes.append((SIDE_BY_BOSS[boss].group + 0x32, struct.pack("<H", level)))
    return writes


# --- scaling --------------------------------------------------------------------------
# The Chaos Dragon's Normal record (LV 30, 600 HP) was never used by the game: its
# fight is Advanced only. In Normal its room is as strong as Gillespie's third
# fight, the other mid boss of Chaos Castle; that's also what lands there.
NORMAL_STAND_IN = {CHAOS_DRAGON: "Gillespie 3"}


def strength(place: SideRoom, advanced: int, order: dict[str, str] = NO_ORDER) -> SideRoom:
    """The room whose numbers a place's fight aims at."""
    target = place if advanced else SIDE_BY_BOSS.get(NORMAL_STAND_IN.get(place.boss), place)
    return in_other_place(target, order[place.dungeon]) if moved_dungeon(place, order) else target


def moved_dungeon(place: SideRoom, order: dict[str, str] = NO_ORDER) -> bool:
    return order.get(place.dungeon, place.dungeon) != place.dungeon


def scaled_here(place: str, boss: str, order: dict[str, str] = NO_ORDER) -> bool:
    return place != boss or place in NORMAL_STAND_IN or moved_dungeon(SIDE_BY_BOSS[place], order)


@lru_cache(maxsize=None)
def in_other_place(room: SideRoom, dungeon: str) -> SideRoom:
    """The same fight in a dungeon that takes another one's place: its level moves by as
    much as the dungeon's other monsters', its stats along the typical curve."""
    home, there = LOCATION[room.dungeon], LOCATION[dungeon]
    level = fight_stat(room, LV, 0)
    new = level * level_factor(home, there, 0)

    def factor(stat: int, advanced: int) -> float:
        if stat == LV:
            return level_factor(home, there, advanced)
        if stat == VIT:   # HP: like the final bosses', so a mini boss doesn't outlast the dungeon's own
            curve = final_boss_curve("VIT", advanced)
            return curve[dungeon] / curve[room.dungeon]
        return typical(stat, advanced, new) / typical(stat, advanced, level)

    parts = []
    for monster, count, *stats in room.parts:
        parts.append((monster, count, *(
            tuple(v * factor(s, a) if v else 0 for s, v in enumerate(stats[a])) for a in (0, 1))))
    return replace(room, parts=tuple(parts))


def fight_stat(room: SideRoom, stat: int, advanced: int) -> int:
    """Total for VIT (HP), else the best part's."""
    values = [part[2 + advanced][stat] * (part[1] if stat == VIT else 1) for part in room.parts]
    return sum(values) if stat == VIT else max(values)


@lru_cache(maxsize=None)
def typical(stat: int, advanced: int, level: int) -> float:
    """Log-linear fit of the pool's fights over their (Normal) level."""
    points = [(fight_stat(r, LV, 0), math.log(v)) for r in SIDE_ROOMS if (v := fight_stat(r, stat, advanced))]
    mx, my = (sum(p[i] for p in points) / len(points) for i in (0, 1))
    slope = sum((x - mx) * (y - my) for x, y in points) / sum((x - mx) ** 2 for x, _y in points)
    return math.exp(my + slope * (level - mx))


def stat_factor(boss: SideRoom, place: SideRoom, stat: int, advanced: int) -> float:
    """HP aims at the original fight's HP, the rest at what is typical for its
    level; both times some of the boss's own character."""
    own = fight_stat(boss, stat, advanced)
    if not own:
        return 1.0
    at_home = typical(stat, advanced, fight_stat(boss, LV, 0))
    there = fight_stat(place, VIT, advanced) if stat == VIT else typical(stat, advanced, fight_stat(place, LV, 0))
    return there * min(max((own / at_home) ** 0.5, 0.8), 1.25) / own


def scaled_stats(boss: SideRoom, place: SideRoom, order: dict[str, str] = NO_ORDER) -> dict[tuple[int, int], tuple[int, ...]]:
    """{(monster, advanced): (ATK, DEX, INT, VIT, DEF, LV)}"""
    result = {}
    for advanced in (0, 1):
        target = strength(place, advanced, order)
        if target == boss:   # at home (the dragon in Advanced): the game's own numbers
            factors = [1.0] * 6
        else:
            level = fight_stat(target, LV, advanced) / fight_stat(boss, LV, advanced)
            factors = [stat_factor(boss, target, s, advanced) for s in (ATK, DEX, INT, VIT, DEF)] + [level]
        for monster, _count, *stats in boss.parts:
            result[monster, advanced] = tuple(
                min(max(round(v * f), 1), 9999 if s != LV else 255) if v else 0
                for s, (v, f) in enumerate(zip(stats[advanced], factors)))
    return result


def side_scaling_entries(placement: dict[str, str], order: dict[str, str] = NO_ORDER) -> dict[tuple[int, int], bytes]:
    """{(spawn group, member): scaling entry} for enemy_scaling.rom_writes."""
    entries = {}
    for place, name in placement.items():
        if not scaled_here(place, name, order):
            continue
        boss, slot = SIDE_BY_BOSS[name], SIDE_BY_BOSS[place]
        stats = scaled_stats(boss, slot, order)
        members = [monster for monster, count, *_ in boss.parts for _ in range(count)]   # group order, see the test
        for k, monster in enumerate(members):
            spells = [scale_spells(monster, fight_stat(strength(slot, a, order), LV, 0), a) if monster in MONSTER_STATS else () for a in (0, 1)]
            entries[boss.group, k] = raw_entry([(stats[monster, a], spells[a]) for a in (0, 1)])
    return entries


def clone_atk_writes(factors: tuple[float, float]) -> list[tuple[int, bytes]]:
    """ATK = STR + weapon * factor, for (Normal, Advanced)."""
    at = 0x08000000 + CLONE_ATK_CODE
    code = struct.pack("<2H", 0xB510, 0x1C04) + _bl(at + 4, SET_ATK) + _bl(at + 8, IS_ADVANCED)
    #                  push {r4,lr}; r4 = monster
    code += struct.pack("<18H", 0x0040, 0xA108, 0x5A08,   # r0 = factors[advanced]
                        0x21E6, 0x0049, 0x1909,           # r1 = &ATK (+0x1CC)
                        0x22DE, 0x0092, 0x5AA2,           # r2 = STR (+0x378)
                        0x880B, 0x1A9B, 0x4343, 0x0A1B, 0x189B, 0x800B,   # ATK = STR + ((ATK - STR) * r0 >> 8)
                        0xBC10, 0xBC01, 0x4700)           # pop {r4}; pop {r0}; bx r0
    assert len(code) == 0x30
    code += struct.pack("<2H", *(round(256 * f) for f in factors))
    return [(CLONE_ATK_CALL, _bl(0x08000000 + CLONE_ATK_CALL, at)), (CLONE_ATK_CODE, code)]


def clone_int_writes(factors: tuple[float, float]) -> list[tuple[int, bytes]]:
    """INT + 15 becomes (INT + 15) * factor: a melee clone loses less than its weapon
    does (STR stays), so spells get 0.2 + 0.8 * factor."""
    at = 0x08000000 + CLONE_INT_CODE
    code = struct.pack("<H", 0xB501) + _bl(at + 2, IS_ADVANCED)        # push {r0,lr}
    code += struct.pack("<13H", 0x0040, 0xA108, 0x5A08,                # r0 = factors[advanced]
                        0x21DF, 0x0089, 0x19C9,                        # r1 = &INT (r7 + 0x37C)
                        0x2300, 0x5ECA, 0x320F, 0x4342, 0x0A12, 0x3A0F, 0x800A)
    code += struct.pack("<H", 0xBC01) + _bl(at + 0x22, AFTER_COPY)     # pop {r0}; the original call
    code += struct.pack("<3H", 0xBC02, 0x4708, 0x46C0)                 # pop {r1}; bx r1
    assert len(code) == 0x2C
    code += struct.pack("<2H", *(round(256 * (0.2 + 0.8 * f) ** 2) for f in factors))
    return [(CLONE_INT_CALL, _bl(0x08000000 + CLONE_INT_CALL, at)), (CLONE_INT_CODE, code)]


def side_scaling_writes(placement: dict[str, str], order: dict[str, str] = NO_ORDER) -> list[tuple[int, bytes]]:
    """Scaling that isn't in a spawn entry: the clones' own numbers."""
    writes = []
    for place, name in placement.items():
        if name != "Clones" or not scaled_here(place, name, order):
            continue
        boss, slot = SIDE_BY_BOSS[name], SIDE_BY_BOSS[place]
        stats = scaled_stats(boss, slot, order)
        for advanced, (bonus_at, register, level_at, level) in enumerate(CLONE_CODE):
            bonus = stats[boss.parts[0][0], advanced][VIT]
            shift = max(bonus.bit_length() - 8, 0)
            writes.append((bonus_at, struct.pack("<HH", 0x2000 | register << 8 | bonus >> shift,
                                                 shift << 6 | register << 3 | register)))
            level = round(level * fight_stat(strength(slot, advanced, order), LV, advanced) / fight_stat(boss, LV, advanced))
            writes.append((level_at, bytes([min(max(level, 1), 255)])))
        weapon = tuple(stat_factor(boss, strength(slot, a, order), ATK, a) for a in (0, 1))
        writes += clone_atk_writes(weapon) + clone_int_writes(weapon)
    return writes
