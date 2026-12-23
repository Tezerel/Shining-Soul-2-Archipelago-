"""Build web/icons.html: the page that makes game icons for the PopTracker pack from the player's own ROM.

    python tools/build_icon_page.py
The page only holds addresses, no game art. Template: tools/web_src/icons.html. Test: tools/test_icon_page.py.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ITEM_PALETTE = 0x9AB4D8
ICON = 0x80   # 16x16, 4 bits per pixel
BOOKS = 0xC1A698   # one per spell, in the order of the items' numbers
SPELLS = ["Blaze", "Freeze", "Spark", "Blast", "Inferno", "Magic Shield", "Summon", "Heal", "Protect", "Resist", "Bless", "Shining Aura",
          "Demon Breath", "Venom", "Darkness", "Morph", "Dagger Dance", "Drain", "Debris", "Shadow", "Speed"]
# Skill -> (sheet, which picture of it)
GEAR = {"Sword": (0xC0B498, 7), "Axe": (0xC0C498, 13), "Spear": (0xC0D498, 6), "Bow": (0xC0E498, 10), "Flail": (0xC0F498, 11),
        "Rod": (0xC10498, 2), "Knife": (0xC11498, 9), "Claws": (0xC12498, 3), "Shield": (0xC18E98, 4), "Armor Up": (0xC13698, 10)}
# The figures of the character select screen (tests/class_sprites.lua): sprite, palette
CLASSES = {"Warrior": (0xB4E858, 0x9C3ED8), "Sorceress": (0xB4EC58, 0xA461D8), "Archer": (0xB4F858, 0xA066D8), "Dragonute": (0xB50258, 0xA1C7D8),
           "Priestess": (0xB51458, 0xA94258), "Brawler": (0xB51E58, 0xA74E58), "Dark Wizard": (0xB52658, 0x9F0AD8), "Ninja": (0xB53058, 0xA5CDD8)}


def slug(name):
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def icons():
    out = [(f"images/skills/{slug(n)}.png", n, [[BOOKS + ICON * k, ITEM_PALETTE, 16, 16, 0, 0]]) for k, n in enumerate(SPELLS)]
    out += [(f"images/skills/{slug(n)}.png", n, [[sheet + ICON * k, ITEM_PALETTE, 16, 16, 0, 0]]) for n, (sheet, k) in GEAR.items()]
    return out + [(f"images/classes/{slug(n)}.png", n, [[at, pal, 64, 32, 0, 16] if n == "Dragonute" else [at, pal, 32, 32, 0, 0]])   # the dragon lies down
                  for n, (at, pal) in CLASSES.items()]


if __name__ == "__main__":
    pack = ROOT / "poptracker" / "ss2_ap"
    for path, *_ in icons():
        assert (pack / path).is_file(), f"the pack has no {path}"
    page = (ROOT / "tools" / "web_src" / "icons.html").read_text(encoding="utf-8")
    (ROOT / "web").mkdir(exist_ok=True)
    (ROOT / "web" / "icons.html").write_text(page.replace("__ICONS__", json.dumps(icons())), encoding="utf-8", newline="\n")
    print("web/icons.html:", len(icons()), "icons")
