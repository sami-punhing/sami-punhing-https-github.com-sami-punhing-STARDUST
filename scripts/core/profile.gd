extends Node
## Profile - persistent save data and run loadout for ASHENBOUND.
## Stores permanent progression in user://ashenbound_save.json with a .bak fallback.

const SAVE_PATH := "user://ashenbound_save.json"
const SAVE_VERSION := 1

signal profile_changed
signal run_changed

# ---- permanent state ----
var version: int = SAVE_VERSION
var created: bool = false
var souls: int = 0
var total_souls: int = 0
var deaths: int = 0
var runs: int = 0
var bosses_defeated: Dictionary = {}        # id -> kill count
var main_bosses_cleared: Array = []         # ordered list of region bosses killed at least once
var unlocked_regions: Array = ["fallen"]
var cinderheart_unlocked: bool = false
var unlocked_weapons: Array = ["rustfang", "ashen_bow"]
var weapon_mastery: Dictionary = {}         # base id -> 0..5
var unlocked_skins: Array = ["rusted"]
var weapon_skins: Dictionary = {}           # base id -> preferred skin id
var armor_unlocked: Array = ["fallen"]
var equipped_armor: Dictionary = {"helm": "fallen_helm", "chest": "fallen_chest", "boots": "fallen_boots"}
var upgrades: Dictionary = {}
var lore_found: Array = []
var boss_seen: Array = []
var boss_studied: Array = []
var quest_knight: int = 0                   # 0 not started, 1 banner sought, 2 banner found (return), 3 done
var knight_met_field: bool = false
var banner_found: bool = false
var companion_unlocked: bool = false
var companion_requested: bool = false
var flame_child_stage: int = 0              # how many bosses she has commented on
var flame_child_rewarded: int = 0
var archivist_rumor: bool = false           # reveal secret rooms in next region
var endings_seen: Array = []
var stats: Dictionary = {"kills": 0, "boss_kills": 0, "best_combo": 0, "best_fever": 0, "chests": 0, "parries": 0, "lore": 0, "regions": 0, "playtime": 0.0, "ultimate_kills": 0}
var essences: int = 0                       # permanent +8 max health each (boss reward material)
var tutorial_flags: Dictionary = {}
var first_start_seen: bool = false
var last_region: String = "fallen"

# ---- run state ----
var run: Dictionary = {}
var shop_stock: Array = []
var shop_refreshes: int = 0
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	_rng.randomize()
	load_profile()
	if not run.has("weapons") or run.weapons.is_empty():
		reset_run_loadout(false)
		if shop_stock.is_empty():
			refresh_shop()
	_apply_profile_meta()


func _default_upgrades() -> Dictionary:
	var d := {}
	for u in DB.UPGRADES:
		d[u.id] = 0
	return d


func _default_run() -> Dictionary:
	return {"weapons": [], "active": 0, "boons": [], "flasks_left": 3, "extra_flasks": 0, "companion": false,
		"seed": 0, "region": "fallen", "in_region": false, "golden_gift": false, "next_region": ""}


func _apply_profile_meta() -> void:
	# sound settings could be applied by Sfx; nothing heavy here
	pass


func new_profile(reset_all: bool = true) -> void:
	souls = 0
	total_souls = 0
	deaths = 0
	runs = 0
	bosses_defeated = {}
	main_bosses_cleared = []
	unlocked_regions = ["fallen"]
	cinderheart_unlocked = false
	unlocked_weapons = ["rustfang", "ashen_bow"]
	weapon_mastery = {}
	unlocked_skins = ["rusted"]
	weapon_skins = {}
	armor_unlocked = ["fallen"]
	equipped_armor = {"helm": "fallen_helm", "chest": "fallen_chest", "boots": "fallen_boots"}
	upgrades = _default_upgrades()
	lore_found = ["minor_shattering", "minor_sanctuary"]
	boss_seen = []
	boss_studied = []
	quest_knight = 0
	knight_met_field = false
	banner_found = false
	companion_unlocked = false
	companion_requested = false
	flame_child_stage = 0
	flame_child_rewarded = 0
	archivist_rumor = false
	endings_seen = []
	stats = {"kills": 0, "boss_kills": 0, "best_combo": 0, "best_fever": 0, "chests": 0, "parries": 0, "lore": 0, "regions": 0, "playtime": 0.0, "ultimate_kills": 0}
	essences = 0
	tutorial_flags = {}
	first_start_seen = false
	last_region = "fallen"
	run = _default_run()
	reset_run_loadout(false)
	shop_stock = []
	refresh_shop()
	save_profile()
	profile_changed.emit()
	run_changed.emit()


