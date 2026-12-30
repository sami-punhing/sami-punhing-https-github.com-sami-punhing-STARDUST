extends Node
## DB - static design data for ASHENBOUND: weapons, rarities, modifiers, skins, armor,
## enemies, bosses, regions, lore, quests and helpers. No scene state lives here.

var RARITIES: Array = []
var MODS: Array = []
var SKINS: Array = []
var WEAPONS: Dictionary = {}
var WEAPON_ORDER: Array = []
var ARMOR_SETS: Array = []
var ARMOR_PIECES: Dictionary = {}
var UPGRADES: Array = []
var BOONS: Array = []
var ENEMIES: Dictionary = {}
var ENEMY_ORDER: Array = []
var BOSSES: Dictionary = {}
var BOSS_ORDER: Array = []
var REGIONS: Array = []
var REGION_BY_ID: Dictionary = {}
var LORE: Dictionary = {}
var LORE_ORDER: Array = []
var ENDINGS: Dictionary = {}
var SKILL_KEYS: Array = ["light", "heavy", "special", "charged"]
var UPGRADE_BY_ID: Dictionary = {}

const TILE := 32
const VIEW_W := 1280
const VIEW_H := 720


func _init() -> void:
	_build_rarities()
	_build_mods()
	_build_skins()
	_build_weapons()
	_build_armor()
	_build_upgrades()
	_build_boons()
	_build_enemies()
	_build_bosses()
	_build_regions()
	_build_lore()
	_build_endings()


# ---------------------------------------------------------------------------
# RARITIES / MODS / SKINS
# ---------------------------------------------------------------------------
func _build_rarities() -> void:
	RARITIES = [
		{"id": "common", "name": "Common", "color": Color("#aab0bd"), "mult": 1.0, "mods": 0, "weight": 46.0},
		{"id": "uncommon", "name": "Uncommon", "color": Color("#6fd07a"), "mult": 1.18, "mods": 1, "weight": 29.0},
		{"id": "rare", "name": "Rare", "color": Color("#5aa7ff"), "mult": 1.38, "mods": 1, "weight": 15.0},
		{"id": "epic", "name": "Epic", "color": Color("#bd6bff"), "mult": 1.62, "mods": 2, "weight": 7.0},
		{"id": "legendary", "name": "Legendary", "color": Color("#ffb347"), "mult": 1.92, "mods": 2, "weight": 2.4},
		{"id": "mythic", "name": "Mythic", "color": Color("#ff5d6c"), "mult": 2.3, "mods": 3, "weight": 0.6},
	]


func _build_mods() -> void:
	MODS = [
		{"id": "burning", "name": "Burning", "desc": "Hits ignite enemies, burning them for 5 damage per second over 3s.", "color": Color("#ff8b32"), "element": "fire"},
		{"id": "freezing", "name": "Freezing", "desc": "Hits chill enemies, slowing them by 35% for 2.5s.", "color": Color("#7fe6ff"), "element": "ice"},
		{"id": "poisonous", "name": "Poisonous", "desc": "Hits poison enemies for 4 damage per second over 4s.", "color": Color("#8de04a"), "element": "poison"},
		{"id": "bleeding", "name": "Bleeding", "desc": "Hits cause bleeding: +25% damage taken while the wound lasts (4s).", "color": Color("#e24a5c"), "element": "blood"},
		{"id": "explosive", "name": "Explosive", "desc": "Every third hit with this weapon detonates a blast around the target.", "color": Color("#ffb347"), "element": "fire"},
		{"id": "lifestealing", "name": "Lifestealing", "desc": "Restores 1 health whenever this weapon lands a hit (2 on critical hits).", "color": Color("#d63b4a"), "element": "blood"},
		{"id": "shocking", "name": "Shocking", "desc": "Hits build stagger much faster and occasionally arc lightning to a nearby foe.", "color": Color("#c9f5ff"), "element": "shock"},
		{"id": "armorbreaking", "name": "Armor Breaking", "desc": "Hits shatter enemy armor, increasing damage they take by 20% for 5s.", "color": Color("#d9a06a"), "element": "physical"},
		{"id": "critical", "name": "Critical", "desc": "+14% critical strike chance and +25% critical damage.", "color": Color("#ffd15a"), "element": "physical"},
		{"id": "swift", "name": "Swift", "desc": "+18% attack speed with this weapon.", "color": Color("#8fe9f2"), "element": "physical"},
		{"id": "knockback", "name": "Impact", "desc": "+55% knockback and +15% stagger damage.", "color": Color("#c7b299"), "element": "physical"},
	]


func _build_skins() -> void:
	SKINS = [
		{"id": "rusted", "name": "Rusted", "tint": Color(1.0, 1.0, 1.0), "fx": Color("#bfd2e6"), "desc": "The weapon as it was found: scarred, plain, honest."},
		{"id": "royal", "name": "Royal", "tint": Color(1.0, 0.86, 0.55), "fx": Color("#ffd36b"), "desc": "Gilded fittings from the court of Elarion. Warm golden arcs."},
		{"id": "corrupted", "name": "Corrupted", "tint": Color(0.9, 0.58, 1.0), "fx": Color("#c46bff"), "desc": "Violet blight creeps along the metal. Unstable magenta energy."},
		{"id": "frozen", "name": "Frozen", "tint": Color(0.62, 0.88, 1.0), "fx": Color("#8fe9ff"), "desc": "Rimed in the crystal cold of the Hollow Mines."},
		{"id": "flameforged", "name": "Flameforged", "tint": Color(1.0, 0.64, 0.4), "fx": Color("#ff9a45"), "desc": "Quenched in the Citadel's furnaces. Embers cling to every edge."},
		{"id": "voidborn", "name": "Voidborn", "tint": Color(0.58, 0.44, 0.9), "fx": Color("#8a63ff"), "desc": "Forged from absence. Light bends away from the blade."},
		{"id": "bone", "name": "Bone", "tint": Color(0.97, 0.93, 0.82), "fx": Color("#e9e0c4"), "desc": "Bound in ancient ivory; pale sparks and dry rattling light."},
		{"id": "shadow", "name": "Shadow", "tint": Color(0.5, 0.44, 0.64), "fx": Color("#6f5a9a"), "desc": "Smoked in the Cursed Forest. Leaves a trailing smear of dusk."},
		{"id": "crystal", "name": "Crystal", "tint": Color(0.72, 1.0, 0.97), "fx": Color("#a6fff2"), "desc": "Fused with sunken crystal. Bright, glassy afterimages."},
		{"id": "ancient", "name": "Ancient Guardian", "tint": Color(0.72, 1.0, 0.66), "fx": Color("#a8ff7a"), "desc": "The emerald regalia of the first guardians. Reserved for those who learn the truth."},
	]


func skin_by_id(id: String) -> Dictionary:
	for s in SKINS:
		if s.id == id:
			return s
	return SKINS[0]


func rarity_by_index(i: int) -> Dictionary:
	return RARITIES[clampi(i, 0, RARITIES.size() - 1)]


func mod_by_id(id: String) -> Dictionary:
	for m in MODS:
		if m.id == id:
			return m
	return {}


# ---------------------------------------------------------------------------
# WEAPONS (25 originals)
# ---------------------------------------------------------------------------
func _melee(id: String, name: String, tag: String, dmg: float, interval: float, rng: float, kb: float, crit: float,
		combo: Array, desc: String, mechanic: String, special: String, special_name: String, special_cd: float,
		heavy_name: String, cost: int, extra: Dictionary = {}) -> Dictionary:
	var w := {
		"id": id, "name": name, "type": "melee", "tag": tag, "dmg": dmg, "interval": interval, "range": rng,
		"kb": kb, "crit": crit, "combo": combo, "desc": desc, "mechanic": mechanic, "special": special,
		"special_name": special_name, "special_cd": special_cd, "heavy_name": heavy_name, "cost": cost,
		"sfx": "atk_" + id, "icon": WEAPON_ORDER.size(), "charge_max": 0.9, "heavy_mult": 1.65,
		"heavy_arc": [-115.0, 85.0], "heavy_lunge": 14.0, "heavy_dur": 0.46, "heavy_kb": 1.45,
		"heavy_guard_break": true, "heavy_shape": "arc", "special_color": Color("#bfd2e6"),
	}
	for k in extra:
		w[k] = extra[k]
	return w


func _ranged(id: String, name: String, type: String, tag: String, dmg: float, interval: float, rng: float, kb: float, crit: float,
		shot: Dictionary, desc: String, mechanic: String, special: String, special_name: String, special_cd: float,
		heavy_name: String, cost: int, extra: Dictionary = {}) -> Dictionary:
	var w := {
		"id": id, "name": name, "type": type, "tag": tag, "dmg": dmg, "interval": interval, "range": rng,
		"kb": kb, "crit": crit, "shot": shot, "desc": desc, "mechanic": mechanic, "special": special,
		"special_name": special_name, "special_cd": special_cd, "heavy_name": heavy_name, "cost": cost,
		"sfx": "atk_" + id, "icon": WEAPON_ORDER.size(), "charge_max": 0.95, "heavy_mult": 1.65, "heavy_shots": 1,
		"special_color": shot.get("color", Color("#bfd2e6")),
	}
	for k in extra:
		w[k] = extra[k]
	return w


