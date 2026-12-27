extends CharacterBody2D
class_name Player
## The Ashenbound. A responsive platformer controller and data-driven combat engine.

signal died
signal hp_changed(hp: float, max_hp: float)
signal damaged(amount: float)
signal parry_success
signal stats_recalculated

const RUN_SPEED := 258.0
const JUMP_VEL := -566.0
const DOUBLE_JUMP_VEL := -532.0
const GRAVITY := 1780.0
const MAX_FALL := 900.0
const WALL_SLIDE_SPEED := 120.0
const WALL_JUMP_VX := 336.0
const WALL_JUMP_VY := -552.0
const DASH_SPEED := 650.0
const ROLL_SPEED := 470.0
const ROLL_TIME := 0.24
const DASH_TIME := 0.14
const DASH_COOLDOWN := 0.44
const COYOTE_TIME := 0.11
const JUMP_BUFFER_TIME := 0.13
const LEDGE_JUMP_LOCK := 0.18
const ST_NORMAL := 0
const ST_DASH := 1
const ST_LEDGE := 2
const ST_LADDER := 3
const ST_DEAD := 4

var level = null
var main = null
var state: int = ST_NORMAL
var facing: int = 1
var control_locked: bool = false

var st: Dictionary = {}
var hp: float = 100.0
var max_hp: float = 100.0
var invuln: float = 0.0
var hurt_timer: float = 0.0
var land_timer: float = 0.0
var spawn_timer: float = 0.5
var dead_timer: float = 0.0
var heal_lock: float = 0.0
var parry_flash: float = 0.0

# timers / buffers
var coyote_timer: float = 0.0
var jump_buffer: float = 0.0
var jump_cut_available: bool = false
var drop_timer: float = 0.0
var ladder_cooldown: float = 0.0
var wall_lock: float = 0.0
var wall_normal_x: float = 0.0
var wall_touch_timer: float = 0.0
var air_jumps_left: int = 0
var air_dashes_left: int = 1
var dash_timer: float = 0.0
var dash_total: float = 0.14
var dash_cd: float = 0.0
var dash_dir: Vector2 = Vector2.RIGHT
var dash_is_special: bool = false
var dash_is_roll: bool = false
var roll_angle: float = 0.0
var dash_can_attack: bool = true
var dash_hit_ids: Dictionary = {}
var dash_damage: float = 0.0
var dash_crit: bool = false
var dash_info_mods: Array = []
var dash_trail: float = 0.0
var was_on_floor: bool = false
var prev_vy: float = 0.0

# ladder / ledge
var ladder_rect: Rect2 = Rect2()
var ledge_tx: int = 0
var ledge_ty: int = 0

# attacks
var attack_kind: String = ""            # "", "light", "heavy", "heavy_charge", "special"
var attack_elapsed: float = 0.0
var attack_dur: float = 0.0
var attack_step_idx: int = 0
var attack_data: Dictionary = {}
var attack_buffer: String = ""
var buffer_timer: float = 0.0
var combo_idx: int = 0
var combo_window: float = 0.0
var attack_cooldown: float = 0.0
var heavy_charging: bool = false
var charge_time: float = 0.0
var parry_timer: float = 0.0
var parry_cd: float = 0.0
var swap_cd: float = 0.0
var _heavy_was_down: bool = false

# special state
var special_cds: Dictionary = {}
var special_lock: float = 0.0
var special_kind: String = ""
var special_tick: float = 0.0
var special_data: Dictionary = {}
var special_hit_ids: Dictionary = {}

# meta combat state
var combo_count: int = 0
var combo_timer: float = 0.0
var ult_meter: float = 0.0
var guardian_used: bool = false
var bloodrush_stacks: int = 0
var bloodrush_timer: float = 0.0
var explosive_counter: int = 0
var aim_dir: Vector2 = Vector2.RIGHT
var mouse_active: float = 0.0
var shake_cam_cb: Callable
var last_attack_hit_count: int = 0

# visuals
var visual_set: String = ""
var _sheet: Texture2D = null
var _weapon_tex: Texture2D = null
var _anim: float = 0.0
var _hue_flash: float = 0.0
var _shape: CollisionShape2D


func _ready() -> void:
	z_index = 20
	add_to_group("player")
	collision_layer = 2
	collision_mask = 3
	floor_max_angle = deg_to_rad(46.0)
	floor_snap_length = 7.0
	floor_stop_on_slope = true
	platform_on_leave = CharacterBody2D.PLATFORM_ON_LEAVE_DO_NOTHING
	_shape = CollisionShape2D.new()
	var rect := RectangleShape2D.new()
	rect.size = Vector2(20.0, 44.0)
	_shape.shape = rect
	_shape.position = Vector2(0.0, -22.0)
	add_child(_shape)
	_weapon_tex = load("res://assets/sprites/weapons.png")
	refresh_stats()
	hp = max_hp
	air_dashes_left = int(st.air_dash)
	air_jumps_left = 1 if int(Profile.upgrades.get("wings", 0)) > 0 else 0
	emit_signal("hp_changed", hp, max_hp)


func is_dead() -> bool:
	return state == ST_DEAD


func refresh_stats() -> void:
	st = Profile.run_stats()
	max_hp = float(st.max_hp)
	if hp > max_hp:
		hp = max_hp
	if hp <= 0.0 and state != ST_DEAD:
		hp = max_hp
	_update_visual_set()
	emit_signal("hp_changed", hp, max_hp)
	emit_signal("stats_recalculated")


func _update_visual_set() -> void:
	var vs := Profile.visual_set()
	if vs != visual_set:
		visual_set = vs
		var path := "res://assets/sprites/player_%s.png" % visual_set
		if ResourceLoader.exists(path):
			_sheet = load(path)
		if _sheet == null:
			_sheet = load("res://assets/sprites/player_fallen.png")


func get_weapon() -> Dictionary:
	return Profile.active_weapon()


func get_weapon_def() -> Dictionary:
	return DB.weapon(str(get_weapon().get("base", "rustfang")))


func get_weapon_stats() -> Dictionary:
	return DB.weapon_effective_stats(get_weapon(), Profile.to_dict())


func get_inst_mods() -> Array:
	var mods: Array = get_weapon().get("mods", []).duplicate()
	if Profile.has_boon("flaming_edge") and not "burning" in mods:
		mods.append("burning")
	if Profile.has_boon("frostbite") and not "freezing" in mods:
		mods.append("freezing")
	return mods


func get_special_cd(inst: Dictionary = {}) -> float:
	if inst.is_empty():
		inst = get_weapon()
	return float(special_cds.get(str(inst.get("uid", 0)), 0.0))


func get_special_cd_ratio(inst: Dictionary = {}) -> float:
	if inst.is_empty():
		inst = get_weapon()
	var w := DB.weapon(str(inst.get("base", "rustfang")))
	return clampf(get_special_cd(inst) / maxf(float(w.special_cd), 0.1), 0.0, 1.0)


func add_ult(amount: float) -> void:
	if int(Profile.upgrades.get("judgment", 0)) <= 0:
		return
	ult_meter = clampf(ult_meter + amount * float(st.get("ultimate_charge", 1.0)), 0.0, 100.0)


func has_ultimate() -> bool:
	return int(Profile.upgrades.get("judgment", 0)) > 0


# ===========================================================================
# MAIN LOOP
# ===========================================================================
func _physics_process(delta: float) -> void:
	_anim += delta
	_tick_timers(delta)
	if state == ST_DEAD:
		dead_timer += delta
		velocity.x = move_toward(velocity.x, 0.0, 900.0 * delta)
		if not is_on_floor():
			velocity.y = minf(velocity.y + GRAVITY * delta, MAX_FALL)
			move_and_slide()
		queue_redraw()
		return
	if control_locked:
		velocity.x = move_toward(velocity.x, 0.0, 1800.0 * delta)
		if not is_on_floor():
			velocity.y = minf(velocity.y + GRAVITY * delta, MAX_FALL)
		else:
			velocity.y = 0.0
		move_and_slide()
		queue_redraw()
		return
	_update_aim(delta)
	if state == ST_LADDER:
		_ladder_physics(delta)
		queue_redraw()
		return
	if state == ST_LEDGE:
		_ledge_physics(delta)
		queue_redraw()
		return
	if state == ST_DASH:
		_dash_physics(delta)
		queue_redraw()
		return
	_normal_physics(delta)
	queue_redraw()


func _tick_timers(delta: float) -> void:
	invuln = maxf(invuln - delta, 0.0)
	hurt_timer = maxf(hurt_timer - delta, 0.0)
	land_timer = maxf(land_timer - delta, 0.0)
	spawn_timer = maxf(spawn_timer - delta, 0.0)
	heal_lock = maxf(heal_lock - delta, 0.0)
	parry_flash = maxf(parry_flash - delta, 0.0)
	parry_timer = maxf(parry_timer - delta, 0.0)
	parry_cd = maxf(parry_cd - delta, 0.0)
	swap_cd = maxf(swap_cd - delta, 0.0)
	coyote_timer = maxf(coyote_timer - delta, 0.0)
	jump_buffer = maxf(jump_buffer - delta, 0.0)
	drop_timer = maxf(drop_timer - delta, 0.0)
	ladder_cooldown = maxf(ladder_cooldown - delta, 0.0)
	wall_lock = maxf(wall_lock - delta, 0.0)
	wall_touch_timer = maxf(wall_touch_timer - delta, 0.0)
	dash_cd = maxf(dash_cd - delta, 0.0)
	attack_cooldown = maxf(attack_cooldown - delta, 0.0)
	buffer_timer = maxf(buffer_timer - delta, 0.0)
	if buffer_timer <= 0.0:
		attack_buffer = ""
	combo_window = maxf(combo_window - delta, 0.0)
	if combo_window <= 0.0 and attack_kind == "":
		combo_idx = 0
	combo_timer = maxf(combo_timer - delta, 0.0)
	if combo_timer <= 0.0:
		combo_count = 0
	bloodrush_timer = maxf(bloodrush_timer - delta, 0.0)
	if bloodrush_timer <= 0.0:
		bloodrush_stacks = 0
	mouse_active = maxf(mouse_active - delta, 0.0)
	_hue_flash = maxf(_hue_flash - delta, 0.0)
	# special cooldowns for all run weapons
	for k in special_cds.keys():
		if special_cds[k] > 0.0:
			special_cds[k] = maxf(special_cds[k] - delta, 0.0)
	# drop-through restore collision mask
	collision_mask = 1 if drop_timer > 0.0 else 3
	# damage blink / invuln visual handled in draw


func _input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		mouse_active = 2.5
	elif event is InputEventMouseButton and event.pressed:
		mouse_active = 2.5


func _update_aim(delta: float) -> void:
	aim_dir = _compute_aim_dir()
	# Facing follows movement keys only (or the mouse in explicit Mouse aim mode).
	# Auto-targeting still steers aim_dir for attacks, but must never flip the
	# character while standing still — not from nearby enemies, and not from the
	# cursor position after clicking an attack (mouse activity is ignored in Auto aim).
	if attack_kind in ["light", "heavy"] or heavy_charging or special_lock > 0.0:
		return
	if Cfg.aim_mode == "mouse" and DisplayServer.get_name() != "headless":
		if absf(aim_dir.x) > 0.15:
			facing = 1 if aim_dir.x > 0.0 else -1
		return
	var ix := Input.get_axis("move_left", "move_right")
	if absf(ix) > 0.15:
		facing = 1 if ix > 0.0 else -1


func _compute_aim_dir() -> Vector2:
	var center := global_position + Vector2(0, -28)
	if Cfg.aim_mode == "mouse" and DisplayServer.get_name() != "headless":
		var m := get_global_mouse_position() - center
		if m.length() > 12.0:
			return m.normalized()
	# auto aim: auto-target the nearest enemy IN FRONT of the current facing, else use facing
	var target = level.nearest_enemy(center, 520.0) if level != null else null
	if target != null:
		var to: Vector2 = (target.position + Vector2(0, -target.hurt_height * 0.5)) - center
		if to.length() > 3.0 and to.x * float(facing) >= -8.0:
			return to.normalized()
	var d := Vector2(facing, 0.0)
	if Input.is_action_pressed("move_up") and not Input.is_action_pressed("move_down"):
		d = Vector2(facing * 0.55, -0.84).normalized()
	elif Input.is_action_pressed("move_down") and not is_on_floor():
		d = Vector2(facing * 0.7, 0.7).normalized()
	return d.normalized()


