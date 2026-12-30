extends Node
## ASHENBOUND root controller: state machine (title → sanctuary → region → reward/death/ending),
## level mounting, UI wiring, save triggers and CLI test hooks.

var ui: GameUI = null
var level: Level = null
var state: String = "boot"        # boot | title | sanctuary | region | ending
var _ui_pause: bool = false
var _autosave_t: float = 0.0
var _toast_queue: Array = []
var _input_lock: float = 0.0
var _test_mode: bool = false


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	Cfg.apply_window()
	Sfx.apply_volumes()
	ui = GameUI.new()
	ui.main = self
	ui.process_mode = Node.PROCESS_MODE_ALWAYS
	add_child(ui)
	Profile.profile_changed.connect(on_profile_signal)
	var args: PackedStringArray = OS.get_cmdline_user_args()
	if "--smoke" in args:
		_test_mode = true
		call_deferred("_run_test", "smoke")
	elif "--tour" in args:
		_test_mode = true
		call_deferred("_run_test", "tour")
	else:
		show_title()


func _run_test(which: String) -> void:
	var path: String = "res://scripts/tests/%s.gd" % which
	if not ResourceLoader.exists(path):
		push_error("Missing test script: " + path)
		get_tree().quit(2)
		return
	var sc = load(path).new()
	sc.main = self
	add_child(sc)
	var code: int = 0
	if sc.has_method("run"):
		code = await sc.run(self)
	get_tree().quit(code)


# ===========================================================================
# STATE FLOW
# ===========================================================================
func show_title() -> void:
	_free_level()
	state = "title"
	get_tree().paused = false
	_ui_pause = false
	Engine.time_scale = 1.0
	Profile.save_profile()
	ui.open_title()
	Sfx.play_music("menu", 0.8)


func on_title_continue() -> void:
	if not Profile.created:
		on_new_profile_confirmed()
		return
	Sfx.play_ui("confirm")
	if bool(Profile.run.get("in_region", false)):
		var rid: String = str(Profile.run.get("region", "fallen"))
		if rid == "cinderheart" or rid in DB.REGION_BY_ID:
			enter_region(rid, int(Profile.run.get("seed", 0)), true)
			return
	enter_sanctuary(false)


func on_new_profile_confirmed() -> void:
	Profile.new_profile(true)
	Profile.save_profile()
	state = "intro"
	get_tree().paused = false
	_ui_pause = false
	Engine.time_scale = 1.0
	Sfx.play_music("sanctuary", 0.8)
	ui.set_screen("intro")


func on_intro_done() -> void:
	Profile.first_start_seen = true
	Profile.save_profile()
	enter_sanctuary(true)
	show_toast("Speak with the six survivors, then step through the waygate on the left to begin your first journey.", 4.5)


func _free_level() -> void:
	if level != null and is_instance_valid(level):
		level.queue_free()
	level = null
	Engine.time_scale = 1.0


func _mount_level(gen: Dictionary) -> void:
	_free_level()
	if ui.hud != null:
		ui.hud.reset_transients()
	var l := Level.new()
	l.main = self
	l.configure(gen, self)
	add_child(l)
	level = l
	if ui.hud != null:
		ui.hud.level = l
	ui.force_clear_no_signal()
	get_tree().paused = false
	_ui_pause = false
	Engine.time_scale = 1.0


func enter_sanctuary(clear_rumor: bool = true) -> void:
	state = "sanctuary"
	Profile.run["in_region"] = false
	if clear_rumor:
		Profile.archivist_rumor = false
	Profile.save_profile()
	var gen: Dictionary = LevelGen.generate("sanctuary", 0, "sanctuary")
	_mount_level(gen)
	state = "sanctuary"
	Sfx.play_voice("flame_child")