func reset_run_loadout(announce: bool = true) -> void:
	var w1 := {"base": "rustfang", "rarity": 0, "mods": [], "skin": weapon_skins.get("rustfang", "rusted"), "uid": _rng.randi()}
	var w2 := {"base": "ashen_bow", "rarity": 0, "mods": [], "skin": weapon_skins.get("ashen_bow", "rusted"), "uid": _rng.randi()}
	run = _default_run()
	run.weapons = [w1, w2]
	run.active = 0
	run.flasks_left = max_flasks()
	run.companion = companion_unlocked and companion_requested
	if announce:
		run_changed.emit()
		save_profile()


func start_run(region_id: String) -> void:
	# called when descending from the Sanctuary
	runs += 1
	run.region = region_id
	run.in_region = true
	run.seed = int(Time.get_unix_time_from_system()) * 7919 + runs * 104729 + deaths * 31 + randi() % 99991
	run.flasks_left = maxi(run.flasks_left, max_flasks())
	run.extra_flasks = 0
	run.companion = companion_unlocked and companion_requested
	last_region = region_id
	save_profile()
	run_changed.emit()


func leave_region(keep_loadout: bool = true) -> void:
	run.in_region = false
	run.extra_flasks = 0
	run.flasks_left = max_flasks()
	if not keep_loadout:
		reset_run_loadout(false)
	refresh_shop()
	save_profile()
	run_changed.emit()


func next_door_region() -> String:
	# the region the shining door in the Sanctuary leads to (set by the level's shining door)
	var rid: String = str(run.get("next_region", ""))
	if rid == "":
		return ""
	if rid == "cinderheart":
		return "cinderheart" if cinderheart_unlocked else ""
	if rid in unlocked_regions:
		return rid
	return ""


func unlock_region(region_id: String) -> void:
	# the shining door at the end of a level opens the road to the next region,
	# even if the guardian of the current region still lives
	if region_id == "":
		return
	if region_id == "cinderheart":
		if not cinderheart_unlocked:
			cinderheart_unlocked = true
			save_profile()
			profile_changed.emit()
		return
	if DB.REGION_BY_ID.has(region_id) and not region_id in unlocked_regions:
		unlocked_regions.append(region_id)
		save_profile()
		profile_changed.emit()


func on_death() -> void:
	deaths += 1
	run.in_region = false
	reset_run_loadout(false)
	refresh_shop()
	save_profile()
	run_changed.emit()
	profile_changed.emit()


# ---------------------------------------------------------------------------
# STATS
# ---------------------------------------------------------------------------
func equipped_ids() -> Dictionary:
	return equipped_armor.duplicate()


func visual_set() -> String:
	var chest: String = str(equipped_armor.get("chest", "fallen_chest"))
	return str(DB.armor_piece(chest).get("set", "fallen"))


func has_full_set(set_id: String) -> bool:
	for slot in ["helm", "chest", "boots"]:
		var pid: String = str(equipped_armor.get(slot, ""))
		if DB.armor_piece(pid).get("set", "") != set_id:
			return false
	return true


func equip_piece(piece_id: String) -> bool:
	var p := DB.armor_piece(piece_id)
	if p.is_empty():
		return false
	if not p.set in armor_unlocked:
		return false
	equipped_armor[p.slot] = piece_id
	save_profile()
	run_changed.emit()
	return true


func max_flasks() -> int:
	return 3 + int(upgrades.get("flasks", 0)) + int(run.get("extra_flasks", 0))


func base_boon_slots() -> int:
	return 2 + int(upgrades.get("sockets", 0))


func max_boons() -> int:
	return base_boon_slots()


func armor_specials() -> Dictionary:
	var out := {}
	for slot in ["helm", "chest", "boots"]:
		var p := DB.armor_piece(str(equipped_armor.get(slot, "")))
		if p.is_empty():
			continue
		var sp: Dictionary = p.stats.get("special", {})
		for k in sp:
			out[k] = float(out.get(k, 0.0)) + float(sp[k])
	# set bonuses
	for s in DB.ARMOR_SETS:
		if has_full_set(s.id):
			for k in s.bonus:
				out[k] = float(out.get(k, 0.0)) + float(s.bonus[k])
	return out


