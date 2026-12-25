extends Node2D
class_name Companion
## Ser Carrow, the Lost Knight: an invulnerable ally who follows and fights beside the Ashenbound.

var level = null
var alive: bool = true
var facing: int = 1
var attack_cd: float = 0.8
var _anim: float = 0.0
var _sheet: Texture2D = null
var _slash_t: float = 0.0
var _slash_dir: int = 1
var _target = null
var _stuck_t: float = 0.0
var _last_dist: float = 0.0


func setup(lvl) -> void:
	level = lvl
	z_index = 18
	_sheet = load("res://assets/sprites/enemies.png")


func _physics_process(delta: float) -> void:
	if level == null or level.player == null:
		return
	var p = level.player
	if p.is_dead():
		return
	_anim += delta
	attack_cd = maxf(attack_cd - delta, 0.0)
	_slash_t = maxf(_slash_t - delta, 0.0)
	var dx: float = p.global_position.x - global_position.x
	var dy: float = p.global_position.y - global_position.y
	var dist: float = absf(dx) + absf(dy) * 0.6
	# teleport to the player if left far behind or fell out of the world
	if dist > 780.0 or global_position.y > float(level.height) * 32.0 - 20.0:
		_blink_to_player(p)
		return
	# target selection
	_target = null
	if attack_cd <= 0.0:
		var best_d: float = 300.0
		for e in level.enemies:
			if not is_instance_valid(e) or not e.alive:
				continue
			var d: float = e.position.distance_to(global_position)
			if d < best_d:
				best_d = d
				_target = e
	if _target != null:
		var tdx: float = _target.position.x - global_position.x
		var tdy: float = _target.position.y - global_position.y
		if absf(tdx) > 6.0:
			facing = 1 if tdx > 0.0 else -1
		if absf(tdx) > 56.0 or absf(tdy) > 54.0:
			# move toward target
			var goal: Vector2 = _target.position + Vector2(-float(facing) * 46.0, 0.0)
			_move_toward_goal(goal, delta, 230.0)
		else:
			_do_slash(_target)
		# stay near the player if dragged too far
		if absf(global_position.x - p.global_position.x) > 330.0:
			_target = null
	else:
		# follow the player, staying a little behind
		var side: float = -float(p.facing) * 52.0
		var goal2 := Vector2(p.global_position.x + side, p.global_position.y)
		if absf(goal2.x - global_position.x) > 34.0:
			facing = 1 if goal2.x > global_position.x else -1
			_move_toward_goal(goal2, delta, 250.0)
		else:
			facing = p.facing
		if absf(dx) > 340.0 and absf(dy) < 80.0:
			_blink_to_player(p)
	# basic gravity / floor snap to player's floor height when grounded
	if absf(global_position.y - p.global_position.y) > 70.0 and absf(global_position.x - p.global_position.x) < 140.0:
		# keep close vertically when the player climbs ladders or jumps onto platforms
		var target_y: float = p.global_position.y
		if not level.is_solid_px(global_position.x, target_y - 20.0):
			global_position.y = move_toward(global_position.y, target_y, 520.0 * delta)
	queue_redraw()


func _move_toward_goal(goal: Vector2, delta: float, spd: float) -> void:
	var to: Vector2 = goal - global_position
	# don't walk through walls: if next x collides, try stepping vertically toward the goal
	var step_x: float = sign(to.x) * minf(absf(to.x), spd * delta)
	var nx: float = global_position.x + step_x
	if not level.is_solid_px(nx, global_position.y - 22.0):
		global_position.x = nx
	else:
		_stuck_t += delta
		if _stuck_t > 0.35:
			global_position.y -= 36.0
			_stuck_t = 0.0
	var ny: float = move_toward(global_position.y, goal.y, 330.0 * delta)
	if not level.is_solid_px(global_position.x, ny - 20.0):
		global_position.y = ny


