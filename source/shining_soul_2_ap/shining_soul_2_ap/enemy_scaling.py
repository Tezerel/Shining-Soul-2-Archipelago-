"""
Enemy scaling: a shuffled monster fights at the level of the spot it stands on.

Design: research repo docs/enemy_randomizer_plan.md. Each spawn spot keeps
the level of the monster that stood there in the original game. A monster
moved there takes that level, and its stats become what is typical for that
level, times a bit over half of its own character (tanky, frail, accurate).
Spells move up or down a level or two the same way. Speed, resistances,
behaviour and rare drops stay the species' own. HP (VIT x 3) and EXP
(LV x 3) follow, because the game derives them from the same numbers.

Mana is INT x 20, so it follows too. All the math happens here. The ROM hook (data/scaling_hook.py) only copies
the finished numbers over a monster's stats as it spawns, so it needs no
client, and Normal and Advanced mode each get their own numbers.
"""
from __future__ import annotations

import struct
from functools import lru_cache

from .data.monster_stats import MONSTER_STATS
from .data.rooms import EXTRA_STATS
from .data.scaling_hook import (
    BOSS_HOOK_WRITES, ENTRY_SIZE, GROUPS_START, HOOK_WRITES, MAX_SPELLS, TABLE_OFFSET, TABLE_SIZE,
)
from .data.spawn_groups import SPAWN_GROUPS

ATK, DEX, INT, VIT, DEF, LV = range(6)
KEEP = 0.6   # how much of a species' own character survives (0 = none, 1 = all)
CLAMP = {ATK: (.75, 1.33), DEX: (.75, 1.33), INT: (.75, 1.33), VIT: (.6, 1.6), DEF: (.6, 1.6)}
# Boss-like or odd monsters that would bend the "typical stats" curve.
CURVE_OUTLIERS = {0x04, 0x6A, 0x2C, 0x94, 0x95, 0x96, 0x82, 0x83, 0x84, 0x50, 0x6C, 0x78, 0x8A, 0x8D, 0x90}
CURVE_WIDTH = 14   # levels either side that count towards the typical value
SPELL_BASE, SPELL_LEVELS = 0x1F, 7


@lru_cache(maxsize=None)
def typical_stats(advanced: int) -> dict[int, list[float]]:
    """stat -> typical value at level 1..255 (index level - 1): a weighted
    local line fit over all ordinary monsters, never decreasing."""
    points = [s for i, modes in MONSTER_STATS.items() if i not in CURVE_OUTLIERS
              for s in [modes[advanced][0]] if s[LV]]
    low, high = min(s[LV] for s in points), max(s[LV] for s in points)
    curves = {}
    for stat in CLAMP:
        curve: list[float] = []
        for level in range(1, 256):
            x = min(max(level, low), high)
            near = [((1 - (abs(s[LV] - x) / CURVE_WIDTH) ** 3) ** 3, s[LV], s[stat]) for s in points
                    if abs(s[LV] - x) < CURVE_WIDTH and (stat != INT or s[INT] > 0)]   # INT: casters only
            value = curve[-1] if curve else 0.0   # 0 = not known yet, filled in below
            if len(near) >= 3:
                total = sum(w for w, _, _ in near)
                mean_x = sum(w * l for w, l, _ in near) / total
                mean_y = sum(w * y for w, _, y in near) / total
                spread = sum(w * (l - mean_x) ** 2 for w, l, _ in near)
                slope = sum(w * (l - mean_x) * (y - mean_y) for w, l, y in near) / spread if spread else 0
                value = max(1.0, mean_y + slope * (x - mean_x), value if curve else 1.0)
            curve.append(value)
        # Below the first level with enough monsters to fit (INT: casters
        # start at LV 9), use that level's value. A made-up low INT here once
        # left early casters with half the mana of the original's weakest.
        first = next(v for v in curve if v)
        curves[stat] = [v or first for v in curve]
    return curves


def _record(monster: int):
    return MONSTER_STATS.get(monster) or EXTRA_STATS[monster]