func run_stats() -> Dictionary:
	var st := {
		"max_hp": 100.0 + 15.0 * int(upgrades.get("vitality", 0)) + 8.0 * essences,
		"damage_mult": 1.0 + 0.07 * int(upgrades.get("ashes", 0)),
		"attack_speed": 1.0, "crit_bonus": 0.0, "crit_damage": 1.75, "move_speed": 1.0,
		"dash_cd_mult": 1.0, "elem_res": 0.0, "defense": 0.0, "soul_gain": 1.0 + 0.10 * int(upgrades.get("fortune", 0)),
		"heal_bonus": 0.08 * int(upgrades.get("flasks", 0)), "ultimate_charge": 1.0, "parry_window": 0.24,
		"air_dash": 1 + (1 if int(upgrades.get("emberstep", 0)) >= 1 else 0), "lifesteal_kill": 0.0,
		"lava_ward": 0.0, "luck": 0.06 * int(upgrades.get("fortune", 0)), "parry_shock_mult": 1.0,
		"heal_on_special_hit": 0.0,
	}
	if int(upgrades.get("emberstep", 0)) >= 2:
		st.dash_cd_mult -= 0.15
	var def_total := 0.0
	var res_total := 0.0
	for slot in ["helm", "chest", "boots"]:
		var p := DB.armor_piece(str(equipped_armor.get(slot, "")))
		if p.is_empty():
			continue
		var ps: Dictionary = p.stats
		def_total += float(ps.get("def", 0.0))
		res_total += float(ps.get("res", 0.0))
		st.move_speed += float(ps.get("speed", 0.0)) / 100.0
		st.dash_cd_mult -= float(ps.get("dash_cd", 0.0)) / 100.0
		st.crit_bonus += float(ps.get("crit", 0.0)) / 100.0
	for set_id in armor_unlocked:
		if has_full_set(set_id):
			var s := DB.armor_set(set_id)
			if set_id == "royal":
				st.heal_bonus += 0.25
			elif set_id == "shadow":
				st.air_dash += 1
			elif set_id == "flame":
				st.lava_ward = 1.0
			elif set_id == "bone":
				st.lifesteal_kill += 2.0
			elif set_id == "crystal":
				st.parry_window += 0.12
				st.parry_shock_mult += 0.5
			elif set_id == "void":
				st.crit_damage += 0.35
			elif set_id == "hollow":
				st.ultimate_charge += 0.4
				st.heal_bonus += 0.10
			elif set_id == "fallen":
				st.soul_gain += 0.15
	var sp := armor_specials()
	for k in sp:
		match k:
			"soul_gain": st.soul_gain += float(sp[k])
			"heal_bonus": st.heal_bonus += float(sp[k])
			"air_dash": st.air_dash += int(sp[k])
			"lava_ward": st.lava_ward = maxf(st.lava_ward, float(sp[k]))
			"lifesteal_kill": st.lifesteal_kill += float(sp[k])
			"parry_master": st.parry_window += 0.12; st.parry_shock_mult += 0.5
			"crit_damage": st.crit_damage += float(sp[k])
			"ultimate_charge": st.ultimate_charge += float(sp[k])
	st.defense = clampf(def_total, 0.0, 60.0)
	st.elem_res += clampf(res_total / 100.0, 0.0, 0.6)
	st.dash_cd_mult = clampf(st.dash_cd_mult, 0.45, 1.2)
	st.move_speed = clampf(st.move_speed, 0.8, 1.3)
	# boons
	for b in run.get("boons", []):
		match b:
			"wrath": st.damage_mult += 0.15
			"alacrity": st.attack_speed += 0.12
			"cruelty": st.crit_bonus += 0.10; st.crit_damage += 0.20
			"ward": st.defense += 10.0
			"emberhide": st.elem_res += 0.30
			"leech": st.lifesteal_kill += 2.0
			"greed": st.soul_gain += 0.25
			"fleetfoot": st.move_speed += 0.09
			"guardian_angel": pass
			"vampiric_special": st.heal_on_special_hit += 3.0
	st.elem_res = clampf(st.elem_res, 0.0, 0.8)
	st.max_hp = round(st.max_hp)
	return st


func has_boon(id: String) -> bool:
	return id in run.get("boons", [])


func add_boon(id: String) -> bool:
	var boons: Array = run.get("boons", [])
	if id in boons:
		return false
	if boons.size() >= max_boons():
		return false
	boons.append(id)
	run.boons = boons
	save_profile()
	run_changed.emit()
	return true


func add_or_replace_boon(id: String) -> String:
	var boons: Array = run.get("boons", [])
	if id in boons:
		return ""
	if boons.size() < max_boons():
		boons.append(id)
		run.boons = boons
		return ""
	var old: String = str(boons[0])
	boons.remove_at(0)
	boons.append(id)
	run.boons = boons
	return old


func heal_amount() -> float:
	var st := run_stats()
	return 34.0 * (1.0 + st.heal_bonus)


# ---------------------------------------------------------------------------
# WEAPONS / LOOT
# ---------------------------------------------------------------------------
func unlock_weapon(base_id: String) -> bool:
	if base_id in unlocked_weapons:
		return false
	unlocked_weapons.append(base_id)
	return true


func unlock_skin(skin_id: String) -> bool:
	if skin_id in unlocked_skins:
		return false
	unlocked_skins.append(skin_id)
	return true


func unlock_armor_set(set_id: String) -> bool:
	if set_id in armor_unlocked:
		return false
	armor_unlocked.append(set_id)
	return true


func unlock_armor_piece_by_id(pid: String) -> bool:
	var p := DB.armor_piece(pid)
	if p.is_empty():
		return false
	return unlock_armor_set(p.set)


func locked_skins() -> Array:
	var out: Array = []
	for s in DB.SKINS:
		if not s.id in unlocked_skins:
			out.append(s.id)
	return out


func locked_armor_sets() -> Array:
	var out: Array = []
	for s in DB.ARMOR_SETS:
		if not s.id in armor_unlocked:
			out.append(s.id)
	return out


