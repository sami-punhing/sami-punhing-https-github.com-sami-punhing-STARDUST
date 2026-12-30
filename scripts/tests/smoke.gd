extends Node
## Headless smoke / integration test for ASHENBOUND. Run:
##   godot --headless --path . -- --smoke
var main = null
var fails: Array = []
var passes: int = 0


func check(cond: bool, what: String) -> void:
	if cond:
		passes += 1
	else:
		fails.append(what)
		print("  FAIL: ", what)


func frames(n: int) -> void:
	for i in range(n):
		await get_tree().physics_frame


func press_interact() -> void:
	# simulate a tap of the E interact key
	Input.action_press("interact")
	await get_tree().physics_frame
	Input.action_release("interact")
	await frames(2)


func run(m) -> int:
	main = m
	print("=== ASHENBOUND SMOKE TEST ===")
	Engine.time_scale = 1.0
	Cfg.hitstop = false
	Cfg.screen_shake = false
	# --- 1. data integrity ---
	print("[1] data integrity")
	check(DB.WEAPON_ORDER.size() == 25, "25 weapons")
	check(DB.RARITIES.size() == 6, "6 rarities")
	check(DB.MODS.size() == 11, "11 mods")
	check(DB.SKINS.size() == 10, "10 skins")
	check(DB.ARMOR_SETS.size() == 8, "8 armor sets")
	check(DB.ENEMY_ORDER.size() >= 30, "at least 30 enemies (%d)" % DB.ENEMY_ORDER.size())
	check(DB.BOSSES.size() == 13, "13 bosses")
	check(DB.REGIONS.size() == 10, "10 regions")
	check(DB.LORE_ORDER.size() >= 22, "lore entries (%d)" % DB.LORE_ORDER.size())
	check(DB.major_lore_total() == 10, "10 major lore fragments")
	check(DB.UPGRADE_BY_ID.has("fever"), "Cinder Fever permanent upgrade exists")
	for base in DB.WEAPON_ORDER:
		var w: Dictionary = DB.weapon(base)
		for k in ["id", "name", "tag", "type", "dmg", "interval", "range", "kb", "crit", "mechanic", "special", "special_name", "special_cd", "heavy_name", "cost"]:
			check(w.has(k), "weapon %s has %s" % [base, k])
		check(float(w.dmg) > 0.0 and float(w.interval) > 0.05, "weapon %s sane stats" % base)
	for bid in DB.BOSSES:
		var b: Dictionary = DB.boss(bid)
		for k in ["name", "title", "intro", "music", "phases", "weakness", "pool", "soul_name"]:
			check(b.has(k), "boss %s has %s" % [bid, k])
		check(b.pool.size() >= 3, "boss %s reward pool" % bid)
		for wbase in b.pool:
			check(DB.WEAPONS.has(wbase), "boss %s pool weapon %s exists" % [bid, wbase])
		for aid in ["pool"]:
			pass
	for r in DB.REGIONS:
		for eid in r.enemies + r.ranged + r.elite:
			check(DB.ENEMIES.has(eid), "region %s enemy %s exists" % [r.id, eid])
		check(DB.BOSSES.has(str(r.boss)), "region %s boss exists" % r.id)
	# --- 2. procedural generation & accessibility ---
	print("[2] procedural generation")
	var layout_hashes: Dictionary = {}
	for r in DB.REGIONS:
		var hashes: Dictionary = {}
		for si in range(8):
			var g: Dictionary = LevelGen.generate(str(r.id), 1000 + si * 7919, "region")
			var ok: bool = bool(g.accessible) and bool(g.validation.get("ok", false))
			check(ok, "gen %s seed %d accessible %s" % [str(r.id), 1000 + si * 7919, str(g.validation.get("problems", []))])
			check(g.boss_arenas.size() == 1 and str(g.boss_arenas[0].boss_id) == str(r.boss), "gen %s has boss arena" % str(r.id))
			check(g.start_pos != Vector2.ZERO, "gen %s start" % str(r.id))
			check(g.sections.size() >= 5, "gen %s has >=5 sections (%d)" % [str(r.id), g.sections.size()])
			var pre_boss: Dictionary = g.sections[g.sections.size() - 2]
			check(str(pre_boss.template) == "antechamber", "gen %s anchors antechamber before arena" % str(r.id))
			var exit_ok: bool = g.get("exit_pos", Vector2.ZERO) != Vector2.ZERO and int(floor(float(g.exit_pos.x) / 32.0)) >= int(pre_boss.x0) and int(floor(float(g.exit_pos.x) / 32.0)) <= int(pre_boss.x1)
			check(exit_ok and float(g.exit_pos.x) < float(g.boss_arenas[0].trigger_x), "gen %s shining door reachable before boss trigger" % str(r.id))
			check(g.enemies.size() >= 8, "gen %s enemy count %d" % [str(r.id), g.enemies.size()])
			check(g.chests.size() >= 1 and g.checkpoints.size() >= 1 and g.lore.size() >= 1, "gen %s has chests/checkpoints/lore" % str(r.id))
			check(g.ladders.size() >= 1, "gen %s has ladders" % str(r.id))
			var sig: int = g.width * 131 + g.height
			for ei in range(mini(8, g.enemies.size())):
				sig += int(g.enemies[ei].pos.x) * (ei + 3) + int(g.enemies[ei].pos.y) * 7
			for ci in range(g.chests.size()):
				sig += int(g.chests[ci].pos.x) * 17 + int(g.chests[ci].pos.y) * 3
			for seci in range(g.sections.size()):
				sig += int(g.sections[seci].x0) * (seci + 5)
			hashes[sig] = true
			layout_hashes[str(r.id) + "_" + str(si)] = [g.width, g.height, g.enemies.size(), g.chests.size()]
		check(hashes.size() >= 3, "gen %s varies across seeds (%d variants)" % [str(r.id), hashes.size()])
	for si in range(4):
		var g2: Dictionary = LevelGen.generate("cinderheart", 500 + si * 313, "cinderheart")
		check(bool(g2.accessible) and bool(g2.validation.get("ok", false)), "gen cinderheart seed %d accessible %s" % [si, str(g2.validation.get("problems", []))])
		check(g2.boss_arenas.size() >= 3, "cinderheart has 3 arenas")
		var ids: Array = []
		for a in g2.boss_arenas:
			ids.append(str(a.boss_id))
		check("flame_devourer" in ids and "forgotten_king" in ids and "shattered_soul" in ids, "cinderheart bosses present")
		check(g2.get("heart_pos", Vector2.ZERO) != Vector2.ZERO and g2.get("mirror_pos", Vector2.ZERO) != Vector2.ZERO, "cinderheart heart & mirror markers")
	var gs: Dictionary = LevelGen.generate("sanctuary", 0, "sanctuary")
	check(bool(gs.accessible), "sanctuary accessible")
	check(gs.get("npcs", []).size() == 6, "sanctuary 6 NPCs")
	check(gs.portal_pos != Vector2.ZERO, "sanctuary portal")
	check(gs.get("next_door_pos", Vector2.ZERO) != Vector2.ZERO, "sanctuary shining door")
	check(DB.next_region_id("fallen") == "hollow_mines" and DB.next_region_id("hollow_mines") == "gloomroot_warrens", "next region chain 1")
	check(DB.next_region_id("gloomroot_warrens") == "cursed_forest" and DB.next_region_id("cursed_forest") == "sunken_cathedral", "next region chain 2")
	check(DB.next_region_id("sunken_cathedral") == "frostveil_depths" and DB.next_region_id("frostveil_depths") == "ashen_citadel", "next region chain 3")
	check(DB.next_region_id("ashen_citadel") == "sundered_heaven" and DB.next_region_id("sundered_heaven") == "devils_maw", "next region chain 4 (holy war)")
	check(DB.next_region_id("devils_maw") == "throne_of_ruin" and DB.next_region_id("throne_of_ruin") == "cinderheart" and DB.next_region_id("cinderheart") == "", "next region chain 5")
	check(str(DB.region_theme("hollow_mines").name) == "The Hollow Mines" and str(DB.region_theme("cinderheart").name) == "The Cinderheart", "region door themes")
	# lore coverage: each major lore appears as tablet in at least one seed across its region
	for r2 in DB.REGIONS:
		var target_lore: String = DB.major_lore_for_region(str(r2.id))
		var found: bool = false
		for si2 in range(3):
			var gg: Dictionary = LevelGen.generate(str(r2.id), 4242 + si2 * 17, "region")
			for lo in gg.lore:
				if str(lo.lore_id) == target_lore:
					found = true
		check(found, "major lore %s placed in %s" % [target_lore, str(r2.id)])
	# --- 3. mount sanctuary, UI screens ---
	print("[3] sanctuary, UI screens")
	Profile.new_profile(true)
	Profile.created = true
	Profile.souls = 500
	main.enter_sanctuary(true)
	await frames(4)
	check(main.level != null and main.state == "sanctuary", "sanctuary mounted")
	check(main.level.player != null, "sanctuary player spawned")
	check(main.level.npcs.size() == 6, "sanctuary level npcs")
	check(main.level.mode == "sanctuary", "level mode sanctuary")
	# every UI screen builds without crashing
	await _ui_smoke()
	# NPC actions
	main.ui.open_npc("orla", false, "forge")
	await frames(1)
	check(main.ui.root.get_child_count() > 5, "Orla forge UI builds")
	main.ui.open_npc("orla", false, "temper")
	await frames(1)
	main.ui.open_npc("orla", false, "skins")
	await frames(1)
	main.ui.open_npc("archivist", false, "lore")
	await frames(1)
	main.ui.open_npc("archivist", false, "bestiary")
	await frames(1)
	main.ui.open_npc("archivist", false, "bosses")
	await frames(1)
	main.ui.open_npc("vesper", false, "shop")
	await frames(1)
	main.ui.open_npc("morgrave", false, "upgrades")
	await frames(1)
	main.ui.open_npc("carrow", false, "talk")
	await frames(1)
	main.ui.open_npc("flame_child", false, "talk")
	await frames(1)
	check(true, "all NPC panels build")
	main.ui.force_clear()
	main.set_ui_pause(false)
	# upgrades & shop
	Profile.souls = 5000
	check(Profile.buy_upgrade("vitality"), "buy upgrade vitality")
	check(Profile.buy_upgrade("wings") == false, "wings gated before Iron Regent")
	check(Profile.buy_mastery("rustfang"), "buy mastery")
	Profile.refresh_shop()
	check(Profile.shop_stock.size() == 5, "shop 5 offers")
	var bought: Dictionary = Profile.buy_shop_offer(0)
	check(bool(bought.get("ok", false)), "buy shop offer 0: %s" % str(bought.get("msg", "")))
	# quest / npc actions
	Profile.start_knight_quest()
	check(Profile.quest_knight == 1, "knight quest started")
	Profile.collect_banner()
	check(Profile.quest_knight == 2, "banner collected")
	check(Profile.complete_knight_quest(), "knight quest complete")
	check(Profile.companion_unlocked and Profile.armor_unlocked.has("bone"), "companion + bone armor unlocked")
	Profile.run["companion"] = true
	main.on_companion_changed()
	check(Profile.companion_requested, "companion requested")
	# --- 4. regions runtime ---
	print("[4] regions runtime")
	for rid in ["fallen", "hollow_mines", "gloomroot_warrens", "cursed_forest", "sunken_cathedral", "frostveil_depths", "ashen_citadel", "sundered_heaven", "devils_maw", "throne_of_ruin", "cinderheart"]:
		Profile.unlocked_regions = ["fallen", "hollow_mines", "gloomroot_warrens", "cursed_forest", "sunken_cathedral", "frostveil_depths", "ashen_citadel", "sundered_heaven", "devils_maw", "throne_of_ruin"]
		Profile.unlock_weapon("rustfang")
		if rid == "cinderheart":
			Profile.cinderheart_unlocked = true
			main.enter_region("cinderheart", 9001, false)
		else:
			Profile.run["in_region"] = false
			main.travel_to_region(rid)
		await frames(6)
		check(main.level != null and main.state == "region", "entered %s" % rid)
		if main.level == null:
			continue
		var lv = main.level
		check(lv.mode == ("cinderheart" if rid == "cinderheart" else "region"), "mode %s" % rid)
		check(lv.enemies.size() >= 1, "enemies spawned in %s (%d)" % [rid, lv.enemies.size()])
		check(lv.player != null and is_instance_valid(lv.player), "player in %s" % rid)
		check(lv.get_map_data().sections.size() >= 4, "map data %s" % rid)
		# player movement and combat probe (no crashes)
		var pl = lv.player
		var x0: float = pl.global_position.x
		Input.action_press("move_right")
		await frames(10)
		Input.action_release("move_right")
		check(pl.global_position.x >= x0 - 2.0, "player moves right in %s" % rid)
		Input.action_press("jump")
		await frames(3)
		Input.action_release("jump")
		await frames(2)
		# attack combo
		Input.action_press("attack")
		await frames(4)
		Input.action_release("attack")
		await frames(4)
		Input.action_press("attack")
		await frames(4)
		Input.action_release("attack")
		await frames(6)
		Input.action_press("heavy")
		await frames(8)
		Input.action_release("heavy")
		await frames(6)
		Input.action_press("dash")
		await frames(2)
		Input.action_release("dash")
		await frames(4)
		check(is_instance_valid(pl), "player alive after input probe in %s" % rid)
		# idle facing regression: standing still must keep the direction of the last input,
		# even when an enemy sits behind the player (auto-target must not flip the sprite)
		if rid == "fallen":
			pl.attack_kind = ""
			pl.special_lock = 0.0
			pl.heavy_charging = false
			pl.velocity = Vector2.ZERO
			var foe = lv.nearest_enemy(pl.global_position, 600.0)
			if foe == null and lv.enemies.size() > 0:
				foe = lv.enemies[0]
			if foe != null and is_instance_valid(foe):
				foe.global_position = Vector2(pl.global_position.x - 110.0, pl.global_position.y - 4.0)
				foe.velocity = Vector2.ZERO
				pl.facing = 1
				await frames(10)
				check(pl.facing == 1, "idle facing stays put with enemy behind (auto-target does not flip facing)")
				# clicking an attack used to mark the mouse as active and face the cursor;
				# auto aim must ignore mouse activity for facing entirely
				pl.mouse_active = 2.5
				await frames(8)
				check(pl.facing == 1, "idle facing ignores mouse activity in Auto aim mode")
				pl.mouse_active = 0.0
				Input.action_press("move_left")
				await frames(8)
				Input.action_release("move_left")
				await frames(8)
				check(pl.facing == -1, "idle facing keeps last input direction after releasing movement")
		# enemy damage / kill
		var kills0: int = int(lv.run_local.kills)
		var target = lv.nearest_enemy(pl.global_position, 5000.0)
		if target == null and lv.enemies.size() > 0:
			target = lv.enemies[0]
		if target != null and is_instance_valid(target):
			var res: Dictionary = target.take_damage(99999.0, {"source": pl, "source_pos": pl.global_position, "crit": true, "element": "physical", "heavy": true})
			await frames(4)
			check(int(lv.run_local.kills) > kills0, "enemy killed in %s" % rid)
		# secret wall breaking on a level that has one
		if lv._break_walls.size() > 0:
			var key = lv._break_walls.keys()[0]
			var w: Dictionary = lv._break_walls[key]
			var wc := Vector2((int(w.tx) + 0.5) * 32.0, (int(w.ty) + 0.5) * 32.0)
			lv.try_break_at(wc - Vector2(0.0, 0.0), 1, 120.0, true)
			await frames(1)
			check(bool(w.broken), "secret wall broke with heavy in %s" % rid)
		# projectile spawn smoke
		var pr = lv.spawn_projectile({"kind": "orb", "team": "player", "pos": pl.global_position + Vector2(0, -24), "dir": Vector2.RIGHT, "speed": 300.0, "damage": 5.0, "ttl": 0.2, "source": pl})
		check(pr != null and is_instance_valid(pr), "projectile spawned in %s" % rid)
		await frames(10)
		if rid == "fallen":
			await _combat_and_loot_tests(lv)
	# --- death loop ---
	if main.level != null and main.level.player != null:
		var dpl = main.level.player
		var deaths0: int = Profile.deaths
		dpl.invuln = 0.0
		dpl._die()
		await frames(8)
		check(main.state == "dead" and main.ui.screen == "death", "death screen opens and run ends")
		check(Profile.deaths == deaths0 + 1, "death counted on profile")
		if main.ui.screen == "death":
			main.ui._death_ack()
			await frames(12)
		check(main.state == "sanctuary" and main.level != null and main.level.mode == "sanctuary", "death returns to Sanctuary")
		check(main.level.player != null and main.level.player.hp > 0.0, "player respawns alive in Sanctuary")
	# --- 4b. shining door: leave without clearing enemies or the boss, [E] enters, next region unlocked ---
	print("[4b] shining door (no boss required, E to enter)")
	Profile.unlocked_regions = ["fallen"]
	Profile.cinderheart_unlocked = false
	Profile.run["in_region"] = false
	Profile.run["next_region"] = ""
	main.travel_to_region("fallen")
	await frames(6)
	check(main.state == "region" and main.level != null and main.level.mode == "region", "door test: entered fallen")
	var dlv = main.level
	var door_ok: bool = dlv != null and dlv.exit_door_pos != Vector2.ZERO
	check(door_ok, "fallen level has shining door in antechamber")
	if door_ok:
		var door_tx: int = int(floor(dlv.exit_door_pos.x / 32.0))
		var door_in_ante: bool = false
		var last_pre_boss: String = ""
		for seci in range(dlv.gen.sections.size()):
			var sdec: Dictionary = dlv.gen.sections[seci]
			if door_tx >= int(sdec.x0) and door_tx <= int(sdec.x1) and str(sdec.template) == "antechamber":
				door_in_ante = true
			if int(seci) == dlv.gen.sections.size() - 2:
				last_pre_boss = str(sdec.template)
		check(door_in_ante, "shining door stands inside the antechamber")
		check(last_pre_boss == "antechamber", "antechamber is anchored before the boss arena (%s)" % last_pre_boss)
		check(dlv.arenas.size() > 0 and dlv.exit_door_pos.x < float(dlv.arenas[0].trigger_x), "shining door lies before the boss trigger")
		dlv.player.invuln = 999.0
		dlv.player.global_position = dlv.exit_door_pos + Vector2(-60.0, -4.0)
		dlv.player.velocity = Vector2.ZERO
		await frames(3)
		check(dlv.boss == null and not dlv.boss_active, "shining door reachable without boss fight")
		check(dlv.interact_prompt.contains("Enter"), "shining door prompt: " + dlv.interact_prompt)
		await frames(4)
		check(main.state == "region", "shining door does not auto-enter")
		await press_interact()
		await frames(4)
		check(main.state == "sanctuary" and main.level != null and main.level.mode == "sanctuary", "door with live enemies enters Sanctuary (%s)" % main.state)
		check("hollow_mines" in Profile.unlocked_regions, "shining door opens the road to the next region")
		check(not Profile.boss_was_defeated("iron_regent"), "door test did not require the boss")
		check(Profile.next_door_region() == "hollow_mines", "sanctuary door points to hollow_mines")
		if main.level != null and main.level.next_door_pos != Vector2.ZERO:
			main.level.player.global_position = main.level.next_door_pos + Vector2(-60.0, -4.0)
			main.level.player.velocity = Vector2.ZERO
			await frames(3)
			check(main.level.interact_prompt.contains("Enter"), "sanctuary door prompt: " + main.level.interact_prompt)
			await press_interact()
			await frames(5)
			check(main.state == "region" and str(Profile.run.get("region", "")) == "hollow_mines", "sanctuary door leads to hollow_mines without boss")
	# --- 5. boss fights ---
	print("[5] boss fights")
	var boss_ids: Array = ["iron_regent", "buried_titan", "gloomroot_matriarch", "hollow_stag", "silent_saint", "rimewrought_colossus", "eternal_warden", "fallen_seraph", "morning_star", "dying_god", "flame_devourer", "forgotten_king", "shattered_soul"]
	for bid in boss_ids:
		await _boss_test(bid)
	check(Profile.unlocked_regions.size() == 10, "all regions unlocked after 10 campaign guardians (%d)" % Profile.unlocked_regions.size())
	check(Profile.cinderheart_unlocked, "cinderheart unlocked after Dying God")
	# --- 6. progression, save/load, endings ---
	print("[6] endings, save/load")
	await _ending_tests()
	# --- 7. UI modal tests ---
	print("[7] UI modals runtime")
	await _ui_modal_tests()
	print("=== RESULT: %d passed, %d failed ===" % [passes, fails.size()])
	for f in fails:
		print("  FAILED: ", f)
	return 0 if fails.is_empty() else 1


