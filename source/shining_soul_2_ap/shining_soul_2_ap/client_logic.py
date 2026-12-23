"""
Pure decision logic for the Shining Soul 2 BizHawk client.

No Archipelago imports: everything here works on a memory snapshot (Mem)
plus the names of items received, and returns (a) the writes to make and
(b) the location names that are now checked. client.py does the BizHawk
reads/writes and server messages around it. Being pure means it can be
tested offline against RAM dumps (research repo: tools/test_client_logic.py).

Every address/recipe here was confirmed in-game with the research repo's
BizHawk test harness; see the research notes for the evidence behind each one.

Design: almost every item type is IDEMPOTENT -- recomputed from the full
received-items list on every poll (area unlock mask, skill levels, allowed
level). That survives reconnects, save reloads and client restarts without
any "how many items were delivered" counter. Only FILLER (consumables, gold,
ores) is give-once; client.py tracks how many fillers were delivered in AP
data storage.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .data.dungeons import DUNGEONS
from .data.exp_chart import EXP_CHART
from .data.game_items import GAME_ITEMS
from .data.side_boss_rooms import SIDE_ROOMS
from .data.spheres import ADV_PREFIX
from .locations import (boss_location_names, boss_gold_chest_location_names, clear_location_name,
                        colosseum_location_name)

SIDE_BY_BOSS = {room.boss: room for room in SIDE_ROOMS}

# --- addresses (EWRAM, System Bus) ---------------------------------------
ADDR_NEW_GAME_CLASS = 0x02003861  # class picked at New Game; the character is built from it
ADDR_CHAR = 0x02003C20            # read 0x50 bytes: class .. skill slots
ADDR_CLASS_ID = 0x02003C24
ADDR_VIT = 0x02003C32
ADDR_STAT_POINTS = 0x02003C36
ADDR_EXP = 0x02003C38             # u32
ADDR_LEVEL = 0x02003C3C           # u16, zero-indexed (stored 0 = "LEVEL 1")
ADDR_SKILL_POINTS = 0x02003C4C
ADDR_SKILL_LEVELS = 0x02003C50    # 8 x u32 levels, ONE array shared by all classes
CHAR_SIZE = 0x50

ADDR_INVENTORY = 0x02003D6C       # 25 slots x 0x10
INV_SLOTS, INV_STRIDE = 25, 0x10
INV_SIZE = INV_SLOTS * INV_STRIDE
CAT_GOLD = 0x0A

# The progress block (location, dungeon/quest flags, object tables) is on a heap:
# the game keeps its address here. It's 0 before a save exists. Most saves have it at
# PROGRESS_BLOCK, but one New Game had it at 0x0202E1EC from the tutorial on, and it
# stays put until that session ends (tests/tutorial_to_klantol.lua). All addresses
# below are for that usual place; block_shift / read_blocks / real_address convert.
ADDR_PROGRESS_PTR = 0x03005E44
PROGRESS_BLOCK = 0x0202D55C
ADDR_PROGRESS = 0x0202D550        # read 0x130 bytes: location .. unlock fields .. both modes' Colosseum results
PROGRESS_SIZE = 0x130
ADDR_CURRENT_LOCATION = 0x0202D55C  # 0 = Klantol/map, else area-unlock bit + 1
ADDR_CURRENT_AREA = 0x0202D55E      # 0-based area within the location
ADDR_COMPLETED = 0x0202D5D0         # 24 bits, Normal mode, same bit layout as unlock
ADDR_UNLOCKED = 0x0202D5D4          # 24 bits, Normal mode area-unlocked (+ fog)

# Royal Colosseum, Normal mode (win code: ROM 0x0808B78A, tests/colosseum_win.lua)
ADDR_OPEN_RANKS = 0x0202D5E0        # u32, bit n = rank n+1 can be picked (bit 10: rank 10 was won)
ADDR_RANK_TIMES = 0x0202D604        # 10 x u32: best time per rank in frames, set on the first win
NO_RANK_TIME = 0x57E3F              # "99:59:99" = never won
ADDR_RANK_ANNOUNCED = 0x0202D710    # u8: ranks open when the attendant last mentioned one
COLOSSEUM_ITEM = "Colosseum Rank Unlock"
COLOSSEUM_RANKS = 10

ADDR_OBJECT_STATE = 0x0202D788    # 1 byte per destructible object in the current area
OBJECT_SLOTS = 64
OBJECT_OPENED = 0x0B
ADDR_OBJECT_RECORDS = 0x0202DAF0  # record k = base + 0x24*k; type ptr at +0x18
OBJECT_RECORD_SIZE = 0x24
OBJECT_RECORDS_SIZE = OBJECT_SLOTS * OBJECT_RECORD_SIZE
OBJECT_TYPE_PTR_OFFSET = 0x18
ADDR_FIELD_ITEMS = 0x0202CC70    # 16 dropped-item records x 0x20; moves with the progress block
ADDR_FIELD_PTR = 0x03005EA8      # the game's own pointer to that table
FIELD_STRIDE = 0x20
FIELD_RECORDS = 16
ADDR_PLAYER_X = 0x03003E98        # IWRAM u32, field-item units; a real drop lands
ADDR_PLAYER_Y = 0x03003E9C        # at (X - 0x400, Y - 0x400). (EWRAM 0x0202FBA4/A8 only
                                  # sometimes holds it: that struct moves.)
ADDR_HP = 0x03003ED0              # u16 current HP, the one the game uses (the EWRAM copy only follows it)
ADDR_SP = 0x03003ECE              # u16 current SP x 10
ADDR_STATUS = 0x03003F3E          # u8: 9 stunned, 0xA ice (slow), 0xC dark, 0xD poisoned
ADDR_EVENT_COUNT = 0x03006488     # u32, the game's queue of things that happen to players, handled every frame
ADDR_EVENT_PTR = 0x03006450       # -> its records, EVENT_SIZE bytes each
EVENT_SIZE, EVENT_STATUS = 0x88, 0x8B
ADDR_SCREEN = 0x030013BC          # u16, the game's copy of DISPCNT: which picture layers are shown
ADDR_FOG_TILES = 0x0600F000       # video memory: tile map of the layer that holds the world map's fog
FOG_TILES_SIZE = 0x800
ADDR_CURRENT_MAP = 0x03002834     # dungeon: area index; town maps 0x20/0x24/0x2B/0x2D; world map 0xE0
MAP_WORLD = 0xE0
MAP_BUSY = 0xC0                   # bits added to the map number while a scene plays or someone talks
DROP_OFFSET = 0x400
ADDR_QUEST_FLAGS = 0x0202D700     # NPC quest bitflags (mixed with other NPC state)
QUEST_FLAGS_SIZE = 0x40

# Advanced mode: bit 9 of this word (getter 0x0800C814). It has a copy of every
# progress field below, ADV_OFFSET bytes further on (research repo tests/adv_*.lua);
# location, room state, object tables, character and bag are shared.
ADDR_MODE = 0x03003598
MODE_ADVANCED = 1 << 9

# Every block client.py must read each poll: (address, size).
READ_BLOCKS = [
    (ADDR_NEW_GAME_CLASS, 1),
    (ADDR_CHAR, CHAR_SIZE),
    (ADDR_INVENTORY, INV_SIZE),
    (ADDR_PROGRESS, PROGRESS_SIZE),
    (ADDR_OBJECT_STATE, OBJECT_SLOTS),
    (ADDR_OBJECT_RECORDS, OBJECT_RECORDS_SIZE),
    (ADDR_QUEST_FLAGS, QUEST_FLAGS_SIZE),
    (ADDR_FIELD_ITEMS, FIELD_STRIDE * FIELD_RECORDS),
    (ADDR_PLAYER_X, 8),
    (ADDR_CURRENT_MAP, 1),
    (ADDR_SCREEN, 2),
    (ADDR_FOG_TILES, 4),
    (ADDR_HP, 2),
    (ADDR_SP, 2),
    (ADDR_STATUS, 1),
    (ADDR_EVENT_COUNT, 4),
    (ADDR_EVENT_PTR, 4),
    (ADDR_PROGRESS_PTR, 4),
    (ADDR_FIELD_PTR, 4),
    (ADDR_MODE, 4),
]
# The blocks that move with the progress block.
MOVING_BLOCKS = {ADDR_PROGRESS, ADDR_OBJECT_STATE, ADDR_OBJECT_RECORDS, ADDR_QUEST_FLAGS, ADDR_FIELD_ITEMS}


def block_shift(pointer: int) -> int | None:
    """How far the progress block is from its usual address. None = there is no block yet."""
    if pointer % 4 or not 0x02000000 < pointer < 0x02040000 - 0x1000:
        return None
    return pointer - PROGRESS_BLOCK


def read_blocks(shift: int) -> list[tuple[int, int]]:
    """READ_BLOCKS at their real addresses, in the same order."""
    return [(addr + shift if addr in MOVING_BLOCKS else addr, size) for addr, size in READ_BLOCKS]


def real_address(addr: int, shift: int) -> int:
    """Where to write something the rest of this file calls `addr`."""
    moving = any(base <= addr < base + size for base, size in READ_BLOCKS if base in MOVING_BLOCKS)
    return addr + shift if moving else addr

# --- game data --------------------------------------------------------------
AREA_UNLOCK_BITS: dict[str, tuple[int, ...]] = {
    "Goblin Fort": (0,), "Giant's Graveyard": (1,), "Wizari's Palace": (2,),
    "Fairy Spring": (3,), "Robert's Pirate Ship": (4,), "Driazhek Desert": (5,),
    "Koldazhek Cave": (6,), "Demons' Tower": (7,), "Hottazhek Volcano": (8,),
    "Chaos Castle": (9,), "Royal Colosseum": (10,), "Temple of Light": (13,),
    "Beast Mountain": (14, 15), "Grandma Colita's Well": (17,),
    "Mushroom Forest": (18,), "Ancient Ruins of Heroes": (19,), "Ipa's Palace Shop": (20,), "Unknown Derelict": (21,),
}
# These two open only while a map item is in the bag: on the world map the game
# sets or clears their bits itself, every frame (0x0800BAFC). So the client
# gives the item instead of the bit. {dungeon: (bit, item)}, item category 1.
MAP_ITEM_DUNGEONS: dict[str, tuple[int, str]] = {
    "Underground Labyrinth": (16, "Labyrinth Map"), "Forgotten Dungeon": (22, "Dungeon Map"),
}
BEAST_PLAIN, BEAST_SNOWY = 1 << 14, 1 << 15
BEAST_BITS = BEAST_PLAIN | BEAST_SNOWY
CHAOS_COMPLETED_BIT = 12   # not an area on the map: no unlock item, no icon
CHAOS_LOCATION_NAME = "The Last Battle / Chaos' Domain - Defeat Chaos"
KNOWN_UNLOCK_MASK = 0
for _bits in AREA_UNLOCK_BITS.values():
    for _b in _bits:
        KNOWN_UNLOCK_MASK |= 1 << _b
# Location byte (bit + 1) -> dungeon name.
DUNGEON_BITS: dict[str, tuple[int, ...]] = {
    **AREA_UNLOCK_BITS, **{name: (bit,) for name, (bit, _item) in MAP_ITEM_DUNGEONS.items()}}
DUNGEON_BY_LOCATION: dict[int, str] = {b + 1: name for name, bits in DUNGEON_BITS.items() for b in bits}
# Always open (rules.set_dungeon_unlock_rules): Goblin Fort is Sphere 1's bootstrap.
ALWAYS_UNLOCKED = ("Goblin Fort",)

# ROM chest templates, 0x194 apart: one bronze/silver/gold set per graphics
# theme (template u16 +4 = 0xF0..0xF8, +6 = 0x1B2/0x3F8/0xB3). F1 has an extra
# template after it (0x084F0FEC), so its neighbours aren't evenly spaced. Seen
# in play: F0 Goblin Fort + the Well, F1 Graveyard. The last set (0x084F32A4,
# tier word at +8) is Chaos Castle's: its gold chest was seen after Deatharte
# (2026-12-15). Type ID = (pointer - 0x084ED71C) / 0x194: the ROM's room lists
# hold these IDs (tools/list_room_objects.py in the research repo).
CHEST_THEME_BASES = (0x084F0674, 0x084F0B30, 0x084F1180, 0x084F163C, 0x084F1AF8,
                     0x084F1FB4, 0x084F2470, 0x084F292C, 0x084F2DE8,
                     0x084F32A4)
CHEST_TYPE_BY_PTR = {base + i * 0x194: tier for base in CHEST_THEME_BASES
                     for i, tier in enumerate(("Bronze", "Silver", "Gold"))}
# The one-of-a-kind chests: types 62 (Ipa's Palace), 63 (Demons' Tower), 64
# (Wizari's Palace); 61 isn't in any dungeon room.
CHEST_TYPE_BY_PTR.update({0x084F3760 + i * 0x194: "Purple" for i in range(4)})

# Location names count areas like the walkthrough, which gives two rooms that
# stand side by side (you only pass through one of them) a single number. The
# game numbers every room. These are the second rooms of such pairs, in the
# game's 1-based numbers, read from the rooms' exits in ROM.
SIDE_BY_SIDE_ROOMS: dict[str, tuple[int, ...]] = {
    "Wizari's Palace": (8,), "Fairy Spring": (5, 10), "Driazhek Desert": (5,), "Chaos Castle": (7,),
}
# Chests of the same tier in the first room of a pair (Wizari's Palace only; in
# Fairy Spring 4/5 each room has the one chest that a visit can offer).
PAIR_CHEST_OFFSET: dict[tuple[str, int], dict[str, int]] = {("Wizari's Palace", 8): {"Bronze": 1}}
# Rooms whose gold chest is neither a location nor the boss's (multiplayer or Flail puzzles).
EXCLUDED_GOLD_ROOMS = {("Giant's Graveyard", 7), ("Driazhek Desert", 9), ("Unknown Derelict", 4)}
# Chests that aren't in the same place every visit, so they aren't locations.
EXCLUDED_CHEST_ROOMS = {("Driazhek Desert", 13)}
# In the ROM but not on the walkthrough, and not a location (yet).
EXCLUDED_CHESTS = {("Koldazhek Cave", 9)}

# Bit 3 of this byte = the current room's exit is open. In a boss room it's 0
# until the fight is won (tests/midboss_signal.lua: all nine rooms below and
# Beast Mountain's, with the door shut until then).
ADDR_ROOM_STATE = 0x0202D560
ROOM_EXIT_OPEN = 1 << 3
# (location, 0-based area) of every boss room in the middle of a dungeon -> the
# check. The check belongs to the room: with the boss shuffle another boss waits there.
MID_BOSS_ROOMS: dict[tuple[int, int], str] = {
    (5, 12): "Robert's Pirate Ship - Defeat Robert",
    (6, 5): "Driazhek Desert - Defeat Desert Worm",
    (7, 4): "Koldazhek Cave - Defeat Yeti King",
    (8, 13): "Demons' Tower - Defeat Clone",
    (9, 4): "Hottazhek Volcano - Defeat Gillespie (1)",
    (9, 12): "Hottazhek Volcano - Defeat Gillespie (2)",
    (10, 14): "Chaos Castle - Defeat Gillespie (3)",
    # Room 19: with the boss shuffle on, room 17 always leads there (the egg
    # room is skipped). Not a location without it.
    (10, 18): "Chaos Castle - Defeat Chaos Dragon",
}
# dungeon -> 0-based area of its last boss's room. The same signal, so his check
# counts right after the fight (tests/finalboss_signal.lua: every room here).
# The dungeon's completed bit only follows on the way back to Klantol.
FINAL_BOSS_ROOMS: dict[str, int] = {
    "Goblin Fort": 7, "Giant's Graveyard": 9, "Wizari's Palace": 14, "Fairy Spring": 12,
    "Robert's Pirate Ship": 13, "Driazhek Desert": 16, "Koldazhek Cave": 12, "Demons' Tower": 18,
    "Hottazhek Volcano": 16, "Chaos Castle": 20, "Beast Mountain": 3, "Grandma Colita's Well": 5,
    "Mushroom Forest": 4, "Unknown Derelict": 5, "Forgotten Dungeon": 4,
    "Ancient Ruins of Heroes": 9, "Underground Labyrinth": 6,
}
ROBERT_AGAIN = "Robert's Pirate Ship - Defeat Robert Again"
ROBERT_HOME = (5, 12)
IPA_SHOP_ROOM = (21, 4)   # the last room, where Ipa sells: nothing to beat, no completed bit

SKILL_OFFSETS_BY_CLASS: dict[str, list[str]] = {
    "Warrior":     ["Sword", "Axe", "Spear", "Shield", "Armor Up", "Efficacy", "Counter", "Tactics"],
    "Sorceress":   ["Rod", "Blaze", "Freeze", "Spark", "Blast", "Inferno", "Magic Shield", "Meditate"],
    "Archer":      ["Bow", "Spear", "Range", "Enchant", "Anti-flying", "Summon", "Critical", "Healing"],
    "Dragonute":   ["Axe", "Flail", "Shield", "Armor Up", "Break Armor", "Breath", "Weaken", "Magic Res"],
    "Priestess":   ["Rod", "Flail", "Heal", "Protect", "Resist", "Bless", "Shining Aura", "Meditate"],
    "Brawler":     ["Claws", "Knife", "Evade", "Critical", "Counter", "Guts", "Stun", "Healing"],
    "Dark Wizard": ["Rod", "Demon Breath", "Venom", "Darkness", "Morph", "Dagger Dance", "Drain", "Meditate"],
    "Ninja":       ["Sword", "Knife", "Critical", "Debris", "Shadow", "Speed", "Replace", "Backstab"],
}
# Quest name (data/dungeons.py SIDE_QUESTS) -> (address, bit) set when the
# quest is turned in. Each confirmed by a before/after savestate diff.
QUEST_FLAGS: dict[str, tuple[int, int]] = {
    # Set when Wanby drops the ring. Returning it clears the bit, gives nothing
    # and is not recorded anywhere, so the drop is the check (user, 2026-11-08).
    "Wanby's Toy Ring": (0x0202D714, 1),
    "Missing Red Shoe": (0x0202D714, 5),  # only byte that changes on turn-in
    "Clear Grandma Colita's Well": (0x0202D716, 1),  # Soul reward after clearing the well
    # Set when revived Boken has left the screen. His tavern talk gives
    # nothing and changes no flag (only a joke about his soul).
    "Rescue Boken": (0x0202D715, 2),
    # Set by the prison scene (ROM 0x0804C084), after the Prison Key opened the cell.
    "Rescue Princess Camille": (0x0202D714, 6),
    # Set after the Yeti King's fight, where she's frozen.
    "Free Princess Camille from the Ice": (0x0202D714, 7),
    # The rest come from the NPC code itself (tools/find_story_flags.py) and were
    # each turned in once in BizHawk (tests/quest_turnins.lua).
    "Rescue Grandson": (0x0202D713, 2),   # captive freed on the Pirate Ship; needs Grandma to have read the letter
    "Missing Umbrella": (0x0202D713, 4),
    "Rescue Grandpa": (0x0202D713, 6),    # the mushroom reward back home (bit 5 = fed in the forest)
    "Ipa's Shop Quest": (0x0202D713, 7),
    "Snow for the Girl": (0x0202D714, 0),
    "Klantol Times Quest - Bone Shield": (0x0202D717, 2),
    "Klantol Times Quest - China Dress": (0x0202D717, 3),
    "Klantol Times Quest - Leather Hood": (0x0202D717, 4),
    "Klantol Times Quest - Goblin Axe": (0x0202D717, 5),
    "Collect All Monster Cards": (0x0202D717, 6),
}
# Quests the game counts instead of flagging: (byte, value that completes it).
QUEST_COUNTERS: dict[str, tuple[int, int]] = {
    "Flowers for the Sick Girl": (0x0202D70D, 10),   # flowers given; 10 = reward
    "Zavi's Card Quest - Goblin Cards": (0x0202D70C, 1),   # trades done, always in this order
    "Zavi's Card Quest - Gizmo Cards": (0x0202D70C, 2),
    "Zavi's Card Quest - Viking Cards": (0x0202D70C, 3),
    "Zavi's Card Quest - Yeti Cards": (0x0202D70C, 4),
    "Zavi's Card Quest - Cerberus Cards": (0x0202D70C, 5),
}

# Where Advanced mode keeps each progress field: this far after Normal's.
ADV_OFFSET = {ADDR_COMPLETED: 8, ADDR_UNLOCKED: 8, ADDR_OPEN_RANKS: 4, ADDR_RANK_TIMES: 0x50,
              ADDR_RANK_ANNOUNCED: 0xC, "story": 0xC}   # "story": quest flags and counters
ADV_UNLOCK_PREFIX = "Advanced Location Unlock: "
ADV_COLOSSEUM_ITEM = "Advanced Colosseum Rank Unlock"
ADVANCED_GOAL = "advanced_chaos"

MAX_SKILL_LEVEL = 7

LEVEL_UP_VALUES = {"Level Up (+1)": 1, "Level Up (+2)": 2, "Level Up (+3)": 3}
UNLOCK_PREFIX = "Location Unlock: "
MAX_LEVEL = 200


# --- memory snapshot ----------------------------------------------------------
class Mem:
    """Read-only view over the blocks in READ_BLOCKS."""

    def __init__(self, blocks: dict[int, bytes]):
        self.blocks = blocks

    def _find(self, addr: int, size: int) -> tuple[bytes, int]:
        for base, data in self.blocks.items():
            if base <= addr and addr + size <= base + len(data):
                return data, addr - base
        raise KeyError(f"0x{addr:08X} not in any read block")

    def raw(self, addr: int, size: int) -> bytes:
        data, off = self._find(addr, size)
        return bytes(data[off:off + size])

    def u8(self, addr: int) -> int:
        data, off = self._find(addr, 1)
        return data[off]

    def u16(self, addr: int) -> int:
        data, off = self._find(addr, 2)
        return int.from_bytes(data[off:off + 2], "little")

    def u32(self, addr: int) -> int:
        data, off = self._find(addr, 4)
        return int.from_bytes(data[off:off + 4], "little")

    def u24(self, addr: int) -> int:
        data, off = self._find(addr, 3)
        return int.from_bytes(data[off:off + 3], "little")


Write = tuple[int, bytes]


def advanced(mem: Mem) -> bool:
    """Advanced mode is being played."""
    return bool(mem.u32(ADDR_MODE) & MODE_ADVANCED)


def mode_addr(addr: int, adv: bool) -> int:
    """A progress field's address in the mode played."""
    return addr + ADV_OFFSET[addr] if adv else addr