# ===========================================================================
# NORMAL STATE: movement + input
# ===========================================================================
func _normal_physics(delta: float) -> void:
	var dir_x := Input.get_axis("move_left", "move_right")
	# ---- eyes/interaction input ----
	if Input.is_action_just_pressed("jump"):
		jump_buffer = JUMP_BUFFER_TIME
	if Input.is_action_just_pressed("dash"):
		_try_dash(dir_x)
		if state == ST_DASH:
			return
	if Input.is_action_just_pressed("parry"):
		_try_parry_start()
	if Input.is_action_just_pressed("heal"):
		_try_heal()
	if Input.is_action_just_pressed("swap_weapon"):
		_try_swap()
	if Input.is_action_just_pressed("ultimate"):
		_try_ultimate()
	if Input.is_action_just_pressed("special"):
		_try_special()
	if Input.is_action_just_pressed("attack"):
		_request_attack("light")
	if Input.is_action_just_pressed("heavy"):
		_request_heavy_press()
	if Input.is_action_just_released("heavy"):
		_release_heavy()
	# auto-fire for ranged/magic while held
	var w := get_weapon_def()
	if w.type != "melee" and Input.is_action_pressed("attack") and attack_kind == "" and special_lock <= 0.0 and attack_cooldown <= 0.0 and not heavy_charging:
		_start_light_attack()
	# ---- special lock ticking (whirlwind, barrage, etc.) ----
	if special_lock > 0.0:
		_tick_special(delta)
	# ---- attack animation / chaining ----
	_update_attack(delta)
	# ---- ladders ----
	if ladder_cooldown <= 0.0 and (Input.is_action_pressed("move_up") or Input.is_action_pressed("move_down")):
		var lr: Rect2 = level.ladder_at_px(global_position + Vector2(0, -20))
		if lr.size.y > 0.0:
			_enter_ladder(lr)
			return
	# ---- horizontal movement ----
	var speed_mult := 1.0
	if special_lock > 0.0:
		speed_mult = 0.35
		if special_kind in ["whirlwind", "blood_whirl"]:
			speed_mult = 0.8
	elif heavy_charging:
		speed_mult = 0.35
	elif attack_kind == "heavy":
		speed_mult = 0.25 if get_weapon_def().get("passive", "") != "mobile" else 0.6
	elif attack_kind == "light":
		speed_mult = 0.55 if get_weapon_def().get("passive", "") != "mobile" else 0.9
	if hurt_timer > 0.0:
		speed_mult = 0.4
	var target_vx := 0.0
	if wall_lock <= 0.0:
		target_vx = dir_x * RUN_SPEED * float(st.move_speed) * speed_mult
		var accel := 2700.0 if is_on_floor() else 1900.0
		if absf(dir_x) < 0.05:
			accel = 3200.0 if is_on_floor() else 1100.0
		velocity.x = move_toward(velocity.x, target_vx, accel * delta)
		if absf(dir_x) > 0.1 and attack_kind == "" and special_lock <= 0.0 and heavy_charging == false and hurt_timer <= 0.0:
			facing = 1 if dir_x > 0.0 else -1
	# ---- gravity ----
	if not is_on_floor():
		velocity.y = minf(velocity.y + GRAVITY * delta, MAX_FALL)
		if jump_cut_available and not Input.is_action_pressed("jump") and velocity.y < -180.0:
			velocity.y *= 0.52
			jump_cut_available = false
	else:
		coyote_timer = COYOTE_TIME
		if jump_cut_available:
			jump_cut_available = false
	# ---- wall slide ----
	var sliding := false
	if not is_on_floor() and is_on_wall() and velocity.y > 0.0 and wall_lock <= 0.0:
		var n := get_wall_normal()
		if absf(n.x) > 0.5 and dir_x * n.x < -0.2:
			sliding = true
			wall_normal_x = n.x
			wall_touch_timer = 0.14
			velocity.y = minf(velocity.y, WALL_SLIDE_SPEED)
			air_dashes_left = int(st.air_dash)
			air_jumps_left = 1 if int(Profile.upgrades.get("wings", 0)) > 0 else 0
			facing = 1 if n.x > 0.0 else -1
			# reset dash cooldown while sliding? no; standard dash cooldown continues
	# ---- jumping ----
	if jump_buffer > 0.0 and special_lock <= 0.0 and not heavy_charging:
		if sliding or (wall_touch_timer > 0.0 and not is_on_floor() and is_on_wall()):
			# wall jump
			var nx := get_wall_normal().x
			if absf(nx) < 0.3:
				nx = wall_normal_x
			if absf(nx) < 0.3:
				nx = -facing
			wall_normal_x = nx
			velocity.x = sign(nx) * WALL_JUMP_VX
			velocity.y = WALL_JUMP_VY
			facing = 1 if nx > 0.0 else -1
			wall_lock = 0.14
			wall_touch_timer = 0.0
			jump_buffer = 0.0
			jump_cut_available = true
			coyote_timer = 0.0
			air_jumps_left = 1 if int(Profile.upgrades.get("wings", 0)) > 0 else 0
			air_dashes_left = int(st.air_dash)
			land_timer = 0.0
			Sfx.play("wall_jump", -3.0, randf_range(0.95, 1.05))
			level.fx.burst(global_position + Vector2(0, -24), 4, Color("#bfd2e6"), 120.0, 0.3, 200.0, 3.0, Vector2(-sign(nx), 0.2))
		elif is_on_floor() or coyote_timer > 0.0:
			# drop through a one-way platform
			if Input.is_action_pressed("move_down") and level.is_platform_below(self) and is_on_floor():
				drop_timer = 0.22
				collision_mask = 1
				position.y += 3.0
				jump_buffer = 0.0
				coyote_timer = 0.0
			else:
				velocity.y = JUMP_VEL
				jump_buffer = 0.0
				coyote_timer = 0.0
				jump_cut_available = true
				land_timer = 0.0
				air_dashes_left = int(st.air_dash)
				air_jumps_left = 1 if int(Profile.upgrades.get("wings", 0)) > 0 else 0
				Sfx.play("jump", -4.0, randf_range(0.95, 1.05))
				level.fx.burst(global_position, 4, Color("#9aa6b8"), 90.0, 0.28, 180.0, 3.0, Vector2(0, -0.4))
		elif air_jumps_left > 0:
			velocity.y = DOUBLE_JUMP_VEL
			jump_buffer = 0.0
			air_jumps_left -= 1
			jump_cut_available = true
			wall_lock = 0.0
			Sfx.play("double_jump", -3.0)
			level.fx.ring(global_position + Vector2(0, -22), 6.0, 34.0, Color("#9eeeff"), 0.25, 3.0, 0.8)
			level.fx.burst(global_position + Vector2(0, -6), 6, Color("#9eeeff"), 140.0, 0.35, 120.0, 3.5, Vector2(0, 0.7), 0.7, true)
	# ---- move ----
	was_on_floor = is_on_floor()
	prev_vy = velocity.y
	move_and_slide()
	# landing
	if is_on_floor() and not was_on_floor and prev_vy > 200.0:
		land_timer = 0.10
		air_jumps_left = 1 if int(Profile.upgrades.get("wings", 0)) > 0 else 0
		air_dashes_left = int(st.air_dash)
		if prev_vy > 320.0:
			Sfx.play("land", -8.0, clampf(1.0 - prev_vy * 0.0002, 0.8, 1.05))
			level.fx.burst(global_position, 5, Color("#8d94a8"), 85.0, 0.3, 180.0, 3.0, Vector2(0, -0.5), 1.2)
	if is_on_floor():
		coyote_timer = COYOTE_TIME
		air_dashes_left = int(st.air_dash)
		air_jumps_left = 1 if int(Profile.upgrades.get("wings", 0)) > 0 else 0
		bloodrush_timer = maxf(bloodrush_timer, 0.01)
	# wall contact timer even if not pressing toward it (for wall jump grace)
	if not is_on_floor() and is_on_wall():
		var wn := get_wall_normal()
		if absf(wn.x) > 0.5:
			wall_normal_x = wn.x
			if wall_touch_timer <= 0.0 and wall_lock <= 0.0:
				wall_touch_timer = 0.06
	# ---- ledge grab ----
	if state == ST_NORMAL and not is_on_floor() and velocity.y >= -20.0 and hurt_timer <= 0.0 and special_lock <= 0.0 and wall_lock <= 0.0:
		_check_ledge_grab()
	# ---- bounds / falls ----
	ClampToWorld()
	if global_position.y > float(level.height) * DB.TILE + 120.0:
		if state != ST_DEAD:
			level.player_fell_in_pit(self)


func ClampToWorld() -> void:
	if level == null:
		return
	var min_x := 24.0
	var max_x := float(level.width) * DB.TILE - 24.0
	if global_position.x < min_x:
		global_position.x = min_x
		velocity.x = maxf(velocity.x, 0.0)
	elif global_position.x > max_x:
		global_position.x = max_x
		velocity.x = minf(velocity.x, 0.0)


# ===========================================================================
# DASH
# ===========================================================================
func _try_dash(dir_x: float) -> bool:
	if dash_cd > 0.0 or state != ST_NORMAL or special_lock > 0.0 or heavy_charging:
		return false
	if not is_on_floor() and air_dashes_left <= 0:
		return false
	var grounded: bool = is_on_floor()
	var d := Vector2(facing, 0.0)
	var ix := Input.get_axis("move_left", "move_right")
	var iy := Input.get_axis("move_up", "move_down")
	if grounded:
		# on the floor the dash is a roll: horizontal only, tucked low to the ground
		var rd: float = dir_x if absf(dir_x) > 0.15 else float(facing)
		d = Vector2(signf(rd), 0.0)
	else:
		if absf(ix) > 0.2 or absf(iy) > 0.2:
			d = Vector2(ix, iy).normalized()
	if d.length() < 0.1:
		d = Vector2(facing, 0.0)
	if absf(d.x) > 0.2:
		facing = 1 if d.x > 0.0 else -1
	if not grounded:
		air_dashes_left -= 1
	dash_dir = d
	dash_is_roll = grounded
	dash_total = ROLL_TIME if grounded else DASH_TIME
	dash_timer = dash_total
	dash_cd = DASH_COOLDOWN * float(st.dash_cd_mult)
	state = ST_DASH
	dash_is_special = false
	dash_can_attack = true
	dash_hit_ids.clear()
	dash_damage = 28.0 * float(st.damage_mult)
	dash_info_mods = []
	invuln = maxf(invuln, dash_total + 0.06)
	velocity = Vector2.ZERO
	roll_angle = 0.0
	attack_kind = ""
	heavy_charging = false
	parry_timer = 0.0
	if grounded:
		Sfx.play("dash", -3.0, randf_range(0.78, 0.86))
		level.fx.burst(global_position + Vector2(0, -5), 5, Color("#c8b894"), 70.0, 0.3, 90.0, 3.6, Vector2(-d.x, -0.35), 0.6)
		level.fx.ring(global_position + Vector2(0, -8), 8.0, 30.0, Color(0.85, 0.78, 0.62, 0.55), 0.18, 2.5, 0.6)
	else:
		Sfx.play("dash", -4.0, randf_range(0.95, 1.06))
		level.fx.ring(global_position + Vector2(0, -24), 8.0, 40.0, Color("#bfd2e6"), 0.2, 3.0, 0.7)
	return true


func _dash_physics(delta: float) -> void:
	dash_timer -= delta
	# roll cancels into a jump for a fluid hop out of the tumble
	if dash_is_roll and not dash_is_special and Input.is_action_just_pressed("jump"):
		dash_is_roll = false
		state = ST_NORMAL
		jump_buffer = 0.0
		land_timer = 0.0
		velocity = Vector2(dash_dir.x * RUN_SPEED * 0.95, JUMP_VEL)
		jump_cut_available = true
		Sfx.play("jump", -5.0, 1.05)
		return
	# dash cancel into attacks
	if dash_can_attack and Input.is_action_just_pressed("attack"):
		dash_can_attack = false
		state = ST_NORMAL
		dash_is_roll = false
		velocity = dash_dir * 300.0
		if absf(dash_dir.x) > 0.2:
			facing = 1 if dash_dir.x > 0.0 else -1
		_start_light_attack(1.15)
		return
	if dash_can_attack and Input.is_action_just_pressed("heavy") and not dash_is_special:
		dash_can_attack = false
		state = ST_NORMAL
		dash_is_roll = false
		velocity = dash_dir * 280.0
		if absf(dash_dir.x) > 0.2:
			facing = 1 if dash_dir.x > 0.0 else -1
		_start_heavy_attack(0.0, 1.12)
		return
	if dash_is_roll and not dash_is_special:
		# grounded tumble along the floor, with gravity if it rolls off a ledge
		roll_angle += (ROLL_SPEED / 13.0) * delta * float(facing)
		var vy: float = velocity.y
		if not is_on_floor():
			vy = minf(vy + GRAVITY * delta, MAX_FALL)
		else:
			vy = 0.0
		velocity = Vector2(dash_dir.x * ROLL_SPEED, vy)
	else:
		velocity = dash_dir * (DASH_SPEED if not dash_is_special else 920.0)
	move_and_slide()
	dash_trail -= delta
	if dash_trail <= 0.0:
		if dash_is_roll and not dash_is_special:
			dash_trail = 0.045
			level.fx.burst(global_position + Vector2(-dash_dir.x * 9.0, -5.0), 2, Color("#c8b894"), 55.0, 0.32, 55.0, 3.4, Vector2(-dash_dir.x, -0.3), 0.5)
			level.fx.ring(global_position + Vector2(0, -7), 5.0, 20.0, Color(0.85, 0.78, 0.62, 0.4), 0.2, 2.0, 0.5)
		else:
			dash_trail = 0.025
			var col := Color("#bfd2e6") if not dash_is_special else Color("#ffb066")
			level.fx.burst(global_position + Vector2(0, -24), 1, col, 20.0, 0.26, 0.0, 5.0, Vector2(-dash_dir.x, -dash_dir.y), 0.3)
	# stormdash / special dash damage
	if dash_is_special:
		_dash_special_damage()
	elif Profile.has_boon("stormdash"):
		for e in level.enemies:
			if is_instance_valid(e) and e.alive and not dash_hit_ids.has(e.get_instance_id()):
				var ec: Vector2 = e.position + Vector2(0, -e.hurt_height * 0.5)
				if ec.distance_to(global_position + Vector2(0, -26)) < 34.0 + e.hurt_radius:
					dash_hit_ids[e.get_instance_id()] = true
					e.take_damage(dash_damage, {"source": self, "source_pos": global_position, "crit": false, "mods": get_inst_mods(), "knockback": dash_dir * 180.0, "heavy": false, "charged": false, "guard_break": false})
					level.fx.burst(ec, 5, Color("#9eeeff"), 130.0, 0.3, 0.0, 4.0)
	# end of dash
	if dash_timer <= 0.0:
		state = ST_NORMAL
		if dash_is_roll and not dash_is_special:
			velocity = Vector2(dash_dir.x * RUN_SPEED, minf(velocity.y, 0.0))
		else:
			velocity = dash_dir * RUN_SPEED * 0.78
		dash_is_roll = false
		if dash_is_special:
			dash_is_special = false
			velocity *= 0.6
	if is_on_wall() and dash_timer < dash_total - 0.04:
		dash_timer = 0.0
		velocity.x = 0.0


func _dash_special_damage() -> void:
	var dmg := float(special_data.get("dmg", dash_damage))
	var crit: bool = bool(special_data.get("crit", false))
	var mods: Array = special_data.get("mods", [])
	var color: Color = special_data.get("color", Color("#ffb066"))
	var center: Vector2 = global_position + Vector2(0, -26)
	for e in level.enemies:
		if not is_instance_valid(e) or not e.alive:
			continue
		if dash_hit_ids.has(e.get_instance_id()):
			continue
		var ec: Vector2 = e.position + Vector2(0, -e.hurt_height * 0.5)
		if ec.distance_to(center) < 38.0 + e.hurt_radius:
			dash_hit_ids[e.get_instance_id()] = true
			var kb := dash_dir * (220.0 if not crit else 300.0)
			var res: Dictionary = e.take_damage(dmg * (float(st.crit_damage) if crit else 1.0), {"source": self, "source_pos": center, "crit": crit, "mods": mods, "knockback": kb, "heavy": true, "charged": true, "guard_break": true, "pass_backstab": true})
			if not res.get("blocked", false):
				_register_hit_success(1, false)
			level.fx.slash(center, facing, -80.0, 80.0, 78.0, color, 0.16, "arc", 7.0)
			level.fx.burst(ec, 6, color, 150.0, 0.35, 80.0, 4.0, dash_dir, 0.9, true)


# ===========================================================================
# LADDER / LEDGE
# ===========================================================================
func _enter_ladder(lr: Rect2) -> void:
	state = ST_LADDER
	ladder_rect = lr
	velocity = Vector2.ZERO
	attack_kind = ""
	heavy_charging = false
	special_lock = 0.0
	parry_timer = 0.0
	jump_buffer = 0.0


func _ladder_physics(delta: float) -> void:
	if Input.is_action_just_pressed("jump"):
		state = ST_NORMAL
		ladder_cooldown = 0.22
		velocity = Vector2(Input.get_axis("move_left", "move_right") * 220.0, -450.0)
		jump_cut_available = true
		air_jumps_left = 1 if int(Profile.upgrades.get("wings", 0)) > 0 else 0
		return
	var ix := Input.get_axis("move_left", "move_right")
	if absf(ix) > 0.6:
		state = ST_NORMAL
		ladder_cooldown = 0.18
		velocity = Vector2(ix * RUN_SPEED * 0.8, 0.0)
		return
	var climb := Input.get_axis("move_up", "move_down")
	var cx: float = ladder_rect.position.x + ladder_rect.size.x * 0.5
	global_position.x = move_toward(global_position.x, cx, 260.0 * delta)
	global_position.y += climb * 168.0 * delta
	velocity = Vector2.ZERO
	# leave if we climbed off the ladder
	var probe: Vector2 = global_position + Vector2(0, -20)
	if not ladder_rect.grow(4.0).has_point(probe) and climb != 0.0:
		state = ST_NORMAL
		ladder_cooldown = 0.16
		velocity.y = climb * 80.0
	# prevent climbing through solid ceiling: if head cell is solid, stop
	if climb < 0.0 and level.is_solid_px(global_position.x, global_position.y - 48.0):
		global_position.y += 3.0
	ClampToWorld()


