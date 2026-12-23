-- Access logic, mirroring the AP world's rules.py:
--  * a dungeon needs its "Location Unlock" item (not Klantol, The First
--    Battle, Goblin Fort);
--  * a sphere-tagged dungeon also needs the primary skill at the sphere's
--    level, enough Level Ups, and every MANDATORY dungeon of earlier spheres
--    reachable (AP's "Cleared" events sit on reachable final-boss checks);
--  * The Last Battle needs its unlock + every Sphere 4 mandatory dungeon;
--  * Colosseum rank N needs N "Colosseum Rank Unlock" items, plus the primary
--    skill and levels of the sphere its monsters come from.
--  * Advanced mode (goal "Chaos in Advanced"): the same again with its own
--    unlocks, spheres 5-8 and Colosseum item, once Normal's Last Battle is open
--    (beating Normal's Chaos opens Advanced). Its dungeons are DUNGEONS[ADV_SLUG .. slug].
-- Tables (DUNGEONS, SPHERES, LAST_BATTLE) come from scripts/data.lua.

local function count(code)
    return Tracker:ProviderCountForCode(code)
end

function primary_level()
    local skills = CLASS_NAME and SKILLS_BY_CLASS[CLASS_NAME]
    if skills and PRIMARY_SKILL then
        for slot, name in ipairs(skills) do
            if name == PRIMARY_SKILL then return skill_level(slot) end
        end
    end
    -- Not connected yet (class unknown): use the best skill. Everyone starts with level 1.
    local best = 1
    for slot = 1, 8 do best = math.max(best, skill_level(slot)) end
    return best
end

-- Levels from Level Ups a sphere asks for; LEVEL_PERCENT = the option level_up_percentage (Sphere.levels_needed).
LEVEL_PERCENT = 100
local function levels_needed(s)
    return (s.char_level - 1) * LEVEL_PERCENT // 100
end

-- Every mandatory dungeon of spheres first..last reachable.
local function spheres_cleared(first, last)
    for s = first, last do
        for _, m in ipairs(SPHERES[s].mandatory) do
            if not can_enter(m) then return false end
        end
    end
    return true
end

function can_enter(slug)
    local d = DUNGEONS[slug]
    if not d then return false end
    if d.adv and not can_enter(LAST_BATTLE) then return false end
    if d.unlock and count(d.unlock) == 0 then return false end
    if slug == LAST_BATTLE then return spheres_cleared(1, 4) end
    if slug == ADV_LAST_BATTLE then return spheres_cleared(5, 8) end
    if d.sphere then
        local s = SPHERES[d.sphere]
        if s.primary > 0 and primary_level() < s.primary then return false end
        if count("levels") < levels_needed(s) then return false end
        if not spheres_cleared(d.adv and 5 or 1, d.sphere - 1) then return false end
    end
    return true
end

-- a = "a": Advanced mode's ranks.
function colosseum(n, sphere, a)
    local s = SPHERES[tonumber(sphere)]
    return count(a and "acolosseum" or "colosseum") >= tonumber(n) and primary_level() >= s.primary
        and count("levels") >= levels_needed(s)
end

-- A Normal dungeon's slug in the mode given (a = Advanced).
local function in_mode(slug, a)
    return a and (ADV_SLUG .. slug) or slug
end

-- What this seed's shuffles changed, from slot_data (set_moves; the usual game until then).
PLACE = {}        -- movable check's location ID -> dungeon slug
ZAVI_AREAS = {}   -- Zavi step's location ID -> dungeons its monster lives in (nil: its own dungeon)
CARD_SETS = {}    -- for each group of monsters: the dungeons it lives in (empty: MONSTER_AREAS)
ABSENT = {}       -- movable checks this seed doesn't have

local SLUGS = {}
for slug, d in pairs(DUNGEONS) do SLUGS[d.name] = slug end

local function slugs(names, a)
    local t = {}
    for _, n in ipairs(names) do if SLUGS[n] then t[#t + 1] = in_mode(SLUGS[n], a) end end
    return t
end

local HOME_SPHERE = {}
for _, slug in ipairs(STORY) do HOME_SPHERE[slug] = DUNGEONS[slug].sphere end

function set_moves(slot_data)
    slot_data = slot_data or {}
    LEVEL_PERCENT = math.floor(slot_data.level_percent or 100)
    local regions, areas = slot_data.quest_regions or {}, slot_data.zavi_areas or {}
    ZAVI_AREAS, CARD_SETS, ABSENT = {}, {}, {}
    for id, m in pairs(MOVABLE) do
        local moved = SLUGS[regions[m.key] or ""]
        PLACE[id] = moved and in_mode(moved, m.adv) or m.home
        if areas[m.key] then ZAVI_AREAS[id] = slugs(areas[m.key], m.adv) end
    end
    -- Dungeon order shuffle: another sphere for the main dungeons (Advanced: 4 higher).
    local moved = slot_data.dungeon_spheres or {}
    for _, s in pairs(SPHERES) do s.mandatory = {} end
    for _, slug in ipairs(STORY) do
        for _, a in ipairs({false, true}) do
            local d = DUNGEONS[in_mode(slug, a)]
            d.sphere = math.floor(moved[DUNGEONS[slug].name] or HOME_SPHERE[slug]) + (a and 4 or 0)
            table.insert(SPHERES[d.sphere].mandatory, in_mode(slug, a))
        end
    end
    for _, set in ipairs(slot_data.card_areas or {}) do CARD_SETS[#CARD_SETS + 1] = set end
end
set_moves(nil)

-- A movable check's section in the dungeon this seed put it in.
function place_code(id)
    local m = MOVABLE[id]
    return "@" .. DUNGEONS[PLACE[id]].pin .. "/" .. (PLACE[id] == m.home and m.section or m.away)
end

-- Visibility: is this movable check in this dungeon?
function here(id, slug)
    id = tonumber(id)
    return PLACE[id] == slug and not ABSENT[id]
end

local function any_open(list)
    for _, a in ipairs(list) do if can_enter(a) then return true end end
    return false
end

-- Zavi's card quest, step n: its dungeon, every earlier step, and some home of its monster.
-- a = "a": Advanced mode's Zavi.
function zavi(n, a)
    for i = 1, tonumber(n) do
        local id = (a and ADV_ZAVI or ZAVI)[i]
        if not can_enter(PLACE[id]) then return false end
        if ZAVI_AREAS[id] and not any_open(ZAVI_AREAS[id]) then return false end
    end
    return true
end

-- Collect All Monster Cards: every monster can be reached somewhere (a = "a": in Advanced mode).
function all_cards(a)
    if #CARD_SETS > 0 then
        for _, set in ipairs(CARD_SETS) do if not any_open(slugs(set, a)) then return false end end
        return true
    end
    for _, m in ipairs(MONSTER_AREAS) do
        if not can_enter(in_mode(m, a)) then return false end
    end
    return true
end
