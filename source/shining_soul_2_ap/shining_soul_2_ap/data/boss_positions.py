"""Fixed positions in the bosses' intros and attacks (docs/boss_randomizer_plan.md
in the research repo). Most are code constants made for the boss's own arena,
so they move when the boss fights somewhere else.

Seven arenas are used by other bosses too. Five are wide (middle x = 240 px),
the Graveyard's and Fairy Spring's are narrow (middle x = 120 px). The wide
ones match each other closely: nothing changes between them.

Entries, all in pixels:
  ("imm", ROM offset, value)        the byte of one movs/adds
  ("mov", ROM offset, register, v)  movs rX, #a / lsls rX, rX, #b   (v * 256)
  ("lit", ROM offset, v * 256)      a u32 in a literal pool
"""
from __future__ import annotations

WIDE, NARROW = 240, 120
ARENA_MIDDLE = {
    "Goblin Fort": WIDE, "Giant's Graveyard": NARROW, "Wizari's Palace": WIDE, "Fairy Spring": NARROW,
    "Driazhek Desert": WIDE, "Koldazhek Cave": WIDE, "Chaos Castle": WIDE,
}

# The Graveyard's arena is a long corridor, made for the Grove Giant's far
# jumps. For anyone else the player starts closer: descriptor + 6, in tiles.
GRAVEYARD_START_Y = (0x549430 + 6, 50, 30)


def positions(home: str, arena: str) -> list[tuple]:
    """What to change when the boss from dungeon `home` fights in `arena`."""
    m, own = ARENA_MIDDLE[arena], ARENA_MIDDLE[home]
    short = arena == "Fairy Spring"     # its arena ends sooner at the bottom
    # Where three intros put the player: further down they'd be stuck in the edge.
    start_y = {"Fairy Spring": 192, "Koldazhek Cave": 224, "Chaos Castle": 224}.get(arena, 240)
    result: list[tuple] = []
    if home == "Giant's Graveyard":     # always: its own arena is the only long one
        ys = (200, 165, 112) if short else (238, 179, 120)
        wide = m == WIDE
        result += [("imm", 0x4B588, m), ("imm", 0x4B58E, start_y // 2),   # player start (y is doubled)
                   ("mov", 0x99FE0, 1, m), ("mov", 0x99FE6, 2, ys[0]),            # where it jumps to
                   ("mov", 0x99FEE, 3, 188 if wide else 68), ("lit", 0x99FFC, ys[1] * 256),
                   ("mov", 0x9A000, 1, 294 if wide else 174), ("lit", 0x9A00C, ys[1] * 256),
                   ("mov", 0x9A010, 3, m), ("mov", 0x9A016, 0, ys[2])]
    if home == "Fairy Spring" and m != own:
        result += [("imm", o, m) for o in (0x4DD32, 0x4DD44, 0x4DD56, 0x4DEFA, 0x4DF6C, 0x4E06E, 0x4E0E0)]
    if home == "Goblin Fort" and arena != home:
        result += [("imm", 0x49E34, m), ("imm", 0x49E3C, start_y)]
    if home == "Wizari's Palace" and arena != home:
        result += [("imm", 0x4C5E8, m), ("imm", 0x4C5F0, start_y)]
    if home == "Wizari's Palace" and m != own:
        result += [("lit", 0x9AC90, 0x776E),                                      # where the portraits hang
                   ("lit", 0x9C414, 60 * 256), ("lit", 0x9C528, 180 * 256)]
        if short:
            result.append(("lit", 0x9C52C, 180 * 256))
    if home == "Koldazhek Cave" and m != own:
        result += [("mov", 0xA2068, 0, m + 2), ("imm", 0x50622, m), ("imm", 0x50856, m)]
    if home == "Chaos Castle" and m != own:
        result.append(("lit", 0xA93F4, 0x7588))
    return result


def member_spots(home: str, arena: str, spots: tuple[tuple[int, int], ...]) -> tuple[tuple[int, int], ...]:
    """Where the boss's spawn group stands in another arena (tiles)."""
    shift = (ARENA_MIDDLE[arena] - ARENA_MIDDLE[home]) // 8
    if home == "Wizari's Palace" and shift:   # her guards stand far apart
        low = 22 if arena == "Fairy Spring" else 27
        return (15, 15), (8, low), (22, low), (15, 10)
    return tuple((x + shift, y) for x, y in spots)
