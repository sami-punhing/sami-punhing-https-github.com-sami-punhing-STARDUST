extends CharacterBody2D
class_name Enemy
## One data-driven enemy controller covering 39 enemy types through 13 behaviour roles.
## All attacks are telegraphed through FxLayer; shield users guard their front.

const GRAVITY := 1550.0
const MAX_FALL := 820.0

var level = null
var main = null
var data: Dictionary = {}
var enemy_id: String = "fallen_soldier"
var sprite_index: int = 0
var is_boss: bool = false
var alive: bool = true
var hp: float = 30.0
var max_hp: float = 30.0
var damage: float = 10.0
var speed: float = 90.0
var scale_f: float = 1.0
var hurt_radius: float = 14.0
var hurt_height: float = 42.0
var facing: int = -1
var elite: bool = false
var summoned: bool = false
var summoner_owner = null
var spawn_uid: int = -1
var aggro: bool = false
var hidden_mimic: bool = false
var reveal_timer: float = 0.0

var state: String = "idle"
var state_timer: float = 0.0
var attack_cd: float = 0.0
var attack_cd_max: float = 1.5
var patrol_dir: int = 1
var patrol_timer: float = 0.0
var home_pos: Vector2 = Vector2.ZERO
var windup_type: String = ""
var windup_data: Dictionary = {}
var guard_base: float = 0.0
var guard_break_timer: float = 0.0
var fuse_timer: float = 0.0
var lunge_dir: Vector2 = Vector2.RIGHT
var lunge_speed: float = 0.0
var lunge_hit: bool = false
var windup_duration: float = 0.5
var stun_timer: float = 0.0
var stagger_meter: float = 0.0
var hit_flash: float = 0.0
var dead_timer: float = 0.0
var statuses: Dictionary = {}
var armor_break_timer: float = 0.0
var bleed_timer: float = 0.0
var dot_tick: float = 0.0
var chill_factor: float = 1.0
var _anim: float = 0.0
var _sheet: Texture2D = null
var _shape: CollisionShape2D = null
var _voice_pitch: float = 1.0
var _spawn_timer: float = 0.0
var _aura_tick: float = 0.0
var _summon_cd: float = 0.0
var _has_floor: bool = false
var _was_on_floor: bool = true
var _hp_bar_delay: float = 0.0


func setup(id: String, lvl, pos: Vector2, opts: Dictionary = {}) -> void:
	enemy_id = id
	level = lvl
	data = DB.enemy(id)
	sprite_index = int(data.index)
	elite = bool(opts.get("elite", false))
	summoned = bool(opts.get("summoned", false))
	hidden_mimic = bool(opts.get("hidden", false)) and id == "mimic_chest"
	summoner_owner = opts.get("summoner", null)
	spawn_uid = int(opts.get("uid", -1))
	global_position = pos
	home_pos = pos
	_voice_pitch = 0.85 + 0.04 * float(sprite_index % 10) + (0.12 if elite else 0.0)
	scale_f = float(data.get("scale", 1.0)) * (1.18 if elite else 1.0)
	if data.get("fly", false):
		scale_f *= 0.88
		hurt_radius = 15.0 * scale_f if data.role in ["heavy"] else 13.0 * scale_f
	else:
		hurt_radius = (17.0 if data.role in ["heavy", "shield", "golem"] else 14.0) * scale_f
	hurt_height = 42.0 * scale_f
	if data.role in ["heavy"]:
		hurt_height = 46.0 * scale_f
	max_hp = float(data.hp) * (2.15 if elite else 1.0) * (0.85 if summoned else 1.0)
	hp = max_hp
	damage = float(data.dmg) * (1.3 if elite else 1.0) * (0.8 if summoned else 1.0)
	speed = float(data.speed)
	attack_cd_max = float(data.atk_cd) * (0.85 if elite else 1.0)
	attack_cd = randf_range(0.2, 0.9) * attack_cd_max
	guard_base = float(data.get("guard", 0.0))
	patrol_dir = 1 if randf() < 0.5 else -1
	patrol_timer = randf_range(1.0, 2.4)
	fuse_timer = 2.6
	state = "spawn"
	state_timer = 0.35
	_anim = randf() * 2.0
	z_index = 16


func _ready() -> void:
	add_to_group("enemies")
	_sheet = load("res://assets/sprites/enemies.png")
	collision_layer = 4
	collision_mask = 1
	floor_max_angle = deg_to_rad(48.0)
	floor_snap_length = 5.0
	_was_on_floor = true
	_shape = CollisionShape2D.new()
	var rect := RectangleShape2D.new()
	rect.size = Vector2(hurt_radius * 1.3, hurt_height * 0.84)
	_shape.shape = rect
	_shape.position = Vector2(0.0, -hurt_height * 0.44)
	add_child(_shape)
	z_index = 16 if not elite else 18
	if hidden_mimic:
		hidden_mimic = false
		reveal_timer = 0.0
		hidden_mimic = true
		state = "idle"
		aggro = false
		state_timer = 0.0


func _exit_tree() -> void:
	if level != null and is_instance_valid(level):
		level.enemies.erase(self)


# ===========================================================================
# HELPERS / STATUSES
# ===========================================================================
func get_center() -> Vector2:
	return global_position + Vector2(0, -hurt_height * 0.5)


func is_staggered() -> bool:
	return state == "stagger" or stun_timer > 0.0


func is_weakened() -> bool:
	return alive and hp / max_hp <= 0.25


func can_be_executed() -> bool:
	if not alive or is_boss:
		return false
	if hidden_mimic:
		return false
	return hp / max_hp <= 0.25 or (is_staggered() and hp / max_hp <= 0.4)


func execute_finisher(by_player) -> void:
	if not alive:
		return
	alive = false
	hp = 0.0
	state = "dead"
	dead_timer = 0.45
	if _shape != null:
		_shape.set_deferred("disabled", true)
	collision_mask = 0
	velocity = Vector2(sign(global_position.x - by_player.global_position.x) * 120.0, -260.0)
	level.fx.burst(get_center(), 16, Color("#ffd36b"), 260.0, 0.6, 200.0, 5.0, Vector2.ZERO, PI, true)
	level.fx.burst(get_center(), 8, Color("#e24a5c"), 180.0, 0.5, 200.0, 4.0)
	level.fx.ring(get_center(), 8.0, 86.0, Color("#ffd36b"), 0.32, 5.0, 0.9)
	level.on_enemy_killed(self, {"execute": true, "source": by_player})


func apply_freeze(time: float) -> void:
	if not alive:
		return
	if float(data.get("chill_resist", 0.0)) >= 0.7:
		return
	var dur: float = time * (1.0 - float(data.get("chill_resist", 0.0))) * (0.55 if elite else 1.0)
	if dur > 0.05:
		set_stun(dur + 0.2, false)


func apply_pull(v: Vector2) -> void:
	if not alive or state == "dead":
		return
	# Pull effects drag non-boss enemies directly (v is already scaled by delta)
	var push: Vector2 = v * 48.0
	if absf(push.x) > 0.0 or absf(push.y) > 0.0:
		global_position.x = clampf(global_position.x + push.x, 24.0, float(level.width) * DB.TILE - 24.0)
		global_position.y = clampf(global_position.y + push.y, 32.0, float(level.height) * DB.TILE - 16.0)


