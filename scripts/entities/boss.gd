extends CharacterBody2D
class_name Boss
## The eight major bosses of Elarion. Each uses a phase-driven pattern scheduler
## with telegraphed melee arcs, charges, beams, volleys, summons and delayed blasts.

const THEMES := {
	"iron_regent": Color("#c9d3e6"),
	"buried_titan": Color("#7fe6ff"),
	"hollow_stag": Color("#9be06a"),
	"silent_saint": Color("#ffe7a8"),
	"eternal_warden": Color("#ff8b3a"),
	"flame_devourer": Color("#ff5a2a"),
	"forgotten_king": Color("#b18cff"),
	"shattered_soul": Color("#bfe9ff"),
	"gloomroot_matriarch": Color("#9be07a"),
	"rimewrought_colossus": Color("#9fe6ff"),
	"fallen_seraph": Color("#ffe7a8"),
	"morning_star": Color("#ff5a6e"),
	"dying_god": Color("#ffe9c0"),
}
const BOSS_SCALE := {
	"iron_regent": 1.5, "buried_titan": 1.8, "hollow_stag": 1.56, "silent_saint": 1.5,
	"eternal_warden": 1.66, "flame_devourer": 1.7, "forgotten_king": 1.52, "shattered_soul": 1.56,
	"gloomroot_matriarch": 1.58, "rimewrought_colossus": 1.82,
	"fallen_seraph": 1.55, "morning_star": 1.56, "dying_god": 1.95,
}
const IDLE_SPEED := {
	"iron_regent": 92.0, "buried_titan": 50.0, "hollow_stag": 112.0, "silent_saint": 66.0,
	"eternal_warden": 98.0, "flame_devourer": 108.0, "forgotten_king": 102.0, "shattered_soul": 110.0,
	"gloomroot_matriarch": 108.0, "rimewrought_colossus": 54.0,
	"fallen_seraph": 68.0, "morning_star": 104.0, "dying_god": 62.0,
}
const PHASE_POOLS := {
	"iron_regent": [
		["sweep", "shield_charge", "sweep", "slam"],
		["sweep_double", "shield_charge", "summon", "slam", "ring_burst"],
	],
	"buried_titan": [
		["slam", "debris_rain", "core_beam", "ring_burst"],
		["slam", "debris_rain", "core_beam", "summon", "slam"],
	],
	"hollow_stag": [
		["antler_charge", "sweep", "summon", "antler_charge"],
		["antler_charge_double", "ring_burst", "sweep_double", "debris_rain", "summon"],
	],
	"silent_saint": [
		["bell_volley", "holy_beam", "sweep", "summon"],
		["bell_volley", "holy_beam", "ring_burst", "summon", "sweep_double"],
	],
	"eternal_warden": [
		["overhead_cleave", "sweep_double", "charge", "meteor_rain"],
		["overhead_cleave", "charge", "sweep_double", "meteor_rain", "summon"],
		["overhead_cleave", "charge_double", "meteor_rain", "ring_burst", "summon", "sweep_double"],
	],
	"flame_devourer": [
		["fire_breath", "fireball_fan", "slam", "ring_burst"],
		["fire_breath", "fireball_fan", "meteor_rain", "charge", "slam"],
	],
	"forgotten_king": [
		["teleport_slash", "spectral_waves", "sweep_double", "summon"],
		["teleport_slash_double", "spectral_waves", "meteor_rain", "summon", "ring_burst"],
	],
	"shattered_soul": [
		["mirror_blades", "teleport_slash", "sweep", "ring_burst"],
		["mirror_blades", "teleport_slash_double", "holy_beam", "spectral_waves", "sweep_double"],
		["mirror_blades", "teleport_slash_double", "ring_burst", "meteor_rain", "holy_beam"],
	],
}

var level = null
var main = null
var data: Dictionary = {}
var boss_id: String = "iron_regent"
var ai_id: String = "iron_regent"
var boss_name: String = ""
var title_text: String = ""
var sprite_index: int = 0
var is_boss: bool = true
var alive: bool = true
var hp: float = 720.0
var max_hp: float = 720.0
var damage: float = 16.0
var scale_f: float = 1.5
var hurt_radius: float = 38.0
var hurt_height: float = 96.0
var facing: int = -1
var arena: Rect2 = Rect2(0, 0, 800, 480)
var floor_y: float = 480.0
var phase_index: int = 0
var phase_thresholds: Array = []
var phase_flash_timer: float = 0.0
var state: String = "intro"
var intro_timer: float = 2.3
var attack_cd: float = 1.0
var dead_timer: float = 0.0
var hit_flash: float = 0.0
var slow_timer: float = 0.0
var exposed_timer: float = 0.0
var stagger_timer: float = 0.0
var transition_timer: float = 0.0
var _hidden: bool = false
var _show_attack_pose: bool = false
var _anim: float = 0.0
var _sheet: Texture2D = null
var _theme: Color = Color("#c9d3e6")

# pattern scheduling
var pattern: String = ""
var last_pattern: String = ""
var _forced_pattern: String = ""
var _pat_step: int = 0
var _pat_t: float = 0.0
var _pat_dur: float = 0.5
var _pat_total: int = 2
var _pat_hit: bool = false
var _pat_count: int = 0
var _atk_interval: float = 0.28

# pattern parameters
var _swing_count: int = 1
var _swing_radius: float = 150.0
var _swing_arc: float = 125.0
var _swing_windup: float = 0.55
var _swing_dmg: float = 1.0
var _swing_color: Color = Color("#ff5a4a")
var _end_recover: float = 0.6
var _end_expose: float = 0.0
var _end_expose_label: String = "WINDED!"
var _charge_count: int = 1
var _charge_windup: float = 0.66
var _charge_windup2: float = 0.34
var _charge_speed: float = 620.0
var _charge_time: float = 0.62
var _charge_width: float = 54.0
var _charge_parryable: bool = true
var _charge_dmg: float = 1.1
var _charge_dir: int = 1
var _slam_radius: float = 118.0
var _slam_target: Vector2 = Vector2.ZERO
var _rain_count: int = 6
var _rain_radius: float = 56.0
var _rain_dmg: float = 0.9
var _rain_color: Color = Color("#ff8b3a")
var _rain_element: String = "fire"
var _cast_mode: String = "ring"
var _cast_count: int = 12
var _cast_spread: float = 0.85
var _cast_speed: float = 340.0
var _cast_volleys: int = 1
var _cast_radius: float = 10.0
var _cast_kind: String = "orb"
var _cast_color: Color = Color("#ffcf6a")
var _cast_element: String = "physical"
var _beam_color: Color = Color("#ffe7a8")
var _beam_width: float = 42.0
var _beam_dmg: float = 1.15
var _beam_element: String = "holy"
var _beams: Array = []
var _beam_hits: Array = []
var _tp_count: int = 1
var _breath_dir: int = 1
var _breath_fx_t: float = 0.0
var _breath_hit_t: float = 0.0
var _tp_origin: Vector2 = Vector2.ZERO
var _adds: Array = []

# pending delayed explosions
var pending: Array = []
var statuses: Dictionary = {}


func setup(id: String, lvl, pos: Vector2, opts: Dictionary = {}) -> void:
	boss_id = id
	ai_id = str(DB.boss(id).get("ai", id))
	level = lvl
	data = DB.boss(id)
	boss_name = str(data.name)
	title_text = str(data.title)
	sprite_index = int(data.sprite)
	phase_thresholds = data.get("phases", [0.5])
	phase_index = 0
	scale_f = float(BOSS_SCALE.get(id, BOSS_SCALE.get(ai_id, 1.55)))
	hurt_radius = 25.0 * scale_f
	hurt_height = 60.0 * scale_f
	max_hp = float(data.hp)
	hp = max_hp
	damage = float(data.dmg)
	_theme = THEMES.get(id, THEMES.get(ai_id, Color("#c9d3e6")))
	_swing_color = Color("#ff5a4a")
	global_position = pos
	home_pos_fix()
	var ar = opts.get("arena", null)
	if ar is Rect2:
		set_arena(ar)
	else:
		set_arena(Rect2(global_position.x - 400.0, 0.0, 800.0, global_position.y))
	z_index = 19
	_anim = 0.0
	state = "intro"
	intro_timer = 2.35
	attack_cd = 0.8
	_hidden = false
	if level != null:
		level.enemies.append(self)