func _check_ledge_grab() -> void:
	# Falling close to a solid ledge top: hands near the top surface and free space above it.
	if velocity.y < -30.0:
		return
	var hand_y := global_position.y - 40.0
	var ty := int(floor((hand_y + 2.0) / DB.TILE))
	if ty <= 0 or ty >= level.height - 1:
		return
	var ledge_top := float(ty * DB.TILE)
	if absf(hand_y - ledge_top) > 16.0:
		return
	for side in [facing, -facing]:
		var tx := int(floor((global_position.x + float(side) * 15.0) / DB.TILE))
		if tx <= 0 or tx >= level.width - 1:
			continue
		if not level.is_solid(tx, ty) or level.is_solid(tx, ty - 1) or level.is_solid(tx, ty - 2):
			continue
		# don't grab if our head would be inside a solid tile next to the wall
		var head_tx := int(floor((global_position.x + float(side) * 12.0) / DB.TILE))
		var head_ty := int(floor((global_position.y - 42.0) / DB.TILE))
		if level.is_solid(head_tx, head_ty) and not level.is_solid(tx, ty - 1):
			pass
		state = ST_LEDGE
		ledge_tx = tx
		ledge_ty = ty
		velocity = Vector2.ZERO
		facing = side
		global_position.x = float(tx * DB.TILE) - float(side) * 12.0
		global_position.y = ledge_top + 42.0
		attack_kind = ""
		heavy_charging = false
		special_lock = 0.0
		Sfx.play("ledge_grab", -6.0)
		level.fx.burst(global_position + Vector2(float(side) * 8.0, -40.0), 3, Color("#c7d0e2"), 70.0, 0.25, 200.0, 3.0)
		return


func _ledge_physics(delta: float) -> void:
	if Input.is_action_just_pressed("jump") or Input.is_action_just_pressed("move_up"):
		# climb up onto the ledge
		state = ST_NORMAL
		global_position = Vector2(float(ledge_tx * DB.TILE) - float(facing) * 14.0, float(ledge_ty * DB.TILE) - 1.0)
		velocity = Vector2(0.0, -120.0)
		land_timer = 0.0
		air_jumps_left = 1 if int(Profile.upgrades.get("wings", 0)) > 0 else 0
		Sfx.play("jump", -8.0, 1.1)
		return
	if Input.is_action_just_pressed("move_down") or Input.is_action_just_pressed("dash"):
		state = ST_NORMAL
		velocity = Vector2(-facing * 80.0, 40.0)
		ladder_cooldown = 0.25
	elif Input.get_axis("move_left", "move_right") * float(-facing) > 0.6:
		# let go and move away
		state = ST_NORMAL
		velocity = Vector2(Input.get_axis("move_left", "move_right") * 140.0, 0.0)
	velocity = Vector2.ZERO


# ===========================================================================
# ATTACK INPUT / ANIMATION STATE
# ===========================================================================
func _update_attack(delta: float) -> void:
	if attack_kind == "":
		if heavy_charging:
			charge_time = minf(charge_time + delta, float(get_weapon_def().get("charge_max", 0.9)))
		return
	attack_elapsed += delta
	if attack_kind == "heavy_charge":
		charge_time = minf(charge_time + delta, float(get_weapon_def().get("charge_max", 0.9)))
		return
	# chain buffered attacks at ~55% through the current swing
	if attack_buffer != "" and attack_elapsed >= attack_dur * 0.52 and special_lock <= 0.0 and attack_kind != "special":
		var nxt := attack_buffer
		attack_buffer = ""
		buffer_timer = 0.0
		if nxt == "light":
			_start_light_attack()
		elif nxt == "heavy":
			if Input.is_action_pressed("heavy"):
				_start_heavy_charge()
			else:
				_start_heavy_attack(0.0)
		return
	if attack_elapsed >= attack_dur and attack_kind != "special":
		attack_kind = ""
		attack_elapsed = 0.0
		if attack_buffer != "" and special_lock <= 0.0:
			var nxt2 := attack_buffer
			attack_buffer = ""
			buffer_timer = 0.0
			if nxt2 == "light":
				_start_light_attack()
			elif nxt2 == "heavy":
				if Input.is_action_pressed("heavy"):
					_start_heavy_charge()
				else:
					_start_heavy_attack(0.0)


func _request_attack(kind: String) -> void:
	if state != ST_NORMAL or special_lock > 0.0:
		return
	if heavy_charging:
		return
	if attack_kind != "":
		if attack_kind == "special":
			return
		# buffer the next attack
		attack_buffer = kind
		buffer_timer = 0.35
		if attack_elapsed >= attack_dur * 0.52:
			if kind == "light":
				_start_light_attack()
			else:
				# heavy request while swinging: start holding to charge for after
				attack_buffer = "heavy"
		return
	if kind == "light":
		_start_light_attack()
	else:
		# heavy press when idle starts charging
		_start_heavy_charge()


func _request_heavy_press() -> void:
	if state != ST_NORMAL or special_lock > 0.0 or heavy_charging:
		return
	if attack_kind != "":
		attack_buffer = "heavy"
		buffer_timer = 0.45
		return
	_start_heavy_charge()


func _start_heavy_charge() -> void:
	heavy_charging = true
	charge_time = 0.0
	attack_kind = "heavy_charge"
	attack_elapsed = 0.0
	attack_dur = 1.0
	Sfx.play_var("enemy_telegraph", 0.9, 1.1, -10.0)


func _release_heavy() -> void:
	if not heavy_charging:
		return
	heavy_charging = false
	var ratio: float = clampf(charge_time / maxf(float(get_weapon_def().get("charge_max", 0.9)), 0.05), 0.0, 1.0)
	attack_kind = ""
	_start_heavy_attack(ratio)


func _active_combo_speed() -> float:
	return float(st.attack_speed)


func _start_light_attack(mult_bonus: float = 1.0) -> void:
	if state != ST_NORMAL or special_lock > 0.0:
		return
	var w := get_weapon_def()
	var inst := get_weapon()
	var wst := get_weapon_stats()
	if w.type == "melee":
		if combo_window <= 0.0:
			combo_idx = 0
		var step_idx: int = combo_idx % w.combo.size()
		combo_idx = (step_idx + 1) % w.combo.size()
		combo_window = 0.72
		var step: Dictionary = w.combo[step_idx]
		var dur: float = float(step.dur) / _active_combo_speed()
		attack_kind = "light"
		attack_elapsed = 0.0
		attack_dur = dur
		attack_step_idx = step_idx
		attack_data = step
		# face attack direction (input or nearest enemy if no input)
		var ix := Input.get_axis("move_left", "move_right")
		if absf(ix) > 0.2:
			facing = 1 if ix > 0.0 else -1
		elif level.nearest_enemy(global_position + Vector2(0, -28), 160.0) != null and absf(aim_dir.x) > 0.1:
			facing = 1 if aim_dir.x > 0.0 else -1
		Sfx.play_var(w.sfx, 0.95, 1.06, -3.0)
		_resolve_melee_step(step, w, inst, wst, false, 0.0, mult_bonus, false)
		# combo ender polish
		if step_idx == w.combo.size() - 1 and w.combo.size() >= 3:
			level.fx.burst(global_position + Vector2(0, -26), 4, w.get("special_color", Color("#ffe0a8")), 110.0, 0.3, 60.0, 4.0, Vector2(facing, 0), 1.0, true)
	else:
		if attack_cooldown > 0.0:
			return
		var interval: float = wst.interval
		attack_kind = "light"
		attack_elapsed = 0.0
		attack_dur = clampf(interval * 0.62, 0.14, 0.34)
		attack_cooldown = interval
		facing = 1 if aim_dir.x >= 0.0 else -1 if aim_dir.x < -0.05 else facing
		Sfx.play_var(w.sfx, 0.95, 1.06, -3.0)
		_fire_ranged(w, inst, wst, false, 0.0, mult_bonus, w.shot, 0)


func _start_heavy_attack(charge_ratio: float, mult_bonus: float = 1.0) -> void:
	var w := get_weapon_def()
	var inst := get_weapon()
	var wst := get_weapon_stats()
	if w.type == "melee":
		var dur: float = float(w.heavy_dur) * (1.08 - 0.14 * charge_ratio) / _active_combo_speed()
		attack_kind = "heavy"
		attack_elapsed = 0.0
		attack_dur = dur
		attack_step_idx = -1
		var ix := Input.get_axis("move_left", "move_right")
		if absf(ix) > 0.2:
			facing = 1 if ix > 0.0 else -1
		Sfx.play_var(w.sfx, 0.78, 0.9, 0.0)
		if charge_ratio > 0.5:
			level.fx.popup(global_position + Vector2(0, -78), "CHARGED", Color("#ffd36b"), 16, 0.6)
		_resolve_heavy_melee(w, inst, wst, charge_ratio, mult_bonus)
	else:
		var interval: float = wst.interval * 1.15
		attack_kind = "heavy"
		attack_elapsed = 0.0
		attack_dur = clampf(interval * 0.65, 0.2, 0.42)
		attack_cooldown = interval
		facing = 1 if aim_dir.x >= 0.0 else facing
		Sfx.play_var(w.sfx, 0.8, 0.95, 0.0)
		_fire_ranged(w, inst, wst, true, charge_ratio, mult_bonus, w.shot, 0)


func _resolve_melee_step(step: Dictionary, w: Dictionary, inst: Dictionary, wst: Dictionary, heavy: bool, charge_ratio: float, mult_bonus: float, charged: bool = false) -> int:
	var step_mult: float = float(step.get("mult", 1.0))
	var base: float = float(wst.dmg) * float(st.damage_mult) * step_mult * mult_bonus
	var crit_chance: float = clampf(float(wst.crit) + float(st.crit_bonus) + (0.14 if "critical" in inst.mods else 0.0), 0.0, 0.9)
	var is_crit: bool = randf() < crit_chance
	var reach: float = float(w.range) * float(step.get("reach", 1.0))
	var arc: Array = step.get("arc", [-70.0, 60.0])
	var shape: String = str(step.get("shape", "arc"))
	var lunge: float = float(step.get("lunge", 0.0))
	# lunge impulse
	if lunge > 0.0:
		velocity.x = float(facing) * clampf(lunge / maxf(float(step.dur), 0.1) * 2.2, 0.0, 380.0)
	# passives
	var passive: String = str(w.get("passive", ""))
	if passive == "bloodrush" and bloodrush_stacks > 0:
		base *= 1.0 + 0.05 * float(bloodrush_stacks)
	# FX
	var color: Color = w.get("special_color", Color("#d7e4fb"))
	var fx_kind: String = str(step.get("fx", "slash"))
	if w.type == "melee":
		level.fx.slash(global_position + Vector2(0, -28), facing, float(arc[0]), float(arc[1]), reach, color, 0.18, fx_kind, 6.0 if shape != "thrust" else 8.0)
		if "mods" in inst and "explosive" in inst.mods:
			pass
	# hit scan
	if level != null and level.has_method("try_break_at"):
		level.try_break_at(global_position + Vector2(0.0, -28.0), facing, reach, heavy)
	var hits: Array = _scan_arc(arc, reach, shape)
	var landed := 0
	var total_dmg := 0.0
	for e in hits:
		if not is_instance_valid(e) or not e.alive:
			continue
		var res: Dictionary = _hit_enemy(e, base, is_crit, heavy, charged, passive == "backstab", float(w.kb) * float(step.get("kb_mult", 1.0)), str(step.get("armor_break", "")), float(step.get("launch", 0.0)), false)
		if res.get("hit", false):
			landed += 1
			total_dmg += float(res.get("dealt", 0.0))
	# spawned projectiles / waves
	var spawn_id: String = str(step.get("spawn", ""))
	if spawn_id != "":
		_spawn_attack_wave(spawn_id, w, wst, base * 0.55, is_crit)
	# secondary effects
	if passive == "bloodrush" and landed > 0:
		bloodrush_stacks = mini(bloodrush_stacks + 1, 10)
		bloodrush_timer = 4.0
	# hit-stop & feel
	if landed > 0:
		_on_melee_connected(w, is_crit, heavy, total_dmg, landed)
	else:
		level.fx.burst(global_position + Vector2(facing * reach * 0.55, -26), 2, color, 60.0, 0.22, 0.0, 3.0, Vector2(facing, 0), 0.6)
	return landed


func _resolve_heavy_melee(w: Dictionary, inst: Dictionary, wst: Dictionary, charge_ratio: float, mult_bonus: float) -> int:
	var mult: float = float(w.get("heavy_mult", 1.65)) * (1.0 + 0.55 * charge_ratio) * mult_bonus
	var base: float = float(wst.dmg) * float(st.damage_mult) * mult
	var crit_chance: float = clampf(float(wst.crit) + float(st.crit_bonus) + (0.14 if "critical" in inst.mods else 0.0), 0.0, 0.9)
	var is_crit: bool = randf() < crit_chance
	var arc: Array = w.get("heavy_arc", [-115.0, 85.0])
	var shape: String = str(w.get("heavy_shape", "arc"))
	var reach: float = float(w.range) * (1.14 if shape != "thrust" else 1.22) + (10.0 if charge_ratio > 0.5 else 0.0)
	var lunge: float = float(w.get("heavy_lunge", 14.0))
	if lunge > 0.0:
		velocity.x = float(facing) * clampf(lunge / maxf(float(w.heavy_dur), 0.1) * 2.0, 0.0, 330.0)
	var color: Color = w.get("heavy_color", w.get("special_color", Color("#ffd36b")))
	level.fx.slash(global_position + Vector2(0, -28), facing, float(arc[0]), float(arc[1]), reach, color, 0.24, shape, 10.0)
	if charge_ratio > 0.35:
		level.fx.ring(global_position + Vector2(0, -26), 10.0, reach * 0.9, color, 0.28, 4.0, 0.8)
	if level != null and level.has_method("try_break_at"):
		level.try_break_at(global_position + Vector2(0.0, -28.0), facing, reach, true)
	var hits: Array = _scan_arc(arc, reach, shape)
	var landed := 0
	var total_dmg := 0.0
	var executed_any := false
	for e in hits:
		if not is_instance_valid(e) or not e.alive:
			continue
		# finishing attacks on weakened, staggered non-boss enemies
		if not e.is_boss and e.can_be_executed() and not executed_any:
			var d: float = e.position.distance_to(global_position)
			if d <= reach + 30.0:
				e.execute_finisher(self)
				executed_any = true
				landed += 1
				total_dmg += 40.0
				level.fx.popup(e.position + Vector2(0, -e.hurt_height - 34.0), "FINISHED", Color("#ffd36b"), 22, 1.0)
				_register_hit_success(2, true)
				heal(3.0)
				Sfx.play("hit_finish", 0.0, 0.95)
				level.add_camera_shake(7.0)
				level.hitstop(0.09)
				continue
		var res: Dictionary = _hit_enemy(e, base, is_crit, true, charge_ratio > 0.35, false, float(w.kb) * float(w.get("heavy_kb", 1.45)), "", 0.0, true)
		if res.get("hit", false):
			landed += 1
			total_dmg += float(res.get("dealt", 0.0))
	# heavy-spawned projectiles (crescent waves)
	if w.has("heavy_projectile"):
		_spawn_attack_wave(str(w.heavy_projectile), w, wst, base * 0.6, is_crit)
	if charge_ratio > 0.5 and w.type == "melee":
		level.add_camera_shake(5.0)
	if landed > 0:
		_on_melee_connected(w, is_crit, true, total_dmg, landed)
		level.hitstop(0.07 + 0.03 * charge_ratio if Cfg.hitstop else 0.0)
	return landed


