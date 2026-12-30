extends Node
## Visual screenshot tour. Run on a real display:
##   DISPLAY=:0 godot --path . -- --tour
## Screenshots are written to /tmp/ashshots/.
var main = null
var outdir: String = "/tmp/ashshots"


func snap(name: String) -> void:
	await RenderingServer.frame_post_draw
	var img: Image = get_viewport().get_texture().get_image()
	img.save_png("%s/%s.png" % [outdir, name])
	print("shot ", name)


func wait(n: int) -> void:
	for i in range(n):
		await get_tree().process_frame


func prep_profile() -> void:
	Profile.new_profile(true)
	Profile.created = true
	Profile.souls = 1840
	Profile.total_souls = 5210
	Profile.essences = 3
	Profile.deaths = 4
	Profile.runs = 9
	Profile.unlocked_regions = ["fallen", "hollow_mines", "gloomroot_warrens", "cursed_forest", "sunken_cathedral", "frostveil_depths", "ashen_citadel", "sundered_heaven", "devils_maw", "throne_of_ruin"]
	Profile.cinderheart_unlocked = true
	Profile.main_bosses_cleared = ["iron_regent", "buried_titan", "gloomroot_matriarch", "hollow_stag", "silent_saint", "rimewrought_colossus", "eternal_warden", "fallen_seraph", "morning_star", "dying_god"]
	for bid in ["iron_regent", "buried_titan", "gloomroot_matriarch", "hollow_stag", "silent_saint", "rimewrought_colossus", "eternal_warden", "fallen_seraph", "morning_star", "dying_god", "flame_devourer"]:
		Profile.bosses_defeated[bid] = 1
	Profile.boss_seen = ["iron_regent", "buried_titan", "gloomroot_matriarch", "hollow_stag", "silent_saint", "rimewrought_colossus", "eternal_warden", "fallen_seraph", "morning_star", "dying_god", "flame_devourer", "forgotten_king"]
	for sid in DB.ARMOR_SETS:
		if not sid.id in Profile.armor_unlocked:
			Profile.armor_unlocked.append(str(sid.id))
	Profile.equipped_armor = {"helm": "royal_helm", "chest": "royal_cuirass", "boots": "fallen_greaves"}
	for sk in DB.SKINS:
		if not sk.id in Profile.unlocked_skins:
			Profile.unlocked_skins.append(str(sk.id))
	for base in ["rustfang", "ashen_bow", "gravebreaker", "iron_verdict", "storm_pike", "moonblade", "void_staff", "ember_wand", "blood_reaper", "twin_ashes", "chainfang", "throwing_blades", "reaper_crossbow", "repeater_crossbow", "wraith_bell"]:
		if DB.WEAPONS.has(base) and not base in Profile.unlocked_weapons:
			Profile.unlocked_weapons.append(base)
	for r in DB.REGIONS:
		Profile.learn_lore(DB.major_lore_for_region(str(r.id)))
	for l in DB.LORE_ORDER:
		if not l in Profile.lore_found and str(DB.LORE[l].kind) == "minor" and Profile.lore_found.size() < 14:
			Profile.learn_lore(l)
	Profile.quest_knight = 3
	Profile.companion_unlocked = true
	Profile.companion_requested = true
	Profile.companion_requested = false
	Profile.weapon_mastery = {"rustfang": 2, "gravebreaker": 1}
	Profile.upgrades["vitality"] = 2
	Profile.upgrades["wings"] = 1
	Profile.upgrades["judgment"] = 1
	Profile.upgrades["ashes"] = 1
	Profile.upgrades["flasks"] = 1
	Profile.upgrades["fever"] = 2
	Profile.endings_seen = ["restore"]
	Profile.reset_run_loadout(false)
	var w1: Dictionary = DB.roll_weapon_instance("moonblade", 3.0, 0.2, _rng(), 4, 0)
	var w2: Dictionary = DB.roll_weapon_instance("void_staff", 3.0, 0.2, _rng(), 3, 0)
	Profile.run.weapons = [w1, w2]
	Profile.run.active = 0
	Profile.run.boons = ["wrath", "stormdash", "guardian_angel"]
	Profile.run.companion = true
	Profile.save_profile()