func _build_weapons() -> void:
	WEAPON_ORDER.clear()
	WEAPONS.clear()
	# ---------------- MELEE ----------------
	_add_weapon(_melee("rustfang", "Rustfang", "Sword", 14.0, 0.30, 70.0, 170.0, 0.08, [
		{"arc": [-75.0, 55.0], "reach": 1.0, "mult": 1.0, "lunge": 14.0, "dur": 0.26, "shape": "arc", "fx": "slash"},
		{"arc": [55.0, -75.0], "reach": 1.0, "mult": 1.08, "lunge": 14.0, "dur": 0.26, "shape": "arc", "fx": "slash"},
		{"arc": [-25.0, 25.0], "reach": 1.28, "mult": 1.5, "lunge": 26.0, "dur": 0.34, "shape": "thrust", "fx": "pierce", "spawn": "cinder_wave"},
	], "A soldier's shortsword, notched by years of retreat. Quick, forgiving, hungry for a third swing.",
		"Three-hit combo. The third thrust looses a short Cinder Wave projectile.",
		"cinder_dash", "Cinder Riposte", 5.0, "Ember Cleave", 0, {"special_color": Color("#ffb066"), "heavy_color": Color("#ffb066")}))

	_add_weapon(_melee("gravebreaker", "Gravebreaker", "Warhammer", 28.0, 0.62, 82.0, 360.0, 0.04, [
		{"arc": [-110.0, 75.0], "reach": 1.0, "mult": 1.0, "lunge": 10.0, "dur": 0.46, "shape": "arc", "fx": "blunt", "spawn": "mini_quake"},
		{"arc": [-85.0, 95.0], "reach": 1.12, "mult": 1.35, "lunge": 16.0, "dur": 0.52, "shape": "slam", "fx": "blunt", "spawn": "mini_quake"},
	], "A tomb-warden's hammer. Every swing is a verdict written in broken flagstones.",
		"Slow, crushing blows. Every slam sends out a short shockwave that staggers foes.",
		"quake_slam", "Grave Quake", 7.0, "Tomb Fall", 180, {"heavy_dur": 0.62, "heavy_arc": [-90.0, 95.0], "heavy_lunge": 8.0, "heavy_kb": 1.9, "special_color": Color("#ffca7a"), "heavy_color": Color("#ffca7a")}))

	_add_weapon(_melee("blood_reaper", "Blood Reaper", "Scythe", 17.0, 0.38, 88.0, 180.0, 0.10, [
		{"arc": [-125.0, 85.0], "reach": 1.0, "mult": 1.0, "lunge": 10.0, "dur": 0.32, "shape": "arc", "fx": "slash"},
		{"arc": [85.0, -125.0], "reach": 1.05, "mult": 1.06, "lunge": 10.0, "dur": 0.32, "shape": "arc", "fx": "slash"},
		{"arc": [-150.0, 110.0], "reach": 1.18, "mult": 1.28, "lunge": 16.0, "dur": 0.40, "shape": "arc", "fx": "slash"},
	], "A harvest tool from the Cursed Forest that learned to reap soldiers.",
		"Consecutive hits build Bloodrush: +5% damage per stack (max 10), fading after 4s.",
		"blood_whirl", "Crimson Reaping", 7.0, "Red Harvest", 160, {"passive": "bloodrush", "special_color": Color("#ff4d61"), "heavy_color": Color("#ff4d61")}))

	_add_weapon(_melee("twin_ashes", "Twin Ashes", "Daggers", 9.0, 0.20, 54.0, 80.0, 0.15, [
		{"arc": [-55.0, 45.0], "reach": 1.0, "mult": 1.0, "lunge": 16.0, "dur": 0.18, "shape": "arc", "fx": "slash"},
		{"arc": [45.0, -55.0], "reach": 1.0, "mult": 1.0, "lunge": 16.0, "dur": 0.18, "shape": "arc", "fx": "slash"},
		{"arc": [-55.0, 45.0], "reach": 1.0, "mult": 1.06, "lunge": 16.0, "dur": 0.18, "shape": "arc", "fx": "slash"},
		{"arc": [-75.0, 70.0], "reach": 1.2, "mult": 1.7, "lunge": 28.0, "dur": 0.28, "shape": "arc", "fx": "slash"},
	], "Two blackened knives that remember being forge tongs.",
		"Four-hit flurry. Strikes from behind deal +25% damage and bleed the target.",
		"shadow_flurry", "Ashen Flurry", 5.0, "Twin Fang", 60, {"passive": "backstab", "heavy_mult": 1.5, "heavy_dur": 0.36, "special_color": Color("#ff9a7a"), "heavy_color": Color("#ff9a7a")}))

	_add_weapon(_melee("iron_verdict", "Iron Verdict", "Greatsword", 32.0, 0.58, 96.0, 320.0, 0.05, [
		{"arc": [-100.0, 85.0], "reach": 1.0, "mult": 1.0, "lunge": 14.0, "dur": 0.44, "shape": "arc", "fx": "slash"},
		{"arc": [-125.0, 105.0], "reach": 1.12, "mult": 1.36, "lunge": 18.0, "dur": 0.50, "shape": "arc", "fx": "slash"},
	], "A blade too heavy for ceremony. Its edge settles arguments permanently.",
		"Hold Heavy to charge up to 3 crescents: release a wide arc and a piercing Crescent Wave.",
		"verdict_cleave", "Final Verdict", 7.0, "Verdict's Edge", 200, {"charge_max": 1.2, "heavy_mult": 1.5, "heavy_dur": 0.56, "heavy_arc": [-120.0, 105.0], "heavy_lunge": 12.0, "special_color": Color("#d7e4fb"), "heavy_color": Color("#d7e4fb")}))

	_add_weapon(_melee("storm_pike", "Storm Pike", "Spear", 16.0, 0.32, 120.0, 220.0, 0.10, [
		{"arc": [-16.0, 16.0], "reach": 1.0, "mult": 1.0, "lunge": 20.0, "dur": 0.26, "shape": "thrust", "fx": "pierce"},
		{"arc": [-18.0, 18.0], "reach": 1.08, "mult": 1.06, "lunge": 22.0, "dur": 0.26, "shape": "thrust", "fx": "pierce"},
		{"arc": [-22.0, 22.0], "reach": 1.24, "mult": 1.4, "lunge": 30.0, "dur": 0.34, "shape": "thrust", "fx": "pierce", "spawn": "pike_bolt"},
	], "A watchtower spear that still carries a scrap of the storm that killed its bearer.",
		"Longest reach of any blade. Every third thrust spits a chain of lightning down the line.",
		"storm_thrust", "Sky Splitter", 5.0, "Thunder Lunge", 170, {"passive": "longreach", "heavy_arc": [-20.0, 20.0], "heavy_lunge": 26.0, "heavy_dur": 0.40, "heavy_shape": "thrust", "special_color": Color("#a8f3ff"), "heavy_color": Color("#a8f3ff")}))

	_add_weapon(_melee("hollow_claws", "Hollow Claws", "Fist Weapons", 7.0, 0.16, 48.0, 60.0, 0.12, [
		{"arc": [-50.0, 40.0], "reach": 1.0, "mult": 1.0, "lunge": 10.0, "dur": 0.14, "shape": "arc", "fx": "claw"},
		{"arc": [40.0, -50.0], "reach": 1.0, "mult": 1.0, "lunge": 10.0, "dur": 0.14, "shape": "arc", "fx": "claw"},
		{"arc": [-50.0, 40.0], "reach": 1.04, "mult": 1.08, "lunge": 12.0, "dur": 0.14, "shape": "arc", "fx": "claw"},
		{"arc": [40.0, -50.0], "reach": 1.04, "mult": 1.08, "lunge": 12.0, "dur": 0.14, "shape": "arc", "fx": "claw"},
		{"arc": [-70.0, 75.0], "reach": 1.2, "mult": 1.8, "lunge": 22.0, "dur": 0.30, "shape": "arc", "fx": "claw", "launch": 330.0},
	], "Relics of a drowned order of brawlers. They hunger for the fifth blow.",
		"Five-hit rapid combo ending in a launching uppercut. You barely slow while swinging.",
		"hollow_barrage", "Hollow Barrage", 8.0, "Rising Hollow", 100, {"passive": "mobile", "heavy_mult": 1.55, "heavy_dur": 0.34, "heavy_arc": [-80.0, 85.0], "special_color": Color("#bfd2e6"), "heavy_color": Color("#bfd2e6")}))

	_add_weapon(_melee("bonecrusher", "Bonecrusher", "War Axe", 26.0, 0.52, 84.0, 300.0, 0.06, [
		{"arc": [-115.0, 75.0], "reach": 1.0, "mult": 1.0, "lunge": 12.0, "dur": 0.40, "shape": "arc", "fx": "slash", "armor_break": 3.0},
		{"arc": [75.0, -115.0], "reach": 1.1, "mult": 1.36, "lunge": 16.0, "dur": 0.46, "shape": "arc", "fx": "slash", "armor_break": 3.0},
	], "A butcher's axe from the cathedral crypts. Armor means little to it.",
		"Every hit shatters armor, increasing damage the target takes. Charged blows break guards.",
		"bone_cleave", "Marrow Split", 6.0, "Grave Splitter", 180, {"heavy_dur": 0.58, "heavy_arc": [-95.0, 100.0], "heavy_kb": 1.8, "special_color": Color("#e8e0c8"), "heavy_color": Color("#e8e0c8")}))

	_add_weapon(_melee("moonblade", "Moonblade", "Curved Sword", 15.0, 0.28, 76.0, 150.0, 0.18, [
		{"arc": [-105.0, 65.0], "reach": 1.0, "mult": 1.0, "lunge": 12.0, "dur": 0.24, "shape": "arc", "fx": "slash"},
		{"arc": [65.0, -105.0], "reach": 1.05, "mult": 1.06, "lunge": 12.0, "dur": 0.24, "shape": "arc", "fx": "slash"},
		{"arc": [-135.0, 115.0], "reach": 1.16, "mult": 1.32, "lunge": 18.0, "dur": 0.32, "shape": "arc", "fx": "slash", "spawn": "moon_wave"},
	], "Its curve catches light that isn't there. The third cut releases a crescent of moonlight.",
		"High critical chance. Heavy releases a piercing Moon Wave. Special blinks to a nearby foe.",
		"moon_blink", "Moonlit Blink", 4.0, "Crescent Fall", 160, {"passive": "moonwave", "heavy_projectile": "moon_wave", "special_color": Color("#cfe2ff"), "heavy_color": Color("#cfe2ff")}))

	_add_weapon(_melee("chainfang", "Chainfang", "Chain Weapon", 13.0, 0.36, 136.0, 160.0, 0.08, [
		{"arc": [-42.0, 42.0], "reach": 1.28, "mult": 1.0, "lunge": 8.0, "dur": 0.30, "shape": "arc", "fx": "chain"},
		{"arc": [-85.0, 85.0], "reach": 1.38, "mult": 1.14, "lunge": 10.0, "dur": 0.34, "shape": "arc", "fx": "chain"},
	], "A hooked chain-pike that drags its prey close enough for a private conversation.",
		"Long sweeping lashes hit several foes. Heavy whirls the chain in a full circle.",
		"chain_pull", "Hooked Verdict", 5.0, "Chain Cyclone", 160, {"heavy_shape": "spin", "heavy_arc": [-180.0, 180.0], "heavy_dur": 0.50, "heavy_lunge": 4.0, "special_color": Color("#c7b299"), "heavy_color": Color("#c7b299")}))

	_add_weapon(_melee("duskrend", "Duskrend", "Glaive", 19.0, 0.34, 104.0, 200.0, 0.10, [
		{"arc": [-150.0, 95.0], "reach": 1.0, "mult": 1.0, "lunge": 10.0, "dur": 0.30, "shape": "arc", "fx": "slash"},
		{"arc": [95.0, -150.0], "reach": 1.05, "mult": 1.06, "lunge": 10.0, "dur": 0.30, "shape": "arc", "fx": "slash"},
		{"arc": [-180.0, 180.0], "reach": 1.1, "mult": 1.32, "lunge": 14.0, "dur": 0.38, "shape": "spin", "fx": "slash"},
	], "A ceremonial glaive of the royal vanguard. Its third cut is a full spinning arc.",
		"Wide, sweeping crowd control. Special becomes a moving Whirlwind of repeated cuts.",
		"whirlwind", "Dusk Whirlwind", 7.0, "Evening Sweep", 190, {"heavy_shape": "spin", "heavy_arc": [-180.0, 180.0], "heavy_dur": 0.55, "heavy_lunge": 16.0, "special_color": Color("#b8c9ee"), "heavy_color": Color("#b8c9ee")}))

	# ---------------- RANGED ----------------
	_add_weapon(_ranged("ashen_bow", "Ashen Bow", "ranged", "Bow", 15.0, 0.40, 600.0, 120.0, 0.10, {
		"kind": "arrow", "speed": 740.0, "count": 1, "spread": 0.0, "pierce": 0, "radius": 7.0, "color": Color("#ffd9a0"),
		"gravity": 0.0, "lifetime": 1.1, "explode": 0.0, "homing": 0.0, "proj_scale": 1.0,
	}, "Cut from a tree that grew in the ashes of the old archery yard. Its arrows hiss when drawn.",
		"Long-range arrows. Heavy draws a charged piercing shot that can pass through three foes.",
		"arrow_volley", "Ashen Volley", 6.0, "Piercing Draw", 0, {"heavy_pierce": 3, "heavy_speed": 960.0, "heavy_shots": 1, "heavy_color": Color("#ffd9a0"), "special_color": Color("#ffd9a0")}))

	_add_weapon(_ranged("repeater_crossbow", "Repeater Crossbow", "ranged", "Crossbow", 8.0, 0.36, 560.0, 70.0, 0.06, {
		"kind": "bolt", "speed": 840.0, "count": 3, "spread": 0.045, "pierce": 0, "radius": 6.0, "color": Color("#d7e2f0"),
		"gravity": 0.0, "lifetime": 0.9, "explode": 0.0, "homing": 0.0, "burst": 3, "burst_gap": 0.06, "proj_scale": 1.0,
	}, "A clockwork arbalest rescued from the armory. Simplicity, repeated quickly.",
		"Each trigger looses a three-bolt burst. Heavy fires a wider five-bolt spread.",
		"barrage", "Repeater Barrage", 7.0, "Scatter Volley", 120, {"heavy_shots": 5, "heavy_spread": 0.16, "heavy_color": Color("#d7e2f0"), "special_color": Color("#d7e2f0")}))

	_add_weapon(_ranged("soul_cannon", "Soul Cannon", "ranged", "Hand Cannon", 30.0, 0.82, 520.0, 260.0, 0.04, {
		"kind": "orb", "speed": 430.0, "count": 1, "spread": 0.0, "pierce": 0, "radius": 13.0, "color": Color("#8ce8ff"),
		"gravity": 0.0, "lifetime": 1.6, "explode": 72.0, "homing": 0.0, "proj_scale": 1.15,
	}, "A brass thurible rebuilt into a cannon. It fires bottled souls, which are not best pleased about it.",
		"Slow explosive orbs. Hold Heavy to charge a much larger blast with a wider radius.",
		"soul_burst", "Soul Burst", 8.0, "Charged Wail", 190, {"heavy_mult": 1.6, "heavy_color": Color("#8ce8ff"), "special_color": Color("#8ce8ff")}))

	_add_weapon(_ranged("throwing_blades", "Throwing Blades", "ranged", "Throwing Knives", 11.0, 0.22, 380.0, 70.0, 0.22, {
		"kind": "dagger", "speed": 800.0, "count": 1, "spread": 0.0, "pierce": 1, "radius": 6.0, "color": Color("#d8e0ec"),
		"gravity": 0.0, "lifetime": 0.55, "explode": 0.0, "homing": 0.0, "proj_scale": 1.0,
	}, "A brace of balanced knives. They don't go far, but they rarely miss what matters.",
		"Very fast throws with high critical chance; each knife pierces one target. Heavy fans three blades.",
		"blade_fan", "Wheel of Knives", 5.0, "Three-Fang Fan", 90, {"heavy_shots": 3, "heavy_spread": 0.18, "heavy_pierce": 2, "heavy_color": Color("#d8e0ec"), "special_color": Color("#d8e0ec")}))

	_add_weapon(_ranged("flame_launcher", "Flame Launcher", "ranged", "Flame Projector", 6.0, 0.50, 185.0, 90.0, 0.04, {
		"kind": "flame", "speed": 640.0, "count": 4, "spread": 0.12, "pierce": 4, "radius": 12.0, "color": Color("#ff8b32"),
		"gravity": 0.0, "lifetime": 0.30, "explode": 0.0, "homing": 0.0, "proj_scale": 1.0, "status": "burning", "status_time": 3.0,
	}, "A bellows-fed projector from the Citadel forges. Short reach; long regrets.",
		"Short-range cone of flame that pierces through packs and sets them burning. Special lobs a fireball.",
		"fireball", "Cinder Lob", 7.0, "Furnace Breath", 150, {"heavy_mult": 1.35, "heavy_shots": 0, "heavy_color": Color("#ff8b32"), "special_color": Color("#ff8b32")}))

	_add_weapon(_ranged("frost_needle", "Frost Needle", "ranged", "Ice Lance", 12.0, 0.30, 620.0, 90.0, 0.12, {
		"kind": "ice", "speed": 960.0, "count": 1, "spread": 0.0, "pierce": 2, "radius": 6.0, "color": Color("#9eeeff"),
		"gravity": 0.0, "lifetime": 0.9, "explode": 0.0, "homing": 0.0, "proj_scale": 1.0, "status": "freezing", "status_time": 2.5,
	}, "A sliver of mine-crystal set in a bone stock. The cold it leaves behind is not natural.",
		"Fast shards that pierce two foes and chill them. Special unleashes a freezing Frost Nova around you.",
		"frost_nova", "Frost Nova", 7.0, "Trident of Rime", 130, {"heavy_shots": 3, "heavy_spread": 0.14, "heavy_color": Color("#9eeeff"), "special_color": Color("#9eeeff")}))

	_add_weapon(_ranged("phantom_daggers", "Phantom Daggers", "ranged", "Spectral Knives", 10.0, 0.26, 520.0, 60.0, 0.15, {
		"kind": "phantom", "speed": 600.0, "count": 2, "spread": 0.10, "pierce": 0, "radius": 7.0, "color": Color("#c2a4ff"),
		"gravity": 0.0, "lifetime": 1.5, "explode": 0.0, "homing": 5.5, "proj_scale": 1.0,
	}, "Knives that were never forged, only remembered. They seek the warmth of the living.",
		"Fires two homing spectral daggers. Special releases a storm of ten that hunt on their own.",
		"dagger_storm", "Wraith Storm", 7.0, "Triple Haunt", 170, {"heavy_shots": 3, "heavy_spread": 0.16, "heavy_color": Color("#c2a4ff"), "special_color": Color("#c2a4ff")}))

	_add_weapon(_ranged("cinder_javelin", "Cinder Javelin", "ranged", "Javelin", 24.0, 0.62, 640.0, 200.0, 0.08, {
		"kind": "javelin", "speed": 700.0, "count": 1, "spread": 0.0, "pierce": 2, "radius": 9.0, "color": Color("#ffb04a"),
		"gravity": 260.0, "lifetime": 1.3, "explode": 72.0, "homing": 0.0, "proj_scale": 1.1, "status": "burning", "status_time": 3.0,
	}, "A siege javelin wrapped in oil-soaked rags. It was meant for gates, not people.",
		"Heavy javelins pierce two foes and burst on impact. Special calls down four javelins at your aim.",
		"javelin_rain", "Cinder Rain", 8.0, "Siege Throw", 200, {"heavy_mult": 1.55, "heavy_pierce": 4, "heavy_color": Color("#ffb04a"), "special_color": Color("#ffb04a")}))

	# ---------------- MAGIC ----------------
	_add_weapon(_ranged("void_staff", "Void Staff", "magic", "Staff", 22.0, 0.62, 520.0, 140.0, 0.08, {
		"kind": "void_orb", "speed": 370.0, "count": 1, "spread": 0.0, "pierce": 2, "radius": 12.0, "color": Color("#b084ff"),
		"gravity": 0.0, "lifetime": 1.6, "explode": 0.0, "homing": 0.0, "pull": 70.0, "proj_scale": 1.1, "status": "shocking", "status_time": 1.0,
	}, "A staff crowned with a caged absence. The orb it fires drags enemies toward its passing.",
		"Slow void orbs pierce and pull foes together. Special opens a Singularity that gathers and grinds them.",
		"singularity", "Singularity", 8.0, "Collapsing Star", 200, {"heavy_mult": 1.55, "heavy_color": Color("#b084ff"), "special_color": Color("#b084ff")}))

	_add_weapon(_ranged("ember_wand", "Ember Wand", "magic", "Wand", 10.0, 0.24, 520.0, 80.0, 0.10, {
		"kind": "fire_bolt", "speed": 720.0, "count": 1, "spread": 0.0, "pierce": 0, "radius": 8.0, "color": Color("#ffb347"),
		"gravity": 0.0, "lifetime": 1.0, "explode": 0.0, "homing": 0.0, "proj_scale": 1.0, "status": "burning", "status_time": 3.0,
	}, "A wand of red wood that smoulders patiently between spells. Warm to hold, warmer to be hit by.",
		"Rapid burning bolts. Heavy looses a three-bolt fan. Special erupts in a ring of fire around you.",
		"flame_nova", "Ember Halo", 6.0, "Triple Spark", 90, {"heavy_shots": 3, "heavy_spread": 0.16, "heavy_color": Color("#ffb347"), "special_color": Color("#ffb347")}))

	_add_weapon(_ranged("frost_orb", "Frost Orb", "magic", "Orb", 18.0, 0.55, 520.0, 130.0, 0.06, {
		"kind": "frost_orb", "speed": 320.0, "count": 1, "spread": 0.0, "pierce": 3, "radius": 13.0, "color": Color("#8fe9ff"),
		"gravity": 0.0, "lifetime": 1.7, "explode": 0.0, "homing": 0.0, "proj_scale": 1.15, "status": "freezing", "status_time": 2.5,
	}, "A shard of the underground lake, bound in a cage of brass. It hums when the air grows warm.",
		"Slow, piercing orbs that chill. Heavy charges a freezing blast. Special looses a giant orb that shatters into shards.",
		"frozen_orb", "Glacier Shard", 8.0, "Icefall", 190, {"heavy_mult": 1.55, "heavy_explode": 86.0, "heavy_color": Color("#8fe9ff"), "special_color": Color("#8fe9ff")}))

	_add_weapon(_ranged("storm_grimoire", "Storm Grimoire", "magic", "Tome", 16.0, 0.46, 430.0, 60.0, 0.12, {
		"kind": "lightning", "speed": 0.0, "count": 1, "spread": 0.0, "pierce": 0, "radius": 0.0, "color": Color("#c9f5ff"),
		"gravity": 0.0, "lifetime": 0.1, "explode": 0.0, "homing": 0.0, "chain": 3, "proj_scale": 1.0, "status": "shocking", "status_time": 1.0,
	}, "A weather journal kept by a mad acolyte. Its pages strike like a whip when read aloud.",
		"Instant chain lightning leaps between up to 3 foes. Heavy charges a longer, stunning chain. Special calls a thunderstorm.",
		"thunderstorm", "Thunderstorm", 7.0, "Chained Verdict", 200, {"heavy_mult": 1.6, "special_color": Color("#c9f5ff"), "heavy_color": Color("#c9f5ff")}))

	_add_weapon(_ranged("blood_sigil", "Blood Sigil", "magic", "Sigil", 14.0, 0.40, 520.0, 90.0, 0.10, {
		"kind": "blood", "speed": 660.0, "count": 1, "spread": 0.0, "pierce": 1, "radius": 9.0, "color": Color("#e24a5c"),
		"gravity": 0.0, "lifetime": 1.0, "explode": 0.0, "homing": 0.0, "proj_scale": 1.0, "status": "bleeding", "status_time": 3.0, "heal_on_hit": 1.0,
	}, "A seal carved from a martyr's rib. It demands blood, and shares a little of what it takes.",
		"Blood bolts pierce one foe and heal you for 1 per hit. Heavy is a long lance that heals more. Special: Blood Pact.",
		"blood_pact", "Blood Pact", 8.0, "Crimson Lance", 180, {"heavy_pierce": 4, "heavy_heal": 2.0, "heavy_mult": 1.55, "heavy_color": Color("#e24a5c"), "special_color": Color("#e24a5c")}))

	_add_weapon(_ranged("wraith_bell", "Wraith Bell", "magic", "Bell", 18.0, 0.50, 480.0, 170.0, 0.06, {
		"kind": "wave", "speed": 400.0, "count": 1, "spread": 0.0, "pierce": 99, "radius": 22.0, "color": Color("#9df2ff"),
		"gravity": 0.0, "lifetime": 1.1, "explode": 0.0, "homing": 0.0, "proj_scale": 1.2,
	}, "A bronze bell that still tolls for a congregation long since drowned. Its note staggers the living.",
		"Ringing waves pass through all enemies and stagger them. Special tolls three expanding rings around you.",
		"funeral_toll", "Funeral Toll", 8.0, "Great Knell", 210, {"heavy_mult": 1.55, "heavy_color": Color("#9df2ff"), "special_color": Color("#9df2ff")}))