func _scan_arc(arc: Array, reach: float, shape: String) -> Array:
	var out: Array = []
	var center: Vector2 = global_position + Vector2(0, -28)
	var dirv := Vector2(facing, 0.0)
	var a0: float = float(arc[0])
	var a1: float = float(arc[1])
	var half: float = deg_to_rad(maxf(absf(a0), absf(a1)))
	var cos_half: float = cos(minf(half, deg_to_rad(160.0))) - 0.08
	for e in level.enemies:
		if not is_instance_valid(e) or not e.alive:
			continue
		var ec: Vector2 = e.position + Vector2(0, -e.hurt_height * 0.55)
		var rel: Vector2 = ec - center
		var dist: float = rel.length()
		var hr: float = float(e.hurt_radius)
		if shape == "spin":
			if dist <= reach + hr * 0.8:
				out.append(e)
		elif shape == "thrust":
			var proj: float = rel.dot(dirv)
			var perp: float = absf(rel.cross(dirv))
			if proj >= -10.0 and proj <= reach + hr * 0.6 and perp <= 26.0 + hr * 0.6:
				out.append(e)
		else:
			if dist <= reach + hr * 0.85 and (dist < 22.0 or dirv.dot(rel / dist) >= cos_half):
				out.append(e)
	return out


func _hit_enemy(e, base_dmg: float, is_crit: bool, heavy: bool, charged: bool, backstab: bool, kb: float, step_armor_break: String = "", launch: float = 0.0, guard_break: bool = false) -> Dictionary:
	if not is_instance_valid(e) or not e.alive:
		return {"hit": false}
	var dmg: float = base_dmg
	var crit_flag: bool = is_crit
	var w := get_weapon_def()
	# backstab bonus for Twin Ashes: the enemy is facing away from us
	if backstab:
		# enemy faces away from us when its facing matches direction from player to enemy
		if int(sign(e.position.x - global_position.x)) == int(e.facing):
			dmg *= 1.25
			crit_flag = true
	var crit_mult: float = float(st.crit_damage) + (0.20 if "critical" in get_inst_mods() else 0.0)
	if crit_flag:
		dmg *= crit_mult
	# executioner boon
	if Profile.has_boon("executioner") and (e.is_staggered() or e.is_weakened()):
		dmg *= 1.25
	# combo bonus
	dmg *= combo_bonus()
	var mods := get_inst_mods()
	if step_armor_break != "":
		mods = mods.duplicate()
		if not "armorbreaking" in mods:
			mods.append("armorbreaking")
	if "critical" in mods:
		pass
	var kb_vec := Vector2(facing, 0.0) * kb * (1.55 if "knockback" in mods else 1.0)
	if launch > 0.0:
		kb_vec = Vector2(facing * 0.5, -1.0).normalized() * launch
	var info := {
		"source": self, "source_pos": global_position + Vector2(0, -28), "crit": crit_flag, "mods": mods,
		"knockback": kb_vec, "heavy": heavy, "charged": charged, "guard_break": guard_break or ("armorbreaking" in mods),
		"element": "physical", "stagger_mult": 1.35 if heavy else 1.0, "armor_break_time": 6.0 if step_armor_break != "" else 0.0,
	}
	var hp_before: float = e.hp
	var res: Dictionary = e.take_damage(dmg, info)
	if res.get("blocked", false):
		if not guard_break:
			# pips off the guard: small feedback but no combo/ult gain
			level.fx.burst(e.position + Vector2(0, -e.hurt_height * 0.55), 4, Color("#ffe0a8"), 130.0, 0.25, 100.0, 3.0, Vector2(-facing, -0.2))
			Sfx.play_var("shield_block", 0.95, 1.1, -4.0)
			return {"hit": false, "blocked": true, "dealt": 0.0, "killed": false}
	if res.get("hit", false):
		# register weapon-side effects (explosive, lifesteal, boons)
		register_hit_effect(e.position + Vector2(0, -e.hurt_height * 0.5), float(res.get("dealt", 0.0)), crit_flag, res.get("killed", false))
		# Blood Rush special stacks handled by caller
		if Profile.has_boon("vampiric_special") and special_lock > 0.0:
			heal(3.0)
	return res


func _on_melee_connected(w: Dictionary, is_crit: bool, heavy: bool, _total_dmg: float, landed: int) -> void:
	_register_hit_success(landed, heavy)
	Sfx.play_var("hit_heavy" if heavy else ("hit_crit" if is_crit else "hit_light"), 0.94, 1.08, -2.0)
	if is_crit:
		Sfx.play("hit_crit", -5.0, 1.15)
	level.add_camera_shake(4.5 if heavy else (2.5 if is_crit else 1.4))
	if Cfg.hitstop:
		level.hitstop(0.055 if heavy else (0.035 if is_crit else 0.022))
	last_attack_hit_count = landed


func _register_hit_success(hits: int, heavy: bool) -> void:
	if hits <= 0:
		return
	combo_count += hits
	combo_timer = 4.6 if Profile.has_boon("combo_master") else 3.2
	if combo_count > int(Profile.stats.get("best_combo", 0)):
		Profile.stats["best_combo"] = combo_count
	add_ult(2.2 * hits + (1.2 if heavy else 0.0))
	# parry / other callbacks none


func combo_bonus() -> float:
	if combo_count <= 1:
		return 1.0
	var per: float = 0.005 * (2.0 if Profile.has_boon("combo_master") else 1.0)
	return 1.0 + minf(float(combo_count - 1) * per, 0.25)


func register_hit_effect(pos: Vector2, dmg: float, _crit: bool, killed: bool) -> void:
	var mods := get_inst_mods()
	if "explosive" in mods:
		explosive_counter += 1
		if explosive_counter >= 3:
			explosive_counter = 0
			_trigger_explosive(pos, maxf(22.0, dmg * 0.55))
	if "lifestealing" in mods:
		heal(1.0 + (1.0 if _crit else 0.0))
	if killed and float(st.lifesteal_kill) > 0.0:
		heal(float(st.lifesteal_kill))
	if killed:
		add_ult(3.0)
		Profile.stats["kills"] = int(Profile.stats.get("kills", 0)) + 1


func _trigger_explosive(pos: Vector2, dmg: float) -> void:
	level.fx.explosion(pos, 66.0, Color("#ffb347"))
	Sfx.play_var("explosion", 0.95, 1.15, -6.0)
	for e in level.enemies:
		if is_instance_valid(e) and e.alive:
			var ec: Vector2 = e.position + Vector2(0, -e.hurt_height * 0.5)
			if ec.distance_to(pos) <= 66.0 + e.hurt_radius * 0.5:
				e.take_damage(dmg, {"source": self, "source_pos": pos, "crit": false, "mods": ["burning"], "knockback": (ec - pos).normalized() * 150.0, "heavy": true, "charged": false, "guard_break": false, "secondary": true})


func _spawn_attack_wave(id: String, w: Dictionary, wst: Dictionary, dmg: float, is_crit: bool) -> void:
	var center: Vector2 = global_position + Vector2(0, -28)
	var mods := get_inst_mods()
	var col: Color = w.get("special_color", Color("#ffb066"))
	match id:
		"cinder_wave":
			level.spawn_projectile({"kind": "wave", "team": "player", "pos": center + Vector2(facing * 28.0, 0), "dir": Vector2(facing, 0), "speed": 640.0, "damage": dmg, "radius": 16.0, "ttl": 0.52, "pierce": 2, "color": Color("#ff9a45"), "crit": is_crit, "crit_mult": float(st.crit_damage), "mods": mods + ["burning"], "source": self, "source_weapon": w, "knockback": 120.0, "element": "fire"})
		"mini_quake":
			_quake_at(center + Vector2(facing * 54.0, 22.0), 60.0, dmg, 220.0, 1.0, col)
		"pike_bolt":
			_beam_damage(center + Vector2(facing * 26.0, 0), Vector2(facing, 0), 230.0, dmg, 22.0, col, 0.8, "shocking")
		"moon_wave":
			level.spawn_projectile({"kind": "wave", "team": "player", "pos": center + Vector2(facing * 26.0, 0), "dir": Vector2(facing, 0), "speed": 680.0, "damage": dmg, "radius": 20.0, "ttl": 0.72, "pierce": 5, "color": Color("#cfe2ff"), "crit": is_crit, "crit_mult": float(st.crit_damage), "mods": mods, "source": self, "source_weapon": w, "knockback": 110.0, "element": "ice"})


func _quake_at(pos: Vector2, radius: float, dmg: float, kb_force: float, stagger_mult: float, color: Color, guard_break: bool = false) -> void:
	level.fx.ring(pos, 12.0, radius, color, 0.32, 5.0, 0.9, true)
	level.fx.burst(pos, 10, color, 180.0, 0.4, 260.0, 4.0, Vector2(0, -0.6), 1.4)
	level.add_camera_shake(3.5)
	for e in level.enemies:
		if not is_instance_valid(e) or not e.alive:
			continue
		var ec: Vector2 = e.position + Vector2(0, -e.hurt_height * 0.5)
		var ep: Vector2 = e.position
		# measure against the blast point with a little vertical tolerance
		var ddx: float = absf(ec.x - pos.x)
		var ddy: float = absf((e.position.y - 6.0) - pos.y)
		if ddx <= radius + e.hurt_radius * 0.5 and ddy <= 80.0:
			e.take_damage(dmg * combo_bonus(), {"source": self, "source_pos": pos, "crit": false, "mods": get_inst_mods(), "knockback": Vector2(sign(e.position.x - pos.x + 0.01), -0.55).normalized() * kb_force, "heavy": true, "charged": false, "guard_break": guard_break, "stagger_mult": stagger_mult, "element": "physical"})


func _beam_damage(a: Vector2, dir: Vector2, length: float, dmg: float, half_width: float, color: Color, stagger_mult: float = 1.0, extra_mod: String = "") -> void:
	var b: Vector2 = a + dir * length
	level.fx.beam(a, b, color, 8.0, 0.24)
	for e in level.enemies:
		if not is_instance_valid(e) or not e.alive:
			continue
		var ec: Vector2 = e.position + Vector2(0, -e.hurt_height * 0.5)
		var rel: Vector2 = ec - a
		var proj: float = rel.dot(dir)
		var perp: float = absf(rel.cross(dir))
		if proj >= -8.0 and proj <= length + 12.0 and perp <= half_width + e.hurt_radius * 0.6:
			var mods := get_inst_mods()
			if extra_mod != "" and not extra_mod in mods:
				mods.append(extra_mod)
			e.take_damage(dmg * combo_bonus(), {"source": self, "source_pos": a, "crit": false, "mods": mods, "knockback": dir * 140.0, "heavy": false, "charged": false, "guard_break": false, "stagger_mult": stagger_mult, "element": "holy"})


func _fire_ranged(w: Dictionary, inst: Dictionary, wst: Dictionary, heavy: bool, charge_ratio: float, mult_bonus: float, shot: Dictionary, aim_offset: float = 0.0) -> void:
	var center: Vector2 = global_position + Vector2(0, -30)
	var aim: Vector2 = aim_dir
	if absf(aim.x) > 0.05:
		facing = 1 if aim.x > 0.0 else -1
	aim = aim.rotated(aim_offset)
	var count: int = int(shot.get("count", 1))
	var spread: float = float(shot.get("spread", 0.0))
	var pierce: int = int(shot.get("pierce", 0))
	var speed: float = float(shot.get("speed", 500.0))
	var radius: float = float(shot.get("radius", 8.0))
	var ttl: float = float(shot.get("lifetime", 1.2))
	var explode: float = float(shot.get("explode", 0.0))
	var homing: float = float(shot.get("homing", 0.0))
	var gravity: float = float(shot.get("gravity", 0.0))
	var color: Color = w.get("special_color", shot.get("color", Color("#ffe0a8")))
	var kind: String = str(shot.kind)
	var dmg: float = float(wst.dmg) * float(st.damage_mult) * mult_bonus
	var mods := get_inst_mods()
	if heavy:
		dmg *= float(w.get("heavy_mult", 1.65)) * (1.0 + 0.55 * charge_ratio)
		if w.has("heavy_pierce"):
			pierce = int(w.heavy_pierce)
		if w.has("heavy_speed"):
			speed = float(w.heavy_speed)
		if w.has("heavy_explode"):
			explode = float(w.heavy_explode)
		# heavy charged variants
		var hs: int = int(w.get("heavy_shots", 0))
		if hs > 0 and w.id != "flame_launcher":
			count = hs
			spread = float(w.get("heavy_spread", spread))
		elif w.id == "flame_launcher":
			count = 8
			spread = 0.26
			dmg *= 0.72
		elif w.id == "ashen_bow":
			pass
	# Flame launcher heavy count should not multiply by heavy mult and count simultaneously? it's fine.
	# extra fan distribution
	for i in range(count):
		var ang := 0.0
		if count > 1:
			ang = lerpf(-spread, spread, float(i) / float(count - 1)) if spread > 0.0 else 0.0
		if kind in ["arrow"] and count == 1 and not heavy:
			ang += randf_range(-0.012, 0.012)
		if count > 1 and kind in ["bolt", "dagger", "flame", "phantom", "fire_bolt", "ice"]:
			ang += randf_range(-0.015, 0.015)
		var dir: Vector2 = aim.rotated(ang)
		var crit_chance: float = clampf(float(wst.crit) + float(st.crit_bonus) + (0.14 if "critical" in mods else 0.0), 0.0, 0.9)
		var is_crit: bool = randf() < crit_chance
		var elem_mods := mods.duplicate()
		var status := str(shot.get("status", ""))
		var status_time := float(shot.get("status_time", 0.0))
		if kind in ["fire_bolt", "fire_orb", "flame", "javelin"] and not "burning" in elem_mods:
			elem_mods.append("burning")
		if kind in ["ice", "frost_orb"] and not "freezing" in elem_mods:
			elem_mods.append("freezing")
		if kind in ["blood"] and not "bleeding" in elem_mods:
			elem_mods.append("bleeding")
		var heal_on: float = float(shot.get("heal_on_hit", 0.0))
		if heavy and w.has("heavy_heal"):
			heal_on = float(w.heavy_heal)
		var cfg := {
			"kind": kind, "team": "player", "pos": center + dir * 20.0, "dir": dir, "speed": speed, "damage": dmg,
			"radius": radius, "ttl": ttl, "pierce": pierce, "explode_radius": explode, "homing": homing, "gravity": gravity,
			"pull": float(shot.get("pull", 0.0)), "color": color, "crit": is_crit, "crit_mult": float(st.crit_damage) + (0.20 if "critical" in mods else 0.0),
			"mods": elem_mods, "raw_mods": elem_mods, "source": self, "source_weapon": w, "knockback": float(w.kb) * (1.4 if heavy else 1.0),
			"heal_on_hit": heal_on, "heavy": heavy, "charged": charge_ratio > 0.35, "rotate_visual": true, "element": str(shot.get("element", "")),
			"explode_mult": 0.85, "stagger_mult": 1.3 if heavy else 1.0, "source_player": self,
		}
		if kind == "lightning":
			_fire_lightning(w, wst, heavy, charge_ratio, dmg, is_crit)
			continue
		if kind == "blood":
			pass
		level.spawn_projectile(cfg)
	# visuals
	var muzzle: Vector2 = center + aim * 28.0
	level.fx.burst(muzzle, 4 if not heavy else 8, color, 130.0, 0.25, 0.0, 3.5, aim, 0.5, true)
	if kind in ["orb", "soul", "fire_orb", "void_orb", "frost_orb"] or heavy:
		level.fx.ring(muzzle, 4.0, 24.0 if not heavy else 42.0, color, 0.22, 3.0, 0.8)
	if heavy:
		level.add_camera_shake(2.8)
	# recoil for heavy weapons
	if w.interval >= 0.55:
		velocity.x -= float(facing) * 40.0