func pull_to(target: Vector2) -> void:
	if not alive or hidden_mimic:
		return
	var new_x: float = clampf(target.x, 24.0, float(level.width) * DB.TILE - 24.0)
	if level.is_solid_px(new_x, global_position.y - 20.0):
		return
	global_position.x = new_x
	level.fx.burst(get_center(), 3, Color("#c7b299"), 90.0, 0.25, 0.0, 3.0)


func apply_status(status: String, time: float, dps: float = 0.0) -> void:
	if not alive:
		return
	if status == "chilling":
		if float(data.get("chill_resist", 0.0)) >= 0.8:
			return
		var cur = statuses.get("chill", null)
		var dur: float = time * (1.0 - float(data.get("chill_resist", 0.0)))
		if cur == null or dur > cur.time:
			statuses["chill"] = {"time": dur, "power": 0.35}
		return
	if status == "chill":
		status = "freezing"
	match status:
		"burning", "burn":
			if float(data.get("burn_resist", 0.0)) >= 0.7:
				return
			var dur_b: float = time * (1.0 - maxf(float(data.get("burn_resist", 0.0)), 0.0) * 0.6)
			if dur_b > 0.1:
				statuses["burn"] = {"time": dur_b, "tick": 0.5, "dps": dps if dps > 0.0 else 5.0}
		"freezing", "chill":
			apply_status("chilling", time, 0.0)
		"poisonous", "poison":
			statuses["poison"] = {"time": time, "tick": 0.5, "dps": dps if dps > 0.0 else 4.0}
		"bleeding", "bleed":
			statuses["bleed"] = {"time": time, "tick": 0.5, "dps": dps if dps > 0.0 else 2.0}
			bleed_timer = maxf(bleed_timer, 4.0)


func _tick_statuses(delta: float) -> void:
	if not alive:
		return
	guard_break_timer = maxf(guard_break_timer - delta, 0.0)
	armor_break_timer = maxf(armor_break_timer - delta, 0.0)
	bleed_timer = maxf(bleed_timer - delta, 0.0)
	dot_tick -= delta
	# chilling slows
	var chilled: bool = statuses.has("chill")
	chill_factor = 0.62 if chilled else 1.0
	for key in statuses.keys():
		var s: Dictionary = statuses[key]
		s["time"] = float(s.time) - delta
		if key in ["burn", "poison", "bleed"]:
			s["tick"] = float(s.tick) - delta
			if float(s.tick) <= 0.0:
				s["tick"] = 0.5
				var amount: float = float(s.dps) * 0.5
				hp -= amount
				level.fx.damage_number(get_center() + Vector2(randf_range(-12, 12), -hurt_height * 0.5), amount, false, _status_color(key))
				if randf() < 0.7:
					level.fx.burst(get_center() + Vector2(randf_range(-10, 10), randf_range(-12, 8)), 1, _status_color(key), 40.0, 0.4, -60.0, 3.0)
				if hp <= 0.0:
					_die({"source": null, "status": key})
					return
		if float(s.time) <= 0.0:
			statuses.erase(key)
			if key == "chill":
				chill_factor = 1.0


func _status_color(key: String) -> Color:
	match key:
		"burn": return Color("#ff9a45")
		"poison": return Color("#a4e85a")
		"bleed": return Color("#ff5d6c")
		"chill": return Color("#8fe9ff")
	return Color("#ffe0a8")


# ===========================================================================
# DAMAGE
# ===========================================================================
func take_damage(amount: float, info: Dictionary = {}) -> Dictionary:
	if not alive:
		return {"hit": false, "dealt": 0.0, "killed": false, "blocked": false}
	var is_dot: bool = bool(info.get("dot", false))
	var secondary: bool = bool(info.get("secondary", false))
	var is_crit: bool = bool(info.get("crit", false))
	var src_pos: Vector2 = info.get("source_pos", global_position + Vector2(facing * 30.0, -20.0))
	var heavy: bool = bool(info.get("heavy", false))
	var guard_break: bool = bool(info.get("guard_break", false))
	var mods: Array = info.get("mods", [])
	# reveal a hidden mimic
	if hidden_mimic:
		_reveal_mimic()
	# incoming direction relative to our facing
	var from_front := true
	if absf(src_pos.x - global_position.x) > 4.0:
		from_front = sign(src_pos.x - global_position.x) == float(facing)
	elif absf(global_position.x - src_pos.x) <= 4.0:
		from_front = true
	# --- shield guard ---
	if guard_base > 0.0 and guard_break_timer <= 0.0 and not secondary and not is_dot and from_front:
		if not heavy or (guard_base >= 0.75 and not bool(info.get("charged", false))):
			var chip: float = maxf(1.0, amount * 0.08)
			hp -= chip
			hit_flash = 0.08
			level.fx.burst(get_center() + Vector2(facing * 12.0, 0), 3, Color("#ffe0a8"), 100.0, 0.22, 100.0, 3.0, Vector2(-facing, -0.2))
			level.fx.damage_number(get_center() + Vector2(0, -hurt_height * 0.55), chip, false, Color("#cfd6e2"))
			if hp <= 0.0:
				_die(info)
			return {"hit": false, "dealt": 0.0, "killed": not alive, "blocked": true}
		else:
			# heavy strike breaks the guard
			guard_break_timer = 2.6
			stagger_meter += max_hp * 0.35
			level.fx.popup(get_center() + Vector2(0, -hurt_height - 16.0), "GUARD BROKEN", Color("#ffd36b"), 18, 0.9)
			Sfx.play("break", -3.0, 0.95)
			level.fx.burst(get_center() + Vector2(facing * 12.0, 0), 8, Color("#ffe0a8"), 170.0, 0.35, 100.0, 4.0, Vector2(facing, -0.3), 1.0, true)
	# --- mitigation ---
	var final: float = amount
	if float(data.get("armor", 0.0)) > 0.0:
		final *= 1.0 - float(data.armor)
	if armor_break_timer > 0.0:
		final *= 1.2
	if bleed_timer > 0.0:
		final *= 1.2
	if bool(info.get("dot", false)):
		final = amount
	final = maxf(final, 1.0)
	hp -= final
	hit_flash = 0.1
	# --- knockback ---
	var kb: Vector2 = info.get("knockback", Vector2.ZERO)
	if kb.length() > 0.1:
		velocity += kb * (1.0 - clampf(float(data.get("stun_resist", 0.0)), 0.0, 0.7)) * 0.55
		# clamp
		if hidden_mimic:
			velocity = Vector2.ZERO
	if not aggro:
		aggro = true
	# --- stagger buildup ---
	var stagger_mult: float = float(info.get("stagger_mult", 1.0))
	var stagger_add: float = final * (1.25 if heavy else 0.7) * stagger_mult * (1.0 - clampf(float(data.get("stun_resist", 0.0)), 0.0, 0.75))
	if "shocking" in mods:
		stagger_add *= 1.4
	if "knockback" in mods:
		stagger_add *= 1.15
	stagger_meter += stagger_add
	# --- status application ---
	if not is_dot and not bool(info.get("no_status", false)):
		_apply_mods(mods, info)
	# --- damage number ---
	if not bool(info.get("silent", false)):
		var col := Color("#fff2d6")
		if is_crit:
			col = Color("#ffd15a")
		for m in mods:
			if m in ["burning", "explosive"]:
				col = Color("#ffb066"); break
			elif m in ["freezing"]:
				col = Color("#a6ecff"); break
			elif m in ["poisonous"]:
				col = Color("#b8ef7a"); break
			elif m in ["bleeding"]:
				col = Color("#ff8a9a"); break
		level.fx.damage_number(get_center() + Vector2(randf_range(-10, 10), -hurt_height * 0.55), final, is_crit, col)
	# --- stagger / death ---
	if hp <= 0.0:
		_die(info)
		return {"hit": true, "dealt": final, "killed": true, "blocked": false, "crit": is_crit}
	var stagger_threshold: float = max_hp * (0.46 if elite else 0.38)
	if stagger_meter >= stagger_threshold and state != "stagger" and stun_timer <= 0.0:
		var stun_time: float = 1.15 + (0.35 if heavy else 0.0) + (0.25 if guard_break else 0.0)
		stagger_meter = 0.0
		set_stun(stun_time, true)
	elif heavy and state == "windup" and data.role not in ["heavy", "shield"] and float(data.get("stun_resist", 0.0)) < 0.6:
		_cancel_windup(0.38)
	return {"hit": true, "dealt": final, "killed": false, "blocked": false, "crit": is_crit}


