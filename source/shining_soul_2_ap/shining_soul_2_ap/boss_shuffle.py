"""
Boss shuffle and boss scaling (docs/boss_randomizer_plan.md in the research repo).

The final bosses of the ten main dungeons trade places. A dungeon stays the
same for the game, so its completed bit, gold chest, exit and AP locations
still belong to the dungeon the player is in.

 - Seven bosses fight in the arena of the dungeon they land in.
 - Kraken, Dark Angel and the Holy Guardian of Fire need their own room, so it
   comes along (OWN_ROOM). The arena it pushes out goes to the dungeon the room
   came from: if Kraken is in Goblin Fort, the Pirate Ship's boss fights in
   Goblin Fort's arena.

Four ROM table entries per area decide which map, room, spawn list and intro it
has. A small code patch keeps a moved room's own background and music rules
working. Mid-bosses, side-dungeon bosses and Chaos are not part of this.

Scaling: a boss takes the stats and level of the boss it replaces, times a bit
of its own character (how far it is above or below the general boss curve at
home). Every one of these bosses has stat records that only its own fight
uses, so the records are edited in place: no code hook, and nothing to do with
the enemy-scaling hook (bosses spawn through a different function).
"""
from __future__ import annotations

import math
import random
import struct
from functools import lru_cache

from .data.boss_positions import GRAVEYARD_START_Y, member_spots, positions
from .data.boss_rooms import (
    BOSS_ROOMS, DARK_ANGEL_AREA_CHECKS, DARK_ANGEL_NEXT_AREA, DARK_ANGEL_ROOM_2, DARK_ANGEL_TABLE, DEATHARTE_SPELL_LEVEL, DEATHARTE_SPELL_OFFSET, STAT_OFFSETS, STATS, BossRoom, stat_block,
)
from .data.boss_visual_hook import MAX_ROOMS, VISUAL_TABLE, VISUAL_WRITES

CHARACTER_MIN, CHARACTER_MAX = 0.8, 1.25   # user's choice, 2026-12-15
CHARACTER_EXPONENT = 0.5

STORY_POSITION = {room.dungeon: i for i, room in enumerate(BOSS_ROOMS)}   # place on the difficulty curve
ROOM_BY_DUNGEON = {room.dungeon: room for room in BOSS_ROOMS}

# Kraken shakes its boat, Dark Angel's fight runs over two rooms, and the Holy
# Guardian only walks in a straight line (user's choice, 2026-12-15).
OWN_ROOM = ("Robert's Pirate Ship", "Demons' Tower", "Hottazhek Volcano")


def plan_boss_shuffle(rng: random.Random) -> dict[str, str]:
    """{dungeon: home dungeon of the boss now in it}. A plain shuffle: each
    boss appears once, and may stay home."""
    homes = [room.dungeon for room in BOSS_ROOMS]
    rng.shuffle(homes)
    return {room.dungeon: home for room, home in zip(BOSS_ROOMS, homes)}


def plan_arenas(placement: dict[str, str]) -> dict[str, str]:
    """{dungeon: home dungeon of the arena used there}. Each arena is used once."""
    where = {home: dungeon for dungeon, home in placement.items()}
    arenas = {}
    for dungeon, home in placement.items():
        arena = home if home in OWN_ROOM else dungeon
        while arena in OWN_ROOM and home not in OWN_ROOM:
            arena = where[arena]   # the arena that room pushed out
        arenas[dungeon] = arena
    return arenas


def fight_stat(room: BossRoom, stat: str, advanced: int) -> int:
    """One number for a whole fight: total HP (as VIT), otherwise the best part's."""
    k = STATS.index(stat)
    values = [(part[2 + advanced][k], part[1]) for part in room.parts]
    return sum(v * n for v, n in values) if stat == "VIT" else max(v for v, _n in values)


@lru_cache(maxsize=None)
def curve(stat: str, advanced: int) -> dict[str, float]:
    """The general boss curve: a log-linear fit in story order, per dungeon."""
    points = [(STORY_POSITION[r.dungeon], math.log(v)) for r in BOSS_ROOMS if (v := fight_stat(r, stat, advanced))]
    mx, my = (sum(p[i] for p in points) / len(points) for i in (0, 1))
    slope = sum((x - mx) * (y - my) for x, y in points) / sum((x - mx) ** 2 for x, _y in points)
    return {d: math.exp(my + slope * (x - mx)) for d, x in STORY_POSITION.items()}