def unlock_prefix(adv: bool) -> str:
    return ADV_UNLOCK_PREFIX if adv else UNLOCK_PREFIX


def mode_left_alone(mem: Mem, goal: str) -> bool:
    """Advanced mode, in a seed without it: the client changes nothing there
    (the seed's level, unlocks and skills are for Normal mode)."""
    return advanced(mem) and goal != ADVANCED_GOAL


def le(value: int, size: int) -> bytes:
    return int(value).to_bytes(size, "little")


def game_ready(mem: Mem) -> bool:
    """A save is loaded (not the title screen / new-game menus).
    The title screen has a few frames of garbage (once class=5, VIT=9);
    harmless so far, since everything written is recomputed next poll."""
    return mem.u16(ADDR_VIT) > 0 and mem.u8(ADDR_CLASS_ID) < 8


# --- New Game class ---------------------------------------------------------------
def new_game_class_writes(mem: Mem, class_id: int) -> list[Write]:
    """Before a character exists (VIT == 0), keep the New Game class byte
    at the seed's class. The game sets it when a character is confirmed on
    the select screen and builds the character from it when the intro
    starts, so the result is identical to picking that class: class, stats,
    sprite, skills, inventory. Only the name stays the clicked character's
    default. Writing it on the title screen doesn't affect loading an
    existing save. Values >= 8 are title-screen garbage frames: left alone."""
    if mem.u16(ADDR_VIT) != 0:
        return []
    picked = mem.u8(ADDR_NEW_GAME_CLASS)
    if picked >= 8 or picked == class_id:
        return []
    return [(ADDR_NEW_GAME_CLASS, bytes([class_id]))]


