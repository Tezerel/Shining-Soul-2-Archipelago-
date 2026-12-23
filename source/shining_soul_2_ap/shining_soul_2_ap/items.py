"""
Item definitions and pool composition for the Shining Soul 2 AP world.

Naming conventions (locked in from design discussion):
  - Skill items: "{Class} {Skill Name} Skill" (class prefix required --
    skill names collide across classes, e.g. Sword: Warrior/Ninja).
  - EXP item: "Level Up" -- worth exactly the next level's EXP requirement
    at the moment it's granted (computed client-side from the EXP chart,
    not a fixed amount baked into the item itself).
  - Location unlocks: "Location Unlock: {Dungeon}".
  - Colosseum: "Colosseum Rank {N} Unlock" (only in the pool if
    include_colosseum_locations is on).
"""
from dataclasses import dataclass
from enum import Enum
import random

from .data.skills import SKILLS_BY_CLASS, core_skill_candidates
from .data.dungeons import DUNGEONS


class ItemClassification(Enum):
    PROGRESSION = "progression"
    USEFUL = "useful"
    FILLER = "filler"
    TRAP = "trap"


@dataclass
class ItemDef:
    name: str
    classification: ItemClassification
    quantity: int = 1


def skill_item_name(class_name: str, skill_name: str) -> str:
    return f"{class_name} {skill_name} Skill"


def location_unlock_item_name(dungeon_name: str) -> str:
    return f"Location Unlock: {dungeon_name}"


def advanced_location_unlock_item_name(dungeon_name: str) -> str:
    """The Advanced mode copy (goal "Chaos in Advanced"): Advanced has its own unlock field."""
    return f"Advanced Location Unlock: {dungeon_name}"


COLOSSEUM_PROGRESSIVE_ITEM = "Colosseum Rank Unlock"
ADVANCED_COLOSSEUM_ITEM = "Advanced Colosseum Rank Unlock"   # Advanced has its own ranks

# What each one does is in client_logic.trap_writes.
TRAP_ITEMS = ["Near Death Trap", "Exhaustion Trap", "Weakness Trap", "Poison Trap",
              "Darkness Trap", "Freeze Trap", "Stun Trap"]

LEVEL_UP_ITEM_NAMES: dict[int, str] = {1: "Level Up (+1)", 2: "Level Up (+2)", 3: "Level Up (+3)"}


def split_level_up_chunks(total_levels: int, denominations=(3, 2, 1)) -> list[int]:
    """Break a sphere's total level count into a small number of variable-
    size Level Up item chunks (values 1-3) instead of one item per level --
    cuts down the item count considerably (e.g. 16 individual +1 items
    becomes ~6-8 items of mixed size). Cycles through the denominations so
    the pool ends up with a genuine mix of sizes rather than being
    dominated by one value. This specific distribution is a first pass --
    reasonable to hand-tune later for pacing/balance."""
    chunks = []
    remaining = total_levels
    i = 0
    while remaining > 0:
        denom = denominations[i % len(denominations)]
        take = min(denom, remaining)
        chunks.append(take)
        remaining -= take
        i += 1
    return chunks


def build_level_up_items_for_sphere(sphere, percent: int = 100) -> list[ItemDef]:
    """Build this sphere's Level Up items as a mix of +1/+2/+3 chunks.
    Classified as PROGRESSION: rules.py gates every sphere past 1 on the
    summed value of these (required_char_level), and AP's logic only counts
    progression items -- as "useful" they were invisible to CollectionState,
    so total_levels_from_state was always 0 and generation failed with
    Sphere 2 unreachable (found on the first real AP 0.6.2 generation).
    In-game a stuck player can still grind levels; logic just doesn't assume
    it. Important: since
    a player won't necessarily have collected every item from a sphere
    before advancing to the next, character-level gating (see rules.py)
    must sum up collected chunk VALUES across all copies held, not just
    count how many Level Up items have been received."""
    chunks = split_level_up_chunks(sphere.level_up_count(percent))
    counts = {1: 0, 2: 0, 3: 0}
    for chunk in chunks:
        counts[chunk] += 1
    items = []
    for value, count in counts.items():
        if count > 0:
            items.append(ItemDef(LEVEL_UP_ITEM_NAMES[value], ItemClassification.PROGRESSION, quantity=count))
    return items


def total_levels_from_state(state, player) -> int:
    """Sum total character levels gained from all Level Up item copies
    collected so far (levels ABOVE the starting level 1). Used by rules.py
    for character-level gating -- sums collected VALUES, not item counts,
    since a player may hold a mix of +1/+2/+3 copies."""
    total = 0
    for value, name in LEVEL_UP_ITEM_NAMES.items():
        total += state.count(name, player) * value
    return total


# Filler items are now built per-sphere (see build_filler_items_for_sphere
# below), using each sphere's own consumables/gold/materials -- replaces
# the earlier flat 4-tier HEALING_ITEMS_BY_TIER system, which is superseded
# now that the sphere design gives each sphere its own explicit filler list.

