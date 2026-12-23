"""List every breakable object of every room, straight from the clean USA ROM,
and compare the chests with data/dungeons.py.

A room descriptor (table per location, see LOC_TABLES) is a chain of 0x124-byte
blocks ending in a 0 halfword. Block kind 8 = fixed objects, kind 9 = objects
that depend on the visit/mode. Both hold u16 count, then 36-byte groups of four
(x, y, type, flag) entries. Loader: 0x08027A68. Type record = 0x084ED71C + type*0x194.
"""
import importlib.util, os, struct, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = open(os.path.join(ROOT, "Shining Soul II (USA)", "Shining Soul II (USA).gba"), "rb").read()
u16 = lambda o: struct.unpack_from("<H", R, o & 0x1FFFFFF)[0]
u32 = lambda o: struct.unpack_from("<I", R, o & 0x1FFFFFF)[0]
TYPE_BASE, TYPE_SIZE = 0x4ED71C, 0x194
NAMES = {1: "Goblin Fort", 2: "Giant's Graveyard", 3: "Wizari's Palace", 4: "Fairy Spring", 5: "Robert's Pirate Ship",
         6: "Driazhek Desert", 7: "Koldazhek Cave", 8: "Demons' Tower", 9: "Hottazhek Volcano", 10: "Chaos Castle",
         15: "Beast Mountain", 16: "Beast Mountain (2)", 17: "Underground Labyrinth", 18: "Grandma Colita's Well",
         19: "Mushroom Forest", 20: "Ancient Ruins of Heroes", 21: "Ipa's Palace Shop", 22: "Unknown Derelict", 23: "Forgotten Dungeon"}
PURPLE = {61, 62, 63, 64}


def tier(t):
    w = [u16(TYPE_BASE + t * TYPE_SIZE + 2 * k) for k in range(5)]
    if t in PURPLE: return "purple"
    if t == 36: return "key"
    if 30 <= t < 61: return {0x1B2: "bronze", 0x3F8: "silver", 0xB3: "gold"}[w[4] if w[3] == 0xEF else w[3]]


def table(loc):
    if loc < 23: return u32(0x22D68 + 28 * loc) & 0x1FFFFFF
    want = [o for o in range(0x56C1BC, 0x56E000, 4) if all(u32(o + 4 * a) >> 20 == 0x085 for a in range(5)) and u32(u32(o + 16) + 0x24) == 0x0802799D]
    return want[0]


def objects(desc):
    """[(block kind, group, x, y, type, flag)]"""
    out, a = [], desc
    while u16(a):
        if u16(a) in (8, 9):
            for k in range(u16(a + 2)):
                for j in range(4):
                    e = struct.unpack_from("<4H", R, (a + 4 + 36 * k + 8 * j) & 0x1FFFFFF)
                    if e[2]: out.append((u16(a), k) + e)
        a += 0x124
    return out


def rooms():
    tables = {loc: table(loc) for loc in NAMES}
    for loc, name in NAMES.items():
        for a in range(25):
            d = u32(tables[loc] + 4 * a)
            if not 0x08540000 <= d < 0x08580000 or (a and tables[loc] + 4 * a in tables.values()) or u16(d + 4) > 400: break
            if a and d & 0x1FFFFFF >= tables[loc]: break
            yield loc, name, a, d


if __name__ == "__main__":
    spec = importlib.util.spec_from_file_location("dungeons", os.path.join(ROOT, "shining_soul_2_ap", "shining_soul_2_ap", "data", "dungeons.py"))
    m = importlib.util.module_from_spec(spec); sys.modules["dungeons"] = m; spec.loader.exec_module(m)
    ours = {d.name: d for d in m.DUNGEONS}
    for loc, name, a, d in rooms():
        obj = objects(d)
        if "-v" in sys.argv:
            print(f"{loc:2} {name} {a + 1}: " + " ".join(f"{'' if k == 8 else 'v%d:' % g}{tier(t) or t}@{x},{y}" + (f"!{f}" if f else "") for k, g, x, y, t, f in obj))
        dungeon = ours.get(name.replace(" (2)", ""))
        if not dungeon: print("no such dungeon", name); continue
        c = dungeon.chests_by_area.get(a + 1)
        for tr in ("bronze", "silver", "gold", "purple"):
            n, mine = sum(tier(o[4]) == tr for o in obj if o[0] == 8), getattr(c, tr, 0) if c else 0
            extra = [f"{o[2]},{o[3]} flag {o[5]} group {o[1]}" for o in obj if o[0] == 9 and tier(o[4]) == tr]
            if n != mine or extra: print(f"DIFF {name} area {a + 1}: {tr} ROM {n}, ours {mine}", "varying: " + "; ".join(extra) if extra else "")
