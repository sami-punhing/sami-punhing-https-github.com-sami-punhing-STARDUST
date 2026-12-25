extends Node2D
class_name Pickup
## Lightweight dropped pickup: health wisp, soul mote, quest banner or essence shard.

var level = null
var kind: String = "heal"
var value: float = 10.0
var vel: Vector2 = Vector2.ZERO
var ttl: float = 16.0
var collected: bool = false
var _age: float = 0.0
var _phase: float = 0.0
var _magnet: float = 0.0


func setup(p_kind: String, pos: Vector2, p_value: float, lvl) -> void:
	kind = p_kind
	value = p_value
	global_position = pos
	level = lvl
	z_index = 30
	_phase = randf() * TAU
	vel = Vector2(randf_range(-60.0, 60.0), -140.0)


func _physics_process(delta: float) -> void:
	if collected or level == null:
		return
	_age += delta
	ttl -= delta
	var p = level.player
	var target: Vector2 = Vector2.ZERO
	var has_target: bool = p != null and is_instance_valid(p) and not p.is_dead()
	if has_target:
		target = p.global_position + Vector2(0.0, -24.0)
	if kind != "banner" and has_target:
		var dist: float = global_position.distance_to(target)
		if dist < 140.0:
			_magnet = minf(_magnet + delta * 3.0, 1.0)
		if _magnet > 0.05:
			var pull: Vector2 = (target - global_position).normalized()
			vel = vel.lerp(pull * (260.0 + 380.0 * _magnet), clampf(delta * 8.0, 0.0, 1.0))
			global_position += vel * delta
		else:
			vel.y += 900.0 * delta
			vel.x = move_toward(vel.x, 0.0, 200.0 * delta)
			global_position += vel * delta
	else:
		vel.x = move_toward(vel.x, 0.0, 120.0 * delta)
	if kind == "banner":
		# rests where it was placed
		vel = Vector2.ZERO
	if has_target:
		var pc: Vector2 = p.global_position + Vector2(0.0, -24.0)
		if pc.distance_to(global_position) < (54.0 if kind == "banner" else 26.0):
			collect(p)
			return
	if ttl <= 0.0:
		queue_free()
	queue_redraw()


func collect(player) -> void:
	if collected:
		return
	collected = true
	level.on_pickup_collected(self, player)
	queue_free()


func _draw() -> void:
	var bob: float = sin(_age * 5.0 + _phase) * 2.5
	var p := Vector2(0.0, bob)
	match kind:
		"heal":
			draw_circle(p, 11.0, Color(0.5, 1.0, 0.75, 0.18))
			draw_circle(p, 7.0, Color("#7ff0b0"))
			draw_circle(p, 3.0, Color("#eafff2"))
			draw_rect(Rect2(-1.5, -4.5, 3.0, 9.0), Color("#1a5a3a"))
			draw_rect(Rect2(-4.5, -1.5, 9.0, 3.0), Color("#1a5a3a"))
		"soul":
			var c := Color("#ffd98a")
			draw_circle(p, 10.0, Color(c.r, c.g, c.b, 0.18))
			draw_arc(p, 6.5 + 1.5 * sin(_age * 6.0 + _phase), 0.0, TAU, 14, c, 2.2)
			draw_circle(p, 3.0, Color("#fff6d8"))
		"banner":
			var y: float = sin(_age * 3.0 + _phase) * 2.0
			draw_rect(Rect2(-2.0, -54.0 + y, 4.0, 60.0), Color("#7a5a3a"))
			draw_colored_polygon([Vector2(2, -52 + y), Vector2(34, -46 + y), Vector2(28, -34 + y), Vector2(34, -22 + y), Vector2(2, -26 + y)], Color("#b8353f"))
			draw_colored_polygon([Vector2(2, -44 + y), Vector2(26, -40 + y), Vector2(26, -32 + y), Vector2(2, -34 + y)], Color("#e2b45a"))
			draw_circle(Vector2(18.0, -36.0 + y), 15.0 + 3.0 * sin(_age * 5.0), Color(1.0, 0.85, 0.5, 0.12))
		"essence":
			draw_circle(p, 12.0, Color(0.7, 0.9, 1.0, 0.2))
			draw_colored_polygon([Vector2(0, -10), Vector2(8, 0), Vector2(0, 10), Vector2(-8, 0)], Color("#bfe9ff"))
			draw_colored_polygon([Vector2(0, -5), Vector2(4, 0), Vector2(0, 5), Vector2(-4, 0)], Color("#ffffff"))
