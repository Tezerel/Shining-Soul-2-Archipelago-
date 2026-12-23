"""Generate data/boss_rooms.py (boss_shuffle.py's input) from the clean USA ROM.

    python tools/build_boss_data.py

ROM facts and how they were found: docs/boss_randomizer_plan.md. Every
expected instruction is checked, so a wrong address stops the script.
"""
import hashlib
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROM = (ROOT / "Shining Soul II (USA)" / "Shining Soul II (USA).gba").read_bytes()
OUT = ROOT / "shining_soul_2_ap" / "shining_soul_2_ap" / "data" / "boss_rooms.py"
assert hashlib.md5(ROM).hexdigest() == "f4a655e23638e79eacf44a456faee6a4"

RECORDS, RECORD_SIZE, ADVANCED = 0x487E0C, 0x24C, 0xC5
STAT_OFFSETS = {"ATK": 0, "DEX": 2, "INT": 4, "VIT": 6, "DEF": 10, "LV": 16}   # from record + 0x174

# dungeon, boss, location number, area (0-based), descriptor table, spawn-list
# table, spawn group, calls of the two fixed-power attack routines.
# mode: which game mode uses the number ("both" if there is no mode check).
BOSSES = [
    ("Goblin Fort", "Colonel Gobovich", 1, 7, 0x547668, 0x5061CC, 0x4F46A8,
     [(0x98AE0, "both"), (0x98D94, "both")]),
    ("Giant's Graveyard", "Grove Giant", 2, 9, 0x54979C, 0x5061EC, 0x4F54E0,
     [(0x9A3A6, "advanced"), (0x9A3BA, "normal")]),
    ("Wizari's Palace", "Wizari", 3, 14, 0x54C8D0, 0x506214, 0x4F6740,
     [(0x9BBE0, "advanced"), (0x9BBF6, "normal"), (0x9C006, "both")]),
    ("Fairy Spring", "Clione", 4, 12, 0x54F21C, 0x506250, 0x4F7578,
     [(0x9EC0E, "advanced"), (0x9EC26, "normal"), (0x9F010, "advanced"), (0x9F03A, "normal")]),
    ("Robert's Pirate Ship", "Kraken", 5, 13, 0x551FF0, 0x506284, 0x4F8CE0,
     [(0xA0718, "advanced"), (0xA073A, "normal")]),
    ("Driazhek Desert", "Oswald", 6, 16, 0x555010, 0x5062BC, 0x4FAAD8,
     [(0xA1A5A, "advanced"), (0xA1A72, "normal"), (0xA1DF0, "advanced"), (0xA1E06, "normal")]),
    ("Koldazhek Cave", "Vaitali", 7, 12, 0x557840, 0x506300, 0x4FBBE8, []),
    ("Demons' Tower", "Dark Angel", 8, 17, 0x55B058, 0x506334, 0x4FCEB8,
     [(0xA5138, "advanced"), (0xA5152, "normal"), (0xA61CE, "advanced"), (0xA61F2, "normal")]),
    ("Hottazhek Volcano", "Holy Guardian of Fire", 9, 16, 0x55DAD8, 0x50637C, 0x4FDCF0,
     [(0xA8BC0, "advanced"), (0xA8BDA, "normal"), (0xA8DCA, "advanced"), (0xA8DDE, "normal")]),
    ("Chaos Castle", "Deatharte of Darkness", 10, 20, 0x56166C, 0x5063C0, 0x4FF7A0, []),
]


def u16(o): return struct.unpack_from("<H", ROM, o)[0]
def u32(o): return struct.unpack_from("<I", ROM, o)[0]


def power_byte(call: int) -> int:
    """Offset of the 'movs r1, #power' that belongs to a call."""
    assert u16(call) >> 11 == 0x1E and u16(call + 2) >> 11 == 0x1F, hex(call)   # a bl
    target = (u16(call) & 0x7FF) << 12 | (u16(call + 2) & 0x7FF) << 1
    target = (call + 4 + (target - 0x800000 if target & 0x400000 else target)) & 0xFFFFFF
    assert target in (0x29938, 0x29BAC), hex(target)
    for o in range(call - 2, call - 12, -2):
        if u16(o) >> 8 == 0x21:   # movs r1, #imm
            return o
    raise AssertionError(f"no power before {call:X}")


def is_advanced_branch(call: int) -> bool:
    """'bl 0x0800C814; cmp r0, #1; bne' a few instructions before the call."""
    return any(u16(o) == 0x2801 and u16(o + 2) >> 8 == 0xD1 for o in range(call - 14, call - 4, 2))


