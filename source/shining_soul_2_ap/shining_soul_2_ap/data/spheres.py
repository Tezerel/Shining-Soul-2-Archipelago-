"""
Sphere design data.

"Sphere" here means a designed progression tier (not to be confused with
AP's own automatic BFS-reachability "sphere" concept, though the two are
meant to align: each sphere's dungeons should only become logically
reachable once that sphere's requirements are met).

required_primary_level / required_char_level are gates for ENTERING this
sphere's dungeons -- required_char_level is enforced via how many "Level
Up" items have been collected (character starts at level 1, each item is
+1 level), and required_primary_level via how many copies of the player's
primary skill item have been collected (level 1 is precollected, so N
copies = level N+1).

Sphere 4's skill design differs from 1-3: instead of a dedicated primary-
skill item plus a separate non-primary pool, it uses one flexible pool
(flexible_skill_count items that can land on ANY skill, primary or not).
"""
from dataclasses import dataclass, field


MAX_LEVEL_PERCENT = 200   # of the option level_up_percentage


def scaled_levels(levels: int, percent: int) -> int:
    """That many levels from Level Ups at 100% -> at this level_up_percentage."""
    return levels * percent // 100


@dataclass
class Sphere:
    number: int
    required_primary_level: int
    required_char_level: int
    mandatory_dungeons: list[str]
    optional_dungeons: list[str]
    consumables: list[str]
    level_up_range: tuple[int, int]  # inclusive target character level range granted in this sphere
    primary_skill_target_level: int | None  # the level a dedicated item in this sphere brings primary to
    other_skill_count: int  # dedicated non-primary skill-level items placed in this sphere
    other_skill_max_level: int  # cap any single non-primary skill should reach within this sphere
    flexible_skill_count: int = 0  # sphere 4 only -- items that may land on ANY skill
    flexible_skill_max_level: int = 0
    filler_gold_amount: int = 0  # the Gold denomination used as filler in this sphere
    filler_materials: list = field(default_factory=list)  # rare crafting-material filler for this sphere
    colosseum_rank_count: int = 0  # how many of the 10 progressive Colosseum items live in this sphere

    def level_up_count(self, percent: int = 100) -> int:
        """Levels this sphere's Level Ups give, with the option level_up_percentage."""
        start, end = self.level_up_range
        return scaled_levels(end - 1, percent) - scaled_levels(start - 2, percent)

    def levels_needed(self, percent: int = 100) -> int:
        """Levels from Level Ups needed for entering. Scaled like the items, so logic stays the same."""
        return max(0, scaled_levels(self.required_char_level - 1, percent))


SPHERES: list[Sphere] = [
    Sphere(
        number=1,
        required_primary_level=1, required_char_level=1,  # no requirement -- always available
        mandatory_dungeons=["Goblin Fort", "Giant's Graveyard", "Wizari's Palace"],
        optional_dungeons=["Grandma Colita's Well"],
        consumables=["Herb", "Cake", "Candy", "Apple", "Banana", "Antidote", "Grenade"],
        level_up_range=(2, 17),
        primary_skill_target_level=2,
        other_skill_count=6, other_skill_max_level=2,
        filler_gold_amount=40, filler_materials=["Bone", "Scale"],
        colosseum_rank_count=3,
    ),
    Sphere(
        number=2,
        required_primary_level=2, required_char_level=14,
        mandatory_dungeons=["Fairy Spring", "Robert's Pirate Ship", "Driazhek Desert"],
        optional_dungeons=["Ipa's Palace Shop", "Unknown Derelict"],
        consumables=["Healing Drop", "Watermelon", "Mushroom", "Rice Ball", "Goddess Tear", "Angel Wing", "Bomb"],
        level_up_range=(18, 30),
        primary_skill_target_level=3,
        other_skill_count=5, other_skill_max_level=3,
        filler_gold_amount=200, filler_materials=["Mithril"],
        colosseum_rank_count=3,
    ),
    Sphere(
        number=3,
        required_primary_level=3, required_char_level=24,
        mandatory_dungeons=["Koldazhek Cave", "Demons' Tower"],
        optional_dungeons=["Beast Mountain", "Mushroom Forest"],
        consumables=["Chocolate", "Tuna", "Squid", "Egg", "Cucumber", "Valuing Scroll", "Ray of Hope"],
        level_up_range=(31, 40),
        primary_skill_target_level=4,
        other_skill_count=3, other_skill_max_level=4,
        filler_gold_amount=500, filler_materials=["Dark Matter"],
        colosseum_rank_count=2,
    ),
    Sphere(
        number=4,
        required_primary_level=4, required_char_level=34,
        mandatory_dungeons=["Hottazhek Volcano", "Chaos Castle"],
        optional_dungeons=["Underground Labyrinth", "Forgotten Dungeon", "Ancient Ruins of Heroes"],
        consumables=["Healing Water", "Matsutake", "Box of Rice", "Shiitake", "Special Sushi", "Chige"],
        level_up_range=(41, 50),
        primary_skill_target_level=None,  # no dedicated item this sphere -- folded into the flexible pool
        other_skill_count=0, other_skill_max_level=0,
        flexible_skill_count=4, flexible_skill_max_level=5,
        filler_gold_amount=1200, filler_materials=["Orihalcon"],
        colosseum_rank_count=2,
    ),
]

