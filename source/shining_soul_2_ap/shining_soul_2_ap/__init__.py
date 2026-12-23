"""
Shining Soul 2 Archipelago World.

Built and tested against Archipelago 0.6.2. Archipelago itself places all
items, across every game in the multiworld; this world only supplies the
items, the locations and the rules. The runtime side is client.py and
client_logic.py.
"""
import logging
import typing

from BaseClasses import Region, Entrance, Location, Item, ItemClassification as APItemClassification, Tutorial
from Options import OptionError
from worlds.AutoWorld import World, WebWorld

from . import client  # noqa: F401 -- registers ShiningSoul2Client; see client.py's own docstring for its (large) TODO list
from .options import ShiningSoul2Options
from .items import (
    ItemDef, ItemClassification, skill_item_name, location_unlock_item_name,
    LEVEL_UP_ITEM_NAMES, COLOSSEUM_PROGRESSIVE_ITEM, ADVANCED_COLOSSEUM_ITEM, TRAP_ITEMS,
    build_skill_items_for_spheres, build_advanced_location_unlock_items,
    build_location_unlock_items, build_colosseum_items_for_sphere, build_level_up_items_for_sphere,
    build_filler_items_for_sphere, compute_sphere_filler_counts,
)
from .locations import build_locations, build_advanced_locations, colosseum_location_name, LocationDef
from .rules import (
    set_dungeon_unlock_rules, set_sphere_gating_rules, set_final_battle_rule,
    set_win_condition, place_dungeon_cleared_events, set_colosseum_rules, set_quest_rules,
)
from .id_assignment import ITEM_NAME_TO_ID, LOCATION_NAME_TO_ID, ITEM_ID_BASE
from .data.skills import CLASSES, CLASS_IDS, CLASS_NAMES_BY_ID, core_skill_candidates
from .data.dungeons import DUNGEONS, OPTIONAL_QUEST_GROUPS, REPEAT_BOSS_LOCATIONS, SIDE_QUESTS
from .data.spheres import DUNGEON_TO_SPHERE
from .boss_shuffle import OWN_ROOM, ROOM_BY_DUNGEON, plan_arenas, plan_boss_shuffle
from .side_boss_shuffle import SIDE_BY_BOSS, plan_side_bosses
from .enemy_shuffle import plan_shuffle, species_placement
from .dungeon_order import in_play_order, plan_order, sphere_number
from .room_shuffle import (check_regions, dungeon_now, moved, plan_final_arenas, plan_mid_arenas, plan_rooms,
                           spoiler_lines, spot_levels)
from .rom import ShiningSoul2Settings, write_patch, PATCH_SUFFIX
from .data.spheres import (SPHERES, ADVANCED_SPHERES, ADV_PREFIX, SHORT_GOAL_COLOSSEUM_RANKS, SHORT_GOAL_DUNGEONS,
                           fill_group_for_dungeon, unlock_item_target_sphere)


CLASSIFICATION_MAP = {
    ItemClassification.PROGRESSION: APItemClassification.progression,
    ItemClassification.USEFUL: APItemClassification.useful,
    ItemClassification.FILLER: APItemClassification.filler,
    ItemClassification.TRAP: APItemClassification.trap,
}


class ShiningSoul2Web(WebWorld):
    tutorials = [Tutorial(
        "Multiworld Setup Guide",
        "A guide to setting up Shining Soul 2 for Archipelago multiworld games.",
        "English",
        "setup_en.md",
        "setup/en",
        ["Tezerel"],
    )]


# QUESTS_AND_CHESTS_ALWAYS_ON: quest and chest locations are not optional.
# The sphere-restrictive fill needs both (tools/ap_stress.py grid run on
# 2026-10-12: 64/64 seeds OK with both on, 0/16 for every combo with either
# off -- chests hold each sphere's own Level Ups/skills, the Klantol quests
# hold the early Location Unlocks). The include_quest_locations /
# include_chest_locations options were removed. Boss locations are always on too since 0.1.12 (user); the
# colosseum stays optional.