# --- area unlocks (idempotent) -------------------------------------------------
def unlock_mask(received: list[str], adv: bool = False) -> int:
    """adv: Advanced mode's mask, from its own unlock items."""
    prefix = unlock_prefix(adv)
    mask = 0
    for name in ALWAYS_UNLOCKED:
        for b in AREA_UNLOCK_BITS[name]:
            mask |= 1 << b
    for item in received:
        if item.startswith(prefix):
            for b in AREA_UNLOCK_BITS.get(item[len(prefix):], ()):
                mask |= 1 << b
    return mask


def unlock_writes(mem: Mem, received: list[str], colosseum: bool = False) -> list[Write]:
    """Enforce the AP unlock mask on the bits we know; leave the others (11,
    12, 23 and the map items' 16, 22) as the game has them. The game
    sets bits itself on boss clears, so this runs every poll. The fog is
    separate: fog_writes. Advanced mode has its own field and items."""
    adv = advanced(mem)
    unlocked = mode_addr(ADDR_UNLOCKED, adv)
    current = mem.u24(unlocked)
    wanted = (current & ~KNOWN_UNLOCK_MASK) | unlock_mask(received, adv)
    if colosseum and not open_ranks(received, adv):
        wanted &= ~(1 << AREA_UNLOCK_BITS["Royal Colosseum"][0])   # nothing to fight there yet
    # Beast Mountain has a plain and a snowy version on the same spot. The game
    # keeps one of the two bits and swaps them after each win (0x08027A00);
    # with both set only the snowy one can be entered. Keep the game's choice.
    if wanted & BEAST_BITS == BEAST_BITS:
        version = current & BEAST_BITS
        if version in (0, BEAST_BITS):
            done = mem.u24(mode_addr(ADDR_COMPLETED, adv))
            version = BEAST_SNOWY if done & BEAST_PLAIN and not done & BEAST_SNOWY else BEAST_PLAIN
        wanted = wanted & ~BEAST_BITS | version
    return [] if wanted == current else [(unlocked, le(wanted, 3))]


