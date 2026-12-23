"""
Access rules for the Shining Soul 2 AP world.

Two independent, both-must-pass gating mechanisms:
  1. Dungeon unlocks -- entering (most) dungeons requires the matching
     "Location Unlock: {Dungeon}" item, mirroring the in-game area-unlocked
     bitflags (0x0202D5D4-D6) found during RAM analysis.
  2. Sphere gating -- entering any sphere-tagged dungeon (see
     data/spheres.py) additionally requires:
       a. The player's primary skill at that sphere's required_primary_level
          (N copies in state: the precollected level-1 copy counts too).
       b. Total character levels gained (items.total_levels_from_state,
          which sums collected Level Up +1/+2/+3 copies) >=
          required_char_level - 1.
       c. Every MANDATORY dungeon from all strictly-earlier spheres
          "cleared" -- represented as a locked Event item on that dungeon's
          final boss (or Clear location for no-boss dungeons), so this is
          a plain state.has() check like any other item requirement.

Sphere 1 has no requirement (required_primary_level=1, required_char_level=1,
no prior spheres), matching the design's "Requirements: None".

Dungeons NOT assigned to a sphere (Klantol, Royal Colosseum, Temple of
Light, The First Battle) are unaffected by sphere gating. The Last Battle /
Chaos' Domain is a special case handled separately: its own documented
unlock condition is "all Sphere 4 mandatory dungeons cleared", not a sphere
of its own.

NOTE: place_dungeon_cleared_events() creates real Location objects' worth of
locked Event items and depends on create_regions() having already built
real AP Location objects (not just name strings) on each region -- verify
this against whatever's actually in __init__.py when wiring this up, and
against the installed AP version's exact Location/Item/place_locked_item
API, which isn't testable in this sandbox.
"""
from .items import (location_unlock_item_name, advanced_location_unlock_item_name, skill_item_name,
                    total_levels_from_state)
from .data.dungeons import DUNGEONS
from .dungeon_order import STORY, sphere_number
from .data.spheres import SPHERES, ADVANCED_SPHERES, DUNGEON_TO_SPHERE, SHORT_GOAL_DUNGEON, ADV_PREFIX

EVENT_ITEM_PREFIX = "Cleared: "
LAST_BATTLE = "The Last Battle / Chaos' Domain"
# Goal "Chaos in Advanced": beating Normal's Chaos is what opens Advanced mode.
NORMAL_CHAOS_EVENT = "Defeated: Chaos (Normal)"


def seed_regions(world) -> list[tuple[str, object]]:
    """(region name, Dungeon) for every dungeon region of the seed, Advanced ones included."""
    return [(d.name, d) for d in world.dungeons] + [(ADV_PREFIX + d.name, d) for d in world.adv_dungeons]


def cleared_event_name(dungeon_name: str) -> str:
    return f"{EVENT_ITEM_PREFIX}{dungeon_name}"


def final_completion_location_name(dungeon) -> str | None:
    """The location representing 'this dungeon is cleared': the last boss
    in its bosses list (list order already reflects true in-game fight
    order, e.g. Gillespie's fight_index), or the Clear location for
    no-boss dungeons."""
    from .locations import boss_location_names, clear_location_name
    if dungeon.bosses:
        return boss_location_names(dungeon)[-1]
    if dungeon.no_boss:
        return clear_location_name(dungeon)
    return None


def place_dungeon_cleared_events(world, player: int):
    """Place a locked Event item at each mandatory dungeon's final
    completion location, so sphere-gating rules can state.has() it like any
    other item. Only dungeons that are both required=True and sphere-tagged
    get an event -- The Last Battle is handled by set_final_battle_rule
    instead, since it isn't itself a sphere requirement for anything.
    TODO: verify Location.place_locked_item / event Item construction
    against the actual installed AP version -- shape matches recent AP
    core patterns but is untested here."""
    from BaseClasses import Item, ItemClassification as APItemClassification, Location
    for region_name, dungeon in seed_regions(world):
        if not dungeon.required or region_name not in DUNGEON_TO_SPHERE:
            continue
        loc_name = final_completion_location_name(dungeon)
        if loc_name is None:
            continue
        prefix = region_name[:-len(dungeon.name)]
        loc_name = prefix + loc_name
        # The event gets its OWN address-less location in the same region,
        # reachable exactly when the real completion location is. AP 0.6.2
        # refuses (at output time) an event item on a real, ID'd location --
        # and putting it there also wasted the boss check itself.
        region = world.multiworld.get_region(region_name, player)
        try:
            real_location = world.multiworld.get_location(loc_name, player)
        except KeyError:
            real_location = None  # e.g. boss locations turned off -- region access only
        event_location = Location(player, f"{region_name} - Cleared (event)", None, region)
        if real_location is not None:
            event_location.access_rule = lambda state, loc=real_location: loc.can_reach(state)
        region.locations.append(event_location)
        event_item = Item(cleared_event_name(region_name), APItemClassification.progression, None, player)
        event_location.place_locked_item(event_item)


