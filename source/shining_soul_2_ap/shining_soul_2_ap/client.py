"""
BizHawk client for Shining Soul 2 (USA). Runs inside Archipelago's
BizHawkClient with the stock connector_bizhawk_generic.lua (unmodified).
The ROM is not patched: everything happens through runtime memory reads and
writes.

All game decisions live in client_logic.py (pure, offline-testable against
real RAM dumps: research repo tools/test_client_logic.py). This file only:
reads the memory blocks, maps received item IDs to names, applies the
writes, delivers filler once each, and reports checks / the goal.

Implemented (each recipe confirmed in-game, see the research notes):
  - Area unlocks: the AP unlock mask is enforced every poll (also revokes the
    game's own boss-clear unlocks), and the world map's fog goes away once
    a dungeon under it is open.
    Two post-game dungeons open through a map item in the bag instead.
  - Skills: each skill slot = copies of its skill item received.
  - Level Ups: slot_data["exp_farm"] off = direct grant + EXP pinned;
    on = level cap. Levels above the cap are undone. Skill points zeroed.
  - Filler (consumables, gold, ores): given once each, into the first free
    inventory slot (gold stacks). With a full bag it's dropped at the
    player's feet; on the world map it waits and retries.
    Delivered count is kept in AP data storage, per slot.
  - Class: before the character exists, the New Game class byte is kept at
    the seed's class (chosen in the settings or rolled), so the game builds that class itself.
  - Goal: beating Chaos in Normal mode, reported when the ending reaches the
    castle scene (client_logic.chaos_defeated), or with the short goal beating
    the boss of Wizari's Palace.
  - Traps: set off once each, one at a time, only in a dungeon. Their count is
    kept in data storage like the filler's.
  - Checks: opened chests (by object-record type), the post-boss gold chest,
    dungeon clears (completed bits -> final boss), the bosses along the way and
    Captain Robert's second defeat (the boss room's exit opens), and every
    quest (client_logic.QUEST_FLAGS and QUEST_COUNTERS).
  - Death Link (only with its option on): the player's deaths are sent, and
    a received one sets HP to 0 as soon as the player is somewhere it counts.
  - Messages on the game screen (option on_screen_messages): what the player
    finds and receives, unlocks, traps (client_logic.Messages).
  - Royal Colosseum (only with its option on): n rank items open ranks 1 to n,
    and a rank with a best time in the save was won.
  - Advanced mode (goal "advanced_chaos"): the game's mode switch is read every
    poll. In Advanced the client uses Advanced's own fields: its unlocks, ranks,
    completed bits and story flags, with the Advanced items and checks. In a
    seed without Advanced, the client changes nothing while Advanced is played.
"""
from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING

from NetUtils import ClientStatus
import worlds._bizhawk as bizhawk
from worlds._bizhawk.client import BizHawkClient

from . import client_logic as L
from .data.skill_fixes import EVADE_HOOK
from .id_assignment import ITEM_NAME_TO_ID, LOCATION_NAME_TO_ID
from .items import TRAP_ITEMS

if TYPE_CHECKING:
    from worlds._bizhawk.context import BizHawkClientContext

logger = logging.getLogger("Client")

MEMORY_DOMAIN = "System Bus"  # reads/writes both EWRAM and IWRAM by bus address
ITEM_ID_TO_NAME = {v: k for k, v in ITEM_NAME_TO_ID.items()}