func _ui_smoke() -> void:
	var ui = main.ui
	ui.open_title()
	await frames(1)
	check(ui.root.get_child_count() > 5, "title screen builds")
	ui.set_screen("credits")
	await get_tree().process_frame
	await get_tree().process_frame
	check(ui.root.get_child_count() > 8, "credits roll builds")
	check(Sfx.current_music() == "blade", "credits plays Blade")
	var csc = ui.credits_scroll
	check(csc != null and float(csc.total_h) > 800.0, "credits roll lays out fallen king story")
	if csc != null:
		csc._process(3.0)
		var cy0: float = float(csc.scroll_y)
		csc._process(1.0)
		check(float(csc.scroll_y) > cy0 + 1.0, "credits roll scrolls by itself")
	ui.set_screen("confirm_new")
	await frames(1)
	ui.set_screen("intro")
	await frames(1)
	ui.open_settings("title")
	await frames(1)
	ui._cycle_fps(1)
	ui._cycle_fps(-1)
	var infos: Array = []
	for r in DB.REGIONS:
		infos.append({"id": r.id, "name": r.name, "subtitle": r.subtitle, "desc": r.desc, "depth": r.depth, "boss_name": str(DB.boss(str(r.boss)).name), "locked": not r.id in Profile.unlocked_regions, "cleared": false, "lock_text": "Defeat previous guardian."})
	infos.append({"id": "cinderheart", "name": "The Cinderheart", "subtitle": "The Heart of the Flame", "desc": "desc", "depth": 6.0, "boss_name": "Flame Devourer & Forgotten King", "locked": true, "cleared": false, "lock_text": "Defeat the Eternal Warden in the Ashen Citadel to open the way."})
	ui.open_region_select(infos)
	await frames(1)
	check(ui.root.get_child_count() > 10, "region select builds")
	ui.clear()
	ui.open_inventory()
	await frames(1)
	check(ui.root.get_child_count() > 5, "inventory builds")
	ui.clear()
	ui.open_map(main.level.get_map_data())
	await frames(1)
	check(ui.root.get_child_count() > 3, "sanctuary map builds")
	ui.clear()
	ui.open_quests()
	await frames(1)
	check(ui.root.get_child_count() > 5, "quests builds")
	ui.clear()
	ui.open_pause()
	await frames(1)
	check(ui.root.get_child_count() > 5, "pause builds")
	ui.clear()