func pick_locked_weapon() -> String:
	var locked: Array = []
	for id in DB.WEAPON_ORDER:
		if not id in unlocked_weapons:
			locked.append(id)
	if locked.is_empty():
		return ""
	return locked[_rng.randi_range(0, locked.size() - 1)]


func new_weapon(base_id: String, rarity: int = -1, depth: float = 1.0, bonus_mods: int = 0) -> Dictionary:
	var inst := DB.roll_weapon_instance(base_id, depth, float(run_stats().luck), _rng, rarity, bonus_mods)
	unlock_weapon(base_id)
	return inst


func add_weapon_to_run(inst: Dictionary, replace_active: bool = true) -> Dictionary:
	var weapons: Array = run.get("weapons", [])
	unlock_weapon(str(inst.base))
	var replaced := {}
	if weapons.size() < 2:
		weapons.append(inst)
		run.weapons = weapons
		if weapons.size() == 1:
			run.active = 0
	else:
		var idx: int = int(run.get("active", 0)) if replace_active else 1
		idx = clampi(idx, 0, weapons.size() - 1)
		replaced = weapons[idx]
		weapons[idx] = inst
		run.weapons = weapons
	save_profile()
	run_changed.emit()
	return replaced


func set_active_weapon(idx: int) -> void:
	var weapons: Array = run.get("weapons", [])
	if idx >= 0 and idx < weapons.size():
		run.active = idx
		run_changed.emit()


func active_weapon() -> Dictionary:
	var weapons: Array = run.get("weapons", [])
	var idx: int = clampi(int(run.get("active", 0)), 0, max(0, weapons.size() - 1))
	if weapons.is_empty():
		return {"base": "rustfang", "rarity": 0, "mods": [], "skin": "rusted", "uid": 0}
	return weapons[idx]


func apply_preferred_skin(base_id: String, skin_id: String) -> bool:
	if not base_id in unlocked_weapons:
		return false
	if not skin_id in unlocked_skins:
		return false
	weapon_skins[base_id] = skin_id
	# also update any run weapons of that base
	for w in run.get("weapons", []):
		if w.base == base_id:
			w.skin = skin_id
	save_profile()
	run_changed.emit()
	return true


func add_item_to_run(inst: Dictionary) -> void:
	unlock_weapon(str(inst.base))
	add_weapon_to_run(inst, true)


# ---------------------------------------------------------------------------
# PROGRESSION
# ---------------------------------------------------------------------------
func award_souls(raw_amount: float, apply_bonus: bool = true) -> int:
	var mult := float(run_stats().soul_gain) if apply_bonus else 1.0
	var amount: int = int(round(raw_amount * mult))
	souls += amount
	total_souls += amount
	return amount


func spend_souls(cost: int) -> bool:
	if cost < 0 or souls < cost:
		return false
	souls -= cost
	save_profile()
	profile_changed.emit()
	return true


func upgrade_cost(up_id: String) -> int:
	var u: Dictionary = DB.UPGRADE_BY_ID.get(up_id, {})
	if u.is_empty():
		return 999999
	var rank: int = int(upgrades.get(up_id, 0))
	if rank >= int(u.max):
		return -1
	return int(u.costs[rank])


func upgrade_requirement_met(up_id: String) -> bool:
	var u: Dictionary = DB.UPGRADE_BY_ID.get(up_id, {})
	var req: String = str(u.get("requires", ""))
	if req == "":
		return true
	return boss_was_defeated(req)


func buy_upgrade(up_id: String) -> bool:
	var u: Dictionary = DB.UPGRADE_BY_ID.get(up_id, {})
	if u.is_empty():
		return false
	var cost := upgrade_cost(up_id)
	if cost < 0 or not upgrade_requirement_met(up_id):
		return false
	if not spend_souls(cost):
		return false
	upgrades[up_id] = int(upgrades.get(up_id, 0)) + 1
	# immediate benefits
	if up_id == "flasks":
		run.flasks_left = max_flasks()
	save_profile()
	profile_changed.emit()
	run_changed.emit()
	return true


func buy_mastery(base_id: String) -> bool:
	var rank: int = int(weapon_mastery.get(base_id, 0))
	if rank >= 5:
		return false
	if not base_id in unlocked_weapons:
		return false
	var cost: int = 50 + 50 * rank
	if not spend_souls(cost):
		return false
	weapon_mastery[base_id] = rank + 1
	save_profile()
	profile_changed.emit()
	run_changed.emit()
	return true


func mastery_cost(base_id: String) -> int:
	var rank: int = int(weapon_mastery.get(base_id, 0))
	if rank >= 5:
		return -1
	return 50 + 50 * rank


func forge_blueprint(base_id: String) -> bool:
	if base_id in unlocked_weapons:
		return false
	if not DB.WEAPONS.has(base_id):
		return false
	var cost: int = int(DB.WEAPONS[base_id].get("cost", 150))
	if not spend_souls(cost):
		return false
	unlock_weapon(base_id)
	save_profile()
	profile_changed.emit()
	return true


