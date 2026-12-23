"""Build the PopTracker pack for the Shining Soul 2 AP world.

    <AP venv python> tools/build_poptracker.py

(Needs Pillow, which the Archipelago venv has.) Everything that has to
match the AP world -- item/location IDs, location names, which dungeon a
location belongs to, the access logic tables, skill order per class -- is
read from the world package itself, so regenerate after changing the world.
Hand-written parts live in tools/poptracker_src/ (Lua scripts) and the
PINS table below (where each area sits on the map art).

Output: poptracker/ss2_ap/ (the pack folder) and poptracker/ss2_ap.zip.
"""
import importlib
import json
import os
import re
import shutil
import sys
import types
import zipfile

from PIL import Image

import tracker_icons

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG_DIR = os.path.join(ROOT, "shining_soul_2_ap", "shining_soul_2_ap")
SRC = os.path.join(ROOT, "tools", "poptracker_src")
OUT = os.path.join(ROOT, "poptracker", "ss2_ap")
MAP_ART = os.path.join(ROOT, "ss2 map.png")

# The world package imports Archipelago in __init__; load its plain-Python
# modules under a stand-in package name (same trick as test_client_logic.py).
pkg = types.ModuleType("ss2world")
pkg.__path__ = [PKG_DIR]
sys.modules["ss2world"] = pkg
dungeons = importlib.import_module("ss2world.data.dungeons")
spheres = importlib.import_module("ss2world.data.spheres")
locations = importlib.import_module("ss2world.locations")
items = importlib.import_module("ss2world.items")
ids = importlib.import_module("ss2world.id_assignment")
logic = importlib.import_module("ss2world.client_logic")
rules = importlib.import_module("ss2world.rules")
enemy_shuffle = importlib.import_module("ss2world.enemy_shuffle")
side_bosses = importlib.import_module("ss2world.side_boss_shuffle")
room_data = importlib.import_module("ss2world.data.rooms")

PACK_VERSION = "0.3.3"

# Where each area sits on the map art (ss2 map.png, 1344x896): (x, y) of
# its landmark. The art isn't the real game map; the user assigned each
# landmark (2026-10-12). The First Battle has no locations.
PINS = {
    "Klantol": (140, 575),
    "Royal Colosseum": (230, 470),
    "Goblin Fort": (320, 700),
    "Grandma Colita's Well": (445, 755),
    "Giant's Graveyard": (410, 560),
    "Wizari's Palace": (445, 465),
    "Fairy Spring": (570, 640),
    "Ipa's Palace Shop": (695, 670),
    "Robert's Pirate Ship": (820, 590),
    "Temple of Light": (350, 305),
    "Unknown Derelict": (630, 415),
    "Driazhek Desert": (1220, 520),
    "Koldazhek Cave": (1110, 405),
    "Mushroom Forest": (1200, 680),
    "Demons' Tower": (985, 240),
    "Beast Mountain": (725, 235),
    "Hottazhek Volcano": (775, 110),
    "Chaos Castle": (485, 150),
    "The Last Battle / Chaos' Domain": (80, 420),  # open sea NW of Klantol (no landmark)
    "Underground Labyrinth": (1010, 715),
    "Forgotten Dungeon": (935, 455),
    "Ancient Ruins of Heroes": (95, 120),
}
# Half-size of the square cut from the map art for each area's unlock icon
# (the landmark should fit with a little margin). Default 70.
ICON_RADIUS = {
    "Klantol": 80, "Giant's Graveyard": 115, "Goblin Fort": 115, "Fairy Spring": 115,
    "Driazhek Desert": 130, "Chaos Castle": 115, "Hottazhek Volcano": 100,
    "Beast Mountain": 110, "Demons' Tower": 80, "Koldazhek Cave": 80, "Mushroom Forest": 80,
    "Robert's Pirate Ship": 70, "The Last Battle / Chaos' Domain": 115,
}
# "/" separates location and section in PopTracker codes.
DISPLAY = {"The Last Battle / Chaos' Domain": "The Last Battle"}


LEVELS_IN_POOL = sum({n: v for v, n in items.LEVEL_UP_ITEM_NAMES.items()}[d.name] * d.quantity
                     for s in spheres.SPHERES + spheres.ADVANCED_SPHERES
                     for d in items.build_level_up_items_for_sphere(s, spheres.MAX_LEVEL_PERCENT))