def stat_factor(boss: BossRoom, slot: BossRoom, stat: str, advanced: int) -> float:
    """What a boss's stat is multiplied by in another boss's slot."""
    at = curve(stat, advanced)
    # Clione has 0 ATK in Advanced mode (it only uses special attacks).
    own = fight_stat(boss, stat, advanced) or at[boss.dungeon]
    target = fight_stat(slot, stat, advanced) or at[slot.dungeon]
    character = min(max((own / at[boss.dungeon]) ** CHARACTER_EXPONENT, CHARACTER_MIN), CHARACTER_MAX)
    return target * character / own


def power_factor(boss: BossRoom, slot: BossRoom, advanced: int) -> float:
    """Special attacks move along the general ATK curve."""
    at = curve("ATK", advanced)
    return at[slot.dungeon] / at[boss.dungeon]


def spell_level(boss: BossRoom, slot: BossRoom) -> int:
    """Deatharte's spell level. Spell damage = sqrt(INT + 15) x power x level."""
    return min(max(round(DEATHARTE_SPELL_LEVEL * power_factor(boss, slot, 0)), 1), DEATHARTE_SPELL_LEVEL)


def scaled_parts(boss: BossRoom, slot: BossRoom) -> dict[tuple[int, int], dict[str, int]]:
    """{(record, advanced): {stat: new value}} for every part of the fight."""
    result = {}
    for advanced in (0, 1):
        factors = {s: stat_factor(boss, slot, s, advanced) for s in ("ATK", "DEX", "VIT", "DEF")}
        level = fight_stat(slot, "LV", advanced) / fight_stat(boss, "LV", advanced)
        for record, _count, *both in boss.parts:
            old = dict(zip(STATS, both[advanced]))
            new = {s: max(round(old[s] * f), 1) if old[s] else 0 for s, f in factors.items()}
            new["LV"] = max(round(old["LV"] * level), 1) if old["LV"] else 0
            new["INT"] = old["INT"]
            if boss.dungeon == "Chaos Castle" and old["INT"]:
                # The spell level (shared by both modes) is coarse; INT does the rest.
                want = power_factor(boss, slot, advanced) * DEATHARTE_SPELL_LEVEL / spell_level(boss, slot)
                new["INT"] = min(max(round((old["INT"] + 15) * want ** 2 - 15), 1), 999)
            result[record, advanced] = new
    return result


def room_number(room: BossRoom) -> tuple[int, int]:
    """(location, area) as the game counts them, from the room's map table entry."""
    location, rest = divmod(room.entries[0][0] - 0x48554C, 0x74)
    return location, rest // 4


def visual_writes(arenas: dict[str, str], rows=(), table_at: int | None = None) -> list[tuple[int, bytes]]:
    """The background/music fix (see tools/build_boss_visual_hook.py). rows: more
    (location, area, home location, home area), from room_shuffle.py. table_at: ROM
    offset for the table when it doesn't fit in its usual place."""
    table = bytearray(b"".join(map(bytes, rows)))
    for dungeon, arena in arenas.items():
        if dungeon != arena:
            (location, area), home = room_number(ROOM_BY_DUNGEON[dungeon]), room_number(ROOM_BY_DUNGEON[arena])
            table += bytes((location, area, *home))
            if arena == "Demons' Tower":
                table += bytes((location, area + 1, home[0], home[1] + 1))
    if len(table) > 4 * MAX_ROOMS:
        assert table_at is not None
        # The hook's code ends with three constants; the first is the table's address.
        *hooks, (at, code) = VISUAL_WRITES
        code = code[:-12] + struct.pack("<I", 0x08000000 + table_at) + code[-8:]
        return [*hooks, (at, code), (table_at, bytes(table) + b"\0")]
    return [*VISUAL_WRITES, (VISUAL_TABLE, bytes(table) + b"\0")] if table else []