# The world map's fog is one background layer. The game leaves it out only when the
# Pirate Ship is unlocked as the map loads (tests/fog_bits.lua, fog_read_trace.lua).
MAP_SCREEN_FOG, FOG_TILES = 0x1740, bytes.fromhex("82d283c2")   # the fog's first tiles
FOGGED = ("Driazhek Desert", "Koldazhek Cave", "Demons' Tower", "Hottazhek Volcano", "Chaos Castle", "Beast Mountain",
          "Ancient Ruins of Heroes", "Underground Labyrinth", "Forgotten Dungeon", "Robert's Pirate Ship")


def fog_writes(mem: Mem, received: list[str]) -> list[Write]:
    """On the world map: wipe the fog once a dungeon in or beyond it is unlocked.
    Only the picture changes, until the map loads again; tests/fog_off.lua. (The
    layer can't be switched off instead: BizHawk ignores writes to screen registers.)"""
    if (mem.u8(ADDR_CURRENT_MAP) != MAP_WORLD or mem.u8(ADDR_CURRENT_LOCATION) != 0
            or mem.u16(ADDR_SCREEN) != MAP_SCREEN_FOG or mem.raw(ADDR_FOG_TILES, 4) != FOG_TILES
            or not any(unlock_prefix(advanced(mem)) + name in received for name in FOGGED)):
        return []
    return [(ADDR_FOG_TILES, bytes(FOG_TILES_SIZE))]   # tile 0 is empty


