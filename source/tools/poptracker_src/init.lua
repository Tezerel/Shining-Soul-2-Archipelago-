-- Shining Soul II -- Archipelago map tracker.
-- Source: tools/poptracker_src/ in the research repo; the pack is built by
-- tools/build_poptracker.py (scripts/data.lua is generated from the AP world).

ScriptHost:LoadScript("scripts/data.lua")
ScriptHost:LoadScript("scripts/logic.lua")
ScriptHost:LoadScript("scripts/skills.lua")   -- Lua items must exist before layouts load

Tracker:AddItems("items/items.json")
Tracker:AddMaps("maps/maps.json")
Tracker:AddLocations("locations/locations.json")
Tracker:AddLayouts("layouts/tracker.json")

if Archipelago then
    ScriptHost:LoadScript("scripts/archipelago.lua")
end
