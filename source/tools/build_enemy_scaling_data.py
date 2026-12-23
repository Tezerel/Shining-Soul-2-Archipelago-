"""Generate the world's enemy scaling data (docs/enemy_randomizer_plan.md):

  data/monster_stats.py  stats and spells of every bestiary monster, from the ROM
  data/scaling_hook.py   the THUMB spawn hook, assembled here

    python tools/build_enemy_scaling_data.py
    python tools/thumb_dis.py 0x0833B780 70 --rom <patched copy>   # to read it back
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from find_spawn_groups import END, ROOT, START, load_names  # noqa: E402

DATA = os.path.join(ROOT, "shining_soul_2_ap", "shining_soul_2_ap", "data")
REC, RSZ, ADV = 0x487E0C, 0x24C, 0xC5
SPELL0 = 0x1F   # attack ids from here up are spells, 7 levels each

HOOK_SITE, CODE, CODE_END = 0x15FAC, 0x33B780, 0x33B8FD
TABLE = 0x1000000                      # appended right after the 16 MB ROM
TABLE_SIZE = (END - START) // 0x38 * 14  # 7 u16 per group (5 members + 2 unused)
ENTRY = 48                             # Normal half + Advanced half
MAX_SPELLS = 6


# ------------------------------------------------------------------ assembler
class Asm:
    """Just the THUMB encodings the hook needs (low registers only)."""
    def __init__(self, base):
        self.base, self.out, self.labels, self.fix, self.pool = base, [], {}, [], []

    def h(self, v):
        self.out.append(v & 0xFFFF)

    def label(self, n):
        self.labels[n] = len(self.out)

    def movs(self, d, i): self.h(0x2000 | d << 8 | i)
    def cmpi(self, d, i): self.h(0x2800 | d << 8 | i)
    def addi(self, d, i): self.h(0x3000 | d << 8 | i)
    def subi(self, d, i): self.h(0x3800 | d << 8 | i)
    def mov(self, d, s):   # low <- low must be "adds d, s, #0": the high-register form is undefined there
        self.h(0x4600 | s << 3 | d if s >= 8 else 0x1C00 | s << 3 | d)

    def add(self, d, a, b): self.h(0x1800 | b << 6 | a << 3 | d)
    def sub(self, d, a, b): self.h(0x1A00 | b << 6 | a << 3 | d)
    def lsl(self, d, s, i): self.h(i << 6 | s << 3 | d)
    def lsr(self, d, s, i): self.h(0x0800 | i << 6 | s << 3 | d)
    def cmp(self, a, b): self.h(0x4280 | b << 3 | a)
    def mul(self, d, s): self.h(0x4340 | s << 3 | d)
    def ldr(self, d, b, o): self.h(0x6800 | (o // 4) << 6 | b << 3 | d)
    def ldrh(self, d, b, o): self.h(0x8800 | (o // 2) << 6 | b << 3 | d)
    def strh(self, d, b, o): self.h(0x8000 | (o // 2) << 6 | b << 3 | d)
    def ldrb(self, d, b, o): self.h(0x7800 | o << 6 | b << 3 | d)
    def ldrhr(self, d, b, o): self.h(0x5A00 | o << 6 | b << 3 | d)
    def strbr(self, d, b, o): self.h(0x5400 | o << 6 | b << 3 | d)

    def b(self, cond, n):
        self.fix.append((len(self.out), cond, n))
        self.h(0)

    def bl(self, target):
        d = target - (self.base + 2 * len(self.out) + 4)
        assert -(1 << 22) <= d < 1 << 22
        self.h(0xF000 | d >> 12 & 0x7FF)
        self.h(0xF800 | d >> 1 & 0x7FF)

    def ldr_const(self, d, v):
        self.pool.append((len(self.out), d, v))
        self.h(0)

    def finish(self):
        for at, cond, n in self.fix:
            d = self.labels[n] - at - 2
            assert -128 <= d < 128
            self.out[at] = 0xD000 | cond << 8 | d & 0xFF
        if len(self.out) % 2:
            self.h(0)
        for at, d, v in self.pool:
            off = len(self.out) * 2 - ((at * 2 + 4) & ~3)
            self.out[at] = 0x4800 | d << 8 | off // 4
            self.out += [v & 0xFFFF, v >> 16]
        return struct.pack(f"<{len(self.out)}H", *self.out)


EQ, NE, CS, CC = 0, 1, 2, 3
STAT_OFFSETS = (0x0, 0x2, 0x4, 0x6, 0xA, 0x10)   # ATK DEX INT VIT DEF LV
BOSS_SITE, BOSS_CODE = 0x15D28, 0x33B8CC   # after build_boss_visual_hook.py's table


def hook():
    """Replaces the memcpy call of the spawn routine (0x08015FAC).
    In: r0 = monster slot + 0x204, r1 = ROM record, r2 = size, r8 = spawn entry."""
    a = Asm(0x08000000 + CODE)
    a.h(0xB5F0)                       # push {r4-r7, lr}
    a.mov(4, 0)                       # r4 = the slot's copy of the record
    a.bl(0x080B9114)                  # the original memcpy
    a.mov(5, 8)                       # r5 = spawn entry
    a.ldr(0, 5, 0x14)                 # its spawn group
    a.ldr_const(1, 0x08000000 + START)
    a.sub(0, 0, 1)
    a.ldr_const(1, END - START)
    a.cmp(0, 1)                       # unsigned: also rejects a group below START
    a.b(CS, "done")
    a.lsr(0, 0, 2)                    # group * 0x38 / 4 = group * 14 = its table row
    a.ldrb(1, 5, 0x10)                # member index (bit 7 = rare version)
    a.lsl(1, 1, 25)
    a.lsr(1, 1, 25)
    a.cmpi(1, 5)
    a.b(CS, "done")
    a.lsl(1, 1, 1)
    a.add(0, 0, 1)
    a.ldr_const(6, 0x08000000 + TABLE)
    a.ldrhr(1, 6, 0)                  # entry number, 0 = leave this monster alone
    a.cmpi(1, 0)
    a.b(EQ, "done")
    a.movs(0, ENTRY)
    a.mul(1, 0)
    a.ldr_const(0, TABLE_SIZE - ENTRY)   # entries count from 1
    a.add(6, 6, 0)
    a.add(6, 6, 1)
    a.bl(0x0800C814)                  # Advanced mode?
    a.cmpi(0, 0)
    a.b(EQ, "normal")
    a.addi(6, ENTRY // 2)
    a.label("normal")
    a.movs(0, 0x174 // 2)
    a.lsl(0, 0, 1)
    a.add(5, 4, 0)                    # the six stats
    for i, off in enumerate(STAT_OFFSETS):
        a.ldrh(0, 6, i * 2)
        a.strh(0, 5, off)
    a.movs(0, 0x1DC // 4)
    a.lsl(0, 0, 2)
    a.add(5, 4, 0)                    # the attack list
    a.addi(6, 12)
    a.movs(7, MAX_SPELLS)
    a.label("spell")
    a.ldrb(0, 6, 0)                   # offset in the attack list
    a.ldrb(1, 6, 1)                   # new attack id, 0 = end
    a.cmpi(1, 0)
    a.b(EQ, "done")
    a.strbr(1, 5, 0)
    a.addi(6, 2)
    a.subi(7, 1)
    a.b(NE, "spell")
    a.label("done")
    a.h(0xBCF0)                       # pop {r4-r7}
    a.h(0xBC01)                       # pop {r0}
    a.h(0x4700)                       # bx r0
    return a.finish()


def boss_hook():
    """Replaces the memcpy call of the boss spawn routine (0x08015D28): hands
    hook() a spawn entry made up on the stack. In: r8 = member, [sp+4] = group."""
    a = Asm(0x08000000 + BOSS_CODE)
    a.h(0xB500)                       # push {lr}
    a.h(0xB086)                       # sub sp, #0x18
    a.h(0x9B08)                       # ldr r3, [sp, #0x20]: the group
    a.h(0x9305)                       # str r3, [sp, #0x14]
    a.h(0x4643)                       # mov r3, r8
    a.h(0x9304)                       # str r3, [sp, #0x10]: the member
    a.h(0x9300)                       # str r3, [sp]
    a.h(0x46E8)                       # mov r8, sp
    a.bl(0x08000000 + CODE)
    a.h(0x9B00)                       # ldr r3, [sp]
    a.h(0x4698)                       # mov r8, r3
    a.h(0xB006)                       # add sp, #0x18
    a.h(0xBC08)                       # pop {r3}
    a.h(0x4718)                       # bx r3
    return a.finish()


def main():
    rom = open(os.path.join(ROOT, "Shining Soul II (USA)", "Shining Soul II (USA).gba"), "rb").read()
    names = load_names()

    def record(i, adv):
        o = REC + (i + ADV * adv) * RSZ
        s = struct.unpack_from("<9H", rom, o + 0x174)
        spells = tuple((4 * k, rom[o + 0x1DC + 4 * k]) for k in range(27) if rom[o + 0x1DC + 4 * k] >= SPELL0)
        assert len(spells) <= MAX_SPELLS
        return (s[0], s[1], s[2], s[3], s[5], s[8]), spells

    with open(os.path.join(DATA, "monster_stats.py"), "w", encoding="utf-8", newline="\n") as f:
        f.write('"""GENERATED by tools/build_enemy_scaling_data.py (research repo). Don\'t edit.\n\n'
                "Stats and spells of every bestiary monster in the USA ROM.\n"
                "monster id -> ((Normal stats, spells), (Advanced stats, spells))\n"
                "stats = ATK, DEX, INT, VIT, DEF, LV. spells = (offset in the attack list, attack id).\n"
                '"""\n\nMONSTER_STATS: dict[int, tuple] = {\n')
        for i in sorted(names):
            f.write(f"    {i:#04x}: ({record(i, 0)}, {record(i, 1)}),  # {names[i]}\n")
        f.write("}\n")

    code = hook()
    assert CODE + len(code) <= CODE_END and not any(rom[CODE:CODE_END])
    a = Asm(0x08000000 + HOOK_SITE)
    a.bl(0x08000000 + CODE)
    call = struct.pack("<2H", *a.out)
    old = Asm(0x08000000 + HOOK_SITE)
    old.bl(0x080B9114)
    assert rom[HOOK_SITE:HOOK_SITE + 4] == struct.pack("<2H", *old.out), "hook site isn't the memcpy call"
    with open(os.path.join(DATA, "scaling_hook.py"), "w", encoding="utf-8", newline="\n") as f:
        f.write('"""GENERATED by tools/build_enemy_scaling_data.py (research repo; commented source there).\n'
                "Don't edit. The spawn hook that overwrites a monster's copied stats and spells.\n\n"
                "Table at TABLE_OFFSET: TABLE_SIZE bytes of u16 entry numbers, 14 bytes per 0x38-byte\n"
                "spawn group (member 0-4, 2 unused; 0 = leave alone). Then ENTRY_SIZE bytes per entry,\n"
                "numbered from 1: a Normal and an Advanced half, each 6 u16 stats (ATK, DEX, INT, VIT,\n"
                f"DEF, LV) and {MAX_SPELLS} x (u8 attack-list offset, u8 new attack id; id 0 = end).\n"
                '"""\n\n'
                f"HOOK_WRITES: list[tuple[int, bytes]] = [\n    ({HOOK_SITE:#x}, bytes.fromhex(\"{call.hex()}\")),\n"
                f"    ({CODE:#x}, bytes.fromhex(\n")
        hx = code.hex()
        f.write("\n".join(f'        "{hx[i:i + 96]}"' for i in range(0, len(hx), 96)) + ")),\n]\n")
        boss_code = boss_hook()
        assert not any(rom[BOSS_CODE:BOSS_CODE + len(boss_code)]) and BOSS_CODE + len(boss_code) <= 0x33B8FC
        new, old = Asm(0x08000000 + BOSS_SITE), Asm(0x08000000 + BOSS_SITE)
        new.bl(0x08000000 + BOSS_CODE)
        old.bl(0x080B9114)
        assert rom[BOSS_SITE:BOSS_SITE + 4] == struct.pack("<2H", *old.out)
        f.write("# The same for bosses and their helpers, which spawn through another routine.\n"
                f"BOSS_HOOK_WRITES: list[tuple[int, bytes]] = [\n    ({BOSS_SITE:#x}, bytes.fromhex(\"{struct.pack('<2H', *new.out).hex()}\")),\n"
                f"    ({BOSS_CODE:#x}, bytes.fromhex(\"{boss_code.hex()}\")),\n]\n")
        f.write(f"GROUPS_START = {START:#x}\nTABLE_OFFSET = {TABLE:#x}\nTABLE_SIZE = {TABLE_SIZE:#x}\n"
                f"ENTRY_SIZE = {ENTRY}\nMAX_SPELLS = {MAX_SPELLS}\n")
    print(f"hook {len(code)} bytes at {CODE:#x} (free to {CODE_END:#x}); table {TABLE_SIZE} bytes")


if __name__ == "__main__":
    main()