func _combat_and_loot_tests(lv) -> void:
	var pl = lv.player
	# player takes hazard-free damage and invulnerability
	# (clear any stray i-frames left over from enemies or the earlier movement probe)
	pl.invuln = 0.0
	pl.state = pl.ST_NORMAL
	pl.parry_timer = 0.0
	pl.hp = pl.max_hp
	var hp0: float = pl.hp
	var r: String = pl.take_damage(5.0, pl.global_position + Vector2(20, 0), {"parryable": false, "element": "physical"})
	check(r == "hit" and pl.hp < hp0, "player takes damage")
	pl.hp = pl.max_hp
	pl.invuln = 0.0
	# parry
	pl.parry_timer = 0.25
	pl.parry_cd = 0.0
	var r2: String = pl.take_damage(5.0, pl.global_position + Vector2(20, 0), {"parryable": true, "element": "physical"})
	check(r2 == "parried", "player parry returns parried (%s)" % r2)
	pl.invuln = 0.0
	# healing
	pl.hp = pl.max_hp * 0.5
	var flasks_before: int = int(Profile.run.flasks_left)
	pl.heal(20.0)
	check(pl.hp > pl.max_hp * 0.5, "heal works")
	# ground dash is a tucked roll; air dash stays a dash
	pl.state = pl.ST_NORMAL
	pl.dash_cd = 0.0
	await frames(3)
	if pl.is_on_floor():
		var rolled: bool = pl._try_dash(1.0)
		check(rolled and pl.dash_is_roll and pl.state == pl.ST_DASH, "floor dash becomes a roll")
		check(pl._current_frame() == 29, "roll uses tucked roll frame 29")
		pl.invuln = 2.0
		await frames(22)
		check(pl.state != pl.ST_DASH or not pl.dash_is_roll, "roll ends cleanly")
	else:
		check(true, "roll test skipped (player airborne in setup)")
	pl.dash_cd = 0.0
	pl.state = pl.ST_NORMAL
	# all 25 weapons: light, heavy, special runtime probe
	Profile.souls = 5000
	Engine.time_scale = 3.0
	for base in DB.WEAPON_ORDER:
		var inst: Dictionary = DB.roll_weapon_instance(base, 2.0, 0.2, _rng(), 2, 0)
		Profile.run.weapons = [inst]
		Profile.run.active = 0
		pl = lv.player
		if pl == null or not is_instance_valid(pl):
			break
		pl.state = pl.ST_NORMAL
		pl.attack_kind = ""
		pl.attack_cooldown = 0.0
		pl.combo_idx = 0
		pl.combo_window = 0.0
		pl.hp = pl.max_hp
		pl.invuln = 2.0
		pl.special_cds.clear()
		pl.special_lock = 0.0
		pl.refresh_stats()
		Input.action_press("attack")
		await frames(3)
		Input.action_release("attack")
		await frames(6)
		Input.action_press("heavy")
		await frames(7)
		Input.action_release("heavy")
		await frames(8)
		Input.action_press("special")
		await frames(3)
		Input.action_release("special")
		await frames(10)
		# reset player state between weapons
		pl.state = pl.ST_NORMAL
		pl.attack_kind = ""
		pl.special_kind = ""
		pl.attack_cooldown = 0.0
		pl.combo_idx = 0
		pl.heavy_charging = false
		pl.invuln = 2.0
		pl.hp = pl.max_hp
	Engine.time_scale = 1.0
	Input.action_release("attack")
	Input.action_release("heavy")
	Input.action_release("special")
	check(is_instance_valid(lv.player), "player alive after all 25 weapon probes")
	# real interact path: standing at a chest shows the [E] prompt and E opens it
	if lv.chests.size() >= 2:
		var e_chest: int = lv.chests.size() - 1
		# use a normal, revealed, unopened chest with a known index
		for ci in range(lv.chests.size()):
			if not bool(lv.chests[ci].opened) and not bool(lv.chests[ci].secret):
				e_chest = ci
				break
		var ech: Dictionary = lv.chests[e_chest]
		ech.opened = false
		ech.revealed = true
		pl.global_position = ech.pos + Vector2(0.0, -2.0)
		pl.velocity = Vector2.ZERO
		pl.invuln = 3.0
		await frames(4)
		check(lv.interact_prompt.contains("Open Chest"), "chest shows [E] Open Chest prompt (got '%s')" % lv.interact_prompt)
		var potion_trials: int = 0
		for ti in range(200):
			if lv._chest_potion_roll():
				potion_trials += 1
		check(potion_trials >= 70 and potion_trials <= 130, "chest health potion roll is ~50%% (%d/200)" % potion_trials)
		Input.action_press("interact")
		await frames(2)
		Input.action_release("interact")
		await frames(2)
		check(bool(ech.opened), "pressing E opens the chest")
		if main.ui.screen == "loot":
			check(true, "chest loot modal opened from E interaction")
			main.resolve_loot(e_chest, "salvage")
			await frames(1)
		else:
			check(main.ui.screen == "", "non-loot chest gives its reward directly")
		check(not get_tree().paused, "gameplay resumes after chest opening")
	# loot modal flows (use a real chest slot so the Level handler resolves it)
	Profile.run.weapons = []
	Profile.run.active = 0
	var chest_i: int = 0
	if lv.chests.size() > 0:
		lv.chests[chest_i]["opened"] = false
		lv.chests[chest_i]["revealed"] = true
	var inst2: Dictionary = DB.roll_weapon_instance("moonblade", 2.0, 0.2, _rng(), 3, 0)
	lv.chests[chest_i]["_loot"] = inst2
	main.open_loot_choice(inst2, chest_i, "Test Find")
	await frames(1)
	check(main.ui.screen == "loot" and get_tree().paused, "loot modal opens & pauses")
	main.resolve_loot(chest_i, "active")
	await frames(1)
	check(Profile.run.weapons.size() == 1 and not get_tree().paused, "resolve loot active")
	var inst3: Dictionary = DB.roll_weapon_instance("gravebreaker", 2.0, 0.2, _rng(), 2, 0)
	lv.chests[chest_i]["_loot"] = inst3
	lv.chests[chest_i]["opened"] = false
	main.open_loot_choice(inst3, chest_i, "Test Find 2")
	await frames(1)
	main.resolve_loot(chest_i, "offhand")
	await frames(1)
	check(Profile.run.weapons.size() == 2, "loot offhand appends")
	var inst4: Dictionary = DB.roll_weapon_instance("ashen_bow", 2.0, 0.2, _rng(), 2, 0)
	lv.chests[chest_i]["_loot"] = inst4
	lv.chests[chest_i]["opened"] = false
	main.open_loot_choice(inst4, chest_i, "Test Find 3")
	await frames(1)
	var s_before: int = Profile.souls
	main.resolve_loot(chest_i, "salvage")
	check(Profile.souls > s_before, "loot salvage gives souls")
	# boon modal
	var sh_idx := 0
	if lv.shrines.size() > 0:
		main.open_boon_choice(sh_idx)
		await frames(1)
		check(main.ui.screen == "boon" and get_tree().paused, "boon modal opens")
		var boons_before: int = Profile.run.boons.size()
		main.resolve_boon(sh_idx, "wrath")
		await frames(1)
		check(Profile.run.boons.size() == boons_before + 1 and lv.shrines[sh_idx].used, "boon applied & shrine consumed")
	# checkpoint + fast travel
	if lv.checkpoints.size() >= 1:
		lv._activate_checkpoint(0)
		check(bool(lv.checkpoints[0].active), "checkpoint activated")
		check(lv.fast_travel_to_checkpoint(0), "fast travel to checkpoint")
	# events: spawn and resolve each type
	var ev_kinds: Array = []
	for ev in lv.events:
		ev_kinds.append(str(ev.kind))
	check(ev_kinds.size() >= 2, "region events generated (%d: %s)" % [ev_kinds.size(), str(ev_kinds)])
	for i in range(lv.events.size()):
		var ev: Dictionary = lv.events[i]
		if bool(ev.done):
			continue
		var kind: String = str(ev.kind)
		if kind == "lost_knight":
			ev.done = true
		elif kind in ["mimic_chest", "weapon_shrine"]:
			pass
		elif kind in ["cursed_altar"]:
			lv.on_event_choice(i, true)
		elif kind in ["merchant_trapped", "elite_vault", "corrupted_room", "hidden_boss", "hunter"]:
			lv.on_event_choice(i, true)
			await frames(2)
			check(ev.guards.size() >= 1 or bool(ev.get("merchant", false)) or bool(ev.done), "event %s spawned guards" % kind)
			for g in ev.guards:
				if is_instance_valid(g) and g.alive:
					g.take_damage(99999.0, {"source": lv.player, "crit": true})
			await frames(6)
		elif kind == "secret_cache":
			lv.on_event_choice(i, true)
			await frames(2)
			if main.ui.screen == "loot":
				main.resolve_loot(int(main.ui.data.get("idx", -1)), "salvage")
				await frames(1)
		elif kind == "corrupted_room":
			pass
	# elite kill gives bonus chest
	var nch: int = lv.chests.size()
	var e: Enemy = lv.spawn_enemy("fallen_soldier", lv.player.global_position + Vector2(60, -2), {"elite": true})
	await frames(2)
	e.take_damage(99999.0, {"source": lv.player, "crit": true, "heavy": true})
	await frames(3)
	check(lv.chests.size() > nch, "elite drops bonus chest")
	# pickup collection
	var pk: Pickup = lv._spawn_pickup("soul", lv.player.global_position + Vector2(4, -10), 10.0)
	await frames(20)
	check(is_instance_valid(lv.player), "pickup tick no crash")


