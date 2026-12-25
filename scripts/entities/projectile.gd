extends Node2D
class_name Projectile
## Lightweight data-driven projectile used by weapons, enemies and bosses.
## Handles flight, tile collision, homing, explosions, status effects and parry reflection.

var level = null
var team: String = "player"           # "player" | "enemy"
var kind: String = "orb"
var special: String = ""              # "singularity" | "ground_fire" | "sky_javelin" | ""
var vel: Vector2 = Vector2.ZERO
var speed: float = 400.0
var radius: float = 8.0
var damage: float = 10.0
var base_damage: float = 10.0
var ttl: float = 1.2
var max_ttl: float = 1.2
var age: float = 0.0
var pierce_left: int = 0
var explode_radius: float = 0.0
var explode_mult: float = 0.75
var homing: float = 0.0
var gravity: float = 0.0
var pull: float = 0.0
var status: String = ""
var status_time: float = 0.0
var raw_mods: Array = []
var color: Color = Color("#ffd9a0")
var element: String = "physical"
var crit: bool = false
var crit_chance: float = 0.0
var crit_mult: float = 1.75
var heavy: bool = false
var charged: bool = false
var guard_break: bool = false
var knockback: float = 80.0
var heal_on_hit: float = 0.0
var stagger_mult: float = 1.0
var source_player = null
var source_enemy = null
var source_weapon: Dictionary = {}
var parryable: bool = true
var hit_ids: Dictionary = {}
var dead: bool = false
var rotate_visual: bool = true
var start_pos: Vector2 = Vector2.ZERO
var tick_timer: float = 0.0
var delay: float = 0.0
var phase: float = 0.0
var bounce: bool = false
var color_override: Color = Color(0, 0, 0, 0)
var split_on_end: int = 0
var split_kind: String = "ice"
var _trail_timer: float = 0.0
var _spin: float = 0.0
var spin_speed: float = 0.0
var _exploded: bool = false
var ground_y: float = 0.0
var target_pos: Vector2 = Vector2.ZERO
var fuse_started: bool = false
var hit_count: int = 0
var fixed_dir: Vector2 = Vector2.ZERO
var invulnerable_to_parry: bool = false
var leave_fire: bool = false
var leave_fire_radius: float = 80.0
var ttl_fire: float = 2.5


func setup(cfg: Dictionary, lvl) -> void:
	level = lvl
	for k in cfg:
		if k == "dir":
			continue
		set(k, cfg[k])
	base_damage = damage
	if cfg.has("start_pos"):
		position = cfg.start_pos
		global_position = cfg.start_pos
	start_pos = position
	max_ttl = ttl
	if cfg.has("dir"):
		var d: Vector2 = cfg.dir
		if d.length() < 0.01:
			d = Vector2.RIGHT
		fixed_dir = d.normalized()
		vel = fixed_dir * speed
	adopt_visual_defaults()


func adopt_visual_defaults() -> void:
	if kind == "arrow":
		rotate_visual = true
	elif kind == "flame":
		radius = maxf(radius, 12.0)
	elif kind == "singularity" or kind == "ground_fire" or kind == "sky_javelin":
		rotate_visual = false
	match kind:
		"arrow": element = "physical"
		"bolt": element = "physical"
		"dagger", "phantom": element = "physical"
		"javelin": element = "fire"
		"fire_bolt", "fire_orb", "flame": element = "fire"
		"ice", "frost_orb": element = "ice"
		"void_orb": element = "void"
		"blood": element = "blood"
		"wave": element = "holy"
		"dark_orb": element = "void"
		"poison": element = "poison"
		"orb": element = "physical"
		"shard": element = "physical"
		"bone": element = "physical"
		"ring": element = "holy"
		"thorn": element = "poison"


func _ready() -> void:
	z_index = 42
	z_as_relative = false
	position = start_pos
	if special == "sky_javelin" or kind == "sky_javelin":
		queue_redraw()