func _fire_lightning(w: Dictionary, wst: Dictionary, heavy: bool, charge_ratio: float, dmg: float, is_crit: bool) -> void:
	var center: Vector2 = global_position + Vector2(0, -30)
	var chains: int = 5 if heavy else int(w.shot.get("chain", 3))
	var visited: Array = []
	var origin: Vector2 = center
	var start = level.nearest_enemy(center, 420.0)
	var mods := get_inst_mods()
	if "shocking" not in mods:
		mods.append("shocking")
	if start == null:
		# bolt toward aim
		_beam_damage(center + aim_dir * 20.0, aim_dir, 260.0, dmg, 36.0, Color("#c9f5ff"), 1.0)
		if Cfg.fx_level() > 0:
			for i in range(6):
				var p: Vector2 = center + aim_dir * (40.0 + i * 36.0) + Vector2(randf_range(-10, 10), randf_range(-14, 14))
				level.fx.burst(p, 2, Color("#c9f5ff"), 60.0, 0.2, 0.0, 3.0)
		Sfx.play("lightning", -4.0)
		return
	var cur = start
	var prev: Vector2 = center
	for c in range(chains):
		if cur == null or not is_instance_valid(cur) or not cur.alive or cur in visited:
			break
		visited.append(cur)
		var target_pos: Vector2 = cur.position + Vector2(0, -cur.hurt_height * 0.55)
		# jagged lightning segments
		_draw_lightning(prev, target_pos, Color("#c9f5ff"))
		var falloff: float = 1.0 - 0.15 * c
		if heavy:
			falloff *= 1.15
		cur.take_damage(dmg * falloff * combo_bonus(), {"source": self, "source_pos": center, "crit": is_crit, "mods": mods, "knockback": Vector2(0, -40), "heavy": heavy, "charged": charge_ratio > 0.35, "guard_break": false, "element": "shock", "stagger_mult": 2.2 if heavy else 1.4})
		level.fx.burst(target_pos, 4, Color("#c9f5ff"), 120.0, 0.25, 0.0, 3.0)
		prev = target_pos
		# find next nearest not visited within 220
		cur = level.nearest_enemy(prev, 220.0, visited + [cur])
	Sfx.play("lightning", -3.0, randf_range(0.95, 1.1))
	if heavy:
		level.add_camera_shake(2.5)
	_register_hit_success(visited.size(), heavy)


func _draw_lightning(a: Vector2, b: Vector2, color: Color) -> void:
	var segs := 6
	var prev := a
	var n := (b - a).normalized()
	var perp := Vector2(-n.y, n.x)
	for i in range(1, segs + 1):
		var t: float = float(i) / float(segs)
		var p: Vector2 = a.lerp(b, t) + perp * randf_range(-16.0, 16.0) * (1.0 if i < segs else 0.0)
		level.fx.beam(prev, p, color, 4.0, 0.22, 0.95)
		prev = p
	level.fx.ring(b, 5.0, 32.0, color, 0.22, 3.0)


# ===========================================================================
# WEAPON SPECIALS
# ===========================================================================
func _try_special() -> void:
	if state != ST_NORMAL or special_lock > 0.0 or attack_kind in ["light", "heavy", "heavy_charge"] or heavy_charging:
		return
	var w := get_weapon_def()
	var inst := get_weapon()
	var uid := str(inst.get("uid", 0))
	if float(special_cds.get(uid, 0.0)) > 0.0:
		Sfx.play_ui("denied")
		return
	if not is_on_floor() and state != ST_NORMAL:
		return
	var cd: float = float(w.special_cd)
	special_cds[uid] = cd * (0.85 if Profile.has_boon("alacrity") else 1.0)
	# reset normal attack state
	attack_kind = "special"
	attack_elapsed = 0.0
	attack_dur = 0.45
	heavy_charging = false
	special_kind = ""
	special_hit_ids.clear()
	special_data.clear()
	special_data["mods"] = get_inst_mods()
	Sfx.play_var(w.sfx, 0.82, 0.95, 0.0)
	level.fx.popup(global_position + Vector2(0, -82), str(w.special_name).to_upper(), w.get("special_color", Color("#ffe0a8")), 17, 0.7)
	var wst := get_weapon_stats()
	var base_dmg: float = float(wst.dmg) * float(st.damage_mult)
	var crit_chance: float = clampf(float(wst.crit) + float(st.crit_bonus) + (0.14 if "critical" in inst.mods else 0.0), 0.0, 0.9)
	var color: Color = w.get("special_color", Color("#ffe0a8"))
	var center: Vector2 = global_position + Vector2(0, -28)
	match w.special:
		"cinder_dash":
			_start_special_dash(Vector2(facing, 0.0), 0.22, base_dmg * 2.3, randf() < crit_chance + 0.1, color)
			special_lock = 0.25
			special_kind = "dash_window"
		"quake_slam":
			_quake_at(global_position + Vector2(facing * 30.0, -4.0), 158.0, base_dmg * 2.4 * combo_bonus(), 320.0, 2.2, color, true)
			level.fx.slash(center, facing, -165.0, 165.0, 130.0, color, 0.28, "slam", 12.0)
			level.add_camera_shake(10.0)
			Sfx.play("slam", 0.0, 0.9)
			if Cfg.hitstop:
				level.hitstop(0.08)
			special_lock = 0.48
			attack_dur = 0.48
		"blood_whirl":
			special_kind = "blood_whirl"
			special_lock = 1.02
			special_tick = 0.0
			attack_dur = 1.02
			level.fx.ring(center, 20.0, float(w.range) * 1.3, color, 0.5, 5.0, 0.8)
		"shadow_flurry":
			special_kind = "flurry"
			special_lock = 0.56
			special_tick = 0.0
			attack_dur = 0.56
			special_data["target"] = level.nearest_enemy(center, 280.0)
			special_data["base"] = base_dmg
			special_data["crit_chance"] = crit_chance + 0.25
			special_data["color"] = color
			special_data["strikes"] = 0
			level.add_camera_shake(3.0)
		"verdict_cleave":
			var arc := [-80.0, 80.0]
			var reach: float = float(w.range) * 1.62
			level.fx.slash(center, facing, arc[0] + 25.0, arc[1] + 25.0, reach, color, 0.34, "arc", 14.0)
			level.fx.ring(center, 16.0, reach * 0.9, color, 0.34, 5.0)
			var is_crit: bool = randf() < crit_chance
			for e in level.enemies:
				if is_instance_valid(e) and e.alive and (e.position + Vector2(0, -e.hurt_height * 0.5)).distance_to(center) <= reach + e.hurt_radius:
					e.take_damage(base_dmg * 2.6 * (float(st.crit_damage) if is_crit else 1.0) * combo_bonus(), {"source": self, "source_pos": center, "crit": is_crit, "mods": get_inst_mods(), "knockback": Vector2(facing, -0.2) * 380.0, "heavy": true, "charged": true, "guard_break": true, "stagger_mult": 2.6})
					level.fx.burst(e.position + Vector2(0, -e.hurt_height * 0.5), 5, color, 160.0, 0.35, 80.0, 4.0, Vector2(facing, 0), 0.8)
			_register_hit_success(1, true)
			level.add_camera_shake(8.0)
			Sfx.play("hit_heavy", -2.0, 0.8)
			if Cfg.hitstop:
				level.hitstop(0.07)
			special_lock = 0.5
			attack_dur = 0.5
		"storm_thrust":
			_start_special_dash(Vector2(facing, 0.0), 0.2, base_dmg * 2.3, randf() < crit_chance, color)
			special_lock = 0.24
			special_kind = "dash_window"
			Sfx.play("lightning", -3.0)
		"hollow_barrage":
			special_kind = "barrage"
			special_lock = 1.42
			special_tick = 0.0
			attack_dur = 1.42
			special_data["base"] = base_dmg
			special_data["crit_chance"] = crit_chance
			special_data["arc"] = [-75.0, 75.0]
			special_data["reach"] = float(w.range) * 1.25
			special_data["color"] = color
		"bone_cleave":
			var tx: float = global_position.x + facing * 70.0
			_quake_at(Vector2(tx, global_position.y - 4.0), 96.0, base_dmg * 2.35 * combo_bonus(), 300.0, 2.4, color, true)
			level.fx.slash(center, facing, -110.0, 95.0, float(w.range) * 1.25, color, 0.3, "slam", 12.0)
			level.add_camera_shake(8.0)
			Sfx.play("slam", -2.0, 1.1)
			special_lock = 0.5
			attack_dur = 0.5
		"moon_blink":
			_do_moon_blink(w, base_dmg, crit_chance, color)
		"chain_pull":
			_do_chain_pull(w, base_dmg, crit_chance, color)
		"whirlwind":
			special_kind = "whirlwind"
			special_lock = 0.96
			special_tick = 0.0
			attack_dur = 0.96
			special_data["base"] = base_dmg
			special_data["crit_chance"] = crit_chance
			special_data["reach"] = float(w.range) * 1.22
			special_data["color"] = color
		"arrow_volley":
			_fire_fan(w, inst, wst, 7, 0.72, 0.82, "arrow", 820.0, 0, 0.0, color, base_dmg)
			special_lock = 0.38
			attack_dur = 0.38
		"barrage":
			special_kind = "barrage_bolts"
			special_lock = 1.04
			special_tick = 0.0
			attack_dur = 1.04
			special_data["shots"] = 0
			special_data["base"] = base_dmg
			special_data["crit_chance"] = crit_chance
			special_data["color"] = color
		"soul_burst":
			for i in range(3):
				var ang: float = (i - 1) * 0.42
				var dir: Vector2 = aim_dir.rotated(ang)
				var crit_flag: bool = randf() < crit_chance
				level.spawn_projectile({"kind": "orb", "team": "player", "pos": center + dir * 22.0, "dir": dir, "speed": 460.0, "damage": base_dmg * 1.15, "radius": 14.0, "ttl": 1.9, "pierce": 0, "explode_radius": 74.0, "homing": 4.2, "color": Color("#8ce8ff"), "crit": crit_flag, "crit_mult": float(st.crit_damage), "mods": get_inst_mods(), "source": self, "source_weapon": w, "knockback": 160.0, "explode_mult": 0.85, "stagger_mult": 1.4})
			Sfx.play("magic", -3.0)
			special_lock = 0.42
			attack_dur = 0.42
		"blade_fan":
			_fire_fan(w, inst, wst, 7, 0.8, 0.9, "dagger", 840.0, 2, 0.0, color, base_dmg)
			special_lock = 0.32
			attack_dur = 0.32
		"fireball":
			level.spawn_projectile({"kind": "fire_orb", "team": "player", "pos": center + aim_dir * 24.0, "dir": aim_dir, "speed": 430.0, "damage": base_dmg * 2.4, "radius": 16.0, "ttl": 2.0, "pierce": 0, "explode_radius": 98.0, "color": Color("#ff8b32"), "crit": randf() < crit_chance, "crit_mult": float(st.crit_damage), "mods": get_inst_mods(), "source": self, "source_weapon": w, "knockback": 240.0, "explode_mult": 0.95, "leave_fire": true, "leave_fire_radius": 82.0, "ttl_fire": 2.6, "element": "fire", "stagger_mult": 1.6})
			Sfx.play("fire", -3.0)
			level.add_camera_shake(3.0)
			special_lock = 0.48
			attack_dur = 0.48
		"frost_nova":
			_frost_nova(center, 142.0, base_dmg * 1.65, color, 1.3)
			special_lock = 0.36
			attack_dur = 0.36
		"dagger_storm":
			for i in range(10):
				var ang: float = TAU * float(i) / 10.0 + randf_range(-0.1, 0.1)
				var dir: Vector2 = Vector2(cos(ang), sin(ang))
				level.spawn_projectile({"kind": "phantom", "team": "player", "pos": center + dir * 20.0, "dir": dir, "speed": 540.0, "damage": base_dmg * 0.9, "radius": 7.0, "ttl": 1.85, "pierce": 0, "homing": 6.0, "color": Color("#c2a4ff"), "crit": randf() < crit_chance, "crit_mult": float(st.crit_damage), "mods": get_inst_mods(), "source": self, "source_weapon": w, "knockback": 70.0})
			Sfx.play("magic", -3.0)
			level.fx.ring(center, 10.0, 70.0, color, 0.3, 4.0)
			special_lock = 0.42
			attack_dur = 0.42
		"singularity":
			var target: Vector2 = center + aim_dir * 170.0
			# pull target back in front of walls
			target = _clamp_point_before_wall(center, target)
			level.spawn_projectile({"kind": "singularity", "special": "singularity", "team": "player", "pos": target, "dir": Vector2.RIGHT, "speed": 0.0, "damage": base_dmg, "radius": 165.0, "ttl": 1.65, "color": Color("#b084ff"), "source": self, "source_weapon": w, "mods": get_inst_mods(), "pierce": 99})
			Sfx.play("void", -2.0)
			special_lock = 0.48
			attack_dur = 0.48
		"flame_nova":
			var cnt := 0
			for e in level.enemies:
				if is_instance_valid(e) and e.alive and (e.position + Vector2(0, -e.hurt_height * 0.5)).distance_to(center) <= 86.0 + e.hurt_radius:
					e.take_damage(base_dmg * 1.15, {"source": self, "source_pos": center, "crit": false, "mods": get_inst_mods() + ["burning"], "knockback": (e.position - global_position).normalized() * 180.0, "heavy": false, "charged": false, "guard_break": false})
					cnt += 1
			for i in range(10):
				var ang2: float = TAU * float(i) / 10.0
				var d2 := Vector2(cos(ang2), sin(ang2))
				level.spawn_projectile({"kind": "fire_bolt", "team": "player", "pos": center + d2 * 22.0, "dir": d2, "speed": 620.0, "damage": base_dmg * 0.8, "radius": 9.0, "ttl": 0.72, "pierce": 0, "color": Color("#ffb347"), "crit": randf() < crit_chance, "crit_mult": float(st.crit_damage), "mods": get_inst_mods() + ["burning"], "source": self, "source_weapon": w, "knockback": 90.0})
			level.fx.ring(center, 14.0, 112.0, color, 0.32, 5.0, 0.9, true)
			level.fx.burst(center, 10, color, 180.0, 0.4, -100.0, 4.0)
			Sfx.play("fire", -2.0)
			_register_hit_success(cnt, false)
			special_lock = 0.42
			attack_dur = 0.42
		"frozen_orb":
			level.spawn_projectile({"kind": "frost_orb", "team": "player", "pos": center + aim_dir * 26.0, "dir": aim_dir, "speed": 440.0, "damage": base_dmg * 1.8, "radius": 17.0, "ttl": 1.3, "pierce": 4, "color": Color("#8fe9ff"), "crit": randf() < crit_chance, "crit_mult": float(st.crit_damage), "mods": get_inst_mods() + ["freezing"], "source": self, "source_weapon": w, "knockback": 130.0, "split_on_end": 7, "split_kind": "ice", "element": "ice", "heal_on_hit": 0.0})
			Sfx.play("ice", -2.0)
			special_lock = 0.4
			attack_dur = 0.4
		"thunderstorm":
			_do_thunderstorm(w, wst, base_dmg, crit_chance, color)
			special_lock = 0.5
			attack_dur = 0.5
		"blood_pact":
			if hp > 12.0:
				hp -= 5.0
				emit_signal("hp_changed", hp, max_hp)
			var hit_enemies := 0
			for e in level.enemies:
				if is_instance_valid(e) and e.alive and (e.position + Vector2(0, -e.hurt_height * 0.5)).distance_to(center) <= 132.0 + e.hurt_radius:
					var res: Dictionary = e.take_damage(base_dmg * 2.0 * (float(st.crit_damage) if randf() < crit_chance else 1.0), {"source": self, "source_pos": center, "crit": false, "mods": get_inst_mods() + ["bleeding"], "knockback": (e.position - global_position).normalized() * 240.0, "heavy": true, "charged": false, "guard_break": false, "stagger_mult": 1.4})
					if res.get("hit", false):
						hit_enemies += 1
			if hit_enemies > 0:
				heal(minf(8.0 * hit_enemies, 24.0))
			level.fx.ring(center, 14.0, 140.0, color, 0.38, 6.0, 0.9, true)
			level.fx.burst(center, 14, color, 200.0, 0.45, 120.0, 4.0)
			Sfx.play("magic", -2.0, 0.8)
			_register_hit_success(hit_enemies, true)
			special_lock = 0.42
			attack_dur = 0.42
		"javelin_rain":
			var tgt: Vector2 = _clamp_point_before_wall(center, center + aim_dir * 320.0)
			for i in range(4):
				var offs := Vector2(randf_range(-74.0, 74.0), randf_range(-22.0, 22.0))
				var ppos: Vector2 = tgt + offs
				level.spawn_projectile({"kind": "sky_javelin", "special": "sky_javelin", "team": "player", "pos": ppos, "dir": Vector2.DOWN, "speed": 0.0, "damage": base_dmg * 1.2, "radius": 22.0, "ttl": 1.3, "delay": 0.5 + i * 0.1, "explode_radius": 72.0, "color": Color("#ffb04a"), "source": self, "source_weapon": w, "mods": get_inst_mods() + ["burning"], "crit": randf() < crit_chance, "crit_mult": float(st.crit_damage), "knockback": 200.0, "pierce": 0})
			Sfx.play("fire", -3.0)
			special_lock = 0.42
			attack_dur = 0.42
		"funeral_toll":
			special_kind = "toll"
			special_lock = 0.52
			special_tick = 0.0
			attack_dur = 0.52
			special_data["base"] = base_dmg
			special_data["r"] = 70.0
			special_data["color"] = color
			Sfx.play("bell", -2.0)
		_:
			special_lock = 0.3
	# special lock visuals / buffering
	special_data["color"] = special_data.get("color", color)
	if special_lock > 0.0:
		# ensure attack pose plays for the lock duration
		if attack_kind != "special":
			attack_kind = "special"