def main() -> None:
    lines = []
    for dungeon, boss, loc, area, descriptors, spawns, group, calls in BOSSES:
        entries = [0x48553C + loc * 0x74 + 0x10 + area * 4, descriptors + area * 4,
                   spawns + area * 4, 0x5058D0 + (loc - 1) * 0x64 + area * 4]
        descriptor = u32(entries[1]) & 0x1FFFFFF
        if boss == "Dark Angel":   # two rooms: area 17 leads to area 18, where the fight is
            assert u16(descriptor + 0x10) == 18 and u32(0x8DF34) == 0x08000000 + descriptors
        else:
            assert u32(u32(entries[2]) & 0x1FFFFFF) == 0x08000000 + group, dungeon
            assert u16(descriptor + 0x10) == 0xFFFF, dungeon   # its exit leaves the dungeon
        parts = []
        for k in range(5):
            word = u16(group + 8 + 8 * k)
            if word and (record := (word & 0xFFF) - 1) not in [p[0] for p in parts]:
                count = sum(u16(group + 8 + 8 * j) & 0xFFF == word & 0xFFF for j in range(5))
                stats = [tuple(u16(RECORDS + (record + m * ADVANCED) * RECORD_SIZE + 0x174 + o)
                               for o in STAT_OFFSETS.values()) for m in (0, 1)]
                if record == 0xAA:
                    count = 0   # Vaitali's body: the fight keeps its HP at 999, only the other parts can die
                parts.append((record, count, stats[0], stats[1]))
        powers = []
        for call, mode in calls:
            assert is_advanced_branch(call) == (mode == "advanced"), hex(call)
            o = power_byte(call)
            powers.append((o, mode, ROM[o]))
        lines.append(f"    BossRoom({dungeon!r}, {boss!r},\n"
                     f"             ({', '.join(f'(0x{o:06X}, 0x{u32(o):08X})' for o in entries)}),\n"
                     f"             0x{group + 0x32:06X}, {u16(group + 0x32)},\n"
                     f"             ({''.join(f'(0x{r:02X}, {c}, {n}, {a}), ' for r, c, n, a in parts).rstrip()}),\n"
                     f"             ({''.join(f'(0x{o:05X}, {m!r}, {v}), ' for o, m, v in powers).rstrip()}),\n"
                     f"             {tuple((u16(group + 10 + 8 * k), u16(group + 12 + 8 * k)) for k in range(5) if u16(group + 8 + 8 * k))},\n"
                     f"             0x{u32(descriptor + 0x24):08X}),\n")
    # Deatharte's one spell: movs r1, #4 (kind) / str r1, [sp] (level) / movs r3, #4 (level)
    assert ROM[0xA9C26:0xA9C2C] == bytes.fromhex("042100910423")
    OUT.write_text(f'''"""GENERATED by tools/build_boss_data.py (research repo). Don't edit.

The final boss rooms that the boss shuffle swaps, read from the clean USA ROM.
"""
from __future__ import annotations

from typing import NamedTuple

STATS = {tuple(STAT_OFFSETS)!r}
STAT_OFFSETS = {tuple(STAT_OFFSETS.values())!r}   # from a stat block


def stat_block(record: int, advanced: int) -> int:
    """ROM offset of a monster record's stats (u16 each)."""
    return 0x{RECORDS + 0x174:X} + (record + advanced * 0x{ADVANCED:X}) * 0x{RECORD_SIZE:X}


class BossRoom(NamedTuple):
    dungeon: str
    boss: str
    # The room's four table entries: map, descriptor, spawn list, event. (ROM offset, original u32)
    entries: tuple[tuple[int, int], ...]
    item_level_offset: int   # u16 in the boss's spawn group
    item_level: int
    parts: tuple[tuple[int, int, tuple[int, ...], tuple[int, ...]], ...]   # record, how many, Normal and Advanced stats
    powers: tuple[tuple[int, str, int], ...]   # fixed attack power: ROM offset of the byte, mode, original
    spots: tuple[tuple[int, int], ...]   # where the spawn group's members stand (tiles)
    script: int   # the room's script (descriptor + 0x24): starts the boss


# Story order.
BOSS_ROOMS: tuple[BossRoom, ...] = (
{"".join(lines)})

# Dark Angel's second room (area 18 at home): map and event table values, the
# u16 in her first room's descriptor that says which area comes next, and the
# pointer to her dungeon's descriptor table in the first room's script.
DARK_ANGEL_ROOM_2 = (0x{u32(0x48553C + 8 * 0x74 + 0x10 + 18 * 4):08X}, 0x{u32(0x5058D0 + 7 * 0x64 + 18 * 4):08X})
DARK_ANGEL_NEXT_AREA = 0x{(u32(0x55B058 + 17 * 4) & 0x1FFFFFF) + 0x10:X}
DARK_ANGEL_TABLE = (0x8DF34, 0x{u32(0x8DF34):08X})
# Her first room waits until the player is on the platform AND in area 17: the
# two `cmp r0, #17` instructions (the number is their first byte).
DARK_ANGEL_AREA_CHECKS = (0xA71F8, 0xA72D6)

# Deatharte's spell: 6 bytes of code that set its kind and its level (4).
DEATHARTE_SPELL_OFFSET = 0xA9C26
DEATHARTE_SPELL_LEVEL = 4
''', encoding="utf8", newline="\n")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
