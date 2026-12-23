"""
ROM fixes for monster shadows: the layer in rooms like Grandma Colita's Well,
and the flicker.

A big monster's shadow is a sprite of its own, one layer behind the monster
(layer + 1). In some rooms monsters are on layer 3, the last one, so the shadow
asks for layer 4. The game keeps only two bits of that, which gives layer 0: the
shadow was drawn on top of the monster and everything else. The original game
has no such monster in such a room, but the shuffles can put one there.

- LAYER_LIMIT, in the sprite writer: the layer is at most 3.
- DRAW_LIST, a new version of the loop over the sprite list: first everything
  but the layer-4 shadows, then those, so they end up behind all monsters.
  Other rooms have no layer 4 and are drawn in the same order as before.
- STEADY: three bosses (both Chaos Dragons and Dark Angel) draw their shadow only
  every other frame, to look see-through on the handheld's slow screen. In an
  emulator that just flickers (user), so the check goes: solid shadows, like
  those of all other monsters.
"""
import struct

DRAW_LIST_AT = 0x33B680     # unused space in the ROM
WRITE_SPRITE = 0x7648
SPRITE_LIST = 0x030029E0
STEADY = (0xB2EC2, 0xB3CE0, 0xA75F8)   # "beq skip" after testing the frame counter's bit 0

_code = struct.pack(
    "<16H",
    0xB530,             # push {r4, r5, lr}
    0x2500,             # movs r5, #0            0: all but layer 4, 1: only layer 4
    0x480C,             # pass: ldr r0, =SPRITE_LIST
    0x6804,             # ldr r4, [r0]
    0xE00E,             # b test
    0x1C20,             # loop: adds r0, r4, #0
    0x3022,             # adds r0, #0x22
    0x7801,             # ldrb r1, [r0]          the sprite's layer: bits 0-2
    0x2007,             # movs r0, #7
    0x4001,             # ands r1, r0
    0x2200,             # movs r2, #0
    0x2904,             # cmp r1, #4
    0xD100,             # bne same
    0x2201,             # movs r2, #1
    0x42AA,             # same: cmp r2, r5
    0xD102,             # bne next
)
_code += struct.pack("<H", 0x1C20)                           # adds r0, r4, #0
_distance = WRITE_SPRITE - (DRAW_LIST_AT + len(_code) + 4)   # bl WRITE_SPRITE
_code += struct.pack("<HH", 0xF000 | _distance >> 12 & 0x7FF, 0xF800 | _distance >> 1 & 0x7FF)
_code += struct.pack(
    "<9H",
    0x6864,             # next: ldr r4, [r4, #4]
    0x2C00,             # test: cmp r4, #0
    0xD1EE,             # bne loop
    0x3501,             # adds r5, #1
    0x2D02,             # cmp r5, #2
    0xD1E8,             # bne pass
    0xBC30,             # pop {r4, r5}
    0xBC01,             # pop {r0}
    0x4700,             # bx r0
)
assert len(_code) == 0x38   # where the ldr looks for the list's address
_code += struct.pack("<I", SPRITE_LIST)

SHADOW_FIX_WRITES: list[tuple[int, bytes]] = [
    # lsrs r0, r0, #27 / cmp r0, #12 / bls +0 / movs r0, #12     was: the layer & 3, times 4
    (0x7780, struct.pack("<4H", 0x0EC0, 0x280C, 0xD900, 0x200C)),
    # ldr r0, =DRAW_LIST / bx r0
    (0x8BB8, struct.pack("<HHI", 0x4800, 0x4700, 0x08000001 + DRAW_LIST_AT)),
    (DRAW_LIST_AT, _code),
    *((at, struct.pack("<H", 0x46C0)) for at in STEADY),   # nop
]