func build_weapon_cost(inst: Dictionary) -> int:
	var r: int = int(inst.get("rarity", 0))
	if r >= DB.RARITIES.size() - 1:
		return -1
	return 45 + 45 * (r + 1)


func upgrade_run_weapon_rarity(slot_idx: int) -> bool:
	var weapons: Array = run.get("weapons", [])
	if slot_idx < 0 or slot_idx >= weapons.size():
		return false
	var inst: Dictionary = weapons[slot_idx]
	var cost := build_weapon_cost(inst)
	if cost < 0:
		return false
	if not spend_souls(cost):
		return false
	var new_r: int = int(inst.rarity) + 1
	inst.rarity = new_r
	var base_mods: int = int(DB.RARITIES[new_r].mods)
	while inst.mods.size() < base_mods:
		var extra := DB.roll_mods(_rng, 1)
		for m in extra:
			if not m in inst.mods:
				inst.mods.append(m)
	weapons[slot_idx] = inst
	run.weapons = weapons
	save_profile()
	profile_changed.emit()
	run_changed.emit()
	return true


func learn_lore(lore_id: String) -> bool:
	if not DB.LORE.has(lore_id):
		return false
	if lore_id in lore_found:
		return false
	lore_found.append(lore_id)
	stats.lore = lore_found.size()
	save_profile()
	profile_changed.emit()
	return true


func major_lore_count() -> int:
	var n := 0
	for id in lore_found:
		if str(DB.LORE.get(id, {}).get("kind", "")) == "major":
			n += 1
	return n


func all_major_lore() -> bool:
	return major_lore_count() >= DB.major_lore_total()


func boss_was_defeated(id: String) -> bool:
	return int(bosses_defeated.get(id, 0)) > 0


func first_boss_kill(id: String) -> bool:
	return not boss_was_defeated(id)


func mark_boss_defeated(id: String) -> bool:
	var first := first_boss_kill(id)
	bosses_defeated[id] = int(bosses_defeated.get(id, 0)) + 1
	stats.boss_kills = int(stats.get("boss_kills", 0)) + 1
	if first:
		var b := DB.boss(id)
		if not id in main_bosses_cleared and b.region != "cinderheart":
			main_bosses_cleared.append(id)
		if not id in boss_seen:
			boss_seen.append(id)
		var lore_id: String = DB.boss_lore_id(id)
		if DB.LORE.has(lore_id):
			learn_lore(lore_id)
		# unlock next region
		if str(b.region) != "cinderheart":
			for r in DB.REGIONS:
				if str(r.unlock_after) == id and not r.id in unlocked_regions:
					unlocked_regions.append(r.id)
		if id == "eternal_warden":
			cinderheart_unlocked = true
	save_profile()
	profile_changed.emit()
	return first


func unlock_first_clear_bonuses(id: String) -> Dictionary:
	# called by boss reward flow on the first kill; returns summary
	var b := DB.boss(id)
	var out := {"skin": "", "armor": "", "upgrade": "", "souls": 0, "title": b.first_title}
	if str(b.first_skin) != "":
		if unlock_skin(b.first_skin):
			out.skin = b.first_skin
	if str(b.first_armor) != "":
		if unlock_armor_set(b.first_armor):
			out.armor = b.first_armor
	if str(b.first_upgrade) != "":
		var up: String = b.first_upgrade
		var u: Dictionary = DB.UPGRADE_BY_ID.get(up, {})
		if int(upgrades.get(up, 0)) < int(u.get("max", 1)):
			upgrades[up] = int(upgrades.get(up, 0)) + 1
			out.upgrade = up
			if up == "flasks":
				run.flasks_left = max_flasks()
	if int(b.first_souls) > 0:
		var s: int = award_souls(float(b.first_souls), false)
		out.souls = s
	# lore for the boss kill is handled by mark_boss_defeated
	save_profile()
	profile_changed.emit()
	run_changed.emit()
	return out


func add_essence() -> void:
	essences += 1
	save_profile()
	profile_changed.emit()
	run_changed.emit()


# ---------------------------------------------------------------------------
# LOST KNIGHT QUEST / FLAME CHILD
# ---------------------------------------------------------------------------
func start_knight_quest() -> void:
	if quest_knight == 0:
		quest_knight = 1
		save_profile()
		profile_changed.emit()


func collect_banner() -> void:
	if quest_knight == 1:
		quest_knight = 2
		banner_found = true
		stats.lore = lore_found.size()
		save_profile()
		profile_changed.emit()


func complete_knight_quest() -> bool:
	if quest_knight == 2:
		quest_knight = 3
		companion_unlocked = true
		learn_lore("minor_knight")
		award_souls(80.0, false)
		unlock_armor_set("bone")
		save_profile()
		profile_changed.emit()
		return true
	return false