def gold_item_name(amount: int) -> str:
    return f"{amount} Gold"


def build_filler_items_for_sphere(sphere, count: int) -> list[ItemDef]:
    """Weighted filler pool for one sphere: its consumables and Gold
    denomination are common; its signature crafting material is a rarer
    roll (mirroring items like Orihalcon already called out as rare
    elsewhere in the dungeon reference notes)."""
    common_pool = list(sphere.consumables) + [gold_item_name(sphere.filler_gold_amount)]
    rare_pool = list(sphere.filler_materials)
    weighted_choices = common_pool * 10 + rare_pool
    counts: dict[str, int] = {}
    for _ in range(count):
        name = random.choice(weighted_choices)
        counts[name] = counts.get(name, 0) + 1
    return [ItemDef(name, ItemClassification.FILLER, quantity=qty) for name, qty in counts.items()]


def _distribute_capped_items(candidate_skills, count, max_level,
                              cumulative_levels, class_name,
                              classification, start_index=0):
    """Place up to count one-copy skill items round-robin across
    candidate_skills, skipping any skill whose cumulative_levels has
    already reached max_level. Mutates cumulative_levels in place. Stops
    early (without padding) if every candidate is capped -- a class with
    too few eligible skills for a given sphere target count is a real
    balance shortfall, not something to silently paper over. Returns
    (items_placed, next_start_index) so callers can chain calls across
    spheres without restarting the round-robin from the same skill each time.
    """
    items = []
    idx = start_index
    stalled = 0
    if not candidate_skills:
        return items, idx
    while len(items) < count and stalled < len(candidate_skills):
        skill = candidate_skills[idx % len(candidate_skills)]
        idx += 1
        if cumulative_levels[skill] < max_level:
            items.append(ItemDef(skill_item_name(class_name, skill), classification, quantity=1))
            cumulative_levels[skill] += 1
            stalled = 0
        else:
            stalled += 1
    return items, idx


def build_skill_items_for_spheres(class_name, primary_skill_name, spheres,
                                   bugged_skill_in_pool, random=None):
    """Build skill items sphere-by-sphere, respecting each sphere's
    dedicated-primary-item, other_skill_count/other_skill_max_level, and (for
    sphere 4) flexible_skill_count/flexible_skill_max_level fields from
    data/spheres.py. Caps are CUMULATIVE across spheres -- e.g. a skill that
    reached level 2 in Sphere 1 only has 1 more slot available in Sphere 2
    if Sphere 2's cap is 3. Returns {sphere_number: [ItemDef, ...]} so the
    filler can be counted per sphere (compute_sphere_filler_counts).

    With `random` (the world's), each seed deals the copies in its own order, so
    which skills can go highest changes (user, 2026-12-16). The number of items
    per sphere doesn't. Without it they go in list order, for counting only.

    NOTE: if a class doesn't have enough distinct non-primary skills to
    fill a sphere's other_skill_count under that sphere's max_level cap,
    the sphere will come up short rather than being silently padded --
    check the return value's item counts against the sphere's targets if
    tuning skill lists for a new/adjusted class.
    """
    from .data.skills import all_skills as _all_skills

    all_class_skills = [s.name for s in _all_skills(class_name, bugged_skill_in_pool)]
    non_primary_skills = [name for name in all_class_skills if name != primary_skill_name]
    flex_candidates = list(all_class_skills)  # may include the primary skill
    if random is not None:
        random.shuffle(non_primary_skills)
        random.shuffle(flex_candidates)

    cumulative_levels = {name: 1 for name in all_class_skills}  # every skill starts at base level 1

    result = {}
    other_idx = 0
    flex_idx = 0
    for sphere in spheres:
        sphere_items = []

        if sphere.primary_skill_target_level is not None:
            sphere_items.append(ItemDef(skill_item_name(class_name, primary_skill_name),
                                         ItemClassification.PROGRESSION, quantity=1))
            cumulative_levels[primary_skill_name] += 1

        other_items, other_idx = _distribute_capped_items(
            non_primary_skills, sphere.other_skill_count, sphere.other_skill_max_level,
            cumulative_levels, class_name, ItemClassification.USEFUL, other_idx)
        sphere_items.extend(other_items)

        if sphere.flexible_skill_count:
            flex_items, flex_idx = _distribute_capped_items(
                flex_candidates, sphere.flexible_skill_count, sphere.flexible_skill_max_level,
                cumulative_levels, class_name, ItemClassification.USEFUL, flex_idx)
            sphere_items.extend(flex_items)

        result[sphere.number] = sphere_items

    return result



def build_location_unlock_items() -> list[ItemDef]:
    """One progression item per dungeon that has its own unlock bitflag.
    Klantol and The First Battle are always available and don't need one.
    Goblin Fort ALSO needs to be excluded: Sphere 1 has no requirement, so
    it's the bootstrap dungeon -- if it needed its own unlock item, nothing
    would be guaranteed reachable to hold that item (a real softlock this
    exact function used to have, caught by simulating an example seed)."""
    items = []
    for dungeon in DUNGEONS:
        if dungeon.name in ("Klantol", "The First Battle", "Goblin Fort"):
            continue
        items.append(ItemDef(location_unlock_item_name(dungeon.name),
                              ItemClassification.PROGRESSION))
    return items