def unlock_changes(before: int, after: int) -> tuple[list[str], list[str]]:
    """The dungeons that a new unlock field opens and closes, by name. A swap
    between Beast Mountain's two versions is neither."""
    opened, closed = [], []
    for name, bits in AREA_UNLOCK_BITS.items():
        mask = sum(1 << b for b in bits)
        if bool(before & mask) != bool(after & mask):
            (opened if after & mask else closed).append(name)
    return opened, closed


def open_ranks(received: list[str], adv: bool = False) -> int:
    return min(received.count(ADV_COLOSSEUM_ITEM if adv else COLOSSEUM_ITEM), COLOSSEUM_RANKS)


def colosseum_writes(mem: Mem, received: list[str]) -> list[Write]:
    """Only for seeds with Colosseum checks: ranks 1 to n can be picked, n =
    rank items received. The game opens the next rank itself on a win, so this
    runs every poll. Without an item the building stays closed (unlock_writes);
    the menu can't show zero ranks, so rank 1's bit always stays. Advanced mode
    has its own ranks and items."""
    adv = advanced(mem)
    n = open_ranks(received, adv)
    ranks, announced = mode_addr(ADDR_OPEN_RANKS, adv), mode_addr(ADDR_RANK_ANNOUNCED, adv)
    current = mem.u32(ranks)
    wanted = current & ~((1 << COLOSSEUM_RANKS) - 1) | (1 << max(n, 1)) - 1
    writes = [] if wanted == current else [(ranks, le(wanted, 4))]
    # The attendant takes newly opened ranks for wins ("You won at Rank 2").
    if mem.u8(announced) < n:
        writes.append((announced, le(n, 1)))
    return writes


# --- messages on the game screen ------------------------------------------------
def short_item_name(name: str) -> str:
    """"Warrior Axe Skill" -> "Axe Skill": the class is always the player's own."""
    for class_name in SKILL_OFFSETS_BY_CLASS:
        if name.startswith(class_name + " ") and name.endswith(" Skill"):
            return name[len(class_name) + 1:]
    return name


def item_message(name: str, found: bool, mine: bool, other: str) -> str:
    """found = the player found it, mine = it's the player's item."""
    if not mine:
        return f"Found {name} for {other}"
    source = "" if found else f" from {other}"
    if name.startswith(UNLOCK_PREFIX):
        return f"Unlocked: {name[len(UNLOCK_PREFIX):]}{source}"
    if name.startswith(ADV_UNLOCK_PREFIX):
        return f"Advanced unlock: {name[len(ADV_UNLOCK_PREFIX):]}{source}"
    return f"{'Found' if found else 'Got'}: {short_item_name(name)}{source}"


class Messages:
    """Lines waiting for the game screen, shown one at a time."""
    PAUSE = 2.0      # seconds between two lines
    LONG_QUEUE = 8   # more than this (someone released their items): one line for the rest

    def __init__(self) -> None:
        self.queue: list[str] = []
        self.ready_at = 0.0

    def add(self, text: str) -> None:
        self.queue.append(text)

    def missed(self, count: int) -> None:
        if count > 0:
            self.queue.insert(0, f"{count} item{'s' if count > 1 else ''} arrived while you were away")

    def next(self, now: float) -> str | None:
        if not self.queue or now < self.ready_at:
            return None
        self.ready_at = now + self.PAUSE
        if len(self.queue) > self.LONG_QUEUE:
            text = f"{len(self.queue)} new messages: see the client window"
            self.queue.clear()
            return text
        return self.queue.pop(0)


# --- Death Link ---------------------------------------------------------------
ROOM_BOSS_BEATEN, ROOM_TALKING = 1 << 5, 1 << 7
LOC_KLANTOL, LOC_COLOSSEUM, LOC_TUTORIAL, LOC_CHAOS = 0, 11, 12, 13   # 0 is also the world map


def place_name(mem: Mem) -> str:
    loc = mem.u8(ADDR_CURRENT_LOCATION)
    if loc == LOC_CHAOS:
        return "Chaos' Domain"
    return next((name for name, bits in AREA_UNLOCK_BITS.items() if loc - 1 in bits), "a dungeon")


def can_die(mem: Mem) -> bool:
    """Does the game notice 0 HP here? Not in the tutorial, the Colosseum's hall or
    a room whose boss was beaten: the player just walks on at 0 HP
    (tests/player_death_survey.lua). Scenes and dialogs: better not to disturb them."""
    loc, state = mem.u8(ADDR_CURRENT_LOCATION), mem.u8(ADDR_ROOM_STATE)
    if loc in (LOC_KLANTOL, LOC_TUTORIAL) or state & (ROOM_BOSS_BEATEN | ROOM_TALKING) or mem.u8(ADDR_CURRENT_MAP) & MAP_BUSY:
        return False
    return not (loc == LOC_COLOSSEUM and mem.u8(ADDR_CURRENT_MAP) == 0)


class DeathLinkState:
    """Call step() every poll. A death that arrives waits for a place where the player
    can die, and is dropped once they are in Klantol or on the world map."""
    DYING_POLLS = 160  # ~40 s. Waking up in Klantol takes about 5, but a boss finishes his speech first (18 s seen)

    def __init__(self) -> None:
        self.alive = False          # HP was above 0 and no death was reported since
        self.zero_polls = 0
        self.pending = False        # a linked death that still has to happen
        self.killed_from = 0        # the HP we took away; 0 = we're not killing
        self.dying_polls = 0
        self.undying: tuple | None = None   # place where the player lived on at 0 HP

    def _place(self, mem: Mem) -> tuple:
        return mem.u8(ADDR_CURRENT_LOCATION), mem.u8(ADDR_CURRENT_AREA), mem.u8(ADDR_ROOM_STATE), mem.u8(ADDR_CURRENT_MAP)

    def step(self, mem: Mem) -> tuple[str, list[Write]]:
        """("died", []) = tell the others. ("kill", writes) = call killing() if the write
        worked. ("restore", writes) = this room ignored it: give the HP back, try elsewhere.
        ("safe", []) = the linked death was dropped."""
        hp, loc = mem.u16(ADDR_HP), mem.u8(ADDR_CURRENT_LOCATION)
        if self.killed_from:
            ignored = self.dying_polls > self.DYING_POLLS and loc != LOC_KLANTOL
            if hp:
                self.killed_from, self.alive, self.zero_polls = 0, True, 0
                if ignored:
                    self.pending, self.undying = True, self._place(mem)
                return "", []
            self.dying_polls += 1
            if self.dying_polls <= self.DYING_POLLS or loc == LOC_KLANTOL:
                return "", []
            return "restore", [(ADDR_HP, le(self.killed_from, 2))]   # every poll until it took
        if hp:
            self.alive, self.zero_polls = True, 0
        elif self.alive and loc not in (LOC_KLANTOL, LOC_TUTORIAL):
            self.zero_polls += 1
            if self.zero_polls == 2:   # twice in a row: not a passing 0
                self.alive = self.pending = False
                return "died", []
        if self.pending:
            if loc == LOC_KLANTOL:
                self.pending = False
                return "safe", []
            if hp and can_die(mem) and self._place(mem) != self.undying:
                return "kill", [(ADDR_HP, le(0, 2))]
        return "", []

    def killing(self, mem: Mem) -> None:
        self.killed_from, self.dying_polls, self.pending, self.undying = mem.u16(ADDR_HP), 0, False, None