def _sphere_for(dungeon_name: str, order=None):
    """order: dungeon_order.py, when the seed's own order counts."""
    sphere_num = sphere_number(order or {}, dungeon_name)
    if sphere_num is None:
        return None
    return next(s for s in SPHERES + ADVANCED_SPHERES if s.number == sphere_num)


def set_dungeon_unlock_rules(world, player: int):
    """Entering a dungeon's region requires its Location Unlock item, except
    for always-available areas (The First Battle, Klantol, and Goblin Fort --
    Goblin Fort is Sphere 1's bootstrap dungeon, see items.build_location_unlock_items)."""
    for dungeon in world.dungeons:
        if dungeon.name in ("The First Battle", "Klantol", "Goblin Fort"):
            continue
        unlock_item = location_unlock_item_name(dungeon.name)
        world.multiworld.get_entrance(f"To {dungeon.name}", player).access_rule = \
            lambda state, item=unlock_item, p=player: state.has(item, p)
    # Advanced mode opens with Normal's Chaos beaten; then its own unlocks, the same way.
    for dungeon in world.adv_dungeons:
        items = [NORMAL_CHAOS_EVENT]
        if dungeon.name not in ("The First Battle", "Klantol", "Goblin Fort"):
            items.append(advanced_location_unlock_item_name(dungeon.name))
        world.multiworld.get_entrance(f"To {ADV_PREFIX}{dungeon.name}", player).access_rule = \
            lambda state, needed=items, p=player: state.has_all(needed, p)


def set_sphere_gating_rules(world, player: int, class_name: str, primary_skill_name: str):
    """Apply sphere-based access rules on top of the unlock-item rule
    already set by set_dungeon_unlock_rules -- call this AFTER that
    function so each entrance's existing_rule is the unlock-item check."""
    primary_item = skill_item_name(class_name, primary_skill_name)

    for region_name, _dungeon in seed_regions(world):
        sphere = _sphere_for(region_name, world.dungeon_order)
        if sphere is None:
            continue

        entrance = world.multiworld.get_entrance(f"To {region_name}", player)
        existing_rule = entrance.access_rule

        # The precollected level-1 copy counts in state, so level N = N copies.
        primary_copies_needed = max(0, sphere.required_primary_level)
        char_level_needed = sphere.levels_needed(world.level_percent())
        same_mode = ADVANCED_SPHERES if sphere in ADVANCED_SPHERES else SPHERES
        # Which dungeons are the earlier ones goes by the seed's order.
        prior_mandatory_events = [
            cleared_event_name(name)
            for s in same_mode for name in s.mandatory_dungeons
            if sphere_number(world.dungeon_order, name) < sphere.number
        ]

        def rule(state, prev=existing_rule, item=primary_item, plevel=primary_copies_needed,
                 clevel=char_level_needed, events=prior_mandatory_events, p=player):
            if not prev(state):
                return False
            if plevel > 0 and not state.has(item, p, plevel):
                return False
            if clevel > 0 and total_levels_from_state(state, p) < clevel:
                return False
            for event in events:
                if not state.has(event, p):
                    return False
            return True

        entrance.access_rule = rule


def set_final_battle_rule(world, player: int):
    """The Last Battle / Chaos' Domain requires all Sphere 4 mandatory
    dungeons cleared -- its documented unlock condition (Klantol Pub after
    Chaos Castle), independent of the general sphere-requirement mechanism
    since The Last Battle isn't itself assigned to a sphere."""
    if world.short_goal():
        return
    for last in [SPHERES[3]] + ([ADVANCED_SPHERES[3]] if world.adv_dungeons else []):
        _final_battle_rule(world, player, last)