func home_pos_fix() -> void:
	pass


func set_arena(rect: Rect2) -> void:
	arena = rect
	floor_y = rect.end.y
	global_position.y = floor_y
	global_position.x = clampf(global_position.x, _arena_l(), _arena_r())


func _ready() -> void:
	add_to_group("enemies")
	_sheet = load("res://assets/sprites/bosses.png")
	collision_layer = 4
	collision_mask = 0
	Sfx.play("boss_intro_" + boss_id, -1.0)
	z_index = 19


func _exit_tree() -> void:
	if level != null and is_instance_valid(level):
		level.enemies.erase(self)


func _arena_l() -> float:
	return arena.position.x + hurt_radius + 18.0


func _arena_r() -> float:
	return arena.end.x - hurt_radius - 18.0


func get_center() -> Vector2:
	return global_position + Vector2(0.0, -hurt_height * 0.55)


func is_staggered() -> bool:
	return state == "stagger"


func is_weakened() -> bool:
	return alive and hp / max_hp <= 0.25


func can_be_executed() -> bool:
	return false


func execute_finisher(_by_player) -> void:
	pass


func apply_freeze(time: float) -> void:
	slow_timer = maxf(slow_timer, time * 0.8)


func apply_pull(_v: Vector2) -> void:
	pass


func pull_to(_target: Vector2) -> void:
	pass


func apply_stagger(_time: float) -> void:
	pass


func _spd() -> float:
	return 1.0 + 0.13 * float(phase_index)


func _dmg_phase() -> float:
	return 1.0 + 0.1 * float(phase_index)


func _slow_factor() -> float:
	return 0.72 if slow_timer > 0.0 else 1.0


# ===========================================================================
# DAMAGE / PHASES / DEATH
# ===========================================================================
func take_damage(amount: float, info: Dictionary = {}) -> Dictionary:
	if not alive:
		return {"hit": false, "dealt": 0.0, "killed": false, "blocked": false}
	if state in ["intro", "transition", "dead"] or _hidden:
		# invulnerable windows
		if not bool(info.get("silent", false)) and randf() < 0.25:
			level.fx.popup(get_center() + Vector2(0.0, -hurt_height * 0.5), "IMMUNE", Color("#9aa4b8"), 14, 0.4)
		return {"hit": false, "dealt": 0.0, "killed": false, "blocked": true}
	var is_dot: bool = bool(info.get("dot", false))
	var is_crit: bool = bool(info.get("crit", false))
	var mods: Array = info.get("mods", [])
	var final: float = amount
	if is_dot:
		final = amount
	else:
		final *= 0.93
		if exposed_timer > 0.0:
			final *= 1.5
		if state == "stagger":
			final *= 1.28
		if slow_timer > 0.0:
			final *= 1.05
	final = maxf(final, 1.0)
	hp -= final
	hit_flash = 0.1
	if not is_dot:
		# status application (bosses cannot be frozen/stunned but can burn, bleed or be slowed)
		if "freezing" in mods or str(info.get("status", "")) in ["freezing", "chill"]:
			slow_timer = maxf(slow_timer, 1.8)
		if "burning" in mods and not statuses.has("burn"):
			statuses["burn"] = {"time": 3.0, "tick": 0.5, "dps": 4.5}
		if "poisonous" in mods and not statuses.has("poison"):
			statuses["poison"] = {"time": 3.5, "tick": 0.5, "dps": 3.2}
		if "bleeding" in mods and not statuses.has("bleed"):
			statuses["bleed"] = {"time": 3.5, "tick": 0.5, "dps": 2.4}
		var col := Color("#ffd15a") if is_crit else Color("#fff2d6")
		if exposed_timer > 0.0:
			col = Color("#8fe9ff") if not is_crit else Color("#ffd15a")
		level.fx.damage_number(get_center() + Vector2(randf_range(-14, 14), -hurt_height * 0.45 - 14.0), final, is_crit, col)
		if exposed_timer > 0.0 and randf() < 0.25:
			level.fx.burst(get_center() + Vector2(randf_range(-14, 14), randf_range(-10, 10)), 2, Color("#9be9ff"), 110.0, 0.3, 0.0, 3.0)
		if state == "stagger":
			level.fx.burst(get_center() + Vector2(randf_range(-16, 16), randf_range(-16, 16)), 2, Color("#ffe6a8"), 120.0, 0.3, 0.0, 3.0)
	_after_hp_loss(info)
	return {"hit": true, "dealt": final, "killed": not alive, "blocked": false, "crit": is_crit}


func _after_hp_loss(info: Dictionary) -> void:
	if not alive:
		return
	if hp <= 0.0:
		_die(info)
		return
	var new_idx := 0
	for th in phase_thresholds:
		if hp / max_hp <= float(th):
			new_idx += 1
	if new_idx > phase_index:
		_enter_phase(new_idx)


func _enter_phase(new_idx: int) -> void:
	phase_index = new_idx
	state = "transition"
	transition_timer = 1.2
	phase_flash_timer = 2.2
	pattern = ""
	_show_attack_pose = false
	_hidden = false
	exposed_timer = 0.0
	stagger_timer = 0.0
	pending.clear()
	slow_timer = 0.0
	# clear the battlefield to make the transition a clean opening
	if level != null:
		level.clear_enemy_projectiles()
		if level.has_method("kill_summons_of"):
			level.kill_summons_of(self)
	_adds.clear()
	var c: Vector2 = get_center()
	level.fx.ring(c, 20.0, 300.0, _theme, 0.7, 9.0, 0.95, true)
	level.fx.ring(c, 10.0, 180.0, Color("#ffffff"), 0.45, 5.0, 0.9)
	level.fx.burst(c, 26, _theme, 300.0, 0.9, 60.0, 5.0, Vector2.ZERO, PI, true)
	level.add_camera_shake(11.0)
	Sfx.play("boss_roar", -1.0, 0.85 + 0.08 * phase_index)
	if Cfg.hitstop:
		level.hitstop(0.1)


func on_parried(_by_player) -> void:
	if not alive or state in ["intro", "transition", "dead", "stagger"] or _hidden:
		return
	pattern = ""
	_show_attack_pose = false
	exposed_timer = 0.0
	state = "stagger"
	stagger_timer = 1.45
	velocity = Vector2.ZERO
	var c: Vector2 = get_center()
	level.fx.popup(c + Vector2(0.0, -hurt_height * 0.45), "STAGGERED!", Color("#ffe6a8"), 22, 1.0)
	level.fx.ring(c, 12.0, 92.0, Color("#ffe6a8"), 0.35, 5.0, 0.9)
	level.fx.burst(c, 10, Color("#ffe6a8"), 190.0, 0.5, 80.0, 4.0, Vector2.ZERO, PI, true)
	attack_cd = 1.0


func _die(info: Dictionary) -> void:
	if not alive:
		return
	alive = false
	hp = 0.0
	state = "dead"
	dead_timer = 2.7
	pattern = ""
	pending.clear()
	_hidden = false
	_show_attack_pose = false
	exposed_timer = 0.0
	slow_timer = 0.0
	var c: Vector2 = get_center()
	level.fx.ring(c, 24.0, 340.0, _theme, 1.0, 11.0, 1.0, true)
	level.fx.ring(c, 14.0, 230.0, Color("#ffffff"), 0.55, 6.0, 0.95)
	level.fx.burst(c, 40, _theme, 360.0, 1.2, 80.0, 6.0, Vector2.ZERO, PI, true)
	level.fx.burst(c, 24, Color("#fff2d6"), 240.0, 0.9, 60.0, 4.0, Vector2.ZERO, PI, true)
	level.add_camera_shake(15.0)
	if Cfg.hitstop:
		level.hitstop(0.28)
	Sfx.play("boss_die_" + boss_id, 0.0)
	Sfx.play("explosion", -2.0, 0.7)
	if level.has_method("kill_summons_of"):
		level.kill_summons_of(self)
	level.on_boss_killed(self, info)