func enter_region(region_id: String, seed_val: int, resume: bool = false) -> void:
	var mode: String = "cinderheart" if region_id == "cinderheart" else "region"
	var gen: Dictionary = LevelGen.generate(region_id, seed_val, mode)
	_mount_level(gen)
	state = "region"
	if level == null:
		enter_sanctuary(false)
		return
	if not resume:
		Profile.run["region"] = region_id
		Profile.run["in_region"] = true
		Profile.run["seed"] = seed_val
	# entering a region consumes the pending shining door destination
	Profile.run["next_region"] = ""
	Profile.save_profile()
	level.spawn_quest_items()
	if resume:
		show_toast("The flame carries you back into %s." % str(level.region.get("name", "Elarion")))
	if region_id == "cinderheart":
		show_toast("The Cinderheart. Two guardians bar the Eternal Flame. The Mirror Gate waits in the heart chamber.", 4.0)
	elif not resume and region_id == "sundered_heaven":
		show_toast("The Sundered Heaven. Here God's host broke against the Devil's legions in the first holy war. The Fallen Seraph still keeps a silent God's last command.", 4.8)
	elif not resume and region_id == "devils_maw":
		show_toast("The Devil's Maw. Where God cast the Morning Star down. The chains of the Eternal Flame are cracking — and his legions still guard the pit.", 4.8)
	elif not resume and region_id == "throne_of_ruin":
		show_toast("The Throne of Ruin. The last battlefield of the holy war. The Dying God waits on His broken throne, holding the final light of Heaven.", 4.8)
	elif not resume and Profile.runs <= 1:
		show_toast("Find the glowing shining door at the end of the level — press [E] at it to return to the Sanctuary. The guardian arena lies beyond it.", 4.2)


func travel_to_region(region_id: String) -> void:
	if region_id == "cinderheart":
		if not Profile.cinderheart_unlocked:
			ui.show_toast("The Cinderheart is sealed until the Eternal Warden falls.")
			return
	elif not region_id in Profile.unlocked_regions:
		return
	Sfx.play_ui("confirm")
	# leaving a region via the waygate should not happen mid-run; but if so, keep loadout
	if not bool(Profile.run.get("in_region", false)):
		if Profile.run.get("weapons", []).is_empty():
			Profile.reset_run_loadout(false)
		Profile.start_run(region_id)
	else:
		Profile.run["region"] = region_id
		Profile.run["seed"] = int(Time.get_unix_time_from_system()) * 7919 + Profile.runs * 104729 + randi() % 99991
		Profile.save_profile()
	Sfx.play("gate", -3.0)
	enter_region(region_id, int(Profile.run.get("seed", 0)), false)


func open_region_select() -> void:
	if state != "sanctuary":
		return
	var infos: Array = []
	for r in DB.REGIONS:
		var unlocked: bool = r.id in Profile.unlocked_regions
		var cleared: bool = Profile.boss_was_defeated(str(r.boss))
		var lock_text: String = ""
		if not unlocked:
			var prev: Dictionary = {}
			for pr in DB.REGIONS:
				if str(pr.boss) == str(r.unlock_after):
					prev = pr
			if prev.is_empty():
				lock_text = "Sealed."
			else:
				lock_text = "Defeat %s in %s — or take its shining door." % [str(DB.boss(str(prev.boss)).name), str(prev.name)]
		infos.append({"id": r.id, "name": r.name, "subtitle": r.subtitle, "desc": r.desc, "depth": r.depth, "boss_name": str(DB.boss(str(r.boss)).name), "locked": not unlocked, "cleared": cleared, "lock_text": lock_text})
	# Cinderheart card
	var c_lock: bool = not Profile.cinderheart_unlocked
	infos.append({"id": "cinderheart", "name": "The Cinderheart", "subtitle": "The Heart of the Flame", "desc": "Beyond the Dying God's broken throne lies the chamber of the Eternal Flame itself. Two ancient guardians keep it — and the Mirror Gate hides a third. Only here can the final choice be made.", "depth": 11.0, "boss_name": "Flame Devourer & Forgotten King", "locked": c_lock, "cleared": Profile.boss_was_defeated("forgotten_king") and Profile.boss_was_defeated("flame_devourer"), "lock_text": "Defeat the Dying God in the Throne of Ruin — or take the shining door at the end of the Throne of Ruin — to open the way."})
	Sfx.play_ui("open")
	ui.open_region_select(infos)


func close_region_select() -> void:
	ui.clear()


func abandon_run() -> void:
	if state != "region":
		return
	ui.force_clear()
	Profile.leave_region(true)
	Profile.save_profile()
	enter_sanctuary(false)
	show_toast("You leave the ruin behind and return to the Sanctuary.")


func return_to_title() -> void:
	Profile.save_profile()
	ui.force_clear()
	show_title()


func quit_game() -> void:
	Profile.save_profile()
	get_tree().quit()