func _apply_mods(mods: Array, info: Dictionary) -> void:
	for m in mods:
		match m:
			"burning": apply_status("burning", 3.0, 5.0)
			"freezing": apply_status("chilling", 2.5, 0.0)
			"poisonous": apply_status("poison", 4.0, 4.0)
			"bleeding": apply_status("bleeding", 4.0, 2.0)
			"armorbreaking": armor_break_timer = 6.0
			"shocking":
				stagger_meter += max_hp * 0.06
			"explosive", "lifestealing", "critical", "swift", "knockback":
				pass
	var st: String = str(info.get("status", ""))
	if st != "":
		var tm: float = float(info.get("status_time", 2.0))
		if st == "freezing" and bool(info.get("freeze", false)):
			apply_freeze(tm)
		elif st != "":
			apply_status(st, tm, 5.0 if st == "burning" else 4.0)


func _reveal_mimic() -> void:
	if not hidden_mimic:
		return
	hidden_mimic = false
	aggro = true
	state = "chase"
	attack_cd = 0.25
	level.fx.popup(get_center() + Vector2(0, -50), "MIMIC!", Color("#ff9a5a"), 22, 1.0)
	level.fx.burst(get_center(), 10, Color("#ffd86a"), 160.0, 0.4, 180.0, 4.0, Vector2.ZERO, PI, true)
	Sfx.play("enemy_telegraph", -2.0, 0.7)


func apply_stagger(time: float) -> void:
	if not alive or hidden_mimic:
		return
	set_stun(time, true)


func set_stun(time: float, interrupt: bool = true) -> void:
	if not alive:
		return
	if float(data.get("stun_resist", 0.0)) >= 0.7 and not interrupt:
		return
	stun_timer = maxf(stun_timer, time)
	state = "stagger"
	state_timer = stun_timer
	velocity.x = 0.0
	windup_type = ""
	level.fx.popup(get_center() + Vector2(0, -hurt_height - 16.0), "STAGGERED", Color("#ffe6a8"), 17, 0.8)
	level.fx.ring(get_center(), 8.0, 44.0, Color("#ffe6a8"), 0.25, 3.0, 0.8)


func _cancel_windup(stun_time: float) -> void:
	windup_type = ""
	state = "chase"
	state_timer = 0.0
	if stun_time > 0.0:
		stun_timer = maxf(stun_timer, stun_time)
		state = "stagger"
		state_timer = stun_timer


func on_parried(_by_player) -> void:
	if not alive:
		return
	guard_break_timer = 2.8
	windup_type = ""
	stun_timer = maxf(stun_timer, 1.75)
	state = "stagger"
	state_timer = stun_timer
	velocity = Vector2(-float(facing) * 230.0, -140.0)
	stagger_meter = 0.0
	level.fx.popup(get_center() + Vector2(0, -hurt_height - 18.0), "STAGGERED", Color("#ffe6a8"), 18, 0.9)


func _die(info: Dictionary) -> void:
	if not alive:
		return
	alive = false
	hp = 0.0
	state = "dead"
	dead_timer = 0.42
	windup_type = ""
	if _shape != null:
		_shape.set_deferred("disabled", true)
	collision_mask = 0
	var kb: Vector2 = info.get("knockback", Vector2.ZERO)
	velocity = kb * 0.6 + Vector2(-float(facing) * 70.0, -190.0)
	var col: Color = data.get("color", Color("#ffcf6a"))
	level.fx.burst(get_center(), 12 if not elite else 20, col, 190.0, 0.55, 220.0, 4.0, Vector2.ZERO, PI, true)
	level.fx.burst(get_center(), 5, Color("#fff0c8"), 130.0, 0.4, 180.0, 3.0)
	if elite:
		level.fx.ring(get_center(), 10.0, 76.0, col, 0.35, 5.0, 0.9)
	Sfx.play_var("enemy_die", 0.9, 1.12, -4.0)
	if level != null:
		level.on_enemy_killed(self, info)


# ===========================================================================
# PHYSICS LOOP
# ===========================================================================
func _physics_process(delta: float) -> void:
	if state == "dead":
		dead_timer -= delta
		velocity.x = move_toward(velocity.x, 0.0, 500.0 * delta)
		if not data.get("fly", false):
			velocity.y = minf(velocity.y + GRAVITY * delta, MAX_FALL)
		velocity.y += 380.0 * delta
		global_position += velocity * delta
		if dead_timer <= 0.0:
			queue_free()
		queue_redraw()
		return
	_anim += delta
	hit_flash = maxf(hit_flash - delta, 0.0)
	_hp_bar_delay = maxf(_hp_bar_delay - delta, 0.0)
	_tick_timers(delta)
	if hidden_mimic:
		velocity = Vector2.ZERO
		if not is_on_floor():
			velocity.y += GRAVITY * delta
			move_and_slide()
		# stays disguised until the player gets close
		if level.player != null and is_instance_valid(level.player) and not level.player.is_dead():
			if level.player.global_position.distance_to(global_position) < 74.0:
				_reveal_mimic()
		queue_redraw()
		return
	_tick_statuses(delta)
	if not alive:
		queue_redraw()
		return
	if target_invalid():
		_idle(delta)
		queue_redraw()
		return
	# spawn pause
	if state == "spawn":
		state_timer -= delta
		_apply_gravity(delta)
		move_and_slide()
		if state_timer <= 0.0:
			state = "chase" if aggro else "idle"
		queue_redraw()
		return
	# stunned / staggered
	if stun_timer > 0.0:
		stun_timer -= delta
		state = "stagger"
		velocity.x = move_toward(velocity.x, 0.0, 1100.0 * delta)
		_apply_gravity(delta)
		move_and_slide()
		if stun_timer <= 0.0:
			state_timer = 0.0
			state = "chase"
			attack_cd = maxf(attack_cd, 0.35)
		queue_redraw()
		return
	if state == "stagger":
		stun_timer = 0.0
		state = "chase"
	# --- role / state machine ---
	_apply_gravity(delta)
	match state:
		"idle":
			_idle(delta)
		"chase":
			_think(delta)
		"windup":
			state_timer -= delta * chill_factor
			velocity.x = move_toward(velocity.x, 0.0, 1800.0 * delta)
			if state_timer <= 0.0:
				_execute_windup()
		"recover":
			state_timer -= delta * chill_factor
			velocity.x = move_toward(velocity.x, 0.0, 900.0 * delta)
			if state_timer <= 0.0:
				state = "chase"
		"lunge":
			state_timer -= delta
			_lunge_update(delta)
		"leap":
			state_timer -= delta
			_leap_update(delta)
		_:
			_think(delta)
	_was_on_floor = is_on_floor()
	if data.get("fly", false) and state != "lunge":
		# flyers move kinematically without tile gravity
		if is_on_floor():
			pass
	move_and_slide()
	# clamp to world bounds
	global_position.x = clampf(global_position.x, 24.0, float(level.width) * DB.TILE - 24.0)
	if not data.get("fly", false) and global_position.y > float(level.height) * DB.TILE + 60.0:
		if state == "lunge" or state == "leap" or data.get("burrow", false):
			_die({})
		else:
			# fell into a pit: kill without soul reward? still give souls
			_die({})
	queue_redraw()