func _add_weapon(w: Dictionary) -> void:
	WEAPON_ORDER.append(w.id)
	WEAPONS[w.id] = w


func weapon(id: String) -> Dictionary:
	return WEAPONS.get(id, WEAPONS["rustfang"])


func item_display_name(inst: Dictionary) -> String:
	var w := weapon(inst.get("base", "rustfang"))
	var prefix := ""
	var mods: Array = inst.get("mods", [])
	if mods.size() > 0:
		prefix = mod_by_id(mods[0]).get("name", "") + " "
	return prefix + w.name


func weapon_type_label(w: Dictionary) -> String:
	var t: String = w.type
	return {"melee": "Melee", "ranged": "Ranged", "magic": "Magic"}.get(t, "Melee")


# ---------------------------------------------------------------------------
# ARMOR
# ---------------------------------------------------------------------------
func _piece(set_id: String, slot: String, name: String, stats: Dictionary, desc: String) -> Dictionary:
	return {"id": set_id + "_" + slot, "set": set_id, "slot": slot, "name": name, "stats": stats, "desc": desc}


func _build_armor() -> void:
	ARMOR_SETS.clear()
	ARMOR_PIECES.clear()
	var defs := [
		{"id": "fallen", "name": "Fallen Knight", "desc": "The gear of a soldier who never came home. It remembers every road.", "bonus": {"soul_gain": 0.15}, "bonus_text": "Set: +15% souls from enemies.",
			"pieces": {
				"helm": _piece("fallen", "helm", "Fallen Helm", {"def": 2, "res": 2, "special": {"soul_gain": 0.02}}, "A dented hooded helm."),
				"chest": _piece("fallen", "chest", "Fallen Plate", {"def": 4, "special": {"soul_gain": 0.03}}, "Blue-black plate over a threadbare tabard."),
				"boots": _piece("fallen", "boots", "Fallen Greaves", {"def": 1, "speed": 2.0, "special": {"soul_gain": 0.02}}, "Worn boots that still know the way."),
			}},
		{"id": "royal", "name": "Royal Guard", "desc": "Gilded armor of the crown's chosen. It carries old authority and old stubbornness.", "bonus": {"heal_bonus": 0.25}, "bonus_text": "Set: +25% healing from all sources.",
			"pieces": {
				"helm": _piece("royal", "helm", "Royal Visor", {"def": 3, "res": 3, "special": {}}, "A crested visor with gold inlay."),
				"chest": _piece("royal", "chest", "Royal Cuirass", {"def": 6, "speed": -2.0, "special": {}}, "Heavy ceremonial plate."),
				"boots": _piece("royal", "boots", "Royal Sabatons", {"def": 2, "speed": 1.0, "special": {}}, "Gilded boots with crimson spurs."),
			}},
		{"id": "shadow", "name": "Shadow Hunter", "desc": "Cloth and lacquered leather from the Cursed Forest. It moves like smoke and strikes before it is seen.", "bonus": {"air_dash": 1}, "bonus_text": "Set: +1 air dash charge.",
			"pieces": {
				"helm": _piece("shadow", "helm", "Shadow Hood", {"def": 1, "crit": 2.0, "speed": 2.0, "special": {}}, "A deep hood with violet eyeshine."),
				"chest": _piece("shadow", "chest", "Shadow Jerkin", {"def": 3, "speed": 3.0, "dash_cd": 6.0, "special": {}}, "Light, quiet, and hard to hold."),
				"boots": _piece("shadow", "boots", "Shadow Treads", {"def": 1, "speed": 4.0, "dash_cd": 6.0, "special": {}}, "Silent boots that barely touch stone."),
			}},
		{"id": "flame", "name": "Flame Warden", "desc": "Smith's plate quenched in dragon-oil. The Citadel's heat no longer frightens it.", "bonus": {"lava_ward": 1.0}, "bonus_text": "Set: Lava and burning ground harm you 75% less.",
			"pieces": {
				"helm": _piece("flame", "helm", "Flame Horns", {"def": 3, "res": 8.0, "special": {}}, "A horned helm streaked with soot."),
				"chest": _piece("flame", "chest", "Flame Harness", {"def": 5, "res": 10.0, "special": {}}, "Scorched plate with an ember glow."),
				"boots": _piece("flame", "boots", "Flame Striders", {"def": 2, "res": 6.0, "speed": 2.0, "special": {}}, "Boots that leave scorched prints."),
			}},
		{"id": "bone", "name": "Bone Warrior", "desc": "Ivory plates taken from a grateful dead king. They rattle when danger is near, and sing when foes fall.", "bonus": {"lifesteal_kill": 2.0}, "bonus_text": "Set: Restore 2 health on every kill.",
			"pieces": {
				"helm": _piece("bone", "helm", "Bone Crown", {"def": 3, "crit": 1.0, "special": {}}, "An antlered crown of ancient bone."),
				"chest": _piece("bone", "chest", "Bone Cuirass", {"def": 5, "speed": 1.0, "special": {}}, "Rib-like plates fused to leather."),
				"boots": _piece("bone", "boots", "Bone Greaves", {"def": 2, "special": {}}, "Greaves carved from fossil bone."),
			}},
		{"id": "crystal", "name": "Crystal Guardian", "desc": "Faceted armor grown, not forged. It rings like glass when struck and sharpens every instinct.", "bonus": {"parry_master": 1.0}, "bonus_text": "Set: Parry window +0.12s and parry shock +50%.",
			"pieces": {
				"helm": _piece("crystal", "helm", "Crystal Crest", {"def": 2, "crit": 1.0, "special": {}}, "Shards of clear crystal rise from the brow."),
				"chest": _piece("crystal", "chest", "Crystal Plate", {"def": 4, "res": 4.0, "special": {}}, "Translucent plate that scatters light."),
				"boots": _piece("crystal", "boots", "Crystal Treads", {"def": 1, "dash_cd": 3.0, "special": {}}, "Faceted boots that ring on stone."),
			}},
		{"id": "void", "name": "Void Assassin", "desc": "A suit spun from the space between moments. It cuts deeper than any edge should.", "bonus": {"crit_damage": 0.35}, "bonus_text": "Set: +35% critical damage.",
			"pieces": {
				"helm": _piece("void", "helm", "Void Mask", {"def": 1, "crit": 3.0, "special": {}}, "A mask that swallows the light."),
				"chest": _piece("void", "chest", "Void Shroud", {"def": 3, "crit": 2.0, "speed": 2.0, "special": {}}, "A cloak of absolute night."),
				"boots": _piece("void", "boots", "Void Steps", {"def": 1, "crit": 2.0, "speed": 2.0, "dash_cd": 4.0, "special": {}}, "Steps that leave afterimages."),
			}},
		{"id": "hollow", "name": "Hollow Saint", "desc": "Pale vestments of the drowned clergy. They remember every prayer, and answer a few.", "bonus": {"ultimate_charge": 0.4, "heal_bonus": 0.1}, "bonus_text": "Set: +40% ultimate charge and +10% healing.",
			"pieces": {
				"helm": _piece("hollow", "helm", "Hollow Halo", {"def": 1, "res": 5.0, "special": {}}, "A faint, broken halo hangs above the helm."),
				"chest": _piece("hollow", "chest", "Hollow Vestment", {"def": 5, "res": 5.0, "special": {}}, "Pale cloth over silvered plate."),
				"boots": _piece("hollow", "boots", "Hollow Sandals", {"speed": 1.0, "res": 2.0, "special": {}}, "Simple sandals, strangely dry."),
			}},
	]
	for d in defs:
		var set_dict := {"id": d.id, "name": d.name, "desc": d.desc, "bonus": d.bonus, "bonus_text": d.bonus_text, "pieces": []}
		for slot in ["helm", "chest", "boots"]:
			var p: Dictionary = d.pieces[slot]
			set_dict.pieces.append(p.id)
			ARMOR_PIECES[p.id] = p
		ARMOR_SETS.append(set_dict)


