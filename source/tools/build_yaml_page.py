"""Builds web/index.html, the page that makes a settings file (for GitHub Pages).

    <Archipelago venv python> tools/build_yaml_page.py       from the Archipelago source root

The texts below are written by hand. Names, choices, ranges and defaults are compared with the world's
options.py: the script stops when an option is missing here, unknown, or different.
"""
import json
import re
import sys
from dataclasses import fields
from pathlib import Path

sys.path.insert(0, ".")
import Options  # noqa: E402
from worlds.shining_soul_2_ap.data.skills import core_skill_candidates  # noqa: E402
from worlds.shining_soul_2_ap.options import ShiningSoul2Options  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
VERSION = re.search(r'^VERSION = "(.+)"', (ROOT / "tools" / "build_apworld.py").read_text(encoding="utf-8"), re.M)[1]
PATCH = ["skill_fixes", "enemy_shuffle", "boss_shuffle", "room_shuffle", "dungeon_order_shuffle"]

CLASSES = ["Warrior", "Sorceress", "Archer", "Dragonute", "Priestess", "Brawler", "Dark Wizard", "Ninja"]


def slug(name):
    return name.lower().replace(" ", "_")


# {class: [its main skills, the ones only the Extended Spellbook adds]}
SKILLS = {slug(c): [[s.name for s in core_skill_candidates(c, True) if s.is_expanded == extra] for extra in (False, True)] for c in CLASSES}
SKILL_CHOICES = [["do_not_set", "Do Not Set"]] + [[slug(n), n] for n in dict.fromkeys(n for lists in SKILLS.values() for part in lists for n in part)]
SET_CLASS = ["class_randomization", [False], "Random Class is on."]
NO_RANDOM_MONSTERS = ["enemy_shuffle", ["off", "shuffle"], "Not possible while Enemy Shuffle picks random monsters."]


def option(key, label, about, choices=None, unless=()):
    """unless: (option, values it must have, text shown while it doesn't have them)."""
    return {"key": key, "label": label, "about": about, "choices": choices, "unless": list(unless)}


GROUPS = [
    ("Goal", "", [
        option("goal", "Goal", "3 Goal Options of different lengths. Releases all remaining Items once the Goal has been completed.",
               [["chaos", "Chaos (whole game)"], ["wizari", "Wizari's Palace (short)"], ["advanced_chaos", "Advanced Chaos (long)"]]),
    ]),
    ("Class and skills", "", [
        option("class_randomization", "Random Class", "Rolls your class when the game is generated."),
        option("starting_class", "Set Class", "Forces this class in game, regardless of what class you pick.",
               [[slug(c), c] for c in CLASSES], [SET_CLASS]),
        option("expanded_core_spells", "Extended Spellbook", "Your main skill can include weaker spells."),
        option("main_skill", "Set Main Skill", "The skill you start with. Do Not Set picks a random one for your class.",
               SKILL_CHOICES, [SET_CLASS]),
        option("skill_fixes", "Skill Fixes", "Fixes Counter, Evade, and Magic Res skills."),
        option("warrior_counter_in_pool", "Broken Counter as an item", "Adds the Warrior's Counter although it does nothing useful.",
               unless=[["skill_fixes", [False], "Skill Fixes is on, so Counter works and is included."]]),
        option("brawler_evade_in_pool", "Broken Evade as an item", "Adds the Brawler's Evade although it does nothing.",
               unless=[["skill_fixes", [False], "Skill Fixes is on, so Evade works and is included."]]),
    ]),
    ("Levels", "", [
        option("exp_farm", "EXP Farm", "Off: Level Up items give you the levels right away. On: you fight for your levels, up to a limit "
               "that Level Up items raise."),
        option("level_up_percentage", "Difficulty (%)", "Percentage value that adds or removes Level Up items from item pool. "
               "100 is the usual amount, 150 is easier, 75 is harder."),
    ]),
    ("Checks", "Chests, Bosses, and Side Quests are always checks. Some chests will require throwables.", [
        option("include_colosseum_locations", "Royal Colosseum", "The Colosseum's ranks are checks. Each rank opens with an item."),
        option("klantol_times_quest", "Klantol Times trades", "4 checks for rare items that monsters drop."),
        option("zavi_card_quest", "Zavi's card trades", "5 checks for monster cards. Expect to farm for them.", unless=[NO_RANDOM_MONSTERS]),
        option("collect_all_monster_cards", "All monster cards", "One check for the whole collection of 145 cards. A huge grind.",
               unless=[NO_RANDOM_MONSTERS]),
    ]),
    ("Enemies, bosses and rooms", "", [
        option("enemy_shuffle", "Enemy Shuffle", "Shuffle moves the game's monsters around. Random gives every spot any monster. "
               "Swap turns each kind into another kind for the whole game.",
               [["off", "Off"], ["shuffle", "Shuffle"], ["randomizer", "Random"], ["group_randomizer", "Swap kinds"]]),
        option("enemy_scaling", "Enemy Scaling", "Fits moved monsters to the place they end up in. Turn it off only if you want late "
               "monsters at full strength in Goblin Fort.",
               unless=[["enemy_shuffle", ["shuffle", "randomizer", "group_randomizer"], "Only matters with Enemy Shuffle."]]),
        option("boss_shuffle", "Boss Shuffle", "Bosses trade places. Chaos stays at the end."),
        option("boss_scaling", "Boss Scaling", "Fits moved bosses to the dungeon they end up in.",
               unless=[["boss_shuffle", [True], "Only matters with Boss Shuffle."]]),
        option("room_shuffle", "Room Shuffle", "Mixes the rooms of the ten main dungeons, or also those of four side areas. Each keeps its length and its "
               "number of checks, and all enemies are scaled.",
               [["off", "Off"], ["main_dungeons", "Main dungeons"], ["with_side_areas", "With side areas"]]),
        option("dungeon_order_shuffle", "Dungeon Order Shuffle", "Mixes the order of dungeon progression, but scales all enemies "
               "appropriately. Goblin Fort stays first and Chaos Castle last. Off with the short goal."),
    ]),
    ("Extras", "", [
        option("trap_percentage", "Traps (%)", "How many of the filler items are traps. 10 to 30 is a good start."),
        option("death_link", "Death Link", "When you die, everyone else with Death Link dies too, and the other way around."),
        option("on_screen_messages", "On-Screen Messages", "Shows what you find and receive on the game screen."),
    ]),
    ("Archipelago", "Every game has these. The defaults are fine.", [
        option("progression_balancing", "Progression Balancing", "0 to 99. Higher means important items come earlier. 0 is off."),
        option("accessibility", "Accessibility", "Full: every check can be reached. Minimal: only what you need to win is guaranteed.",
               [["full", "Full"], ["minimal", "Minimal"]]),
    ]),
]

