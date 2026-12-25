extends Node2D
class_name Backdrop
## Lightweight parallax backdrop + ambient motes drawn in a negative CanvasLayer.
## Textures are pre-rendered 1280x720 illustrations; no shaders or post-processing.

var far_tex: Texture2D = null
var near_tex: Texture2D = null
var single_tex: Texture2D = null
var ambience: String = "ash"
var accent: Color = Color("#c9a36a")
var cam_pos: Vector2 = Vector2.ZERO
var world_size: Vector2 = Vector2(1280.0, 720.0)
var mode: String = "region"   # region | cinder | sanctuary
var motes: Array = []
var _t: float = 0.0
var _low_fx: bool = false


func setup(bg_id: String, ambience_kind: String, accent_col: Color, world_px: Vector2, is_sanctuary: bool = false) -> void:
	ambience = ambience_kind
	accent = accent_col
	world_size = world_px
	_low_fx = Cfg.fx_level() == 0
	if is_sanctuary:
		mode = "sanctuary"
		single_tex = _load_tex("res://assets/sprites/bg_sanctuary.png")
	elif bg_id == "r6":
		mode = "cinder"
		far_tex = _load_tex("res://assets/sprites/bg_r6_far.png")
		near_tex = _load_tex("res://assets/sprites/bg_r6_near.png")
	else:
		mode = "region"
		far_tex = _load_tex("res://assets/sprites/bg_%s_far.png" % bg_id)
		near_tex = _load_tex("res://assets/sprites/bg_%s_near.png" % bg_id)
	_init_motes()


func _load_tex(path: String) -> Texture2D:
	if ResourceLoader.exists(path):
		return load(path)
	return null


func _init_motes() -> void:
	motes.clear()
	var count: int = 18 if _low_fx else 44
	var rng := RandomNumberGenerator.new()
	rng.seed = 77123
	for i in range(count):
		var m := {
			"x": rng.randf() * 1280.0, "y": rng.randf() * 720.0,
			"vx": rng.randf_range(-14.0, 14.0), "vy": rng.randf_range(-22.0, -6.0),
			"size": rng.randf_range(1.2, 2.8), "phase": rng.randf() * TAU, "seed": rng.randf(),
		}
		match ambience:
			"rain":
				m.vx = -70.0 + rng.randf_range(-20.0, 20.0); m.vy = 420.0 + rng.randf_range(0.0, 160.0); m.size = rng.randf_range(1.0, 1.8)
			"fireflies":
				m.vx = rng.randf_range(-18.0, 18.0); m.vy = rng.randf_range(-12.0, 12.0); m.size = rng.randf_range(1.6, 3.2)
			"embers":
				m.vx = rng.randf_range(-18.0, 22.0); m.vy = rng.randf_range(-56.0, -18.0); m.size = rng.randf_range(1.4, 3.0)
			"dust":
				m.vx = rng.randf_range(-8.0, 8.0); m.vy = rng.randf_range(-10.0, -2.0); m.size = rng.randf_range(1.0, 2.2)
			"ash":
				m.vx = rng.randf_range(-24.0, 12.0); m.vy = rng.randf_range(-26.0, 8.0); m.size = rng.randf_range(1.4, 2.8)
		motes.append(m)


func set_cam(pos: Vector2) -> void:
	cam_pos = pos


func _process(delta: float) -> void:
	_t += delta
	if not visible:
		return
	var h: float = 720.0
	var w: float = 1280.0
	for m in motes:
		m.x += m.vx * delta
		m.y += m.vy * delta
		if ambience == "fireflies":
			m.x += sin(_t * 1.3 + float(m.phase)) * 12.0 * delta
			m.y += cos(_t * 1.7 + float(m.phase)) * 10.0 * delta
		elif ambience in ["ash", "embers", "dust"]:
			m.x += sin(_t * 0.9 + float(m.phase)) * 10.0 * delta
		if m.y < -12.0:
			m.y = h + 12.0; m.x = fposmod(m.x + 173.0, w)
		elif m.y > h + 12.0:
			m.y = -12.0; m.x = fposmod(m.x + 91.0, w)
		if m.x < -12.0:
			m.x = w + 12.0
		elif m.x > w + 12.0:
			m.x = -12.0
	queue_redraw()


func _parallax_offset(par: float) -> Vector2:
	var ref: Vector2 = Vector2(1280.0, 720.0) * 0.5
	var progress: Vector2 = (cam_pos - Vector2(world_size.x * 0.5, world_size.y * 0.5))
	var off := -progress * par
	off.x = clampf(off.x, -60.0, 60.0)
	off.y = clampf(off.y, -46.0, 46.0)
	return off + ref


func _draw() -> void:
	var screen := Rect2(0, 0, 1280, 720)
	draw_rect(Rect2(0, 0, 1280, 720), Color("#0a0810"))
	if mode == "sanctuary":
		if single_tex != null:
			var off := Vector2(-(cam_pos.x - world_size.x * 0.5) * 0.06, -(cam_pos.y - world_size.y * 0.5) * 0.04)
			draw_texture_rect(single_tex, Rect2(-24 + off.x, -18 + off.y, 1328, 756), false)
		_draw_motes()
		return
	if far_tex != null:
		var o1 := _parallax_offset(0.06)
		draw_texture_rect(far_tex, Rect2(o1.x - 660.0, o1.y - 378.0, 1320, 756), false)
	else:
		draw_rect(screen, Color("#141022"))
	if near_tex != null:
		var o2 := _parallax_offset(0.16)
		draw_texture_rect(near_tex, Rect2(o2.x - 660.0, o2.y - 378.0, 1320, 756), false)
	# atmospheric gradient tint at the edges for depth (cheap)
	draw_rect(Rect2(0, 0, 1280, 90), Color(0.02, 0.02, 0.04, 0.22))
	draw_rect(Rect2(0, 610, 1280, 110), Color(0.01, 0.01, 0.03, 0.34))
	_draw_motes()


func _draw_motes() -> void:
	if motes.is_empty():
		return
	var col: Color = accent
	match ambience:
		"rain":
			col = Color("#9fc7ff")
			for m in motes:
				draw_line(Vector2(m.x, m.y), Vector2(m.x - 2.5, m.y + 9.0), Color(col.r, col.g, col.b, 0.32), m.size)
			return
		"fireflies":
			col = Color("#c8f27a")
		"embers", "cinder":
			col = Color("#ff9a45")
		"dust":
			col = Color("#bfd4e6")
		"ash":
			col = Color("#cfc7bb")
	var low: bool = _low_fx
	for m in motes:
		var a: float = 0.28 + 0.28 * sin(_t * 1.8 + float(m.phase))
		if ambience == "fireflies":
			a = 0.3 + 0.5 * absf(sin(_t * 1.4 + float(m.phase)))
			draw_circle(Vector2(m.x, m.y), float(m.size) + 2.2, Color(col.r, col.g, col.b, a * 0.22))
		elif low:
			draw_rect(Rect2(m.x, m.y, float(m.size), float(m.size)), Color(col.r, col.g, col.b, a))
		else:
			draw_circle(Vector2(m.x, m.y), float(m.size), Color(col.r, col.g, col.b, a))
