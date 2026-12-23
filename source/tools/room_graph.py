"""Every room and its doors, straight from the clean USA ROM (for the room randomizer).

A room descriptor is a chain of 0x124-byte blocks; the door blocks hold the next
area at +0x10 (0xFFFF = out of the dungeon). The game copies the block the player
came through... see docs/room_randomizer_plan.md.   python tools/room_graph.py [-v]
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from list_room_objects import NAMES, objects, rooms, tier, u16, u32


def blocks(desc):
    out, a = [], desc
    while u16(a):
        out.append(a); a += 0x124
    return out


if __name__ == "__main__":
    for loc, name, area, desc in rooms():
        print(f"{loc:2} {name} {area + 1}  desc {desc:X}")
        for b in blocks(desc):
            if u16(b) in (8, 9): continue
            print("    kind", u16(b), "at", f"{b:X}", " ".join(f"{u16(b + k):X}" for k in range(2, 0x40, 2)))