func _physics_process(delta: float) -> void:
	if dead:
		return
	if level == null:
		return
	age += delta
	phase += delta * 10.0
	if rotate_visual:
		rotation = vel.angle() if vel.length() > 1.0 else rotation
	_spin += spin_speed * delta
	# --- stationary special fields ---
	if special == "singularity":
		_tick_singularity(delta)
		return
	if special == "ground_fire":
		_tick_ground_fire(delta)
		return
	if kind == "sky_javelin":
		_tick_sky_javelin(delta)
		return
	# --- homing ---
	if homing > 0.0:
		var target = _nearest_target(460.0)
		if target != null:
			var to_t: Vector2 = target - position
			if to_t.length() > 4.0:
				var desired: Vector2 = to_t.normalized()
				var cur := vel.normalized()
				var want_angle := cur.angle() + clampf(cur.angle_to(desired), -homing * delta, homing * delta)
				vel = Vector2(cos(want_angle), sin(want_angle)) * maxf(speed, vel.length())
	# --- gravity ---
	if gravity > 0.0:
		vel.y += gravity * delta
	# --- pull effect on nearby enemies ---
	if pull > 0.0 and team == "player":
		for e in level.enemies:
			if is_instance_valid(e) and e.alive:
				var d: Vector2 = e.position - position
				if d.length() < 110.0 and d.length() > 6.0:
					e.apply_pull(-d.normalized() * pull * delta * 2.2)
	# --- move and collide ---
	var next_pos := position + vel * delta
	if level.is_solid_px(next_pos.x, next_pos.y):
		# step back a bit and detonate / die
		if split_on_end > 0 and not _exploded:
			_exploded = true
			_split()
		elif explode_radius > 0.0:
			_explode(position)
		else:
			level.fx.burst(position, 3, color, 80.0, 0.25, 0.0, 3.0)
		_die()
		return
	position = next_pos
	# --- trail ---
	_trail_timer -= delta
	if _trail_timer <= 0.0:
		_trail_timer = 0.045 if kind in ["flame", "fire_orb", "fire_bolt", "javelin"] else 0.07
		if Cfg.fx_level() > 0:
			level.fx.burst(position, 1, color, 22.0, 0.28, -10.0, 3.0)
			if special == "split_orb" or kind == "frost_orb":
				level.fx.burst(position, 1, Color("#d9fbff"), 15.0, 0.3, 0.0, 2.5, Vector2.ZERO, PI, true)
	# --- team collisions ---
	if team == "player":
		_check_enemy_hits(delta)
	else:
		_check_player_hit(delta)
	# range / lifetime
	if age >= ttl and not dead:
		_on_expire()


func _tick_singularity(delta: float) -> void:
	ttl -= delta
	_tick_timer(delta)
	var center := start_pos
	var rr: float = 165.0
	for e in level.enemies:
		if not is_instance_valid(e) or not e.alive:
			continue
		var d: Vector2 = (center - e.position) + Vector2(0, 0)
		var dist: float = d.length()
		if dist < rr and dist > 8.0:
			e.apply_pull(d.normalized() * 190.0 * delta)
			if not hit_ids.has(e.get_instance_id() + 100000 * int(age / 0.22)):
				pass
	if not hit_ids.has(-int(age / 0.22)):
		hit_ids[-int(age / 0.22)] = true
		for e in level.enemies:
			if is_instance_valid(e) and e.alive and e.position.distance_to(center) < rr:
				_damage_enemy(e, damage * 0.4, Vector2.ZERO, true)
	if ttl <= 0.0:
		level.fx.ring(center, rr * 0.3, rr * 1.2, Color("#c59aff"), 0.32, 5.0)
		level.fx.burst(center, 10, Color("#b084ff"), 170.0, 0.45, 0.0, 4.0)
		_die()