func _tick_statuses(delta: float) -> void:
	if not alive:
		return
	var any := false
	for key in statuses.keys():
		var s: Dictionary = statuses[key]
		any = true
		s["time"] = float(s.time) - delta
		s["tick"] = float(s.tick) - delta
		if float(s.tick) <= 0.0:
			s["tick"] = 0.5
			var amount: float = float(s.dps) * 0.5
			hp -= amount
			var col := Color("#ff9a45")
			if key == "poison": col = Color("#a4e85a")
			elif key == "bleed": col = Color("#ff5d6c")
			level.fx.damage_number(get_center() + Vector2(randf_range(-16, 16), -hurt_height * 0.45), amount, false, col)
			level.fx.burst(get_center() + Vector2(randf_range(-14, 14), randf_range(-12, 12)), 1, col, 50.0, 0.4, -40.0, 3.0)
		if float(s.time) <= 0.0:
			statuses.erase(key)
	if any:
		_after_hp_loss({})


# ===========================================================================
# PHYSICS
# ===========================================================================
func _physics_process(delta: float) -> void:
	_anim += delta
	hit_flash = maxf(hit_flash - delta, 0.0)
	slow_timer = maxf(slow_timer - delta, 0.0)
	phase_flash_timer = maxf(phase_flash_timer - delta, 0.0)
	_tick_pending(delta)
	if state == "dead":
		dead_timer -= delta
		if Cfg.fx_level() > 0 and randf() < 0.6:
			level.fx.burst(get_center() + Vector2(randf_range(-30, 30), randf_range(-30, 30)), 2, _theme, 100.0, 0.7, -70.0, 4.0, Vector2.ZERO, PI, true)
		if dead_timer <= 0.0:
			visible = false
			set_physics_process(false)
		queue_redraw()
		return
	if state == "intro":
		intro_timer -= delta
		facing = 1 if (level.player != null and is_instance_valid(level.player) and level.player.global_position.x >= global_position.x) else -1
		queue_redraw()
		if intro_timer <= 0.0:
			state = "idle"
			attack_cd = 0.55
		return
	_tick_statuses(delta)
	if not alive:
		queue_redraw()
		return
	global_position.y = floor_y
	match state:
		"transition":
			transition_timer -= delta
			if Cfg.fx_level() > 0 and randf() < 0.25:
				level.fx.burst(get_center() + Vector2(randf_range(-60, 60), randf_range(-40, 40)), 1, _theme, 120.0, 0.5, -90.0, 4.0, Vector2.ZERO, PI, true)
			if transition_timer <= 0.0:
				_end_transition()
		"stagger":
			stagger_timer -= delta
			if stagger_timer <= 0.0:
				state = "idle"
				attack_cd = 0.55
		"idle":
			_tick_idle(delta)
		"attack":
			_pat_t += delta
			_tick_pattern(delta)
			if state == "attack" and pattern != "" and _pat_t >= _pat_dur:
				if _pat_step + 1 >= _pat_total:
					_end_pattern()
				else:
					_pat_step += 1
					_pat_t = 0.0
					_pat_hit = false
					_setup_pat_step()
		_:
			state = "idle"
	global_position.x = clampf(global_position.x, _arena_l(), _arena_r())
	queue_redraw()


func _end_transition() -> void:
	state = "idle"
	attack_cd = 0.35
	phase_flash_timer = 2.0
	if ai_id == "eternal_warden":
		_forced_pattern = "overhead_cleave"


func _tick_idle(delta: float) -> void:
	var target = level.player
	if target == null or not is_instance_valid(target) or target.is_dead():
		return
	var dx: float = target.global_position.x - global_position.x
	facing = 1 if dx >= 0.0 else -1
	if exposed_timer > 0.0:
		exposed_timer -= delta
		attack_cd = maxf(attack_cd, exposed_timer)
		if exposed_timer <= 0.0:
			attack_cd = 0.45
		return
	var ideal_gap: float = 150.0
	var spd: float = float(IDLE_SPEED.get(boss_id, IDLE_SPEED.get(ai_id, 90.0))) * (1.0 + 0.14 * phase_index) * _slow_factor()
	if absf(dx) > ideal_gap:
		global_position.x += sign(dx) * spd * delta
	attack_cd -= delta * _slow_factor()
	if attack_cd <= 0.0:
		_start_pattern(_pick_pattern())


func _pick_pattern() -> String:
	if _forced_pattern != "":
		var fp: String = _forced_pattern
		_forced_pattern = ""
		return fp
	var pools: Array = PHASE_POOLS.get(ai_id, PHASE_POOLS.get(boss_id, [["sweep"]]))
	var pool: Array = pools[mini(phase_index, pools.size() - 1)]
	if pool.size() > 1 and last_pattern != "":
		for attempt in range(4):
			var cand: String = pool[randi() % pool.size()]
			if cand != last_pattern:
				return cand
	return pool[randi() % pool.size()]