func _tick_timers(delta: float) -> void:
	attack_cd = maxf(attack_cd - delta * chill_factor, 0.0)
	_summon_cd = maxf(_summon_cd - delta, 0.0)
	if state == "idle" and not aggro and not data.get("fly", false):
		patrol_timer -= delta
	_make_sure_grounded()


func _make_sure_grounded() -> void:
	# CharacterBody2D reminder; gravity handled in _apply_gravity
	pass


func target_invalid() -> bool:
	return level == null or level.player == null or not is_instance_valid(level.player) or level.player.is_dead()


func _apply_gravity(delta: float) -> void:
	if data.get("fly", false):
		velocity.y = move_toward(velocity.y, 0.0, 900.0 * delta)
		return
	if not is_on_floor():
		velocity.y = minf(velocity.y + GRAVITY * delta, MAX_FALL)


func _idle(delta: float) -> void:
	if target_invalid():
		velocity.x = move_toward(velocity.x, 0.0, 700.0 * delta)
		if data.get("fly", false):
			_hover_idle(delta)
		return
	var target = level.player
	var dist: float = target.global_position.distance_to(global_position)
	if dist <= float(data.aggro) and not target.is_dead():
		aggro = true
		state = "chase"
		return
	if data.get("fly", false):
		_hover_idle(delta)
		return
	patrol_timer -= delta
	if patrol_timer <= 0.0:
		patrol_timer = randf_range(1.2, 2.8)
		patrol_dir = -patrol_dir
	if not _can_walk(patrol_dir):
		patrol_dir = -patrol_dir
		if not _can_walk(patrol_dir):
			patrol_dir = 0
	if patrol_dir != 0:
		var nx := 1 if patrol_dir > 0 else -1
		if absf(global_position.x - home_pos.x) > 90.0 and sign(global_position.x - home_pos.x) == float(nx):
			patrol_dir = -patrol_dir
		facing = nx
		velocity.x = move_toward(velocity.x, float(nx) * speed * 0.34, 600.0 * delta)
	else:
		velocity.x = move_toward(velocity.x, 0.0, 700.0 * delta)


func _hover_idle(delta: float) -> void:
	velocity.x = move_toward(velocity.x, 0.0, 400.0 * delta)
	var hover_y: float = home_pos.y - 78.0 + sin(_anim * 2.2) * 7.0
	velocity.y = clampf((hover_y - global_position.y) * 5.0, -110.0, 110.0)


func _can_walk(dir: int) -> bool:
	if dir == 0:
		return false
	var probe_x: float = global_position.x + float(dir) * (hurt_radius + 8.0)
	if probe_x < 26.0 or probe_x > float(level.width) * DB.TILE - 26.0:
		return false
	# wall ahead at body height?
	if level.is_solid_px(probe_x, global_position.y - hurt_height * 0.4):
		return false
	# floor beneath the probe?
	return level.is_solid_px(probe_x + float(dir) * 8.0, global_position.y + 10.0)


func _set_move(dir: int, spd_mult: float, delta: float, accel: float = 1600.0) -> void:
	if dir == 0:
		velocity.x = move_toward(velocity.x, 0.0, accel * delta)
		return
	if _can_walk(dir):
		velocity.x = move_toward(velocity.x, float(dir) * speed * spd_mult * chill_factor, accel * delta)
	else:
		velocity.x = move_toward(velocity.x, 0.0, accel * delta)