func _tick_ground_fire(delta: float) -> void:
	ttl -= delta
	tick_timer -= delta
	if tick_timer <= 0.0:
		tick_timer = 0.32
		for e in level.enemies:
			if is_instance_valid(e) and e.alive and e.position.distance_to(start_pos) < radius + 10.0:
				_damage_enemy(e, damage * 0.45, start_pos, true)
		if Cfg.fx_level() > 0:
			level.fx.burst(start_pos + Vector2(randf_range(-radius * 0.7, radius * 0.7), 0), 2, Color("#ff9a45"), 60.0, 0.5, -150.0, 4.0)
	if ttl <= 0.0:
		_die()


func _tick_sky_javelin(delta: float) -> void:
	ttl -= delta
	if not fuse_started:
		fuse_started = true
		level.fx.telegraph_circle(start_pos + Vector2(0, 4), explode_radius, delay, Color("#ff9a45"))
	if age >= delay:
		level.fx.ring(start_pos, 10.0, explode_radius, color, 0.3, 6.0, 0.9, true)
		level.fx.beam(start_pos + Vector2(0, -520), start_pos, color, 12.0, 0.2)
		level.fx.explosion(start_pos, explode_radius, color)
		Sfx.play_var("explosion", 0.9, 1.1, -5.0)
		_area_damage(start_pos, explode_radius, damage)
		_die()


func _tick_timer(_delta: float) -> void:
	pass


func _check_enemy_hits(_delta: float) -> void:
	for e in level.enemies:
		if not is_instance_valid(e) or not e.alive:
			continue
		var eid: int = e.get_instance_id()
		if hit_ids.has(eid):
			continue
		var ecenter: Vector2 = e.position + Vector2(0, -e.hurt_height * 0.5)
		var hit_r: float = radius + e.hurt_radius
		if position.distance_to(ecenter) <= hit_r or position.distance_to(e.position + Vector2(0, -10)) <= hit_r:
			_handle_enemy_hit(e, eid)
			if dead:
				return


func _handle_enemy_hit(e, eid: int) -> void:
	hit_ids[eid] = true
	hit_count += 1
	var do_crit := crit or (crit_chance > 0.0 and randf() < crit_chance)
	var dmg := damage * (crit_mult if do_crit else 1.0)
	var kb := vel.normalized() * knockback if vel.length() > 0.01 else Vector2.RIGHT * knockback
	_damage_enemy(e, dmg, kb, false, do_crit)
	if heal_on_hit > 0.0 and source_player != null and is_instance_valid(source_player):
		source_player.heal(heal_on_hit * (2.0 if do_crit else 1.0))
	if explode_radius > 0.0:
		_explode(position, eid)
		_die()
		return
	pierce_left -= 1
	if pierce_left < 0:
		_die()


func _damage_enemy(e, dmg: float, kb_vec: Vector2, is_special_tick: bool = false, forced_crit: bool = false) -> void:
	if not is_instance_valid(e) or not e.alive:
		return
	var info := {
		"source": source_player, "source_pos": position, "crit": forced_crit, "mods": raw_mods, "element": element,
		"knockback": kb_vec, "heavy": heavy, "charged": charged, "guard_break": guard_break, "projectile": true,
		"stagger_mult": stagger_mult, "special_tick": is_special_tick, "no_status": is_special_tick and special != "",
	}
	var res: Dictionary = e.take_damage(dmg, info)
	if res.get("blocked", false) and explode_radius > 0.0:
		pass


func _check_player_hit(_delta: float) -> void:
	if level.player == null or not is_instance_valid(level.player):
		return
	var p = level.player
	if p.is_dead():
		return
	var pcenter: Vector2 = p.global_position + Vector2(0, -24)
	if position.distance_to(pcenter) <= radius + 16.0:
		var res: String = p.take_damage(damage, position, {"element": element, "parryable": parryable, "projectile": self, "source": source_enemy, "dot": false})
		if res == "parried":
			return
		elif res == "hit" or res == "dead":
			if explode_radius > 0.0:
				_explode(position)
			pierce_left -= 1
			if pierce_left < 0:
				_die()
		# on "dodged" / "ignored" leave the projectile alive so it can hit later