# --- skills (idempotent) -----------------------------------------------------------
def map_item_writes(mem: Mem, received: list[str]) -> tuple[list[Write], str | None]:
    """On the world map: put the map item of an unlocked MAP_ITEM_DUNGEONS
    dungeon in the bag if it isn't there (one per poll). Returns the writes and
    the item; the item without writes = the bag is full."""
    if mem.u8(ADDR_CURRENT_MAP) != MAP_WORLD or mem.u8(ADDR_CURRENT_LOCATION) != 0:
        return [], None
    slots = [ADDR_INVENTORY + INV_STRIDE * n for n in range(INV_SLOTS)]
    bag = {(mem.u16(a), mem.u16(a + 2)) for a in slots if mem.u16(a)}
    prefix = unlock_prefix(advanced(mem))
    for dungeon, (_bit, item) in MAP_ITEM_DUNGEONS.items():
        if prefix + dungeon in received and GAME_ITEMS[item][:2] not in bag:
            return (filler_writes(mem, item) or []), item
    return [], None


def skill_writes(mem: Mem, class_name: str, received: list[str], weakened: str | None = None) -> list[Write]:
    """Each skill's level = copies of "<Class> <Skill> Skill" received
    (the precollected primary-skill copy arrives as a received item too).
    `weakened`: a skill a Weakness Trap holds at level 1."""
    order = SKILL_OFFSETS_BY_CLASS.get(class_name)
    if not order:
        return []
    counts = Counter(received)
    writes = []
    for slot, skill in enumerate(order):
        want = min(counts.get(f"{class_name} {skill} Skill", 0), 1 if skill == weakened else MAX_SKILL_LEVEL)
        addr = ADDR_SKILL_LEVELS + 4 * slot
        if mem.u32(addr) != want:
            writes.append((addr, le(want, 4)))
    return writes


# --- levels (idempotent) -------------------------------------------------------------
FREE_LEVEL = 2   # reached by the first kills, without a Level Up item


def allowed_level(received: list[str]) -> int:
    """Displayed level the player is entitled to: FREE_LEVEL + all Level Up values."""
    return min(FREE_LEVEL + sum(LEVEL_UP_VALUES.get(i, 0) for i in received), MAX_LEVEL)


def level_writes(mem: Mem, received: list[str], exp_farm: bool) -> list[Write]:
    """exp_farm off: the level is exactly allowed_level (direct grant / undo,
    +-4 stat points per level, EXP pinned to the level's floor so kills
    never level up). exp_farm on: only levels ABOVE the cap are undone.
    The first level up (1 to 2) always happens by itself, from the first kills:
    holding a new character at level 1 made the game announce a level up after
    every kill. A Level Up item that arrives earlier includes it.
    Skill points are always zeroed: skills come from items."""
    writes: list[Write] = []
    level = mem.u16(ADDR_LEVEL) + 1
    cap = allowed_level(received)
    stat = mem.u16(ADDR_STAT_POINTS)
    target = level
    if level < FREE_LEVEL == cap:
        exp_farm = True   # let it happen: nothing to grant, EXP not pinned
    if level > cap or (not exp_farm and level < cap):
        target = cap
    if target != level:
        stat = max(0, stat + 4 * (target - level))
        writes += [(ADDR_LEVEL, le(target - 1, 2)), (ADDR_STAT_POINTS, le(stat, 2)),
                   (ADDR_EXP, le(EXP_CHART[target], 4))]
    elif not exp_farm and mem.u32(ADDR_EXP) != EXP_CHART[target]:
        writes.append((ADDR_EXP, le(EXP_CHART[target], 4)))
    if mem.u16(ADDR_SKILL_POINTS) != 0:
        writes.append((ADDR_SKILL_POINTS, le(0, 2)))
    return writes


# --- traps (give-once) ---------------------------------------------------------------
STATUS_TRAPS = {"Stun Trap": 3, "Freeze Trap": 2, "Darkness Trap": 5, "Poison Trap": 6}   # element numbers
POISON_WORST = 30   # 10 to 15 ticks (tests/poison_range.lua), each up to 2 x power with no resistance
WEAKNESS_SECONDS = 60
TRAP_PAUSE_SECONDS = 20   # between two traps