classes = {f.name: f.type for f in fields(ShiningSoul2Options)}
hints = __import__("typing").get_type_hints(ShiningSoul2Options)
ours = {f.name for f in fields(ShiningSoul2Options)} - {f.name for f in fields(Options.PerGameCommonOptions)}
ours |= {"progression_balancing", "accessibility"}
problems, groups = [], []
for title, hint, options in GROUPS:
    for o in options:
        cls = hints.get(o["key"])
        if o["key"] not in ours:
            problems.append(f"{o['key']}: the world has no such option"); continue
        ours.discard(o["key"])
        choices = o.pop("choices")
        if issubclass(cls, Options.Toggle):
            o.update(type="toggle", default=bool(cls.default))
        elif issubclass(cls, Options.Range):
            o.update(type="range", min=cls.range_start, max=cls.range_end, default=int(cls.default))
        else:
            names = {k for k in cls.options if k in cls.name_lookup.values()}
            if {c[0] for c in choices} != names:
                problems.append(f"{o['key']}: choices differ: {sorted({c[0] for c in choices} ^ names)}")
            o.update(type="choice", choices=choices, default=cls.name_lookup[cls.default])
    groups.append({"title": title, "hint": hint, "options": options})
if ours:
    problems.append(f"not on the page: {sorted(ours)}")
if problems:
    raise SystemExit("\n".join(problems))
page = (ROOT / "tools" / "web_src" / "index.html").read_text(encoding="utf-8")
page = page.replace("__GROUPS__", json.dumps(groups, ensure_ascii=False).replace("</", "<\\/")).replace("__PATCH__", json.dumps(PATCH))
page = page.replace("__SKILLS__", json.dumps({c: [[slug(n) for n in part] for part in lists] for c, lists in SKILLS.items()}))
(ROOT / "web").mkdir(exist_ok=True)
(ROOT / "web" / "index.html").write_text(page.replace("__VERSION__", VERSION), encoding="utf-8", newline="\n")
print(f"web/index.html: {sum(len(g['options']) for g in groups)} options, version {VERSION}")