func _think(delta: float) -> void:
	var target = level.player
	var dx: float = target.global_position.x - global_position.x
	var dy: float = target.global_position.y - global_position.y
	var abs_dx: float = absf(dx)
	var abs_dy: float = absf(dy)
	var dist: float = Vector2(dx, dy).length()
	var dir: int = 0
	if abs_dx > 4.0:
		dir = 1 if dx > 0.0 else -1
	var role: String = str(data.role)
	# keep threat in front, except chargers who face travel direction
	if role not in ["charger", "leaper", "assassin", "bomber", "mimic"]:
		if dir != 0:
			facing = dir
	if data.get("fly", false):
		_think_fly(delta, target, dx, dy, abs_dx, abs_dy, dist)
		return
	match role:
		"grunt", "shield", "mimic":
			var reach: float = float(data.atk_range)
			if abs_dx <= reach and abs_dy < 64.0:
				velocity.x = move_toward(velocity.x, 0.0, 1600.0 * delta)
				if attack_cd <= 0.0:
					var bash: bool = role == "shield"
					_start_windup("bash" if bash else "melee", float(data.telegraph) * (0.9 if bash else 1.0), {"range": reach + 24.0, "lunge": 150.0 if bash else 90.0})
			else:
				_set_move(dir, 1.0, delta)
		"charger":
			var reach_c: float = float(data.atk_range)
			if abs_dx <= reach_c and abs_dy < 82.0:
				velocity.x = move_toward(velocity.x, 0.0, 1500.0 * delta)
				if attack_cd <= 0.0:
					if data.get("burrow", false):
						level.fx.burst(global_position, 10, Color("#8a6b52"), 130.0, 0.5, 200.0, 4.0, Vector2(0, -0.5), 1.4)
						Sfx.play("burrow", -4.0, _voice_pitch)
					_start_windup("charge", float(data.telegraph), {"speed": clampf(reach_c * 3.1, 300.0, 560.0), "range": reach_c + 70.0, "lunge_time": 0.34})
			else:
				_set_move(dir, 1.0, delta)
		"heavy":
			if data.get("arms", "") == "charger" and abs_dx > 105.0 and abs_dx < 360.0 and abs_dy < 70.0:
				velocity.x = move_toward(velocity.x, 0.0, 1400.0 * delta)
				if attack_cd <= 0.0:
					_start_windup("charge", float(data.telegraph), {"speed": 430.0, "range": clampf(abs_dx + 80.0, 200.0, 380.0), "lunge_time": 0.42})
				return
			var slam_r: float = 96.0
			if abs_dx <= slam_r and abs_dy < 70.0:
				velocity.x = move_toward(velocity.x, 0.0, 1400.0 * delta)
				if attack_cd <= 0.0:
					_start_windup("slam", float(data.telegraph), {"radius": slam_r})
			else:
				_set_move(dir, 1.0, delta, 900.0)
		"ranged", "spitter":
			var keep_min: float = 170.0
			var keep_max: float = 350.0
			if abs_dx < keep_min:
				_set_move(-dir, 0.95, delta, 1300.0)
			elif abs_dx > keep_max or abs_dy > 150.0:
				_set_move(dir, 0.9, delta, 1300.0)
			else:
				velocity.x = move_toward(velocity.x, 0.0, 1400.0 * delta)
			if attack_cd <= 0.0 and abs_dx < 500.0 and abs_dy < 230.0:
				if not level.raycast_solid(get_center(), target.global_position + Vector2(0, -24)):
					_start_windup("shoot", float(data.telegraph), {})
		"support":
			# keep distance and look for someone to mend or summon
			if abs_dx < 190.0:
				_set_move(-dir, 0.95, delta, 1300.0)
			elif abs_dx > 360.0:
				_set_move(dir, 0.8, delta, 1100.0)
			else:
				velocity.x = move_toward(velocity.x, 0.0, 1200.0 * delta)
			if attack_cd <= 0.0 and abs_dy < 180.0:
				if _ally_needs_heal() or (_can_summon_more() and _summon_cd <= 0.0):
					_start_windup("support", maxf(float(data.telegraph) * 0.85, 0.4), {})
				elif abs_dx < 440.0:
					_start_windup("shoot", float(data.telegraph), {})
		"summoner":
			if abs_dx < 180.0:
				_set_move(-dir, 0.95, delta, 1300.0)
			elif abs_dx > 340.0:
				_set_move(dir, 0.85, delta, 1100.0)
			else:
				velocity.x = move_toward(velocity.x, 0.0, 1200.0 * delta)
			if attack_cd <= 0.0 and abs_dy < 200.0:
				if _can_summon_more() and _summon_cd <= 0.0:
					_start_windup("summon", 0.55, {})
				else:
					_start_windup("shoot", float(data.telegraph), {})
		"assassin":
			var reach_a: float = float(data.atk_range)
			if abs_dx <= reach_a and abs_dy < 58.0:
				velocity.x = move_toward(velocity.x, 0.0, 1500.0 * delta)
				if attack_cd <= 0.0:
					_start_windup("melee", float(data.telegraph), {"range": reach_a + 26.0, "lunge": 240.0})
			elif attack_cd <= 0.0 and data.get("teleports", false) and abs_dx > 80.0 and abs_dx < 380.0 and abs_dy < 170.0:
				if _blink_near(target):
					attack_cd = attack_cd_max
					_start_windup("melee", float(data.telegraph), {"range": reach_a + 34.0, "lunge": 300.0})
			else:
				_set_move(dir, 1.0, delta)
		"leaper":
			if is_on_floor():
				if abs_dx <= 200.0 and abs_dy < 125.0:
					velocity.x = move_toward(velocity.x, 0.0, 1600.0 * delta)
					if attack_cd <= 0.0:
						_start_windup("leap", float(data.telegraph) + 0.04, {"dx": dx})
				else:
					_set_move(dir, 0.95, delta)
			else:
				velocity.x = move_toward(velocity.x, 0.0, 200.0 * delta)
		"bomber":
			if abs_dx <= 56.0 and abs_dy < 62.0:
				velocity.x = move_toward(velocity.x, 0.0, 1400.0 * delta)
				_start_windup("explode", 0.38, {})
			else:
				_set_move(dir, 1.08, delta)
			fuse_timer -= delta
			if fuse_timer <= 0.0 and is_on_floor():
				_start_windup("explode", 0.32, {})
		_:
			_set_move(dir, 1.0, delta)


func _think_fly(delta: float, target, dx: float, dy: float, abs_dx: float, abs_dy: float, dist: float) -> void:
	facing = 1 if dx >= 0.0 else -1
	var is_melee_fly: bool = enemy_id == "shadow_bat"
	if is_melee_fly:
		if attack_cd <= 0.0 and abs_dx < 250.0 and abs_dy < 200.0:
			_start_windup("dive", 0.34, {})
			return
		var goal: Vector2 = target.global_position + Vector2(-float(facing) * 30.0, -74.0 + sin(_anim * 3.0) * 16.0)
		var to: Vector2 = goal - global_position
		velocity = velocity.move_toward(to.limit_length(1.0) * minf(speed, to.length() * 4.0 + 40.0), 900.0 * delta)
	else:
		# hover-ranged flyer (Flying Eye)
		var side: float = -1.0 if global_position.x > target.global_position.x else 1.0
		var goal2: Vector2 = target.global_position + Vector2(side * 150.0, -115.0 + sin(_anim * 2.0) * 14.0)
		var to2: Vector2 = goal2 - global_position
		velocity = velocity.move_toward(to2.limit_length(1.0) * minf(speed * 1.25, to2.length() * 3.5 + 25.0), 600.0 * delta)
		if attack_cd <= 0.0 and abs_dx < 470.0 and abs_dy < 250.0 and not level.raycast_solid(get_center(), target.global_position + Vector2(0, -24)):
			_start_windup("shoot", float(data.telegraph), {})


func _ally_needs_heal() -> bool:
	for e in level.enemies:
		if e != self and is_instance_valid(e) and e.alive and e.global_position.distance_to(global_position) < 320.0 and e.hp < e.max_hp * 0.75:
			return true
	return false


func _count_summons() -> int:
	var n := 0
	for e in level.enemies:
		if is_instance_valid(e) and e.alive and e.get("summoner_owner") == self:
			n += 1
	return n


func _can_summon_more() -> bool:
	if str(data.get("summon", "")) == "":
		return false
	var cap: int = int(data.get("summon_cap", 2))
	return _count_summons() < cap


func _blink_near(target) -> bool:
	var player_facing: int = target.facing
	var candidates := [
		target.global_position + Vector2(-float(player_facing) * 64.0, 0.0),
		target.global_position + Vector2(float(player_facing) * 64.0, 0.0),
		target.global_position + Vector2(sign(global_position.x - target.global_position.x) * 78.0, 0.0),
	]
	for c in candidates:
		var cx: float = clampf(c.x, 40.0, float(level.width) * DB.TILE - 40.0)
		var cy: float = c.y
		if cy < 64.0 or cy > float(level.height) * DB.TILE - 32.0:
			continue
		if level.is_solid_px(cx, cy - 24.0) or level.is_solid_px(cx, cy - 44.0):
			continue
		if not level.is_solid_px(cx, cy + 10.0) and not level.is_solid_px(cx, cy + 44.0):
			continue
		var old := global_position
		level.fx.ring(old + Vector2(0, -24), 8.0, 42.0, Color("#a577ff"), 0.3, 4.0)
		level.fx.burst(old + Vector2(0, -24), 8, Color("#a577ff"), 150.0, 0.35, 0.0, 4.0, Vector2.ZERO, PI, true)
		global_position = Vector2(cx, cy)
		velocity = Vector2.ZERO
		facing = 1 if target.global_position.x >= global_position.x else -1
		level.fx.ring(global_position + Vector2(0, -24), 6.0, 36.0, Color("#a577ff"), 0.28, 4.0)
		Sfx.play("teleport", -5.0, _voice_pitch)
		return true
	return false