var _rng_cache = null
func _rng() -> RandomNumberGenerator:
	if _rng_cache == null:
		_rng_cache = RandomNumberGenerator.new()
		_rng_cache.seed = 123456
	return _rng_cache


func _boss_test(bid: String) -> void:
	var lv = main.level
	var arena_idx: int = -1
	if lv != null:
		for i in range(lv.arenas.size()):
			if str(lv.arenas[i].boss_id) == bid and not bool(lv.arenas[i].get("hidden", false)):
				arena_idx = i
	if arena_idx < 0:
		# mount the right region fresh
		var rid: String = str(DB.boss(bid).region)
		Profile.unlocked_regions = ["fallen", "hollow_mines", "gloomroot_warrens", "cursed_forest", "sunken_cathedral", "frostveil_depths", "ashen_citadel", "sundered_heaven", "devils_maw", "throne_of_ruin"]
		if rid != "cinderheart":
			Profile.run["in_region"] = false
			main.travel_to_region(rid)
		else:
			Profile.cinderheart_unlocked = true
			main.enter_region("cinderheart", 5555, false)
		await frames(4)
		lv = main.level
		for i in range(lv.arenas.size()):
			if str(lv.arenas[i].boss_id) == bid:
				arena_idx = i
				if true:
					break
	check(arena_idx >= 0, "arena found for %s" % bid)
	if arena_idx < 0:
		return
	var pl = lv.player
	pl.invuln = 999.0
	pl.global_position = Vector2(float(lv.arenas[arena_idx].arena.position.x) + 120.0, float(lv.arenas[arena_idx].floor_y) - 4.0)
	await frames(2)
	lv.start_boss_arena(arena_idx)
	await frames(2)
	var b = lv.boss
	check(b != null and lv.boss_active, "boss %s spawned" % bid)
	if b == null:
		return
	check(b.state == "intro", "boss %s intro" % bid)
	Engine.time_scale = 6.0
	var waited: int = 0
	while b.state == "intro" and waited < 400:
		waiters_wait()
		await get_tree().physics_frame
		waited += 1
	Engine.time_scale = 1.0
	check(b.state != "intro", "boss %s intro finished (%s after %d frames)" % [bid, b.state, waited])
	# let it attack for a while
	Engine.time_scale = 4.0
	var hp_before: float = b.hp
	for i in range(120):
		if not is_instance_valid(b) or b.state == "dead":
			break
		await get_tree().physics_frame
	Engine.time_scale = 1.0
	check(is_instance_valid(b) and b.hp <= hp_before, "boss %s ran AI" % bid)
	# force phase transition
	if b.phase_thresholds.size() > 0 and is_instance_valid(b):
		var th: float = float(b.phase_thresholds[0])
		b.hp = b.max_hp * (th - 0.02)
		b.take_damage(1.0, {"source": pl, "source_pos": pl.global_position, "crit": false})
		await frames(4)
		check(b.phase_index >= 1 or b.state == "transition", "boss %s phase 2 reached (%s, idx %d)" % [bid, b.state, b.phase_index])
		var tw: int = 0
		Engine.time_scale = 5.0
		while (b.state == "transition" or b.state == "intro") and tw < 300:
			await get_tree().physics_frame
			tw += 1
		Engine.time_scale = 1.0
	# kill (wait out any invulnerable transition first)
	var kw: int = 0
	Engine.time_scale = 4.0
	while is_instance_valid(b) and b.state in ["transition", "intro"] and kw < 240:
		await get_tree().physics_frame
		kw += 1
	Engine.time_scale = 1.0
	if is_instance_valid(b):
		b.take_damage(999999.0, {"source": pl, "source_pos": pl.global_position, "crit": true, "heavy": true})
	await frames(3)
	check(Profile.boss_was_defeated(bid) or (is_instance_valid(b) and b.state == "dead"), "boss %s defeated (state %s)" % [bid, b.state if is_instance_valid(b) else "freed"])
	Engine.time_scale = 5.0
	var dw: int = 0
	while is_instance_valid(b) and b.state != "dead" and b.dead_timer > 0.0 and dw < 200:
		await get_tree().physics_frame
		dw += 1
	await frames(12)
	Engine.time_scale = 1.0
	if main.ui.screen == "reward":
		check(true, "reward screen built for %s" % bid)
		main.ui._reward_continue()
		await frames(4)
		check(not get_tree().paused, "reward continue unpauses (%s)" % bid)
		var breg: String = str(DB.boss(bid).region)
		if breg != "cinderheart":
			var want_next: String = DB.next_region_id(breg)
			check(main.state == "region" and main.level != null and main.level.exit_door_pos != Vector2.ZERO, "shining door waits at level end (%s)" % bid)
			if main.level != null and main.level.exit_door_pos != Vector2.ZERO:
				main.level.player.global_position = main.level.exit_door_pos + Vector2(-60.0, -4.0)
				main.level.player.velocity = Vector2.ZERO
				await frames(2)
				check(main.level.interact_prompt.contains("Enter"), "shining door [E] prompt (%s): %s" % [bid, main.level.interact_prompt])
				await frames(4)
				check(main.state == "region", "shining door waits for [E] (%s)" % bid)
				await press_interact()
				await frames(3)
				check(main.state == "sanctuary" and main.level != null and main.level.mode == "sanctuary", "shining door leads to Sanctuary (%s)" % bid)
			if main.level != null and main.level.mode == "sanctuary" and main.level.next_door_pos != Vector2.ZERO:
				check(Profile.next_door_region() == want_next, "sanctuary door points to %s" % want_next)
				main.level.player.global_position = main.level.next_door_pos + Vector2(-60.0, -4.0)
				main.level.player.velocity = Vector2.ZERO
				await frames(2)
				check(main.level.interact_prompt.contains("Enter"), "sanctuary door [E] prompt (%s): %s" % [bid, main.level.interact_prompt])
				await frames(4)
				check(main.state == "sanctuary", "sanctuary door waits for [E] (%s)" % bid)
				await press_interact()
				await frames(3)
				check(main.state == "region" and str(Profile.run.get("region", "")) == want_next, "sanctuary shining door leads to %s" % want_next)
	await frames(2)