def trap_writes(mem: Mem, trap: str) -> list[Write] | None:
    """Writes that set off one trap, None = not now (retry). Only where the player could
    also die: not in town, during a scene, or in a menu-like room. A trap never kills.
    The status effects go through the game's own event queue, the way monsters' hits
    do it (tests/status_effects.lua). Weakness Trap has no writes: see skill_writes."""
    hp = mem.u16(ADDR_HP)
    if not can_die(mem) or hp == 0:
        return None
    if trap == "Near Death Trap":
        return [(ADDR_HP, le(1, 2))] if hp > 1 else None
    if trap == "Exhaustion Trap":
        return [(ADDR_SP, le(0, 2))]
    if trap not in STATUS_TRAPS:
        return []
    power = 10
    if trap == "Poison Trap":
        power = max(1, hp // 40)   # usually costs about a third of the HP
        if hp <= power * POISON_WORST:
            return None
    count, records = mem.u32(ADDR_EVENT_COUNT), mem.u32(ADDR_EVENT_PTR)
    if mem.u8(ADDR_STATUS) in (9, 0xA, 0xC, 0xD) or count > 8 or not 0x02000000 < records < 0x04000000:
        return None
    event = bytes([EVENT_STATUS, 1, 0, 0]) + le(1, 4) + bytes([0, STATUS_TRAPS[trap], 0, 0]) + le(power, 4)
    return [(records + EVENT_SIZE * count, event), (ADDR_EVENT_COUNT, le(count + 1, 4))]


# --- filler (give-once) --------------------------------------------------------------
def is_filler(item: str) -> bool:
    return item.endswith(" Gold") and item.split(" ")[0].isdigit() or item in GAME_ITEMS


def filler_writes(mem: Mem, item: str) -> list[Write] | None:
    """Writes that give one filler item, or None if it can't be given right
    now (caller retries next poll). Gold stacks onto an existing gold slot;
    otherwise the first empty slot. Recipe: zero the slot's +4..+0xF (stale
    bytes can make an item unidentified), write the ID, write the category
    LAST. With a full bag the item is dropped at the player's feet instead
    (ground_drop_writes), except on the world map."""
    cat, iid, qty = _filler_item(item)
    slots = [ADDR_INVENTORY + INV_STRIDE * n for n in range(INV_SLOTS)]
    if cat == CAT_GOLD:
        for addr in slots:
            if mem.u16(addr) == CAT_GOLD:
                total = min(mem.u16(addr + 4) + qty, 0xFFFF)  # width UNCONFIRMED: treat as u16
                return [(addr + 4, le(total, 2))]
    for addr in slots:
        if mem.u16(addr) == 0:
            body = bytearray(12)
            body[0:2] = le(qty, 2)  # +4: gold quantity / weapon suffix
            return [(addr + 4, bytes(body)), (addr + 2, le(iid, 2)), (addr, le(cat, 2))]
    return ground_drop_writes(mem, cat, iid, qty)


def is_ground_drop(writes: list[Write]) -> bool:
    """Did filler_writes put the item on the ground (the bag was full)?"""
    return ADDR_FIELD_ITEMS <= writes[0][0] < ADDR_FIELD_ITEMS + FIELD_STRIDE * FIELD_RECORDS


def _filler_item(item: str) -> tuple[int, int, int]:
    """(category, item ID, quantity) for a filler item name."""
    if item.endswith(" Gold") and item.split(" ")[0].isdigit():
        return CAT_GOLD, 0, int(item.split(" ")[0])
    cat, iid, _section = GAME_ITEMS[item]
    return cat, iid, 0


def ground_drop_writes(mem: Mem, cat: int, iid: int, qty: int) -> list[Write] | None:
    """Spawn an item at the player's feet in a free field record (exists ==
    0); press A on it to pick it up (tests/ground_drop_dungeon.lua).
    +8 must be the CURRENT MAP or the game neither draws it nor lets you
    pick it up (tests/ground_drop_probe.lua); +0C/+0E don't matter (a real
    drop writes a running number and 5). The table has 16 records and the
    game clears the oldest when it's full (user). Records of items left on
    other maps stay in use, so when none is free this reuses the OLDEST
    (lowest +0C) record on another map, never one on the current map.
    None on the world map, during a scene or dialog (the map number is wrong
    then), or if all 16 lie on this map; caller retries."""
    if mem.u32(ADDR_FIELD_PTR) - ADDR_FIELD_ITEMS != mem.u32(ADDR_PROGRESS_PTR) - PROGRESS_BLOCK:
        return None  # the table isn't where we read it
    current_map = mem.u8(ADDR_CURRENT_MAP)
    if current_map & MAP_BUSY:  # includes MAP_WORLD
        return None
    x, y = mem.u32(ADDR_PLAYER_X), mem.u32(ADDR_PLAYER_Y)
    if x < DROP_OFFSET or y < DROP_OFFSET:
        return None
    records = [ADDR_FIELD_ITEMS + FIELD_STRIDE * k for k in range(FIELD_RECORDS)]
    free = [r for r in records if mem.u16(r + 0x0A) == 0]
    elsewhere = sorted((mem.u16(r + 0x0C), r) for r in records
                       if mem.u16(r + 0x0A) != 0 and mem.u16(r + 0x08) != current_map)
    for rec in free[:1] or [r for _n, r in elsewhere[:1]]:
        body = bytearray(0x10)          # +0x10..+0x1F: the item, 8-byte inventory format
        body[0:2] = le(cat, 2)
        body[2:4] = le(iid, 2)
        body[4:6] = le(qty, 2)
        return [
            (rec + 0x10, bytes(body)),
            (rec, le(x - DROP_OFFSET, 4) + le(y - DROP_OFFSET, 4) + le(current_map, 2)),  # X, Y, map
            (rec + 0x0C, le(5, 2) + le(5, 2)),
            (rec + 0x0A, le(1, 2)),     # exists, last (already 1 when reusing a record)
        ]
    return None


# --- location checks ----------------------------------------------------------------------
@dataclass
class CheckState:
    """Carried between polls by client.py."""
    last_place: tuple[int, int] | None = None
    opened: set[int] = field(default_factory=set)   # objects that read OPENED at the last poll
    stale: set[int] = field(default_factory=set)    # of those, the ones left over from the previous place
    last_room: tuple[int, int] | None = None   # like last_place, for room_checks
    robert_room: tuple[int, int] = ROBERT_HOME   # the boss shuffle can move him
    # The room shuffle: {(location, room) as the game counts: the room that is there now}, from 1.
    rooms: dict[tuple[int, int], tuple[int, int]] = field(default_factory=dict)
    robert_rematch: bool = False   # his dungeon was already completed on entering his room
    reported: set[str] = field(default_factory=set)


def chest_checks(mem: Mem, state: CheckState) -> list[str]:
    """Chests opened in the current area -> location names.
    A chest is "<Dungeon> Area <n> - <Tier> Chest <k>" (n: see guide_area, k =
    count of that tier among this area's records up to it); a Gold chest in a
    boss room is the dungeon's "<Dungeon> - <Final Boss> Gold Chest".
    Only reports once location/area has been the same for 2 polls, and only
    for records whose state byte reads OPENED. The table keeps the last room's
    opened chests through town, and for about half a second after the next
    dungeon's location shows up with area 0 (user's log, 2026-12-16: "Wizari's
    Palace Area 1" on coming back from town). So an object that was already
    open when the place changed doesn't count until it has read closed."""
    place = (mem.u8(ADDR_CURRENT_LOCATION), mem.u8(ADDR_CURRENT_AREA))
    stable = place == state.last_place
    opened = {k for k in range(OBJECT_SLOTS) if mem.u8(ADDR_OBJECT_STATE + k) == OBJECT_OPENED}
    if stable:
        state.stale &= opened
    else:
        state.stale = opened & state.opened
    state.last_place, state.opened = place, opened
    # A moved room's chests go by its home.
    location, room = state.rooms.get((place[0], place[1] + 1), (place[0], place[1] + 1))
    dungeon = DUNGEON_BY_LOCATION.get(location)
    if not stable or dungeon is None:
        return []
    names = []
    tier_counts: Counter = Counter()
    for k in range(OBJECT_SLOTS):
        ptr = mem.u32(ADDR_OBJECT_RECORDS + OBJECT_RECORD_SIZE * k + OBJECT_TYPE_PTR_OFFSET)
        tier = CHEST_TYPE_BY_PTR.get(ptr)
        if tier is None:
            continue
        tier_counts[tier] += 1
        if k not in opened or k in state.stale:
            continue
        names += chest_names(dungeon, room, tier, tier_counts[tier])
    return mode_names(names, advanced(mem))


def mode_names(names: list[str], adv: bool) -> list[str]:
    """Location names of the mode: Advanced mode's carry ADV_PREFIX."""
    return [ADV_PREFIX + n for n in names] if adv else names


def guide_area(dungeon: str, room: int) -> int:
    """The game's room number (1-based) -> the area number in location names."""
    return room - sum(room >= second for second in SIDE_BY_SIDE_ROOMS.get(dungeon, ()))


def chest_names(dungeon: str, room: int, tier: str, count: int) -> list[str]:
    """The location of the count-th chest of a tier in a room; empty when it isn't one."""
    here = (dungeon, room)
    if here in EXCLUDED_CHEST_ROOMS or here in EXCLUDED_CHESTS:
        return []
    area = guide_area(dungeon, room)
    count += PAIR_CHEST_OFFSET.get(here, {}).get(tier, 0)
    d = next((x for x in DUNGEONS if x.name == dungeon), None)
    if tier == "Gold" and d is not None and getattr(d.chests_by_area.get(area), "gold", 0) < count:
        return [] if here in EXCLUDED_GOLD_ROOMS else boss_gold_chest_location_names(d)
    return [f"{dungeon} Area {area} - {tier} Chest {count}"]


def robert_room(side_boss_placement: dict) -> tuple[int, int]:
    """Where Captain Robert waits. slot_data: {boss that normally fights there: [dungeon, boss there now]}."""
    for place, (_dungeon, boss) in (side_boss_placement or {}).items():
        if boss == "Captain Robert" and place in SIDE_BY_BOSS:
            return SIDE_BY_BOSS[place].place
    return ROBERT_HOME


def room_homes(rooms: list) -> dict[tuple[int, int], tuple[int, int]]:
    """slot_data["rooms"] -> CheckState.rooms."""
    return {(loc, room): (home, home_room) for loc, room, home, home_room in rooms or ()}


def room_checks(mem: Mem, state: CheckState) -> list[str]:
    """Bosses, Captain Robert's second defeat and Ipa's Palace.

    A mid boss is beaten when his room's exit opens. Being in a later room, or
    having completed the dungeon, proves it too (for a client that wasn't
    connected at that moment). The game doesn't record Robert's second defeat
    at all, so that one needs the client to be there. In Advanced mode the same
    rooms give its own checks, and its own completed bits count."""
    adv = advanced(mem)
    place = (mem.u8(ADDR_CURRENT_LOCATION), mem.u8(ADDR_CURRENT_AREA))
    done = mem.u24(mode_addr(ADDR_COMPLETED, adv))
    stable = place == state.last_room
    if not stable:
        state.robert_rematch = place == state.robert_room and bool(done & (1 << (place[0] - 1)))
    state.last_room = place
    names = []
    exit_open = stable and bool(mem.u8(ADDR_ROOM_STATE) & ROOM_EXIT_OPEN)
    for room, name in MID_BOSS_ROOMS.items():
        if done & (1 << (room[0] - 1)) or (stable and place[0] == room[0] and place[1] > room[1]) or (
                exit_open and place == room):
            names.append(name)
    dungeon = DUNGEON_BY_LOCATION.get(place[0])
    if exit_open and FINAL_BOSS_ROOMS.get(dungeon) == place[1]:
        names += dungeon_boss_checks(dungeon, 1 << (place[0] - 1))
    if exit_open and place == state.robert_room and state.robert_rematch:
        names.append(ROBERT_AGAIN)
    if stable and place == IPA_SHOP_ROOM:
        names.append("Ipa's Palace Shop - Clear")
    return mode_names(names, adv)


def dungeon_boss_checks(dungeon: str, done: int) -> list[str]:
    """The final boss location (or "<Dungeon> - Clear" for no-boss dungeons) of a
    dungeon that is done, going by its bits. Beast Mountain has a bit per
    version: plain, then snowy."""
    bits = DUNGEON_BITS[dungeon]
    d = next((x for x in DUNGEONS if x.name == dungeon), None)
    if d is None or not any(done & (1 << b) for b in bits):
        return []
    if len(bits) > 1:
        return [name for b, name in zip(bits, boss_location_names(d)) if done & (1 << b)]
    if d.bosses:
        return boss_location_names(d)[-1:]
    return [clear_location_name(d)] if d.no_boss else []


def boss_checks(mem: Mem) -> list[str]:
    """Dungeon completed bits (same bit layout as unlock) -> final boss
    locations, also when the client missed the fight. Winning it while
    connected counts earlier: room_checks. Both modes' fields are always
    there, so both are read, whichever mode is played."""
    names = []
    for adv in (False, True):
        done = mem.u24(mode_addr(ADDR_COMPLETED, adv))
        mode = [name for dungeon in DUNGEON_BITS for name in dungeon_boss_checks(dungeon, done)]
        if chaos_defeated(mem, adv):
            mode.append(CHAOS_LOCATION_NAME)
        names += mode_names(mode, adv)
    return names


def chaos_defeated(mem: Mem, adv: bool = False) -> bool:
    """The goal. Chaos's room is location 13, so his completed bit is 12. The
    game sets it when the ending reaches Klantol castle (about 4.5 minutes of
    story after the last hit, tests/chaos_win.lua), and it stays in the save.
    adv: in Advanced mode's field (tests/adv_chaos_win.lua: the same way)."""
    return bool(mem.u24(mode_addr(ADDR_COMPLETED, adv)) & (1 << CHAOS_COMPLETED_BIT))


def goal_reached(mem: Mem, goal: str) -> bool:
    """goal = slot_data["goal"]. "wizari": the boss of Wizari's Palace is beaten. Like every
    dungeon's completed bit, the game sets that one on the way back to Klantol."""
    if goal == "wizari":
        return bool(mem.u24(ADDR_COMPLETED) & (1 << AREA_UNLOCK_BITS["Wizari's Palace"][0]))
    return chaos_defeated(mem, goal == ADVANCED_GOAL)


def colosseum_checks(mem: Mem) -> list[str]:
    """Ranks with a best time were won; the save keeps it. Both modes."""
    names = []
    for adv in (False, True):
        times = mode_addr(ADDR_RANK_TIMES, adv)
        names += mode_names([colosseum_location_name(n + 1) for n in range(COLOSSEUM_RANKS)
                             if 0 < mem.u32(times + 4 * n) < NO_RANK_TIME], adv)
    return names


# Story flag 27: the Chaos Castle egg (room 18) was broken. Breaking it in Normal
# sets the flag in both modes' blocks; Advanced never shows the egg, so it's a
# Normal check only (research repo tests/egg_break.lua).
EGG_FLAG = (0x0202D716, 3)
EGG_LOCATION = "Chaos Castle - Destroy the Egg"


def quest_checks(mem: Mem) -> list[str]:
    """Quest turn-in flags and counters -> "Quest - <name>" locations. Both
    modes: Advanced's story flags and counters are 0xC bytes on
    (tests/adv_quest_turnins.lua: the 20 conversations there)."""
    names = []
    for adv in (False, True):
        off = ADV_OFFSET["story"] if adv else 0
        done = [quest for quest, (addr, bit) in QUEST_FLAGS.items() if mem.u8(addr + off) & (1 << bit)]
        done += [quest for quest, (addr, goal) in QUEST_COUNTERS.items() if mem.u8(addr + off) >= goal]
        names += mode_names([f"Quest - {quest}" for quest in done], adv)
    if mem.u8(EGG_FLAG[0]) & (1 << EGG_FLAG[1]):
        names.append(EGG_LOCATION)
    return names
