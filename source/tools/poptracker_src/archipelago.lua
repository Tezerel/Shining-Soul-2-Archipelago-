-- Archipelago autotracking: items received, locations checked, and the
-- class / primary skill from slot_data. Mappings are in scripts/data.lua.

CUR_INDEX = -1

local function section(code)
    return Tracker:FindObjectForCode(code)
end

-- The section of a location ID; a movable check's is in the dungeon this seed put it in.
local function section_of(id)
    local m = MOVABLE[id]
    if m then return section("@" .. DUNGEONS[PLACE[id]].pin .. "/" .. m.section) end
    return LOCATION_MAPPING[id] and section(LOCATION_MAPPING[id])
end

local function reset_everything(slot_data)
    set_moves(slot_data)
    for id in pairs(LOCATION_MAPPING) do
        local s = section_of(id)
        if s then s.AvailableChestCount = s.ChestCount end
    end
    for _, v in pairs(ITEM_MAPPING) do
        if v[1] == "unlock" then
            local it = Tracker:FindObjectForCode(v[2])
            if it then it.Active = false end
        end
    end
    for _, code in ipairs({"levels", "colosseum", "acolosseum"}) do
        local it = Tracker:FindObjectForCode(code)
        if it then it.AcquiredCount = 0 end
    end
    reset_skills()
    set_class(slot_data and slot_data.chosen_class, slot_data and slot_data.primary_skill_name)

    -- Locations this seed doesn't have (boss / colosseum options off) count
    -- as done, so they don't show as open checks.
    local present = {}
    for _, id in ipairs(Archipelago.CheckedLocations or {}) do present[id] = true end
    for _, id in ipairs(Archipelago.MissingLocations or {}) do present[id] = true end
    if next(present) then
        for id in pairs(LOCATION_MAPPING) do
            if not present[id] then
                if MOVABLE[id] then ABSENT[id] = true end
                local s = section_of(id)
                if s and s.AvailableChestCount > 0 then s.AvailableChestCount = s.AvailableChestCount - 1 end
            end
        end
    end
end

function onClear(slot_data)
    CUR_INDEX = -1
    Tracker.BulkUpdate = true
    local ok, err = pcall(reset_everything, slot_data)
    Tracker.BulkUpdate = false
    if not ok then print("ss2 tracker: onClear failed: " .. tostring(err)) end
end

function onItem(index, item_id, item_name, player_number)
    if index <= CUR_INDEX then return end
    CUR_INDEX = index
    local v = ITEM_MAPPING[item_id]
    if not v then return end           -- filler
    if v[1] == "unlock" then
        local it = Tracker:FindObjectForCode(v[2])
        if it then it.Active = true end
    elseif v[1] == "levels" or v[1] == "colosseum" or v[1] == "acolosseum" then
        local it = Tracker:FindObjectForCode(v[1])
        if it then it.AcquiredCount = it.AcquiredCount + v[2] end
    elseif v[1] == "skill" then
        add_skill(v[2])
    end
end

function onLocation(location_id, location_name)
    local s = section_of(location_id)
    if s and s.AvailableChestCount > 0 then s.AvailableChestCount = s.AvailableChestCount - 1 end
end

Archipelago:AddClearHandler("ss2 clear", onClear)
Archipelago:AddItemHandler("ss2 item", onItem)
Archipelago:AddLocationHandler("ss2 location", onLocation)
