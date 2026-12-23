"""
Dungeon/region data.

All chest data below is now genuinely confirmed per-area (sourced from
RPGClassics + two GameFAQs walkthroughs, cross-checked and reconciled --
see the project's dungeon reference doc for full sourcing and discrepancy
notes). Nothing here is a placeholder anymore except where explicitly
marked EXCLUDED or FLAGGED below.

Exclusion rules applied throughout (decided in design discussion):
  - Multiplayer-only chests/puzzles are NOT checks.
  - A chest solo-achievable by only one specific class/weapon (and
    otherwise multiplayer-gated) is NOT a check.
  - Solo-achievable puzzles (bomb cubes, ellipse puzzles, mini-boss guards)
    ARE checks regardless of puzzle type.

Boss fight naming: repeat fights (Gillespie x3) are disambiguated by
overall fight order, not by dungeon, e.g. "Defeat Gillespie (1)".
No-boss dungeons use a "Clear" completion marker instead of a boss location.
Simultaneous multi-monster required fights (Forgotten Dungeon, Ancient
Ruins of Heroes, Underground Labyrinth, both Beast Mountain versions) are
represented as a single BossFight with a descriptive combined name.
"""
from dataclasses import dataclass, field


@dataclass
class ChestCounts:
    bronze: int = 0
    silver: int = 0
    gold: int = 0
    purple: int = 0

    def total(self) -> int:
        return self.bronze + self.silver + self.gold + self.purple


@dataclass
class BossFight:
    name: str
    fight_index: int | None = None  # overall fight order, for disambiguation (e.g. Gillespie)


@dataclass
class Dungeon:
    name: str
    required: bool  # mandatory for the main win condition (beat Chaos on Normal)
    bosses: list[BossFight] = field(default_factory=list)
    no_boss: bool = False  # uses a "Clear" location instead of boss defeats
    chests_by_area: dict[int, ChestCounts] = field(default_factory=dict)  # area number -> counts
    unlock_note: str = ""
    excluded_note: str = ""  # documents chests deliberately left out (multiplayer/class-restricted)


def total_chests(dungeon: "Dungeon") -> ChestCounts:
    total = ChestCounts()
    for counts in dungeon.chests_by_area.values():
        total.bronze += counts.bronze
        total.silver += counts.silver
        total.gold += counts.gold
        total.purple += counts.purple
    return total