# ===========================================================================
# PATTERN SETUP
# ===========================================================================
func _start_pattern(pid: String) -> void:
	if pattern != "":
		last_pattern = pattern
	pattern = pid
	_pat_step = 0
	_pat_t = 0.0
	_pat_hit = false
	_pat_count = 0
	_show_attack_pose = true
	state = "attack"
	# defaults
	_end_recover = 0.62
	_end_expose = 0.0
	_end_expose_label = "WINDED!"
	_swing_count = 1
	_swing_radius = 150.0
	_swing_arc = 125.0
	_swing_windup = 0.55
	_swing_dmg = 1.0
	_charge_count = 1
	_charge_windup = 0.66
	_charge_speed = 620.0
	_charge_time = 0.62
	_charge_width = 54.0
	_charge_parryable = true
	_charge_dmg = 1.1
	_slam_radius = 118.0
	_rain_count = 6
	_rain_radius = 56.0
	_rain_dmg = 0.9
	_rain_color = _theme
	_rain_element = "physical"
	_cast_mode = "ring"
	_cast_count = 12
	_cast_spread = 0.85
	_cast_speed = 340.0
	_cast_volleys = 1
	_cast_radius = 10.0
	_cast_kind = "orb"
	_cast_color = _theme
	_cast_element = "physical"
	_beam_color = _theme
	_beam_width = 42.0
	_beam_dmg = 1.15
	_beam_element = "holy"
	_tp_count = 1
	match pid:
		"sweep":
			_pat_total = 2
		"sweep_double":
			_swing_count = 2 if phase_index < 2 else 3
			_pat_total = _swing_count * 2
			_swing_windup = 0.48
			_end_recover = 0.55
		"overhead_cleave":
			_pat_total = 2
			_swing_radius = 192.0
			_swing_arc = 96.0
			_swing_windup = 0.78
			_swing_dmg = 1.45
			_swing_color = Color("#ff7a3a")
			_end_recover = 0.7
		"shield_charge":
			_pat_total = 2
			_charge_windup = 0.66
			_charge_speed = 610.0 + 45.0 * phase_index
			_charge_time = 0.72
			_charge_width = 56.0
			_charge_parryable = false
			_charge_dmg = 1.15
			_end_recover = 0.7
			_end_expose = 0.8
			_end_expose_label = "OFF BALANCE!"
		"charge":
			_pat_total = 2
			_charge_windup = 0.62
			_charge_speed = 610.0 + 50.0 * phase_index
			_charge_time = 0.62
			_charge_width = 50.0
			_charge_parryable = true
			_charge_dmg = 1.2
			_end_recover = 0.62
		"charge_double":
			_pat_total = 4
			_charge_count = 2
			_charge_windup = 0.58
			_charge_windup2 = 0.32
			_charge_speed = 640.0 + 50.0 * phase_index
			_charge_time = 0.56
			_charge_width = 50.0
			_charge_parryable = true
			_charge_dmg = 1.2
			_end_recover = 0.65
		"antler_charge":
			_pat_total = 2
			_charge_windup = 0.7
			_charge_speed = 690.0
			_charge_time = 0.7
			_charge_width = 70.0
			_charge_parryable = false
			_charge_dmg = 1.25
			_end_recover = 0.5
			_end_expose = 1.8
			_end_expose_label = "WINDED!"
			_swing_color = Color("#9be06a")
		"antler_charge_double":
			_pat_total = 4
			_charge_count = 2
			_charge_windup = 0.64
			_charge_windup2 = 0.36
			_charge_speed = 720.0
			_charge_time = 0.62
			_charge_width = 70.0
			_charge_parryable = false
			_charge_dmg = 1.25
			_end_recover = 0.5
			_end_expose = 1.8
			_end_expose_label = "WINDED!"
		"slam":
			_pat_total = 2
			_slam_radius = 118.0 if ai_id != "buried_titan" else 132.0
			_end_recover = 0.72
			if ai_id == "buried_titan":
				_end_expose = 2.8
				_end_expose_label = "CORE EXPOSED!"
			elif ai_id == "flame_devourer":
				_end_recover = 0.85
		"debris_rain", "meteor_rain":
			_pat_total = 2
			_rain_count = 6 + 2 * phase_index
			if pid == "meteor_rain":
				_rain_count += 2
				_rain_radius = 62.0
			if ai_id == "hollow_stag":
				_rain_color = Color("#a4e85a")
				_rain_element = "poison"
				_rain_radius = 50.0
			elif ai_id == "buried_titan":
				_rain_color = Color("#9be9ff")
				_rain_element = "ice"
			elif ai_id == "silent_saint":
				_rain_color = Color("#ffe7a8")
				_rain_element = "holy"
			elif ai_id == "forgotten_king":
				_rain_color = Color("#b18cff")
				_rain_element = "void"
			elif ai_id == "shattered_soul":
				_rain_color = Color("#bfe9ff")
				_rain_element = "holy"
			elif ai_id in ["eternal_warden", "flame_devourer", "iron_regent"]:
				_rain_color = Color("#ff8b3a") if ai_id != "iron_regent" else Color("#c9d3e6")
				_rain_element = "fire" if ai_id != "iron_regent" else "physical"
			_end_recover = 0.65
		"ring_burst":
			_pat_total = 2
			_cast_mode = "ring"
			_cast_count = 12 + 2 * phase_index
			_cast_speed = 300.0 + 30.0 * phase_index
			_cast_volleys = 2 if phase_index > 0 or ai_id in ["silent_saint", "shattered_soul"] else 1
			_cast_kind = "orb"
			_atk_interval = 0.42
			_setup_cast_theme()
			_end_recover = 0.62
		"fireball_fan":
			_pat_total = 2
			_cast_mode = "fan"
			_cast_count = 5 + phase_index
			_cast_spread = 0.95
			_cast_speed = 360.0
			_cast_volleys = 2
			_cast_kind = "fire_orb"
			_cast_color = Color("#ff7a32")
			_cast_element = "fire"
			_atk_interval = 0.36
			_end_recover = 0.62
		"shoot_fan":
			_pat_total = 2
			_cast_mode = "fan"
			_cast_count = 5
			_cast_spread = 0.8
			_cast_speed = 350.0
			_cast_volleys = 2
			_setup_cast_theme()
			_atk_interval = 0.32
			_end_recover = 0.58
		"spectral_waves":
			_pat_total = 2
			_cast_mode = "waves"
			_cast_count = 3
			_cast_spread = 0.55
			_cast_speed = 330.0
			_cast_volleys = 2
			_cast_kind = "orb"
			_cast_color = Color("#b18cff")
			_cast_element = "void"
			_atk_interval = 0.42
			_end_recover = 0.62
		"bell_volley":
			_pat_total = 2
			_cast_mode = "bell"
			_cast_count = 4
			_cast_spread = PI
			_cast_speed = 240.0
			_cast_volleys = 3
			_cast_kind = "orb"
			_cast_color = Color("#ffe7a8")
			_cast_element = "holy"
			_atk_interval = 0.4
			_end_recover = 0.64
		"mirror_blades":
			_pat_total = 2
			_cast_mode = "mirror"
			_cast_count = 8
			_cast_spread = 0.35
			_cast_speed = 380.0
			_cast_volleys = 3
			_cast_kind = "shard"
			_cast_color = Color("#cfe9ff")
			_cast_element = "holy"
			_atk_interval = 0.36
			_end_recover = 0.58
		"holy_beam", "core_beam":
			_pat_total = 2
			_beam_width = 42.0
			_beam_dmg = 1.15
			_beam_element = "holy"
			if pid == "core_beam":
				_beam_width = 36.0
				_beam_element = "ice"
				_beam_dmg = 1.1
				_beam_color = Color("#7fe6ff")
			else:
				_beam_color = Color("#ffe7a8") if ai_id != "shattered_soul" else Color("#bfe9ff")
			_end_recover = 0.68
		"fire_breath":
			_pat_total = 2
			_end_recover = 0.78
			_end_expose = 0.8
			_end_expose_label = "EXPOSED!"
		"teleport_slash":
			_pat_total = 3
			_swing_radius = 168.0
			_swing_arc = 122.0
			_swing_dmg = 1.15
			_end_recover = 0.55
		"teleport_slash_double":
			_pat_total = 6
			_tp_count = 2
			_swing_radius = 172.0
			_swing_arc = 122.0
			_swing_dmg = 1.18
			_end_recover = 0.5
		"summon":
			_pat_total = 2
			_end_recover = 0.55
		_:
			_pat_total = 2
	_setup_pat_step()


func _setup_cast_theme() -> void:
	match boss_id:
		"iron_regent":
			_cast_color = Color("#d5def0"); _cast_element = "physical"; _cast_kind = "bolt"
		"buried_titan":
			_cast_color = Color("#9be9ff"); _cast_element = "ice"; _cast_kind = "shard"
		"hollow_stag":
			_cast_color = Color("#a4e85a"); _cast_element = "poison"; _cast_kind = "thorn"
		"silent_saint":
			_cast_color = Color("#ffe7a8"); _cast_element = "holy"; _cast_kind = "orb"
		"eternal_warden":
			_cast_color = Color("#ff8b3a"); _cast_element = "fire"; _cast_kind = "fire_orb"
		"flame_devourer":
			_cast_color = Color("#ff6a2a"); _cast_element = "fire"; _cast_kind = "fire_orb"
		"forgotten_king":
			_cast_color = Color("#b18cff"); _cast_element = "void"; _cast_kind = "dark_orb"
		"shattered_soul":
			_cast_color = Color("#cfe9ff"); _cast_element = "holy"; _cast_kind = "orb"
		"gloomroot_matriarch":
			_cast_color = Color("#b6f27a"); _cast_element = "poison"; _cast_kind = "thorn"
		"rimewrought_colossus":
			_cast_color = Color("#a8e4ff"); _cast_element = "ice"; _cast_kind = "shard"
		"fallen_seraph":
			_cast_color = Color("#ffe7a8"); _cast_element = "holy"; _cast_kind = "orb"
		"morning_star":
			_cast_color = Color("#ff6a5a"); _cast_element = "fire"; _cast_kind = "fire_orb"
		"dying_god":
			_cast_color = Color("#ffe9c0"); _cast_element = "holy"; _cast_kind = "orb"


