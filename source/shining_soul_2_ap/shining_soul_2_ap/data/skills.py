"""
Per-class skill data.

Each class has a list of skills. A subset are "core skills" -- candidates
for the single guaranteed "primary" skill chosen at generation time for
that class. Core skills marked is_spell=True are only eligible as the
primary pick if the spell_primary_allowed option is on. Core skills marked
is_expanded=True are only candidates if the expanded_core_spells option is
on (they're intentionally weaker/less reliable primary picks than the
hand-curated core list).

All skills (core or not) share the same progressive-item mechanic; the
primary skill differs only by having a set_rules logic dependency attached
to it at generation time, not by item structure.
"""
from dataclasses import dataclass, field


@dataclass
class SkillDef:
    name: str
    is_core: bool = False
    is_spell: bool = False
    is_expanded: bool = False
    excluded_from_pool: bool = False  # bugged in the base game; at most one per class


CLASSES = [
    "Warrior",
    "Sorceress",
    "Archer",
    "Dragonute",
    "Brawler",
    "Dark Wizard",
    "Priestess",
    "Ninja",
]

# Real in-game class ID values, from the confirmed RAM address (IWRAM
# 0x03003E16). This is a DIFFERENT ordering than CLASSES above (which is
# just our own iteration order and doesn't need to match game memory) --
# CLASS_IDS is what the YAML starting_class option's numbering uses, and
# what the future runtime client will need to read/force the player's
# class in memory.
CLASS_IDS: dict[str, int] = {
    "Warrior": 0, "Sorceress": 1, "Archer": 2, "Dragonute": 3,
    "Priestess": 4, "Brawler": 5, "Dark Wizard": 6, "Ninja": 7,
}
CLASS_NAMES_BY_ID: dict[int, str] = {v: k for k, v in CLASS_IDS.items()}

# Confirmed starting stats per class (STR, DEX, INT, VIT), from Aznxknight's
# Shining Soul II FAQ/Walkthrough. Cross-validated against the already-
# confirmed HP=VIT*3 and SP=INT*2 formulas -- every single class matches
# exactly, giving good confidence in this table. HP/SP aren't stored
# separately here since they fall out of VIT/INT automatically; only
# STR/DEX/INT/VIT need to actually be written when force-changing class.
STARTING_STATS_BY_CLASS: dict[str, dict[str, int]] = {
    "Warrior": {"STR": 15, "DEX": 15, "INT": 5, "VIT": 15},
    "Sorceress": {"STR": 9, "DEX": 9, "INT": 23, "VIT": 9},
    "Archer": {"STR": 12, "DEX": 18, "INT": 8, "VIT": 12},
    "Dragonute": {"STR": 16, "DEX": 13, "INT": 5, "VIT": 16},
    "Priestess": {"STR": 12, "DEX": 10, "INT": 15, "VIT": 13},
    "Brawler": {"STR": 16, "DEX": 17, "INT": 5, "VIT": 12},
    "Dark Wizard": {"STR": 10, "DEX": 9, "INT": 21, "VIT": 10},
    "Ninja": {"STR": 13, "DEX": 18, "INT": 7, "VIT": 12},
}