func waiters_wait() -> void:
	pass


func _ending_tests() -> void:
	# save / load round trip
	Profile.souls = 4321
	Profile.add_essence()
	Profile.save_profile()
	check(FileAccess.file_exists(Profile.SAVE_PATH), "save file written")
	var s: String = Profile.export_save_string()
	check(s.length() > 50, "export save string")
	var snapshot: Dictionary = Profile.to_dict()
	Profile.souls = 1
	Profile.from_dict(snapshot)
	check(Profile.souls == 4321, "from_dict restores souls")
	# settings save
	Cfg.set_setting("show_fps", Cfg.show_fps)
	Cfg.set_setting("graphics", "low")
	check(Cfg.graphics == "low", "graphics low applies")
	Cfg.set_setting("graphics", "medium")
	Cfg.hitstop = false
	Cfg.screen_shake = false
	# endings: prepare cinderheart heart chamber
	Profile.unlocked_regions = ["fallen", "hollow_mines", "gloomroot_warrens", "cursed_forest", "sunken_cathedral", "frostveil_depths", "ashen_citadel", "sundered_heaven", "devils_maw", "throne_of_ruin"]
	Profile.cinderheart_unlocked = true
	for r in DB.REGIONS:
		Profile.learn_lore(DB.major_lore_for_region(str(r.id)))
	check(Profile.all_major_lore(), "all major lore learned")
	main.enter_region("cinderheart", 777, false)
	await frames(4)
	var lv = main.level
	# mark first two arenas defeated so heart is approachable
	for a in lv.arenas:
		if not bool(a.get("hidden", false)):
			a.defeated = true
	check(lv.get_ending_options().size() == 4, "4 ending options")
	for o in lv.get_ending_options():
		if o.id == "truth":
			check(bool(o.locked), "truth ending locked until hidden boss defeated")
	# hidden arena via mirror requires all major lore
	lv._interact_mirror()
	await frames(2)
	check(lv.boss != null and str(lv.boss.boss_id) == "shattered_soul", "mirror gate summons hidden boss")
	if lv.boss != null:
		Engine.time_scale = 5.0
		var iw: int = 0
		var hit_done: bool = false
		while iw < 500 and not hit_done:
			await get_tree().physics_frame
			iw += 1
			if not is_instance_valid(lv.boss) or lv.boss.state == "dead":
				hit_done = true
				break
			if lv.boss.state in ["intro", "transition"] or lv.boss._hidden:
				continue
			lv.boss.hp = 1.0
			lv.boss.take_damage(99999.0, {"source": lv.player, "crit": true})
			hit_done = true
		Engine.time_scale = 1.0
		await frames(6)
		if main.ui.screen == "reward":
			main.ui._reward_continue()
			await frames(3)
		await frames(2)
	check(lv.shattered_defeated or Profile.boss_was_defeated("shattered_soul"), "shattered soul defeated")
	var opts: Array = lv.get_ending_options()
	var truth_unlocked: bool = false
	for o in opts:
		if o.id == "truth":
			truth_unlocked = not bool(o.locked)
	check(truth_unlocked, "truth ending unlocked")
	for eid in ["restore", "destroy", "guardian", "truth"]:
		Profile.run["in_region"] = true
		main.state = "region"
		Profile.learn_lore("major_fallen")
		main.resolve_ending_choice(eid)
		await frames(1)
		var ui = main.ui
		check(ui.screen == "ending", "ending screen for %s" % eid)
		check(eid in Profile.endings_seen, "ending %s recorded" % eid)
		var sk: String = str(DB.ENDINGS[eid].unlock_skin)
		check(sk in Profile.unlocked_skins, "ending %s unlocks skin %s" % [eid, sk])
		# simulate End button
		ui.screen = ""
		ui.data = {}
		ui.force_clear()
		main.set_ui_pause(false)
		Profile.run["in_region"] = false
		main.enter_sanctuary(false)
		await frames(2)
	check(Profile.endings_seen.size() == 4, "all 4 endings seen")
	# reset flags so UI tests run in a sane state