func _setup_pat_step() -> void:
	var spd: float = _spd()
	var target = level.player
	var pcenter: Vector2 = get_center()
	if target != null and is_instance_valid(target):
		pcenter = target.global_position + Vector2(0, -24.0)
	match pattern:
		"sweep", "sweep_double", "overhead_cleave":
			if _pat_step % 2 == 0:
				if target != null and is_instance_valid(target):
					facing = 1 if target.global_position.x >= global_position.x else -1
				_pat_dur = _swing_windup / spd
				_show_attack_pose = true
				level.fx.telegraph_arc(get_center(), _swing_radius, facing, _swing_color, _pat_dur, _swing_arc)
				Sfx.play("enemy_telegraph", -5.0, 0.62 + 0.05 * phase_index)
			else:
				_pat_dur = 0.17
				var c: Vector2 = get_center()
				level.fx.slash(c, facing, -_swing_arc * 0.5, _swing_arc * 0.5, _swing_radius, _theme, 0.24, "arc", 11.0)
				level.fx.burst(c + Vector2(facing * _swing_radius * 0.6, 0.0), 6, _theme, 160.0, 0.3, 30.0, 4.0, Vector2(facing, 0.0), 0.7)
				level.add_camera_shake(3.5)
				Sfx.play_var("atk_duskrend", 0.7, 0.85, -2.0)
				_hit_player_arc(_swing_radius, _swing_arc, _swing_dmg, {"parryable": true, "heavy": true, "element": "physical", "kind": "sweep"})
		"shield_charge", "charge", "charge_double", "antler_charge", "antler_charge_double":
			if _pat_step % 2 == 0:
				if target != null and is_instance_valid(target):
					facing = 1 if target.global_position.x >= global_position.x else -1
				var wu: float = _charge_windup if _pat_step == 0 else _charge_windup2
				_pat_dur = wu / spd
				_show_attack_pose = true
				var c2: Vector2 = get_center()
				var reach: float = 660.0
				var col := Color("#ff8a3a") if pattern in ["shield_charge", "antler_charge", "antler_charge_double"] else Color("#ff5a4a")
				level.fx.telegraph_line(c2, c2 + Vector2(facing * reach, 0.0), _charge_width, _pat_dur, col)
				Sfx.play("enemy_telegraph", -4.0, 0.6 + 0.05 * phase_index)
				if pattern in ["antler_charge", "antler_charge_double"]:
					level.fx.burst(global_position + Vector2(-facing * 20.0, -6.0), 5, Color("#8a6b52"), 120.0, 0.4, 160.0, 3.0)
			else:
				if target != null and is_instance_valid(target):
					facing = 1 if target.global_position.x >= global_position.x else -1
				_charge_dir = facing
				_pat_dur = _charge_time / spd
				_pat_hit = false
				_show_attack_pose = true
				var c3: Vector2 = get_center()
				level.fx.ring(c3, 8.0, 46.0, _theme, 0.25, 4.0, 0.8)
				Sfx.play_var("dash", 0.55, 0.7, 0.0)
		"slam":
			if _pat_step == 0:
				if target != null and is_instance_valid(target):
					facing = 1 if target.global_position.x >= global_position.x else -1
				_pat_dur = 0.86 / spd
				_show_attack_pose = true
				var tx: float = clampf(target.global_position.x if target != null and is_instance_valid(target) else global_position.x, arena.position.x + 70.0, arena.end.x - 70.0)
				_slam_target = Vector2(tx, floor_y - 4.0)
				level.fx.telegraph_circle(_slam_target, _slam_radius, _pat_dur, Color("#ff5a4a"))
				Sfx.play("enemy_telegraph", -5.0, 0.58)
			else:
				_pat_dur = 0.36
				global_position.x = clampf(_slam_target.x, _arena_l(), _arena_r())
				level.fx.explosion(_slam_target, _slam_radius, _rain_color)
				level.fx.ring(_slam_target, 14.0, _slam_radius + 18.0, _theme, 0.38, 6.0, 0.9)
				level.add_camera_shake(11.0)
				Sfx.play("slam", 0.0, 0.85)
				_hit_player_circle(_slam_target + Vector2(0.0, -8.0), _slam_radius, 1.25, {"parryable": false, "hazard": true, "element": "physical", "kind": "slam"})
				# shockwaves racing along the floor
				for s in [-1, 1]:
					var wx: float = global_position.x + float(s) * (hurt_radius + 10.0)
					level.spawn_projectile({"kind": "wave", "team": "enemy", "pos": Vector2(wx, floor_y - 16.0), "dir": Vector2(float(s), 0.0), "speed": 410.0, "damage": damage * 0.78, "radius": 20.0, "ttl": 2.2, "pierce": 99, "color": _rain_color, "source_enemy": self, "parryable": true, "element": "physical", "knockback": 170.0, "heavy": true})
				if phase_index > 0 and ai_id in ["flame_devourer", "eternal_warden"]:
					for i in range(4):
						var ang: float = -PI * 0.5 + (float(i) - 1.5) * 0.35
						_fire_shot("fire_orb", _slam_target + Vector2(0.0, -20.0), Vector2.RIGHT.rotated(ang), 300.0, 0.7, 10.0, Color("#ff7a32"), "fire")
		"debris_rain", "meteor_rain":
			if _pat_step == 0:
				_pat_dur = 0.56 / spd
				_show_attack_pose = true
				level.fx.telegraph_circle(get_center(), 64.0, _pat_dur, _rain_color)
				level.fx.ring(get_center(), 10.0, 80.0, _rain_color, 0.4, 5.0, 0.85)
				Sfx.play("magic", -5.0, 0.62)
				Sfx.play("enemy_telegraph", -6.0, 0.6)
			else:
				_pat_dur = 0.95
				_sched_rain(pcenter)
		"ring_burst", "fireball_fan", "shoot_fan", "spectral_waves", "bell_volley", "mirror_blades":
			if _pat_step == 0:
				_pat_dur = 0.52 / spd
				_show_attack_pose = true
				if target != null and is_instance_valid(target):
					facing = 1 if target.global_position.x >= global_position.x else -1
				if _cast_mode in ["ring", "mirror", "bell"]:
					level.fx.telegraph_circle(get_center(), 66.0, _pat_dur, _cast_color)
				else:
					level.fx.telegraph_line(get_center(), pcenter, 8.0, _pat_dur, _cast_color)
				level.fx.ring(get_center(), 8.0, 56.0, _cast_color, 0.35, 4.0, 0.8)
				Sfx.play("enemy_telegraph", -6.0, 0.72)
			else:
				_pat_dur = _atk_interval * float(_cast_volleys) + 0.25
				_pat_count = 0
				_show_attack_pose = true
		"holy_beam", "core_beam":
			if _pat_step == 0:
				_pat_dur = 0.8 / spd
				_show_attack_pose = true
				_beams.clear()
				_beam_hits.clear()
				if pattern == "core_beam":
					if target != null and is_instance_valid(target):
						facing = 1 if target.global_position.x >= global_position.x else -1
					var origin: Vector2 = get_center()
					var aim: Vector2 = pcenter - origin
					if aim.length() < 10.0:
						aim = Vector2(facing, 0.0)
					aim = aim.normalized()
					_beams.append({"a": origin, "b": origin + aim * 900.0})
				else:
					var lane_y: float = clampf(pcenter.y, arena.position.y + 110.0, floor_y - 34.0)
					var al: float = arena.position.x + 12.0
					var ar: float = arena.end.x - 12.0
					_beams.append({"a": Vector2(al, lane_y), "b": Vector2(ar, lane_y)})
					if phase_index > 0 or ai_id == "shattered_soul":
						_beams.append({"a": Vector2(al, lane_y - 88.0), "b": Vector2(ar, lane_y - 88.0)})
				for bm in _beams:
					_beam_hits.append(false)
					level.fx.telegraph_line(bm.a, bm.b, _beam_width, _pat_dur, _beam_color)
				Sfx.play("enemy_telegraph", -4.0, 0.66)
				Sfx.play("magic", -8.0, 0.7)
			else:
				_pat_dur = 0.3
				for bm in _beams:
					level.fx.beam(bm.a, bm.b, _beam_color, _beam_width, _pat_dur * 0.95, 0.95)
					level.fx.beam(bm.a, bm.b, Color("#ffffff"), _beam_width * 0.35, _pat_dur * 0.95, 0.95)
				level.add_camera_shake(5.0)
				Sfx.play("wave" if pattern == "core_beam" else "lightning", -3.0, 0.8)
				Sfx.play("fire" if pattern == "core_beam" else "magic", -6.0, 0.6)
		"fire_breath":
			if _pat_step == 0:
				if target != null and is_instance_valid(target):
					facing = 1 if target.global_position.x >= global_position.x else -1
				_pat_dur = 0.7 / spd
				_show_attack_pose = true
				level.fx.telegraph_arc(get_center(), 312.0, facing, Color("#ff8a3a"), _pat_dur, 68.0)
				Sfx.play("boss_roar", -4.0, 1.05)
				Sfx.play("enemy_telegraph", -5.0, 0.55)
			else:
				_pat_dur = 1.2
				_breath_dir = facing
				_breath_fx_t = 0.0
				_breath_hit_t = 0.0
				_show_attack_pose = true
				level.add_camera_shake(3.0)
				Sfx.play("fire", -3.0, 0.7)
		"teleport_slash", "teleport_slash_double":
			_pat_dur = 0.42 / spd
			if _pat_step % 3 == 0:
				_vanish()
				_pat_dur = 0.42 / spd
			elif _pat_step % 3 == 1:
				_reappear_near_player()
				if target != null and is_instance_valid(target):
					facing = 1 if target.global_position.x >= global_position.x else -1
				_pat_dur = 0.45 / spd
				_show_attack_pose = true
				level.fx.telegraph_arc(get_center(), _swing_radius, facing, Color("#ff5a4a"), _pat_dur, _swing_arc)
				Sfx.play("enemy_telegraph", -5.0, 0.68)
			else:
				_pat_dur = 0.17
				_show_attack_pose = true
				var c4: Vector2 = get_center()
				level.fx.slash(c4, facing, -_swing_arc * 0.5, _swing_arc * 0.5, _swing_radius, _theme, 0.24, "arc", 11.0)
				level.add_camera_shake(4.0)
				Sfx.play_var("atk_duskrend", 0.72, 0.86, -2.0)
				_hit_player_arc(_swing_radius, _swing_arc, _swing_dmg, {"parryable": true, "heavy": true, "element": "void" if ai_id == "forgotten_king" else "physical", "kind": "slash"})
				if _pat_step + 1 >= _pat_total:
					# last strike done; schedule recovery after this step
					pass
		"summon":
			if _pat_step == 0:
				_pat_dur = 0.62 / spd
				_show_attack_pose = true
				level.fx.telegraph_circle(get_center(), 112.0, _pat_dur, _theme)
				level.fx.ring(get_center(), 12.0, 120.0, _theme, 0.5, 5.0, 0.85)
				Sfx.play("enemy_telegraph", -6.0, 0.72)
			else:
				_pat_dur = 0.4
				_summon_adds()
				Sfx.play("summon", -2.0, 0.85)
		_:
			_pat_dur = 0.5