# ===========================================================================
# WINDUP / ATTACK EXECUTION
# ===========================================================================
func _start_windup(type: String, dur: float, params: Dictionary = {}) -> void:
	if not alive:
		return
	windup_type = type
	windup_duration = maxf(dur / maxf(chill_factor, 0.4), 0.12)
	windup_data = params
	state = "windup"
	state_timer = windup_duration
	velocity.x = 0.0
	facing = 1 if (level.player.global_position.x >= global_position.x) else -1 if type in ["melee", "bash", "shoot", "charge", "slam", "explode", "dive"] else facing
	var center: Vector2 = global_position + Vector2(0, -hurt_height * 0.5)
	var red := Color("#ff5a4a")
	Sfx.play("enemy_telegraph", -8.0, _voice_pitch * (0.8 if type in ["slam", "explode"] else 1.0))
	match type:
		"melee", "bash":
			level.fx.telegraph_arc(center, float(params.get("range", data.atk_range + 20.0)), facing, red, windup_duration, 115.0)
		"charge":
			var endp: Vector2 = center + Vector2(float(facing) * float(params.get("range", 200.0)), 0.0)
			level.fx.telegraph_line(center, endp, 46.0, windup_duration, red)
		"slam":
			var rad: float = float(params.get("radius", 96.0))
			var sc: Vector2 = global_position + Vector2(float(facing) * rad * 0.32, -4.0)
			params["center"] = sc
			level.fx.telegraph_circle(sc, rad, windup_duration, red)
		"shoot":
			var pc: Vector2 = level.player.global_position + Vector2(0, -24)
			level.fx.telegraph_line(center, pc, 5.0, minf(windup_duration, 0.6), Color("#ffb347"))
		"explode":
			level.fx.telegraph_circle(center, float(data.get("explode_radius", 84.0)), windup_duration, Color("#ff8a3a"))
		"support":
			level.fx.telegraph_circle(center, 128.0, windup_duration, Color("#8ff2ad"))
		"summon":
			level.fx.telegraph_circle(center, 86.0, windup_duration, Color("#b58cff"))
		"leap":
			var dest: Vector2 = Vector2(level.player.global_position.x, level.player.global_position.y)
			level.fx.telegraph_circle(dest, 46.0, windup_duration, red)
		"dive":
			var pc2: Vector2 = level.player.global_position + Vector2(0, -24)
			level.fx.telegraph_line(center, pc2, 26.0, windup_duration, red)


func _execute_windup() -> void:
	var wtype := windup_type
	windup_type = ""
	var target = level.player
	match wtype:
		"melee", "bash":
			var reach: float = float(windup_data.get("range", float(data.atk_range) + 20.0))
			var lunge: float = float(windup_data.get("lunge", 80.0))
			var center: Vector2 = global_position + Vector2(0, -hurt_height * 0.5)
			var col: Color = data.get("color", Color("#ffcf6a"))
			level.fx.slash(center, facing, -75.0, 65.0, reach, col, 0.2, "arc", 6.0)
			Sfx.play_var("atk_rustfang", 0.75, 0.95, -8.0)
			# hit the player if in the arc
			var pcenter: Vector2 = target.global_position + Vector2(0, -24)
			var rel: Vector2 = pcenter - center
			var hit: bool = rel.length() <= reach + 14.0 and (rel.length() < 28.0 or Vector2(facing, 0).dot(rel.normalized()) > 0.15)
			if hit:
				target.take_damage(damage * (1.25 if wtype == "bash" else 1.0), center + Vector2(facing * 20.0, 0), {"parryable": true, "source": self, "element": "physical", "kind": "melee"})
			# small follow-through lunge
			if lunge > 0.0 and _can_walk(facing):
				velocity.x = float(facing) * lunge
			_finish_attack(0.22)
		"charge":
			var spd: float = float(windup_data.get("speed", 340.0))
			# stop early if a wall or a long drop is immediately ahead
			if not _can_walk(facing) and not data.get("fly", false):
				_finish_attack(0.35)
				return
			lunge_dir = Vector2(facing, 0.0)
			if data.get("fly", false):
				var tc: Vector2 = target.global_position + Vector2(0, -24)
				lunge_dir = (tc - get_center()).normalized()
			lunge_speed = spd
			lunge_hit = false
			state = "lunge"
			state_timer = float(windup_data.get("lunge_time", 0.34))
			Sfx.play_var("dash", 0.75, 0.95, -5.0)
			if data.get("burrow", false):
				level.fx.burst(global_position, 8, Color("#8a6b52"), 150.0, 0.5, 220.0, 4.0, Vector2(0, -0.4), 1.2)
		"slam":
			var cpos: Vector2 = windup_data.get("center", global_position + Vector2(facing * 30.0, -4.0))
			var rad: float = float(windup_data.get("radius", 96.0))
			var center2: Vector2 = global_position + Vector2(0, -hurt_height * 0.5)
			level.fx.explosion(Vector2(cpos.x, cpos.y + 8.0), rad, data.get("color", Color("#ffcf6a")))
			level.add_camera_shake(6.0 + (4.0 if elite else 0.0))
			Sfx.play_var("slam", 0.8, 1.0, -2.0)
			var pcenter2: Vector2 = target.global_position + Vector2(0, -24)
			if absf(pcenter2.x - cpos.x) <= rad + 8.0 and absf(pcenter2.y - cpos.y) <= 94.0:
				target.take_damage(damage, cpos, {"parryable": false, "source": self, "element": "physical", "hazard": true, "kind": "slam"})
			if bool(data.get("shockwave", false)):
				_spawn_shockwaves(center2, rad)
			_finish_attack(0.55)
		"shoot":
			var count: int = int(data.get("proj_count", 1))
			var spread: float = float(data.get("proj_spread", 0.0))
			var origin: Vector2 = get_center() + Vector2(facing * 14.0, -4.0)
			var aim: Vector2 = (target.global_position + Vector2(0, -24) - origin)
			if aim.length() < 1.0:
				aim = Vector2(facing, 0)
			aim = aim.normalized()
			var pcol: Color = data.get("color", Color("#ffb347"))
			for i in range(count):
				var ang: float = 0.0
				if count > 1:
					ang = lerpf(-spread, spread, float(i) / float(count - 1))
				var dir: Vector2 = aim.rotated(ang)
				var pcfg := {"kind": str(data.get("proj", "orb")), "team": "enemy", "pos": origin, "dir": dir, "speed": float(data.get("proj_speed", 380.0)), "damage": damage, "radius": 9.0, "ttl": 2.4, "pierce": 0, "color": pcol, "source_enemy": self, "parryable": true, "element": _proj_element(str(data.get("proj", "orb"))), "knockback": 110.0}
				level.spawn_projectile(pcfg)
			Sfx.play_var("arrow", 0.85, 1.05, -6.0)
			level.fx.burst(origin, 5, pcol, 120.0, 0.25, 0.0, 3.0, aim, 0.4)
			_finish_attack(0.35)
		"leap":
			if not is_on_floor():
				_finish_attack(0.2)
				return
			var dx: float = target.global_position.x - global_position.x
			var vy: float = -430.0
			var h: float = 430.0 * 430.0 / (2.0 * 1550.0)
			var t_air: float = 2.0 * 430.0 / 1550.0
			var vx: float = clampf(dx / t_air, -360.0, 360.0) * 0.95
			velocity.x = vx
			velocity.y = vy
			lunge_hit = false
			state = "leap"
			state_timer = t_air + 0.6
			Sfx.play_var("jump", 0.7, 0.9, -6.0)
		"dive":
			var tc2: Vector2 = target.global_position + Vector2(0, -24)
			lunge_dir = (tc2 - get_center()).normalized()
			lunge_speed = maxf(speed * 2.4, 420.0)
			lunge_hit = false
			state = "lunge"
			state_timer = 0.46
			Sfx.play_var("atk_twin_ashes", 0.8, 1.0, -7.0)
		"support":
			# decide whether to heal or summon based on state
			if _can_summon_more() and _summon_cd <= 0.0 and (not _ally_needs_heal() or _count_summons() == 0):
				_do_summon()
			else:
				_do_heal()
			_finish_attack(0.5)
		"summon":
			_do_summon()
			_finish_attack(0.5)
		"explode":
			_do_explode()
		_:
			_finish_attack(0.3)