def _final_battle_rule(world, player: int, sphere4):
    prefix = ADV_PREFIX if sphere4 in ADVANCED_SPHERES else ""
    required_events = [cleared_event_name(name) for name in (prefix + d for d in STORY)
                       if sphere_number(world.dungeon_order, name) == sphere4.number]
    entrance = world.multiworld.get_entrance(f"To {prefix}{LAST_BATTLE}", player)
    existing_rule = entrance.access_rule

    def rule(state, prev=existing_rule, events=required_events, p=player):
        if not prev(state):
            return False
        for event in events:
            if not state.has(event, p):
                return False
        return True

    entrance.access_rule = rule


def colosseum_rank_sphere(rank: int, advanced: bool = False):
    """Rank N has the monsters of the N-th main dungeon (Goblin Fort's level 6
    to Chaos Castle's 91), so it belongs to that dungeon's sphere. Same split as
    Sphere.colosseum_rank_count. Advanced: the Advanced sphere."""
    story = [d.name for d in DUNGEONS if d.required and d.name in DUNGEON_TO_SPHERE]
    return _sphere_for((ADV_PREFIX if advanced else "") + story[rank - 1])


def set_colosseum_rules(world, player: int, include_colosseum: bool, class_name: str, primary_skill_name: str):
    """Colosseum ranks are progressive: reaching 'Royal Colosseum - Rank N'
    requires N copies of the single COLOSSEUM_PROGRESSIVE_ITEM collected
    (rank 1 needs 1 copy, rank 2 needs 2, etc.) -- same progressive-count
    pattern used for the primary skill, just applied to individual
    locations within one region instead of a whole entrance. On top of that,
    the primary skill and character level of the rank's sphere."""
    if not include_colosseum:
        return
    from .items import COLOSSEUM_PROGRESSIVE_ITEM, ADVANCED_COLOSSEUM_ITEM
    from .locations import colosseum_location_name
    primary_item = skill_item_name(class_name, primary_skill_name)
    here = {loc.name for loc in world.multiworld.get_locations(player)}
    for prefix, item in (("", COLOSSEUM_PROGRESSIVE_ITEM), (ADV_PREFIX, ADVANCED_COLOSSEUM_ITEM)):
        for rank in (n for n in range(1, 11) if prefix + colosseum_location_name(n) in here):
            location = world.multiworld.get_location(prefix + colosseum_location_name(rank), player)
            sphere = colosseum_rank_sphere(rank, bool(prefix))
            location.access_rule = lambda state, r=rank, p=player, s=sphere, i=item, levels=sphere.levels_needed(world.level_percent()): (
                state.has(i, p, r) and state.has(primary_item, p, s.required_primary_level)
                and total_levels_from_state(state, p) >= levels)


VICTORY_EVENT_NAME = "Victory"


