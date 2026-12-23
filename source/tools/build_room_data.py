"""Generate the world's data/rooms.py for the room shuffle (docs/room_randomizer_plan.md):
every room of the ten main dungeons and of four side areas, read from the clean USA ROM.

    python tools/build_room_data.py
"""
import collections
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_enemy_scaling_data import ADV, DATA, REC, RSZ  # noqa: E402
from list_room_objects import NAMES, R, ROOT, objects, rooms, tier, u16, u32  # noqa: E402
from room_graph import blocks  # noqa: E402
from room_swap import cells, groups  # noqa: E402

pkg = types.ModuleType("ss2w")
pkg.__path__ = [os.path.join(ROOT, "shining_soul_2_ap", "shining_soul_2_ap")]
sys.modules["ss2w"] = pkg
from ss2w import client_logic as cl  # noqa: E402
from ss2w.data.monster_stats import MONSTER_STATS  # noqa: E402
from ss2w.data.spawn_groups import SPAWN_GROUPS  # noqa: E402
from ss2w.id_assignment import RETIRED_LOCATIONS  # noqa: E402

CHESTS = ("bronze", "silver", "gold")   # object types in this order, per dungeon
CHEST_BASE = {1: 30, 2: 33, 3: 37, 4: 40, 5: 43, 6: 46, 7: 49, 8: 52, 9: 55, 10: 58,
              18: 30, 20: 58, 22: 43, 23: 55}
# The side areas that take part. Not Beast Mountain (two versions of each room with the same checks), Mushroom Forest
# (mushrooms and a quest in most rooms), Ipa's Palace (the shop's quest, a purple chest) or the Underground Labyrinth
# (its monsters go from the Graveyard's level to Chaos Castle's, room by room).
SIDE = (18, 20, 22, 23)
# Stay where they are: a quest item or a scene is in them.
QUEST = {(1, 5): "Captain Gully, Prison Key", (1, 6): "Red Shoe (hidden object, loot table 8)", (2, 5): "Boken's Soul",
         (2, 8): "Boken's revival", (3, 5): "Princess Camille's prison", (4, 7): "Umbrella hobbits", (5, 6): "own script",
         (5, 11): "Grandson", (7, 5): "Yeti King + Camille in the ice", (8, 3): "scripted actor",
         (8, 17): "Tower Keys (purple)", (8, 18): "own script before the boss",
         (22, 4): "cube puzzle with a gold chest that isn't a check"}
MID = {(5, 13), (6, 6), (8, 14), (9, 5), (9, 13), (10, 15), (10, 18), (10, 19)}
FINAL = {(1, 8), (2, 10), (3, 15), (4, 13), (5, 14), (6, 17), (7, 13), (8, 19), (9, 17), (10, 21)}
PAIRS = [((3, 7), (3, 8)), ((4, 4), (4, 5)), ((4, 9), (4, 10)), ((6, 4), (6, 5)), ((10, 6), (10, 7))]


def objects_at(desc):
    """Like objects(), with each entry's ROM offset: [(kind, layout, type, offset of the type u16)]"""
    out = []
    for b in blocks(desc):
        if u16(b) in (8, 9):
            for k in range(u16(b + 2)):
                for j in range(4):
                    at = (b + 4 + 36 * k + 8 * j) & 0x1FFFFFF
                    if u16(at + 4):
                        out.append((u16(b), k, u16(at + 4), at + 4))
    return out


def checks(loc, name, room, desc):
    """Chest locations in a room (final arenas: none, their gold chest belongs to the dungeon)."""
    objs, names = objects_at(desc), []
    for lay in sorted({o[1] for o in objs if o[0] == 9} or {0}):
        count = collections.Counter()
        for kind, k, t, _at in objs:
            if kind == 9 and k != lay or tier(t) not in CHESTS + ("purple",):
                continue
            count[tier(t)] += 1
            names += [n for n in cl.chest_names(name, room, tier(t).capitalize(), count[tier(t)]) if n not in names and n not in RETIRED_LOCATIONS]
    return names