def position_writes(home: str, arena: str) -> list[tuple[int, bytes]]:
    boss, writes = ROOM_BY_DUNGEON[home], []
    for kind, offset, *rest in positions(home, arena):
        if kind == "imm":
            writes.append((offset, bytes(rest)))
        elif kind == "lit":
            writes.append((offset, struct.pack("<I", rest[0])))
        else:
            register, value = rest[0], rest[1] * 256
            shift = next(n for n in range(1, 12) if value % (1 << n) == 0 and value >> n < 256)
            writes.append((offset, struct.pack("<HH", (0x20 + register) << 8 | value >> shift, shift << 6 | register * 9)))
    for k, spot in enumerate(member_spots(home, arena, boss.spots)):
        writes.append((boss.item_level_offset - 0x32 + 8 + 8 * k + 2, struct.pack("<HH", *spot)))
    if arena == "Giant's Graveyard":
        offset, _old, new = GRAVEYARD_START_Y
        writes.append((offset, struct.pack("<H", new)))
    return writes


def room_writes(dungeon: str, home: str, arena: str) -> list[tuple[int, bytes]]:
    """Put the boss from `home` and the arena from `arena` into a dungeon."""
    slot, boss, room = (ROOM_BY_DUNGEON[d] for d in (dungeon, home, arena))
    (map_entry, room_entry, spawn_entry, event_entry) = (offset for offset, _old in slot.entries)
    values = [(map_entry, room.entries[0][1]), (room_entry, room.entries[1][1]),
              (spawn_entry, boss.entries[2][1]), (event_entry, boss.entries[3][1])]
    writes = []
    if arena != home:
        # The room's script starts the boss.
        values.append(((room.entries[1][1] & 0x1FFFFFF) + 0x24, boss.script))
        writes += position_writes(home, arena)
    elif home == "Demons' Tower" and dungeon != home:
        # Her second room becomes the area after the dungeon's last one. The
        # first room's script looks it up in her own dungeon's table.
        area = room_number(slot)[1] + 1
        values += [(map_entry + 4, DARK_ANGEL_ROOM_2[0]), (event_entry + 4, DARK_ANGEL_ROOM_2[1]),
                   (DARK_ANGEL_TABLE[0], DARK_ANGEL_TABLE[1] + (room_number(room)[1] + 1 - area) * 4)]
        writes.append((DARK_ANGEL_NEXT_AREA, struct.pack("<H", area)))
        writes += [(offset, bytes([area - 1])) for offset in DARK_ANGEL_AREA_CHECKS]
    return writes + [(offset, struct.pack("<I", value)) for offset, value in values]


def boss_rom_writes(placement: dict[str, str], scaling: bool,
                    arenas: dict[str, str] | None = None, rows=(), table_at: int | None = None,
                    order: dict[str, str] | None = None) -> list[tuple[int, bytes]]:
    """Every ROM write for a placement. Bosses that stay home change nothing.
    arenas: with the room shuffle; otherwise worked out from the placement.
    rows, table_at: see visual_writes. order: dungeon_order.py; a boss is as strong as
    the one of the place its dungeon has."""
    arenas = plan_arenas(placement) if arenas is None else arenas
    writes = visual_writes(arenas, rows, table_at)
    for dungeon, home in placement.items():
        slot, boss = ROOM_BY_DUNGEON[(order or {}).get(dungeon, dungeon)], ROOM_BY_DUNGEON[home]
        if not dungeon == home == arenas[dungeon]:
            writes += room_writes(dungeon, home, arenas[dungeon])
        if slot == boss:
            continue
        # Loot follows the dungeon, with or without scaling.
        writes.append((boss.item_level_offset, struct.pack("<H", slot.item_level)))
        if not scaling:
            continue
        for (record, advanced), stats in scaled_parts(boss, slot).items():
            for stat, offset in zip(STATS, STAT_OFFSETS):
                writes.append((stat_block(record, advanced) + offset, struct.pack("<H", stats[stat])))
        for offset, mode, power in boss.powers:   # "both" is scaled for Normal, the AP goal
            factor = power_factor(boss, slot, int(mode == "advanced"))
            writes.append((offset, bytes([min(max(round(power * factor), 1), 255)])))
        if home == "Chaos Castle":
            # movs r3, #level / str r3, [sp] / movs r1, #4 (kind), was: level and kind shared r1
            writes.append((DEATHARTE_SPELL_OFFSET, bytes([spell_level(boss, slot), 0x23, 0x00, 0x93, 0x04, 0x21])))
    return writes