class ShiningSoul2World(World):
    """Shining Soul 2 (GBA) Archipelago world."""
    game = "Shining Soul 2"
    options_dataclass = ShiningSoul2Options
    options: ShiningSoul2Options
    settings: typing.ClassVar[ShiningSoul2Settings]
    web = ShiningSoul2Web()

    # TODO: ITEM_ID_BASE/LOCATION_ID_BASE (in id_assignment.py) are
    # placeholders -- must be checked against other registered Archipelago
    # worlds' ID ranges before this world is ever shared, which isn't
    # verifiable in this sandbox (no registry access).
    base_id = ITEM_ID_BASE

    item_name_to_id: dict[str, int] = ITEM_NAME_TO_ID
    location_name_to_id: dict[str, int] = LOCATION_NAME_TO_ID

    # Populated in generate_early per-player.
    chosen_class: str
    primary_skill_name: str

    # Populated in create_items -- sphere-grouped item names (not Item
    # objects) of each sphere's share of the pool (which locations
    # they end up in is up to Archipelago).
    skill_items_by_sphere: dict[int, list[ItemDef]]
    level_up_items_by_sphere: dict[int, list[ItemDef]]
    filler_items_by_sphere: dict[int, list[ItemDef]]
    colosseum_items_by_sphere: dict[int, list[ItemDef]]

    # Built up in create_items, consulted by create_item -- fixes an
    # earlier bug where every item was created with a hardcoded filler
    # classification regardless of its real ItemDef.classification.
    _item_classifications: dict[str, APItemClassification]

    def generate_early(self) -> None:
        # Class selection: randomized (rolled here at generation time) if
        # class_randomization is on; otherwise taken directly from the
        # player's starting_class YAML choice. Either way the client makes a
        # New Game start as this class (class_id in fill_slot_data).
        if self.options.class_randomization:
            self.chosen_class = self.random.choice(CLASSES)
        else:
            self.chosen_class = CLASS_NAMES_BY_ID[self.options.starting_class.value]

        # Main skill: the one the player set, or a random one of the class's.
        extended = bool(self.options.expanded_core_spells)
        candidates = [skill.name for skill in core_skill_candidates(self.chosen_class, extended)]
        wanted = self.options.main_skill.current_key
        if wanted == "do_not_set" or self.options.class_randomization:
            self.primary_skill_name = self.random.choice(candidates)
        else:
            by_key = {name.lower().replace(" ", "_"): name for name in candidates}
            if wanted not in by_key:
                extra = {s.name.lower().replace(" ", "_") for s in core_skill_candidates(self.chosen_class, True)}
                hint = (" Turn on expanded_core_spells (Extended Spellbook) for it." if wanted in extra
                        else f" Choose one of these, or do_not_set: {', '.join(by_key)}.")
                raise OptionError(f"Shining Soul 2 ({self.player_name}): main_skill can't be {wanted} "
                                  f"for the class {self.chosen_class}.{hint}")
            self.primary_skill_name = by_key[wanted]
        self.create_start_inventory()
        # The card quests are off with the two randomizers (user, 2026-12-17):
        # a kind of monster can vanish there, or turn up somewhere else.
        if self.options.enemy_shuffle.value in (3, 4):
            for name in ("zavi_card_quest", "collect_all_monster_cards"):
                if getattr(self.options, name).value:
                    logging.warning(f"Shining Soul 2 ({self.player_name}): {name} is turned off, "
                                    f"because Enemy Shuffle is a randomizer.")
                    getattr(self.options, name).value = 0
        # {slot: room} of the room shuffle, empty when off (room_shuffle.py). Before the
        # enemy shuffle: a spot's level depends on where its room is.
        self.rooms = plan_rooms(self.random, self.options.room_shuffle == "with_side_areas") if self.options.room_shuffle else {}
        # {main dungeon: the one whose place it takes}, empty when off (dungeon_order.py).
        if self.options.dungeon_order_shuffle and self.short_goal():
            logging.warning(f"Shining Soul 2 ({self.player_name}): dungeon_order_shuffle is turned off, "
                            f"because the short goal only has the first three dungeons.")
            self.options.dungeon_order_shuffle.value = 0
        self.dungeon_order = plan_order(self.random) if self.options.dungeon_order_shuffle else {}
        self.plan_enemy_shuffle()
        # {dungeon: home dungeon of its final boss}, empty when off. No logic
        # changes: a dungeon's boss checks stay with the dungeon.
        self.boss_placement = plan_boss_shuffle(self.random) if self.options.boss_shuffle else {}
        # {original boss of the place: boss there now}, the same for mid and side bosses.
        self.side_placement = plan_side_bosses(self.random) if self.options.boss_shuffle else {}
        # Which arena a mini boss or final boss is fought in: the room shuffle deals
        # those out too, each kind among its own. Empty: the boss shuffle's usual arenas.
        self.mid_arenas, self.final_arenas = {}, {}
        if self.rooms:
            self.mid_arenas = plan_mid_arenas(self.random, dragon=bool(self.options.boss_shuffle))
            self.final_arenas = plan_final_arenas(self.random, self.bosses_at_home() | self.boss_placement)
        for place, boss in self.side_placement.items():
            if boss == "Captain Robert":   # beating him twice is a check: it follows him
                self.quest_regions[REPEAT_BOSS_LOCATIONS[0][0]] = SIDE_BY_BOSS[place].dungeon

    @staticmethod
    def bosses_at_home() -> dict[str, str]:
        return {dungeon: dungeon for dungeon in ROOM_BY_DUNGEON}

    def short_goal(self) -> bool:
        return self.options.goal == "wizari"

    def advanced_goal(self) -> bool:
        """Chaos in Normal, then all of Advanced mode, up to its Chaos."""
        return self.options.goal == "advanced_chaos"

    def seed_locations(self) -> list[LocationDef]:
        """Every check of this seed. The short goal keeps only the first sphere's."""
        locations = build_locations(
            include_chests=True,  # always on -- see QUESTS_AND_CHESTS_ALWAYS_ON
            include_bosses=True,  # always on since 0.1.12 (user)
            include_quests=True,  # always on -- see QUESTS_AND_CHESTS_ALWAYS_ON
            include_colosseum=bool(self.options.include_colosseum_locations),
            optional_quests=self.enabled_quest_groups(),
            quest_regions=self.quest_regions,
            boss_shuffle=bool(self.options.boss_shuffle),
        )
        if self.short_goal():
            late_ranks = {colosseum_location_name(n) for n in range(SHORT_GOAL_COLOSSEUM_RANKS + 1, 11)}
            locations = [loc for loc in locations if loc.dungeon in SHORT_GOAL_DUNGEONS and loc.name not in late_ranks]
        if self.advanced_goal():
            locations += build_advanced_locations(
                include_bosses=True,  # always on since 0.1.12 (user)
                include_colosseum=bool(self.options.include_colosseum_locations),
                optional_quests=self.enabled_quest_groups(),
                quest_regions=self.quest_regions,
                boss_shuffle=bool(self.options.boss_shuffle),
            )
        return locations

    def create_regions(self) -> None:
        player = self.player
        # The dungeons that exist in this seed (rules.py goes by these too).
        self.dungeons = [d for d in DUNGEONS if not self.short_goal() or d.name in SHORT_GOAL_DUNGEONS
                         and (d.name != "Royal Colosseum" or self.options.include_colosseum_locations)]
        # The same in Advanced mode (goal advanced_chaos); its tutorial isn't played again.
        self.adv_dungeons = [d for d in DUNGEONS if d.name != "The First Battle"] if self.advanced_goal() else []
        menu = Region("Menu", player, self.multiworld)
        self.multiworld.regions.append(menu)

        dungeon_regions = {}
        for name in [d.name for d in self.dungeons] + [ADV_PREFIX + d.name for d in self.adv_dungeons]:
            region = Region(name, player, self.multiworld)
            self.multiworld.regions.append(region)
            dungeon_regions[name] = region

            entrance = Entrance(player, f"To {name}", menu)
            menu.exits.append(entrance)
            entrance.connect(region)

        # Populate real Location objects onto their dungeon regions (fixed
        # from an earlier draft that only appended name strings -- event
        # placement in rules.py needs real Locations to attach locked items to).
        for loc_def in self.seed_locations():
            region = dungeon_regions.get(loc_def.dungeon, menu)
            location = Location(player, loc_def.name, self.location_name_to_id.get(loc_def.name), region)
            region.locations.append(location)
        # These add event locations, which Archipelago wants done before set_rules.
        place_dungeon_cleared_events(self, self.player)
        set_win_condition(self, self.player)

    def create_items(self) -> None:
        item_defs: list[ItemDef] = []
        self._item_classifications = {}

        # One classification per item NAME, and the same name can be built
        # more than once with different classifications (e.g. the primary
        # skill is PROGRESSION as Sphere 1-3's dedicated copy but USEFUL when
        # it comes back through Sphere 4's flexible pool). The strongest one
        # must win -- an earlier "last write wins" version silently demoted
        # the primary skill to useful, which made every sphere-2+ entrance
        # unsatisfiable (found on the first real AP 0.6.2 generation).
        rank = {APItemClassification.filler: 0, APItemClassification.trap: 0, APItemClassification.useful: 1,
                APItemClassification.progression: 2}

        def _register(defs: list[ItemDef]):
            for d in defs:
                new = CLASSIFICATION_MAP[d.classification]
                old = self._item_classifications.get(d.name)
                if old is None or rank[new] > rank[old]:
                    self._item_classifications[d.name] = new
            return defs

        # Sphere-scoped items (skills + level ups) are built and tracked
        # per-sphere: that's how many of them a player needs by then.
        spheres = SPHERES[:1] if self.short_goal() else SPHERES
        if self.advanced_goal():
            spheres = SPHERES + ADVANCED_SPHERES   # skill levels go on from Normal's
        self.skill_items_by_sphere = build_skill_items_for_spheres(
            self.chosen_class, self.primary_skill_name, spheres,
            bugged_skill_in_pool=self.bugged_skill_in_pool(), random=self.random,
        )
        self.level_up_items_by_sphere = {
            sphere.number: build_level_up_items_for_sphere(sphere, self.level_percent()) for sphere in spheres
        }
        for sphere_defs in self.skill_items_by_sphere.values():
            item_defs += _register(sphere_defs)
        for sphere_defs in self.level_up_items_by_sphere.values():
            item_defs += _register(sphere_defs)

        # Colosseum rank items split 3/3/2/2 over the spheres
        # (Sphere.colosseum_rank_count).
        here = {location_unlock_item_name(d.name) for d in self.dungeons}
        item_defs += _register([d for d in build_location_unlock_items() if d.name in here])
        if self.advanced_goal():
            item_defs += _register(build_advanced_location_unlock_items())
        self.colosseum_items_by_sphere = {
            sphere.number: build_colosseum_items_for_sphere(sphere) if self.options.include_colosseum_locations else []
            for sphere in spheres
        }
        for sphere_defs in self.colosseum_items_by_sphere.values():
            item_defs += _register(sphere_defs)

        # Filler counts are computed exactly per sphere -- whatever's left
        # in that sphere's locations once skill/Level Up/unlock/Colosseum
        # items and Cleared events have claimed their share (see
        # items.compute_sphere_filler_counts). Replaces the old flat
        # hardcoded count=50, which undercounted badly (real total needed
        # is ~108-110 depending on class).
        filler_counts = compute_sphere_filler_counts(
            self.chosen_class, self.primary_skill_name,
            bugged_skill_in_pool=self.bugged_skill_in_pool(),
            include_chests=True,  # always on -- see QUESTS_AND_CHESTS_ALWAYS_ON
            include_bosses=True,  # always on since 0.1.12 (user)
            include_quests=True,  # always on -- see QUESTS_AND_CHESTS_ALWAYS_ON
            include_colosseum=bool(self.options.include_colosseum_locations),
            optional_quests=self.enabled_quest_groups(),
            quest_regions=self.quest_regions,
            boss_shuffle=bool(self.options.boss_shuffle),
            level_percent=self.level_percent(),
        )
        if self.short_goal():   # one sphere: everything that isn't taken yet
            filler_counts = {1: len(self.seed_locations()) - sum(d.quantity for d in item_defs)}
        if self.advanced_goal():
            filler_counts.update(self.advanced_filler_counts())
        self.filler_items_by_sphere = {
            sphere.number: self.add_traps(build_filler_items_for_sphere(sphere, filler_counts[sphere.number]))
            for sphere in spheres
        }
        for sphere_defs in self.filler_items_by_sphere.values():
            item_defs += _register(sphere_defs)

        for item_def in item_defs:
            for _ in range(item_def.quantity):
                self.multiworld.itempool.append(self.create_item(item_def.name))

    def level_percent(self) -> int:
        return self.options.level_up_percentage.value

    def advanced_filler_counts(self) -> dict[int, int]:
        """Filler per Advanced sphere (5-8): its locations, less the items that
        belong to it, like items.compute_sphere_filler_counts does for Normal."""
        counts = {s.number: 0 for s in ADVANCED_SPHERES}
        for loc in self.seed_locations():
            group = fill_group_for_dungeon(loc.dungeon)
            if group in counts:
                counts[group] += 1
        for number in counts:
            counts[number] -= sum(d.quantity for d in self.skill_items_by_sphere[number])
            counts[number] -= sum(d.quantity for d in self.level_up_items_by_sphere[number])
            counts[number] -= sum(d.quantity for d in self.colosseum_items_by_sphere[number])
        for d in build_advanced_location_unlock_items():
            counts[unlock_item_target_sphere(ADV_PREFIX + d.name.split(": ", 1)[1])] -= 1
        if min(counts.values()) < 0:
            raise ValueError(f"Advanced spheres have more items than locations: {counts}")
        return counts

    def add_traps(self, filler: list[ItemDef]) -> list[ItemDef]:
        """Turn trap_percentage % of the filler into random traps."""
        chance = self.options.trap_percentage.value
        if not chance:
            return filler
        out = []
        for name in (d.name for d in filler for _ in range(d.quantity)):
            if self.random.randrange(100) < chance:
                out.append(ItemDef(self.random.choice(TRAP_ITEMS), ItemClassification.TRAP))
            else:
                out.append(ItemDef(name, ItemClassification.FILLER))
        return out

    def get_filler_item_name(self) -> str:
        """For items Archipelago itself has to add. Its default could pick any item, also a progression one."""
        return self.random.choice(SPHERES[0].consumables)

    def create_item(self, name: str) -> Item:
        # AP creates start_inventory items after generate_early but BEFORE
        # create_items (Main.py), so the map built in create_items may not
        # exist yet -- fall back to classifying by name (same rules as
        # items.py). Found by the first end-to-end test with a start inventory.
        known = getattr(self, "_item_classifications", None) or {}
        classification = known.get(name) or self._classify_by_name(name)
        return Item(name, classification, self.item_name_to_id.get(name), self.player)

    def _classify_by_name(self, name: str) -> APItemClassification:
        if name in LEVEL_UP_ITEM_NAMES.values() or name.startswith(("Location Unlock: ", "Advanced Location Unlock: ")) \
                or name in (COLOSSEUM_PROGRESSIVE_ITEM, ADVANCED_COLOSSEUM_ITEM):
            return APItemClassification.progression
        if name in TRAP_ITEMS:
            return APItemClassification.trap
        if name.endswith(" Skill"):
            primary = skill_item_name(self.chosen_class, self.primary_skill_name) \
                if hasattr(self, "primary_skill_name") else None
            return APItemClassification.progression if name == primary else APItemClassification.useful
        return APItemClassification.filler

    def plan_enemy_shuffle(self) -> None:
        """Decide the enemy shuffle (enemy_shuffle.py) and where, with that and
        the room shuffle, the card quests' monsters now live: each Zavi step moves to the earliest-sphere
        dungeon its monster spawns in, and Collect All Monster Cards needs one
        area per species."""
        mode = {2: "shuffle", 3: "randomizer", 4: "group"}.get(self.options.enemy_shuffle.value)
        # With the room or dungeon order shuffle monsters are always scaled: a late room can come early.
        self.spot_levels = spot_levels(self.rooms, self.dungeon_order)
        self.enemy_changes = plan_shuffle(mode, self.random, self.scale_enemies(), self.spot_levels) if mode else {}
        self.quest_regions = check_regions(self.rooms)   # chests in rooms that are in another dungeon now
        self.card_areas = None
        self.zavi_areas = None
        if not mode and not self.rooms and not self.dungeon_order:
            return
        where = species_placement(self.enemy_changes, dungeon_now(self.rooms))
        order = {d.name: i for i, d in enumerate(DUNGEONS)}

        def rank(a):
            return sphere_number(self.dungeon_order, a) or 99, order.get(a, 99)
        # Zavi's steps are sequential, so a step's location must not sit in an
        # earlier sphere than the step before it (the sphere fill would put an
        # early item behind a late requirement; found by the stress test).
        # Each step goes to the earliest area of its monster that is not
        # earlier than the previous step's area (or stays in that area), and
        # also needs some area of its monster reachable (rules.set_quest_rules).
        zavi_ids = {"Goblin Cards": 0x06, "Gizmo Cards": 0x2D, "Viking Cards": 0x4B,
                    "Yeti Cards": 0x63, "Cerberus Cards": 0x79}
        self.zavi_areas = {}
        prev = None
        for quest in SIDE_QUESTS:
            if quest.group != "zavi_card_quest":
                continue
            areas = sorted(where.get(zavi_ids[quest.name.split(" - ")[1]], set()), key=rank)
            if not areas:
                continue
            later = [a for a in areas if prev is None or rank(a)[0] >= rank(prev)[0]]
            region = later[0] if later else prev
            self.quest_regions[quest.name] = region
            self.zavi_areas[quest.name] = areas
            prev = region
        self.card_areas = [sorted(a) for a in where.values() if a]

    def scale_enemies(self) -> bool:
        return bool(self.options.enemy_scaling or self.rooms or self.dungeon_order)

    def bugged_skill_in_pool(self) -> bool:
        """Whether the chosen class's bugged skill (Warrior Counter, Brawler
        Evade) goes in the pool: always when the patch fixes it, otherwise by
        the class's own option. Each class has at most one."""
        option = {"Warrior": self.options.warrior_counter_in_pool,
                  "Brawler": self.options.brawler_evade_in_pool}.get(self.chosen_class)
        return bool(option) or bool(self.options.skill_fixes)

    def enabled_quest_groups(self) -> set[str]:
        """Optional quest groups turned on (data.dungeons.OPTIONAL_QUEST_GROUPS)."""
        return {g for g in OPTIONAL_QUEST_GROUPS if getattr(self.options, g)}

    def set_rules(self) -> None:
        set_dungeon_unlock_rules(self, self.player)
        set_sphere_gating_rules(self, self.player, self.chosen_class, self.primary_skill_name)
        set_final_battle_rule(self, self.player)
        set_colosseum_rules(self, self.player, bool(self.options.include_colosseum_locations),
                            self.chosen_class, self.primary_skill_name)
        set_quest_rules(self, self.player, self.enabled_quest_groups(), self.card_areas, self.zavi_areas)

    # There is no pre_fill: Archipelago places every item, so items can go to
    # any game (user's decision, 2026-12-15). An earlier version placed all of
    # them sphere by sphere in our own locations, so nothing ever left our world.

    def fill_slot_data(self) -> dict:
        """Data handed to the runtime client (not yet built -- see project
        notes on the BizHawkClient). The client makes every New Game start
        as class_id. class_randomization is informational."""
        return {
            "chosen_class": self.chosen_class,
            "class_id": CLASS_IDS[self.chosen_class],
            "class_randomization": bool(self.options.class_randomization),
            "primary_skill_name": self.primary_skill_name,
            # False: Level Up items are direct grants; True: they raise a
            # level cap the player farms up to (see client.py gap #5).
            "exp_farm": bool(self.options.exp_farm),
            # For the tracker: the levels a dungeon asks for grow with the Level Ups.
            "level_percent": self.level_percent(),
            # The main dungeons from first to last, and each one's sphere (for the tracker). Empty: the usual order.
            "dungeon_order": in_play_order(self.dungeon_order),
            "dungeon_spheres": {d: sphere_number(self.dungeon_order, d) for d in self.dungeon_order},
            "goal": self.options.goal.current_key,
            "death_link": bool(self.options.death_link),
            "on_screen_messages": bool(self.options.on_screen_messages),
            # True: the client opens Colosseum ranks by rank items. False: the game's own order.
            "colosseum_ranks": bool(self.options.include_colosseum_locations),
            "skill_fixes": bool(self.options.skill_fixes),
            "enemy_shuffle": self.options.enemy_shuffle.value,
            "enemy_scaling": bool(self.scale_enemies() and (self.enemy_changes or self.rooms)),
            # {dungeon: its final boss now}, empty when the shuffle is off.
            "boss_placement": {d: ROOM_BY_DUNGEON[home].boss for d, home in self.boss_placement.items()},
            "boss_arenas": self.final_arenas or plan_arenas(self.boss_placement),
            # [location, room, home location, home room] of every ordinary room that moved, from 1.
            # The client names chests by a room's home.
            "rooms": [[*slot, *room] for slot, room in moved(self.rooms).items()],
            # {original boss: [its dungeon, boss there now]} for mid-dungeon and side-area bosses.
            "side_boss_placement": {place: [SIDE_BY_BOSS[place].dungeon, boss]
                                    for place, boss in self.side_placement.items()},
            "boss_scaling": bool(self.options.boss_scaling and self.boss_placement),
            # For the tracker: checks the enemy/boss shuffles moved, and the logic of
            # the card quests with the global enemy shuffle (see rules.set_quest_rules).
            "quest_regions": self.quest_regions,
            "zavi_areas": self.zavi_areas or {},
            "card_areas": self._shortest_card_areas(),
        }

    def _shortest_card_areas(self) -> list[list[str]]:
        """card_areas without the sets that another set already implies."""
        sets = {frozenset(a) for a in self.card_areas or []}
        return sorted(sorted(s) for s in sets if not any(o < s for o in sets))

    def write_spoiler(self, spoiler_handle: typing.TextIO) -> None:
        if self.boss_placement:
            spoiler_handle.write(f"\n\nFinal bosses ({self.player_name}):\n\n")
            arenas = self.final_arenas or plan_arenas(self.boss_placement)
            for dungeon, home in self.boss_placement.items():
                where = "" if arenas[dungeon] == dungeon else f" (arena: {arenas[dungeon]})"
                spoiler_handle.write(f"{dungeon}: {ROOM_BY_DUNGEON[home].boss}{where}\n")
            pushed_out = [] if self.rooms else [d for d, arena in arenas.items() if arena in OWN_ROOM and d != arena]
            if pushed_out:
                spoiler_handle.write(f"Usual arena not used by its own dungeon: {', '.join(pushed_out)}\n")
            spoiler_handle.write(f"\nMid-dungeon and side-area bosses ({self.player_name}):\n\n")
            for place, boss in self.side_placement.items():
                spoiler_handle.write(f"{SIDE_BY_BOSS[place].dungeon}, instead of {place}: {boss}\n")
        if self.dungeon_order:
            spoiler_handle.write(f"\n\nDungeon order ({self.player_name}):\n\n")
            for number, dungeon in enumerate(in_play_order(self.dungeon_order), 1):
                spoiler_handle.write(f"{number}: {dungeon}\n")
        if self.rooms:
            spoiler_handle.write(f"\n\nRooms ({self.player_name}):\n\n")
            spoiler_handle.write("\n".join(spoiler_lines(self.rooms, self.mid_arenas, self.final_arenas)) + "\n")

    def generate_output(self, output_directory: str) -> None:
        """Only seeds that change the ROM (skill fixes, enemy, boss or room shuffle) get a .apss2."""
        if not (self.enemy_changes or self.boss_placement or self.rooms or self.dungeon_order or self.options.skill_fixes):
            return
        import os
        path = os.path.join(output_directory, f"{self.multiworld.get_out_file_name_base(self.player)}{PATCH_SUFFIX}")
        write_patch(self, path)

    def create_start_inventory(self):
        """The player's chosen primary skill starts at level 1, granted
        narratively right after the tutorial fight (precollected, not a
        placed multiworld check). NOT an AP hook -- called from the end of
        generate_early (an earlier version was never called at all, found by
        the first end-to-end test). The precollected copy counts in
        CollectionState, so rules.py asks for required_primary_level copies."""
        self.multiworld.push_precollected(
            self.create_item(skill_item_name(self.chosen_class, self.primary_skill_name)))