func flame_child_talk() -> Dictionary:
	var boss_count := main_bosses_cleared.size()
	var out := {"new_stage": false, "souls": 0, "lore": ""}
	if boss_count > flame_child_stage:
		flame_child_stage = boss_count
		out.new_stage = true
	if boss_count > flame_child_rewarded:
		flame_child_rewarded = boss_count
		var s := award_souls(25.0, false)
		out.souls = s
		if not "minor_ashenbound" in lore_found:
			if learn_lore("minor_ashenbound"):
				out.lore = "minor_ashenbound"
	save_profile()
	profile_changed.emit()
	return out


func knight_field_appearance_chance() -> float:
	if quest_knight == 1 or quest_knight == 2:
		return 0.7
	if quest_knight >= 3:
		return 0.35
	return 0.0


func complete_knight_in_field() -> bool:
	if quest_knight == 2:
		return complete_knight_quest()
	return false


# ---------------------------------------------------------------------------
# SHOP
# ---------------------------------------------------------------------------
func refresh_shop() -> void:
	shop_refreshes += 1
	shop_stock = []
	var rng := RandomNumberGenerator.new()
	rng.seed = int(Time.get_unix_time_from_system()) + shop_refreshes * 977 + runs * 131 + deaths * 53
	var depth := 1.0 + 0.8 * float(main_bosses_cleared.size())
	# 1) weapon
	var base := DB.pick_loot_base({"unlocked_weapons": unlocked_weapons}, rng, depth)
	var inst := DB.roll_weapon_instance(base, depth, float(run_stats().luck) + 0.15, rng, -1, 0)
	var w := DB.weapon(base)
	var rar_i: int = int(inst.rarity)
	shop_stock.append({"kind": "weapon", "name": DB.item_display_name(inst), "desc": w.mechanic, "cost": 70 + 34 * rar_i, "sold": false, "data": inst, "rarity": rar_i, "base": base})
	# 2) armor piece or second weapon
	var locked_sets := locked_armor_sets()
	if locked_sets.size() > 0:
		var sid: String = locked_sets[rng.randi_range(0, locked_sets.size() - 1)]
		var set_d := DB.armor_set(sid)
		var slot: String = ["helm", "chest", "boots"][rng.randi_range(0, 2)]
		var pid: String = sid + "_" + slot
		var pd := DB.armor_piece(pid)
		shop_stock.append({"kind": "armor", "name": pd.name, "desc": "%s (%s set) — %s" % [pd.desc, set_d.name, set_d.bonus_text], "cost": 120, "sold": false, "data": pid, "armor_set": sid, "rarity": 2})
	else:
		var base2 := DB.pick_loot_base({"unlocked_weapons": unlocked_weapons}, rng, depth)
		var inst2 := DB.roll_weapon_instance(base2, depth, float(run_stats().luck) + 0.15, rng, -1, 0)
		var w2 := DB.weapon(base2)
		shop_stock.append({"kind": "weapon", "name": DB.item_display_name(inst2), "desc": w2.mechanic, "cost": 80 + 34 * int(inst2.rarity), "sold": false, "data": inst2, "rarity": int(inst2.rarity), "base": base2})
	# 3) skin
	var ls := locked_skins()
	if ls.size() > 0:
		var sk: String = ls[rng.randi_range(0, ls.size() - 1)]
		var sd := DB.skin_by_id(sk)
		shop_stock.append({"kind": "skin", "name": "Skin: " + sd.name, "desc": sd.desc + " Applies to all weapons once unlocked.", "cost": 160, "sold": false, "data": sk, "rarity": 3})
	else:
		shop_stock.append({"kind": "flask", "name": "Ember Tonic", "desc": "Restores all healing charges and grants +1 healing charge for this run.", "cost": 70, "sold": false, "data": "", "rarity": 1})
	# 4) boon
	var avail_boons: Array = []
	for b in DB.BOONS:
		if not b.id in run.get("boons", []):
			avail_boons.append(b.id)
	if avail_boons.size() > 0:
		var bid: String = avail_boons[rng.randi_range(0, avail_boons.size() - 1)]
		var bd := DB.boon_by_id(bid)
		shop_stock.append({"kind": "boon", "name": "Ash Boon: " + bd.name, "desc": bd.desc + (" (Replaces your oldest boon if full.)" if run.get("boons", []).size() >= max_boons() else ""), "cost": 95, "sold": false, "data": bid, "rarity": 2})
	else:
		shop_stock.append({"kind": "souls", "name": "Cinder Cache", "desc": "A pouch of refined souls. No strings attached.", "cost": 40, "sold": false, "data": 80, "rarity": 1})
	# 5) flask / heal
	shop_stock.append({"kind": "flask", "name": "Ember Tonic", "desc": "Fills all healing charges and grants +1 healing charge for this run.", "cost": 70, "sold": false, "data": "", "rarity": 1})
	save_profile()