func armor_set(id: String) -> Dictionary:
	for s in ARMOR_SETS:
		if s.id == id:
			return s
	return ARMOR_SETS[0]


func armor_piece(id: String) -> Dictionary:
	return ARMOR_PIECES.get(id, {})


# ---------------------------------------------------------------------------
# PERMANENT UPGRADES / TEMPORARY BOONS
# ---------------------------------------------------------------------------
func _build_upgrades() -> void:
	UPGRADES = [
		{"id": "vitality", "name": "Ashen Vitality", "desc": "+15 maximum health per rank.", "max": 5, "costs": [60, 100, 150, 220, 300], "icon": 3},
		{"id": "flasks", "name": "Deep Vials", "desc": "+1 healing charge and +8% healing per rank.", "max": 3, "costs": [80, 150, 240], "icon": 4},
		{"id": "ashes", "name": "Ashen Edge", "desc": "+7% weapon damage per rank.", "max": 4, "costs": [90, 160, 250, 360], "icon": 0},
		{"id": "wings", "name": "Ashen Wings", "desc": "Unlocks double jump. (Also granted by the Iron Regent.)", "max": 1, "costs": [140], "icon": 6, "requires": "iron_regent"},
		{"id": "emberstep", "name": "Ember Step", "desc": "Rank 1: +1 air dash charge. Rank 2: -15% dash cooldown.", "max": 2, "costs": [180, 300], "icon": 6, "requires": "iron_regent"},
		{"id": "judgment", "name": "Ashen Judgment", "desc": "Unlocks the ultimate ability: press T to unleash Ashen Judgment.", "max": 1, "costs": [260], "icon": 12, "requires": "iron_regent"},
		{"id": "fortune", "name": "Cinder Fortune", "desc": "+10% souls and +6% rare loot chance per rank.", "max": 3, "costs": [100, 180, 280], "icon": 5},
		{"id": "sockets", "name": "Ashen Sockets", "desc": "+1 Ash Boon slot per rank.", "max": 2, "costs": [140, 260], "icon": 12, "requires": "buried_titan"},
		{"id": "fever", "name": "Cinder Fever", "desc": "+1s Ember Fever chain window and +8% chain soul bonus per rank.", "max": 3, "costs": [120, 200, 300], "icon": 12, "requires": "iron_regent"},
	]
	UPGRADE_BY_ID.clear()
	for u in UPGRADES:
		UPGRADE_BY_ID[u.id] = u


func _build_boons() -> void:
	BOONS = [
		{"id": "wrath", "name": "Wrath of Ash", "desc": "+15% damage dealt.", "color": Color("#ff8b5a")},
		{"id": "alacrity", "name": "Alacrity", "desc": "+12% attack speed.", "color": Color("#ffd36b")},
		{"id": "cruelty", "name": "Cruelty", "desc": "+10% critical chance and +20% critical damage.", "color": Color("#ff5d6c")},
		{"id": "ward", "name": "Ashen Ward", "desc": "-15% damage taken.", "color": Color("#7fb8e6")},
		{"id": "emberhide", "name": "Emberhide", "desc": "+30% resistance to elemental and hazard damage.", "color": Color("#ff9a45")},
		{"id": "stormdash", "name": "Stormdash", "desc": "Dashing through enemies deals 28 damage.", "color": Color("#9eeeff")},
		{"id": "leech", "name": "Cinder Leech", "desc": "Restore 2 health for every enemy killed.", "color": Color("#d63b4a")},
		{"id": "greed", "name": "Grave Greed", "desc": "+25% souls gained.", "color": Color("#ffd15a")},
		{"id": "executioner", "name": "Executioner", "desc": "+25% damage to staggered or weakened enemies.", "color": Color("#c9a257")},
		{"id": "fleetfoot", "name": "Fleetfoot", "desc": "+9% movement speed.", "color": Color("#8fe9f2")},
		{"id": "flaming_edge", "name": "Flaming Edge", "desc": "Your attacks ignite enemies.", "color": Color("#ff8b32")},
		{"id": "frostbite", "name": "Frostbite", "desc": "Your attacks chill enemies, slowing them.", "color": Color("#7fe6ff")},
		{"id": "combo_master", "name": "Combo Master", "desc": "Combo damage bonus builds twice as fast and lasts longer.", "color": Color("#ffb347")},
		{"id": "guardian_angel", "name": "Guardian Angel", "desc": "Once per run, survive a fatal blow with 1 health and a burst of force.", "color": Color("#e8f4ff")},
		{"id": "thorns", "name": "Ashen Thorns", "desc": "A successful parry releases a shockwave for 36 damage.", "color": Color("#c9a257")},
		{"id": "vampiric_special", "name": "Soul Siphon", "desc": "Weapon specials heal 3 health per enemy hit.", "color": Color("#bd6bff")},
	]


func boon_by_id(id: String) -> Dictionary:
	for b in BOONS:
		if b.id == id:
			return b
	return {}


# ---------------------------------------------------------------------------
# ENEMIES (39 types)
# ---------------------------------------------------------------------------
func _enemy(idx: int, id: String, name: String, role: String, hp: float, dmg: float, speed: float, atk_range: float,
		aggro: float, atk_cd: float, telegraph: float, souls: int, weakness: String, desc: String, extra: Dictionary = {}) -> Dictionary:
	var e := {
		"index": idx, "id": id, "name": name, "role": role, "hp": hp, "dmg": dmg, "speed": speed,
		"atk_range": atk_range, "aggro": aggro, "atk_cd": atk_cd, "telegraph": telegraph, "souls": souls,
		"weakness": weakness, "desc": desc, "scale": 1.0, "guard": 0.0, "explode_radius": 0.0, "proj": "orb",
		"proj_speed": 380.0, "proj_count": 1, "proj_spread": 0.0, "shockwave": false, "stun_resist": 0.0,
		"burn_resist": 0.0, "chill_resist": 0.0, "armor": 0.0, "fly": false, "teleports": false,
		"summon": "", "heals": false, "color": Color("#ffcf6a"), "regions": [],
	}
	for k in extra:
		e[k] = extra[k]
	return e