func _start_special_dash(dir: Vector2, duration: float, dmg: float, crit: bool, color: Color) -> void:
	dash_dir = dir.normalized()
	facing = 1 if dash_dir.x >= 0.0 else -1
	dash_timer = duration
	dash_total = duration
	dash_is_special = true
	dash_is_roll = false
	dash_can_attack = false
	dash_hit_ids.clear()
	state = ST_DASH
	special_data["dmg"] = dmg
	special_data["crit"] = crit
	special_data["color"] = color
	special_data["mods"] = get_inst_mods()
	dash_damage = dmg
	invuln = maxf(invuln, duration + 0.2)
	velocity = Vector2.ZERO
	level.fx.ring(global_position + Vector2(0, -26), 10.0, 54.0, color, 0.25, 5.0, 0.85)
	level.fx.burst(global_position + Vector2(0, -26), 8, color, 180.0, 0.35, 0.0, 4.0, dash_dir, 0.5, true)


func _fire_fan(w: Dictionary, inst: Dictionary, wst: Dictionary, count: int, spread: float, dmg_mult: float, kind: String, speed: float, pierce: int, _unused, color: Color, base_dmg: float, homing: float = 0.0, explode: float = 0.0) -> void:
	var center: Vector2 = global_position + Vector2(0, -30)
	var crit_chance: float = clampf(float(wst.crit) + float(st.crit_bonus) + (0.14 if "critical" in inst.mods else 0.0), 0.0, 0.9)
	for i in range(count):
		var ang: float = lerpf(-spread, spread, float(i) / float(maxi(count - 1, 1)))
		var dir: Vector2 = aim_dir.rotated(ang)
		var is_crit: bool = randf() < crit_chance
		var mods := get_inst_mods()
		if kind in ["arrow", "dagger", "bolt"]:
			mods = mods
		level.spawn_projectile({"kind": kind, "team": "player", "pos": center + dir * 20.0, "dir": dir, "speed": speed, "damage": base_dmg * dmg_mult, "radius": 8.0, "ttl": 0.95, "pierce": pierce, "homing": homing, "explode_radius": explode, "color": color, "crit": is_crit, "crit_mult": float(st.crit_damage), "mods": mods, "source": self, "source_weapon": w, "knockback": 100.0})
	level.fx.burst(center + aim_dir * 26.0, 8, color, 150.0, 0.28, 0.0, 3.5, aim_dir, spread)
	Sfx.play_var(w.sfx, 0.9, 1.05, -3.0)


func _do_moon_blink(w: Dictionary, base_dmg: float, crit_chance: float, color: Color) -> void:
	var center: Vector2 = global_position + Vector2(0, -28)
	var target = level.nearest_enemy(center, 330.0)
	var struck := false
	var dest_ok := false
	var old_pos := global_position
	if target != null:
		var side: int = -1 if target.position.x > global_position.x else 1
		var dest_x: float = target.position.x + float(side) * 46.0
		var dest_y: float = target.position.y
		# ensure destination is free and has footing nearby
		if not level.is_solid_px(dest_x, dest_y - 20.0) and not level.is_solid_px(dest_x, dest_y - 44.0) and not level.is_solid_px(dest_x, dest_y + 12.0):
			global_position = Vector2(dest_x, dest_y)
			dest_ok = true
		facing = 1 if target.position.x >= global_position.x else -1
		var tc: Vector2 = target.position + Vector2(0, -target.hurt_height * 0.5)
		level.fx.slash(tc, facing, -100.0, 90.0, 92.0, color, 0.3, "arc", 11.0)
		level.fx.ring(tc, 10.0, 84.0, color, 0.3, 4.0)
		level.fx.slash(global_position + Vector2(0, -28), facing, -110.0, 100.0, 86.0, color, 0.24, "arc", 8.0)
		target.take_damage(base_dmg * 2.3 * float(st.crit_damage) * combo_bonus(), {"source": self, "source_pos": tc, "crit": true, "mods": get_inst_mods(), "knockback": Vector2(facing, -0.25) * 240.0, "heavy": true, "charged": true, "guard_break": true, "stagger_mult": 1.8})
		level.fx.burst(tc, 10, color, 200.0, 0.4, 60.0, 4.0, Vector2(facing, 0), 1.0, true)
		struck = true
	else:
		# blink forward to a safe spot
		var dest: Vector2 = global_position + Vector2(facing * 130.0, 0)
		if not level.is_solid_px(dest.x, dest.y - 24.0) and not level.is_solid_px(dest.x, dest.y - 44.0):
			global_position = dest
			dest_ok = true
		level.fx.slash(center, facing, -110.0, 100.0, 96.0, color, 0.3, "arc", 10.0)
		for e in level.enemies:
			if is_instance_valid(e) and e.alive and (e.position + Vector2(0, -e.hurt_height * 0.5)).distance_to(global_position + Vector2(0, -28)) <= 100.0 + e.hurt_radius:
				e.take_damage(base_dmg * 2.0 * float(st.crit_damage), {"source": self, "source_pos": center, "crit": true, "mods": get_inst_mods(), "knockback": Vector2(facing, -0.2) * 220.0, "heavy": true, "charged": true, "guard_break": true, "stagger_mult": 1.6})
				struck = true
	if dest_ok:
		level.fx.ring(old_pos + Vector2(0, -26), 8.0, 46.0, color, 0.3, 4.0)
		level.fx.burst(old_pos + Vector2(0, -26), 8, color, 150.0, 0.35, 0.0, 4.0, Vector2.ZERO, PI, true)
	invuln = maxf(invuln, 0.3)
	if struck:
		_register_hit_success(1, true)
		level.add_camera_shake(5.0)
		if Cfg.hitstop:
			level.hitstop(0.05)
	special_lock = 0.3
	attack_dur = 0.3


func _do_chain_pull(w: Dictionary, base_dmg: float, crit_chance: float, color: Color) -> void:
	var center: Vector2 = global_position + Vector2(0, -28)
	var target = level.nearest_enemy(center, 360.0)
	special_lock = 0.34
	attack_dur = 0.34
	if target == null:
		level.fx.slash(center, facing, -50.0, 50.0, float(w.range) * 1.3, color, 0.22, "chain", 8.0)
		for e in level.enemies:
			if is_instance_valid(e) and e.alive and (e.position + Vector2(0, -e.hurt_height * 0.5)).distance_to(center) <= float(w.range) * 1.3 + e.hurt_radius:
				e.take_damage(base_dmg * 1.2, {"source": self, "source_pos": center, "crit": false, "mods": get_inst_mods(), "knockback": Vector2(facing, -0.1) * 160.0, "heavy": false, "charged": false, "guard_break": false})
				_register_hit_success(1, false)
		return
	var tc: Vector2 = target.position + Vector2(0, -target.hurt_height * 0.55)
	var dir_to: Vector2 = (tc - center).normalized()
	var dist: float = tc.distance_to(center)
	var prev: Vector2 = center
	for i in range(1, 8):
		var p: Vector2 = center.lerp(tc, float(i) / 7.0) + Vector2(0, sin(i * 1.3) * 6.0)
		level.fx.beam(prev, p, color, 4.0, 0.24, 0.95)
		prev = p
	level.fx.ring(tc, 8.0, 44.0, color, 0.24, 4.0)
	var is_crit: bool = randf() < crit_chance
	target.take_damage(base_dmg * 1.8 * (float(st.crit_damage) if is_crit else 1.0) * combo_bonus(), {"source": self, "source_pos": center, "crit": is_crit, "mods": get_inst_mods(), "knockback": Vector2.ZERO, "heavy": true, "charged": false, "guard_break": true, "stagger_mult": 1.8})
	# drag the target in front of the player (bosses resist most of the pull)
	if target != null and is_instance_valid(target) and target.alive:
		var wanted_x: float = global_position.x + float(facing) * 56.0
		var pull_dx: float = wanted_x - target.position.x
		if target.is_boss:
			pull_dx = clampf(pull_dx, -24.0, 24.0)
		target.pull_to(Vector2(target.position.x + pull_dx, target.position.y))
	level.add_camera_shake(3.5)
	_register_hit_success(1, true)
	Sfx.play("chain", -2.0)
	level.fx.popup(global_position + Vector2(0, -74), "GET OVER HERE", color, 15, 0.6)


func _frost_nova(center: Vector2, radius: float, dmg: float, color: Color, freeze_time: float) -> void:
	level.fx.ring(center, 16.0, radius, color, 0.4, 7.0, 0.95, true)
	level.fx.ring(center, 8.0, radius * 0.72, Color("#e6fcff"), 0.3, 3.0, 0.9)
	level.fx.burst(center, 16, Color("#c9f6ff"), 220.0, 0.55, 40.0, 5.0, Vector2.ZERO, PI, true)
	Sfx.play("ice", -2.0)
	level.add_camera_shake(4.0)
	var count := 0
	for e in level.enemies:
		if is_instance_valid(e) and e.alive and (e.position + Vector2(0, -e.hurt_height * 0.5)).distance_to(center) <= radius + e.hurt_radius:
			var res: Dictionary = e.take_damage(dmg * combo_bonus(), {"source": self, "source_pos": center, "crit": false, "mods": get_inst_mods() + ["freezing"], "knockback": (e.position - global_position).normalized() * 80.0, "heavy": true, "charged": false, "guard_break": false, "stagger_mult": 1.6})
			if res.get("hit", false):
				count += 1
				if e.has_method("apply_freeze"):
					e.apply_freeze(freeze_time)
	_register_hit_success(count, true)


func _do_thunderstorm(w: Dictionary, wst: Dictionary, base_dmg: float, crit_chance: float, color: Color) -> void:
	var center: Vector2 = global_position + Vector2(0, -28)
	var targets: Array = []
	for e in level.enemies:
		if is_instance_valid(e) and e.alive:
			var d: float = e.position.distance_to(global_position)
			if d <= 560.0:
				targets.append([d, e])
	targets.sort_custom(func(a, b): return a[0] < b[0])
	level.add_camera_shake(5.0)
	Sfx.play("lightning", 0.0, 0.9)
	if targets.is_empty():
		_beam_damage(center + aim_dir * 20.0, aim_dir, 300.0, base_dmg * 1.3, 44.0, color, 1.8)
		return
	var max_n: int = mini(6, targets.size())
	for i in range(max_n):
		var e = targets[i][1]
		if not is_instance_valid(e) or not e.alive:
			continue
		var tc: Vector2 = e.position + Vector2(0, -e.hurt_height * 0.5)
		var top: Vector2 = Vector2(tc.x, tc.y - 560.0)
		# jagged bolt drawn with beams
		var prev: Vector2 = top
		for k in range(1, 7):
			var p: Vector2 = top.lerp(tc, float(k) / 6.0) + Vector2(randf_range(-18, 18), 0)
			level.fx.beam(prev, p, color, 5.0, 0.26, 0.95)
			prev = p
		level.fx.ring(tc, 6.0, 46.0, color, 0.26, 4.0)
		var is_crit: bool = randf() < crit_chance
		var res: Dictionary = e.take_damage(base_dmg * 1.3 * (float(st.crit_damage) if is_crit else 1.0) * combo_bonus(), {"source": self, "source_pos": center, "crit": is_crit, "mods": get_inst_mods() + ["shocking"], "knockback": Vector2(0, -30), "heavy": true, "charged": false, "guard_break": false, "element": "shock", "stagger_mult": 2.0})
		if res.get("hit", false):
			_register_hit_success(1, true)


func _clamp_point_before_wall(from: Vector2, to: Vector2) -> Vector2:
	var delta := to - from
	var dist := delta.length()
	if dist < 1.0:
		return to
	var dir := delta / dist
	var t := 0.0
	while t < dist:
		var p := from + dir * t
		if level.is_solid_px(p.x, p.y):
			return from + dir * maxf(0.0, t - 26.0)
		t += 12.0
	return to