func buy_shop_offer(index: int) -> Dictionary:
	if index < 0 or index >= shop_stock.size():
		return {"ok": false, "msg": "Nothing there."}
	var offer: Dictionary = shop_stock[index]
	if offer.sold:
		return {"ok": false, "msg": "Already sold."}
	var cost: int = int(offer.cost)
	if not spend_souls(cost):
		return {"ok": false, "msg": "Not enough souls."}
	var msg := ""
	match str(offer.kind):
		"weapon":
			unlock_weapon(str(offer.base))
			add_weapon_to_run(offer.data, true)
			msg = "%s equipped." % offer.name
		"armor":
			unlock_armor_piece_by_id(str(offer.data))
			msg = "%s unlocked." % offer.name
		"skin":
			if unlock_skin(str(offer.data)):
				msg = "Skin unlocked. Visit the Blacksmith to apply it."
			else:
				msg = "Skin already known."
		"boon":
			var old := add_or_replace_boon(str(offer.data))
			msg = "Boon gained."
			if old != "":
				msg = "Boon gained (" + str(DB.boon_by_id(old).get("name", old)) + " replaced)."
		"flask":
			run.extra_flasks = int(run.get("extra_flasks", 0)) + 1
			run.flasks_left = max_flasks()
			msg = "Healing charges refilled (+1 this run)."
		"souls":
			souls += int(offer.data)
			total_souls += int(offer.data)
			msg = "Found %d souls." % int(offer.data)
	offer.sold = true
	shop_stock[index] = offer
	save_profile()
	profile_changed.emit()
	run_changed.emit()
	return {"ok": true, "msg": msg}


# ---------------------------------------------------------------------------
# SAVE / LOAD
# ---------------------------------------------------------------------------
func to_dict() -> Dictionary:
	return {
		"version": SAVE_VERSION, "souls": souls, "total_souls": total_souls, "deaths": deaths, "runs": runs,
		"bosses_defeated": bosses_defeated, "main_bosses_cleared": main_bosses_cleared, "unlocked_regions": unlocked_regions,
		"cinderheart_unlocked": cinderheart_unlocked, "unlocked_weapons": unlocked_weapons, "weapon_mastery": weapon_mastery,
		"unlocked_skins": unlocked_skins, "weapon_skins": weapon_skins, "armor_unlocked": armor_unlocked,
		"equipped_armor": equipped_armor, "upgrades": upgrades, "lore_found": lore_found, "boss_seen": boss_seen,
		"boss_studied": boss_studied, "quest_knight": quest_knight, "knight_met_field": knight_met_field,
		"banner_found": banner_found, "companion_unlocked": companion_unlocked, "companion_requested": companion_requested,
		"flame_child_stage": flame_child_stage, "flame_child_rewarded": flame_child_rewarded,
		"archivist_rumor": archivist_rumor, "endings_seen": endings_seen, "stats": stats, "essences": essences,
		"tutorial_flags": tutorial_flags, "first_start_seen": first_start_seen, "last_region": last_region,
		"run": run, "shop_stock": shop_stock, "shop_refreshes": shop_refreshes, "created": created,
	}


