"""Decode every monster spawn group in the ROM.

A group is 0x38 bytes: u16 X, Y, W, H (trigger zone, tiles), then up to 5
members of u16 species (= monster id + 1, plus flag bits 0xF000), X, Y, ?;
then u16 ?, item level for common drops (+0x32), ?, 0. Groups form one array;
an all-zero group ends each area, and areas are stored dungeon by dungeon in
the walkthrough's order, so every group has an exact dungeon and area.

(Until 2026-12-15 this used a 0x70 stride and 13 members, which skipped
every second group -- 512 of 1,044.)

    python tools/find_spawn_groups.py          # print, and check against the walkthrough
    python tools/find_spawn_groups.py --write  # also rewrite spawn_groups.tsv and
                                               # the world's data/spawn_groups.py
"""
import collections
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORLD_MODULE = os.path.join(ROOT, "shining_soul_2_ap", "shining_soul_2_ap", "data", "spawn_groups.py")
START, END, STRIDE, MEMBERS = 0x4F3DB0, 0x5051F8, 0x38, 5

# Dungeon -> number of area lists, in ROM order. None = not a place the
# randomizer covers (tutorial, multiplayer/test rooms).
LAYOUT = [
    ("Goblin Fort", 8), ("Giant's Graveyard", 10), ("Wizari's Palace", 15), ("Fairy Spring", 13),
    ("Robert's Pirate Ship", 14), ("Driazhek Desert", 17), ("Koldazhek Cave", 13), ("Demons' Tower", 19),
    ("Hottazhek Volcano", 17), ("Chaos Castle", 21), ("Royal Colosseum", 10), (None, 10),
    ("Beast Mountain", 8), ("Underground Labyrinth", 7), ("Grandma Colita's Well", 6), ("Mushroom Forest", 5),
    ("Ancient Ruins of Heroes", 10), ("Ipa's Palace Shop", 5), ("Unknown Derelict", 6), ("Forgotten Dungeon", 5),
]


def load_names():
    names = {}
    for line in open(os.path.join(ROOT, "bestiary_stats.tsv"), encoding="utf-8"):
        if not line.startswith(("#", "id\t")):
            p = line.split("\t")
            names[int(p[0], 16)] = p[1]
    return names


def decode(rom):
    """[(offset, dungeon or None, area (1-based list index), zone, members)]"""
    places = [(d, a + 1) for d, n in LAYOUT for a in range(n)]
    out, i = [], 0
    for o in range(START, END, STRIDE):
        g = struct.unpack_from("<28H", rom, o)
        if not any(g):
            i += 1
            continue
        mem = [(o + 8 + 8 * k, *g[4 + 4 * k:8 + 4 * k]) for k in range(MEMBERS) if g[4 + 4 * k]]
        if mem:
            out.append((o, *places[i], g[:4], mem))
    assert i == len(places), f"{i} area lists in ROM, LAYOUT has {len(places)}"
    return out


def check_bestiary(groups, names):
    """Every monster in every dungeon must be listed there by the bestiary."""
    if not os.path.exists(os.path.join(ROOT, "bestiary_locations.tsv")):
        return collections.Counter()
    loc = collections.defaultdict(set)
    for line in open(os.path.join(ROOT, "bestiary_locations.tsv"), encoding="utf-8"):
        m = re.match(r"([0-9A-F]{2})\t", line)
        if m:
            loc[int(m[1], 16)].add(line.lower())
    bad = collections.Counter()
    for _o, dungeon, _a, _z, mem in groups:
        for _off, w, *_ in mem:
            mid = (w & 0xFFF) - 1
            if dungeon in (None, "Royal Colosseum") or mid not in names:
                continue
            key = dungeon.split("'")[0].split()[0].lower()
            if not any(key in text for text in loc[mid]):
                bad[dungeon, names[mid]] += 1
    return bad


def main():
    rom = open(os.path.join(ROOT, "Shining Soul II (USA)", "Shining Soul II (USA).gba"), "rb").read()
    names = load_names()
    groups = decode(rom)
    rows = []
    for o, dungeon, area, zone, mem in groups:
        desc = "; ".join(names.get((w & 0xFFF) - 1, f"#{(w & 0xFFF) - 1:02X}") + ("*" if w & 0xF000 else "")
                         for _off, w, *_ in mem)
        rows.append(f"{0x08000000 + o:08X}\t{dungeon or '(other)'}\t{area}\t" + "\t".join(map(str, zone))
                    + f"\t{desc}\t" + " ".join(f"{w:04X}@{x},{y}" for _off, w, x, y, _z in mem))
    print("\n".join(rows))
    per = collections.Counter()
    for _o, d, _a, _z, mem in groups:
        per[d or "(other)"] += len(mem)
    print(f"{len(groups)} groups, {sum(per.values())} members: {dict(per)}")
    print("monsters the bestiary doesn't list for that dungeon:", dict(check_bestiary(groups, names)) or "none")
    if "--write" not in sys.argv:
        return
    with open(os.path.join(ROOT, "spawn_groups.tsv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("# Monster spawn groups (tools/find_spawn_groups.py), 0x38-byte blocks in ROM 0x084F3DB0-0x085051F8.\n"
                "# zone = trigger area in tiles. members = species_hex@x,y with species = monster id + 1 (flag bits 0xF000, shown as *).\n"
                "# area = index of the area's list in ROM; a few dungeons have more lists than the walkthrough has areas.\n"
                "# (other) = tutorial, multiplayer and test rooms. #XX = boss/actor id without a bestiary entry.\n"
                "addr\tdungeon\tarea\tzone_x\tzone_y\tzone_w\tzone_h\tmonsters\tmembers\n" + "\n".join(rows) + "\n")
    with open(WORLD_MODULE, "w", encoding="utf-8", newline="\n") as f:
        f.write('"""GENERATED by tools/find_spawn_groups.py --write (research repo). Don\'t edit.\n\n'
                "Every monster spawn group in the USA ROM that belongs to a dungeon, bosses\n"
                "included. species & 0xFFF = monster id + 1; the flag bits (0xF000) stay with the\n"
                "slot. area = index of the area's list within the dungeon (1-based).\n" '"""\n\n'
                "# Monster ids with a bestiary entry (the ones that have a monster card).\n"
                "BESTIARY_IDS = frozenset({" + ", ".join(f"{i:#04x}" for i in sorted(names)) + "})\n\n"
                "# (group ROM offset, dungeon, area, ((member species-field ROM offset, original u16), ...))\n"
                "SPAWN_GROUPS: list[tuple[int, str, int, tuple[tuple[int, int], ...]]] = [\n")
        for o, dungeon, area, _zone, mem in groups:
            if dungeon:
                f.write(f"    ({o:#08x}, {dungeon!r}, {area}, ("
                        + ", ".join(f"({off:#08x}, {w:#06x})" for off, w, *_ in mem) + ",)),\n")
        f.write("]\n")


if __name__ == "__main__":
    main()