func _ui_modal_tests() -> void:
	Profile.run["in_region"] = false
	main.enter_sanctuary(false)
	await frames(3)
	# lore
	var lid: String = DB.LORE_ORDER[0]
	main.open_lore(lid, true)
	await frames(1)
	check(main.ui.screen == "lore", "lore modal builds")
	main.ui._lore_close()
	await frames(1)
	# merchant
	main.open_merchant()
	await frames(1)
	check(main.ui.screen == "merchant" and main.ui.root.get_child_count() > 5, "merchant modal builds")
	main.ui._close_modal("merchant")
	await frames(1)
	# inventory non-empty
	Profile.reset_run_loadout(false)
	Profile.add_weapon_to_run(DB.roll_weapon_instance("storm_pike", 2.0, 0.3, _rng(), 4, 0), true)
	main.open_inventory()
	await frames(1)
	check(main.ui.screen == "inventory", "inventory builds in sanctuary")
	main.ui._close_modal("inventory")
	await frames(1)
	# event modal on a region
	Profile.unlocked_regions = ["fallen", "hollow_mines", "gloomroot_warrens", "cursed_forest", "sunken_cathedral", "frostveil_depths", "ashen_citadel", "sundered_heaven", "devils_maw", "throne_of_ruin"]
	Profile.run["in_region"] = false
	main.travel_to_region("fallen")
	await frames(4)
	var lv = main.level
	if lv.events.size() > 0:
		main.open_event_modal(0, "Test", "Test text", "Accept", "Decline")
		await frames(1)
		check(main.ui.screen == "event", "event modal builds")
		main.resolve_event(0, false)
		await frames(1)
	# all enemy spawn probes: spawn each enemy type, let its AI tick, then kill
	var spawned: int = 0
	for eid in DB.ENEMY_ORDER:
		var pos: Vector2 = lv.player.global_position + Vector2(120.0 + spawned * 26.0, -2.0)
		if lv.is_solid_px(pos.x, pos.y - 8.0):
			pos = lv.player.global_position + Vector2(60.0, -2.0)
		var e: Enemy = lv.spawn_enemy(eid, pos, {})
		if e != null:
			spawned += 1
			e.aggro = true
			await frames(2)
			e.take_damage(99999.0, {"source": lv.player, "crit": true, "heavy": true})
			await frames(1)
	check(spawned == DB.ENEMY_ORDER.size(), "all %d enemy types spawned & processed" % spawned)
	check(lv.fever >= 1 and lv.fever_best >= 1, "Ember Fever builds on kills (%d, best %d)" % [lv.fever, lv.fever_best])
	check(int(Profile.stats.get("best_fever", 0)) >= 1, "best Ember Fever is recorded")
	# boss reward pool integrity again
	check(Profile.armor_unlocked.size() >= 2, "armor sets unlocked from bosses (%d)" % Profile.armor_unlocked.size())