# ===========================================================================
# PATTERN TICKING
# ===========================================================================
func _tick_pattern(delta: float) -> void:
	var target = level.player
	if target == null or not is_instance_valid(target):
		return
	var pcenter: Vector2 = target.global_position + Vector2(0.0, -24.0)
	var center: Vector2 = get_center()
	match pattern:
		"sweep", "sweep_double", "overhead_cleave", "teleport_slash", "teleport_slash_double":
			pass
		"shield_charge", "charge", "charge_double", "antler_charge", "antler_charge_double":
			if _pat_step % 2 == 1:
				var spd_c: float = _charge_speed * (1.0 + 0.08 * phase_index)
				global_position.x += float(_charge_dir) * spd_c * delta
				if Cfg.fx_level() > 0 and randf() < 0.7:
					level.fx.burst(global_position + Vector2(0.0, -12.0), 1, _theme, 50.0, 0.3, 60.0, 3.0)
				var hit_wall: bool = global_position.x <= _arena_l() + 1.0 or global_position.x >= _arena_r() - 1.0
				if not _pat_hit:
					if absf(target.global_position.x - global_position.x) <= hurt_radius + 18.0 and target.global_position.y >= floor_y - 84.0:
						_pat_hit = true
						target.take_damage(damage * _charge_dmg * _dmg_phase(), center, {"parryable": _charge_parryable, "heavy": true, "element": "physical", "kind": "charge", "source": self, "hazard": false})
						if state == "stagger":
							return
				if hit_wall:
					global_position.x = clampf(global_position.x, _arena_l(), _arena_r())
					level.add_camera_shake(8.0)
					level.fx.burst(center + Vector2(float(_charge_dir) * hurt_radius, 0.0), 12, _rain_color, 200.0, 0.45, 160.0, 4.0, Vector2(-float(_charge_dir), -0.3), 1.2)
					Sfx.play("slam", -2.0, 0.95)
					_pat_t = _pat_dur
		"slam":
			if _pat_step == 0:
				global_position.x = move_toward(global_position.x, _slam_target.x, 520.0 * delta)
		"debris_rain", "meteor_rain":
			pass
		"ring_burst", "fireball_fan", "shoot_fan", "spectral_waves", "bell_volley", "mirror_blades":
			if _pat_step == 1:
				var t0: float = 0.04
				while _pat_count < _cast_volleys and _pat_t >= t0 + float(_pat_count) * _atk_interval:
					_fire_cast_volley(pcenter)
					_pat_count += 1
		"holy_beam", "core_beam":
			if _pat_step == 1:
				for i in range(_beams.size()):
					if bool(_beam_hits[i]):
						continue
					var bm: Dictionary = _beams[i]
					var a: Vector2 = bm.a
					var b: Vector2 = bm.b
					var closest: Vector2 = Geometry2D.get_closest_point_to_segment(pcenter, a, b)
					if pcenter.distance_to(closest) <= _beam_width * 0.5 + 10.0:
						_beam_hits[i] = true
						target.take_damage(damage * _beam_dmg * _dmg_phase(), closest, {"parryable": false, "hazard": false, "element": _beam_element, "kind": "beam", "source": self})
						if state == "stagger":
							return
		"fire_breath":
			if _pat_step == 1:
				var dur: float = maxf(_pat_dur, 0.01)
				var prog: float = clampf(_pat_t / dur, 0.0, 1.0)
				var sweep: float = lerpf(-0.55, 0.55, prog)
				_breath_fx_t -= delta
				if _breath_fx_t <= 0.0:
					_breath_fx_t = 0.07
					var deg_s: float = rad_to_deg(sweep)
					level.fx.slash(center, _breath_dir, deg_s - 20.0, deg_s + 20.0, 312.0, Color("#ff8a32"), 0.2, "arc", 22.0, 0.78)
					level.fx.slash(center, _breath_dir, deg_s - 10.0, deg_s + 10.0, 300.0, Color("#ffd86a"), 0.16, "arc", 9.0, 0.85)
					if randf() < 0.5:
						var base_ang: float = 0.0 if _breath_dir > 0 else PI
						var epos: Vector2 = center + Vector2(cos(base_ang + sweep), sin(base_ang + sweep) * 0.7) * 300.0
						level.fx.burst(epos, 2, Color("#ffb347"), 90.0, 0.4, 40.0, 4.0, Vector2(0.0, -1.0), 1.0, true)
				_breath_hit_t -= delta
				if _breath_hit_t <= 0.0:
					_breath_hit_t = 0.34
					var rel: Vector2 = pcenter - center
					var base_ang2: float = 0.0 if _breath_dir > 0 else PI
					var diff: float = wrapf(rel.angle() - (base_ang2 + sweep), -PI, PI)
					if rel.length() <= 318.0 and absf(diff) <= 0.66:
						target.take_damage(damage * 0.62 * _dmg_phase(), center, {"parryable": false, "hazard": false, "element": "fire", "kind": "breath", "source": self})
						if state == "stagger":
							return
		"summon":
			pass


func _sched_rain(pcenter: Vector2) -> void:
	var c: Vector2 = get_center()
	level.fx.ring(c, 16.0, 180.0, _rain_color, 0.5, 7.0, 0.9)
	level.fx.burst(c, 14, _rain_color, 230.0, 0.6, 40.0, 4.0, Vector2.ZERO, PI, true)
	Sfx.play("boss_roar", -6.0, 1.1)
	var w: float = arena.end.x - arena.position.x
	for i in range(_rain_count):
		var px: float
		if i == 0:
			px = pcenter.x
		elif i == 1:
			px = pcenter.x + (90.0 if pcenter.x < arena.position.x + w * 0.5 else -90.0)
		else:
			px = arena.position.x + 70.0 + randf() * maxf(w - 140.0, 40.0)
		px = clampf(px, arena.position.x + 44.0, arena.end.x - 44.0)
		var delay: float = 0.62 + float(i) * 0.1 + randf() * 0.18
		var blast_pos := Vector2(px, floor_y - 6.0)
		_add_blast(blast_pos, _rain_radius, delay, _rain_dmg, _rain_color, _rain_element)
		if _rain_element == "fire" or _rain_element == "poison":
			_add_blast(blast_pos, _rain_radius * 0.8, delay + 0.55, _rain_dmg * 0.45, _rain_color, _rain_element)


func _add_blast(pos: Vector2, radius: float, delay: float, dmg_mult: float, color: Color, element: String, opts: Dictionary = {}) -> void:
	pending.append({"pos": pos, "radius": radius, "timer": delay, "delay": delay, "dmg": damage * dmg_mult * _dmg_phase(), "color": color, "element": element, "done": false, "opts": opts})
	level.fx.telegraph_circle(pos, radius, delay, color)