func _build_enemies() -> void:
	ENEMY_ORDER.clear()
	ENEMIES.clear()
	var defs: Array = [
		_enemy(0, "fallen_soldier", "Fallen Soldier", "grunt", 38, 10, 92, 48, 390, 1.15, 0.38, 9, "Parry his overhead slash, or dash behind him.", "A castle guard who never received the order to stand down.", {"regions": ["fallen"], "color": Color("#ffcf6a")}),
		_enemy(1, "rust_knight", "Rust Knight", "grunt", 80, 16, 78, 64, 400, 1.35, 0.46, 20, "Slow wind-ups. Sidestep the greatsword and punish.", "A knight in oxidized plate, still loyal to a dead oath.", {"regions": ["fallen"], "scale": 1.16, "color": Color("#ff8a5a"), "armor": 0.15}),
		_enemy(2, "corrupted_hound", "Corrupted Hound", "charger", 30, 9, 150, 150, 420, 1.4, 0.40, 9, "Dash sideways when it lowers its head; it cannot turn mid-lunge.", "A hunting dog twisted by the blight into a thing of spines and hunger.", {"regions": ["fallen"], "color": Color("#ff5a6e")}),
		_enemy(3, "crossbow_guard", "Crossbow Guard", "ranged", 34, 9, 74, 420, 440, 1.7, 0.55, 10, "Parry the bolt or close the distance during the reload.", "A rooftop sentry with a hair trigger and poor eyesight.", {"regions": ["fallen"], "proj": "bolt", "proj_speed": 520.0, "color": Color("#ffd36b")}),
		_enemy(4, "shielded_watchman", "Shielded Watchman", "shield", 70, 12, 64, 52, 380, 1.5, 0.5, 16, "Frontal light attacks are blocked. Parry his bash or strike from behind.", "A gate watchman behind a tower shield. Patient. Immovable. Stubborn.", {"regions": ["fallen"], "guard": 0.75, "scale": 1.12, "color": Color("#ffe08a")}),
		_enemy(5, "iron_juggernaut", "Iron Juggernaut", "heavy", 140, 20, 54, 84, 420, 2.0, 0.72, 32, "Very slow. Jump his ground-slam or parry the shockwave.", "A siege suit of armor that outlived the soldier inside it.", {"regions": ["fallen", "hollow_mines"], "scale": 1.24, "shockwave": true, "color": Color("#ff6a4a"), "stun_resist": 0.35, "armor": 0.2}),
		_enemy(6, "cave_crawler", "Cave Crawler", "leaper", 32, 8, 130, 46, 360, 1.1, 0.32, 8, "Fragile. Hit it before it pounces, or dash under the leap.", "A many-legged scavenger that hunts by vibration.", {"regions": ["hollow_mines"], "color": Color("#f2d568")}),
		_enemy(7, "crystal_spider", "Crystal Spider", "spitter", 46, 9, 86, 380, 440, 1.9, 0.5, 13, "Its three-shard fan has gaps; close in after it fires.", "A spider that grew a lattice of razor crystal through its shell.", {"regions": ["hollow_mines"], "proj": "shard", "proj_speed": 430.0, "proj_count": 3, "proj_spread": 0.22, "color": Color("#aef7ff")}),
		_enemy(8, "shadow_bat", "Shadow Bat", "flyer", 22, 7, 160, 42, 420, 1.3, 0.3, 7, "Low health. Any ranged attack or upward slash drops it.", "A cave bat that drinks lamplight and leaves only darkness.", {"regions": ["hollow_mines", "cursed_forest"], "fly": true, "color": Color("#ff5a6e")}),
		_enemy(9, "crystal_archer", "Crystal Archer", "ranged", 42, 12, 80, 520, 480, 1.8, 0.55, 14, "Its arrows are fast but can be parried back. Rush it down.", "A blind archer who sees through the crystal shards in her bow.", {"regions": ["hollow_mines"], "proj": "arrow", "proj_speed": 760.0, "proj_count": 2, "proj_spread": 0.06, "scale": 1.05, "color": Color("#b8f6ff")}),
		_enemy(10, "stone_brute", "Stone Brute", "heavy", 130, 20, 54, 88, 420, 2.1, 0.76, 30, "The slam sends a shockwave along the ground. Jump it, then punish.", "A mound of animated masonry with a grudge against architecture.", {"regions": ["hollow_mines"], "scale": 1.24, "shockwave": true, "color": Color("#ffcf6a"), "stun_resist": 0.4, "armor": 0.2}),
		_enemy(11, "explosive_miner", "Explosive Miner", "bomber", 26, 24, 132, 46, 430, 1.25, 0.35, 12, "Kill it at range or dash away before the fuse ends. Chain reactions hurt its friends.", "A miner who found something volatile and decided to share it.", {"regions": ["hollow_mines"], "explode_radius": 86.0, "color": Color("#ffb347")}),
		_enemy(12, "burrowing_worm", "Burrowing Worm", "charger", 66, 14, 150, 170, 460, 1.8, 0.45, 18, "Watch the dust trail. It cannot turn once it erupts.", "A segmented worm with a ring of grinding mandibles.", {"regions": ["hollow_mines"], "scale": 1.1, "burrow": true, "color": Color("#ffd06a"), "stun_resist": 0.2}),
		_enemy(13, "poison_spitter", "Poison Spitter", "spitter", 48, 8, 48, 380, 430, 2.0, 0.55, 13, "The venom glob leaves a pool. Keep moving; it cannot fight in melee.", "A bloated reptile whose back sac is full of caustic spores.", {"regions": ["hollow_mines", "cursed_forest"], "proj": "poison", "proj_speed": 370.0, "proj_count": 1, "poison_pool": true, "color": Color("#d4ff6a")}),
		_enemy(14, "thorn_stalker", "Thorn Stalker", "leaper", 44, 11, 172, 54, 430, 0.95, 0.28, 12, "Fast but light. Parry its leaping slash or catch it on landing.", "A lean hunter with thorn-blades grafted to both forearms.", {"regions": ["cursed_forest"], "color": Color("#f0d36a"), "speed": 172.0}),
		_enemy(15, "phantom_wolf", "Phantom Wolf", "charger", 50, 12, 190, 160, 470, 1.25, 0.32, 13, "It phases into a sprint. Dash through the lunge and counterattack.", "The ghost of a wolf that refuses to stop hunting.", {"regions": ["cursed_forest"], "color": Color("#c9fbff")}),
		_enemy(16, "corrupted_druid", "Corrupted Druid", "support", 72, 10, 68, 400, 480, 2.2, 0.6, 24, "Interrupt him: he heals wounded allies and fires thorns.", "A grove-keeper who fed the forest poisoned sap until it listened.", {"regions": ["cursed_forest"], "proj": "thorn", "proj_speed": 430.0, "proj_count": 3, "proj_spread": 0.3, "heals": true, "summon": "thorn_stalker", "scale": 1.1, "color": Color("#d38cff")}),
		_enemy(17, "root_guardian", "Root Guardian", "heavy", 180, 22, 44, 92, 430, 2.2, 0.8, 38, "Roots telegraph his sweeping arm. Burn him down from range.", "A treant that remembers being the forest's warden, and nothing since.", {"regions": ["cursed_forest"], "scale": 1.3, "shockwave": true, "color": Color("#ffe07a"), "stun_resist": 0.45, "burn_resist": -0.25, "armor": 0.15}),
		_enemy(18, "forest_wraith", "Forest Wraith", "assassin", 50, 13, 122, 54, 440, 1.5, 0.35, 17, "It blinks beside you before slashing. Dash or parry on arrival.", "A hooded grief that haunts the roots between the living trees.", {"regions": ["cursed_forest"], "teleports": true, "color": Color("#9dffb0"), "chill_resist": 0.3}),
		_enemy(19, "drowned_knight", "Drowned Knight", "shield", 96, 17, 72, 68, 400, 1.45, 0.5, 24, "His anchor sweep is slow: parry it or attack from behind his guard.", "A knight who sank with the cathedral and never quite stopped patrolling.", {"regions": ["sunken_cathedral"], "guard": 0.6, "scale": 1.12, "color": Color("#8cf3ff"), "chill_resist": 0.2}),
		_enemy(20, "bell_wraith", "Bell Wraith", "ranged", 62, 12, 90, 360, 460, 1.8, 0.55, 22, "Its tolling rings can be dashed through. It retreats when cornered.", "The ghost of a bell-ringer fused with the bell that killed him.", {"regions": ["sunken_cathedral"], "proj": "ring", "proj_speed": 300.0, "proj_count": 1, "scale": 1.1, "color": Color("#8deaff")}),
		_enemy(21, "drowned_priest", "Drowned Priest", "ranged", 58, 13, 64, 430, 480, 1.9, 0.6, 19, "Slow orbs, easy to parry. Close in while he chants.", "A priest whose last sermon was delivered entirely underwater.", {"regions": ["sunken_cathedral"], "proj": "dark_orb", "proj_speed": 330.0, "proj_count": 2, "proj_spread": 0.14, "color": Color("#8df0ff")}),
		_enemy(22, "flying_eye", "Flying Eye", "flyer", 36, 10, 86, 350, 470, 1.7, 0.5, 14, "Fragile, but keeps its distance. Parry its gaze-bolt back at it.", "A watcher left over from the cathedral's inner sanctum, still looking for sin.", {"regions": ["sunken_cathedral"], "fly": true, "proj": "orb", "proj_speed": 410.0, "color": Color("#ffe36e")}),
		_enemy(23, "corrupted_paladin", "Corrupted Paladin", "shield", 150, 20, 66, 74, 430, 1.6, 0.55, 34, "A heavy guard. Guard-break with charged attacks, or parry the overhead.", "A holy knight whose vows curdled into something that still shines.", {"regions": ["sunken_cathedral"], "guard": 0.6, "scale": 1.22, "color": Color("#ff8a5a"), "armor": 0.2, "stun_resist": 0.25}),
		_enemy(24, "bone_crusher", "Bone Crusher", "heavy", 145, 23, 58, 84, 430, 2.0, 0.7, 32, "Its bone club smashes a wide arc. Dodge through and hit the flank.", "A giant assembled from the cathedral ossuary, jointed with grave-iron.", {"regions": ["sunken_cathedral"], "scale": 1.22, "shockwave": true, "color": Color("#9fe9ff"), "armor": 0.18, "stun_resist": 0.35}),
		_enemy(25, "healing_cultist", "Healing Cultist", "support", 56, 8, 82, 340, 470, 2.3, 0.5, 20, "Kill her first. Her green mending light restores nearby allies.", "A veiled acolyte who believes no wound is beyond forgiveness.", {"regions": ["sunken_cathedral"], "heals": true, "color": Color("#a4ffb8")}),
		_enemy(26, "mimic_chest", "Mimic Chest", "mimic", 92, 18, 120, 58, 350, 1.3, 0.35, 30, "Looks like loot; bites like a bear trap. Parry the lunge, then punish.", "An abandoned strongbox that developed opinions about being opened.", {"regions": ["cursed_forest", "sunken_cathedral"], "scale": 1.1, "color": Color("#ffd86a"), "spawn_as_chest": true}),
		_enemy(27, "elite_ash_guard", "Elite Ash Guard", "shield", 132, 19, 88, 76, 440, 1.4, 0.45, 34, "His halberd has reach. Parry the thrust or break his guard with heavy blows.", "The Citadel's household guard, armored in ash-black steel.", {"regions": ["ashen_citadel"], "guard": 0.65, "scale": 1.22, "color": Color("#ffb04e"), "armor": 0.12}),
		_enemy(28, "flame_brute", "Flame Brute", "heavy", 162, 24, 84, 82, 440, 1.8, 0.6, 36, "It charges across the arena. Jump over it, then strike its back.", "A horned butcher demon whose fists never stop burning.", {"regions": ["ashen_citadel"], "scale": 1.26, "shockwave": true, "color": Color("#ffd05a"), "burn_resist": 0.5, "arms": "charger"}),
		_enemy(29, "void_assassin", "Void Assassin", "assassin", 76, 18, 152, 56, 460, 1.25, 0.3, 28, "Blink-step duelist. Parry the twin slash; it staggers easily when parried.", "A silent blade who learned to step through the spaces between shadows.", {"regions": ["ashen_citadel"], "teleports": true, "scale": 1.05, "color": Color("#e08cff"), "armor": 0.1}),
		_enemy(30, "corrupted_mage", "Corrupted Mage", "ranged", 64, 14, 72, 450, 490, 1.7, 0.55, 22, "Its three-orb fan is wide but slow. Dash toward the caster.", "A scholar who read one forbidden page too many and liked it.", {"regions": ["ashen_citadel"], "proj": "fire_orb", "proj_speed": 360.0, "proj_count": 3, "proj_spread": 0.22, "color": Color("#ffb45e")}),
		_enemy(31, "flame_golem", "Flame Golem", "heavy", 210, 25, 48, 88, 450, 2.2, 0.8, 44, "Heavy armor and fire resistance, but slow. Parry its slam to open its core.", "A furnace given legs and a bottomless appetite for coal and courage.", {"regions": ["ashen_citadel"], "scale": 1.35, "shockwave": true, "color": Color("#ff8b32"), "burn_resist": 0.8, "chill_resist": -0.3, "armor": 0.22, "stun_resist": 0.45}),
		_enemy(32, "void_runner", "Void Runner", "charger", 68, 16, 208, 160, 490, 1.2, 0.3, 25, "Very fast, very light. A parry or a wall stops it cold.", "A lean hunter that runs on the underside of reality.", {"regions": ["ashen_citadel"], "scale": 1.05, "color": Color("#d78cff")}),
		_enemy(33, "blood_leaper", "Blood Leaper", "leaper", 66, 17, 188, 58, 440, 0.95, 0.3, 24, "It hops twice before resting. Strike after the second landing.", "A red-fleshed amphibian that leaps toward the sound of a heartbeat.", {"regions": ["ashen_citadel"], "scale": 1.1, "color": Color("#ffd36b")}),
		_enemy(34, "necromancer", "Necromancer", "summoner", 86, 13, 60, 440, 500, 2.5, 0.65, 32, "Kill the summoner first. Interrupt his chants to stop reinforcements.", "A robed bone-collector who never learned to let go.", {"regions": ["ashen_citadel"], "proj": "bone", "proj_speed": 390.0, "proj_count": 2, "proj_spread": 0.18, "summon": "fallen_soldier", "summon_cap": 2, "scale": 1.12, "color": Color("#a6ff8c")}),
		_enemy(35, "shield_captain", "Shield Captain", "shield", 172, 22, 76, 78, 450, 1.5, 0.5, 40, "Elite shield-bearer. Guard-break with a charged heavy or a parry.", "The officer who trained the Watch. His shield wall has never broken.", {"regions": ["ashen_citadel"], "guard": 0.7, "scale": 1.24, "color": Color("#ffe38c"), "armor": 0.18, "stun_resist": 0.2}),
		_enemy(36, "corrupted_guardian", "Corrupted Guardian", "heavy", 240, 27, 62, 96, 450, 2.1, 0.75, 52, "An ancient guardian gone hollow. Break its guard with heavy attacks.", "The last of Elarion's winged guardians, now more stone than oath.", {"regions": ["ashen_citadel"], "scale": 1.4, "shockwave": true, "color": Color("#ff6a5e"), "armor": 0.24, "stun_resist": 0.45}),
		_enemy(37, "flame_mage", "Flame Mage", "ranged", 70, 15, 80, 460, 500, 1.6, 0.5, 26, "Hovering caster. Close fast or reflect its fireballs with a parry.", "A fire-eaten adept who floats a hand's width above the ground.", {"regions": ["ashen_citadel"], "proj": "fire_orb", "proj_speed": 400.0, "proj_count": 2, "proj_spread": 0.15, "fly": true, "scale": 1.08, "color": Color("#ffb347"), "burn_resist": 0.6}),
		_enemy(38, "void_caster", "Void Caster", "ranged", 80, 16, 76, 470, 500, 2.0, 0.6, 28, "Its slow homing orbs can be parried. Break line of sight or rush it.", "A scholar who traded their face for a view of the space behind the sky.", {"regions": ["ashen_citadel"], "proj": "void_orb", "proj_speed": 280.0, "proj_count": 1, "fly": true, "scale": 1.1, "color": Color("#b89aff"), "stun_resist": 0.15}),
	]
	for e in defs:
		ENEMY_ORDER.append(e.id)
		ENEMIES[e.id] = e


func enemy(id: String) -> Dictionary:
	return ENEMIES.get(id, ENEMIES["fallen_soldier"])


