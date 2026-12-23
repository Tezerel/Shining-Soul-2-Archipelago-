"""Room randomizer, step 1: the ROM writes that put one room in another room's slot, and
the data for tests/room_swap_test.lua.   python tools/room_swap.py "1.2=10.3" ["1.4=8.6" ...] [--rom out.gba]

"1.2=10.3": Goblin Fort's room 2 becomes Chaos Castle's room 3 (location.room, 1-based ROM rooms).
What follows the room: map, descriptor, spawn list, event (the four tables).
What follows the slot: next area, the script, and part of the transition word (see transition()).
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from list_room_objects import NAMES, R, ROOT, objects, table, tier, u16, u32
from room_graph import blocks

SPAWN_TABLES = dict(enumerate((0x5061CC, 0x5061EC, 0x506214, 0x506250, 0x506284, 0x5062BC, 0x506300, 0x506334, 0x50637C, 0x5063C0), 1)) | {18: 0x50647C, 20: 0x5064A8, 22: 0x5064E4, 23: 0x5064FC}
CHESTS = ("bronze", "silver", "gold", "purple")


def cells(loc, area):
    """ROM offsets of the slot's map, descriptor, spawn list and event entries (area 0-based)."""
    return (0x48553C + loc * 0x74 + 0x10 + 4 * area, table(loc) + 4 * area,
            SPAWN_TABLES[loc] + 4 * area, 0x5058D0 + (loc - 1) * 0x64 + 4 * area)


def doors(loc, area):
    """[ROM offset] of the 0x24-byte door entries: +0 start x, y, facing; +8 exit x, y; +0xC next area; +0xE transition; +0x20 script."""
    return [(b + 4 + 0x24 * k) & 0x1FFFFFF for b in blocks(u32(cells(loc, area)[1])) if u16(b) in (1, 7) for k in range(u16(b + 2))]


def transition(room, slot):
    """The word at +0xE of a door entry. High byte: which of the next room's entrances (slot). 0xF0 digit: the exit
    arrow, 2 left, 4 up, 5 up-right, 6 right, 8 = stand on the spot under a down arrow (room). Low digit: what comes next
    (slot: 0 the final boss, 1 an ordinary room, 4 a mini boss or scene), written differently per exit (room):
    0/1/4 walk out, 8/9/C a spot, A/E a spot with a tombstone on it."""
    kind = {0: 0, 1: 1, 4: 4, 8: 0, 9: 1, 0xC: 4, 0xA: 1, 0xE: 4}[slot & 0xF]
    if room & 0xF in (0xA, 0xE):
        assert kind, "no such code: a tombstone exit before a final boss"
        low = {1: 0xA, 4: 0xE}[kind]
    else:
        low = kind | room & 8
    return slot & 0xFF00 | room & 0xF0 | low


def swap_writes(placement):
    """placement = {(loc, area): (loc, area)} slot -> room, 0-based areas."""
    w = []
    for slot, room in placement.items():
        for to, frm in zip(cells(*slot), cells(*room)):
            w.append((to, struct.pack("<I", u32(frm))))
        home = doors(*slot)[0]
        for d in doors(*room):
            w.append((d + 0xC, struct.pack("<HH", u16(home + 0xC), transition(u16(d + 0xE), u16(home + 0xE)))))
            w.append((d + 0x20, struct.pack("<I", u32(home + 0x20))))
    return w


def visual_writes(placement):
    sys.path.insert(0, os.path.join(ROOT, "shining_soul_2_ap", "shining_soul_2_ap", "data"))
    from boss_visual_hook import MAX_ROOMS, VISUAL_TABLE, VISUAL_WRITES
    rows = [(*s, *r) for s, r in placement.items()]
    assert len(rows) <= MAX_ROOMS
    return VISUAL_WRITES + [(VISUAL_TABLE, b"".join(bytes(r) for r in rows) + b"\0")]


def groups(loc, area):
    g, out = u32(u32(cells(loc, area)[2])), []   # the area's groups lie in a row, 0x38 bytes each, up to an all-zero one
    while any(R[g & 0x1FFFFFF:(g & 0x1FFFFFF) + 0x38]):
        x, y, w, h = (u16(g + 2 * k) for k in range(4))
        out.append((g, x + w // 2, y + h // 2, sum(u16(g + 8 + 8 * k) > 0 for k in range(5)), any(u16(g + 8 + 8 * k) & 0x8000 for k in range(5))))
        g += 0x38
    return out


def lua(placement, visual=True, seed=None):
    """seed: the ROM the test runs on already has the rooms in place (tools/room_seed_expected.py):
    {slot: [(exit x, exit y, next area)]} and {location: (lowest, highest level)} per mode."""
    out = ["return {"]
    for slot, room in placement:
        one = {slot: room}
        w = [] if seed else swap_writes(one) + (visual_writes(one) if visual else [])
        ds = [(0, 0, 0, 0, x, y) for x, y, _n in seed[0][slot]] if seed else [struct.unpack_from("<6H", R, d) for d in doors(*room)]
        nxt = u16(doors(*slot)[0] + 0xC)
        ch = [(i, o[2], o[3], tier(o[4])) for i, o in enumerate(o for o in objects(u32(cells(*room)[1])) if o[0] == 8) if tier(o[4]) in CHESTS]
        out.append(f' {{name="{slot[0]}.{slot[1] + 1}={room[0]}.{room[1] + 1}", loc={slot[0]}, area={slot[1]}, cell=0x{cells(*slot)[1]:X}, next={nxt}, room={{{room[0]},{room[1]}}},')
        if seed:
            out.append("  nexts={" + ",".join(f"[{n}]=true" for n in sorted({n for _x, _y, n in seed[0][slot]})) + "},"
                       + " levels={%d,%d}," % seed[1][slot[0]])
        out.append("  doors={" + ",".join(f"{{{d[0]},{d[1]},{d[4]},{d[5]}}}" for d in ds) + "},")
        out.append("  groups={" + ",".join(f"{{g=0x{g:X},x={x},y={y},n={n},key={str(k).lower()}}}" for g, x, y, n, k in groups(*room)) + "},")
        out.append("  chests={" + ",".join(f'{{i={i},x={x},y={y},tier="{t}"}}' for i, x, y, t in ch) + "},")
        out.append("  stones={" + ",".join(f"{{i={i},x={o[2]},y={o[3]}}}" for i, o in enumerate(o for o in objects(u32(cells(*room)[1])) if o[0] == 8 or o[1] == 0) if o[5] and tier(o[4]) not in CHESTS) + "},")
        out.append("  writes={" + ",".join(f"{{0x{o:X},{{{','.join(map(str, b))}}}}}" for o, b in w) + "}},")
    return "\n".join(out + ["}"])


if __name__ == "__main__":
    pairs = []
    for arg in sys.argv[1:]:
        if "=" in arg:
            s, r = ([int(v) for v in p.split(".")] for p in arg.split("="))
            pairs.append(((s[0], s[1] - 1), (r[0], r[1] - 1)))
    for s, r in pairs:
        print(f"{NAMES[s[0]]} {s[1] + 1} <- {NAMES[r[0]]} {r[1] + 1}: doors", [struct.unpack_from("<8H", R, d) for d in doors(*r)], "groups", len(groups(*r)))
    open(os.path.join(ROOT, "tests", "results", "_room_swap.lua"), "w").write(lua(pairs))
