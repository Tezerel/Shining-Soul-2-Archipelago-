-- Shining Soul II boss tester, for BizHawk
--
-- Fight any boss at the level the randomizer expects you to have when you meet it,
-- scaled the way its Boss Shuffle scales it.
--
-- HOW TO START: open your own Shining Soul II (USA) ROM in BizHawk, then this script
-- (Tools > Lua Console > Script > Open Script). The first time, it sets itself up:
--   1. It writes a copy of your ROM with some empty space at the end next to this
--      script, and opens it. Your own ROM and its saves are not touched.
--   2. It plays the start of a new game on that copy and makes a savestate.
-- After that, open the copy or your own ROM: both work.
-- Never share the ROM copy or the savestate: they contain the game.
--
-- A stage = one part of the randomizer, at the lowest level and main skill level its
-- logic allows: 1 Goblin Fort, 2 Fairy Spring, 3 Koldazhek Cave, 4 Hottazhek Volcano,
-- then the same four in Advanced mode. The 10 final bosses fight in that dungeon's
-- boss room, the 13 others in a room of a side boss from the same part.
--
-- For each fight the script changes the ROM in BizHawk's memory only, sets up the
-- character (class, stats, level, only the main skill, starting weapons, no armour,
-- 10 Herbs) and opens the boss room. Level and EXP stay put during a fight. Unspent
-- stat points can be used on the Status screen; you get them again on every fight.

local HERE = debug.getinfo(1, "S").source:gsub("^@", ""):gsub("/", "\\"):match("^(.*)\\") or "."
local D = dofile(HERE .. "\\boss_tester_data.lua")
local ROM_COPY = HERE .. "\\Shining Soul II (USA) - boss tester.gba"
local START_STATE = HERE .. "\\boss_tester_start.State"
local CLEAN_SIZE, PADDING = 0x1000000, 0x20000
local CLEAN_SHA256 = "B31C19D2D25683A0941D5D501912B5F21D4590CD7071FA01882E62AA5227A7C9"

local EXIT = 0x56248C + 0x10             -- the tutorial's first exit: next room (ROM)
local ROOMS = 0x562DAC                   -- the tutorial's table of rooms (ROM)
local LOC, HEADING, MODE = 0x0202D55C, 0x0202D59C, 0x03003598
local CHAR = 0x02003C24