ADV = spheres.ADV_PREFIX   # the Advanced part of the goal "advanced_chaos": its own map tab


def display(dungeon_name):
    if dungeon_name.startswith(ADV):
        return ADV + display(dungeon_name[len(ADV):])
    return DISPLAY.get(dungeon_name, dungeon_name)


def base(name):
    """A region's Normal-mode name."""
    return name[len(ADV):] if name.startswith(ADV) else name


def slug(name):
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def lua_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def write_json(rel, data):
    path = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def write_text(rel, text):
    path = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


# --- the world's data ---------------------------------------------------------
ALL_LOCS = locations.build_locations(include_chests=True, include_bosses=True,
                                     include_quests=True, include_colosseum=True)
ALL_LOCS += locations.build_advanced_locations(True, True)
DUNGEON_BY_NAME = {d.name: d for d in dungeons.DUNGEONS}
UNLOCK_ITEMS = {n[len("Location Unlock: "):]: n for n in ids.ITEM_NAME_TO_ID if n.startswith("Location Unlock: ")}
ADV_UNLOCK = "Advanced Location Unlock: "
UNLOCK_ITEMS.update({ADV + n[len(ADV_UNLOCK):]: n for n in ids.ITEM_NAME_TO_ID if n.startswith(ADV_UNLOCK)})
# Every dungeon region, Normal then Advanced (no tutorial in Advanced).
REGIONS = [d.name for d in dungeons.DUNGEONS] + [ADV + d.name for d in dungeons.DUNGEONS if d.name != "The First Battle"]


def section_for(loc_name, dungeon_name):
    """PopTracker section a location belongs to (several chests of one area
    share a section with a count). "/" separates codes, so names can't have one."""
    return _section_for(loc_name, dungeon_name).replace("/", " & ")


def _section_for(loc_name, dungeon_name):
    loc_name, dungeon_name = base(loc_name), base(dungeon_name)
    prefix = dungeon_name + " "
    if loc_name.startswith(prefix + "Area "):
        return "Area " + loc_name[len(prefix + "Area "):].split(" ")[0]
    if loc_name.startswith("Quest - "):
        return loc_name[len("Quest - "):]
    if loc_name.startswith("Royal Colosseum - "):
        return loc_name[len("Royal Colosseum - "):]
    return loc_name[len(dungeon_name + " - "):]


ZAVI = [q.name for q in dungeons.SIDE_QUESTS if q.group == "zavi_card_quest"]
# Extra rules for quests, mirroring rules.set_quest_rules (scripts/logic.lua).
QUEST_SECTION_RULES = {name: f"$zavi|{i}" for i, name in enumerate(ZAVI, 1)}
QUEST_SECTION_RULES["Collect All Monster Cards"] = "$all_cards"


def movable_checks():
    """Checks whose dungeon depends on the seed (slot_data quest_regions):
    [(name in quest_regions, location name, home dungeon, possible dungeons)],
    each again for Advanced mode (moved the same way, in Advanced's regions)."""
    spawn_areas = {a for areas in enemy_shuffle.species_placement({}).values() for a in areas}
    boss_areas = {room.dungeon for room in side_bosses.SIDE_ROOMS}
    out = [(q.name, "Quest - " + q.name, q.region, spawn_areas | {q.region})
           for q in dungeons.SIDE_QUESTS if q.group == "zavi_card_quest"]
    for name, region in dungeons.REPEAT_BOSS_LOCATIONS:
        out.append((name, name, region, boss_areas | {region}))
    # The room shuffle: chests in rooms that move can be in any dungeon that takes part.
    main = set(room_data.NAMES.values())
    chests = {name: room_data.NAMES[slot[0]] for slot, room in room_data.ROOMS.items()
              if room.kind in ("room", "pair") for name in room.checks}
    out += [(name, name, home, main) for name, home in chests.items()]
    return out + [(key, ADV + loc, ADV + home, {ADV + a for a in areas}) for key, loc, home, areas in out]


MOVABLE = movable_checks()
HOMES = {loc_name: home for _key, loc_name, home, _areas in MOVABLE}


def section_in(loc_name, home, region):
    """The section's name in a dungeon: a room's chests say where the room is from
    when it isn't that dungeon."""
    sec = section_for(loc_name, home)
    return f"{base(home)} {sec}" if region != home and re.match(r"Area \d+$", sec) else sec