def set_win_condition(world, player: int):
    """Win condition: defeat Chaos in The Last Battle / Chaos' Domain.

    Uses a locked "Victory" event on its own address-less location in that
    region (reachable whenever the "Defeat Chaos" check is, or whenever the
    region is if boss locations are turned off), and completion = has it.
    Two earlier versions failed on real AP: state.has() on the LOCATION name
    was always False (unbeatable), and looking the boss location up directly
    raised KeyError whenever include_boss_locations was off."""
    from BaseClasses import Item, ItemClassification as APItemClassification, Location
    if world.short_goal():
        # Beating the boss of Wizari's Palace. Its checks have no level requirement, but a
        # seed shouldn't count on winning there at level 1: ask for what the next dungeons ask for.
        after = SPHERES[1]
        primary = skill_item_name(world.chosen_class, world.primary_skill_name)
        region = world.multiworld.get_region(SHORT_GOAL_DUNGEON, player)
        victory = Location(player, f"{SHORT_GOAL_DUNGEON} - Goal (event)", None, region)
        levels = after.levels_needed(world.level_percent())
        victory.access_rule = lambda state, p=player: (
            state.has(primary, p, after.required_primary_level)
            and total_levels_from_state(state, p) >= levels)
        region.locations.append(victory)
        victory.place_locked_item(Item(VICTORY_EVENT_NAME, APItemClassification.progression, None, player))
        world.multiworld.completion_condition[player] = lambda state: state.has(VICTORY_EVENT_NAME, player)
        return
    # With the Advanced goal, Normal's Chaos gives the event that opens Advanced, and
    # Advanced's Chaos is the goal.
    chaos_events = [("", NORMAL_CHAOS_EVENT if world.adv_dungeons else VICTORY_EVENT_NAME)]
    if world.adv_dungeons:
        chaos_events.append((ADV_PREFIX, VICTORY_EVENT_NAME))
    for prefix, event in chaos_events:
        region = world.multiworld.get_region(prefix + LAST_BATTLE, player)
        victory = Location(player, f"{prefix}{LAST_BATTLE} - Chaos Defeated (event)", None, region)
        try:
            boss = world.multiworld.get_location(f"{prefix}{LAST_BATTLE} - Defeat Chaos", player)
            victory.access_rule = lambda state, loc=boss: loc.can_reach(state)
        except KeyError:
            pass  # boss locations off: reaching the region is the requirement
        region.locations.append(victory)
        victory.place_locked_item(Item(event, APItemClassification.progression, None, player))
    world.multiworld.completion_condition[player] = lambda state: state.has(VICTORY_EVENT_NAME, player)


# Areas NOT needed for "Collect All Monster Cards": no monsters, or every
# monster there also lives elsewhere (Ipa's Palace Shop; the Colosseum isn't
# a bestiary location). Every other area is the only home of at least one
# monster (research repo bestiary_locations.tsv).
NO_MONSTER_AREAS = ("The First Battle", "Klantol", "Temple of Light", "Royal Colosseum", "Ipa's Palace Shop")


def set_quest_rules(world, player: int, enabled_groups: set[str], card_areas=None, zavi_areas=None):
    """Quest rules beyond "can reach the quest's region":
      * Zavi's Card Quest steps are sequential -- step N also needs step N-1;
      * Collect All Monster Cards needs every monster area reachable.
    card_areas: with the global enemy shuffle, a list of area sets, one per
    species: some area of EACH set must be reachable (enemy_shuffle).
    zavi_areas: same shuffle, {Zavi step: areas its monster spawns in}; the
    step also needs one of them reachable."""
    from .data.dungeons import SIDE_QUESTS
    from .locations import quest_location_name
    # The short goal leaves out the later steps, and has no Collect All Monster Cards.
    here = {loc.name for loc in world.multiworld.get_locations(player)}
    regions = {name for name, _d in seed_regions(world)}
    # Advanced mode has its own Zavi and its own card quest, with its own monsters' areas.
    for prefix in ("", ADV_PREFIX) if world.adv_dungeons else ("",):
        if "zavi_card_quest" in enabled_groups:
            steps = [q for q in SIDE_QUESTS
                     if q.group == "zavi_card_quest" and prefix + quest_location_name(q.name) in here]
            for i, cur in enumerate(steps):
                loc = world.multiworld.get_location(prefix + quest_location_name(cur.name), player)
                prev_loc = world.multiworld.get_location(
                    prefix + quest_location_name(steps[i - 1].name), player) if i else None
                areas = (zavi_areas or {}).get(cur.name)
                areas = areas and [prefix + a for a in areas if prefix + a in regions]
                loc.access_rule = lambda state, pl=prev_loc, a=areas, p=player: (
                    (pl is None or pl.can_reach(state))
                    and (a is None or any(state.can_reach_region(r, p) for r in a)))
        if "collect_all_monster_cards" in enabled_groups and not world.short_goal():
            loc = world.multiworld.get_location(prefix + quest_location_name("Collect All Monster Cards"), player)
            if card_areas is None:
                areas = [prefix + d.name for d in DUNGEONS if d.name not in NO_MONSTER_AREAS]
                loc.access_rule = lambda state, a=areas, p=player: all(state.can_reach_region(r, p) for r in a)
            else:
                sets = [[prefix + r for r in s] for s in card_areas]
                loc.access_rule = lambda state, sets=sets, p=player: all(
                    any(state.can_reach_region(r, p) for r in s) for s in sets)
