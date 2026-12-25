extends AnimatableBody2D
class_name MovingPlatform
## Kinematic one-way style moving platform that carries the player between two anchors.

var a: Vector2 = Vector2.ZERO
var b: Vector2 = Vector2.ZERO
var speed: float = 95.0
var t: float = 0.0
var dir: float = 1.0
var plat_w: float = 96.0
var plat_h: float = 14.0
var _shape: CollisionShape2D = null


func setup(p_a: Vector2, p_b: Vector2, p_speed: float, p_phase: float = 0.0) -> void:
	a = p_a
	b = p_b
	speed = maxf(p_speed, 10.0)
	var dist: float = maxf(a.distance_to(b), 1.0)
	t = clampf(p_phase, 0.0, 1.0)
	global_position = a.lerp(b, t)


func _ready() -> void:
	collision_layer = 1
	collision_mask = 0
	sync_to_physics = true
	_shape = CollisionShape2D.new()
	var rect := RectangleShape2D.new()
	rect.size = Vector2(plat_w, plat_h)
	_shape.shape = rect
	_shape.position = Vector2(0.0, plat_h * 0.5)
	_shape.one_way_collision = true
	_shape.one_way_collision_margin = 4.0
	add_child(_shape)
	z_index = 2


func _physics_process(delta: float) -> void:
	var dist: float = maxf(a.distance_to(b), 1.0)
	t += dir * speed * delta / dist
	if t >= 1.0:
		t = 1.0
		dir = -1.0
	elif t <= 0.0:
		t = 0.0
		dir = 1.0
	global_position = a.lerp(b, t)


func _draw() -> void:
	# dark wooden/iron slab with ember-lit trim
	var w: float = plat_w
	draw_rect(Rect2(-w * 0.5, 0, w, plat_h), Color("#2b2433"))
	draw_rect(Rect2(-w * 0.5, 0, w, 4), Color("#8d6a4a"))
	draw_rect(Rect2(-w * 0.5 + 2, 4, w - 4, 2), Color("#5a4358"))
	for i in range(5):
		var x: float = -w * 0.5 + 10.0 + i * (w - 20.0) / 4.0
		draw_rect(Rect2(x, 7, 3, 4), Color("#d2a35e"))
	draw_circle(Vector2(-w * 0.5 + 7, 9), 2.5, Color("#ffb15a"))
	draw_circle(Vector2(w * 0.5 - 7, 9), 2.5, Color("#ffb15a"))