# Full dungeon order, matching the confirmed design notes.
DUNGEONS: list[Dungeon] = [
    Dungeon("The First Battle", required=True, no_boss=True,
            unlock_note="Tutorial, always available"),
    Dungeon("Klantol", required=True, no_boss=True,
            unlock_note="Hub town, auto-unlocked; 2 secret side areas at castle entrance are NOT modeled as separate locations here"),
    Dungeon("Royal Colosseum", required=False, no_boss=True,
            unlock_note="Optional arena; ranks tracked separately via Royal Colosseum - Rank {N}, off by default. "
                        "Monster theme per rank: 1 Slimes, 2 Bats, 3 Rats, 4 Hobbits, 5 Vikings, 6 Worms, 7 Trolls, "
                        "8 Centaurs (reward includes Dungeon Map, unlocks Forgotten Dungeon), 9 Spirits, 10 Fairies "
                        "(clearing all 10 unlocks Ancient Ruins of Heroes)"),

    Dungeon("Goblin Fort", required=True,
            bosses=[BossFight("Colonel Gobovich")],
            chests_by_area={
                2: ChestCounts(bronze=1),
                3: ChestCounts(bronze=1),
                4: ChestCounts(bronze=1, silver=1),
                6: ChestCounts(bronze=2),
                7: ChestCounts(bronze=1),
            },
            unlock_note="Area 5 mid-fight: Captain Gully + Army Goblin/Hobgoblin drops Prison Key (needed for Wizari's Palace area 5)"),

    Dungeon("Grandma Colita's Well", required=False,
            bosses=[BossFight("Yellow Slime and Co.")],
            chests_by_area={
                3: ChestCounts(bronze=1),
                5: ChestCounts(silver=1),
            },
            unlock_note="Unlocked via grandma's quest in Klantol after Goblin Fort. Boss composition per RPGClassics "
                        "loosely matches 'Yellow Slime and Co.' description; worth reconciling exactly against gameplay"),

    Dungeon("Giant's Graveyard", required=True,
            bosses=[BossFight("Grove Giant")],
            chests_by_area={
                1: ChestCounts(bronze=1),
                2: ChestCounts(bronze=1, silver=1),
                3: ChestCounts(bronze=1),
                4: ChestCounts(bronze=1, silver=1),
                6: ChestCounts(silver=1),  # user, 2026-11-08 (not on the walkthrough; logged at object index 4)
                7: ChestCounts(bronze=1),  # user + walkthrough, 2026-11-08
                9: ChestCounts(bronze=1, silver=1),
            },
            excluded_note="Area 7 Gold Chest EXCLUDED (Force Ring multiplayer-only puzzle)",
            unlock_note="Area 5: Boken's Soul retrieval (used in area 8). Area 6: 2 Graveyard Keys open 2 gates. "
                        "Area 8: Boken revival event"),

    Dungeon("Wizari's Palace", required=True,
            bosses=[BossFight("Wizari")],
            chests_by_area={
                2: ChestCounts(bronze=1),
                3: ChestCounts(bronze=2),
                4: ChestCounts(bronze=1, silver=1),
                6: ChestCounts(bronze=1, silver=1),
                7: ChestCounts(bronze=2, silver=1),  # two-path area: path1 1B, path2 1B+1S combined
                8: ChestCounts(bronze=2, silver=1),
                10: ChestCounts(purple=1),  # 2-bomb cube puzzle, solo-achievable
                11: ChestCounts(bronze=2),
                12: ChestCounts(gold=1),  # 2-bomb cube puzzle, solo-achievable
                13: ChestCounts(silver=2),
            },
            unlock_note="Area 5: Princess Camille rescue (needs Prison Key from Goblin Fort area 5); Princess Robe "
                        "hidden in the cell, no chest. Contains Prison Key needed for Fairy Spring unlock. "
                        "Boss: destroy her portrait first to make her and her guards vulnerable"),

    Dungeon("Fairy Spring", required=True,
            bosses=[BossFight("Clione")],
            chests_by_area={
                1: ChestCounts(bronze=1),
                2: ChestCounts(bronze=1),
                3: ChestCounts(bronze=2),
                4: ChestCounts(bronze=1),
                5: ChestCounts(bronze=2, silver=1),
                7: ChestCounts(bronze=1),
                8: ChestCounts(bronze=1, silver=1),  # Layout II only; Layout I has none
                9: ChestCounts(bronze=2, silver=1),
            },
            unlock_note="Unlocked by freeing the princess from Wizari's Palace jail, then talking to the king. "
                        "Area 6: Umbrella/Apple side-quest event (hobbits drop Watermelon, Healing Water, Umbrella, Apple in sequence), no chest"),

    Dungeon("Ipa's Palace Shop", required=False, no_boss=True,
            chests_by_area={
                2: ChestCounts(bronze=2, silver=1),
                3: ChestCounts(purple=1),  # behind Yoghoure fight, solo-achievable
                4: ChestCounts(silver=1),
            },
            unlock_note="Unlocked when Klantol's item shop goes broke from competition (talk to Irma in Klantol tavern after Fairy Spring)"),

    Dungeon("Robert's Pirate Ship", required=True,
            bosses=[BossFight("Robert"), BossFight("Kraken")],
            chests_by_area={
                3: ChestCounts(bronze=1, silver=1),
                4: ChestCounts(bronze=2),
                5: ChestCounts(bronze=1, silver=1),
                6: ChestCounts(silver=1),
                7: ChestCounts(bronze=1, silver=1),
                8: ChestCounts(bronze=1, silver=1),
                9: ChestCounts(silver=2),
                10: ChestCounts(bronze=1, silver=1),
            },
            unlock_note="Area 11: Rescue Mission side quest (break barrel rows with grenades, save the boy with an Angel Wing), no chest"),

    Dungeon("Temple of Light", required=False, no_boss=True,
            unlock_note="Item fusion location -- no areas/bosses/chests, NPC fusion recipes only"),

    Dungeon("Unknown Derelict", required=False,
            bosses=[BossFight("4x Wraith + Dark Spirit")],
            chests_by_area={
                2: ChestCounts(bronze=1),
                3: ChestCounts(bronze=2),
                5: ChestCounts(bronze=1),
            },
            excluded_note="Area 4 Gold Chest EXCLUDED (only solo-achievable with a Flail-class weapon, otherwise multiplayer-required)",
            unlock_note="Unlocked by defeating Captain Robert a 2nd time (post Robert's Pirate Ship clear; Kraken fight not required the 2nd time)"),

    Dungeon("Driazhek Desert", required=True,
            bosses=[BossFight("Desert Worm"), BossFight("Oswald")],
            chests_by_area={
                4: ChestCounts(silver=1),  # two-path area, path 2 only
                7: ChestCounts(bronze=1, silver=1),
                8: ChestCounts(bronze=1),
                10: ChestCounts(bronze=2),
                15: ChestCounts(silver=1),
                # Area 12 deliberately excluded from chests: RNG-per-visit
                # layout (0-2 Bronze / 0-2 Silver, 6 possible outcomes) --
                # not deterministically present, so not safe as an AP
                # location without risking an unreachable check in some
                # playthroughs. Revisit if the RNG can be pinned/forced.
            },
            excluded_note="Area 8 Gold Chest ('#3' spot) EXCLUDED (multiplayer-only Force Ring pyramid puzzle). "
                          "Area 12's randomized 0-2 Bronze/0-2 Silver chests EXCLUDED entirely -- not deterministically present every playthrough"),

    Dungeon("Koldazhek Cave", required=True,
            bosses=[BossFight("Yeti King"), BossFight("Vaitali")],
            chests_by_area={
                2: ChestCounts(bronze=2),
                3: ChestCounts(bronze=2, silver=1),
                6: ChestCounts(bronze=1, silver=1),
                7: ChestCounts(gold=1),  # 2-bomb ellipse puzzle, solo-achievable
                8: ChestCounts(silver=2),
                10: ChestCounts(silver=1),
                12: ChestCounts(silver=1),
            },
            unlock_note="Area 5: Yeti King fight (real required boss, not just a cutscene) + Frozen Camille rescue"),

    Dungeon("Mushroom Forest", required=False,
            bosses=[BossFight("Forest Eye + 4x Evil Druid")],
            chests_by_area={},  # zero Bronze/Silver/Gold/Purple chests -- confirmed
            unlock_note="Unlocked after Koldazhek Cave via re-talking to either the Red Shoe or Umbrella side-quest NPC. "
                        "No chest loot at all -- treasure is foraging items (mushrooms/flowers/toadstools) in areas 1/2/4, "
                        "not modeled as AP checks (open decision). Area 3: old man rescue event (feed Mushroom, throw Angel Wing)"),

    Dungeon("Demons' Tower", required=True,
            bosses=[BossFight("Clone"), BossFight("Dark Angel")],
            chests_by_area={
                2: ChestCounts(bronze=2, silver=1),
                4: ChestCounts(bronze=3),
                6: ChestCounts(bronze=1, silver=1),
                8: ChestCounts(bronze=2, silver=1),
                10: ChestCounts(bronze=2),
                12: ChestCounts(bronze=1, silver=1, gold=1),  # solo-achievable, destroy sphere
                16: ChestCounts(gold=1),  # solo-achievable, same sphere mechanic
                17: ChestCounts(bronze=1),
            },
            excluded_note="Area 17 purple: needs 3 Tower Keys, random monster drops (user, 2026-12-16)",
            unlock_note="Area 1: Camille-rescue-backtrack reminder if skipped earlier; poison resistance firepit"),

    Dungeon("Beast Mountain", required=False,
            bosses=[BossFight("Wisp/Dragon (No-Snow)"), BossFight("Snow Elemental/White Dragon (Snowy)")],
            chests_by_area={
                2: ChestCounts(bronze=1),  # identical in both No-Snow and Snowy versions
                3: ChestCounts(bronze=2),  # identical in both versions
            },
            unlock_note="Unlocked after Demons' Tower. Alternation between No-Snow and Snowy versions is deterministic "
                        "(clearing one switches to the other every time), not random. Areas 1-3 are identical in both "
                        "versions; only area 4 (final fight) differs. Modeled as ONE shared set of chest locations plus "
                        "TWO separate boss-clear locations, both reachable over repeated visits rather than modeling the "
                        "alternation itself in logic. Snowy version's boss also drops the Snowman side-quest item"),

    Dungeon("Hottazhek Volcano", required=True,
            bosses=[BossFight("Gillespie", fight_index=1), BossFight("Gillespie", fight_index=2),
                    BossFight("Holy Guardian of Fire")],
            chests_by_area={
                11: ChestCounts(bronze=1),
                16: ChestCounts(bronze=1),
            },
            unlock_note="Three fights: Gillespie x2 (area 5, area 13 w/ Advance-mode-only random summon add) then true boss Holy Guardian of Fire (area 17)"),

    Dungeon("Chaos Castle", required=True,
            bosses=[BossFight("Gillespie", fight_index=3), BossFight("Deatharte of Darkness")],
            chests_by_area={
                3: ChestCounts(bronze=2),
                5: ChestCounts(bronze=2),  # two exits, only one starred monster needs beating to open both
                6: ChestCounts(bronze=1, silver=1),  # two-path area: path1 1B, path2 1S
                7: ChestCounts(bronze=3),
                8: ChestCounts(bronze=1, gold=1),  # hollow cube, needs Ace's Ring + 2+ full-charge bombs, solo-achievable
                9: ChestCounts(bronze=1),
                10: ChestCounts(bronze=3, silver=1),
                12: ChestCounts(bronze=1, silver=1),
            },
            unlock_note="Two real bosses only: Gillespie's 3rd fight (area 14) then Deatharte of Darkness (area 19). "
                        "Area 17's '(Boss)' label on RPGClassics is a data artifact, not a real 3rd fight -- confirmed "
                        "by GameFAQs (Lord_ADK), which lists only these two Chaos Castle bosses"),

    Dungeon("The Last Battle / Chaos' Domain", required=True,
            bosses=[BossFight("Chaos")],
            unlock_note="Unlocked via Klantol Pub (talk to Jensen/bartender, secret passage) after Chaos Castle -- "
                        "FINAL BOSS, win condition. No chest data on source page (single-fight area)"),

    Dungeon("Underground Labyrinth", required=False,
            bosses=[BossFight("Vampire Lord + Envoy of Death + Titan")],
            chests_by_area={},  # zero chests across all 7 areas -- confirmed, no treasure tables at all
            unlock_note="Optional post-game; unlocked via rare Labyrinth Map drop (Reaper/Specter, Chaos Castle area 40 "
                        "or Ancient Ruins of Heroes area 5, 1/256 odds either mode)"),

    Dungeon("Forgotten Dungeon", required=False,
            bosses=[BossFight("2x Dark Minotaur + Dragon")],
            chests_by_area={
                1: ChestCounts(silver=1),
                2: ChestCounts(bronze=1),
                3: ChestCounts(bronze=2),
            },
            unlock_note="Optional post-game; unlocked via Dungeon Map (Colosseum Rank 8 reward, both Normal and Advance)"),

    Dungeon("Ancient Ruins of Heroes", required=False,
            bosses=[BossFight("Soul Dragon + Sunmoon + Kitten Champ")],
            chests_by_area={
                2: ChestCounts(silver=1),
                3: ChestCounts(bronze=1),
            },
            unlock_note="Optional post-game; unlocked via clearing all 10 Colosseum ranks"),
]