def build_locations_and_mapping():
    by_dungeon = {}
    mapping = {}
    moves = {loc_name: areas for _key, loc_name, _home, areas in MOVABLE}
    for loc in ALL_LOCS:
        sec = section_for(loc.name, loc.dungeon)
        # A movable check has a section in every dungeon it can be in; $here shows the right one.
        for d in sorted(moves.get(loc.name, {loc.dungeon})):
            by_dungeon.setdefault(d, {}).setdefault(section_in(loc.name, loc.dungeon, d), []).append(loc.name)
        mapping[ids.LOCATION_NAME_TO_ID[loc.name]] = f"@{display(loc.dungeon)}/{sec}"
    out = []
    for region in REGIONS:
        secs = by_dungeon.get(region)
        if not secs:
            continue
        adv = region.startswith(ADV)
        mode = "|a" if adv else ""
        sections = []
        # Sections of its own first, then the ones that are only there with a shuffle.
        for sec, names in sorted(secs.items(), key=lambda kv: HOMES.get(kv[1][0], region) != region):
            s = {"name": sec, "item_count": len(names)}
            m = re.match(r"Rank (\d+)$", sec)
            if base(region) == "Royal Colosseum" and m:
                sphere = rules.colosseum_rank_sphere(int(m.group(1)), adv).number
                s["access_rules"] = [f"$colosseum|{m.group(1)}|{sphere}{mode}"]
            if names[0] in moves:
                s["visibility_rules"] = [f"$here|{ids.LOCATION_NAME_TO_ID[names[0]]}|{slug(region)}"]
            if sec in QUEST_SECTION_RULES:
                s["access_rules"] = [QUEST_SECTION_RULES[sec] + mode]
            sections.append(s)
        x, y = PINS[base(region)]
        loc = {
            "name": display(region),
            "sections": sections,
            "map_locations": [{"map": "advanced" if adv else "world", "x": x, "y": y}],
        }
        if region != "Klantol":   # Advanced's Klantol needs Normal's Chaos beaten
            loc["access_rules"] = [f"$can_enter|{slug(region)}"]
        out.append(loc)
    return out, mapping


