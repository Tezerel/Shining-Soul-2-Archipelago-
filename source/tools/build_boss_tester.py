"""Build the boss tester: boss_tester/boss_tester_data.lua (for boss_tester.lua) and a padded
copy of the clean ROM to play it on.

Run from the Archipelago source root with its venv:
    .venv/Scripts/python.exe <this folder>/tools/build_boss_tester.py

Each stage is a sphere's first story dungeon, at that sphere's entry level and
main skill level (data/spheres.py). In a stage every main final boss fights in
that dungeon's boss slot, and every mid/side fight in one side place of the same
sphere, each scaled exactly as the boss shuffle would (boss_rom_writes,
side_rom_writes, enemy_scaling.rom_writes). The tester writes a fight's bytes
into BizHawk's ROM memory before loading the fight and puts the old ones back
after, so the ROM file itself is never changed.

The side fights' scaling sits in a table after 16 MB, so the tester's ROM is the
clean ROM with 0x20000 zero bytes added: boss_tester/<name>. Never share it.
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, ".")
from worlds.shining_soul_2_ap.boss_shuffle import ROOM_BY_DUNGEON, boss_rom_writes, room_number, scaled_parts  # noqa: E402
from worlds.shining_soul_2_ap.client_logic import SKILL_OFFSETS_BY_CLASS  # noqa: E402
from worlds.shining_soul_2_ap.data.boss_rooms import BOSS_ROOMS  # noqa: E402
from worlds.shining_soul_2_ap.data.side_boss_rooms import SIDE_ROOMS  # noqa: E402
from worlds.shining_soul_2_ap.data.skills import CLASS_IDS, CLASSES, core_skill_candidates  # noqa: E402
from worlds.shining_soul_2_ap.data.spheres import ADVANCED_SPHERES, SPHERES  # noqa: E402
from worlds.shining_soul_2_ap.data.shadow_fix import SHADOW_FIX_WRITES  # noqa: E402
from worlds.shining_soul_2_ap.enemy_scaling import rom_writes  # noqa: E402
from worlds.shining_soul_2_ap.side_boss_shuffle import (  # noqa: E402
    SIDE_BY_BOSS, scaled_stats, side_rom_writes, side_scaling_entries, side_scaling_writes)

ROOT = Path(__file__).resolve().parent.parent
CLEAN = (ROOT / "Shining Soul II (USA)" / "Shining Soul II (USA).gba").read_bytes()
PAD = 0x20000
OUT_ROM = ROOT / "boss_tester" / "Shining Soul II (USA) - boss tester.gba"
OUT_LUA = ROOT / "boss_tester" / "boss_tester_data.lua"

# The side place of each sphere where the mid/side fights are tried.
SIDE_PLACE = {1: "Slimes", 2: "Captain Robert", 3: "Clones", 4: "Gillespie 1"}
# What a new character of each class has at 0x02003C80-0x02003D1B (weapons;
# tests/class_start_gear.lua, read from a New Game of each class).
START_GEAR = {
    "Warrior": "00000000 00010000 00004E20 00000002 00000000 00000100 00450002 00450002 00000000 00000000 00240002 00240002 00000000 00000000 00000003",
    "Sorceress": "00000000 00010000 00004E20 00A90002 00000000 00000100 010A0002 010A0002 00000000 00000000 01110002 01110002 00000000 00000000 00000003",
    "Archer": "00000000 00010000 00004E20 00670002 00000000 00000100 00450002 00450002",
    "Dragonute": "00000000 00010000 00004E20 00240002 00000000 00000100 00880002 00880002",
    "Priestess": "00000000 00010000 00004E20 00A90002 00000000 00000100 00880002 00880002 00000000 00000000 013B0002 013B0002 00000000 00000000 00000003",
    "Brawler": "00000000 00010000 00004E20 00EB0002 00000000 00000100 00CA0002 00CA0002",
    "Dark Wizard": "00000000 00010000 00004E20 00A90002 00000000 00000100 015E0002 015E0002 00000000 00000000 017A0002 017A0002 00000000 00000000 00000003",
    "Ninja": "00000000 00010000 00004E20 00000002 00000000 00000100 00CA0002 00CA0002",
}
# ARM slots k = 1..3: item word at 0x02003C8C + 0x10*(k-1) = gear word 3 + 4*(k-1); a new
# character also has slot k's word just before it (word 2 + 4*(k-1)) for k = 2, 3.
# Weapons by class (cat 2 ids from items.csv): the class's starting weapons; mages keep
# only their melee weapons. A spell as the main skill puts its LV1 book in the next
# free slot (user, 2026-12-17: the Ninja had Shadow and no book for it).
MELEE = {"Warrior": [0x00, 0x45, 0x24], "Sorceress": [0xA9], "Archer": [0x67, 0x45],
         "Dragonute": [0x24, 0x88], "Priestess": [0xA9, 0x88], "Brawler": [0xEB, 0xCA],
         "Dark Wizard": [0xA9], "Ninja": [0x00, 0xCA]}
BOOKS = {r["name"][:-4]: int(r["item_id"], 16) for r in csv.DictReader(open(ROOT / "items.csv"))
         if r["section"] == "Books" and r["name"].endswith(" LV1")}


def gear_for(name, skill):
    words = [int(w, 16) for w in START_GEAR[name].split()] + [0] * 15
    words = words[:15]
    items = list(MELEE[name])
    if skill in BOOKS:
        items.append(BOOKS[skill])
    for k in range(3):
        w = (items[k] << 16) | 2 if k < len(items) else 0
        words[3 + 4 * k] = w
        if k:
            words[2 + 4 * k] = w
    words[14] = 3 if len(items) == 3 else 0    # a new character with three weapons has 3 here
    return words


BASE_STATS = {"Warrior": (15, 15, 5, 15), "Sorceress": (9, 9, 23, 9), "Archer": (12, 18, 8, 12),
              "Dragonute": (16, 13, 5, 16), "Priestess": (12, 10, 15, 13), "Brawler": (16, 17, 5, 12),
              "Dark Wizard": (10, 9, 21, 10), "Ninja": (13, 18, 7, 12)}
EXP = {int(r["level"]): int(r["total_exp"]) for r in csv.DictReader(open(ROOT / "exp_chart.csv"))}


def runs(writes):
    """{offset: byte}, last write wins -> [(offset, hex)] of contiguous bytes,
    leaving out zeros past the clean ROM (the padding is zero already)."""
    rom = {}
    for offset, data in writes:
        for i, b in enumerate(data):
            rom[offset + i] = b
    rom = {o: b for o, b in rom.items() if o < len(CLEAN) and b != CLEAN[o] or o >= len(CLEAN) and b}
    out = []
    for o in sorted(rom):
        if out and out[-1][0] + len(out[-1][1]) == o:
            out[-1][1].append(rom[o])
        else:
            out.append((o, [rom[o]]))
    return [(o, bytes(b).hex()) for o, b in out]


def lua_runs(r):
    return "{" + ",".join(f"{{0x{o:X},'{h}'}}" for o, h in r) + "}"


def main_fight(slot_dungeon, home):
    slot, boss = ROOM_BY_DUNGEON[slot_dungeon], ROOM_BY_DUNGEON[home]
    placement = {slot_dungeon: home, home: slot_dungeon}   # a swap: every arena is worked out
    if home == slot_dungeon:
        placement = {slot_dungeon: home}
    writes = boss_rom_writes(placement, True) + SHADOW_FIX_WRITES
    stats = scaled_parts(boss, slot) if home != slot_dungeon else None
    hp = [[(stats[p[0], a]["VIT"] if stats else p[2 + a][3]) * 3 for p in boss.parts] for a in (0, 1)]
    loc, area = room_number(slot)
    return dict(boss=boss.boss, place=f"{slot_dungeon} (final boss room)", loc=loc, area=area,
                desc=slot.entries[1][0], hp=hp, writes=runs(writes))


def side_fight(place, name):
    slot, boss = SIDE_BY_BOSS[place], SIDE_BY_BOSS[name]
    placement = {place: name}
    writes = (side_rom_writes(placement) + rom_writes({}, side_scaling_entries(placement))
              + side_scaling_writes(placement) + SHADOW_FIX_WRITES)
    stats = scaled_stats(boss, slot)
    hp = [[stats[p[0], a][3] * 3 for p in boss.parts] for a in (0, 1)]
    return dict(boss=name, place=f"{slot.dungeon} ({place}'s room)", loc=slot.place[0], area=slot.place[1],
                desc=slot.entries[1][0], hp=hp, writes=runs(writes), spot=slot.spots[0])


lines = ["-- GENERATED by tools/build_boss_tester.py. Don't edit.", "return {", "classes = {"]
for name in CLASSES:
    skills = [s.name for s in core_skill_candidates(name, True, True)]
    prim = [SKILL_OFFSETS_BY_CLASS[name].index(s) + 1 for s in skills]
    missing = [s for s in skills if s not in BOOKS and s not in
               ("Sword", "Spear", "Axe", "Rod", "Bow", "Flail", "Claws", "Knife")]
    assert not missing, (name, missing)
    lines.append(f"  {{name={name!r}, id={CLASS_IDS[name]}, stats={{{','.join(map(str, BASE_STATS[name]))}}}, "
                 f"skills={{{','.join(repr(s) for s in SKILL_OFFSETS_BY_CLASS[name])}}}, primary={{{','.join(map(str, prim))}}}, "
                 "gear={" + ",".join("{" + ",".join(f"0x{w:08X}" for w in gear_for(name, sk)) + "}" for sk in skills) + "}},")
lines += ["},", "stages = {"]
for sphere in (*SPHERES, *ADVANCED_SPHERES):
    normal = SPHERES[(sphere.number - 1) % 4]
    advanced = int(sphere.number > 4)
    level = sphere.required_char_level + 1   # shown level; the stored one is 0-based
    level = 2 if sphere.number == 1 else level   # the first level up comes after the tutorial
    slot_dungeon = normal.mandatory_dungeons[0]
    fights = [main_fight(slot_dungeon, room.dungeon) for room in BOSS_ROOMS]
    fights += [side_fight(SIDE_PLACE[normal.number], room.boss) for room in SIDE_ROOMS]
    lines.append(f"  {{name='Stage {sphere.number}: {slot_dungeon}{' (Advanced)' if advanced else ''}', "
                 f"advanced={str(bool(advanced)).lower()}, level={level}, exp={EXP[level]}, skill={sphere.required_primary_level}, fights={{")
    for f in fights:
        spot = f"spot={{{f['spot'][0]},{f['spot'][1]}}}, " if "spot" in f else ""
        hp = "/".join(map(str, f["hp"][advanced]))
        lines.append(f"    {{boss={f['boss']!r}, place={f['place']!r}, loc={f['loc']}, area={f['area']}, desc=0x{f['desc']:X}, "
                     f"{spot}hp={hp!r}, writes={lua_runs(f['writes'])}}},")
    lines.append("  }},")
lines += ["},", "}"]
OUT_LUA.write_text("\n".join(lines) + "\n", newline="\n")
OUT_ROM.parent.mkdir(exist_ok=True)
OUT_ROM.write_bytes(CLEAN + bytes(PAD))
print("wrote", OUT_LUA, f"({OUT_LUA.stat().st_size // 1024} KB) and", OUT_ROM)
