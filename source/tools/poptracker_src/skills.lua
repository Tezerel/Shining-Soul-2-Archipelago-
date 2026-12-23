-- The character panel: the seed's class and its 8 skills (in the game's
-- slot order). Class and primary skill come from AP slot_data on connect;
-- each skill shows its level (= copies of its skill item received).
-- Click: +1, right-click: -1 (for manual tracking).

CLASS_NAME = nil
PRIMARY_SKILL = nil
SKILL_ITEMS = {}

local MAX_SKILL = 7

local function slugify(s)
    return (s:lower():gsub("[^a-z0-9]+", "_"):gsub("^_+", ""):gsub("_+$", ""))
end

function skill_level(slot)
    local it = SKILL_ITEMS[slot]
    return (it and it.ItemState.level) or 0
end

local function refresh_skill(it)
    local slot, level = it.ItemState.slot, it.ItemState.level
    local skills = CLASS_NAME and SKILLS_BY_CLASS[CLASS_NAME]
    local name = skills and skills[slot]
    local path = name and ("images/skills/" .. slugify(name) .. ".png") or ("images/skills/slot" .. slot .. ".png")
    local img = ImageReference:FromPackRelativePath(path)
    if level == 0 then img = ImageReference:FromImageReference(img, "@disabled") end
    it.Icon = img
    if name then
        local primary = (name == PRIMARY_SKILL) and " (primary skill)" or ""
        it.Name = name .. primary .. " -- Lv " .. level
    else
        it.Name = "Skill " .. slot .. " (connect to AP to see the class)"
    end
    it:SetOverlay(level > 0 and tostring(level) or "")
    if name and name == PRIMARY_SKILL then it:SetOverlayColor("#ffd94a") else it:SetOverlayColor("") end
end

local class_item = ScriptHost:CreateLuaItem()
class_item.ItemState = {}
class_item.CanProvideCodeFunc = function(self, code) return code == "class" end
class_item.ProvidesCodeFunc = function(self, code) return false end

local function refresh_class()
    if CLASS_NAME then
        class_item.Icon = ImageReference:FromPackRelativePath("images/classes/" .. slugify(CLASS_NAME) .. ".png")
        local primary = PRIMARY_SKILL and (" -- primary skill: " .. PRIMARY_SKILL) or ""
        class_item.Name = CLASS_NAME .. primary
    else
        class_item.Icon = ImageReference:FromPackRelativePath("images/items/class.png")
        class_item.Name = "Class (connect to AP)"
    end
    for _, it in ipairs(SKILL_ITEMS) do refresh_skill(it) end
end

for slot = 1, 8 do
    local it = ScriptHost:CreateLuaItem()
    it.ItemState = {slot = slot, level = 0}
    it.CanProvideCodeFunc = function(self, code) return code == "skill" .. slot end
    it.ProvidesCodeFunc = function(self, code) return code == "skill" .. slot and self.ItemState.level > 0 end
    it.OnLeftClickFunc = function(self) self:Set("level", math.min(MAX_SKILL, self.ItemState.level + 1)) end
    it.OnRightClickFunc = function(self) self:Set("level", math.max(0, self.ItemState.level - 1)) end
    it.PropertyChangedFunc = function(self, key, value) refresh_skill(self) end
    it.SaveFunc = function(self)
        return {level = self.ItemState.level, class = CLASS_NAME, primary = PRIMARY_SKILL}
    end
    it.LoadFunc = function(self, data)
        if data then
            CLASS_NAME = data.class or CLASS_NAME
            PRIMARY_SKILL = data.primary or PRIMARY_SKILL
            self:Set("level", data.level or 0)
            refresh_class()
        end
    end
    SKILL_ITEMS[slot] = it
end

function set_class(class_name, primary_skill)
    CLASS_NAME = SKILLS_BY_CLASS[class_name or ""] and class_name or nil
    PRIMARY_SKILL = primary_skill
    refresh_class()
end

function reset_skills()
    for _, it in ipairs(SKILL_ITEMS) do it:Set("level", 0) end
end

-- "<Class> <Skill>" (an AP skill item name without " Skill"): +1 level if
-- it's the tracked class's skill.
function add_skill(class_and_skill)
    if not CLASS_NAME then return end
    local prefix = CLASS_NAME .. " "
    if class_and_skill:sub(1, #prefix) ~= prefix then return end
    local skill = class_and_skill:sub(#prefix + 1)
    for slot, name in ipairs(SKILLS_BY_CLASS[CLASS_NAME]) do
        if name == skill then
            local it = SKILL_ITEMS[slot]
            it:Set("level", math.min(MAX_SKILL, it.ItemState.level + 1))
        end
    end
end

refresh_class()