# ===========================================================================
# UI PAUSE / INPUT
# ===========================================================================
func set_ui_pause(p: bool) -> void:
	if state in ["sanctuary", "region"]:
		_ui_pause = p
		get_tree().paused = p
		if p:
			Engine.time_scale = 1.0


func _process(delta: float) -> void:
	if _test_mode:
		return
	_input_lock = maxf(_input_lock - delta, 0.0)
	if get_tree().paused:
		return
	if state in ["sanctuary", "region"]:
		_autosave_t += delta
		if _autosave_t >= 20.0:
			_autosave_t = 0.0
			Profile.stats.playtime = float(Profile.stats.get("playtime", 0.0)) + 20.0
			Profile.save_profile()


func _input(event: InputEvent) -> void:
	if _test_mode:
		return
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_F11:
		Cfg.set_setting("fullscreen", not Cfg.fullscreen)
		return
	if not (state in ["sanctuary", "region"]):
		return
	var s: String = ui.screen
	if event.is_action_pressed("pause"):
		if s == "":
			open_pause()
		elif s == "pause":
			ui._close_modal("pause")
		elif s == "inventory":
			ui._close_modal("inventory")
		elif s == "map":
			ui._close_modal("map")
		elif s == "quests":
			ui._close_modal("quests")
		elif s == "npc":
			ui._close_modal("npc")
		elif s == "merchant":
			ui._close_modal("merchant")
		elif s == "lore":
			ui._lore_close()
		elif s == "ending_choice":
			ui._close_modal("ending_choice")
		elif s == "boon":
			ui._boon_pick(int(ui.data.get("shrine_idx", 0)), "")
		elif s == "loot":
			ui._loot_pick(int(ui.data.get("idx", -1)), "salvage")
		elif s == "event":
			ui._event_pick(int(ui.data.get("idx", 0)), false)
		elif s == "settings":
			ui._settings_back()
		get_viewport().set_input_as_handled()
		return
	if s == "":
		if event.is_action_pressed("inventory"):
			open_inventory()
			get_viewport().set_input_as_handled()
		elif event.is_action_pressed("map"):
			open_map()
			get_viewport().set_input_as_handled()
		elif event.is_action_pressed("quests"):
			open_quests()
			get_viewport().set_input_as_handled()
	elif s == "inventory" and event.is_action_pressed("inventory"):
		ui._close_modal("inventory")
	elif s == "map" and event.is_action_pressed("map"):
		ui._close_modal("map")
	elif s == "quests" and event.is_action_pressed("quests"):
		ui._close_modal("quests")


func open_pause() -> void:
	if not (state in ["sanctuary", "region"]) or ui.screen != "":
		return
	ui.open_pause()


func open_inventory() -> void:
	if not (state in ["sanctuary", "region"]):
		return
	if not (ui.screen in ["", "pause"]):
		return
	Sfx.play_ui("open")
	ui.open_inventory()


func open_map() -> void:
	if not (state in ["sanctuary", "region"]) or level == null:
		return
	if not (ui.screen in ["", "pause"]):
		return
	Sfx.play_ui("open")
	ui.open_map(level.get_map_data())


func open_quests() -> void:
	if not (state in ["sanctuary", "region"]):
		return
	if not (ui.screen in ["", "pause"]):
		return
	Sfx.play_ui("open")
	ui.open_quests()


func on_modal_closed(_which: String) -> void:
	pass


func fast_travel(cp_idx: int) -> bool:
	if level == null:
		return false
	return level.fast_travel_to_checkpoint(cp_idx)


# ===========================================================================
# IN-LEVEL UI CALLBACKS
# ===========================================================================
func show_toast(text: String, dur: float = 2.8) -> void:
	if ui != null:
		ui.show_toast(text, dur)


func open_lore(lore_id: String, is_new: bool, back: Dictionary = {}) -> void:
	if ui == null:
		return
	ui.open_lore(lore_id, is_new, back)


func on_lore_closed() -> void:
	Profile.save_profile()


func npc_talk(id: String, in_field: bool = false) -> void:
	Sfx.play_ui("open")
	if Sfx.has_method("play_voice"):
		Sfx.play_voice(id)
	ui.open_npc(id, in_field)


func on_npc_closed() -> void:
	Profile.save_profile()
	if level != null and level.has_method("queue_redraw"):
		level.queue_redraw()


func open_boon_choice(shrine_idx: int) -> void:
	ui.open_boon(shrine_idx)