# The Advanced part of the "Chaos in Advanced" goal (user, 2026-12-17: "everything
# from Normal x2"). After Normal's Chaos the player goes on in Advanced mode, where
# every dungeon, chest, boss and quest is there again with its own progress. Its
# regions and checks carry ADV_PREFIX; its spheres are 5-8, Normal's 1-4 again:
# the same dungeons, and 49 more levels on top of Normal's, so the player stays at
# about half the monsters' level, as in Normal (Advanced monsters are about 90
# levels higher: Goblin 4 -> 94). Primary skill 4 to 7.
ADV_PREFIX = "Advanced: "
NORMAL_LEVEL_UPS = 49   # sum of SPHERES' level_up_count(): Normal's levels


def advanced_name(name: str) -> str:
    return ADV_PREFIX + name


def _advanced_sphere(normal: Sphere, primary: int, target: int | None, other_max: int, flex_max: int) -> Sphere:
    start, end = normal.level_up_range
    return Sphere(
        number=normal.number + 4,
        required_primary_level=primary,
        required_char_level=normal.required_char_level + NORMAL_LEVEL_UPS,
        mandatory_dungeons=[advanced_name(d) for d in normal.mandatory_dungeons],
        optional_dungeons=[advanced_name(d) for d in normal.optional_dungeons],
        consumables=list(SPHERES[3].consumables),
        level_up_range=(start + NORMAL_LEVEL_UPS, end + NORMAL_LEVEL_UPS),
        primary_skill_target_level=target,
        other_skill_count=normal.other_skill_count, other_skill_max_level=other_max,
        flexible_skill_count=normal.flexible_skill_count, flexible_skill_max_level=flex_max,
        filler_gold_amount=2000, filler_materials=["Mithril", "Dark Matter", "Orihalcon"],
        colosseum_rank_count=normal.colosseum_rank_count,
    )


ADVANCED_SPHERES: list[Sphere] = [
    _advanced_sphere(SPHERES[0], primary=4, target=5, other_max=5, flex_max=0),
    _advanced_sphere(SPHERES[1], primary=5, target=6, other_max=6, flex_max=0),
    _advanced_sphere(SPHERES[2], primary=6, target=7, other_max=7, flex_max=0),
    _advanced_sphere(SPHERES[3], primary=7, target=None, other_max=0, flex_max=7),
]

# Dungeon name -> sphere number, derived from the lists above.
DUNGEON_TO_SPHERE: dict[str, int] = {}
for _sphere in SPHERES + ADVANCED_SPHERES:
    for _dungeon_name in _sphere.mandatory_dungeons + _sphere.optional_dungeons:
        DUNGEON_TO_SPHERE[_dungeon_name] = _sphere.number


# The short goal (options.Goal): the game ends with the first sphere, whose last dungeon is Wizari's Palace.
SHORT_GOAL_DUNGEON = "Wizari's Palace"
SHORT_GOAL_COLOSSEUM_RANKS = SPHERES[0].colosseum_rank_count
SHORT_GOAL_DUNGEONS = {"The First Battle", "Klantol", "Royal Colosseum",
                       *SPHERES[0].mandatory_dungeons, *SPHERES[0].optional_dungeons}


def fill_group_for_dungeon(dungeon_name: str) -> int | None:
    """Which sphere's location/filler budget this dungeon's locations count
    toward -- including dungeons that aren't sphere-tagged in DUNGEON_TO_SPHERE
    (Klantol and Royal Colosseum fold into Sphere 1, since that's where their
    own Location Unlock items get bootstrapped; The Last Battle folds into
    Sphere 4, since it's only reachable once Sphere 4 is already open).
    Returns None for anything with no locations to place (Temple of Light).
    Advanced regions go to the Advanced sphere 4 higher."""
    if dungeon_name.startswith(ADV_PREFIX):
        group = fill_group_for_dungeon(dungeon_name[len(ADV_PREFIX):])
        return None if group is None else group + 4
    if dungeon_name in DUNGEON_TO_SPHERE:
        return DUNGEON_TO_SPHERE[dungeon_name]
    if dungeon_name == "The Last Battle / Chaos' Domain":
        return 4
    if dungeon_name in ("Klantol", "Royal Colosseum"):
        return 1
    return None


def unlock_item_target_sphere(dungeon_name: str) -> int:
    """Which sphere's own locations should hold this dungeon's Location
    Unlock item, so the key is guaranteed reachable before it's needed.
    Sphere 1 dungeons (and Royal Colosseum) target Sphere 1 itself, since
    Goblin Fort -- unconditionally open, Sphere 1's bootstrap dungeon --
    lives there and can hold them without circularity. The Last Battle's
    key targets Sphere 4, since Sphere 4 is already open by the time it's
    needed. Advanced ones the same, 4 higher."""
    if dungeon_name.startswith(ADV_PREFIX):
        return unlock_item_target_sphere(dungeon_name[len(ADV_PREFIX):]) + 4
    if dungeon_name == "The Last Battle / Chaos' Domain":
        return 4
    group = fill_group_for_dungeon(dungeon_name)
    if group is None:
        return 1
    return max(1, group - 1)


TOTAL_LEVEL_UP_ITEMS = sum(s.level_up_count() for s in SPHERES)  # 49 (level 2 through 50)
TOTAL_DEDICATED_PRIMARY_ITEMS = sum(1 for s in SPHERES if s.primary_skill_target_level is not None)  # 3
TOTAL_DEDICATED_OTHER_SKILL_ITEMS = sum(s.other_skill_count for s in SPHERES)  # 14
TOTAL_FLEXIBLE_SKILL_ITEMS = sum(s.flexible_skill_count for s in SPHERES)  # 4