func _finish_attack(recover: float) -> void:
	state = "recover"
	state_timer = recover
	windup_type = ""
	attack_cd = attack_cd_max * randf_range(0.85, 1.15)


func _spawn_shockwaves(center: Vector2, slam_radius: float) -> void:
	var col: Color = data.get("color", Color("#ffcf6a"))
	for s in [-1, 1]:
		level.spawn_projectile({"kind": "wave", "team": "enemy", "pos": global_position + Vector2(float(s) * (hurt_radius + 10.0), -14.0), "dir": Vector2(s, 0), "speed": 380.0, "damage": damage * 0.72, "radius": 20.0, "ttl": 1.9, "pierce": 99, "color": col, "source_enemy": self, "parryable": true, "element": "physical", "knockback": 150.0, "heavy": true})


func _do_heal() -> void:
	var c: Vector2 = get_center()
	level.fx.ring(c, 10.0, 220.0, Color("#8ff2ad"), 0.4, 5.0, 0.85)
	Sfx.play("heal_cultist", -3.0, _voice_pitch)
	var healed_any := false
	for e in level.enemies:
		if is_instance_valid(e) and e.alive and e != self and e.global_position.distance_to(global_position) < 300.0:
			if e.hp < e.max_hp:
				var amount: float = e.max_hp * 0.16
				e.hp = minf(e.max_hp, e.hp + amount)
				e._hp_bar_delay = 0.6
				level.fx.popup(e.get_center() + Vector2(0, -e.hurt_height * 0.6), "+%d" % int(round(amount)), Color("#a4ffcc"), 16, 0.7)
				level.fx.burst(e.get_center(), 6, Color("#a4ffcc"), 90.0, 0.5, -120.0, 3.0, Vector2.ZERO, PI, true)
				healed_any = true
	if not healed_any:
		# self-mend if nobody else needs it
		var self_amt: float = max_hp * 0.10
		hp = minf(max_hp, hp + self_amt)
		level.fx.popup(get_center() + Vector2(0, -hurt_height * 0.6), "+%d" % int(round(self_amt)), Color("#a4ffcc"), 15, 0.7)


func _do_summon() -> void:
	var sid: String = str(data.get("summon", ""))
	if sid == "" or not _can_summon_more():
		return
	var count: int = 1 if enemy_id != "necromancer" else mini(2, int(data.get("summon_cap", 2)) - _count_summons())
	for i in range(maxi(count, 1)):
		var sx: float = global_position.x + (1 if i == 0 else -1) * (34.0 + i * 18.0) * float(facing)
		sx = clampf(sx, 40.0, float(level.width) * DB.TILE - 40.0)
		var spawn_pos := Vector2(sx, global_position.y)
		if level.is_solid_px(sx, spawn_pos.y - 20.0) or not level.is_solid_px(sx, spawn_pos.y + 8.0):
			spawn_pos = global_position + Vector2(-facing * 34.0, 0)
		var e = level.spawn_enemy(sid, spawn_pos, {"summoner": self, "summoned": true})
		if e != null:
			level.fx.ring(spawn_pos + Vector2(0, -18), 6.0, 42.0, Color("#b58cff"), 0.35, 4.0, 0.9)
			level.fx.burst(spawn_pos + Vector2(0, -20), 8, Color("#b58cff"), 130.0, 0.45, 180.0, 4.0, Vector2.ZERO, PI, true)
	_summon_cd = 3.6
	Sfx.play("summon", -4.0, _voice_pitch)


func _do_explode() -> void:
	var radius: float = float(data.get("explode_radius", 84.0))
	var c: Vector2 = global_position + Vector2(0, -18.0)
	level.fx.explosion(c, radius, Color("#ff9a45"))
	level.add_camera_shake(7.0)
	Sfx.play_var("explosion", 0.9, 1.05, -1.0)
	var player = level.player
	if player != null and is_instance_valid(player) and not player.is_dead():
		var pc: Vector2 = player.global_position + Vector2(0, -24.0)
		if pc.distance_to(c) <= radius + 10.0:
			player.take_damage(damage, c, {"parryable": false, "source": self, "element": "fire", "hazard": true, "kind": "explosion"})
	# friendly fire chain reactions
	for e in level.enemies:
		if e == self or not is_instance_valid(e) or not e.alive:
			continue
		if e.global_position.distance_to(global_position) <= radius + e.hurt_radius:
			e.take_damage(42.0 if not elite else 70.0, {"source": null, "source_pos": c, "crit": false, "mods": ["burning"], "knockback": (e.get_center() - c).normalized() * 220.0 + Vector2(0, -80), "heavy": true, "charged": false, "guard_break": true, "secondary": true, "element": "fire"})
	_die({"source": null, "explode": true})