# Repeat boss fights that are checks of their own: (location name, region).
# Beating Captain Robert a SECOND time is what normally reveals the Unknown
# Derelict (user, 2026-10-12). They follow include_boss_locations.
REPEAT_BOSS_LOCATIONS: list[tuple[str, str]] = [
    ("Robert's Pirate Ship - Defeat Robert Again", "Robert's Pirate Ship"),
]

# Side quests -- location name "Quest - {name}". `region` is where the quest
# can be COMPLETED in logic (the dungeon its item/event is in), so a quest
# follows that dungeon's unlock + sphere rules. `group` = the option that
# turns it on (None = always on). Reworked with the user 2026-10-12 against
# Alex_Ngo's GameFAQs side-quest guide.
@dataclass
class SideQuest:
    name: str
    region: str
    group: str | None = None  # one of OPTIONAL_QUEST_GROUPS, or None = always on


OPTIONAL_QUEST_GROUPS = ("zavi_card_quest", "klantol_times_quest", "collect_all_monster_cards")

SIDE_QUESTS: list[SideQuest] = [
    SideQuest("Wanby's Toy Ring", "Klantol"),                      # the ring drops in the courtyard (no need to return it)
    SideQuest("Missing Red Shoe", "Goblin Fort"),
    SideQuest("Rescue Boken", "Giant's Graveyard"),
    SideQuest("Clear Grandma Colita's Well", "Grandma Colita's Well"),
    SideQuest("Missing Umbrella", "Fairy Spring"),
    SideQuest("Ipa's Shop Quest", "Ipa's Palace Shop"),            # advertisement found in Ipa's Palace
    SideQuest("Rescue Grandson", "Robert's Pirate Ship"),          # includes the Missing Letter step
    SideQuest("Rescue Grandpa", "Mushroom Forest"),
    SideQuest("Flowers for the Sick Girl", "Mushroom Forest"),
    SideQuest("Snow for the Girl", "Beast Mountain"),              # Snowman: snowy (even) visits
    # Story scenes (added 2026-12-16; their IDs are appended, see id_assignment.LATE_ADDED_LOCATIONS).
    SideQuest("Rescue Princess Camille", "Wizari's Palace"),       # area 5 prison; the key is in Goblin Fort 5 on every visit until then (ROM 0x08048098)
    SideQuest("Free Princess Camille from the Ice", "Koldazhek Cave"),   # area 5, behind the Yeti King
    # Zavi (Klantol tavern), Normal-mode steps in order; each card's monster
    # lives in the region given (research repo bestiary_locations.tsv, from
    # the RPGClassics bestiary): Goblin only Goblin Fort, Gizmo only
    # Wizari's Palace, Viking only the Pirate Ship, Yeti only Koldazhek,
    # Cerberus Beast Mountain or Hottazhek Volcano (the earlier one used).
    SideQuest("Zavi's Card Quest - Goblin Cards", "Goblin Fort", "zavi_card_quest"),
    SideQuest("Zavi's Card Quest - Gizmo Cards", "Wizari's Palace", "zavi_card_quest"),
    SideQuest("Zavi's Card Quest - Viking Cards", "Robert's Pirate Ship", "zavi_card_quest"),
    SideQuest("Zavi's Card Quest - Yeti Cards", "Koldazhek Cave", "zavi_card_quest"),
    SideQuest("Zavi's Card Quest - Cerberus Cards", "Beast Mountain", "zavi_card_quest"),
    # Klantol Times trades (each item drops in the region given).
    SideQuest("Klantol Times Quest - Goblin Axe", "Goblin Fort", "klantol_times_quest"),
    SideQuest("Klantol Times Quest - Leather Hood", "Goblin Fort", "klantol_times_quest"),
    SideQuest("Klantol Times Quest - Bone Shield", "Giant's Graveyard", "klantol_times_quest"),
    SideQuest("Klantol Times Quest - China Dress", "Mushroom Forest", "klantol_times_quest"),
    # All 145 cards: needs every area (rules.set_quest_rules adds that); it
    # sits in a Sphere 4 region so the sphere fill treats it as late.
    SideQuest("Collect All Monster Cards", "The Last Battle / Chaos' Domain", "collect_all_monster_cards"),
]

# Multiplayer-only or class-restricted content deliberately NOT included as
# checks anywhere in the game, kept here for reference/documentation:
EXCLUDED_CONTENT_NOTES = [
    "Giant's Graveyard area 7 Gold Chest -- Force Ring multiplayer-only puzzle (Quest - Tombstone tied to it, quest itself still included)",
    "Unknown Derelict area 4 Gold Chest -- Flail-class-only, otherwise multiplayer-required",
    "Driazhek Desert area 8 Gold Chest ('#3' spot) -- multiplayer-only Force Ring pyramid puzzle (Quest - Pyramid tied to it, quest itself still included)",
    "Driazhek Desert area 12 -- all chests excluded (RNG-per-visit layout, not deterministically present)",
]