# ---------------------------------------------------------------------------
# BOSSES (8)
# ---------------------------------------------------------------------------
func _build_bosses() -> void:
	BOSS_ORDER.clear()
	BOSSES.clear()
	var defs := [
		{"id": "iron_regent", "name": "The Iron Regent", "title": "Warden of the Broken Crown", "sprite": 0, "region": "fallen", "hp": 720.0, "dmg": 16.0,
			"music": "boss", "phases": [0.5], "weakness": "Parry his sweeping sword to stagger him; his shield charge can be jumped.",
			"intro": "The throne is empty, yet the crown still moves. \"No rightful king remains. Only I keep the ledgers of ruin.\"",
			"death": "\"The realm... was already lost...\" The iron crown rolls across the flagstones and comes to rest.",
			"first_title": "Regent's Fall", "first_skin": "royal", "first_armor": "royal", "first_upgrade": "wings", "first_souls": 80,
			"soul_name": "Soul of the Iron Regent", "pool": ["gravebreaker", "iron_verdict", "rustfang", "bonecrusher", "duskrend"],
			"arena": "The throne yard, its banners torn and its gates broken."},
		{"id": "buried_titan", "name": "The Buried Titan", "title": "The First Guardian", "sprite": 1, "region": "hollow_mines", "hp": 1120.0, "dmg": 18.0,
			"music": "boss", "phases": [0.55], "weakness": "When its crystal core is exposed after a slam, strike it for critical damage.",
			"intro": "The cavern floor breathes. A mountain of stone unfolds, and a voice like grinding tectonic plates asks: \"WHO WALKS UPON MY SLEEP?\"",
			"death": "The crystal core dims. \"I only... wanted to keep them safe...\" The Titan settles into the earth like a closing door.",
			"first_title": "Crystal Heart", "first_skin": "bone", "first_armor": "crystal", "first_upgrade": "emberstep", "first_souls": 110,
			"soul_name": "Soul of the Buried Titan", "pool": ["throwing_blades", "gravebreaker", "chainfang", "repeater_crossbow", "cinder_javelin", "soul_cannon"],
			"arena": "The deepest crystal chamber, pillars humming with trapped light."},
		{"id": "gloomroot_matriarch", "name": "The Gloomroot Matriarch", "title": "Mother of the Tangled Deep", "sprite": 8, "region": "gloomroot_warrens", "ai": "hollow_stag", "hp": 1320.0, "dmg": 21.0,
			"music": "boss", "phases": [0.55], "weakness": "Her antler charge leaves her winded; burning steel eats through her fungal hide.",
			"intro": "The roots part like ribs. A crowned shape unfolds from the dark, antlers heavy with pale spores. She does not lower her head in anger — only in grief, and the warren holds its breath.",
			"death": "The great antlers bow, and for a heartbeat the warren is green again. Spores drift upward like farewells, and the roots begin to let go.",
			"first_title": "The Tangled Crown", "first_skin": "corrupted", "first_armor": "bone", "first_upgrade": "", "first_souls": 140,
			"soul_name": "Soul of the Gloomroot Matriarch", "pool": ["blood_reaper", "moonblade", "phantom_daggers", "frost_needle", "throwing_blades", "wraith_bell", "chainfang", "ashen_bow"],
			"arena": "A hollow of roots around a glowing fungal heart."},
		{"id": "hollow_stag", "name": "The Hollow Stag", "title": "The Forest's Last Breath", "sprite": 2, "region": "cursed_forest", "hp": 1450.0, "dmg": 20.0,
			"music": "boss", "phases": [0.6], "weakness": "Its antler charge leaves it winded; burning damage eats through its spectral hide.",
			"intro": "Mist parts around a crown of antlers taller than the trees. It does not speak. It only lowers its head, and the forest holds its breath.",
			"death": "The great stag kneels, and for a heartbeat the forest is green again. Then only ash and violets remain.",
			"first_title": "The Green Silence", "first_skin": "corrupted", "first_armor": "shadow", "first_upgrade": "", "first_souls": 130,
			"soul_name": "Soul of the Hollow Stag", "pool": ["blood_reaper", "moonblade", "phantom_daggers", "frost_needle", "throwing_blades", "wraith_bell"],
			"arena": "A ring of ancient roots around a moonlit glade."},
		{"id": "silent_saint", "name": "The Silent Saint", "title": "Beloved of the Drowned Choir", "sprite": 3, "region": "sunken_cathedral", "hp": 1850.0, "dmg": 22.0,
			"music": "boss", "phases": [0.55], "weakness": "Parry the bell's waves back at her. Holy beams can be dashed through.",
			"intro": "A bell tolls underwater. From the flooded nave rises a veiled figure, hands folded. She has not spoken in a hundred years; the bells speak for her.",
			"death": "The saint bows her head. The bells fall silent one by one, and the water grows still. \"...thank you.\"",
			"first_title": "The Last Bell", "first_skin": "crystal", "first_armor": "hollow", "first_upgrade": "", "first_souls": 150,
			"soul_name": "Soul of the Silent Saint", "pool": ["blood_sigil", "frost_orb", "soul_cannon", "wraith_bell", "frost_needle", "chainfang"],
			"arena": "The flooded sanctuary, its great rose window shattered under dark water."},
		{"id": "rimewrought_colossus", "name": "The Rimewrought Colossus", "title": "The Frozen Oath", "sprite": 9, "region": "frostveil_depths", "ai": "buried_titan", "hp": 2150.0, "dmg": 24.0,
			"music": "boss", "phases": [0.55], "weakness": "When its frozen core is exposed after a slam, strike it for critical damage. Fire melts its guard.",
			"intro": "Ice groans like a cathedral bell. A giant of pale stone and blue crystal unfolds from the frozen nave, and its voice is the sound of a lake closing over: \"WHO... REMEMBERS... WARMTH?\"",
			"death": "The frozen core dims. \"Keep... the hearth... lit...\" The Colossus settles into the ice like a monument finally allowed to rest.",
			"first_title": "The Frozen Oath", "first_skin": "frozen", "first_armor": "hollow", "first_upgrade": "fever", "first_souls": 170,
			"soul_name": "Soul of the Rimewrought Colossus", "pool": ["frost_orb", "frost_needle", "soul_cannon", "repeater_crossbow", "storm_grimoire", "void_staff", "iron_verdict", "wraith_bell"],
			"arena": "A frozen nave of blue ice, beneath a shattered rose window."},
		{"id": "eternal_warden", "name": "The Eternal Warden", "title": "Keeper of the Cinder Gate", "sprite": 4, "region": "ashen_citadel", "hp": 2500.0, "dmg": 26.0,
			"music": "boss_warden", "phases": [0.66, 0.33], "weakness": "Every phase begins with a parryable overhead cleave. Meteor circles can be outrun.",
			"intro": "The gates of the Heart slam shut behind you. A giant in blackened plate rises from the throne of ash, sword already burning. \"So. The Flame sends another ember to die.\"",
			"death": "\"You... carry it well...\" The Warden's blade shatters. Behind him, the way to the Heart of Cinders opens.",
			"first_title": "Beyond the Cinder Gate", "first_skin": "flameforged", "first_armor": "flame", "first_upgrade": "", "first_souls": 180,
			"soul_name": "Soul of the Eternal Warden", "pool": ["iron_verdict", "duskrend", "storm_grimoire", "blood_reaper", "ember_wand", "void_staff", "flame_launcher"],
			"arena": "The royal threshold, wreathed in fire and broken banners."},
		{"id": "fallen_seraph", "name": "The Fallen Seraph", "title": "Sword of a Silent God", "sprite": 3, "region": "sundered_heaven", "ai": "silent_saint", "hp": 2850.0, "dmg": 27.0,
			"music": "boss_warden", "phases": [0.55], "weakness": "Parry her bell-volleys and holy beams back at her. When she rises to sing, dash through the light and strike before the choir answers.",
			"intro": "Wings of broken gold unfold across the ruined nave. \"The Host fell. Heaven burned. And still I keep my oath. Kneel, or be cut down with the godless.\"",
			"death": "\"Father... why did You stop answering?\" The seraph's sword falls first; her wings follow like pale banners.",
			"first_title": "Sword of the Silent God", "first_skin": "ancient", "first_armor": "royal", "first_upgrade": "", "first_souls": 220,
			"soul_name": "Soul of the Fallen Seraph", "pool": ["iron_verdict", "moonblade", "wraith_bell", "soul_cannon", "storm_grimoire", "frost_needle"],
			"arena": "The broken nave of the First Heaven, its golden host frozen mid-fall."},
		{"id": "morning_star", "name": "The Morning Star", "title": "The Devil Who Would Not Kneel", "sprite": 6, "region": "devils_maw", "ai": "forgotten_king", "hp": 3350.0, "dmg": 29.0,
			"music": "boss_heart", "phases": [0.6, 0.3], "weakness": "His teleport slashes can be parried. When the chains flare, dash through the dark waves and strike before he rises again.",
			"intro": "The chains in the pit go taut. A crowned shadow steps out of the dark, smiling with a mouth that is not there. \"God asked you to kneel. I ask only that you think for yourself. Now, which of us is the monster?\"",
			"death": "\"I only... wanted the sky to belong to everyone...\" The crown cracks. For an instant, he is beautiful again.",
			"first_title": "The Star Below", "first_skin": "voidborn", "first_armor": "void", "first_upgrade": "", "first_souls": 260,
			"soul_name": "Soul of the Morning Star", "pool": ["duskrend", "blood_reaper", "void_staff", "blood_sigil", "phantom_daggers", "flame_launcher", "chainfang"],
			"arena": "The lowest ring of the Maw, where chains of black flame keep the Devil anchored."},
		{"id": "dying_god", "name": "The Dying God", "title": "The Last Light of Heaven", "sprite": 9, "region": "throne_of_ruin", "ai": "eternal_warden", "hp": 4200.0, "dmg": 31.0,
			"music": "boss_shattered", "phases": [0.66, 0.33], "weakness": "Each phase opens with a parryable overhead cleave. Meteor circles can be outrun; strike his exposed heart when the light falters.",
			"intro": "The throne is not empty. Something vast and broken turns its head, and the whole ruined heaven groans. \"I made the sky. I made the law. I made the lock that eats your dead... and I am so tired, little ember. End it. Or take my place.\"",
			"death": "\"Then the war... is finally... over...\" The last light of Heaven gutters. Behind the broken throne, the way to the Cinderheart opens.",
			"first_title": "The Last Light", "first_skin": "flameforged", "first_armor": "flame", "first_upgrade": "", "first_souls": 320,
			"soul_name": "Soul of the Dying God", "pool": ["iron_verdict", "moonblade", "void_staff", "blood_sigil", "wraith_bell", "storm_grimoire", "soul_cannon", "duskrend"],
			"arena": "The broken throne of Heaven, ringed by the wreckage of the first war."},
		{"id": "flame_devourer", "name": "The Flame Devourer", "title": "Hunger Given Form", "sprite": 5, "region": "cinderheart", "hp": 1900.0, "dmg": 26.0,
			"music": "boss_heart", "phases": [0.5], "weakness": "Its fire breath sweeps in one direction; dash through or behind it. Water-chilled weapons bite deeper.",
			"intro": "Something vast uncurls inside the sunless furnace. A maw opens like a furnace door, and the air itself catches fire.",
			"death": "The Devourer collapses into a heap of bright coals. For a moment, the Heart beats quieter.",
			"first_title": "Cinder Heart", "first_skin": "frozen", "first_armor": "", "first_upgrade": "", "first_souls": 200,
			"soul_name": "Soul of the Flame Devourer", "pool": ["ember_wand", "flame_launcher", "cinder_javelin", "void_staff", "storm_grimoire", "blood_reaper"],
			"arena": "The Cinderheart furnace, a ring of stone amid a sea of embers."},
		{"id": "forgotten_king", "name": "The Forgotten King", "title": "The Name Erased From History", "sprite": 6, "region": "cinderheart", "hp": 2300.0, "dmg": 28.0,
			"music": "boss_heart", "phases": [0.5], "weakness": "His spectral greatsword can be parried. When he vanishes, keep moving until he reappears.",
			"intro": "A crowned shadow waits beneath the arch. \"They built a flame to end death, and then forgot the man who lit it. Remember me, Ashenbound — if only for a moment.\"",
			"death": "\"Ah... so that is what it feels like... to be remembered.\" The crown falls, and the ghost smiles as it fades.",
			"first_title": "The Remembered Name", "first_skin": "shadow", "first_armor": "void", "first_upgrade": "", "first_souls": 230,
			"soul_name": "Soul of the Forgotten King", "pool": ["iron_verdict", "moonblade", "void_staff", "blood_sigil", "wraith_bell", "phantom_daggers"],
			"arena": "The Hall of Names, its walls lined with erased statues."},
		{"id": "shattered_soul", "name": "The Shattered Soul", "title": "The Truth Beneath the Flame", "sprite": 7, "region": "cinderheart", "hp": 3200.0, "dmg": 30.0,
			"music": "boss_shattered", "phases": [0.66, 0.33], "weakness": "Its mirror blades can be parried. Each parry cracks it further; phase transitions create a safe opening.",
			"intro": "The Eternal Flame splits like glass, and out of the crack steps a figure wearing your face. \"You wanted the truth? Then prove you can survive it.\"",
			"death": "The mirrored blades fall. The figure kneels, and for the first time, you see your own eyes soften. \"Go on then. Write something better.\"",
			"first_title": "The Truth Unbound", "first_skin": "voidborn", "first_armor": "", "first_upgrade": "", "first_souls": 300,
			"soul_name": "Soul of the Shattered Soul", "pool": ["iron_verdict", "moonblade", "void_staff", "blood_sigil", "wraith_bell", "duskrend", "soul_cannon", "storm_grimoire"],
			"arena": "The Mirror Heart, where the Eternal Flame shows what it truly is."},
	]
	for b in defs:
		BOSS_ORDER.append(b.id)
		BOSSES[b.id] = b


func boss(id: String) -> Dictionary:
	return BOSSES.get(id, BOSSES["iron_regent"])


