"""
ROM fixes for the two class skills that are broken in the original game.

Both fixes are from RandomNelly's Shining Soul II mod builder
(https://randomnelly.github.io/Shining-Soul-2-Mods/Builder/SS2_USA_English_Builder.html):
"Warrior Counter Fix" and "Brawler Evade Works (Flat Dodge)", from
https://github.com/RandomNelly/Shining-Soul-2-Mods, licensed under the GNU GPL
version 3, like this project (see LICENSE). Keep these credits.

Credits: RandomNelly (both fixes); 聆听红蓝 (the original Counter fix, for the
Chinese version of the game).
Changed here (2026-12-22): Evade gives 5% per level (the builder offers 2-7%, 4% by
default), and both are written into the seed's patch by the Archipelago world.

- Warrior Counter: a damage bonus for hitting a monster that is in state 2.
  The game sets the monster's state to 10 (being hit) just BEFORE the damage
  routine looks for state 2, so the bonus could never apply. The fix does
  those two steps in the other order.
- Brawler Evade: no code reads the skill. The fix adds a dodge roll after a
  monster's MELEE hit has passed the normal hit roll (spells and projectiles
  don't go through that routine). Chance = EVADE_PERCENT_PER_LEVEL x level.

Each fix checks the class itself, so they do nothing for other classes.
(The builder's Dragonute Magic Res fix is left out: Magic Res already works.)
"""

EVADE_PERCENT_PER_LEVEL = 5

EVADE_HOOK = (0x20924, bytes.fromhex("1af3ecfe"))   # bl 0x0833B700, was: bl random

_EVADE_CODE = bytearray.fromhex(
    "10b5e88a052817d10e480068818a052912d148300488002c0ed007204443c5f4"
    "d3f80004000c64217df594fca04203d210bc01bc0448004710bc01bc86460348"
    "00470000003600036d0b0208c9080008")
assert _EVADE_CODE[0x1A:0x1C] == b"\x07\x20"   # movs r0, #7: percent per level
_EVADE_CODE[0x1A] = EVADE_PERCENT_PER_LEVEL

SKILL_FIX_WRITES: list[tuple[int, bytes]] = [
    (0x1F114, bytes.fromhex("4046291c4a460023fff7c8f80a23ab81")),   # Counter
    EVADE_HOOK,
    (0x33B700, bytes(_EVADE_CODE)),
]