def main():
    out, extra, loot = {}, {}, collections.defaultdict(set)
    known = {*range(1, 11), *SIDE}
    last = {loc: max(a for l, _n, a, _d in rooms() if l == loc) for loc in SIDE}
    members = collections.defaultdict(list)
    for g, d, a, m in SPAWN_GROUPS:
        members[d, a].append((g, m))
    for loc, name, a, desc in rooms():
        if loc not in known:
            continue
        slot = (loc, a + 1)
        doors = [b & 0x1FFFFFF for b in blocks(desc) if u16(b) in (1, 7)]
        assert len(doors) == 1
        n = u16(doors[0] + 2)
        entries = [R[doors[0] + 4 + 0x24 * k:doors[0] + 4 + 0x24 * (k + 1)] for k in range(n)]
        gs = [g for g, _m in members[name, a + 1]]
        assert not gs or slot in FINAL | MID or gs == [g & 0x1FFFFFF for g, *_ in groups(loc, a)], slot
        kind = ("quest" if slot in QUEST else "first" if a == 0 else "mid" if slot in MID else "final" if slot in FINAL
                else "last" if a == last.get(loc)
                else "pair" if any(slot in p for p in PAIRS) else "room")
        if kind in ("room", "pair"):
            loot[loc] |= {u16(g + 0x32) for g in gs}
            for _g, m in members[name, a + 1]:
                for _off, word in m:
                    i = (word & 0xFFF) - 1
                    if i not in MONSTER_STATS:
                        s = [[u16(REC + (i + ADV * adv) * RSZ + 0x174 + 2 * k) for k in (0, 1, 2, 3, 5, 8)] for adv in (0, 1)]
                        extra[i] = tuple((tuple(x), ()) for x in s)
        chests = [(at, CHESTS.index(tier(t))) for _k, _l, t, at in objects_at(desc) if tier(t) in CHESTS and slot != (22, 4)]
        assert all(t == CHEST_BASE[loc] + CHESTS.index(tier(t)) for _k, _l, t, _at in objects_at(desc) if tier(t) in CHESTS and slot != (22, 4))   # that chest is the Desert's type
        out[slot] = (kind, tuple((o, u32(o)) for o in cells(loc, a)), doors[0], tuple(e.hex() for e in entries),
                     tuple(gs), tuple(chests), tuple(checks(loc, name, a + 1, desc)) if kind != "final" else ())
    assert all(len(v) == 1 for v in loot.values()), loot
    lines = ['"""GENERATED by tools/build_room_data.py (research repo). Don\'t edit.',
             "Every room of the ten main dungeons and four side areas, for room_shuffle.py. Keys: (location, room), both from 1.", '"""',
             "from __future__ import annotations", "", "from dataclasses import dataclass", "", "",
             "@dataclass(frozen=True)", "class Room:",
             "    kind: str   # first, quest, last (these stay; last = a side area's boss room), room, pair, mid, final",
             "    cells: tuple[tuple[int, int], ...]   # map, descriptor, spawn list, event: (ROM offset, value)",
             "    doors: int   # ROM offset of the door block: u16 kind, u16 count, entries of 0x24 bytes",
             "    entries: tuple[str, ...]   # start x, y, facing, 0; two exits of x, y, next area, transition; +0x20 script",
             "    groups: tuple[int, ...]   # spawn groups",
             "    chests: tuple[tuple[int, int], ...]   # ROM offset of the object type, 0 bronze / 1 silver / 2 gold",
             "    checks: tuple[str, ...]   # its chest locations", "", "",
             f"NAMES = {dict((l, NAMES[l]) for l in sorted(known))!r}",
             f"PAIRS = {PAIRS!r}",
             "# Object type of a dungeon's bronze chest (silver and gold follow): how tough it is and what it holds.",
             f"CHEST_BASE = {CHEST_BASE!r}",
             "# What a dungeon's monsters drop (spawn group +0x32).",
             f"LOOT = {dict((l, min(v)) for l, v in sorted(loot.items()))!r}",
             "# Monsters without a bestiary entry in rooms that move, like monster_stats.MONSTER_STATS.",
             f"EXTRA_STATS = {extra!r}", "", "ROOMS: dict[tuple[int, int], Room] = {"]
    for slot, r in out.items():
        lines.append(f"    {slot}: Room({', '.join(hex(v) if k == 2 else repr(v) for k, v in enumerate(r))}),")
    lines += ["}", ""]
    with open(os.path.join(DATA, "rooms.py"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    print(len(out), "rooms", collections.Counter(r[0] for r in out.values()), "extra", list(map(hex, extra)), "loot", dict(loot),
          "checks", sum(len(r[6]) for r in out.values()))


if __name__ == "__main__":
    main()