# Skill lists per class. Non-core skills are filled in loosely here --
# expand this list as more skills get confirmed; only core-skill status
# matters for primary-skill selection logic, everything else is just a
# normal pool item regardless of whether it's listed here explicitly.
SKILLS_BY_CLASS: dict[str, list[SkillDef]] = {
    "Warrior": [
        SkillDef("Sword", is_core=True),
        SkillDef("Spear", is_core=True),
        SkillDef("Axe", is_core=True),
        SkillDef("Shield"),
        SkillDef("Armor Up"),
        SkillDef("Efficacy"),
        SkillDef("Counter", excluded_from_pool=True),  # bugged; re-enable via option
        SkillDef("Tactics"),
    ],
    "Sorceress": [
        SkillDef("Rod", is_core=True),
        SkillDef("Blaze", is_core=True, is_spell=True),
        SkillDef("Blast", is_core=True, is_spell=True),
        SkillDef("Freeze", is_core=True, is_spell=True, is_expanded=True),
        SkillDef("Spark", is_core=True, is_spell=True, is_expanded=True),
        SkillDef("Inferno", is_core=True, is_spell=True, is_expanded=True),
        SkillDef("Magic Shield"),
        SkillDef("Meditate"),
    ],
    "Archer": [
        SkillDef("Bow", is_core=True),
        SkillDef("Spear", is_core=True),
        SkillDef("Summon", is_core=True, is_spell=True),
        SkillDef("Range"),
        SkillDef("Enchant"),
        SkillDef("Anti-flying"),
        SkillDef("Critical"),
        SkillDef("Healing"),
    ],
    "Dragonute": [
        SkillDef("Axe", is_core=True),
        SkillDef("Flail", is_core=True),
        SkillDef("Shield"),
        SkillDef("Armor Up"),
        SkillDef("Break Armor"),
        SkillDef("Breath"),
        SkillDef("Weaken"),
        SkillDef("Magic Res"),
    ],
    "Brawler": [
        SkillDef("Claws", is_core=True),
        SkillDef("Knife", is_core=True),
        SkillDef("Evade", excluded_from_pool=True),  # does nothing in the base game; re-enable via option
        SkillDef("Critical"),
        SkillDef("Counter"),  # NOT bugged for Brawler, unlike Warrior's -- stays in the pool
        SkillDef("Guts"),
        SkillDef("Stun"),
        SkillDef("Healing"),
    ],
    "Dark Wizard": [
        SkillDef("Rod", is_core=True),
        SkillDef("Demon Breath", is_core=True, is_spell=True),
        SkillDef("Dagger Dance", is_core=True, is_spell=True),
        SkillDef("Venom", is_core=True, is_spell=True, is_expanded=True),
        SkillDef("Darkness", is_core=True, is_spell=True, is_expanded=True),
        SkillDef("Morph", is_core=True, is_spell=True, is_expanded=True),
        SkillDef("Drain", is_core=True, is_spell=True, is_expanded=True),
        SkillDef("Meditate"),
    ],
    "Priestess": [
        SkillDef("Rod", is_core=True),
        SkillDef("Flail", is_core=True),
        # Shining Aura may be too hard to use as a primary skill (possibly
        # worse than Sorceress's Inferno) -- kept as expanded-only for now.
        SkillDef("Shining Aura", is_core=True, is_spell=True, is_expanded=True),
        SkillDef("Heal"),
        SkillDef("Protect"),
        SkillDef("Resist"),
        SkillDef("Bless"),
        SkillDef("Meditate"),
    ],
    "Ninja": [
        SkillDef("Sword", is_core=True),
        SkillDef("Knife", is_core=True),
        SkillDef("Debris", is_core=True, is_spell=True),
        # Shadow does no damage (user's boss test, 2026-12-18): never the main skill.
        SkillDef("Shadow", is_spell=True),
        SkillDef("Critical"),
        SkillDef("Speed"),
        SkillDef("Replace"),
        SkillDef("Backstab"),
    ],
}


def core_skill_candidates(class_name: str, spell_primary_allowed: bool,
                           expanded_core_spells: bool) -> list[SkillDef]:
    """Return the skills eligible to be picked as this class's guaranteed
    primary skill, given the current option settings."""
    candidates = []
    for skill in SKILLS_BY_CLASS[class_name]:
        if not skill.is_core:
            continue
        if skill.is_spell and not spell_primary_allowed:
            continue
        if skill.is_expanded and not expanded_core_spells:
            continue
        candidates.append(skill)
    return candidates


def all_skills(class_name: str, bugged_skill_in_pool: bool) -> list[SkillDef]:
    """Every skill for a class that should exist as a pool item (respecting
    the bugged-skill exclusion unless this class's option re-enables it)."""
    return [
        skill for skill in SKILLS_BY_CLASS[class_name]
        if not skill.excluded_from_pool or bugged_skill_in_pool
    ]