func resolve_boon(shrine_idx: int, boon_id: String) -> void:
	ui.force_clear()
	set_ui_pause(false)
	if level == null:
		return
	if boon_id == "":
		if level.player != null:
			level.player.heal(level.player.max_hp * 0.15)
			ui.show_toast("You step back from the shrine and tend your wounds (+15% health).")
			Sfx.play("heal", -4.0)
		return
	level.apply_shrine_boon(shrine_idx, boon_id)
	if level.player != null:
		level.player.refresh_stats()


func open_loot_choice(inst: Dictionary, idx: int, title: String, note: String = "") -> void:
	ui.open_loot(inst, idx, title, note)
	Sfx.play("loot_rare", -3.0)


func resolve_loot(idx: int, action: String) -> void:
	ui.force_clear()
	set_ui_pause(false)
	if level == null:
		return
	level.open_loot_choice_response(idx, action)
	if level.player != null:
		level.player.refresh_stats()


func open_merchant() -> void:
	if Profile.shop_stock.is_empty():
		Profile.refresh_shop()
	Sfx.play_ui("open")
	ui.set_screen("merchant")


func on_merchant_closed() -> void:
	Profile.save_profile()


func open_event_modal(idx: int, title: String, text: String, accept_text: String, decline_text: String = "") -> void:
	if level != null and idx >= 0 and idx < level.events.size():
		if str(level.events[idx].get("kind", "")) == "corrupted_room":
			level.events[idx]["asked"] = true
	ui.open_event(idx, title, text, accept_text, decline_text)
	Sfx.play_ui("open")


func resolve_event(idx: int, accepted: bool) -> void:
	ui.force_clear()
	set_ui_pause(false)
	if level == null:
		return
	level.on_event_choice(idx, accepted)


func open_ending_choice() -> void:
	if level == null:
		return
	ui.open_ending_choice(level.get_ending_options())


func on_ending_choice_closed() -> void:
	if level != null and level.player != null:
		level.player.refresh_stats()


func resolve_ending_choice(ending_id: String) -> void:
	ui.force_clear()
	set_ui_pause(false)
	if not DB.ENDINGS.has(ending_id):
		return
	var e: Dictionary = DB.ENDINGS[ending_id]
	var first: bool = not ending_id in Profile.endings_seen
	if first:
		Profile.endings_seen.append(ending_id)
	var new_skin: bool = false
	var sk: String = str(e.get("unlock_skin", ""))
	if sk != "":
		if Profile.unlock_skin(sk):
			new_skin = true
	Profile.save_profile()
	Sfx.play_music("victory", 0.8)
	ui.open_ending_screen(ending_id, {"new_skin": new_skin, "first": first})
	state = "ending"


func on_ending_done() -> void:
	ui.force_clear()
	ui.force_clear_no_signal()
	Profile.leave_region(true)
	Profile.save_profile()
	enter_sanctuary(true)
	show_toast("The kingdom remembers what you chose. The waygate still stands; walk again if you wish.", 4.5)


func on_boss_defeated(_lvl, _boss, reward: Dictionary) -> void:
	Profile.save_profile()
	ui.open_reward_screen(reward)
	Sfx.play("reward", -1.0)


func on_reward_continue(boss_id: String) -> void:
	ui.force_clear()
	set_ui_pause(false)
	if state == "region" and level != null and level.mode == "region":
		# stay in the arena: the glowing shining door at the end of the level (right of the
		# antechamber) leads back to the Sanctuary, and its twin there leads on to the next region
		level.on_boss_reward_continue(boss_id)
		state = "region"
		Profile.save_profile()
		return
	if level != null and level.mode == "cinderheart":
		level.on_boss_reward_continue(boss_id)
		if boss_id == "shattered_soul":
			show_toast("The Shattered Soul is silent. Approach the Eternal Flame in the heart chamber when you are ready to choose.", 4.5)
		else:
			show_toast("The way to the heart chamber lies beyond. The Eternal Flame waits.", 4.0)
		state = "region"
		Profile.save_profile()


func finish_run_to_sanctuary(reason: String = "victory") -> void:
	ui.force_clear()
	Profile.leave_region(true)
	Profile.save_profile()
	var rname: String = str(DB.region(str(Profile.run.get("region", "fallen"))).get("name", "Elarion"))
	enter_sanctuary(false)
	if reason == "victory":
		show_toast("Guardian slain in %s. You return to the Sanctuary in triumph." % rname, 4.0)