def scale_stats(monster: int, level: int, advanced: int = 0) -> tuple[int, ...]:
    """The monster's (ATK, DEX, INT, VIT, DEF, LV) converted to `level`."""
    own = _record(monster)[advanced][0]
    curves = typical_stats(advanced)
    out = [0] * 6
    for stat, (low, high) in CLAMP.items():
        if own[stat]:   # a stat of 0 stays 0 (a Dark Mage has no melee)
            character = (own[stat] / curves[stat][own[LV] - 1]) ** KEEP
            out[stat] = max(1, round(min(max(character, low), high) * curves[stat][level - 1]))
    out[LV] = level
    return tuple(out)


def _spell_tier(normal_level: int) -> int:
    """Usual spell level of an original monster (a starting rule to tune)."""
    return 1 if normal_level < 30 else 2 if normal_level < 70 else 3


def scale_spells(monster: int, normal_level: int, advanced: int = 0) -> tuple[tuple[int, int], ...]:
    """(attack-list offset, new attack id) of each spell, shifted within its
    own 7 levels. Both modes shift by the Normal-mode difference."""
    stats, _ = _record(monster)[0]
    shift = _spell_tier(normal_level) - _spell_tier(stats[LV])
    out = []
    for offset, attack in _record(monster)[advanced][1]:
        spell, level = divmod(attack - SPELL_BASE, SPELL_LEVELS)
        out.append((offset, SPELL_BASE + spell * SPELL_LEVELS + min(max(level + shift, 0), SPELL_LEVELS - 1)))
    return tuple(out)


def vanilla_level(monster: int, advanced: int = 0) -> int:
    return _record(monster)[advanced][0][LV]


def raw_entry(modes) -> bytes:
    """One table entry from ((stats, spells) for Normal, then Advanced)."""
    return b"".join(struct.pack("<6H", *stats) + b"".join(bytes(s) for s in spells).ljust(2 * MAX_SPELLS, b"\0")
                    for stats, spells in modes)


def _entry(monster: int, levels: tuple[int, int]) -> bytes:
    """levels: the spot's, for Normal and Advanced."""
    return raw_entry([(scale_stats(monster, levels[advanced], advanced),
                       scale_spells(monster, levels[0], advanced)) for advanced in (0, 1)])


def build_scaling_data(changes: dict[int, int], side_bosses: dict[tuple[int, int], bytes] | None = None,
                       spot_levels: dict[int, tuple[int, int]] | None = None) -> bytes:
    """The table and entries for a shuffle (enemy_shuffle.plan_shuffle):
    every moved monster takes the level of the one it replaces. side_bosses:
    ready-made entries per (group, member), from side_boss_shuffle.py. spot_levels:
    the levels of spots in rooms that the room shuffle moved (room_shuffle.py)."""
    spot_levels = spot_levels or {}
    table = bytearray(TABLE_SIZE)
    entries: list[bytes] = []
    numbers: dict[bytes, int] = {}

    def use(group: int, member: int, entry: bytes) -> None:
        if entry not in numbers:
            entries.append(entry)
            numbers[entry] = len(entries)
        struct.pack_into("<H", table, (group - GROUPS_START) // 4 + 2 * member, numbers[entry])

    for group, _dungeon, _area, members in SPAWN_GROUPS:
        for offset, word in members:
            if offset not in changes and offset not in spot_levels:
                continue
            monster, resident = (changes.get(offset, word) & 0xFFF) - 1, (word & 0xFFF) - 1
            levels = spot_levels.get(offset) or tuple(vanilla_level(resident, a) for a in (0, 1))
            if all(vanilla_level(monster, a) == levels[a] for a in (0, 1)):
                continue   # already at home at this level
            use(group, (offset - group - 8) // 8, _entry(monster, levels))
    for (group, member), entry in (side_bosses or {}).items():
        use(group, member, entry)
    assert len(entries) < 0x10000 and all(len(e) == ENTRY_SIZE for e in entries)
    return bytes(table) + b"".join(entries)


def rom_writes(changes: dict[int, int], side_bosses: dict[tuple[int, int], bytes] | None = None,
               spot_levels: dict[int, tuple[int, int]] | None = None) -> list[tuple[int, bytes]]:
    """Every ROM write the scaling needs: the hook, and the data appended
    after the 16 MB ROM. Boss-type spawns have their own routine, hooked only
    when a side boss needs it."""
    return [*HOOK_WRITES, *(BOSS_HOOK_WRITES if side_bosses else ()), (TABLE_OFFSET, build_scaling_data(changes, side_bosses, spot_levels))]