func _lunge_update(delta: float) -> void:
	var dirv: Vector2 = lunge_dir
	if data.get("fly", false):
		velocity = dirv * lunge_speed
	else:
		velocity.x = float(facing) * lunge_speed
		if not _can_walk(facing) or is_on_wall():
			state_timer = 0.0
	# dust / embers trail
	if Cfg.fx_level() > 0 and randf() < 0.5:
		level.fx.burst(global_position + Vector2(0, -10), 1, data.get("color", Color("#ffcf6a")), 40.0, 0.3, 80.0, 3.0)
	if not lunge_hit and level.player != null and not level.player.is_dead():
		var pc: Vector2 = level.player.global_position + Vector2(0, -24.0)
		if pc.distance_to(get_center()) <= hurt_radius + 22.0:
			lunge_hit = true
			var res: String = level.player.take_damage(damage, get_center(), {"parryable": true, "source": self, "element": "physical", "kind": "lunge"})
			if res == "parried":
				state = "stagger"
				state_timer = stun_timer
				stun_timer = maxf(stun_timer, 1.5)
				state_timer = stun_timer
				return
			if res == "dead":
				state_timer = 0.0
	if state_timer <= 0.0:
		velocity.x *= 0.25
		_finish_attack(0.45)
		if data.get("burrow", false):
			level.fx.burst(global_position, 8, Color("#8a6b52"), 120.0, 0.45, 200.0, 4.0, Vector2(0, -0.4), 1.2)


func _leap_update(_delta: float) -> void:
	if Cfg.fx_level() > 0 and randf() < 0.4:
		level.fx.burst(global_position, 1, data.get("color", Color("#ffcf6a")), 20.0, 0.25, 40.0, 3.0)
	if not lunge_hit and level.player != null and not level.player.is_dead():
		var pc: Vector2 = level.player.global_position + Vector2(0, -24.0)
		if pc.distance_to(get_center()) <= hurt_radius + 22.0:
			lunge_hit = true
			var res: String = level.player.take_damage(damage, get_center(), {"parryable": true, "source": self, "element": "physical", "kind": "leap"})
			if res == "parried":
				state = "stagger"
				stun_timer = maxf(stun_timer, 1.5)
				state_timer = stun_timer
				return
	if is_on_floor() and velocity.y >= 0.0 and state_timer < 1.0:
		# landing shock
		level.fx.ring(Vector2(global_position.x, global_position.y), 6.0, 48.0, data.get("color", Color("#ffcf6a")), 0.25, 4.0, 0.75)
		level.fx.burst(global_position, 5, Color("#9a8f7a"), 100.0, 0.3, 180.0, 3.0, Vector2(0, -0.5), 1.2)
		_finish_attack(0.46)
	elif state_timer <= 0.0:
		_finish_attack(0.35)


func _proj_element(kind: String) -> String:
	match kind:
		"fire_orb", "fire_bolt", "flame": return "fire"
		"ice", "frost_orb", "shard": return "ice"
		"poison": return "poison"
		"void_orb", "dark_orb": return "void"
		"ring": return "holy"
		"thorn": return "poison"
	return "physical"


# ===========================================================================
# DRAWING
# ===========================================================================
func _draw() -> void:
	if _sheet == null:
		return
	var atk_pose: bool = state in ["windup", "lunge"] and windup_type != "" or state == "lunge"
	if hidden_mimic:
		atk_pose = false
	var frame: int = sprite_index * 2 + (1 if atk_pose else 0)
	var fx_i: int = frame % 10
	var fy_i: int = frame / 10
	var src := Rect2(fx_i * 64, fy_i * 64, 64, 64)
	var sz: float = 64.0 * scale_f
	var col := Color(1, 1, 1, 1)
	if hit_flash > 0.0:
		col = Color(1.0, 0.72, 0.66, 1.0)
	elif state == "windup":
		# subtle warning pulse tint
		col = Color(1.0, 0.86 + 0.14 * absf(sin(_anim * 20.0)), 0.82, 1.0)
	elif state == "stagger":
		col = Color(0.8, 0.86, 1.0, 1.0)
	if elite:
		col = Color(col.r * 1.08, col.g * 0.98, col.b * 0.92, 1.0)
	var pos := Vector2(-32.0 * scale_f, -61.0 * scale_f)
	if aligned_facing_left():
		draw_set_transform(Vector2.ZERO, 0.0, Vector2(-1, 1))
		draw_texture_rect_region(_sheet, Rect2(pos.x, pos.y, sz, sz), src, col)
		draw_set_transform(Vector2.ZERO, 0.0, Vector2(1, 1))
	else:
		draw_texture_rect_region(_sheet, Rect2(pos.x, pos.y, sz, sz), src, col)
	# elite crown mark
	if elite and alive:
		var crown_y: float = -hurt_height - 16.0
		draw_colored_polygon([Vector2(-7, crown_y), Vector2(-8, crown_y - 8), Vector2(-3, crown_y - 4), Vector2(0, crown_y - 10), Vector2(3, crown_y - 4), Vector2(8, crown_y - 8), Vector2(7, crown_y)], Color("#ffcf6a"))
	# status marks
	var sy: float = -hurt_height - 10.0
	if statuses.has("burn"):
		draw_circle(Vector2(-14, sy + 3), 3.0, Color("#ff8b32"))
	if statuses.has("chill"):
		draw_circle(Vector2(-8, sy + 3), 3.0, Color("#8fe9ff"))
	if statuses.has("poison"):
		draw_circle(Vector2(-2, sy + 3), 3.0, Color("#8de04a"))
	if bleed_timer > 0.0:
		draw_circle(Vector2(4, sy + 3), 3.0, Color("#e24a5c"))
	if armor_break_timer > 0.0 or guard_break_timer > 0.0:
		draw_circle(Vector2(10, sy + 3), 3.0, Color("#ffd36b"))
	# stagger swirl
	if state == "stagger":
		var t: float = _anim * 5.0
		for i in range(3):
			var ang: float = t + i * 2.094
			draw_circle(Vector2(cos(ang) * 13.0, -hurt_height - 12.0 + sin(ang) * 4.0), 2.6, Color("#ffe6a8"))
	# health bar
	if alive and (aggro or hp < max_hp) and not hidden_mimic:
		var bw: float = maxf(34.0, 30.0 * scale_f)
		var bx: float = -bw * 0.5
		var by: float = -hurt_height - 8.0
		draw_rect(Rect2(bx - 1, by - 1, bw + 2, 6), Color(0.04, 0.03, 0.06, 0.85))
		var frac: float = clampf(hp / max_hp, 0.0, 1.0)
		var hp_col: Color = Color("#e24a5c") if not elite else Color("#ffb347")
		draw_rect(Rect2(bx, by, bw * frac, 4), hp_col)
		if _hp_bar_delay > 0.0:
			draw_rect(Rect2(bx + bw * frac, by, bw * (1.0 - frac), 4), Color(1, 1, 1, 0.25 * _hp_bar_delay))
		# guard indicator
		if guard_base > 0.0:
			var gc: Color = Color("#ffd36b") if guard_break_timer <= 0.0 else Color("#6b7280")
			draw_rect(Rect2(bx, by + 6.0, bw * (1.0 if guard_break_timer <= 0.0 else 0.0), 2), gc)
	# mimic reveal hint
	if hidden_mimic and level.player != null and is_instance_valid(level.player):
		if level.player.global_position.distance_to(global_position) < 130.0:
			draw_arc(Vector2(0, -18), 3.0, 0, TAU, 8, Color("#ffd86a"), 2.0)
	# spawn / elite glow ring
	if state == "spawn":
		draw_arc(Vector2(0, -hurt_height * 0.5), hurt_radius + 10.0, 0, TAU, 20, Color(1, 1, 1, 0.25), 2.0)


func aligned_facing_left() -> bool:
	return facing < 0