func _tick_special(delta: float) -> void:
	special_lock = maxf(special_lock - delta, 0.0)
	special_tick -= delta
	attack_elapsed += 0.0
	var center: Vector2 = global_position + Vector2(0, -28)
	var w := get_weapon_def()
	var base: float = float(special_data.get("base", 20.0))
	var color: Color = special_data.get("color", Color("#ffe0a8"))
	match special_kind:
		"whirlwind":
			if special_tick <= 0.0:
				special_tick = 0.15
				var reach: float = float(special_data.get("reach", 120.0))
				var is_crit: bool = randf() < float(special_data.get("crit_chance", 0.1))
				var hit_any := false
				for e in level.enemies:
					if is_instance_valid(e) and e.alive and (e.position + Vector2(0, -e.hurt_height * 0.5)).distance_to(center) <= reach + e.hurt_radius:
						var res: Dictionary = e.take_damage(base * 0.52 * (float(st.crit_damage) if is_crit else 1.0) * combo_bonus(), {"source": self, "source_pos": center, "crit": is_crit, "mods": get_inst_mods(), "knockback": Vector2(facing, -0.1) * 60.0, "heavy": false, "charged": false, "guard_break": false, "stagger_mult": 0.7})
						if res.get("hit", false):
							hit_any = true
				level.fx.slash(center, facing, -180.0, 180.0, reach, color, 0.22, "spin", 9.0)
				if special_tick <= 0.01 or hit_any:
					_register_hit_success(1 if hit_any else 0, false)
					Sfx.play_var(w.sfx, 1.0, 1.2, -8.0)
		"blood_whirl":
			if special_tick <= 0.0:
				special_tick = 0.13
				var reach2: float = float(w.range) * 1.32
				var hit_any2 := 0
				for e in level.enemies:
					if is_instance_valid(e) and e.alive and (e.position + Vector2(0, -e.hurt_height * 0.5)).distance_to(center) <= reach2 + e.hurt_radius:
						var res: Dictionary = e.take_damage(base * 0.56 * combo_bonus(), {"source": self, "source_pos": center, "crit": false, "mods": get_inst_mods(), "knockback": Vector2(facing, -0.2) * 80.0, "heavy": true, "charged": false, "guard_break": false, "stagger_mult": 0.9})
						if res.get("hit", false):
							hit_any2 += 1
				if hit_any2 > 0:
					heal(1.0 * hit_any2)
					_register_hit_success(hit_any2, false)
				level.fx.slash(center, facing, -180.0, 180.0, reach2, color, 0.22, "spin", 10.0)
				level.fx.burst(center, 5, color, 180.0, 0.35, 0.0, 4.0, Vector2.ZERO, PI, true)
				Sfx.play_var("atk_blood_reaper", 1.05, 1.2, -9.0)
		"barrage":
			if special_tick <= 0.0:
				special_tick = 0.115
				var arc: Array = special_data.get("arc", [-75.0, 75.0])
				var reach3: float = float(special_data.get("reach", 60.0))
				var is_crit2: bool = randf() < float(special_data.get("crit_chance", 0.1))
				var found := false
				for e in level.enemies:
					if is_instance_valid(e) and e.alive and _enemy_in_cone(e, arc, reach3):
						var res: Dictionary = e.take_damage(base * 0.5 * (float(st.crit_damage) if is_crit2 else 1.0) * combo_bonus(), {"source": self, "source_pos": center, "crit": is_crit2, "mods": get_inst_mods(), "knockback": Vector2(facing, -0.25) * 70.0, "heavy": true, "charged": true, "guard_break": true, "stagger_mult": 0.85})
						if res.get("hit", false):
							_register_hit_success(1, false)
							found = true
				level.fx.slash(center, facing, -70.0 if (int(special_lock * 10.0) % 2 == 0) else 70.0, 70.0 if (int(special_lock * 10.0) % 2 == 0) else -70.0, reach3, color, 0.14, "claw", 7.0)
				Sfx.play_var("atk_hollow_claws", 1.0, 1.25, -9.0)
				if found and Cfg.hitstop:
					level.hitstop(0.012)
		"flurry":
			if special_tick <= 0.0:
				special_tick = 0.085
				var target = special_data.get("target")
				var strikes: int = int(special_data.get("strikes", 0)) + 1
				special_data["strikes"] = strikes
				var is_crit3: bool = randf() < float(special_data.get("crit_chance", 0.3))
				if target != null and is_instance_valid(target) and target.alive:
					var tc: Vector2 = target.position + Vector2(0, -target.hurt_height * 0.55)
					level.fx.slash(tc, facing if strikes % 2 == 0 else -facing, -95.0, 95.0, 64.0, color, 0.16, "arc", 7.0)
					var res: Dictionary = target.take_damage(base * 0.52 * (float(st.crit_damage) if is_crit3 else 1.0) * combo_bonus(), {"source": self, "source_pos": center, "crit": is_crit3, "mods": get_inst_mods(), "knockback": Vector2.ZERO, "heavy": false, "charged": false, "guard_break": false, "stagger_mult": 0.6})
					if res.get("hit", false):
						_register_hit_success(1, false)
					Sfx.play_var("atk_twin_ashes", 1.05, 1.25, -8.0)
				else:
					for e in level.enemies:
						if is_instance_valid(e) and e.alive and _enemy_in_cone(e, [-60.0, 60.0], 62.0):
							e.take_damage(base * 0.48 * combo_bonus(), {"source": self, "source_pos": center, "crit": is_crit3, "mods": get_inst_mods(), "knockback": Vector2(facing, 0) * 40.0, "heavy": false, "charged": false, "guard_break": false})
							_register_hit_success(1, false)
					level.fx.slash(center, facing, -60.0, 60.0, 62.0, color, 0.15, "arc", 6.0)
					Sfx.play_var("atk_twin_ashes", 1.05, 1.25, -8.0)
				if strikes >= 6:
					special_lock = 0.0
		"barrage_bolts":
			if special_tick <= 0.0 and int(special_data.get("shots", 0)) < 12:
				special_tick = 0.085
				var n: int = int(special_data.get("shots", 0))
				special_data["shots"] = n + 1
				var aim2: Vector2 = aim_dir.rotated(randf_range(-0.09, 0.09))
				var crit4: bool = randf() < float(special_data.get("crit_chance", 0.05))
				level.spawn_projectile({"kind": "bolt", "team": "player", "pos": center + aim2 * 22.0, "dir": aim2, "speed": 930.0, "damage": base * 0.58, "radius": 6.0, "ttl": 0.8, "pierce": 0, "color": color, "crit": crit4, "crit_mult": float(st.crit_damage), "mods": get_inst_mods(), "source": self, "source_weapon": w, "knockback": 60.0})
				level.fx.burst(center + aim2 * 28.0, 2, color, 90.0, 0.18, 0.0, 3.0, aim2, 0.4)
				Sfx.play_var(w.sfx, 1.05, 1.2, -10.0)
			if int(special_data.get("shots", 0)) >= 12:
				special_lock = 0.0
		"toll":
			if special_tick <= 0.0:
				special_tick = 0.14
				var rr: float = float(special_data.get("r", 70.0))
				special_data["r"] = rr + 52.0
				level.fx.ring(center, rr * 0.45, rr, color, 0.34, 6.0, 0.9)
				Sfx.play_var("bell", 0.9, 1.1, -4.0)
				for e in level.enemies:
					if is_instance_valid(e) and e.alive and (e.position + Vector2(0, -e.hurt_height * 0.5)).distance_to(center) <= rr + e.hurt_radius:
						var res2: Dictionary = e.take_damage(base * 0.6 * combo_bonus(), {"source": self, "source_pos": center, "crit": false, "mods": get_inst_mods(), "knockback": (e.position - global_position).normalized() * 140.0, "heavy": true, "charged": false, "guard_break": false, "stagger_mult": 2.4, "element": "holy"})
						if res2.get("hit", false):
							_register_hit_success(1, true)
				level.add_camera_shake(2.5)
			if special_lock <= 0.0:
				special_kind = ""
	# when a special ends, close the special pose
	if special_lock <= 0.0:
		special_kind = ""
		if attack_kind == "special":
			attack_kind = ""
			attack_elapsed = 0.0


func _enemy_in_cone(e, arc: Array, reach: float) -> bool:
	var center: Vector2 = global_position + Vector2(0, -28)
	var ec: Vector2 = e.position + Vector2(0, -e.hurt_height * 0.55)
	var rel: Vector2 = ec - center
	var dist: float = rel.length()
	var dirv := Vector2(facing, 0.0)
	var half: float = deg_to_rad(maxf(absf(float(arc[0])), absf(float(arc[1]))))
	if dist <= reach + e.hurt_radius and (dist < 20.0 or dirv.dot(rel / dist) >= cos(half) - 0.08):
		return true
	return false


# ===========================================================================
# ULTIMATE
# ===========================================================================
func _try_ultimate() -> void:
	if not has_ultimate() or ult_meter < 100.0 or state != ST_NORMAL or special_lock > 0.0:
		if has_ultimate() and ult_meter < 100.0:
			Sfx.play_ui("denied")
		return
	ult_meter = 0.0
	special_lock = 0.95
	special_kind = "ultimate_started"
	attack_kind = "special"
	attack_elapsed = 0.0
	attack_dur = 0.95
	heavy_charging = false
	invuln = 1.2
	var center: Vector2 = global_position + Vector2(0, -28)
	var wst := get_weapon_stats()
	var dmg: float = (150.0 + float(wst.dmg) * 2.4) * float(st.damage_mult)
	var color: Color = Color("#bfe9ff")
	# clear hostile projectiles
	level.clear_enemy_projectiles()
	level.fx.ring(center, 20.0, 300.0, color, 0.7, 12.0, 1.0, true)
	level.fx.ring(center, 10.0, 220.0, Color("#ffe6a8"), 0.55, 7.0, 0.95)
	level.fx.ring(center, 6.0, 140.0, Color("#ffffff"), 0.4, 4.0, 0.95)
	for i in range(8):
		var ang: float = TAU * float(i) / 8.0
		level.fx.beam(center, center + Vector2(cos(ang), sin(ang)) * 260.0, color, 7.0, 0.42, 0.95)
	level.fx.burst(center, 30, color, 320.0, 0.7, 0.0, 6.0, Vector2.ZERO, PI, true)
	level.fx.burst(center, 14, Color("#ffe6a8"), 220.0, 0.6, 0.0, 5.0, Vector2.ZERO, PI, true)
	level.fx.popup(global_position + Vector2(0, -96), "ASHEN JUDGMENT", Color("#e8f6ff"), 26, 1.2)
	Sfx.play("boss_die", -6.0, 1.3)
	Sfx.play("explosion", -1.0, 0.8)
	level.add_camera_shake(14.0)
	if Cfg.hitstop:
		level.hitstop(0.1)
	var killed := 0
	for e in level.enemies:
		if not is_instance_valid(e) or not e.alive:
			continue
		var ec: Vector2 = e.position + Vector2(0, -e.hurt_height * 0.5)
		if ec.distance_to(center) <= 285.0 + e.hurt_radius:
			var res: Dictionary = e.take_damage(dmg * combo_bonus(), {"source": self, "source_pos": center, "crit": true, "mods": get_inst_mods(), "knockback": (ec - center).normalized() * 420.0 + Vector2(0, -160), "heavy": true, "charged": true, "guard_break": true, "stagger_mult": 4.0, "ultimate": true, "element": "holy"})
			if res.get("hit", false):
				_register_hit_success(1, true)
				if res.get("killed", false):
					killed += 1
					Profile.stats["ultimate_kills"] = int(Profile.stats.get("ultimate_kills", 0)) + 1
	heal(15.0)
	guardian_used = guardian_used


# ===========================================================================
# PARRY / HEAL / SWAP
# ===========================================================================
func _try_parry_start() -> void:
	if parry_cd > 0.0 or state != ST_NORMAL or special_lock > 0.0 or heavy_charging:
		return
	parry_timer = float(st.parry_window)
	parry_cd = float(st.parry_window) + 0.62
	# parry is omnidirectional; only turn if the player is actively steering
	var ix := Input.get_axis("move_left", "move_right")
	if absf(ix) > 0.2:
		facing = 1 if ix > 0.0 else -1
	Sfx.play("parry", -4.0)
	level.fx.popup(global_position + Vector2(0, -76), "PARRY", Color("#bfe9ff"), 14, 0.35)


func _parry_succeeded(attacker_pos: Vector2, attacker = null) -> void:
	parry_timer = 0.0
	parry_cd = 0.3
	parry_flash = 0.22
	invuln = maxf(invuln, 0.28)
	Profile.stats["parries"] = int(Profile.stats.get("parries", 0)) + 1
	add_ult(10.0)
	level.fx.popup(global_position + Vector2(0, -78), "PARRY!", Color("#ffe6a8"), 22, 0.8)
	level.fx.ring(global_position + Vector2(0, -28), 10.0, 78.0, Color("#bfe9ff"), 0.3, 6.0, 0.95)
	level.fx.ring(global_position + Vector2(0, -28), 6.0, 48.0, Color("#ffffff"), 0.22, 3.0, 0.95)
	level.fx.burst(global_position + Vector2(facing * 18.0, -30.0), 14, Color("#d7f2ff"), 210.0, 0.4, 80.0, 4.0, Vector2(facing, 0), 1.0, true)
	level.add_camera_shake(6.0)
	Sfx.play("parry_success", 0.0, randf_range(0.97, 1.06))
	if Cfg.hitstop:
		level.hitstop(0.055)
	emit_signal("parry_success")
	if attacker != null and is_instance_valid(attacker) and attacker.has_method("on_parried"):
		attacker.on_parried(self)
	if Profile.has_boon("thorns"):
		var dmg: float = 36.0 * float(st.parry_shock_mult)
		level.fx.ring(global_position + Vector2(0, -28), 14.0, 118.0, Color("#ffd36b"), 0.32, 5.0, 0.9, true)
		for e in level.enemies:
			if is_instance_valid(e) and e.alive and e.position.distance_to(global_position) <= 125.0:
				e.take_damage(dmg, {"source": self, "source_pos": global_position, "crit": true, "mods": ["shocking"], "knockback": (e.position - global_position).normalized() * 260.0 + Vector2(0, -80), "heavy": true, "charged": false, "guard_break": true, "stagger_mult": 2.2, "element": "holy", "secondary": true})


func _try_heal() -> void:
	if heal_lock > 0.0 or state == ST_DEAD:
		return
	var flasks: int = int(Profile.run.get("flasks_left", 0))
	if flasks <= 0:
		Sfx.play_ui("denied")
		level.fx.popup(global_position + Vector2(0, -76), "NO VIALS", Color("#ff9a8a"), 15, 0.6)
		return
	if hp >= max_hp - 0.5:
		level.fx.popup(global_position + Vector2(0, -76), "FULL", Color("#bfe9dc"), 14, 0.5)
		return
	var amount: float = Profile.heal_amount()
	Profile.run["flasks_left"] = flasks - 1
	heal(amount)
	heal_lock = 0.55
	invuln = maxf(invuln, 0.15)
	Sfx.play("heal", -2.0)
	level.fx.popup(global_position + Vector2(0, -76), "+%d" % int(round(amount)), Color("#a4ffcc"), 20, 0.8)
	level.fx.ring(global_position + Vector2(0, -28), 8.0, 58.0, Color("#a4ffcc"), 0.35, 4.0, 0.8)
	level.fx.burst(global_position + Vector2(0, -28), 10, Color("#a4ffcc"), 100.0, 0.6, -140.0, 4.0, Vector2.ZERO, PI, true)


func heal(amount: float) -> void:
	if state == ST_DEAD or amount <= 0.0:
		return
	var before := hp
	hp = minf(max_hp, hp + amount)
	if hp > before:
		emit_signal("hp_changed", hp, max_hp)
		if hp - before >= 1.0:
			level.fx.popup(global_position + Vector2(randf_range(-14, 14), -66), "+%d" % int(round(hp - before)), Color("#a4ffcc"), 15, 0.7)


func _try_swap() -> void:
	if swap_cd > 0.0 or attack_kind != "" or heavy_charging or special_lock > 0.0:
		return
	var weapons: Array = Profile.run.get("weapons", [])
	if weapons.size() < 2:
		return
	var next: int = (int(Profile.run.get("active", 0)) + 1) % weapons.size()
	Profile.set_active_weapon(next)
	swap_cd = 0.28
	combo_idx = 0
	combo_window = 0.0
	Sfx.play("equip", -5.0)
	level.fx.ring(global_position + Vector2(0, -30), 6.0, 34.0, Color("#ffe0a8"), 0.22, 3.0, 0.7)
	emit_signal("stats_recalculated")