def lua_data(mapping):
    """scripts/data.lua: ID mappings + logic tables, all generated."""
    L = ["-- GENERATED by tools/build_poptracker.py from the AP world. Don't edit.", ""]
    L.append("LOCATION_MAPPING = {")
    for loc_id, code in sorted(mapping.items()):
        L.append(f"    [{loc_id}] = {lua_str(code)},")
    L.append("}")
    L.append("")
    L.append("-- Checks whose dungeon depends on the seed: key in slot_data.quest_regions, usual dungeon,")
    L.append("-- section there, section in another dungeon.")
    L.append("-- adv: Advanced mode's copy (its regions are the same dungeons with ADV_SLUG in front).")
    L.append("MOVABLE = {")
    for key, loc_name, home, _areas in MOVABLE:
        L.append(f"    [{ids.LOCATION_NAME_TO_ID[loc_name]}] = {{key = {lua_str(key)}, home = {lua_str(slug(home))}, "
                 f"section = {lua_str(section_for(loc_name, home))}, away = {lua_str(section_in(loc_name, home, None))}, adv = {str(home.startswith(ADV)).lower()}}},")
    L.append("}")
    L.append(f"ADV_SLUG = {lua_str(slug(ADV) + '_')}")
    L.append("ZAVI = {" + ", ".join(str(ids.LOCATION_NAME_TO_ID["Quest - " + n]) for n in ZAVI) + "}  -- the card quest's steps in order")
    L.append("ADV_ZAVI = {" + ", ".join(str(ids.LOCATION_NAME_TO_ID[ADV + "Quest - " + n]) for n in ZAVI) + "}")
    L.append("")
    # Items: {kind, code/value}
    L.append("ITEM_MAPPING = {")
    for name, item_id in sorted(ids.ITEM_NAME_TO_ID.items(), key=lambda kv: kv[1]):
        if name.startswith("Location Unlock: "):
            L.append(f"    [{item_id}] = {{\"unlock\", {lua_str('unlock_' + slug(name[len('Location Unlock: '):]))}}},")
        elif name.startswith(ADV_UNLOCK):
            L.append(f"    [{item_id}] = {{\"unlock\", {lua_str('unlock_' + slug(ADV + name[len(ADV_UNLOCK):]))}}},")
        elif name == items.ADVANCED_COLOSSEUM_ITEM:
            L.append(f"    [{item_id}] = {{\"acolosseum\", 1}},")
        elif name in items.LEVEL_UP_ITEM_NAMES.values():
            value = {v: k for k, v in items.LEVEL_UP_ITEM_NAMES.items()}[name]
            L.append(f"    [{item_id}] = {{\"levels\", {value}}},")
        elif name == items.COLOSSEUM_PROGRESSIVE_ITEM:
            L.append(f"    [{item_id}] = {{\"colosseum\", 1}},")
        elif name.endswith(" Skill"):
            L.append(f"    [{item_id}] = {{\"skill\", {lua_str(name[:-len(' Skill')])}}},")
    L.append("}")
    L.append("")
    L.append("-- Skill order per class = the game's skill slots (Status screen order).")
    L.append("SKILLS_BY_CLASS = {")
    for cls, skills in logic.SKILL_OFFSETS_BY_CLASS.items():
        L.append(f"    [{lua_str(cls)}] = {{{', '.join(lua_str(s) for s in skills)}}},")
    L.append("}")
    L.append("")
    L.append("-- Dungeon logic (mirrors rules.py): unlock item code, sphere number.")
    L.append("DUNGEONS = {")
    for name in REGIONS:
        unlock = f"\"unlock_{slug(name)}\"" if name in UNLOCK_ITEMS else "nil"
        sphere = spheres.DUNGEON_TO_SPHERE.get(name)
        L.append(f"    [{lua_str(slug(name))}] = {{name = {lua_str(name)}, pin = {lua_str(display(name))}, unlock = {unlock}, "
                 f"sphere = {sphere or 'nil'}, adv = {str(name.startswith(ADV)).lower()}}},")
    L.append("}")
    L.append("")
    L.append("SPHERES = {   -- 5-8: Advanced mode's")
    for s in spheres.SPHERES + spheres.ADVANCED_SPHERES:
        mand = ", ".join(lua_str(slug(n)) for n in s.mandatory_dungeons)
        L.append(f"    [{s.number}] = {{primary = {s.required_primary_level}, char_level = {s.required_char_level}, mandatory = {{{mand}}}}},")
    L.append("}")
    story = ", ".join(lua_str(slug(n)) for s in spheres.SPHERES for n in s.mandatory_dungeons)
    L.append(f"STORY = {{{story}}}  -- the main dungeons, which the dungeon order shuffle moves")
    areas = ", ".join(lua_str(slug(d.name)) for d in dungeons.DUNGEONS if d.name not in rules.NO_MONSTER_AREAS)
    L.append(f"MONSTER_AREAS = {{{areas}}}  -- Collect All Monster Cards needs all of these")
    last_battle = slug("The Last Battle / Chaos' Domain")
    L.append(f"LAST_BATTLE = {lua_str(last_battle)}")
    L.append(f"ADV_LAST_BATTLE = {lua_str(slug(ADV) + '_' + last_battle)}")
    L.append("")
    return "\n".join(L)


# --- images -----------------------------------------------------------------------
def build_images():
    for sub in ("areas", "items", "classes", "skills"):
        os.makedirs(os.path.join(OUT, "images", sub), exist_ok=True)
    art = Image.open(MAP_ART).convert("RGB")
    art.save(os.path.join(OUT, "images", "map.jpg"), quality=90)
    # Area icons: crop the landmark from the map art.
    for name, (x, y) in PINS.items():
        r = ICON_RADIUS.get(name, 70)
        if name == "The Last Battle / Chaos' Domain":
            x, y = PINS["Chaos Castle"]  # same landmark
        x = min(max(x, r), art.width - r)   # keep the square inside the art
        y = min(max(y, r), art.height - r)
        art.crop((x - r, y - r, x + r, y + r)).resize((64, 64), Image.LANCZOS).save(os.path.join(OUT, "images", "areas", slug(name) + ".png"))
    # Our own drawings, no game art: every class and skill needs one.
    drawn = tracker_icons.draw_all(os.path.join(OUT, "images"), slug)
    for cls, skills in logic.SKILL_OFFSETS_BY_CLASS.items():
        for name in (cls, *skills):
            assert name in drawn, f"no icon for {name}"