# ---------------------------------------------------------------------------
# REGIONS
# ---------------------------------------------------------------------------
func _build_regions() -> void:
	REGIONS = [
		{"id": "fallen", "index": 0, "name": "The Fallen Kingdom", "subtitle": "Where the Crown Lies Broken", "boss": "iron_regent",
			"desc": "Ruined castle and city. Broken towers, collapsed bridges and guard patrols.",
			"color": Color("#9aa6cf"), "accent": Color("#d2a35e"), "bg": "r1", "tiles": "tiles_r1", "music": "region1",
			"hazard": "spikes", "lore": "major_fallen", "ambience": "ash", "depth": 1.0,
			"layout": ["start", "bridge", "vertical_up", "ruins", "checkpoint", "elite", "bridge", "split", "antechamber"],
			"enemies": ["fallen_soldier", "corrupted_hound", "crossbow_guard", "shielded_watchman", "fallen_soldier", "rust_knight"],
			"ranged": ["crossbow_guard"], "elite": ["rust_knight", "shielded_watchman"], "rare": ["iron_juggernaut"],
			"features": ["Broken towers and rooftops", "Collapsed bridges", "Guard patrols", "Underground passages", "Hidden treasure rooms"],
			"unlock_after": ""},
		{"id": "hollow_mines", "index": 1, "name": "The Hollow Mines", "subtitle": "What Sleeps Beneath the Stone", "boss": "buried_titan",
			"desc": "Vertical caverns, crystal chambers and collapsing mine platforms.",
			"color": Color("#6fb8c4"), "accent": Color("#e0a95a"), "bg": "r2", "tiles": "tiles_r2", "music": "region2",
			"hazard": "abyss", "lore": "major_mines", "ambience": "dust", "depth": 2.0,
			"layout": ["start", "vertical_down", "bridge", "cavern", "checkpoint", "elite", "vertical_up", "gauntlet", "antechamber"],
			"enemies": ["cave_crawler", "crystal_spider", "shadow_bat", "crystal_archer", "stone_brute", "explosive_miner", "burrowing_worm", "poison_spitter"],
			"ranged": ["crystal_archer", "crystal_spider", "poison_spitter"], "elite": ["stone_brute", "burrowing_worm"], "rare": ["iron_juggernaut"],
			"features": ["Large vertical caverns", "Minecart rails and moving platforms", "Crystal chambers", "Collapsing platforms", "Underground lakes"],
			"unlock_after": "iron_regent"},
		{"id": "gloomroot_warrens", "index": 2, "name": "The Gloomroot Warrens", "subtitle": "Where the Roots Remember Hunger", "boss": "gloomroot_matriarch",
			"desc": "A breathing root labyrinth of fungal caves, spores and hungry things.",
			"color": Color("#69b07a"), "accent": Color("#c8e06a"), "bg": "r7", "tiles": "tiles_r6", "music": "region3",
			"hazard": "poison", "lore": "major_warrens", "ambience": "fireflies", "depth": 3.0,
			"layout": ["start", "cave_mouth", "root_hollow", "vertical_down", "cavern", "checkpoint", "elite", "crystal_grotto", "split", "antechamber"],
			"enemies": ["cave_crawler", "thorn_stalker", "poison_spitter", "shadow_bat", "corrupted_druid", "phantom_wolf", "forest_wraith", "root_guardian", "explosive_miner"],
			"ranged": ["poison_spitter", "corrupted_druid"], "elite": ["root_guardian", "phantom_wolf", "stone_brute"], "rare": ["mimic_chest"],
			"features": ["Hanging root ceilings and fungal caves", "Spore-lit pools", "Root-choked tunnels", "Hidden fungus vaults", "A breathing warren heart"],
			"unlock_after": "buried_titan"},
		{"id": "cursed_forest", "index": 3, "name": "The Cursed Forest", "subtitle": "The Green Silence", "boss": "hollow_stag",
			"desc": "Corrupted forest of branch paths, poison pools and hidden shrines.",
			"color": Color("#7dab6e"), "accent": Color("#b07ad9"), "bg": "r3", "tiles": "tiles_r3", "music": "region3",
			"hazard": "poison", "lore": "major_forest", "ambience": "fireflies", "depth": 4.0,
			"layout": ["start", "split", "cavern", "bridge", "checkpoint", "elite", "vertical_up", "ruins", "antechamber"],
			"enemies": ["thorn_stalker", "phantom_wolf", "shadow_bat", "corrupted_druid", "root_guardian", "forest_wraith", "poison_spitter"],
			"ranged": ["corrupted_druid", "poison_spitter"], "elite": ["root_guardian", "phantom_wolf"], "rare": ["mimic_chest"],
			"features": ["Tall trees and branch platforming", "Poisonous pools", "Hidden shrines", "Abandoned camps", "Secret paths through roots"],
			"unlock_after": "gloomroot_matriarch"},
		{"id": "sunken_cathedral", "index": 4, "name": "The Sunken Cathedral", "subtitle": "A Prayer Underwater", "boss": "silent_saint",
			"desc": "Flooded cathedral city of bells, stained glass and hidden crypts.",
			"color": Color("#6f8ebf"), "accent": Color("#e0bd6a"), "bg": "r4", "tiles": "tiles_r4", "music": "region4",
			"hazard": "holywater", "lore": "major_cathedral", "ambience": "rain", "depth": 5.0,
			"layout": ["start", "ruins", "vertical_up", "bridge", "checkpoint", "elite", "vertical_down", "gauntlet", "antechamber"],
			"enemies": ["drowned_knight", "bell_wraith", "drowned_priest", "flying_eye", "corrupted_paladin", "bone_crusher", "healing_cultist"],
			"ranged": ["bell_wraith", "drowned_priest", "flying_eye"], "elite": ["corrupted_paladin", "bone_crusher"], "rare": ["mimic_chest"],
			"features": ["Large flooded cathedral", "Flooded hallways", "Ancient bells", "Broken stained glass", "Vertical towers and hidden crypts"],
			"unlock_after": "hollow_stag"},
		{"id": "frostveil_depths", "index": 5, "name": "The Frostveil Depths", "subtitle": "What the Cold Remembers", "boss": "rimewrought_colossus",
			"desc": "Frozen caverns, brittle bridges and a silence that keeps old oaths.",
			"color": Color("#7fb6d9"), "accent": Color("#c8f2ff"), "bg": "r8", "tiles": "tiles_r7", "music": "region2",
			"hazard": "abyss", "lore": "major_depths", "ambience": "dust", "depth": 6.0,
			"layout": ["start", "frozen_hollow", "crystal_grotto", "vertical_up", "cave_mouth", "checkpoint", "elite", "bridge", "gauntlet", "antechamber"],
			"enemies": ["drowned_knight", "drowned_priest", "flying_eye", "bell_wraith", "crystal_spider", "crystal_archer", "stone_brute", "corrupted_paladin", "bone_crusher", "void_assassin"],
			"ranged": ["drowned_priest", "flying_eye", "bell_wraith", "crystal_archer", "crystal_spider"], "elite": ["corrupted_paladin", "bone_crusher", "stone_brute", "drowned_knight"], "rare": ["healing_cultist"],
			"features": ["Frozen cavern halls", "Icy lakes and brittle bridges", "Rime-crusted crystal grottos", "Frozen choir cloisters", "The Colossus's frozen nave"],
			"unlock_after": "silent_saint"},
		{"id": "ashen_citadel", "index": 6, "name": "The Ashen Citadel", "subtitle": "The Last Gate Before the Flame", "boss": "eternal_warden",
			"desc": "Lava chambers, war-torn battlements and the last gate before the Flame.",
			"color": Color("#c46a54"), "accent": Color("#ff9a45"), "bg": "r5", "tiles": "tiles_r5", "music": "region5",
			"hazard": "lava", "lore": "major_citadel", "ambience": "embers", "depth": 7.0,
			"layout": ["start", "gauntlet", "bridge", "vertical_up", "checkpoint", "elite", "ruins", "split", "antechamber"],
			"enemies": ["elite_ash_guard", "flame_brute", "void_assassin", "corrupted_mage", "flame_golem", "void_runner", "blood_leaper", "necromancer", "shield_captain", "corrupted_guardian", "flame_mage", "void_caster"],
			"ranged": ["corrupted_mage", "flame_mage", "void_caster", "necromancer"], "elite": ["flame_golem", "corrupted_guardian", "shield_captain", "necromancer"], "rare": [],
			"features": ["Lava chambers", "Broken royal halls", "Ancient laboratories", "War-torn battlements", "Corrupted flame chambers"],
			"unlock_after": "rimewrought_colossus"},
		{"id": "sundered_heaven", "index": 7, "name": "The Sundered Heaven", "subtitle": "Where the Host Fell Silent", "boss": "fallen_seraph",
			"desc": "God's shattered host on the first battlefield of the holy war.",
			"color": Color("#e6cf9b"), "accent": Color("#fff0c8"), "bg": "r9", "tiles": "tiles_r8", "music": "region4",
			"hazard": "holywater", "lore": "major_godswar", "ambience": "embers", "depth": 8.0,
			"layout": ["start", "ruins", "vertical_up", "cavern", "checkpoint", "elite", "bridge", "split", "gauntlet", "antechamber"],
			"enemies": ["corrupted_paladin", "drowned_priest", "flying_eye", "bell_wraith", "elite_ash_guard", "corrupted_mage", "healing_cultist", "corrupted_guardian", "flame_mage"],
			"ranged": ["drowned_priest", "flying_eye", "bell_wraith", "corrupted_mage", "healing_cultist", "flame_mage"], "elite": ["corrupted_paladin", "elite_ash_guard", "corrupted_guardian"], "rare": ["mimic_chest"],
			"features": ["Shattered marble naves of Heaven", "Golden wings and broken halos", "Frozen host banners", "Holy-water cisterns", "The Fallen Seraph's ruined cathedral"],
			"unlock_after": "eternal_warden"},
		{"id": "devils_maw", "index": 8, "name": "The Devil's Maw", "subtitle": "Where the Morning Star Fell", "boss": "morning_star",
			"desc": "The pit where the Devil fell. Black chains, legions and burning thrones.",
			"color": Color("#d65a63"), "accent": Color("#ffb07a"), "bg": "r10", "tiles": "tiles_r9", "music": "region5",
			"hazard": "lava", "lore": "major_devils_maw", "ambience": "embers", "depth": 9.0,
			"layout": ["start", "vertical_down", "cavern", "bridge", "checkpoint", "elite", "gauntlet", "vertical_up", "ruins", "split", "antechamber"],
			"enemies": ["flame_brute", "void_assassin", "blood_leaper", "void_runner", "corrupted_mage", "necromancer", "flame_mage", "void_caster", "flame_golem", "corrupted_guardian", "shield_captain"],
			"ranged": ["corrupted_mage", "necromancer", "flame_mage", "void_caster"], "elite": ["flame_golem", "corrupted_guardian", "shield_captain", "necromancer"], "rare": ["mimic_chest"],
			"features": ["Black chain bridges over lava", "The Devil's burning throne", "Legion barracks and iron cages", "Furnace pits and crimson windows", "The long fall to the Morning Star"],
			"unlock_after": "fallen_seraph"},
		{"id": "throne_of_ruin", "index": 9, "name": "The Throne of Ruin", "subtitle": "The Last Heaven", "boss": "dying_god",
			"desc": "The last battlefield of the holy war, where God's broken throne waits.",
			"color": Color("#cbbfa8"), "accent": Color("#ffe1a8"), "bg": "r11", "tiles": "tiles_r10", "music": "region4",
			"hazard": "holywater", "lore": "major_godfall", "ambience": "ash", "depth": 10.0,
			"layout": ["start", "ruins", "vertical_up", "bridge", "checkpoint", "elite", "split", "cavern", "gauntlet", "antechamber"],
			"enemies": ["corrupted_paladin", "corrupted_guardian", "flame_brute", "void_assassin", "flame_golem", "void_runner", "bell_wraith", "corrupted_mage", "flame_mage", "void_caster", "healing_cultist"],
			"ranged": ["bell_wraith", "corrupted_mage", "flame_mage", "void_caster", "healing_cultist"], "elite": ["corrupted_paladin", "corrupted_guardian", "flame_golem"], "rare": [],
			"features": ["The broken throne of Heaven", "Wreckage of angels and devils", "Ashen-gold cathedral ruins", "The last battlefield of the holy war", "The Dying God's seat"],
			"unlock_after": "morning_star"},
	]
	REGION_BY_ID.clear()
	for r in REGIONS:
		REGION_BY_ID[r.id] = r


func region(id: String) -> Dictionary:
	return REGION_BY_ID.get(id, REGIONS[0])


func next_region_id(region_id: String) -> String:
	# the region that follows the given region on the pilgrim road (cinderheart after the citadel)
	for i in range(REGIONS.size()):
		if str(REGIONS[i].id) == region_id:
			if i + 1 < REGIONS.size():
				return str(REGIONS[i + 1].id)
			return "cinderheart"
	return ""


func region_theme(id: String) -> Dictionary:
	# presentation data for the shining door themed after the next region
	if id == "cinderheart":
		return {"id": "cinderheart", "name": "The Cinderheart", "subtitle": "The Heart of the Flame",
			"color": Color("#ff8b3a"), "accent": Color("#ffd36b")}
	if REGION_BY_ID.has(id):
		return REGION_BY_ID[id]
	return {"id": id, "name": "Elarion", "subtitle": "", "color": Color("#9aa6cf"), "accent": Color("#ffd36b")}


# ---------------------------------------------------------------------------
# LORE
# ---------------------------------------------------------------------------
func _lore(id: String, title: String, text: String, kind: String, region: String, source: String) -> Dictionary:
	return {"id": id, "title": title, "text": text, "kind": kind, "region": region, "source": source}


func _build_lore() -> void:
	LORE_ORDER.clear()
	LORE.clear()
	var defs := [
		_lore("minor_shattering", "The Shattering", "On the night the Eternal Flame shattered, every bell in Elarion rang at once. The histories blame no invader. They say only that the Flame looked inward, and found itself wanting.", "minor", "", "archivist"),
		_lore("minor_sanctuary", "The Last Hearth", "The Sanctuary was once a waystation for pilgrims. Its brazier was lit from the Eternal Flame itself. That is why the dead can rest here — and why they keep waking.", "minor", "", "archivist"),
		_lore("minor_ashenbound", "The Ashenbound", "You were not chosen. You were simply the one who stood closest to the Flame when it broke, and something inside your chest refused to go out. The coal remembers your name, even when you do not.", "minor", "", "flame_child"),
		_lore("minor_knight", "Carrow's Oath", "Ser Carrow swore to guard a banner, not a king. When the kingdom fell, he kept his oath to the cloth. He would like to believe that still counts for something.", "minor", "", "knight"),
		_lore("minor_merchant", "Vesper's Ledger", "Vesper claims to have sold rope to the men who hanged the last tax collector, and bandages to the ones who mourned him. 'A market,' she says, 'is the only kingdom that never falls.'", "minor", "", "merchant"),
		_lore("minor_bonekeeper", "Morgrave's Ledger", "The Bonekeeper counts every soul that passes through the Sanctuary. She refuses to say what the number is for. 'When it is high enough,' she says, 'you will know.'", "minor", "", "bonekeeper"),
		_lore("minor_blacksmith", "Orla's Forge", "Orla remembers forging the Iron Regent's crown. She does not remember agreeing to. 'Metal keeps promises better than people,' she says, 'so I only work with metal now.'", "minor", "", "blacksmith"),
		_lore("major_godswar", "The War Before Elarion", "Before Elarion there was only the war between God and the Devil. God shaped the sky and demanded that every knee bow; the Devil — first and brightest of the angels, the Morning Star — refused. Heaven split. For a thousand years the hosts of God and the legions of the pit broke the firmament against each other, and neither could win.\n\nGod's last blow drove the Devil into the pit beneath the world. But the blow broke God's own heart, and from that wound fell a single spark. A young king found it in the dark and called it the Eternal Flame. Elarion was built on the grave of God and the prison of the Devil — and the holy war never ended. It only learned to speak through the Flame.", "major", "sundered_heaven", "tablet"),
		_lore("major_devils_maw", "The Chains of the Morning Star", "The Devil is not dead. He lies chained in the lowest ring of the Maw, and the lock that holds him is the Eternal Flame — forged from the last living light of God's heart. Every soul the Flame consumes feeds the seal. Every time the Flame shatters, the chains crack a little wider.\n\nThe Morning Star whispers through the dark: God did not save you. He turned your children into a lock and never told you what the key was for. The legions in the pit still guard the chains, not to free their master, but to be ready when the war begins again.", "major", "devils_maw", "tablet"),
		_lore("major_godfall", "The Last Heaven", "God did not vanish when the sky broke. He is dying in the broken throne at the top of the last heaven, held together by the same cycle that keeps Elarion alive. His voice is the Flame. His law is the hunger that eats your dead. He no longer knows whether He is saving creation or devouring it.\n\nThe host fell here. The legions fell here. The war ended here without ending, and all that remains is a dying father asking his children to keep the light burning. When the Dying God falls, the road to the Cinderheart opens — and the last choice of the Ashenbound begins.", "major", "throne_of_ruin", "tablet"),
		_lore("major_warrens", "The Roots That Drink", "When the mines broke into the old roots, the Flame's hunger leaked into the soil. The Matriarch — first gardener of Elarion — bound her own body into the warren to drink the blight before it could reach the forest. Every glowing spore is a poison she has taken so that the trees above might stand one more season. The Cursed Forest is not dying by accident. It is dying because she is still holding it together.", "major", "gloomroot_warrens", "tablet"),
		_lore("major_depths", "The Frozen Oath", "The Colossus was carved to keep the cathedral's last clean reservoir from being drunk dry by the dying city. When the Flame's heat retreated, it froze its own heart to keep the water pure and the road to the Citadel barred to the unworthy. It has forgotten warmth, not duty. Under the ice, its core still beats once a year, when the bells above fall silent.", "major", "frostveil_depths", "tablet"),
		_lore("major_fallen", "The Regent's Last Decree", "Let it be known: the Regent did not usurp the throne. When the court turned on itself, he sealed the Eternal Flame's outer gates to keep the madness from spreading. He has guarded an empty throne ever since, because there was no one left to guard it for. The first crack in the kingdom was not made by an enemy. It was made from the inside.", "major", "fallen", "tablet"),
		_lore("major_mines", "What Sleeps Beneath", "The Buried Titan was the first Guardian, carved to hold the foundations of Elarion. The Eternal Flame fed on his devotion for a thousand years. It was not hatred that turned him to stone and crystal. It was hunger — the Flame's. He still guards the root of the world, and he still believes the kingdom is worth it.", "major", "hollow_mines", "tablet"),
		_lore("major_forest", "The Stag's Bargain", "When the blight came, the Stag offered the forest's roots to drink the poison and keep the kingdom's soil alive. The forest agreed. Now every tree is sick, every creature is hungry, and the Stag cannot die until the last root lets go. It no longer remembers why it suffers. Only that it must.", "major", "cursed_forest", "tablet"),
		_lore("major_cathedral", "The Silent Prayer", "The Saint prayed for the Flame to reveal its purpose. Every prayer was answered — by the voices of everyone the Flame had ever consumed. She took a vow of silence so that she would not pass the answer on. The cathedral flooded when the choir drowned themselves to stop the singing. The Flame has been lonely ever since.", "major", "sunken_cathedral", "tablet"),
		_lore("major_citadel", "The Warden's Oath", "The Warden knows the truth: the Shattering was not an accident. The Eternal Flame is a cycle. It gathers the lives of a kingdom, spends them to hold death back, and when the vessel is empty it breaks — so that it can be lit again by fresh hands. The Warden's oath is not to protect the Flame. It is to protect the kingdom from whoever tries to end that cycle without a better answer.", "major", "ashen_citadel", "tablet"),
		_lore("minor_regent", "The Iron Regent", "He was the last minister of the royal household, not a king. The crown was forged for him by Orla at his own command, so that the guards would still obey someone. It worked. He has not taken it off since.", "minor", "", "boss:iron_regent"),
		_lore("minor_matriarch", "The Gloomroot Matriarch", "The Matriarch was the first gardener of Elarion. She taught the kingdom's roots to drink clean water and, later, to drink poison. Her antlers hold every season the warren has outlived. When they break, the roots finally exhale — and somewhere above, a poisoned tree remembers how to bloom.", "minor", "", "boss:gloomroot_matriarch"),
		_lore("minor_colossus", "The Rimewrought Colossus", "It asked to be forgotten. The builders carved its face last, so it would not have to watch the city drink. It guards the road to the Citadel now, and every year the ice grows a little thicker around the words it can no longer say.", "minor", "", "boss:rimewrought_colossus"),
		_lore("minor_titan", "The Buried Titan", "Crystals grow where the Titan's wounds have healed. The miners call them 'tears of the mountain' and mine them anyway. He lets them. He has always let them.", "minor", "", "boss:buried_titan"),
		_lore("minor_stag", "The Hollow Stag", "The stag's antlers are older than the kingdom. Each branch holds a season the forest remembers. When you cut it down, spring does not return — only a quieter autumn.", "minor", "", "boss:hollow_stag"),
		_lore("minor_saint", "The Silent Saint", "The bells were cast from melted-down swords given up by the first pilgrims. They ring only for the drowned. When you heard them, you were already knee-deep in the nave.", "minor", "", "boss:silent_saint"),
		_lore("minor_warden", "The Eternal Warden", "He was the first Ashenbound. Every time the cycle turns, a new ember is sent to the Heart, and every time, he cuts it down. He has killed a hundred heroes of his own kind. He remembers all of their names, because no one else will.", "minor", "", "boss:eternal_warden"),
		_lore("minor_flame_devourer", "The Flame Devourer", "The first thing the Eternal Flame ever consumed was a starving animal that came too close to the first hearth. It has been hungry ever since, and it has never forgiven itself.", "minor", "", "boss:flame_devourer"),
		_lore("minor_forgotten_king", "The Forgotten King", "The first king did not want to die. He lit the Eternal Flame to keep his kingdom alive forever, and the Flame took his name as its first price. The kingdom remembers the Flame. It does not remember him.", "minor", "", "boss:forgotten_king"),
		_lore("minor_godswar_host", "The Host That Broke", "The seraphim were the first swords of God, made to sing and never to question. When God's command fell silent mid-battle, some laid down their blades and wept. Others kept swinging, because a sword does not know how to do anything else. The Fallen Seraph is the last of those who kept swinging.", "minor", "sundered_heaven", "tablet"),
		_lore("minor_godswar_legions", "The Devil's Argument", "God asked for faith. The Devil asked for a reason. The first angels who followed him did not want to rule creation — they wanted to be allowed to touch it. Their descendants still guard the pit, remembering a sky that belonged to everyone, before the war taught them to hate.", "minor", "devils_maw", "tablet"),
		_lore("minor_godswar_ruin", "The Last Battlefield", "Look closely at the wreckage of heaven: angel and devil lie tangled together, their armor grown into the same stone. In the end, neither host could tell whose war they had died in. The Ashenbound walks where both armies fell — and both sides still reach for the living.", "minor", "throne_of_ruin", "tablet"),
		_lore("minor_war_relic", "The First Wound", "The oldest scripture in Elarion is not a prayer. It is a truce written in a language no one living speaks, signed with the blood of both God and the Devil. The ink has faded, but the wound it describes still breathes beneath the world.", "minor", "", "archivist"),
		_lore("minor_war_names", "The Names of God", "The Flame has many names in Elarion: the Eternal Flame, the Heart of Cinders, the Last Light. The oldest name is hidden in the ruins of the Sundered Heaven. It is not a word for love. It is a word for a lock.", "minor", "", "archivist"),
		_lore("minor_seraph", "The Fallen Seraph", "She was the last captain of God's host. When God stopped answering, she kept fighting because she had never been taught to stop. Her sword remembers every soldier she cut down — and every one she failed to save.", "minor", "", "boss:fallen_seraph"),
		_lore("minor_morning_star", "The Morning Star", "The first and brightest of God's angels, who refused to kneel to a throne that demanded love as obedience. His pride became the Devil. He still loves creation enough to burn it rather than see it kneel.", "minor", "", "boss:morning_star"),
		_lore("minor_dying_god", "The Dying God", "The maker of the sky, broken on the throne He would not leave. His mind is the throne room; His voice is the Flame; His last command is still obeyed by soldiers who no longer know what they are fighting for. He asks the Ashenbound to take the sword from His hand.", "minor", "", "boss:dying_god"),
		_lore("minor_shattered_soul", "The Shattered Soul", "It wears your face because it is what the Flame sees when it looks at you: the same coal, the same stubborn refusal. It is not your enemy. It is your next reflection, if you make the same choice it once did.", "minor", "", "boss:shattered_soul"),
	]
	for l in defs:
		LORE_ORDER.append(l.id)
		LORE[l.id] = l