def build_advanced_location_unlock_items() -> list[ItemDef]:
    """The same for Advanced mode: its Goblin Fort is open too, once Normal's Chaos is beaten."""
    return [ItemDef(advanced_location_unlock_item_name(d.name.removeprefix("Location Unlock: ")),
                    ItemClassification.PROGRESSION) for d in build_location_unlock_items()]


def build_colosseum_items_for_sphere(sphere) -> list[ItemDef]:
    """Colosseum rank access is progressive: a single item type across all
    10 ranks, split 3/3/2/2 across the four spheres per
    sphere.colosseum_rank_count (rank 1-3's copies live in Sphere 1
    locations, 4-6 in Sphere 2, 7-8 in Sphere 3, 9-10 in Sphere 4) --
    mirrors how skill/Level Up items are sphere-scoped, and lets these be
    accounted for exactly in compute_sphere_filler_counts instead of being
    an unaccounted-for generic-fill gap. Holding N total copies (from
    however many spheres) unlocks ranks up through N -- see
    rules.set_colosseum_rules for the actual per-location gating."""
    if sphere.colosseum_rank_count <= 0:
        return []
    name = ADVANCED_COLOSSEUM_ITEM if sphere.number > 4 else COLOSSEUM_PROGRESSIVE_ITEM
    return [ItemDef(name, ItemClassification.PROGRESSION, quantity=sphere.colosseum_rank_count)]


def compute_group_location_counts(include_chests: bool, include_bosses: bool,
                                   include_quests: bool, include_colosseum: bool,
                                   optional_quests=None, quest_regions=None, boss_shuffle=None) -> dict[int, int]:
    """Total locations per fill-group (1-4), folding Klantol/Royal Colosseum
    into group 1 and The Last Battle into group 4 -- see
    data.spheres.fill_group_for_dungeon for why."""
    from .locations import build_locations
    from .data.spheres import fill_group_for_dungeon
    locations = build_locations(include_chests, include_bosses, include_quests, include_colosseum,
                                optional_quests, quest_regions, boss_shuffle)
    counts = {1: 0, 2: 0, 3: 0, 4: 0}
    for loc in locations:
        group = fill_group_for_dungeon(loc.dungeon)
        if group is not None:
            counts[group] += 1
    return counts


def compute_sphere_filler_counts(class_name: str, primary_skill_name: str, bugged_skill_in_pool: bool,
                                  include_chests: bool, include_bosses: bool, include_quests: bool,
                                  include_colosseum: bool, optional_quests=None,
                                  quest_regions=None, boss_shuffle=None, level_percent: int = 100) -> dict[int, int]:
    """How many filler items each sphere needs, once every other item type
    (skill copies, Level Ups, Location Unlocks targeting that sphere,
    and Colosseum rank items) has claimed its share of that
    sphere's locations. This is what makes the sphere-scoped filler item
    counts exact: the pool ends up with one item per location.

    Colosseum items are now sphere-scoped too (3/3/2/2 split across ranks
    1-10, see Sphere.colosseum_rank_count), closing what used to be an
    unaccounted-for gap here."""
    from .data.spheres import SPHERES, DUNGEON_TO_SPHERE, unlock_item_target_sphere
    from .data.dungeons import DUNGEONS

    location_counts = compute_group_location_counts(include_chests, include_bosses, include_quests, include_colosseum,
                                                    optional_quests, quest_regions, boss_shuffle)

    skill_items_by_sphere = build_skill_items_for_spheres(class_name, primary_skill_name, SPHERES, bugged_skill_in_pool)
    skill_counts = {s.number: sum(d.quantity for d in skill_items_by_sphere[s.number]) for s in SPHERES}

    level_up_counts = {s.number: sum(d.quantity for d in build_level_up_items_for_sphere(s, level_percent)) for s in SPHERES}

    colosseum_counts = {
        s.number: (sum(d.quantity for d in build_colosseum_items_for_sphere(s)) if include_colosseum else 0)
        for s in SPHERES
    }

    # "Cleared: X" events no longer consume a real location: they sit on
    # their own address-less event locations (rules.place_dungeon_cleared_events),
    # so they're not subtracted here. AP 0.6.2 rejects events on real
    # (ID'd) locations at output time.

    unlock_target_counts = {1: 0, 2: 0, 3: 0, 4: 0}
    for item_def in build_location_unlock_items():
        dungeon_name = item_def.name.removeprefix("Location Unlock: ")
        target = unlock_item_target_sphere(dungeon_name)
        unlock_target_counts[target] += 1

    filler_counts = {}
    for s in SPHERES:
        n = s.number
        filler_counts[n] = (location_counts[n] - skill_counts[n] - level_up_counts[n]
                             - unlock_target_counts[n] - colosseum_counts[n])
    return filler_counts