func reflect(by_player) -> void:
	team = "player"
	source_player = by_player
	crit = true
	chance_guard(1.4)
	damage = base_damage * 2.4
	hit_ids.clear()
	age = 0.0
	ttl = 1.8
	parryable = false
	var target = _nearest_target(700.0)
	if target != null:
		var d: Vector2 = (target - position)
		if d.length() > 1.0:
			vel = d.normalized() * maxf(speed * 1.35, 500.0)
			fixed_dir = vel.normalized()
	else:
		vel = -vel * 1.35
		fixed_dir = vel.normalized()
	color = Color("#bfe9ff")
	radius = maxf(radius, 10.0)
	pierce_left = maxi(pierce_left, 1)
	level.fx.ring(position, 8.0, 42.0, Color("#bfe9ff"), 0.25, 4.0)
	Sfx.play("parry_success", 0.0, 1.1)


func chance_guard(mult: float) -> void:
	speed = maxf(speed * mult, vel.length() * mult)


func _explode(pos: Vector2, skip_eid: int = -1) -> void:
	if _exploded:
		return
	_exploded = true
	level.fx.explosion(pos, explode_radius, color)
	Sfx.play_var("explosion", 0.85, 1.15, -4.0)
	_area_damage(pos, explode_radius, damage * explode_mult, skip_eid)
	if leave_fire:
		if team == "enemy":
			level.spawn_poison_pool(Vector2(pos.x, pos.y + 16.0), 58.0, minf(damage * 0.35, 14.0), 2.2)
		else:
			level.spawn_projectile({"kind": "ground_fire", "special": "ground_fire", "team": team, "pos": Vector2(pos.x, pos.y + 18.0), "dir": Vector2.RIGHT, "speed": 0.0, "damage": damage, "radius": leave_fire_radius, "ttl": ttl_fire, "color": Color("#ff8b32"), "source_player": source_player, "mods": raw_mods, "pierce": 99})
	if team == "enemy" and kind == "poison":
		level.spawn_poison_pool(Vector2(pos.x, pos.y + 16.0), 56.0, minf(damage * 0.3, 12.0), 2.4)


func _area_damage(pos: Vector2, rad: float, dmg: float, skip_eid: int = -1) -> void:
	if team == "player":
		for e in level.enemies:
			if not is_instance_valid(e) or not e.alive:
				continue
			if e.get_instance_id() == skip_eid:
				continue
			var ecenter: Vector2 = e.position + Vector2(0, -e.hurt_height * 0.5)
			if ecenter.distance_to(pos) <= rad + e.hurt_radius * 0.5:
				_damage_enemy(e, dmg, (ecenter - pos).normalized() * knockback * 0.8, true)
	else:
		if level.player != null and is_instance_valid(level.player):
			var pc: Vector2 = level.player.global_position + Vector2(0, -24)
			if pc.distance_to(pos) <= rad + 12.0:
				level.player.take_damage(dmg, pos, {"element": element, "parryable": false, "dot": false})


func _on_expire() -> void:
	if split_on_end > 0:
		_split()
	elif explode_radius > 0.0:
		_explode(position)
	_die()


func _split() -> void:
	var dmg_shard: float = damage * 0.55
	for i in range(split_on_end):
		var ang: float = TAU * float(i) / float(split_on_end) + randf_range(-0.15, 0.15)
		level.spawn_projectile({
			"kind": split_kind, "team": team, "pos": position, "dir": Vector2(cos(ang), sin(ang)), "speed": 520.0,
			"damage": dmg_shard, "radius": 7.0, "ttl": 0.55, "color": color, "pierce": 0, "mods": raw_mods, "status": "freezing",
			"status_time": 1.5, "source": source_player, "source_weapon": source_weapon, "knockback": 60.0, "crit": crit,
			"crit_chance": crit_chance, "crit_mult": crit_mult, "element": "ice", "heal_on_hit": heal_on_hit,
		})