# --- pack ----------------------------------------------------------------------------
def main():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    locs, mapping = build_locations_and_mapping()

    write_json("manifest.json", {
        "name": "Shining Soul II AP Tracker",
        "game_name": "Shining Soul 2",
        "package_version": PACK_VERSION,
        "package_uid": "ss2_ap",
        "platform": "gba",
        "author": "Tezerel",
        "variants": {"standard": {"display_name": "Map Tracker", "flags": ["ap"]}},
        "min_poptracker_version": "0.26.0",
    })

    item_defs = []
    for name in REGIONS:
        if name in UNLOCK_ITEMS:
            item_defs.append({"name": UNLOCK_ITEMS[name], "type": "toggle", "codes": "unlock_" + slug(name),
                              "img": f"images/areas/{slug(base(name))}.png", "disabled_img_mods": "@disabled"})
    item_defs.append({"name": "Level Ups (levels gained)", "type": "consumable", "codes": "levels",
                      "img": "images/items/levels.png", "max_quantity": LEVELS_IN_POOL, "min_quantity": 0})
    item_defs.append({"name": "Colosseum Rank Unlock", "type": "consumable", "codes": "colosseum",
                      "img": "images/items/colosseum.png", "max_quantity": 10, "min_quantity": 0})
    item_defs.append({"name": items.ADVANCED_COLOSSEUM_ITEM, "type": "consumable", "codes": "acolosseum",
                      "img": "images/items/colosseum.png", "max_quantity": 10, "min_quantity": 0})
    write_json("items/items.json", item_defs)

    write_json("locations/locations.json", locs)
    write_json("maps/maps.json", [{"name": m, "img": "images/map.jpg", "location_size": 34,
                                    "location_border_thickness": 4} for m in ("world", "advanced")])

    def unlock_grid(adv):
        codes = ["unlock_" + slug(n) for n in REGIONS if n in UNLOCK_ITEMS and n.startswith(ADV) == adv]
        return {"type": "itemgrid", "item_size": 44, "item_margin": "2",
                "rows": [codes[i:i + 5] for i in range(0, len(codes), 5)]}
    items_panel = {
        "type": "array", "orientation": "vertical", "margin": "4", "content": [
            {"type": "group", "header": "Character", "content": {
                "type": "itemgrid", "item_size": 40, "item_margin": "2",
                "rows": [["class", "levels", "colosseum", "acolosseum"],
                         ["skill1", "skill2", "skill3", "skill4"],
                         ["skill5", "skill6", "skill7", "skill8"]]}},
            {"type": "group", "header": "Location Unlocks", "content": {
                "type": "tabbed", "tabs": [{"title": "Normal", "content": unlock_grid(False)},
                                           {"title": "Advanced", "content": unlock_grid(True)}]}},
        ]}
    # Advanced mode (goal "Chaos in Advanced") has a map of its own; other seeds show its pins as done.
    tracker = {"type": "container", "background": "#202028", "content": {
        "type": "dock", "dropshadow": True, "content": [
            {"type": "dock", "dock": "left", "content": items_panel},
            {"type": "tabbed", "tabs": [{"title": "Normal", "content": {"type": "map", "maps": ["world"]}},
                                        {"title": "Advanced", "content": {"type": "map", "maps": ["advanced"]}}]},
        ]}}
    write_json("layouts/tracker.json", {"tracker_default": tracker, "tracker_horizontal": tracker})

    write_text("scripts/data.lua", lua_data(mapping))
    for f in os.listdir(SRC):
        shutil.copy(os.path.join(SRC, f), os.path.join(OUT, "scripts", f))
    build_images()

    zip_path = os.path.join(ROOT, "poptracker", "ss2_ap.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(os.path.join(ROOT, "LICENSE"), "LICENSE")
        for folder, _dirs, files in os.walk(OUT):
            for f in files:
                full = os.path.join(folder, f)
                z.write(full, os.path.relpath(full, OUT))
    n_secs = sum(len(l["sections"]) for l in locs)
    print(f"pack: {OUT}\nzip:  {zip_path}\n{len(locs)} map locations, {n_secs} sections, "
          f"{len(mapping)} AP locations mapped, {len(item_defs)} JSON items")


if __name__ == "__main__":
    main()