func _blink_to_player(p) -> void:
	var sx: float = p.global_position.x - float(p.facing) * 46.0
	if level.is_solid_px(sx, p.global_position.y - 20.0):
		sx = p.global_position.x
	level.fx.ring(global_position + Vector2(0.0, -22.0), 8.0, 40.0, Color("#bfe0ff"), 0.3, 4.0, 0.8)
	global_position = Vector2(sx, p.global_position.y)
	level.fx.ring(global_position + Vector2(0.0, -22.0), 6.0, 34.0, Color("#bfe0ff"), 0.3, 4.0, 0.8)
	level.fx.burst(global_position + Vector2(0.0, -22.0), 8, Color("#bfe0ff"), 120.0, 0.35, 0.0, 3.0)


func _do_slash(target) -> void:
	attack_cd = 1.15
	_slash_t = 0.2
	_slash_dir = facing
	var center: Vector2 = global_position + Vector2(0.0, -26.0)
	level.fx.slash(center, facing, -65.0, 60.0, 86.0, Color("#cfe6ff"), 0.2, "arc", 6.0)
	Sfx.play_var("atk_rustfang", 0.85, 1.0, -9.0)
	var hits: Array = []
	for e in level.enemies:
		if is_instance_valid(e) and e.alive:
			var ec: Vector2 = e.position + Vector2(0.0, -e.hurt_height * 0.45)
			if ec.distance_to(center) <= 88.0 + e.hurt_radius * 0.5:
				var rel: Vector2 = ec - center
				if rel.length() < 30.0 or Vector2(facing, 0.0).dot(rel.normalized()) > 0.0:
					hits.append(e)
	var depth: float = 1.0
	if level.gen != null:
		depth = float(DB.region(str(level.gen.get("roster_region", "fallen"))).get("depth", 1.0))
	var dmg: float = 15.0 + 6.0 * depth + float(Profile.bosses_defeated.size()) * 2.0
	for e in hits:
		if is_instance_valid(e) and e.alive:
			e.take_damage(dmg, {"source": self, "source_pos": global_position, "crit": randf() < 0.2, "mods": ["shocking"] if randf() < 0.3 else [], "knockback": Vector2(float(facing), -0.35).normalized() * 170.0, "heavy": false, "charged": false, "guard_break": false, "stagger_mult": 1.1, "element": "holy", "secondary": true})


func _draw() -> void:
	if _sheet == null:
		return
	# rust knight cell (index 1) from the enemy atlas
	var frame: int = 2 + (1 if _slash_t > 0.0 else 0)
	var fx_i: int = frame % 10
	var fy_i: int = int(frame / 10)
	var src := Rect2(fx_i * 64, fy_i * 64, 64, 64)
	var s: float = 1.18
	var bob: float = sin(_anim * 4.0) * 0.8
	var dst := Rect2(-32.0 * s, -60.0 * s + bob, 64.0 * s, 64.0 * s)
	draw_set_transform(Vector2(0.0, -2.0), 0.0, Vector2(1.0, 0.3))
	draw_circle(Vector2.ZERO, 16.0, Color(0, 0, 0, 0.32))
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	var col := Color("#d6e4ff")
	if facing < 0:
		draw_set_transform(Vector2.ZERO, 0.0, Vector2(-1, 1))
		draw_texture_rect_region(_sheet, dst, src, col)
		draw_set_transform(Vector2.ZERO, 0.0, Vector2(1, 1))
	else:
		draw_texture_rect_region(_sheet, dst, src, col)
	# small blue wisp above to mark him as an ally
	var wy: float = -hurt_height_placeholder() - 8.0 + sin(_anim * 3.0) * 2.0
	draw_circle(Vector2(0.0, wy), 3.0, Color("#8fd4ff"))
	draw_arc(Vector2(0.0, wy), 6.0, 0.0, TAU, 10, Color(0.6, 0.85, 1.0, 0.5), 1.5)
	if _slash_t > 0.0:
		draw_arc(Vector2(float(facing) * 22.0, -26.0), 46.0, -0.9 if facing > 0 else PI - 0.3, 0.9 if facing > 0 else PI + 0.9, 14, Color(0.85, 0.94, 1.0, _slash_t / 0.2), 4.0)


func hurt_height_placeholder() -> float:
	return 48.0