func on_exit_door_entered(next_id: String) -> void:
	# pressed [E] at the shining door at the end of a region (right of the antechamber)
	if state != "region" or level == null:
		return
	ui.force_clear()
	set_ui_pause(false)
	if next_id == "":
		return
	Profile.run["next_region"] = next_id
	Profile.unlock_region(next_id)
	Profile.leave_region(true)
	Profile.save_profile()
	enter_sanctuary(false)
	var nname: String = str(DB.region_theme(str(Profile.run.get("next_region", ""))).get("name", "the next region"))
	show_toast("The shining door carries you to the Sanctuary. Upgrade your weapons at Orla's forge, then take the shining door on the right to %s." % nname, 5.0)


func on_next_door_entered(next_id: String) -> void:
	# stepped through the shining door on the right of the Sanctuary
	if state != "sanctuary" or next_id == "":
		return
	if next_id == "cinderheart":
		if not Profile.cinderheart_unlocked:
			return
	elif not next_id in Profile.unlocked_regions:
		return
	ui.force_clear()
	set_ui_pause(false)
	travel_to_region(next_id)


func on_player_died(lvl) -> void:
	var summary: Dictionary = lvl.get_run_summary() if lvl != null else {}
	Profile.on_death()
	Profile.save_profile()
	Sfx.play("death", -1.0)
	state = "dead"
	ui.open_death(summary)


func on_death_ack() -> void:
	ui.force_clear()
	ui.force_clear_no_signal()
	Profile.save_profile()
	enter_sanctuary(false)
	show_toast("The Sanctuary's fire pulls you back. The kingdom has shifted — walk it again.", 3.8)


# ===========================================================================
# PROFILE / EQUIPMENT CALLBACKS
# ===========================================================================
func _refresh_player_soft() -> void:
	if level != null and is_instance_valid(level) and level.player != null and is_instance_valid(level.player):
		level.player.refresh_stats()


func on_profile_signal() -> void:
	if _test_mode:
		return


func on_profile_changed_ui() -> void:
	_refresh_player_soft()


func on_weapon_changed() -> void:
	_refresh_player_soft()
	if level != null and level.player != null:
		level.player.combo_idx = 0
		level.player.attack_kind = ""
		level.player.combo_window = 0.0


func on_armor_changed() -> void:
	_refresh_player_soft()


func on_upgrade_bought(up_id: String) -> void:
	if level != null and level.player != null:
		if up_id == "vitality":
			var before: float = level.player.max_hp
			level.player.refresh_stats()
			level.player.hp = minf(level.player.hp + (level.player.max_hp - before), level.player.max_hp)
			level.player.emit_signal("hp_changed", level.player.hp, level.player.max_hp)
		elif up_id == "flasks":
			Profile.run["flasks_left"] = Profile.max_flasks()
			level.player.refresh_stats()
		elif up_id == "wings":
			level.player.refresh_stats()
			level.player.air_jumps_left = maxi(level.player.air_jumps_left, 1)
		else:
			level.player.refresh_stats()
		if up_id == "judgment":
			show_toast("Ashen Judgment unlocked. Build ultimate meter and press T.")
		elif up_id == "wings":
			show_toast("Ashen Wings unlocked. Press Space again in mid-air to double jump.")
		elif up_id == "emberstep":
			show_toast("Ember Step improved.")
	Profile.save_profile()


func on_shop_purchased(res: Dictionary) -> void:
	_refresh_player_soft()
	if level != null and level.player != null:
		level.player.emit_signal("hp_changed", level.player.hp, level.player.max_hp)
	show_toast(str(res.get("msg", "Purchase complete.")))


func on_companion_changed() -> void:
	if Profile.quest_knight >= 3:
		Profile.companion_unlocked = true
	Profile.companion_requested = bool(Profile.run.get("companion", false))
	Profile.save_profile()
	if level == null or not is_instance_valid(level) or level.player == null:
		return
	var want: bool = bool(Profile.run.get("companion", false)) and level.mode != "sanctuary"
	if want and level.companion == null:
		var c := Companion.new()
		c.setup(level)
		level.add_child(c)
		c.global_position = level.player.global_position + Vector2(-46.0, 0.0)
		level.companion = c
		show_toast("Ser Carrow joins you.")
	elif not want and level.companion != null:
		level.companion.queue_free()
		level.companion = null
		show_toast("Ser Carrow steps back.")
