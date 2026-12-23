"""
Per-seed ROM patch (.apss2). Only written when a ROM change is needed:
the skill fixes (data/skill_fixes.py, on by default), the enemy shuffle
(enemy_shuffle.py) and the scaling that goes with it (enemy_scaling.py, which
makes the ROM about 100 KB larger than 16 MB), the boss shuffle
(boss_shuffle.py), the room shuffle (room_shuffle.py) and the dungeon order (dungeon_order.py). Seeds with all of them off
stay patch-free and run on the unmodified ROM.

The patch is a list of AP tokens (byte writes) applied to the player's own
clean USA ROM (md5 below), so no ROM data is distributed. The AP Launcher /
BizHawk client applies it (client.ShiningSoul2Client.patch_suffix).
"""
from __future__ import annotations

import struct
from typing import TYPE_CHECKING

import settings
from worlds.Files import APProcedurePatch, APTokenMixin, APTokenTypes

from .data.shadow_fix import SHADOW_FIX_WRITES
from .data.skill_fixes import SKILL_FIX_WRITES
from .boss_shuffle import boss_rom_writes, plan_arenas
from .side_boss_shuffle import CHAOS_DRAGON, side_rom_writes, side_scaling_entries, side_scaling_writes
from .enemy_scaling import rom_writes
from .room_shuffle import MID_PLACES, loot_writes, room_rom_writes, visual_rows

if TYPE_CHECKING:
    from . import ShiningSoul2World

USA_MD5 = "f4a655e23638e79eacf44a456faee6a4"   # Shining Soul II (USA)
PATCH_SUFFIX = ".apss2"


class ShiningSoul2Settings(settings.Group):
    class RomFile(settings.UserFilePath):
        """File name of the Shining Soul II (USA) ROM"""
        copy_to = "Shining Soul II (USA).gba"
        description = "Shining Soul II (USA) ROM File"
        md5s = [USA_MD5]

    rom_file: RomFile = RomFile(RomFile.copy_to)


def get_base_rom_bytes() -> bytes:
    with open(settings.get_settings().shining_soul_2_ap_options.rom_file, "rb") as f:
        return f.read()


class ShiningSoul2ProcedurePatch(APProcedurePatch, APTokenMixin):
    game = "Shining Soul 2"
    hash = USA_MD5
    patch_file_ending = PATCH_SUFFIX
    result_file_ending = ".gba"
    procedure = [("apply_tokens", ["token_data.bin"])]

    @classmethod
    def get_source_data(cls) -> bytes:
        return get_base_rom_bytes()


def write_patch(world: "ShiningSoul2World", path: str) -> None:
    """Write the .apss2 for this player: the skill fixes, one u16 write per changed spawn
    member (the slot's flag bits are already in the value), plus the scaling
    hook and its data, and the boss shuffle."""
    patch = ShiningSoul2ProcedurePatch(player=world.player, player_name=world.player_name)
    if world.options.skill_fixes:
        for offset, data in SKILL_FIX_WRITES:
            patch.write_token(APTokenTypes.WRITE, offset, data)
    if world.enemy_changes or world.boss_placement or world.side_placement or world.rooms or world.dungeon_order:
        for offset, data in SHADOW_FIX_WRITES:
            patch.write_token(APTokenTypes.WRITE, offset, data)
    for offset, value in sorted(world.enemy_changes.items()):
        patch.write_token(APTokenTypes.WRITE, offset, struct.pack("<H", value))
    scaled_enemies = world.enemy_changes if world.scale_enemies() else {}
    bosses, side_bosses, order = world.boss_placement, world.side_placement, world.dungeon_order
    if world.rooms or order:   # without the boss shuffle: every boss at home, but in another arena or place
        bosses = bosses or world.bosses_at_home()
        side_bosses = side_bosses or {place: place for place in MID_PLACES if place != CHAOS_DRAGON}
    scale_bosses = bool(world.options.boss_scaling or order)
    scaled_bosses = side_scaling_entries(side_bosses, order) if scale_bosses else {}
    if scale_bosses:
        for offset, data in side_scaling_writes(side_bosses, order):
            patch.write_token(APTokenTypes.WRITE, offset, data)
    table_at = None
    if scaled_enemies or scaled_bosses or world.rooms or order:
        for offset, data in rom_writes(scaled_enemies, scaled_bosses, world.spot_levels):
            patch.write_token(APTokenTypes.WRITE, offset, data)
            # Right behind the scaling table, the last thing in the ROM: a longer table of
            # moved rooms. (A write past the end of the ROM has to start exactly at its end.)
            table_at = offset + len(data)
    if world.rooms or order:
        arenas = world.final_arenas or plan_arenas(bosses)
        for offset, data in (room_rom_writes(world.rooms, world.mid_arenas)
                             + loot_writes(world.rooms, world.mid_arenas, arenas, order)):
            patch.write_token(APTokenTypes.WRITE, offset, data)
    for offset, data in (boss_rom_writes(bosses, scale_bosses, world.final_arenas or None,
                                         visual_rows(world.rooms, world.mid_arenas), table_at, order)
                         + side_rom_writes(side_bosses, world.mid_arenas, order)):
        patch.write_token(APTokenTypes.WRITE, offset, data)
    patch.write_file("token_data.bin", patch.get_token_binary())
    patch.write(path)
