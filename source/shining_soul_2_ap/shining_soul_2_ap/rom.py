"""
Per-seed ROM patch (.apss2). Only written when a ROM change is needed:
the skill fixes (data/skill_fixes.py, on by default), the enemy shuffle
(enemy_shuffle.py) and the scaling that goes with it (enemy_scaling.py, which
makes the ROM about 100 KB larger than 16 MB), and the boss shuffle
(boss_shuffle.py). Seeds with all of them off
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
from .boss_shuffle import boss_rom_writes
from .side_boss_shuffle import side_rom_writes, side_scaling_entries, side_scaling_writes
from .enemy_scaling import rom_writes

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
    if world.enemy_changes or world.boss_placement or world.side_placement:
        for offset, data in SHADOW_FIX_WRITES:
            patch.write_token(APTokenTypes.WRITE, offset, data)
    for offset, value in sorted(world.enemy_changes.items()):
        patch.write_token(APTokenTypes.WRITE, offset, struct.pack("<H", value))
    scaled_enemies = world.enemy_changes if world.options.enemy_scaling else {}
    scaled_bosses = side_scaling_entries(world.side_placement) if world.options.boss_scaling else {}
    if world.options.boss_scaling:
        for offset, data in side_scaling_writes(world.side_placement):
            patch.write_token(APTokenTypes.WRITE, offset, data)
    if scaled_enemies or scaled_bosses:
        for offset, data in rom_writes(scaled_enemies, scaled_bosses):
            patch.write_token(APTokenTypes.WRITE, offset, data)
    for offset, data in (boss_rom_writes(world.boss_placement, bool(world.options.boss_scaling))
                         + side_rom_writes(world.side_placement)):
        patch.write_token(APTokenTypes.WRITE, offset, data)
    patch.write_file("token_data.bin", patch.get_token_binary())
    patch.write(path)