func from_dict(d: Dictionary) -> void:
	version = int(d.get("version", SAVE_VERSION))
	souls = int(d.get("souls", 0))
	total_souls = int(d.get("total_souls", souls))
	deaths = int(d.get("deaths", 0))
	runs = int(d.get("runs", 0))
	bosses_defeated = d.get("bosses_defeated", {})
	main_bosses_cleared = d.get("main_bosses_cleared", [])
	unlocked_regions = d.get("unlocked_regions", ["fallen"])
	cinderheart_unlocked = bool(d.get("cinderheart_unlocked", false))
	unlocked_weapons = d.get("unlocked_weapons", ["rustfang", "ashen_bow"])
	weapon_mastery = d.get("weapon_mastery", {})
	unlocked_skins = d.get("unlocked_skins", ["rusted"])
	weapon_skins = d.get("weapon_skins", {})
	armor_unlocked = d.get("armor_unlocked", ["fallen"])
	equipped_armor = d.get("equipped_armor", {"helm": "fallen_helm", "chest": "fallen_chest", "boots": "fallen_boots"})
	upgrades = d.get("upgrades", {})
	var tmp_up := _default_upgrades()
	for k in tmp_up:
		if not upgrades.has(k):
			upgrades[k] = 0
	lore_found = d.get("lore_found", ["minor_shattering", "minor_sanctuary"])
	boss_seen = d.get("boss_seen", [])
	boss_studied = d.get("boss_studied", [])
	quest_knight = int(d.get("quest_knight", 0))
	knight_met_field = bool(d.get("knight_met_field", false))
	banner_found = bool(d.get("banner_found", false))
	companion_unlocked = bool(d.get("companion_unlocked", false))
	companion_requested = bool(d.get("companion_requested", false))
	flame_child_stage = int(d.get("flame_child_stage", 0))
	flame_child_rewarded = int(d.get("flame_child_rewarded", 0))
	archivist_rumor = bool(d.get("archivist_rumor", false))
	endings_seen = d.get("endings_seen", [])
	stats = d.get("stats", stats)
	for k in ["kills", "boss_kills", "best_combo", "best_fever", "chests", "parries", "lore", "regions", "playtime", "ultimate_kills"]:
		if not stats.has(k):
			stats[k] = 0
	essences = int(d.get("essences", 0))
	tutorial_flags = d.get("tutorial_flags", {})
	first_start_seen = bool(d.get("first_start_seen", false))
	last_region = str(d.get("last_region", "fallen"))
	run = d.get("run", _default_run())
	for k in _default_run():
		if not run.has(k):
			run[k] = _default_run()[k]
	shop_stock = d.get("shop_stock", [])
	shop_refreshes = int(d.get("shop_refreshes", 0))
	created = bool(d.get("created", true))
	# sanitize ids
	unlocked_weapons = _clean_ids(unlocked_weapons, DB.WEAPON_ORDER, ["rustfang", "ashen_bow"])
	unlocked_skins = _clean_ids(unlocked_skins, DB.SKINS.map(func(s): return s.id), ["rusted"])
	armor_unlocked = _clean_ids(armor_unlocked, DB.ARMOR_SETS.map(func(s): return s.id), ["fallen"])
	lore_found = _clean_ids(lore_found, DB.LORE_ORDER, ["minor_shattering", "minor_sanctuary"])
	unlocked_regions = _clean_ids(unlocked_regions, DB.REGIONS.map(func(r): return r.id), ["fallen"])
	# migration for older saves: regions unlocked by already-defeated guardians re-open automatically
	for r in DB.REGIONS:
		var ua: String = str(r.get("unlock_after", ""))
		if ua != "" and boss_was_defeated(ua) and not str(r.id) in unlocked_regions:
			unlocked_regions.append(str(r.id))
	if boss_was_defeated("eternal_warden"):
		cinderheart_unlocked = true
	# validate weapons
	var valid_w: Array = []
	for w in run.get("weapons", []):
		if w is Dictionary and DB.WEAPONS.has(str(w.get("base", ""))):
			w["rarity"] = clampi(int(w.get("rarity", 0)), 0, DB.RARITIES.size() - 1)
			if not w.has("mods"):
				w["mods"] = []
			if not w.has("skin") or not str(w.skin) in unlocked_skins:
				w["skin"] = "rusted"
			valid_w.append(w)
	run.weapons = valid_w
	run.active = clampi(int(run.get("active", 0)), 0, max(0, valid_w.size() - 1))
	run.boons = _clean_ids(run.get("boons", []), DB.BOONS.map(func(b): return b.id), [])
	# validate armor equipped
	for slot in ["helm", "chest", "boots"]:
		var pid: String = str(equipped_armor.get(slot, ""))
		var p := DB.armor_piece(pid)
		if p.is_empty() or not p.set in armor_unlocked:
			equipped_armor[slot] = "fallen_" + slot


func _clean_ids(arr: Array, valid: Array, fallback: Array) -> Array:
	var out: Array = []
	for x in arr:
		if x in valid and not x in out:
			out.append(x)
	if out.is_empty():
		out = fallback.duplicate()
	return out


func save_profile() -> bool:
	created = true
	var data := to_dict()
	var tmp_path := SAVE_PATH + ".tmp"
	var f := FileAccess.open(tmp_path, FileAccess.WRITE)
	if f == null:
		push_warning("ASHENBOUND: could not open save file for writing")
		return false
	f.store_string(JSON.stringify(data))
	f.close()
	# keep previous save as .bak
	if FileAccess.file_exists(SAVE_PATH):
		var old := FileAccess.get_file_as_string(SAVE_PATH)
		if old.length() > 2:
			var b := FileAccess.open(SAVE_PATH + ".bak", FileAccess.WRITE)
			if b != null:
				b.store_string(old)
				b.close()
	var da := DirAccess.open("user://")
	if da != null:
		da.rename(SAVE_PATH.get_file() + ".tmp", SAVE_PATH.get_file())
	return true


func load_profile() -> bool:
	for path in [SAVE_PATH, SAVE_PATH + ".bak"]:
		if not FileAccess.file_exists(path):
			continue
		var text := FileAccess.get_file_as_string(path)
		var parsed = JSON.parse_string(text)
		if parsed is Dictionary and parsed.has("souls"):
			from_dict(parsed)
			return true
	# no valid save: fresh profile in memory (do not write until a new game starts or progress is made)
	new_profile(false)
	return false


func export_save_string() -> String:
	return JSON.stringify(to_dict())


func import_save_string(text: String) -> bool:
	var parsed = JSON.parse_string(text)
	if parsed is Dictionary and parsed.has("souls"):
		from_dict(parsed)
		save_profile()
		profile_changed.emit()
		run_changed.emit()
		return true
	return false