# ===========================================================================
# DAMAGE / DEATH
# ===========================================================================
func take_damage(amount: float, source_pos: Vector2, opts: Dictionary = {}) -> String:
	if state == ST_DEAD:
		return "ignored"
	var parryable: bool = bool(opts.get("parryable", true))
	var is_dot: bool = bool(opts.get("dot", false))
	var proj = opts.get("projectile")
	var src = opts.get("source")
	# invulnerable / i-frames
	if invuln > 0.0:
		return "ignored" if is_dot else "dodged"
	# parry check
	if parry_timer > 0.0 and parryable and not is_dot:
		var to_src: Vector2 = source_pos - global_position
		if proj == null or absf(to_src.x) < 6.0 or sign(to_src.x) == float(facing) or to_src.length() < 50.0:
			_parry_succeeded(source_pos, src)
			if proj != null and is_instance_valid(proj) and proj.has_method("reflect"):
				proj.reflect(self)
			return "parried"
	# element mitigation
	var element: String = str(opts.get("element", "physical"))
	var dmg: float = amount
	if element != "physical":
		dmg *= 1.0 - float(st.elem_res) * 0.85
	if float(st.lava_ward) > 0.0 and element in ["lava", "fire"]:
		dmg *= 0.25
	# defense (armor + ward)
	dmg *= 1.0 - clampf(float(st.defense) / 100.0, 0.0, 0.55)
	dmg = maxf(dmg, 1.0)
	# Guardian Angel boon: survive once per run
	if hp - dmg <= 0.0 and Profile.has_boon("guardian_angel") and not guardian_used:
		guardian_used = true
		hp = 1.0
		invuln = 1.3
		parry_flash = 0.3
		emit_signal("hp_changed", hp, max_hp)
		level.fx.popup(global_position + Vector2(0, -86), "GUARDIAN ANGEL", Color("#ffe6a8"), 22, 1.1)
		level.fx.ring(global_position + Vector2(0, -28), 10.0, 190.0, Color("#ffe6a8"), 0.5, 7.0, 0.95, true)
		for e in level.enemies:
			if is_instance_valid(e) and e.alive and e.position.distance_to(global_position) < 190.0:
				e.take_damage(60.0, {"source": self, "source_pos": global_position, "crit": false, "mods": ["shocking"], "knockback": (e.position - global_position).normalized() * 380.0, "heavy": true, "charged": false, "guard_break": true, "stagger_mult": 2.0, "secondary": true})
		level.clear_enemy_projectiles()
		Sfx.play("parry_success", -1.0, 0.8)
		level.add_camera_shake(10.0)
		return "hit"
	hp -= dmg
	_hue_flash = 0.18
	invuln = 0.72 if not bool(opts.get("hazard", false)) else 0.6
	hurt_timer = 0.2
	parry_flash = 0.0
	combo_count = 0
	combo_timer = 0.0
	# knockback away from source
	var dir: float = sign(global_position.x - source_pos.x) if absf(global_position.x - source_pos.x) > 2.0 else float(-facing)
	if bool(opts.get("hazard", false)):
		velocity = Vector2(dir * 150.0, -300.0)
	elif proj == null:
		velocity = Vector2(dir * 250.0, -170.0)
	if state == ST_LADDER or state == ST_LEDGE:
		state = ST_NORMAL
	heavy_charging = false
	heal_lock = 0.0
	emit_signal("damaged", dmg)
	emit_signal("hp_changed", hp, max_hp)
	level.fx.popup(global_position + Vector2(0, -72), "-%d" % int(round(dmg)), Color("#ff8a8a"), 20, 0.8)
	level.fx.burst(global_position + Vector2(0, -28), 7, Color("#ff6a6a"), 150.0, 0.35, 120.0, 4.0, Vector2(dir, -0.3), 0.9)
	Sfx.play("hurt", -2.0, randf_range(0.95, 1.05))
	level.add_camera_shake(7.0)
	if Cfg.hitstop:
		level.hitstop(0.05)
	level.on_player_hurt(dmg)
	if hp <= 0.0:
		_die()
		return "dead"
	return "hit"


func _die() -> void:
	if state == ST_DEAD:
		return
	state = ST_DEAD
	hp = 0.0
	dead_timer = 0.0
	velocity = Vector2(-facing * 120.0, -240.0)
	attack_kind = ""
	heavy_charging = false
	special_lock = 0.0
	parry_timer = 0.0
	Sfx.play("death", -1.0)
	level.fx.burst(global_position + Vector2(0, -26), 18, Color("#7ad8ff"), 180.0, 0.8, 80.0, 5.0, Vector2.ZERO, PI, true)
	level.add_camera_shake(10.0)
	emit_signal("died")
	level.on_player_died()


# ===========================================================================
# DRAWING
# ===========================================================================
func _current_frame() -> int:
	var t := _anim
	if state == ST_DEAD:
		return 20 if dead_timer < 0.18 else 21
	if state == ST_LEDGE:
		return 31
	if state == ST_LADDER:
		return 22 if int(t * 8.0) % 2 == 0 else 23
	if state == ST_DASH:
		if dash_is_roll and not dash_is_special:
			return 29
		return 16 if int(t * 26.0) % 2 == 0 else 17
	if spawn_timer > 0.15:
		return 30
	if hurt_timer > 0.0:
		return 19
	if parry_flash > 0.0 or parry_timer > 0.0 or parry_cd > float(st.parry_window) - 0.05:
		return 28
	if special_lock > 0.0 or attack_kind == "special":
		return 27
	if heavy_charging or attack_kind == "heavy_charge":
		return 25
	if attack_kind == "heavy":
		return 25
	if attack_kind == "light":
		# light switches between a forward and raised pose based on combo step
		var w := get_weapon_def()
		if w.type == "melee":
			return 24 if attack_step_idx % 2 == 0 else 26
		return 26
	if not is_on_floor():
		if is_on_wall() and velocity.y > 30.0 and wall_touch_timer > 0.0:
			return 18
		return 12 if velocity.y < 0.0 else 13
	if land_timer > 0.0:
		return 14
	if Input.is_action_pressed("move_down") and absf(velocity.x) < 40.0:
		return 15
	if absf(velocity.x) > 26.0:
		return 4 + int(t * 13.0) % 8
	return int(t * 3.2) % 4


func _draw() -> void:
	if _sheet == null:
		_sheet = load("res://assets/sprites/player_fallen.png")
	var frame: int = _current_frame()
	var fx: int = frame % 8
	var fy: int = frame / 8
	var src := Rect2(fx * 64, fy * 64, 64, 64)
	# invulnerability / hurt tint
	var tint := Color(1, 1, 1, 1)
	if _hue_flash > 0.0:
		tint = Color(1.0, 0.45, 0.45, 1.0)
	elif invuln > 0.0 and state != ST_DASH and int(invuln * 24.0) % 2 == 0:
		tint = Color(1, 1, 1, 0.72)
	# ground roll spins the tucked ball frame around its center; otherwise flip for facing
	if state == ST_DASH and dash_is_roll and not dash_is_special:
		var progress: float = 1.0 - clampf(dash_timer / maxf(ROLL_TIME, 0.01), 0.0, 1.0)
		var spin: float = float(facing) * (0.35 + progress * TAU * 1.85)
		draw_set_transform(Vector2(0.0, -14.0), spin, Vector2(1, 1))
		draw_texture_rect_region(_sheet, Rect2(-32, -60, 64, 64), src, tint)
		draw_set_transform(Vector2.ZERO, 0.0, Vector2(1, 1))
	elif facing >= 0:
		draw_texture_rect_region(_sheet, Rect2(-32, -60, 64, 64), src, tint)
	else:
		draw_set_transform(Vector2.ZERO, 0.0, Vector2(-1, 1))
		draw_texture_rect_region(_sheet, Rect2(-32, -60, 64, 64), src, tint)
		draw_set_transform(Vector2.ZERO, 0.0, Vector2(1, 1))
	# weapon
	_draw_weapon(frame)
	# parry flash ring around player
	if parry_flash > 0.0:
		var k: float = parry_flash / 0.22
		draw_arc(Vector2(0, -28), 34.0 + (1.0 - k) * 26.0, 0, TAU, 24, Color(0.75, 0.93, 1.0, k), 4.0 * k + 1.0, true)
	# charging aura
	if heavy_charging:
		var w := get_weapon_def()
		var ratio: float = clampf(charge_time / maxf(float(w.charge_max), 0.05), 0.0, 1.0)
		var c: Color = w.get("heavy_color", Color("#ffe0a8"))
		c.a = 0.35 + 0.45 * ratio
		draw_arc(Vector2(0, -28), 30.0 + ratio * 16.0, -PI * 0.5, -PI * 0.5 + TAU * ratio, 24, c, 4.0, true)
	# ground roll kick-up dust / air dash afterimage
	if state == ST_DASH:
		if dash_is_roll and not dash_is_special:
			var kd: float = clampf(dash_timer / maxf(ROLL_TIME, 0.01), 0.0, 1.0)
			draw_arc(Vector2(-facing * 10.0, -7.0), 15.0 + 6.0 * (1.0 - kd), 0.15 * PI, 0.85 * PI, 10, Color(0.82, 0.74, 0.58, 0.32 * kd + 0.08), 3.5, true)
			draw_line(Vector2(-facing * 16.0, -11.0), Vector2(-facing * 34.0, -8.0), Color(0.82, 0.75, 0.6, 0.28), 5.0, true)
		else:
			draw_line(Vector2(-facing * 22.0, -30), Vector2(-facing * 44.0, -30), Color(0.75, 0.86, 1.0, 0.35), 9.0, true)


func _weapon_icon_index(w: Dictionary) -> int:
	return int(w.get("icon", 0))


func _draw_weapon(frame: int) -> void:
	if state == ST_DEAD:
		return
	if state == ST_DASH and dash_is_roll and not dash_is_special:
		return
	var w := get_weapon_def()
	var inst := get_weapon()
	var icon_idx: int = _weapon_icon_index(w)
	var col: Color = _weapon_tint(inst, w)
	var atk_color: Color = w.get("special_color", Color("#d7e4fb"))
	var facing_angle: float = 0.0 if facing >= 0 else PI
	var rest_angle: float = facing_angle + (0.62 if facing >= 0 else -0.62)
	var angle: float = 0.0
	var hand: Vector2 = Vector2(facing * 11.0, -29.0)
	var scale_f: float = 0.92
	var center: Vector2 = hand
	if state == ST_LEDGE or state == ST_LADDER:
		# no weapon flourish while climbing; show it strapped at rest
		center = Vector2(facing * 6.0, -24.0)
		angle = rest_angle + 0.8 * float(facing)
	elif state == ST_DASH:
		center = Vector2(facing * 10.0, -28.0)
		angle = facing_angle + (0.1 if facing > 0 else -0.1)
	elif heavy_charging or attack_kind == "heavy_charge":
		var wc := clampf(charge_time / maxf(float(w.charge_max), 0.05), 0.0, 1.0)
		angle = lerpf(-2.2, -1.1, wc) if facing >= 0 else PI + lerpf(2.2, 1.1, wc)
		center = Vector2(facing * 4.0, -42.0)
		if wc > 0.99:
			draw_circle(center, 6.0, Color(atk_color.r, atk_color.g, atk_color.b, 0.35))
	elif attack_kind == "heavy":
		var p: float = clampf(attack_elapsed / maxf(attack_dur, 0.01), 0.0, 1.0)
		var a0: float = float(w.get("heavy_arc", [-115.0, 85.0])[0])
		var a1: float = float(w.get("heavy_arc", [-115.0, 85.0])[1])
		var ang: float = deg_to_rad(lerpf(a0, a1, ease(p, 0.45)))
		angle = ang if facing >= 0 else PI - ang
		center = Vector2(facing * 14.0, -30.0) + Vector2(cos(angle), sin(angle)) * 12.0
		scale_f = 1.06
	elif attack_kind == "light" and w.type == "melee":
		var p2: float = clampf(attack_elapsed / maxf(attack_dur, 0.01), 0.0, 1.0)
		var step: Dictionary = attack_data if not attack_data.is_empty() else w.combo[0]
		var arc: Array = step.get("arc", [-75.0, 55.0])
		var ang2: float = deg_to_rad(lerpf(float(arc[0]), float(arc[1]), ease(p2, 0.4)))
		angle = ang2 if facing >= 0 else PI - ang2
		center = Vector2(facing * 12.0, -29.0) + Vector2(cos(angle), sin(angle)) * 11.0
	elif attack_kind == "light" and w.type != "melee":
		angle = atan2(aim_dir.y, aim_dir.x)
		center = Vector2(0, -29) + Vector2(facing * 9.0, -1.0) + aim_dir * 6.0
		scale_f = 1.0
	elif attack_kind == "special" or special_lock > 0.0:
		# special flourish: raise weapon toward aim
		if w.type == "melee":
			angle = -0.9 if facing >= 0 else PI + 0.9
			center = Vector2(facing * 7.0, -36.0)
			scale_f = 1.08
		else:
			angle = atan2(aim_dir.y, aim_dir.x)
			center = Vector2(0, -29) + aim_dir * 10.0
			scale_f = 1.05
	else:
		# idle / run: held ready
		if w.type == "melee":
			angle = rest_angle
			center = Vector2(facing * 11.0, -28.0) + Vector2(cos(angle), sin(angle)) * 6.0
			if absf(velocity.x) > 26.0 and is_on_floor():
				angle += sin(_anim * 13.0) * 0.08 * float(facing)
		else:
			angle = atan2(aim_dir.y, aim_dir.x) if aim_dir.length() > 0.1 else facing_angle
			center = Vector2(0, -29) + aim_dir * 10.0 + Vector2(facing * 4.0, 2.0)
	# draw the weapon sprite (64x64 cell, rotated around its centre)
	var region := Rect2((icon_idx % 8) * 64, (icon_idx / 8) * 64, 64, 64)
	var xform := Transform2D(angle + PI * 0.25, center)  # art was authored diagonally upward; adjust so it reads along the swing
	# tip direction adjustment: icons are diagonal (-45deg), rotating by +45deg aligns with +x
	draw_set_transform_matrix(Transform2D(angle + PI * 0.25, Vector2.ZERO).scaled(Vector2(scale_f, scale_f)))
	draw_texture_rect_region(_weapon_tex, Rect2(center - Vector2(32, 32), Vector2(64, 64)), region, col)
	draw_set_transform(Vector2.ZERO, 0.0, Vector2(1, 1))


func _weapon_tint(inst: Dictionary, w: Dictionary) -> Color:
	var skin := DB.skin_by_id(str(inst.get("skin", "rusted")))
	var tint: Color = skin.tint
	# blend lightly toward white so the base art stays readable
	var c := Color(lerpf(1.0, tint.r, 0.72), lerpf(1.0, tint.g, 0.72), lerpf(1.0, tint.b, 0.72), 1.0)
	# mod glow tinting: warm/cool bias
	var mods: Array = inst.get("mods", [])
	if "burning" in mods:
		c = Color(c.r * 1.08, c.g * 0.92, c.b * 0.82)
	elif "freezing" in mods:
		c = Color(c.r * 0.86, c.g * 1.0, c.b * 1.12)
	elif "poisonous" in mods:
		c = Color(c.r * 0.88, c.g * 1.08, c.b * 0.84)
	return c


func teleport_to(pos: Vector2) -> void:
	global_position = pos
	velocity = Vector2.ZERO
	state = ST_NORMAL
	attack_kind = ""
	heavy_charging = false
	special_lock = 0.0
	dash_timer = 0.0
	dash_is_roll = false
	dash_is_special = false