local stage, fight = 1, 1
local class = math.random(#D.classes)
local prim = math.random(#D.classes[class].primary)
local fast = false
-- where the level's stat points go: kept unspent, all in one stat, or spread evenly
local POINTS = {"unspent", "all STR", "all DEX", "all INT", "all VIT", "spread evenly"}
local points = 1
local job, undo, level_pin = nil, {}, nil
local form, labels = nil, {}

local function status(line, text) if labels[line] then forms.settext(labels[line], text) end end

local function u16(a) return memory.read_u16_le(a, "System Bus") end
local function u32(a) return memory.read_u32_le(a, "System Bus") end
local function w8(a, v) memory.write_u8(a, v, "System Bus") end
local function w16(a, v) memory.write_u16_le(a, v, "System Bus") end
local function w32(a, v) memory.write_u32_le(a, v, "System Bus") end

-- ROM bytes of a fight, in memory only ------------------------------------------
local function undo_writes()
    for i = #undo, 1, -1 do memory.write_u8(undo[i][1], undo[i][2], "ROM") end
    undo = {}
end

local function rom_write(offset, value)
    undo[#undo + 1] = {offset, memory.read_u8(offset, "ROM")}
    memory.write_u8(offset, value, "ROM")
end

local function apply_writes(f)
    undo_writes()
    for _, run in ipairs(f.writes) do
        local o, h = run[1], run[2]
        for i = 1, #h, 2 do rom_write(o + (i - 1) // 2, tonumber(h:sub(i, i + 1), 16)) end
    end
end

-- the character -------------------------------------------------------------------
local function setup_character(st)
    local c = D.classes[class]
    w8(CHAR, c.id)
    -- combat reads this copy of the class: without it a Ninja made from the Warrior
    -- hits across the room and can't charge
    if not NO_CLASS_COPY then w16(0x03003E16, c.id) end
    local pts, add = 4 * (st.level - 1), {0, 0, 0, 0}
    if points >= 2 and points <= 5 then add[points - 1] = pts; pts = 0
    elseif points == 6 then for k = 1, 4 do add[k] = pts // 4 end; pts = 0 end
    for k = 1, 4 do w16(0x02003C2C + 2 * (k - 1), c.stats[k] + add[k]) end
    w16(0x02003C36, pts)                     -- unspent stat points
    w32(0x02003C38, st.exp)
    w16(0x02003C3C, st.level - 1)            -- stored 0-based
    w16(0x02003C4C, 0)                       -- skill points
    for k = 0, 7 do w32(0x02003C50 + 4 * k, 0) end
    w32(0x02003C50 + 4 * (c.primary[prim] - 1), st.skill)
    -- weapons: the ARM records (0x02003C98 / CA8 / CB8 in a new character) and the
    -- words around them; 0x02003C80-8B is left alone (not weapons)
    -- ARM slots 0x02003C8C / C9C / CAC: the class's weapons, plus the main skill's
    -- spell book when it's a spell (gear per main skill, from the build script)
    for k = 2, 14 do w32(0x02003C80 + 4 * k, c.gear[prim][k + 1] or 0) end
    for a = 0x02003D1C, 0x02003D6B, 4 do w32(a, 0) end    -- HEAD BODY HAND SOUL ACCE: empty
    for n = 1, 25 do                                       -- bag: 10 Herbs, an Angel Wing
        local s = 0x02003D6C + (n - 1) * 16
        for a = s, s + 12, 4 do w32(a, 0) end
        if n <= 11 then w16(s + 2, n == 11 and 6 or 0); w16(s, 1) end   -- category 1: Herb 0, Angel Wing 6
    end
    w16(0x02003C72, 1); w16(0x02003C74, 7)   -- item bar (item id + 1): Herb, Angel Wing
    level_pin = {level = st.level - 1, exp = st.exp}
end

local function full_heal()
    local block = u32(0x03003D40)
    if block > 0x02000000 and block < 0x02040000 then
        local max = u16(block + 0xFC)
        w16(block + 0xF0, max); w16(0x03003ED0, max)
    end
    w16(0x03003ECE, u16(0x02003C30) * 2 * 10)   -- SP, stored x10
end

local function describe()
    local st, c = D.stages[stage], D.classes[class]
    local f = st.fights[fight]
    status(1, string.format("%s  -  Lv %d, main skill Lv %d", st.name, st.level, st.skill))
    status(2, string.format("Boss %d/%d: %s  in  %s", fight, #st.fights, f.boss, f.place))
    status(3, string.format("Planned HP: %s", f.hp))
    status(4, string.format("Class: %s   Main skill: %s   Stat points: %s", c.name, c.skills[c.primary[prim]], POINTS[points]))
end

-- one fight, run a frame at a time from the main loop -----------------------------
local function run_fight()
    local st = D.stages[stage]
    local f = st.fights[fight]
    describe()
    status(5, "Loading...")
    apply_writes(f)
    -- the savestate is from just before the tutorial's exit: make that lead to the boss's
    -- room, and walk out
    local room = memory.read_u32_le(f.desc, "ROM")
    for _, w in ipairs({{EXIT, f.area, 2}, {ROOMS + 4, room, 4}, {ROOMS + 4 * f.area, room, 4}}) do
        for i = 0, w[3] - 1 do rom_write(w[1] + i, w[2] >> 8 * i & 0xFF) end
    end
    savestate.load(START_STATE, true)
    setup_character(st)
    if st.advanced then w32(MODE, u32(MODE) | 0x200) end
    coroutine.yield(); coroutine.yield()
    full_heal()
    client.speedmode(800); emu.limitframerate(false)
    local left, arrived = false, false
    for _ = 1, 900 do
        if st.advanced then w32(MODE, u32(MODE) | 0x200) end
        if not left and u16(HEADING) ~= 0 then
            left = true
            w32(HEADING, f.area); w16(LOC, f.loc); w16(0x03003E38, f.loc)
            -- the tutorial's beaten monster: its mark and its place in the list of
            -- groups would count for the boss room
            w32(0x0202D724, 0); w32(0x0202DC80, 0)
        end
        if not left then joypad.set({Up = true}) end
        coroutine.yield()
        if u16(0x03003320) == f.area and u16(0x0300331C) == f.loc then arrived = true; break end
    end
    for _ = 1, 170 do coroutine.yield() end   -- the room fades in
    if not fast then client.speedmode(100); emu.limitframerate(true) end
    full_heal()
    status(5, arrived and "Fight! (Herbs: 10)" or "Couldn't open the boss room: press Retry boss.")
end

-- first-time setup ------------------------------------------------------------------
local function exists(path)
    local f = io.open(path, "rb")
    if f then f:close() end
    return f ~= nil
end

local function wait(n, keys)
    for _ = 1, n do
        if keys then joypad.set(keys) end
        coroutine.yield()
    end
end

local function press(button, pause) wait(4, {[button] = true}); wait(pause) end

-- a copy of the player's ROM with PADDING zeros after it (the scaling of the side
-- bosses goes there)
local function make_rom_copy()
    local temp = ROM_COPY .. ".tmp"
    local out = io.open(temp, "wb")
    if not out then status(5, "Can't write to the script's folder. Unzip it somewhere else."); return false end
    local STEP = 4096
    for at = 0, CLEAN_SIZE - STEP, STEP do
        local t = memory.read_bytes_as_array(at, STEP, "ROM")
        out:write(string.char(table.unpack(t, t[0] and 0 or 1, t[0] and STEP - 1 or STEP)))
        if at % 0x100000 == 0 then
            status(5, string.format("Setup 1/2: copying your ROM... %d%%", at * 100 // CLEAN_SIZE))
            coroutine.yield()
        end
    end
    out:write(string.rep("\0", PADDING))
    out:close()
    os.remove(ROM_COPY)
    return os.rename(temp, ROM_COPY)
end

-- plays a new game until the tutorial's first room is left, and saves there
local function make_start_state()
    local temp = START_STATE .. ".tmp"
    client.speedmode(6400); emu.limitframerate(false)
    for try = 1, 3 do
        status(5, "Setup 2/2: starting a new game. Please don't press anything...")
        -- empty this copy's save, so "file 1" is a new game, and start over
        local blank = true
        for a = 0, memory.getmemorydomainsize("SRAM") - 4, 4 do
            if memory.read_u32_le(a, "SRAM") ~= 0xFFFFFFFF then blank = false; memory.write_u32_le(a, 0xFFFFFFFF, "SRAM") end
        end
        if emu.framecount() > 60 or not blank or try > 1 then joypad.set({Power = true}); coroutine.yield() end
        wait(900 + 300 * (try - 1))
        for _, p in ipairs({{"Start", 200}, {"A", 200}, {"A", 300}, {"A", 200}, {"A", 400}, {"A", 300}, {"A", 300}, {"Start", 200}, {"A", 300}}) do press(p[1], p[2]) end
        local n = 0
        while u16(0x02003C32) ~= 15 and n < 150 do n = n + 1; press(n % 2 == 0 and "Start" or "A", 56) end
        -- the tutorial: talk, beat the monster, walk to the castle
        local monster, seen, beaten, saved = 0x02006CAC, false, false, false
        for f = 1, 20000 do
            local keys, hp = {}, u16(monster + 0x5C)
            local here = u32(0x03005E44) == LOC and u16(LOC) == 12
            if here and u16(HEADING) == 1 and saved then
                os.remove(START_STATE)          -- the last one from before the exit
                return os.rename(temp, START_STATE)
            end
            if here and beaten and f % 8 == 0 and u32(0x03003E9C) < 0x8000 then savestate.save(temp, true); saved = true end
            if here and not beaten then
                if hp > 0 and hp < 100 then seen = true end
                if hp > 1 and hp < 100 then w16(monster + 0x5C, 1) end
                if seen and hp == 0 then beaten = true end
                if seen and f % 200 == 0 then w32(0x03003E98, u32(monster + 0x14)); w32(0x03003E9C, u32(monster + 0x18) + 0x1000) end
                keys = f % 20 < 4 and {A = true} or {Up = f % 20 == 10}
            elseif here then
                local x = u32(0x03003E98)
                keys = f % 40 < 4 and {A = true} or {Up = true, Left = x > 0x8800, Right = x < 0x8400}
            elseif f % 20 < 4 then keys.A = true end
            joypad.set(keys)
            coroutine.yield()
        end
    end
    return false
end

local ready = false

local function set_up()
    ready = false
    if emu.getsystemid() ~= "GBA" then status(5, "Open your Shining Soul II (USA) ROM, then this script again."); return end
    local size = memory.getmemorydomainsize("ROM")
    if size < CLEAN_SIZE or memory.hash_region(0, CLEAN_SIZE, "ROM"):upper() ~= CLEAN_SHA256 then
        status(5, "This isn't an unchanged Shining Soul II (USA) ROM.")
        return
    end
    if size < CLEAN_SIZE + PADDING then
        if not exists(ROM_COPY) and not make_rom_copy() then return end
        status(5, "Opening the ROM copy...")
        client.openrom(ROM_COPY)          -- BizHawk may start this script again here
        coroutine.yield(); coroutine.yield()
        if memory.getmemorydomainsize("ROM") < CLEAN_SIZE + PADDING then
            status(5, "Now open 'Shining Soul II (USA) - boss tester.gba' and this script.")
            return
        end
    end
    if not exists(START_STATE) then
        local ok = make_start_state()
        client.speedmode(100); emu.limitframerate(true)
        if not ok then status(5, "The setup didn't work. Close the script and open it again."); return end
    end
    ready = true
    status(5, "Ready. Press Retry boss to start, or pick another one.")
end

local function start(fn)
    if not ready then return end
    job = coroutine.create(fn)
end

local function go(df, ds)
    if job then return end
    if ds then
        stage = (stage - 1 + ds) % #D.stages + 1
        fight = 1
    elseif df then
        fight = (fight - 1 + df) % #D.stages[stage].fights + 1
    end
    start(run_fight)
end

-- the window ------------------------------------------------------------------------
local W = 560
form = forms.newform(W, 370, "SS2 boss tester")
local y = 8
for k = 1, 5 do labels[k] = forms.label(form, "", 8, y, W - 24, 20); y = y + 22 end
y = y + 4
forms.button(form, "< Previous boss", function() go(-1) end, 8, y, 130, 30)
forms.button(form, "Retry boss", function() go(0) end, 145, y, 110, 30)
forms.button(form, "Next boss >", function() go(1) end, 262, y, 130, 30)
y = y + 38
forms.button(form, "Change class", function()
    if job then return end
    class = class % #D.classes + 1; prim = 1; describe(); go(0)
end, 8, y, 130, 30)
forms.button(form, "Change main skill", function()
    if job then return end
    prim = prim % #D.classes[class].primary + 1; describe(); go(0)
end, 145, y, 140, 30)
forms.button(form, "Stat points", function()
    if job then return end
    points = points % #POINTS + 1; describe(); go(0)
end, 292, y, 110, 30)
y = y + 38
local fast_btn
fast_btn = forms.button(form, "Fast-forward: OFF", function()
    fast = not fast
    if fast then client.speedmode(800); emu.limitframerate(false) else client.speedmode(100); emu.limitframerate(true) end
    forms.settext(fast_btn, fast and "Fast-forward: ON" or "Fast-forward: OFF")
end, 8, y, 140, 30)
y = y + 38
forms.button(form, "< Previous stage", function() go(nil, -1) end, 8, y, 130, 30)
forms.button(form, "Next stage >", function() go(nil, 1) end, 145, y, 130, 30)
forms.button(form, "Full heal + 10 Herbs", function()
    if job then return end
    for n = 1, 10 do local s = 0x02003D6C + (n - 1) * 16; for a = s, s + 12, 4 do w32(a, 0) end; w16(s, 1) end
    full_heal(); status(5, "Healed, 10 Herbs.")
end, 282, y, 150, 30)

event.onexit(function()
    undo_writes()
    client.speedmode(100); emu.limitframerate(true)
    forms.destroy(form)
end)

describe()
-- lets another script run the fights
if BOSS_TESTER_EMBED then
    ready = true
    BOSS_TESTER = {
        data = D,
        pick = function(s, f, c, p, pt) stage, fight, class, prim, points = s, f, c, p, pt or 1 end,
        run = function()
            start(run_fight)
            while job do
                local ok, err = coroutine.resume(job)
                if not ok then error(err) end
                if coroutine.status(job) == "dead" then job = nil end
                emu.frameadvance()
            end
        end,
        pin = function() return level_pin end,
        done = function() undo_writes(); forms.destroy(form) end,
    }
    return
end

job = coroutine.create(set_up)
while true do
    if job then
        local ok, err = coroutine.resume(job)
        if not ok then status(5, "Error: " .. tostring(err)); job = nil
        elseif coroutine.status(job) == "dead" then job = nil end
    elseif level_pin and emu.framecount() % 20 == 0 then
        -- level and EXP stay at the stage's (kills don't level you)
        if u16(0x02003C3C) ~= level_pin.level then
            w16(0x02003C3C, level_pin.level)
        end
        w32(0x02003C38, level_pin.exp)
    end
    emu.frameadvance()
end