var _r = null
func _rng() -> RandomNumberGenerator:
	if _r == null:
		_r = RandomNumberGenerator.new()
		_r.seed = 20260317
	return _r


func run(m) -> int:
	main = m
	DirAccess.make_dir_recursive_absolute(outdir)
	get_window().size = Vector2i(1280, 720)
	prep_profile()
	# 1. title
	main.show_title()
	await wait(8)
	await snap("01_title")
	# settings
	main.ui.open_settings("title")
	await wait(4)
	await snap("02_settings")
	main.ui.set_screen("credits")
	await wait(3)
	await snap("03_credits")
	main.ui.set_screen("intro")
	await wait(4)
	await snap("04_intro")
	# 2. sanctuary
	main.enter_sanctuary(true)
	await wait(20)
	await snap("05_sanctuary")
	# move toward NPCs to frame them: walk left
	var pl = main.level.player
	Input.action_press("move_left")
	await wait(45)
	Input.action_release("move_left")
	await wait(8)
	await snap("06_sanctuary_walk")
	main.ui.open_inventory()
	await wait(5)
	await snap("07_inventory")
	main.ui.clear()
	main.ui.open_map(main.level.get_map_data())
	await wait(5)
	await snap("08_map_world")
	main.ui.clear()
	main.ui.open_quests()
	await wait(5)
	await snap("09_quests")
	main.ui.clear()
	main.ui.open_npc("orla", false, "forge")
	await wait(5)
	await snap("10_orla_forge")
	main.ui.open_npc("orla", false, "temper")
	await wait(4)
	await snap("11_orla_temper")
	main.ui.open_npc("archivist", false, "bestiary")
	await wait(4)
	await snap("12_archivist_bestiary")
	main.ui.open_npc("vesper", false, "shop")
	await wait(4)
	await snap("13_vesper_shop")
	main.ui.open_npc("morgrave", false, "upgrades")
	await wait(4)
	await snap("14_morgrave_upgrades")
	main.ui.open_npc("carrow", false, "talk")
	await wait(4)
	await snap("15_carrow")
	main.ui.open_npc("flame_child", false, "talk")
	await wait(4)
	await snap("16_flame_child")
	main.ui.force_clear()
	main.set_ui_pause(false)
	# region select
	main.open_region_select()
	await wait(4)
	await snap("17_region_select")
	main.ui.clear()
	# 3. fallen kingdom
	main.travel_to_region("fallen")
	await wait(25)
	# walk right and attack near first enemies
	Input.action_press("move_right")
	await wait(70)
	Input.action_release("move_right")
	await wait(6)
	Input.action_press("attack")
	await wait(3)
	await snap("18_fallen_combat")
	Input.action_release("attack")
	await wait(14)
	Input.action_press("heavy")
	await wait(14)
	await snap("19_fallen_heavy")
	Input.action_release("heavy")
	await wait(20)
	Input.action_press("special")
	await wait(8)
	await snap("20_fallen_special")
	Input.action_release("special")
	await wait(20)
	# the ground dash is a tucked roll
	pl = main.level.player
	pl.invuln = 999.0
	Input.action_press("move_right")
	await wait(6)
	Input.action_press("dash")
	await wait(4)
	await snap("20b_fallen_roll")
	Input.action_release("dash")
	Input.action_release("move_right")
	await wait(22)
	# map region
	main.open_map()
	await wait(5)
	await snap("21_map_region")
	main.ui.clear()
	# chest: open first chest directly near player? open via _open_chest → loot modal
	var lv = main.level
	if lv.chests.size() > 0:
		lv.chests[0].opened = false
		lv.chests[0].revealed = true
		var inst: Dictionary = DB.roll_weapon_instance("iron_verdict", 4.0, 0.2, _rng(), 4, 0)
		lv.chests[0]["_loot"] = inst
		main.open_loot_choice(inst, 0, "Chest Find")
		await wait(6)
		await snap("22_loot_modal")
		main.resolve_loot(0, "salvage")
		await wait(3)
	# boon modal
	main.open_boon_choice(0)
	await wait(5)
	await snap("23_boon_modal")
	main.resolve_boon(0, "")
	await wait(3)
	pl = lv.player
	pl.invuln = 999.0
	# the glowing shining door at the end of the level (right of the antechamber, before the arena)
	if lv.exit_door_pos != Vector2.ZERO:
		pl.facing = 1
		pl.global_position = Vector2(lv.exit_door_pos.x - 72.0, lv.exit_door_pos.y - 4.0)
		pl.velocity = Vector2.ZERO
		lv.camera.position = pl.global_position + Vector2(62, -74)
		lv.camera.reset_smoothing()
		await wait(20)
		await snap("28_shining_door_arena")
	# boss arena
	pl.global_position = Vector2(float(lv.arenas[0].arena.position.x) + 130.0, float(lv.arenas[0].floor_y) - 6.0)
	pl.velocity = Vector2.ZERO
	lv.camera.position = pl.global_position + Vector2(0, -74)
	lv.camera.reset_smoothing()
	await wait(6)
	lv.start_boss_arena(0)
	await wait(32)
	await snap("24_boss_intro")
	await wait(105)
	await snap("25_boss_fight")
	await wait(60)
	await snap("26_boss_fight2")
	var b = lv.boss
	if b != null and is_instance_valid(b):
		b.state = "idle"
		b.hp = 1.0
		b.take_damage(9999.0, {"source": pl, "source_pos": pl.global_position, "crit": true})
		await wait(18)
		if main.ui.screen == "reward":
			await snap("27_boss_reward")
			main.ui._reward_continue()
			await wait(12)
			# press [E] at the shining door (right of the antechamber) to return to the Sanctuary
			if lv.exit_door_pos != Vector2.ZERO:
				pl.global_position = Vector2(lv.exit_door_pos.x - 60.0, lv.exit_door_pos.y - 4.0)
				pl.velocity = Vector2.ZERO
				await wait(4)
				Input.action_press("interact")
				await wait(3)
				Input.action_release("interact")
				await wait(14)
			var slv = main.level
			if slv != null and slv.mode == "sanctuary" and slv.next_door_pos != Vector2.ZERO:
				# the matching door on the right of the Sanctuary leads to the next region
				slv.player.invuln = 999.0
				slv.player.facing = 1
				slv.player.global_position = Vector2(slv.next_door_pos.x - 72.0, slv.next_door_pos.y - 4.0)
				slv.player.velocity = Vector2.ZERO
				slv.camera.position = slv.player.global_position + Vector2(62, -74)
				slv.camera.reset_smoothing()
				# let the arrival toast fade so the door screenshot is clean
				await get_tree().create_timer(5.6).timeout
				await wait(14)
				await snap("28b_sanctuary_shining_door")
				# [E] enters the Sanctuary door and travels to the next region
				Input.action_press("interact")
				await wait(3)
				Input.action_release("interact")
				await wait(16)
		else:
			print("WARN: reward screen not open after boss kill (state ", b.state if is_instance_valid(b) else "freed", " paused ", get_tree().paused, ")")
	# 4. hollow mines
	if str(main.state) != "region" or str(Profile.run.get("region", "")) != "hollow_mines":
		main.travel_to_region("hollow_mines")
	await wait(75)
	Input.action_press("move_right")
	await wait(55)
	Input.action_release("move_right")
	await wait(4)
	await snap("29_hollow_mines")
	# 4b. gloomroot warrens
	main.travel_to_region("gloomroot_warrens")
	await wait(75)
	Input.action_press("move_right")
	await wait(55)
	Input.action_release("move_right")
	await wait(4)
	await snap("29b_gloomroot_warrens")
	# 5. cursed forest
	main.travel_to_region("cursed_forest")
	await wait(75)
	Input.action_press("move_right")
	await wait(50)
	Input.action_release("move_right")
	await wait(4)
	await snap("30_cursed_forest")
	# 6. sunken cathedral
	main.travel_to_region("sunken_cathedral")
	await wait(75)
	await snap("31_sunken_cathedral")
	# 6b. frostveil depths
	main.travel_to_region("frostveil_depths")
	await wait(75)
	Input.action_press("move_right")
	await wait(50)
	Input.action_release("move_right")
	await wait(4)
	await snap("31b_frostveil_depths")
	# 7. ashen citadel
	main.travel_to_region("ashen_citadel")
	await wait(75)
	Input.action_press("move_right")
	await wait(55)
	Input.action_release("move_right")
	await wait(4)
	await snap("32_ashen_citadel")
	# 7b. holy war arc: sundered heaven, devil's maw, throne of ruin
	main.travel_to_region("sundered_heaven")
	await wait(75)
	Input.action_press("move_right")
	await wait(50)
	Input.action_release("move_right")
	await wait(4)
	await snap("32b_sundered_heaven")
	main.travel_to_region("devils_maw")
	await wait(75)
	Input.action_press("move_right")
	await wait(50)
	Input.action_release("move_right")
	await wait(4)
	await snap("32c_devils_maw")
	main.travel_to_region("throne_of_ruin")
	await wait(75)
	Input.action_press("move_right")
	await wait(50)
	Input.action_release("move_right")
	await wait(4)
	await snap("32d_throne_of_ruin")
	# 8. cinderheart
	main.travel_to_region("cinderheart")
	await wait(75)
	Input.action_press("move_right")
	await wait(45)
	Input.action_release("move_right")
	await wait(4)
	await snap("33_cinderheart")
	# capture heart chamber later section by teleporting player
	lv = main.level
	if lv != null and lv.arenas.size() >= 2:
		for a in lv.arenas:
			a.defeated = true
		lv.boss_active = false
		var hx: float = float(lv.heart_pos.x) - 170.0 if lv.heart_pos != Vector2.ZERO else float(lv.arenas[0].trigger_x)
		# snap player to the floor near the altar
		lv.player.global_position = Vector2(hx, float(lv.height - 3) * 32.0 - 4.0)
		lv.player.velocity = Vector2.ZERO
		lv.player.invuln = 999.0
		lv.camera.position = lv.player.global_position + Vector2(0, -74)
		lv.camera.reset_smoothing()
		await wait(10)
		await snap("34_heart_chamber")
		# ending choice screen
		main.open_ending_choice()
		await wait(6)
		await snap("35_ending_choice")
		main.ui.force_clear()
		main.set_ui_pause(false)
	# death screen
	main.enter_region("fallen", 2024, false)
	await wait(8)
	main.ui.open_death({"region": "The Fallen Kingdom", "kills": 37, "souls": 412, "chests": 4, "bosses": 0, "damage_taken": 186.0, "time": 512.0, "best_fever": 14})
	await wait(5)
	await snap("36_death")
	main.ui.force_clear()
	main.set_ui_pause(false)
	# ending screen: truth
	Profile.endings_seen = ["restore", "destroy", "guardian", "truth"]
	main.ui.open_ending_screen("truth", {"new_skin": true, "first": true})
	await wait(5)
	await snap("37_ending_truth")
	main.ui.force_clear()
	main.set_ui_pause(false)
	# pause
	main.enter_sanctuary(false)
	await wait(10)
	main.open_pause()
	await wait(4)
	await snap("38_pause")
	main.ui.clear()
	print("TOUR DONE ", outdir)
	return 0