func _tick_pending(delta: float) -> void:
	if pending.is_empty():
		return
	var still: Array = []
	for p in pending:
		if bool(p.done):
			continue
		p.timer = float(p.timer) - delta
		if float(p.timer) <= 0.0:
			p.done = true
			level.fx.explosion(p.pos, float(p.radius), p.color)
			if Cfg.fx_level() > 0:
				level.fx.burst(p.pos, 6, p.color, 140.0, 0.4, 120.0, 4.0, Vector2(0.0, -0.6), 1.4, true)
			level.add_camera_shake(3.0)
			Sfx.play_var("explosion", 0.85, 1.05, -8.0)
			if alive and state != "dead" and level.player != null and is_instance_valid(level.player) and not level.player.is_dead():
				_hit_player_circle(p.pos, float(p.radius), 1.0, {"damage_override": p.dmg, "parryable": false, "hazard": true, "element": p.element, "kind": "blast"})
		else:
			still.append(p)
	pending = still


func _fire_cast_volley(pcenter: Vector2) -> void:
	var origin: Vector2 = get_center()
	var aim: Vector2 = pcenter - origin
	if aim.length() < 4.0:
		aim = Vector2(facing, 0.0)
	aim = aim.normalized()
	match _cast_mode:
		"ring":
			var off: float = randf() * TAU if _pat_count == 0 else 0.2 * float(_pat_count)
			for i in range(_cast_count):
				var ang: float = off + TAU * float(i) / float(_cast_count)
				_fire_shot(_cast_kind, origin + Vector2(cos(ang), sin(ang)) * (hurt_radius * 0.6), Vector2.RIGHT.rotated(ang), _cast_speed, 0.8, _cast_radius, _cast_color, _cast_element)
			Sfx.play("magic", -5.0, 0.9)
		"fan":
			for i in range(_cast_count):
				var f: float = 0.0
				if _cast_count > 1:
					f = float(i) / float(_cast_count - 1) - 0.5
				var dir: Vector2 = aim.rotated(f * _cast_spread)
				_fire_shot(_cast_kind, origin + dir * (hurt_radius * 0.5 + 6.0), dir, _cast_speed, 0.85, _cast_radius, _cast_color, _cast_element)
			Sfx.play("fire" if _cast_element == "fire" else "shoot", -5.0, 0.9)
		"waves":
			# three spectral orbs in a fan + a shockwave rolling toward the player
			for i in range(_cast_count):
				var f2: float = float(i) - float(_cast_count - 1) * 0.5
				var dir2: Vector2 = aim.rotated(f2 * _cast_spread * 0.5)
				_fire_shot(_cast_kind, origin + dir2 * (hurt_radius * 0.5 + 6.0), dir2, _cast_speed, 0.82, _cast_radius, _cast_color, _cast_element)
			var wdir: int = 1 if pcenter.x >= global_position.x else -1
			level.spawn_projectile({"kind": "wave", "team": "enemy", "pos": Vector2(global_position.x + float(wdir) * (hurt_radius + 10.0), floor_y - 16.0), "dir": Vector2(float(wdir), 0.0), "speed": 420.0, "damage": damage * 0.8 * _dmg_phase(), "radius": 20.0, "ttl": 2.0, "pierce": 99, "color": _cast_color, "source_enemy": self, "parryable": true, "element": _cast_element, "knockback": 160.0, "heavy": true})
			Sfx.play("void", -4.0, 0.9)
		"bell":
			var wdir2: int = 1 if pcenter.x >= global_position.x else -1
			level.spawn_projectile({"kind": "wave", "team": "enemy", "pos": Vector2(global_position.x + float(wdir2) * (hurt_radius + 10.0), floor_y - 16.0), "dir": Vector2(float(wdir2), 0.0), "speed": 420.0 + 30.0 * _pat_count, "damage": damage * 0.85 * _dmg_phase(), "radius": 22.0, "ttl": 2.2, "pierce": 99, "color": Color("#fff0b8"), "source_enemy": self, "parryable": true, "element": "holy", "knockback": 180.0, "heavy": true})
			for i in range(_cast_count):
				var ang2: float = TAU * float(i) / float(_cast_count) + 0.6 * float(_pat_count)
				_fire_shot("orb", origin + Vector2(cos(ang2), sin(ang2)) * (hurt_radius * 0.5), Vector2.RIGHT.rotated(ang2), _cast_speed, 0.7, 11.0, _cast_color, "holy")
			Sfx.play("bell", -2.0, 0.85 + 0.05 * _pat_count)
		"mirror":
			if _pat_count % 2 == 0:
				var off2: float = randf() * TAU
				for i in range(_cast_count):
					var ang3: float = off2 + TAU * float(i) / float(_cast_count)
					_fire_shot("shard", origin + Vector2(cos(ang3), sin(ang3)) * (hurt_radius * 0.6), Vector2.RIGHT.rotated(ang3), _cast_speed, 0.78, 9.0, _cast_color, _cast_element)
			else:
				for i in range(_cast_count):
					var f3: float = float(i) - float(_cast_count - 1) * 0.5
					var dir3: Vector2 = aim.rotated(f3 * _cast_spread)
					_fire_shot("shard", origin + dir3 * (hurt_radius * 0.5 + 6.0), dir3, _cast_speed + 60.0, 0.85, 9.0, _cast_color, _cast_element)
			Sfx.play("magic", -5.0, 1.05)


func _fire_shot(kind: String, pos: Vector2, dir: Vector2, speed: float, dmg_mult: float, radius: float, color: Color, element: String) -> void:
	level.spawn_projectile({
		"kind": kind, "team": "enemy", "pos": pos, "dir": dir.normalized(), "speed": speed,
		"damage": damage * dmg_mult * _dmg_phase(), "radius": radius, "ttl": 3.4, "pierce": 0,
		"color": color, "source_enemy": self, "parryable": true, "element": element,
		"knockback": 130.0, "heavy": true,
	})


func _hit_player_arc(radius: float, arc_deg: float, dmg_mult: float, opts: Dictionary) -> bool:
	var target = level.player
	if target == null or not is_instance_valid(target) or target.is_dead():
		return false
	var center: Vector2 = get_center()
	var pcenter: Vector2 = target.global_position + Vector2(0.0, -24.0)
	var rel: Vector2 = pcenter - center
	var half: float = deg_to_rad(arc_deg * 0.5)
	var fwd := Vector2(float(facing), 0.0)
	if rel.length() <= radius + 14.0 and (rel.length() <= 26.0 or fwd.dot(rel.normalized()) >= cos(half)):
		target.take_damage(damage * dmg_mult * _dmg_phase(), center + Vector2(float(facing) * 26.0, 0.0), opts)
		return true
	return false


func _hit_player_circle(pos: Vector2, radius: float, dmg_mult: float, opts: Dictionary) -> bool:
	var target = level.player
	if target == null or not is_instance_valid(target) or target.is_dead():
		return false
	var pcenter: Vector2 = target.global_position + Vector2(0.0, -24.0)
	if pcenter.distance_to(pos) <= radius + 12.0:
		var dmg: float = float(opts.get("damage_override", damage * dmg_mult * _dmg_phase()))
		var o: Dictionary = opts.duplicate()
		o.erase("damage_override")
		o["source"] = self
		target.take_damage(dmg, pos, o)
		return true
	return false


func _vanish() -> void:
	var c: Vector2 = get_center()
	level.fx.ring(c, 10.0, 70.0, _theme, 0.3, 5.0, 0.9)
	level.fx.burst(c, 14, _theme, 190.0, 0.5, 0.0, 4.0, Vector2.ZERO, PI, true)
	_hidden = true
	_show_attack_pose = false
	Sfx.play("teleport", -3.0, 0.85)


func _reappear_near_player() -> void:
	var target = level.player
	var side: float = -1.0 if target.facing > 0 else 1.0
	var px: float = target.global_position.x + side * 118.0
	if px < arena.position.x + 60.0 or px > arena.end.x - 60.0:
		px = target.global_position.x - side * 118.0
	px = clampf(px, _arena_l(), _arena_r())
	global_position = Vector2(px, floor_y)
	_hidden = false
	_show_attack_pose = true
	var c: Vector2 = get_center()
	level.fx.ring(c, 6.0, 56.0, _theme, 0.3, 5.0, 0.9)
	level.fx.burst(c, 12, _theme, 170.0, 0.45, 0.0, 4.0, Vector2.ZERO, PI, true)
	Sfx.play("teleport", -4.0, 1.05)