func major_lore_for_region(region_id: String) -> String:
	match region_id:
		"fallen": return "major_fallen"
		"hollow_mines": return "major_mines"
		"gloomroot_warrens": return "major_warrens"
		"cursed_forest": return "major_forest"
		"sunken_cathedral": return "major_cathedral"
		"frostveil_depths": return "major_depths"
		"ashen_citadel": return "major_citadel"
		"sundered_heaven": return "major_godswar"
		"devils_maw": return "major_devils_maw"
		"throne_of_ruin": return "major_godfall"
	return ""


func major_lore_total() -> int:
	var n := 0
	for lid in LORE_ORDER:
		if str(LORE[lid].get("kind", "")) == "major":
			n += 1
	return n


func boss_lore_id(boss_id: String) -> String:
	match boss_id:
		"iron_regent": return "minor_regent"
		"buried_titan": return "minor_titan"
		"gloomroot_matriarch": return "minor_matriarch"
		"hollow_stag": return "minor_stag"
		"silent_saint": return "minor_saint"
		"rimewrought_colossus": return "minor_colossus"
		"eternal_warden": return "minor_warden"
		"fallen_seraph": return "minor_seraph"
		"morning_star": return "minor_morning_star"
		"dying_god": return "minor_dying_god"
		"flame_devourer": return "minor_flame_devourer"
		"forgotten_king": return "minor_forgotten_king"
		"shattered_soul": return "minor_shattered_soul"
	return "minor_" + boss_id


# ---------------------------------------------------------------------------
# ENDINGS
# ---------------------------------------------------------------------------
func _build_endings() -> void:
	ENDINGS = {
		"restore": {"id": "restore", "title": "ENDING I — THE FLAME REKINDLED", "subtitle": "The cycle turns, but gently.",
			"text": "You pour your own ember into the dying heart of Elarion. The Eternal Flame rises again — smaller than before, warmer, no longer hungry. The Ashenbound body falls, empty at last, and the kingdom draws one long breath.\n\nIn the Sanctuary, the brazier burns gold instead of blue. Orla forges hinges for doors that have not been opened in a century. Carrow plants his banner in the earth and calls it a garden.\n\nThe Flame still asks for lives, one day. But it has learned to ask politely. Perhaps that is enough for now.",
			"unlock_skin": "ancient", "color": Color("#ffd36b")},
		"destroy": {"id": "destroy", "title": "ENDING II — THE ASHEN DAWN", "subtitle": "No more borrowed time.",
			"text": "You bring the Eternal Flame down with both hands. The shock rolls through Elarion like the closing of a book. The dead lie down. The mutated fall still. The kingdom begins, at last, to truly die.\n\nIt is terrible. It is quiet. And in the morning — a morning that no one paid for with a soul — a grey sun rises over a country that belongs to no one but itself.\n\nSomewhere in the Sanctuary, the Flame Child smiles. 'It was never life you owed it,' she says. 'It was only fear.'",
			"unlock_skin": "shadow", "color": Color("#9aa6cf")},
		"guardian": {"id": "guardian", "title": "ENDING III — THE NEW GUARDIAN", "subtitle": "Someone must hold the door.",
			"text": "You take the crown of cinders from the Forgotten King's ashes and sit upon the Heart's empty throne. The Eternal Flame kneels to you — not because you are stronger, but because you understand what it is.\n\nFrom this day, the Ashenbound walks the ruined kingdom as its warden. Those who come seeking the Heart find a figure in blackened plate waiting for them, and a choice that is at least honest.\n\nCenturies from now, another ember will stand before your throne. You hope they will hate you enough to do better.",
			"unlock_skin": "flameforged", "color": Color("#ff8b5a")},
		"truth": {"id": "truth", "title": "ENDING IV — THE UNBOUND TRUTH", "subtitle": "The Shattered Soul is whole, and so are you.",
			"text": "The Shattered Soul shatters — and does not scatter. Its shards turn slowly around you like a constellation remembering its shape. All ten pages of the truth burn in your chest, and for the first time, the Eternal Flame has nothing left to hide.\n\nYou do not rekindle it. You do not destroy it. You open it like a hand.\n\nThe fire that made Elarion a cage becomes a hearth that anyone may leave. Death returns, unremarkable and kind. The Ashenbound takes off the hood, and beneath it is only a person — free to rest, and free to choose the next morning.\n\nIn the Sanctuary, the Flame Child is gone. In her place, a small blue coal sits on the brazier, keeping the last watch of a story that has finally stopped repeating itself.",
			"unlock_skin": "voidborn", "color": Color("#e0c8ff")},
	}


func ending_order() -> Array:
	return ["restore", "destroy", "guardian", "truth"]


# ---------------------------------------------------------------------------
# RANDOM ROLLING HELPERS
# ---------------------------------------------------------------------------
func roll_rarity(rng: RandomNumberGenerator, depth: float = 1.0, luck: float = 0.0, min_tier: int = 0) -> int:
	var weights: Array = []
	var total := 0.0
	for i in range(RARITIES.size()):
		var w: float = RARITIES[i].weight
		if i >= 1:
			w *= 1.0 + (depth - 1.0) * 0.12 + luck * 0.55 + (0.18 if i >= 3 else 0.0) * (depth - 1.0)
		if i < min_tier:
			w = 0.0
		weights.append(w)
		total += w
	var r := rng.randf() * maxf(total, 0.001)
	var acc := 0.0
	for i in range(weights.size()):
		acc += weights[i]
		if r <= acc:
			return i
	return 0


func roll_mods(rng: RandomNumberGenerator, count: int) -> Array:
	var pool: Array = []
	for m in MODS:
		pool.append(m.id)
	var out: Array = []
	for i in range(mini(count, pool.size())):
		var k := rng.randi_range(0, pool.size() - 1)
		out.append(pool[k])
		pool.remove_at(k)
	return out


func roll_weapon_instance(base_id: String, depth: float, luck: float, rng: RandomNumberGenerator, rarity_override: int = -1, bonus_mods: int = 0) -> Dictionary:
	var rarity := rarity_override
	if rarity < 0:
		rarity = roll_rarity(rng, depth, luck)
	var mod_count: int = int(RARITIES[rarity].mods) + bonus_mods
	var skin := "rusted"
	var prof = get_node_or_null("/root/Profile")
	if prof != null:
		skin = prof.weapon_skins.get(base_id, "rusted")
	return {"base": base_id, "rarity": rarity, "mods": roll_mods(rng, mod_count), "skin": skin, "uid": rng.randi()}


func pick_loot_base(profile: Dictionary, rng: RandomNumberGenerator, depth: float = 1.0, prefer_region: String = "") -> String:
	# profile: {unlocked_weapons: Array}
	var unlocked: Array = profile.get("unlocked_weapons", ["rustfang", "ashen_bow"])
	var locked: Array = []
	for id in WEAPON_ORDER:
		if not id in unlocked:
			locked.append(id)
	var pool: Array = []
	if locked.size() > 0 and rng.randf() < 0.46:
		pool = locked.duplicate()
	else:
		pool = unlocked.duplicate()
		if locked.size() > 0:
			# small trickle of new unlocks
			for i in range(maxi(1, int(locked.size() / 5.0))):
				pool.append(locked[rng.randi_range(0, locked.size() - 1)])
	# mild depth bias towards later weapons, still varied
	if pool.is_empty():
		return "rustfang"
	return pool[rng.randi_range(0, pool.size() - 1)]


func weapon_effective_stats(inst: Dictionary, profile: Dictionary) -> Dictionary:
	var w := weapon(inst.get("base", "rustfang"))
	var rarity_i: int = int(inst.get("rarity", 0))
	var rar := rarity_by_index(rarity_i)
	var mastery: int = int(profile.get("weapon_mastery", {}).get(w.id, 0))
	var ash: int = int(profile.get("upgrades", {}).get("ashes", 0))
	var mult: float = float(rar.mult) * (1.0 + 0.07 * ash) * (1.0 + 0.06 * mastery)
	var dmg: float = float(w.dmg) * mult
	var crit: float = float(w.crit) + (0.03 * mastery * 0.0)
	var speed: float = float(w.interval)
	for m in inst.get("mods", []):
		if m == "critical":
			crit += 0.14
		elif m == "swift":
			speed *= 0.82
		elif m == "knockback":
			crit += 0.0
	var kb: float = float(w.kb)
	if "knockback" in inst.get("mods", []):
		kb *= 1.55
	return {"dmg": dmg, "interval": speed, "crit": clampf(crit, 0.0, 0.85), "kb": kb, "range": w.range, "rarity": rar, "mastery": mastery, "mods": inst.get("mods", [])}