class ShiningSoul2Client(BizHawkClient):
    game = "Shining Soul 2"
    system = "GBA"
    patch_suffix = ".apss2"  # seeds that change the ROM come with one (rom.py)

    def __init__(self) -> None:
        super().__init__()
        self.check_state = L.CheckState()
        self.shift = 0           # progress block: distance from its usual address
        self.traps_given: int | None = None   # the same for traps
        self.traps_requested = False
        self.next_trap = 0.0      # time.monotonic(): not before
        self.weak_until = 0.0     # Weakness Trap
        self.goal_seen = False   # goal bit seen on the previous poll
        self.filler_given: int | None = None  # from data storage; None = not loaded yet
        self.filler_requested = False
        self.warned_class = False
        self.checked_patch = False
        self.order_told = None
        self.warned_bag = False
        self.deaths = L.DeathLinkState()
        self.death_seen: float | None = None   # time of the last linked death we know; None = not joined yet
        self.playing: tuple | None = None   # (seed, team, slot) of the last connection
        self.messages = L.Messages()        # for the game screen
        self.items_shown: int | None = None   # items received when the last client stopped; from data storage
        self.shown_requested = False
        self.unlocks_held = False           # our unlock mask was in place on the last poll
        self.seen: set[str] = set()         # checks noticed for it, also while the server was away
        self.warned_mode = False

    def _filler_key(self, ctx: "BizHawkClientContext") -> str:
        return f"ss2_filler_given_{ctx.team}_{ctx.slot}"

    def _trap_key(self, ctx: "BizHawkClientContext") -> str:
        return f"ss2_traps_given_{ctx.team}_{ctx.slot}"

    def _shown_key(self, ctx: "BizHawkClientContext") -> str:
        return f"ss2_items_shown_{ctx.team}_{ctx.slot}"

    async def validate_rom(self, ctx: "BizHawkClientContext") -> bool:
        """USA ROM only: every address here is USA-specific. Header confirmed
        from the real ROM file: title b"SHININGSOUL2" at 0xA0, game code
        b"AU2E" at 0xAC (EU/JP share the title but not the code)."""
        try:
            header = (await bizhawk.read(ctx.bizhawk_ctx, [(0xA0, 16, "ROM")]))[0]
            if header[0:12] != b"SHININGSOUL2" or header[12:16] != b"AU2E":
                return False
        except bizhawk.RequestFailedError:
            return False
        ctx.game = self.game
        ctx.items_handling = 0b111  # own-world items and starting inventory arrive as received items too
        ctx.want_slot_data = True
        ctx.watcher_timeout = 0.25  # level pin/undo were tested at ~3 polls/s
        return True

    def on_package(self, ctx: "BizHawkClientContext", cmd: str, args: dict) -> None:
        if cmd == "Connected":
            self.filler_given = None
            self.filler_requested = False
            self.traps_given = None
            self.traps_requested = False
            self.weak_until = 0.0
            self.check_state = L.CheckState()
            self.deaths = L.DeathLinkState()
            self.death_seen = None
            self.warned_class = False
            self.checked_patch = False
            self.order_told = None
            self.items_shown = None
            self.shown_requested = False
            self.unlocks_held = False
            self.warned_mode = False
            playing = (ctx.server_seed_name, args.get("team"), args.get("slot"))
            if playing != self.playing:
                self.playing = playing
                self.seen = set()
        elif cmd == "Retrieved":
            key = self._filler_key(ctx)
            if key in args.get("keys", {}):
                self.filler_given = args["keys"][key] or 0
            key = self._trap_key(ctx)
            if key in args.get("keys", {}):
                self.traps_given = args["keys"][key] or 0
        elif cmd == "PrintJSON":
            self._item_message(ctx, args)
        elif cmd == "SetReply":
            if args.get("key") == self._filler_key(ctx):
                self.filler_given = args.get("value") or 0
            elif args.get("key") == self._trap_key(ctx):
                self.traps_given = args.get("value") or 0
            elif args.get("key") == self._shown_key(ctx) and self.items_shown is None:
                self.items_shown = args.get("value")

    def _item_message(self, ctx: "BizHawkClientContext", args: dict) -> None:
        """Someone's item was found: show it if we found it or it's for us. The
        server announces each item once, so a reconnect repeats nothing."""
        kind = args.get("type")
        if kind not in ("ItemSend", "ItemCheat") or ctx.slot is None:
            return
        if kind == "ItemCheat" and args.get("team", ctx.team) != ctx.team:
            return
        item, receiving = args["item"], args["receiving"]
        if ctx.slot not in (receiving, item.player):
            return
        name = ctx.item_names.lookup_in_slot(item.item, receiving)
        other = receiving if receiving != ctx.slot else item.player
        self.messages.add(L.item_message(
            name, found=item.player == ctx.slot and kind == "ItemSend", mine=receiving == ctx.slot,
            other=ctx.player_names.get(other, "another player")))

    async def _missed_items(self, ctx: "BizHawkClientContext") -> None:
        """Items that arrived while this client was off get one line together.
        The number already seen is in data storage, like the filler count."""
        have = len(ctx.items_received)
        if self.items_shown is None:
            if not self.shown_requested:
                self.shown_requested = True
                await ctx.send_msgs([{"cmd": "Set", "key": self._shown_key(ctx), "default": -1, "want_reply": True,
                                      "operations": [{"operation": "default", "value": -1}]}])
            return
        if have == self.items_shown:
            return
        if self.shown_requested:   # the first look since connecting; -1 = the very first time, only starting items
            self.shown_requested = False
            if self.items_shown >= 0:
                self.messages.missed(have - self.items_shown)
        self.items_shown = have
        await ctx.send_msgs([{"cmd": "Set", "key": self._shown_key(ctx), "default": -1, "want_reply": False,
                              "operations": [{"operation": "replace", "value": have}]}])

    async def _show_messages(self, ctx: "BizHawkClientContext") -> None:
        text = self.messages.next(time.monotonic())
        if text is None or not ctx.slot_data.get("on_screen_messages", True):
            return
        try:
            await bizhawk.display_message(ctx.bizhawk_ctx, text)
        except bizhawk.RequestFailedError:
            pass

    async def _check_patch(self, ctx: "BizHawkClientContext") -> None:
        """Once per connection: warn when the seed counts on the skill fixes
        but the loaded ROM doesn't have them (Counter/Evade would do nothing)."""
        if self.checked_patch or not ctx.slot_data.get("skill_fixes"):
            return
        offset, fixed = EVADE_HOOK
        try:
            found = (await bizhawk.read(ctx.bizhawk_ctx, [(offset, len(fixed), "ROM")]))[0]
        except bizhawk.RequestFailedError:
            return
        self.checked_patch = True
        if found != fixed:
            logger.warning("This ROM isn't patched for this seed. Open the seed's .apss2 file with the "
                           "Archipelago Launcher and play the ROM it makes.")

    async def game_watcher(self, ctx: "BizHawkClientContext") -> None:
        # Without the server, keep noticing checks: opened chests are forgotten
        # by the game on leaving the room. They're sent after reconnecting.
        online = ctx.server is not None and ctx.slot is not None and bool(ctx.slot_data)
        if not online and (self.playing is None or not ctx.slot_data):
            return
        try:
            data = await bizhawk.read(ctx.bizhawk_ctx, [(a, n, MEMORY_DOMAIN) for a, n in L.read_blocks(self.shift)])
        except bizhawk.RequestFailedError:
            return
        mem = L.Mem({a: d for (a, _n), d in zip(L.READ_BLOCKS, data)})
        if online:
            await self._check_patch(ctx)
            order = ctx.slot_data.get("dungeon_order")
            if order and order != self.order_told:
                self.order_told = order
                logger.info("Dungeon order: " + ", ".join(f"{n} {d}" for n, d in enumerate(order, 1)))
        if online:  # always: the seed's items only fit its own class, picked or rolled
            pick = L.new_game_class_writes(mem, int(ctx.slot_data["class_id"]))
            if pick:
                try:
                    await bizhawk.write(ctx.bizhawk_ctx, [(a, b, MEMORY_DOMAIN) for a, b in pick])
                except bizhawk.RequestFailedError:
                    return
                logger.info(f"New Game class set to {ctx.slot_data.get('chosen_class')}")
        # The progress block can move. If it isn't where this poll read it, read again next poll.
        shift = L.block_shift(mem.u32(L.ADDR_PROGRESS_PTR))
        if shift != self.shift:
            self.shift = shift or 0
            self.goal_seen = False
            return
        if not L.game_ready(mem):
            self.unlocks_held = False   # title screen: another save may be loaded
            return
        self._notice_checks(ctx, mem)
        if not online:
            return
        if L.mode_left_alone(mem, ctx.slot_data.get("goal", "chaos")):
            if not self.warned_mode:
                self.warned_mode = True
                logger.warning("You're playing Advanced mode, which isn't part of this seed: the client "
                               "leaves the game alone until you play Normal mode again.")
            self.unlocks_held = False
            await self._report_checks(ctx, mem)
            return
        self._warn_wrong_class(mem, ctx)
        await self._death_link(ctx, mem)
        await self._show_messages(ctx)

        received = [ITEM_ID_TO_NAME.get(i.item, "") for i in ctx.items_received]
        if not received:
            return  # the item list hasn't arrived yet: every player starts with a skill
        await self._missed_items(ctx)
        class_name = ctx.slot_data.get("chosen_class", "")
        exp_farm = bool(ctx.slot_data.get("exp_farm", False))

        colosseum = bool(ctx.slot_data.get("colosseum_ranks", False))
        adv = L.advanced(mem)
        unlock = L.unlock_writes(mem, received, colosseum)
        ranks = L.colosseum_writes(mem, received) if colosseum else []
        weakened = ctx.slot_data.get("primary_skill_name") if time.monotonic() < self.weak_until else None
        skills = L.skill_writes(mem, class_name, received, weakened)
        levels = L.level_writes(mem, received, exp_farm)
        writes = unlock + ranks + skills + levels
        # These are idempotent, so each change is logged once, not every poll.
        if unlock:
            opened, closed = L.unlock_changes(mem.u24(L.mode_addr(L.ADDR_UNLOCKED, adv)),
                                              int.from_bytes(unlock[0][1], "little"))
            if opened:
                logger.info(f"Open on the world map: {', '.join(opened)}")
            if closed and self.unlocks_held:   # the game opened it itself: say why it's gone again
                for name in closed:
                    logger.info(f"{name} stays locked until you get its unlock item")
                    self.messages.add(f"{name} is still locked")
        self.unlocks_held = not unlock
        if any(a == L.mode_addr(L.ADDR_OPEN_RANKS, adv) for a, _ in ranks):
            logger.info(f"Colosseum ranks open{' (Advanced)' if adv else ''}: {L.open_ranks(received, adv)}")
        if skills:
            logger.info(f"Skill levels updated ({len(skills)} slot(s))")
        if any(a == L.ADDR_LEVEL for a, _ in levels):
            logger.info(f"Level set to {L.allowed_level(received)} (exp_farm={exp_farm})")
        if writes:
            try:
                # Guard: the progress block must not have moved since the read.
                await bizhawk.guarded_write(
                    ctx.bizhawk_ctx, [(L.real_address(a, shift), b, MEMORY_DOMAIN) for a, b in writes],
                    [(L.ADDR_PROGRESS_PTR, list(mem.raw(L.ADDR_PROGRESS_PTR, 4)), MEMORY_DOMAIN)])
            except bizhawk.RequestFailedError:
                return

        fog = L.fog_writes(mem, received)
        if fog:
            try:
                await bizhawk.guarded_write(
                    ctx.bizhawk_ctx, [(a, b, MEMORY_DOMAIN) for a, b in fog],
                    [(a, list(mem.raw(a, n)), MEMORY_DOMAIN) for a, n in
                     ((L.ADDR_SCREEN, 2), (L.ADDR_FOG_TILES, 4), (L.ADDR_CURRENT_MAP, 1))])
            except bizhawk.RequestFailedError:
                return
        if not await self._give_map_item(ctx, mem, received):
            await self._deliver_filler(ctx, mem, received)
        await self._spring_trap(ctx, mem, received)
        await self._report_checks(ctx, mem)

    async def _death_link(self, ctx: "BizHawkClientContext", mem: L.Mem) -> None:
        wanted = bool(ctx.slot_data.get("death_link", False))
        if wanted != ("DeathLink" in ctx.tags):
            await ctx.update_death_link(wanted)
        if not wanted:
            return
        if self.death_seen is None:
            self.death_seen = ctx.last_death_link
        if ctx.last_death_link > self.death_seen:
            self.death_seen = ctx.last_death_link
            self.deaths.pending = True
        event, writes = self.deaths.step(mem)
        if event == "died":
            await ctx.send_death(f"{ctx.player_names[ctx.slot]} was defeated in {L.place_name(mem)}.")
            self.death_seen = ctx.last_death_link
        elif event == "safe":
            logger.info("Death Link: you're safe in Klantol.")
            self.messages.add("Death Link: you're safe in Klantol")
        elif writes:
            # Guard: still the same room, and the HP we read.
            same = [(L.real_address(a, self.shift), list(mem.raw(a, n)), MEMORY_DOMAIN) for a, n in
                    ((L.ADDR_HP, 2), (L.ADDR_CURRENT_LOCATION, 1), (L.ADDR_ROOM_STATE, 1), (L.ADDR_CURRENT_MAP, 1))]
            try:
                done = await bizhawk.guarded_write(ctx.bizhawk_ctx, [(a, b, MEMORY_DOMAIN) for a, b in writes], same)
            except bizhawk.RequestFailedError:
                return
            if done and event == "kill":
                self.deaths.killing(mem)

    def _warn_wrong_class(self, mem: L.Mem, ctx: "BizHawkClientContext") -> None:
        """Items are generated for one class. Say so once if the loaded
        character is a different one (e.g. created before the client
        connected, or an older save)."""
        want = ctx.slot_data.get("class_id")
        have = mem.u8(L.ADDR_CLASS_ID)
        if want is None or have == want or self.warned_class:
            return
        self.warned_class = True
        logger.warning(f"This character's class doesn't match the seed's class ({ctx.slot_data.get('chosen_class')}). "
                       "Skill items will go to the wrong skill slots. Start a New Game with the client connected: "
                       "you get the right class whatever you pick.")

    async def _give_map_item(self, ctx: "BizHawkClientContext", mem: L.Mem, received: list[str]) -> bool:
        """The Underground Labyrinth and the Forgotten Dungeon only show up
        while their map is in the bag."""
        writes, item = L.map_item_writes(mem, received)
        if item is None:
            self.warned_bag = False
            return False
        if not writes:
            if not self.warned_bag:
                self.warned_bag = True
                logger.warning(f"Your item bag is full. Free a slot and come back to the world map to get the {item}, "
                               "which opens a dungeon you have unlocked.")
            return False
        guard = [(a, list(mem.raw(a, len(b))), MEMORY_DOMAIN) for a, b in writes]
        if await bizhawk.guarded_write(ctx.bizhawk_ctx, [(a, b, MEMORY_DOMAIN) for a, b in writes], guard):
            logger.info(f"{item} added to the bag: keep it there to enter its dungeon")
            self.messages.add(f"{item} added to your bag")
            return True
        return False

    async def _deliver_filler(self, ctx: "BizHawkClientContext", mem: L.Mem, received: list[str]) -> None:
        """Give the next undelivered filler item (one per poll). The count of
        delivered fillers lives in data storage so a client restart doesn't
        repeat them. (A save reloaded from before a delivery loses that item;
        acceptable for filler.)"""
        if self.filler_given is None:
            if not self.filler_requested:
                # Creates the key if missing; the SetReply carries its value.
                await ctx.send_msgs([
                    {"cmd": "Set", "key": self._filler_key(ctx), "default": 0, "want_reply": True,
                     "operations": [{"operation": "default", "value": 0}]},
                ])
                self.filler_requested = True
            return
        fillers = [n for n in received if L.is_filler(n)]
        if self.filler_given >= len(fillers):
            return
        item = fillers[self.filler_given]
        writes = L.filler_writes(mem, item)
        if writes is None:
            return  # bag full on the world map: retry next poll
        # Guard: every byte we overwrite must still be what we planned from
        # (e.g. the player didn't fill that slot or spend gold in between).
        # A ground drop goes to a table that moves with the progress block.
        guard = [(L.real_address(a, self.shift), list(mem.raw(a, len(b))), MEMORY_DOMAIN) for a, b in writes]
        guard.append((L.ADDR_PROGRESS_PTR, list(mem.raw(L.ADDR_PROGRESS_PTR, 4)), MEMORY_DOMAIN))
        ok = await bizhawk.guarded_write(
            ctx.bizhawk_ctx, [(L.real_address(a, self.shift), b, MEMORY_DOMAIN) for a, b in writes], guard)
        if not ok:
            return
        self.filler_given += 1
        await ctx.send_msgs([{"cmd": "Set", "key": self._filler_key(ctx), "default": 0, "want_reply": True,
                              "operations": [{"operation": "replace", "value": self.filler_given}]}])
        if L.is_ground_drop(writes):
            logger.info(f"Your bag is full: {item} is on the ground at your feet")
            self.messages.add(f"Bag full: {item} is at your feet")
        else:
            logger.info(f"Delivered {item}")

    async def _spring_trap(self, ctx: "BizHawkClientContext", mem: L.Mem, received: list[str]) -> None:
        """Set off the next trap. Like filler, each one counts once, also after a restart."""
        traps = [n for n in received if n in TRAP_ITEMS]
        if not traps:
            return
        if self.traps_given is None:
            if not self.traps_requested:
                self.traps_requested = True
                await ctx.send_msgs([{"cmd": "Set", "key": self._trap_key(ctx), "default": 0, "want_reply": True,
                                      "operations": [{"operation": "default", "value": 0}]}])
            return
        now = time.monotonic()
        if self.traps_given >= len(traps) or now < self.next_trap:
            return
        trap = traps[self.traps_given]
        main = f"{ctx.slot_data.get('chosen_class')} {ctx.slot_data.get('primary_skill_name')} Skill"
        if trap == "Weakness Trap" and received.count(main) < 2:
            trap = "Exhaustion Trap"   # the main skill is still at level 1
        writes = L.trap_writes(mem, trap)
        if writes is None:
            return
        if writes:
            # Guard: nothing changed since the read, above all the event queue and the room.
            same = [(L.real_address(a, self.shift), list(mem.raw(a, n)), MEMORY_DOMAIN) for a, n in (
                (L.ADDR_HP, 2), (L.ADDR_EVENT_COUNT, 4), (L.ADDR_EVENT_PTR, 4), (L.ADDR_CURRENT_LOCATION, 1),
                (L.ADDR_ROOM_STATE, 1), (L.ADDR_CURRENT_MAP, 1))]
            if not await bizhawk.guarded_write(ctx.bizhawk_ctx, [(a, b, MEMORY_DOMAIN) for a, b in writes], same):
                return
        if trap == "Weakness Trap":
            self.weak_until = now + L.WEAKNESS_SECONDS
        self.next_trap = now + L.TRAP_PAUSE_SECONDS
        self.traps_given += 1
        await ctx.send_msgs([{"cmd": "Set", "key": self._trap_key(ctx), "default": 0, "want_reply": True,
                              "operations": [{"operation": "replace", "value": self.traps_given}]}])
        logger.info(f"{trap}!")
        self.messages.add(f"{trap}!")

    def _notice_checks(self, ctx: "BizHawkClientContext", mem: L.Mem) -> None:
        self.check_state.rooms = L.room_homes(ctx.slot_data.get("rooms"))
        self.check_state.robert_room = L.robert_room(ctx.slot_data.get("side_boss_placement"))
        self.seen.update(L.chest_checks(mem, self.check_state) + L.room_checks(mem, self.check_state)
                         + L.boss_checks(mem) + L.quest_checks(mem) + L.colosseum_checks(mem))

    async def _report_checks(self, ctx: "BizHawkClientContext", mem: L.Mem) -> None:
        new_ids = []
        for name in sorted(self.seen):
            loc_id = LOCATION_NAME_TO_ID.get(name)
            if loc_id is None:
                if name not in self.check_state.reported:
                    logger.warning(f"Opened something with no AP location name match: {name!r}")
                    self.check_state.reported.add(name)
                continue
            if loc_id in ctx.missing_locations and loc_id not in ctx.locations_checked:
                new_ids.append(loc_id)
        if new_ids:
            await ctx.send_msgs([{"cmd": "LocationChecks", "locations": new_ids}])
        # Two polls in a row: the goal can't be taken back, and the title screen has garbage frames.
        wanted = ctx.slot_data.get("goal", "chaos")
        goal, seen_before = L.goal_reached(mem, wanted), self.goal_seen
        self.goal_seen = goal
        if goal and seen_before and not ctx.finished_game:
            await ctx.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])
            ctx.finished_game = True
            logger.info({"wizari": "Wizari's Palace cleared: goal complete!",
                         L.ADVANCED_GOAL: "Chaos defeated in Advanced mode: goal complete!"}.get(
                wanted, "Chaos defeated: goal complete!"))