func _summon_adds() -> void:
	var adds: Array = []
	match boss_id:
		"iron_regent": adds = ["fallen_soldier", "rust_knight"]
		"buried_titan": adds = ["cave_crawler", "crystal_spider"]
		"hollow_stag": adds = ["thorn_stalker", "phantom_wolf"]
		"silent_saint": adds = ["drowned_knight", "bell_wraith"]
		"eternal_warden": adds = ["elite_ash_guard", "corrupted_mage"]
		"flame_devourer": adds = ["flame_golem", "flame_mage"]
		"forgotten_king": adds = ["fallen_soldier", "void_assassin"]
		"shattered_soul": adds = ["void_assassin", "phantom_wolf"]
		"gloomroot_matriarch": adds = ["thorn_stalker", "cave_crawler"]
		"rimewrought_colossus": adds = ["crystal_spider", "drowned_knight"]
		"fallen_seraph": adds = ["bell_wraith", "corrupted_paladin"]
		"morning_star": adds = ["void_assassin", "flame_brute"]
		"dying_god": adds = ["corrupted_guardian", "flame_mage"]
	if adds.is_empty():
		return
	# prune dead references
	var live: Array = []
	for a in _adds:
		if is_instance_valid(a) and a.alive:
			live.append(a)
	_adds = live
	var cap: int = 2 + (1 if phase_index >= 1 else 0)
	var to_spawn: int = mini(cap - _adds.size(), 2)
	if to_spawn <= 0:
		level.fx.popup(get_center() + Vector2(0.0, -hurt_height * 0.45), "NO ROOM", Color("#9aa4b8"), 14, 0.5)
		return
	for i in range(to_spawn):
		var aid: String = adds[i % adds.size()]
		var sx: float = global_position.x + (-1.0 if i == 0 else 1.0) * (90.0 + 26.0 * float(_pat_count))
		sx = clampf(sx, arena.position.x + 46.0, arena.end.x - 46.0)
		var e = level.spawn_enemy(aid, Vector2(sx, floor_y), {"summoned": true, "summoner": self})
		if e != null:
			_adds.append(e)
			level.fx.ring(Vector2(sx, floor_y - 20.0), 8.0, 52.0, _theme, 0.4, 4.0, 0.9)
			level.fx.burst(Vector2(sx, floor_y - 20.0), 8, _theme, 140.0, 0.45, 140.0, 4.0, Vector2.ZERO, PI, true)


func _end_pattern() -> void:
	pattern = ""
	_show_attack_pose = false
	state = "idle"
	attack_cd = _end_recover
	if _end_expose > 0.0:
		_set_exposed(_end_expose, _end_expose_label)


func _set_exposed(time: float, label: String) -> void:
	exposed_timer = maxf(exposed_timer, time)
	attack_cd = maxf(attack_cd, exposed_timer)
	level.fx.popup(get_center() + Vector2(0.0, -hurt_height * 0.55), label, Color("#9be9ff"), 24, 1.2)
	level.fx.ring(get_center(), 12.0, 84.0, Color("#9be9ff"), 0.4, 5.0, 0.9)
	level.fx.burst(get_center(), 12, Color("#9be9ff"), 170.0, 0.5, 0.0, 4.0, Vector2.ZERO, PI, true)


# ===========================================================================
# DRAW
# ===========================================================================
func _draw() -> void:
	if _sheet == null:
		return
	if _hidden:
		# faint distortion where the boss will reappear
		var pulse: float = 0.35 + 0.25 * sin(_anim * 16.0)
		draw_arc(Vector2.ZERO, 26.0, 0.0, TAU, 18, Color(_theme.r, _theme.g, _theme.b, pulse), 2.5)
		return
	if state == "dead" and dead_timer <= 0.0:
		return
	var s: float = scale_f
	var atk_pose: bool = _show_attack_pose and state == "attack"
	var frame: int = 1 if atk_pose else 0
	var src := Rect2(float(sprite_index) * 128.0, float(frame) * 128.0, 128.0, 128.0)
	var col := Color(1, 1, 1, 1)
	if hit_flash > 0.0:
		col = Color(1.0, 0.78, 0.72, 1.0)
	elif state == "transition":
		col = Color(1.0, 0.95, 0.8, 1.0)
	elif state == "stagger":
		col = Color(0.82, 0.9, 1.0, 1.0)
	elif exposed_timer > 0.0:
		col = Color(1.0, 1.0, 1.0 + 0.1 * absf(sin(_anim * 12.0)), 1.0)
	elif state == "idle":
		col = Color(1, 1, 1, 1)
	var alpha: float = 1.0
	if state == "intro":
		alpha = clampf(1.0 - intro_timer / 2.35, 0.12, 1.0)
	elif state == "dead":
		alpha = clampf(dead_timer / 0.9, 0.0, 1.0)
	col.a = alpha
	# shadow
	draw_set_transform(Vector2(0.0, -2.0), 0.0, Vector2(1.0, 0.32))
	draw_circle(Vector2.ZERO, hurt_radius * 0.95, Color(0.0, 0.0, 0.0, 0.36 * alpha))
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	# floor aura ring in theme colour
	var aura_a: float = (0.34 + 0.12 * sin(_anim * 3.0)) * alpha
	draw_arc(Vector2(0.0, -4.0), hurt_radius + 18.0 + 4.0 * sin(_anim * 2.3), 0.0, TAU, 32, Color(_theme.r, _theme.g, _theme.b, aura_a), 3.0)
	if state == "transition":
		draw_arc(Vector2(0.0, -hurt_size_h() * 0.5), hurt_radius + 42.0 + 16.0 * sin(_anim * 9.0), 0.0, TAU, 36, Color(_theme.r, _theme.g, _theme.b, 0.75), 6.0)
	# body
	var yoff: float = 0.0
	if state == "dead":
		yoff = (1.0 - clampf(dead_timer / 2.7, 0.0, 1.0)) * 16.0
	var dst := Rect2(-64.0 * s, -122.0 * s + yoff, 128.0 * s, 128.0 * s)
	if facing < 0:
		draw_set_transform(Vector2.ZERO, 0.0, Vector2(-1, 1))
		draw_texture_rect_region(_sheet, dst, src, col)
		draw_set_transform(Vector2.ZERO, 0.0, Vector2(1, 1))
	else:
		draw_texture_rect_region(_sheet, dst, src, col)
	# exposed core marker
	if exposed_timer > 0.0 and alive:
		var cy: float = -hurt_height * 0.58
		var glow: float = 6.0 + 2.5 * sin(_anim * 14.0)
		draw_circle(Vector2(0.0, cy), glow, Color(0.6, 0.94, 1.0, 0.75))
		draw_circle(Vector2(0.0, cy), glow * 0.45, Color(1, 1, 1, 0.95))
		draw_arc(Vector2(0.0, cy), glow + 5.0, 0.0, TAU, 16, Color(0.6, 0.94, 1.0, 0.55), 2.0)
	# stagger swirl
	if state == "stagger":
		var t: float = _anim * 5.5
		for i in range(4):
			var a2: float = t + float(i) * PI * 0.5
			draw_circle(Vector2(cos(a2) * 24.0, -hurt_height - 16.0 + sin(a2) * 6.0), 3.6, Color("#ffe6a8"))
	# attack windup warning glint
	if atk_pose:
		var pulse2: float = 0.5 + 0.5 * absf(sin(_anim * 18.0))
		draw_arc(Vector2(0.0, -hurt_height * 0.55), hurt_radius + 16.0, 0.0, TAU, 26, Color(1.0, 0.4, 0.32, 0.35 + 0.35 * pulse2), 2.5)
	# status pips
	var px: float = -10.0
	for key in statuses.keys():
		var scol := Color("#ff8b32")
		if key == "poison": scol = Color("#8de04a")
		elif key == "bleed": scol = Color("#e24a5c")
		draw_circle(Vector2(px, -hurt_height - 34.0), 3.5, scol)
		px += 10.0
	if slow_timer > 0.0:
		draw_circle(Vector2(px, -hurt_height - 34.0), 3.5, Color("#8fe9ff"))


func hurt_size_h() -> float:
	return hurt_height