func _nearest_target(max_dist: float) -> Variant:
	var best = null
	var best_d := max_dist
	if team == "player":
		for e in level.enemies:
			if is_instance_valid(e) and e.alive:
				var d: float = e.position.distance_to(position)
				if d < best_d:
					best_d = d
					best = e.position + Vector2(0, -e.hurt_height * 0.5)
	else:
		if level.player != null and is_instance_valid(level.player) and level.player.state != level.player.ST_DEAD:
			var d: float = level.player.global_position.distance_to(position)
			if d < best_d:
				return level.player.global_position + Vector2(0, -24)
	return best


func _die() -> void:
	if dead:
		return
	dead = true
	queue_free()


func _exit_tree() -> void:
	if level != null and is_instance_valid(level):
		level.projectiles.erase(self)


func _process(_delta: float) -> void:
	if not dead:
		queue_redraw()


func _draw() -> void:
	var col: Color = color
	var pulse: float = 0.85 + 0.15 * sin(phase * 1.7)
	match kind:
		"singularity":
			draw_circle(Vector2.ZERO, 150.0, Color(col.r * 0.3, col.g * 0.2, col.b * 0.5, 0.10))
			for i in range(3):
				var rr: float = 36.0 + i * 20.0 + sin(phase * 0.7 + i) * 7.0
				draw_arc(Vector2.ZERO, rr, phase * (0.8 + i * 0.4), phase * (0.8 + i * 0.4) + PI * 1.35, 20, Color(col.r, col.g, col.b, 0.55 - i * 0.12), 3.0, true)
			draw_circle(Vector2.ZERO, 26.0, Color(0.05, 0.02, 0.1, 0.95))
			draw_circle(Vector2.ZERO, 18.0 * pulse, Color(col.r, col.g, col.b, 0.95))
			draw_circle(Vector2.ZERO, 8.0, Color(1, 1, 1, 0.9))
			return
		"ground_fire":
			for i in range(6):
				var ox: float = -radius * 0.75 + (i * radius * 1.5 / 5.0)
				var h: float = 22.0 + sin(phase * 1.1 + i * 1.3) * 10.0
				draw_colored_polygon([Vector2(ox - 11, 0), Vector2(ox + sin(phase + i) * 5.0, -h), Vector2(ox + 11, 0)], Color(1.0, 0.55, 0.2, 0.75))
				draw_colored_polygon([Vector2(ox - 5, 0), Vector2(ox + sin(phase + i) * 3.0, -h * 0.6), Vector2(ox + 5, 0)], Color(1.0, 0.86, 0.45, 0.9))
			draw_arc(Vector2.ZERO, radius, 0, TAU, 24, Color(1.0, 0.5, 0.2, 0.45), 3.0, true)
			return
		"sky_javelin":
			# telegraph is drawn by FxLayer; draw the falling spear streak just before impact
			if age > delay * 0.45:
				var prog: float = clampf((age - delay * 0.45) / (delay * 0.55), 0.0, 1.0)
				var tip := Vector2.ZERO
				var tail := Vector2(0, -220.0 * (1.0 - prog))
				draw_line(tip + tail, tip, Color(col.r, col.g, col.b, 0.85), 8.0 * (0.4 + 0.6 * prog), true)
				draw_line(tip + tail, tip, Color(1, 1, 1, 0.8), 2.5, true)
			return
	if rotate_visual:
		# shapes drawn pointing +x; node rotation follows velocity
		pass
	match kind:
		"arrow", "bolt", "javelin":
			var ln: float = 18.0 if kind != "javelin" else 26.0
			draw_line(Vector2(-ln, 0), Vector2(ln * 0.7, 0), Color(col.r, col.g, col.b, 0.45), 7.0, true)
			draw_line(Vector2(-ln, 0), Vector2(ln * 0.7, 0), Color(col.r, col.g, col.b, 0.95), 3.0, true)
			draw_colored_polygon([Vector2(ln, 0), Vector2(ln * 0.5, -5), Vector2(ln * 0.5, 5)], Color(1, 1, 1, 0.95))
			if kind == "javelin":
				draw_colored_polygon([Vector2(-ln, 0), Vector2(-ln - 8, -8), Vector2(-ln + 3, 0), Vector2(-ln - 8, 8)], col)
			elif kind == "bolt":
				draw_line(Vector2(-ln, -4), Vector2(-ln, 4), col, 2.0)
			else:
				draw_line(Vector2(-ln, -3), Vector2(-ln + 3, 0), col, 2.0)
				draw_line(Vector2(-ln, 3), Vector2(-ln + 3, 0), col, 2.0)
		"dagger", "phantom":
			var c := col
			if kind == "phantom":
				c.a = 0.82
			draw_colored_polygon([Vector2(15, 0), Vector2(2, -5), Vector2(-10, -2), Vector2(-10, 2), Vector2(2, 5)], c)
			draw_colored_polygon([Vector2(15, 0), Vector2(4, -2), Vector2(-6, 0)], Color(1, 1, 1, 0.85))
			draw_line(Vector2(-10, -4), Vector2(-10, 4), Color(0.75, 0.62, 0.35, 1), 3.0)
			if kind == "phantom":
				draw_line(Vector2(-16, 0), Vector2(-44, 0), Color(c.r, c.g, c.b, 0.35), 3.0, true)
		"flame":
			for i in range(3):
				var rr: float = radius * (0.7 + i * 0.22) * pulse
				draw_circle(Vector2(-i * 5.0, 0), rr, Color(col.r, col.g + i * 0.08, col.b + i * 0.1, 0.35 + i * 0.18))
			draw_circle(Vector2(2, 0), radius * 0.5, Color(1, 0.95, 0.75, 0.9))
		"wave", "ring":
			# tall crescent / ring wall
			var hgt: float = radius * 1.7
			for i in range(3):
				var rr: float = radius * (1.0 - i * 0.22)
				draw_arc(Vector2.ZERO, rr, -PI * 0.46, PI * 0.46, 14, Color(col.r, col.g, col.b, 0.35 + i * 0.22), 6.0 - i * 1.5, true)
			draw_arc(Vector2.ZERO, radius * 0.55, -PI * 0.4, PI * 0.4, 12, Color(1, 1, 1, 0.75), 2.0, true)
			draw_circle(Vector2(0, 0), 3.0, Color(1, 1, 1, 0.8))
		"ice", "shard":
			draw_colored_polygon([Vector2(16, 0), Vector2(2, -5), Vector2(-11, 0), Vector2(2, 5)], Color(col.r, col.g, col.b, 0.95))
			draw_colored_polygon([Vector2(16, 0), Vector2(2, -2), Vector2(-6, 0)], Color(1, 1, 1, 0.9))
			draw_line(Vector2(-11, 0), Vector2(-24, 0), Color(col.r, col.g, col.b, 0.4), 3.0, true)
		"blood":
			draw_circle(Vector2.ZERO, radius, Color(col.r, col.g, col.b, 0.4))
			draw_circle(Vector2.ZERO, radius * 0.72, col)
			draw_circle(Vector2(2, -2), radius * 0.32, Color(1, 0.8, 0.8, 0.9))
			draw_line(Vector2(-radius - 12, 0), Vector2(-radius, 0), Color(col.r, col.g, col.b, 0.45), 4.0, true)
		"fire_bolt", "fire_orb", "orb", "soul_orb", "eye_orb":
			draw_circle(Vector2.ZERO, radius * 1.75, Color(col.r, col.g, col.b, 0.14))
			draw_circle(Vector2.ZERO, radius * 1.1, Color(col.r, col.g, col.b, 0.5))
			draw_circle(Vector2.ZERO, radius * 0.8 * pulse, col)
			draw_circle(Vector2(radius * 0.22, -radius * 0.22), radius * 0.34, Color(1, 1, 1, 0.9))
			draw_line(Vector2(-radius * 2.0, 0), Vector2(-radius, 0), Color(col.r, col.g, col.b, 0.45), radius * 0.8, true)
			if kind == "fire_orb" or kind == "fire_bolt":
				draw_colored_polygon([Vector2(-radius - 6, 0), Vector2(-radius - 22, -6), Vector2(-radius - 15, 0), Vector2(-radius - 22, 6)], Color(1.0, 0.55, 0.2, 0.8))
		"void_orb", "dark_orb":
			draw_circle(Vector2.ZERO, radius * 2.0, Color(col.r * 0.5, col.g * 0.3, col.b * 0.8, 0.16))
			draw_circle(Vector2.ZERO, radius * 1.1, Color(0.06, 0.03, 0.11, 0.95))
			draw_arc(Vector2.ZERO, radius * 1.25, phase * 0.5, phase * 0.5 + PI * 1.3, 16, col, 3.0, true)
			draw_arc(Vector2.ZERO, radius * 0.9, -phase * 0.4, -phase * 0.4 + PI * 1.0, 12, Color(1, 1, 1, 0.6), 2.0, true)
			draw_circle(Vector2.ZERO, radius * 0.5 * pulse, col)
			draw_circle(Vector2.ZERO, radius * 0.22, Color(1, 1, 1, 0.9))
		"frost_orb":
			draw_circle(Vector2.ZERO, radius * 1.9, Color(col.r, col.g, col.b, 0.16))
			draw_circle(Vector2.ZERO, radius * 1.15, Color(col.r, col.g, col.b, 0.55))
			draw_circle(Vector2.ZERO, radius * 0.85, Color(0.86, 0.98, 1.0, 0.95))
			draw_circle(Vector2(radius * 0.2, -radius * 0.2), radius * 0.35, Color(1, 1, 1, 0.95))
			for a in range(0, 360, 60):
				var ang := deg_to_rad(a) + _spin
				draw_line(Vector2(cos(ang), sin(ang)) * radius * 0.9, Vector2(cos(ang), sin(ang)) * radius * 1.55, Color(0.8, 0.97, 1.0, 0.8), 2.0, true)
		"poison":
			draw_circle(Vector2.ZERO, radius * 1.6, Color(col.r, col.g, col.b, 0.16))
			draw_circle(Vector2.ZERO, radius, Color(col.r, col.g, col.b, 0.85))
			draw_circle(Vector2(-2, -2), radius * 0.4, Color(0.95, 1.0, 0.7, 0.9))
			draw_circle(Vector2(radius * 0.6, radius * 0.5), radius * 0.28, col)
		"bone":
			draw_line(Vector2(-12, 0), Vector2(12, 0), Color(0.86, 0.82, 0.7, 0.95), 5.0, true)
			draw_circle(Vector2(-12, -3), 3.5, Color(0.86, 0.82, 0.7, 1))
			draw_circle(Vector2(-12, 3), 3.5, Color(0.86, 0.82, 0.7, 1))
			draw_circle(Vector2(12, -3), 3.5, Color(0.86, 0.82, 0.7, 1))
			draw_circle(Vector2(12, 3), 3.5, Color(0.86, 0.82, 0.7, 1))
		"thorn":
			draw_colored_polygon([Vector2(14, 0), Vector2(-4, -7), Vector2(-12, 0), Vector2(-4, 7)], Color(col.r, col.g, col.b, 0.95))
			draw_line(Vector2(-12, 0), Vector2(14, 0), Color(0.9, 1.0, 0.8, 0.8), 2.0)
			draw_colored_polygon([Vector2(0, -7), Vector2(4, -15), Vector2(6, -5)], col)
		_:
			draw_circle(Vector2.ZERO, radius * 1.5, Color(col.r, col.g, col.b, 0.2))
			draw_circle(Vector2.ZERO, radius, col)
			draw_circle(Vector2(-radius * 0.25, -radius * 0.25), radius * 0.35, Color(1, 1, 1, 0.85))
