"""Generate data/boss_visual_hook.py: the code patch that makes a moved boss
room LOOK right.

    python tools/build_boss_visual_hook.py

The game's background and music code has rules for single rooms, hard-wired as
"location 5, area 13" (Kraken's background mode), jump tables per location
(animated tiles, layers, music) and so on. A swapped room breaks them both
ways: Kraken's room was black and Deatharte's arena garbled in Goblin Fort.

Fix: keep a second, VISUAL location/area next to the real one in IWRAM, set on
every map load: the HOME of the boss in that room (the same as the real one
everywhere else). Only the background/music code reads it. Everything that
decides progress (completed bit, gold chest, exit, AP client) reads the real
one.

  real    0x0300331C location, 0x03003320 area
  visual  0x03003324 location, 0x03003328 area (no code refers to these; 0 in
          all 42 savestate fixtures)
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_enemy_scaling_data import DATA, EQ, NE, ROOT, Asm  # noqa: E402

CODE, CODE_END = 0x33B810, 0x33B8FD   # right after the enemy-scaling hook
MAX_ROOMS = 24
AL = 14

# "adds rX, #0x8C" (location) / "#0x90" (area) in the background and music
# code: the visual pair is 8 further on.
SITES = (
    0x8E0E, 0x8E32, 0x9196, 0x91B0, 0x91C8, 0x9730, 0x978A, 0x9798, 0x97F2, 0x9806, 0x9872, 0x9926,
    0x99CA, 0x9A2A, 0x9AF0, 0x9B3C, 0x9BE2, 0x9C3E, 0x9C4C, 0x9CA6, 0x9CBA, 0x9CDA, 0x9CEE, 0x9D46,
    0x9DAE, 0x9DDA, 0x9F94, 0xA012, 0xA04A, 0xA080, 0xA158, 0xA16E, 0xA194, 0xA1C8, 0xA1F6, 0xA216,
    0xA23E, 0xA262, 0xA2FA, 0xA32A, 0xA342, 0xA374, 0xA3A6, 0xA3DE, 0xA43C, 0xA476, 0xA50C, 0xA580,
    0xA596, 0xA608, 0xA6CA, 0xA6D4, 0xA6F0,
    # callers that pass the location to the music routine 0x08009EE8
    0x2473A, 0x24752, 0x24EC8, 0x24EE2, 0x5AA38, 0x646CE, 0x64C4C,
    # which background layers come back after a menu
    0x6438E, 0x64400,
)
LITERAL = 0xA818        # 0x0300331C, used once, for the music routine
MAP_LOAD = 0x951C       # in 0x080094CC(location r7, area r4); r5 = 0x03003290
LAYERS_CALL = 0x9648    # adds r1, r7, #0 / bl 0x08008CDC (layer setup per location)


def code():
    a = Asm(0x08000000 + CODE)
    a.h(0xB510)               # push {r4, lr}
    a.strh(7, 0, 0)           # r0 = 0x0300331C: the two stores this replaces
    a.strh(4, 0, 4)
    a.mov(1, 7)               # visual = real, unless the table says otherwise
    a.mov(2, 4)
    a.ldr_const(3, 0)         # patched below: the table
    a.label("loop")
    a.ldrb(4, 3, 0)
    a.cmpi(4, 0)
    a.b(EQ, "done")
    a.cmp(4, 1)
    a.b(NE, "next")
    a.ldrb(4, 3, 1)
    a.cmp(4, 2)
    a.b(NE, "next")
    a.ldrb(1, 3, 2)
    a.ldrb(2, 3, 3)
    a.b(EQ, "done")           # flags still equal
    a.label("next")
    a.addi(3, 4)
    a.movs(4, 1)
    a.b(NE, "loop")
    a.label("done")
    a.strh(1, 0, 8)
    a.strh(2, 0, 12)
    a.movs(0, 0)              # returns: is this Kraken's room (5, 13)?
    a.cmpi(1, 5)
    a.b(NE, "out")
    a.cmpi(2, 13)
    a.b(NE, "out")
    a.movs(0, 1)
    a.label("out")
    a.h(0xBC10)               # pop {r4}
    a.h(0xBC02)               # pop {r1}
    a.h(0x4708)               # bx r1
    a.label("layers")         # 0x08008CDC with the visual location
    a.ldr_const(1, 0x03003324)
    a.ldrh(1, 1, 0)
    a.ldr_const(3, 0x08008CDD)
    a.h(0x4718)               # bx r3
    layers = 0x08000000 + CODE + 2 * a.labels["layers"]
    blob = bytearray(a.finish())
    table = CODE + len(blob)
    struct.pack_into("<I", blob, len(blob) - 12, 0x08000000 + table)
    assert table + 4 * MAX_ROOMS + 4 <= CODE_END
    return bytes(blob), layers, table


def main():
    rom = open(os.path.join(ROOT, "Shining Soul II (USA)", "Shining Soul II (USA).gba"), "rb").read()
    blob, layers, table = code()
    assert not any(rom[CODE:CODE_END])
    writes = []
    for site in SITES:
        v = struct.unpack_from("<H", rom, site)[0]
        assert v >> 11 == 6 and v & 0xFF in (0x8C, 0x90), hex(site)
        writes.append((site, struct.pack("<H", v + 8)))
    assert rom[LITERAL:LITERAL + 4] == struct.pack("<I", 0x0300331C)
    writes.append((LITERAL, struct.pack("<I", 0x03003324)))

    assert rom[MAP_LOAD:MAP_LOAD + 12] == struct.pack("<6H", 0x8007, 0x3004, 0x8004, 0x2F05, 0xD000, 0xE081)
    a = Asm(0x08000000 + MAP_LOAD)
    a.bl(0x08000000 + CODE)
    a.cmpi(0, 0)
    a.h(0x1C00)               # (nothing: adds r0, r0, #0 keeps the zero flag)
    a.h(0xD100)               # bne 0x08009528: Kraken's setup; else on to "b 0x0800962C"
    writes.append((MAP_LOAD, struct.pack("<5H", *a.out)))
    assert rom[0x9530:0x9532] == b"\x0d\x2c" and rom[0x9533] == 0xD1
    writes.append((0x9530, struct.pack("<2H", 0x1C00, 0x1C00)))   # the area part is decided already

    assert rom[LAYERS_CALL:LAYERS_CALL + 2] == struct.pack("<H", 0x1C39)
    a = Asm(0x08000000 + LAYERS_CALL + 2)
    a.bl(layers)
    writes.append((LAYERS_CALL + 2, struct.pack("<2H", *a.out)))
    writes.append((CODE, blob))

    out = ['"""GENERATED by tools/build_boss_visual_hook.py (research repo; explained there).',
           "Don't edit. Makes the background and music code treat a moved boss room as the",
           "room it is at home. VISUAL_TABLE: up to 24 x (location, area, home location, home",
           'area), one byte each, then a 0."""', "",
           "VISUAL_WRITES: list[tuple[int, bytes]] = ["]
    out += [f'    (0x{o:X}, bytes.fromhex("{b.hex()}")),' for o, b in sorted(writes)]
    out += ["]", f"VISUAL_TABLE = 0x{table:X}", f"MAX_ROOMS = {MAX_ROOMS}", ""]
    with open(os.path.join(DATA, "boss_visual_hook.py"), "w", newline="\n") as f:
        f.write("\n".join(out))
    print(len(writes), "writes; code", hex(CODE), "-", hex(table), "table end", hex(table + 4 * MAX_ROOMS + 4))


if __name__ == "__main__":
    main()
