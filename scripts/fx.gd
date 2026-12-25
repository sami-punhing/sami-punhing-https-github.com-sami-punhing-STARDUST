extends Node2D
class_name FxLayer
## Lightweight combat/visual effects layer. All transient visuals are drawn directly
## with CanvasItem primitives and lightweight Labels, avoiding heavy particles/shaders.

const FONT_BOLD := "res://assets/fonts/Spectral-Bold.ttf"
const FONT_SC := "res://assets/fonts/SpectralSC-SemiBold.ttf"

var level = null
var slashes: Array = []
var telegraphs: Array = []
var rings: Array = []
var beams: Array = []
var particles: Array = []
var labels: Array = []
var _font_bold: Font
var _font_sc: Font
var _time := 0.0


func _ready() -> void:
	z_index = 80
	z_as_relative = false
	_font_bold = load(FONT_BOLD)
	_font_sc = load(FONT_SC)


func _process(delta: float) -> void:
	_time += delta
	var d := delta
	# slashes
	var i := slashes.size() - 1
	while i >= 0:
		slashes[i].t += d
		if slashes[i].t >= slashes[i].dur:
			slashes.remove_at(i)
		i -= 1
	# telegraphs
	i = telegraphs.size() - 1
	while i >= 0:
		telegraphs[i].t += d
		if telegraphs[i].t >= telegraphs[i].dur:
			telegraphs.remove_at(i)
		i -= 1
	# rings
	i = rings.size() - 1
	while i >= 0:
		rings[i].t += d
		if rings[i].t >= rings[i].dur:
			rings.remove_at(i)
		i -= 1
	# beams
	i = beams.size() - 1
	while i >= 0:
		beams[i].t += d
		if beams[i].t >= beams[i].dur:
			beams.remove_at(i)
		i -= 1
	# particles
	i = particles.size() - 1
	while i >= 0:
		var p: Dictionary = particles[i]
		p.t += d
		p.vel.y += p.grav * d
		p.pos += p.vel * d
		if p.t >= p.ttl:
			particles.remove_at(i)
		i -= 1
	# labels
	i = labels.size() - 1
	while i >= 0:
		var l: Dictionary = labels[i]
		l.t += d
		l.label.position = l.pos + Vector2(float(l.side) * sin(l.t * 7.0) * 5.0, -l.rise * (1.0 - pow(0.02, l.t / l.dur)))
		var a: float = clampf(1.0 - (l.t - l.dur * 0.55) / (l.dur * 0.45), 0.0, 1.0)
		l.label.modulate.a = a
		if l.t >= l.dur:
			l.label.queue_free()
			labels.remove_at(i)
		i -= 1
	queue_redraw()


func _draw() -> void:
	# telegraphs first (under slashes, above world)
	for tg in telegraphs:
		var a: float = 1.0 - tg.t / tg.dur
		var prog: float = clampf(tg.t / tg.dur, 0.0, 1.0)
		var col: Color = tg.color
		col.a = 0.28 + 0.32 * absf(sin(tg.t * 18.0)) + 0.25 * (1.0 - prog)
		match tg.kind:
			"arc":
				var f: float = tg.facing
				var center_ang: float = 0.0 if f >= 0 else PI
				var span: float = deg_to_rad(tg.arc_deg)
				draw_arc(tg.pos, tg.radius * (0.35 + 0.65 * prog), center_ang - span * 0.5, center_ang + span * 0.5, 18, col, 5.0, true)
				draw_arc(tg.pos, tg.radius, center_ang - span * 0.5, center_ang + span * 0.5, 18, Color(col.r, col.g, col.b, col.a * 0.45), 2.0, true)
				if tg.get("show_player_dir", false):
					pass
			"circle":
				draw_circle(tg.pos, tg.radius * prog, Color(col.r, col.g, col.b, col.a * 0.22))
				draw_arc(tg.pos, tg.radius, 0.0, TAU, 28, col, 3.0, true)
				draw_arc(tg.pos, maxf(1.0, tg.radius * prog), 0.0, TAU, 24, Color(col.r, col.g, col.b, col.a * 0.8), 2.0, true)
			"line":
				var a_pt: Vector2 = tg.a
				var b_pt: Vector2 = tg.b
				var dir := (b_pt - a_pt).normalized()
				var n: Vector2 = Vector2(-dir.y, dir.x) * float(tg.width) * 0.5
				draw_colored_polygon([a_pt + n, b_pt + n, b_pt - n, a_pt - n], Color(col.r, col.g, col.b, col.a * 0.20))
				draw_line(a_pt + n, b_pt + n, col, 2.0)
				draw_line(a_pt - n, b_pt - n, col, 2.0)
				draw_line(a_pt + dir * (b_pt - a_pt).length() * prog, b_pt, Color(col.r, col.g, col.b, col.a * 0.7), 3.0)
			"rect":
				var r: Rect2 = tg.rect
				draw_rect(r, Color(col.r, col.g, col.b, col.a * 0.18), true)
				draw_rect(r, col, false, 3.0)
	# rings
	for r in rings:
		var k: float = clampf(r.t / r.dur, 0.0, 1.0)
		var rad: float = lerpf(r.r0, r.r1, 1.0 - pow(1.0 - k, 2.0))
		var col: Color = r.color
		col.a = (1.0 - k) * r.alpha
		draw_arc(r.pos, rad, 0.0, TAU, 32, col, r.width * (1.0 - k * 0.5), true)
		if r.get("fill", false):
			draw_circle(r.pos, rad, Color(col.r, col.g, col.b, col.a * 0.12))
	# beams
	for b in beams:
		var k: float = clampf(b.t / b.dur, 0.0, 1.0)
		var col: Color = b.color
		col.a = (1.0 - k) * b.alpha
		var w: float = b.width * (1.0 - k * 0.65)
		draw_line(b.a, b.b, Color(col.r, col.g, col.b, col.a * 0.35), w * 2.0, true)
		draw_line(b.a, b.b, col, w, true)
		draw_line(b.a, b.b, Color(1, 1, 1, col.a), maxf(1.0, w * 0.35), true)
	# slashes
	for s in slashes:
		var k: float = clampf(s.t / s.dur, 0.0, 1.0)
		var col: Color = s.color
		var alpha: float = (1.0 - k * k) * s.alpha
		var f: float = s.facing
		var a0: float = deg_to_rad(s.a0)
		var a1: float = deg_to_rad(s.a1)
		if f < 0:
			a0 = PI - a0
			a1 = PI - a1
		var center_ang := (a0 + a1) * 0.5
		var half: float = absf(a1 - a0) * 0.5
		match s.shape:
			"arc":
				var rad: float = s.reach * (0.72 + 0.28 * k)
				for layer in range(3):
					var lw: float = s.width * (1.0 - layer * 0.25) * (1.0 - k * 0.5)
					var cc := Color(col.r, col.g, col.b, alpha * (0.9 - layer * 0.2))
					draw_arc(s.pos, rad - layer * 5.0, center_ang - half, center_ang + half, 18, cc, lw, true)
				# bright leading edge
				draw_arc(s.pos, s.reach * (0.74 + 0.26 * k), center_ang - half * 0.9, center_ang + half * 0.9, 14, Color(1, 1, 1, alpha * 0.8), 2.0, true)
			"thrust":
				var dir := Vector2(cos(center_ang), sin(center_ang))
				var n := Vector2(-dir.y, dir.x)
				var tip: Vector2 = s.pos + dir * s.reach * (0.6 + 0.4 * k)
				var tail: Vector2 = s.pos + dir * (s.reach * 0.15 + s.reach * 0.35 * k)
				draw_colored_polygon([tail + n * 4.0, tip, tail - n * 4.0], Color(col.r, col.g, col.b, alpha * 0.55))
				draw_line(tail, tip, Color(col.r, col.g, col.b, alpha), 5.0, true)
				draw_line(s.pos + dir * 8.0, tip, Color(1, 1, 1, alpha * 0.85), 2.0, true)
			"spin":
				var rad: float = s.reach * (0.75 + 0.25 * k)
				draw_arc(s.pos, rad, 0.0, TAU, 28, Color(col.r, col.g, col.b, alpha), 6.0, true)
				draw_arc(s.pos, rad * 0.8, center_ang - 1.3, center_ang + 1.3, 18, Color(1, 1, 1, alpha * 0.75), 2.5, true)
				draw_arc(s.pos, rad * 0.9, center_ang + PI - 0.9, center_ang + PI + 0.9, 12, Color(col.r, col.g, col.b, alpha * 0.6), 3.0, true)
			"slam":
				var dir := Vector2(cos(center_ang), sin(center_ang))
				var n := Vector2(-dir.y, dir.x)
				var left: Vector2 = s.pos + dir * s.reach * 0.55 + n * s.reach * 0.55
				var right: Vector2 = s.pos + dir * s.reach * 0.55 - n * s.reach * 0.55
				draw_line(s.pos + dir * 8.0, left, Color(col.r, col.g, col.b, alpha), s.width * (1.0 - k * 0.4), true)
				draw_line(s.pos + dir * 8.0, right, Color(col.r, col.g, col.b, alpha), s.width * (1.0 - k * 0.4), true)
				draw_line(left, right, Color(col.r, col.g, col.b, alpha * 0.45), 3.0, true)
			"claw":
				for j in range(5):
					var t: float = j / 4.0
					var ang: float = lerpf(a0, a1, t) + (0.12 if j % 2 == 0 else 0.0)
					var d0 := Vector2(cos(ang), sin(ang))
					var start: Vector2 = s.pos + d0 * s.reach * 0.45
					var end: Vector2 = s.pos + d0 * s.reach * (0.8 + 0.2 * k)
					draw_line(start, end, Color(col.r, col.g, col.b, alpha), 4.0, true)
					draw_line(start, end, Color(1, 1, 1, alpha * 0.65), 1.5, true)
			"chain":
				var dir := Vector2(cos(center_ang), sin(center_ang))
				var n := Vector2(-dir.y, dir.x)
				var end: Vector2 = s.pos + dir * s.reach * (0.7 + 0.3 * k)
				for j in range(0, 8):
					var pj: Vector2 = s.pos.lerp(end, j / 8.0) + n * sin(j * 1.6 + k * 6.0) * 10.0 * (j / 8.0)
					draw_circle(pj, 3.0, Color(col.r, col.g, col.b, alpha))
					draw_circle(pj, 1.5, Color(1, 1, 1, alpha * 0.6))
				draw_circle(end, 6.0, Color(col.r, col.g, col.b, alpha))
				draw_arc(end, 9.0, center_ang, center_ang + PI * 1.2, 10, Color(col.r, col.g, col.b, alpha), 3.0, true)
	# particles (cheap pixel squares / diamonds)
	for p in particles:
		var k: float = p.t / p.ttl
		var c: Color = p.color
		c.a = (1.0 - k) * p.alpha
		var sz: float = p.size * (1.0 - k * 0.5)
		if p.get("diamond", false):
			draw_colored_polygon([p.pos + Vector2(0, -sz), p.pos + Vector2(sz, 0), p.pos + Vector2(0, sz), p.pos + Vector2(-sz, 0)], c)
		else:
			draw_rect(Rect2(p.pos - Vector2(sz, sz) * 0.5, Vector2(sz, sz)), c)


# ---------------------------------------------------------------------------
# SPAWN HELPERS
# ---------------------------------------------------------------------------
func slash(pos: Vector2, facing: int, a0: float, a1: float, reach: float, color: Color, dur: float = 0.20, shape: String = "arc", width: float = 6.0, alpha: float = 0.95) -> void:
	slashes.append({"pos": pos, "facing": 1 if facing >= 0 else -1, "a0": a0, "a1": a1, "reach": reach, "color": color, "dur": dur, "t": 0.0, "shape": shape, "width": width, "alpha": alpha})
	if slashes.size() > 40:
		slashes.pop_front()


func telegraph_arc(pos: Vector2, radius: float, facing: int, color: Color, dur: float, arc_deg: float = 110.0) -> void:
	telegraphs.append({"kind": "arc", "pos": pos, "radius": radius, "facing": 1 if facing >= 0 else -1, "color": color, "dur": dur, "t": 0.0, "arc_deg": arc_deg})


func telegraph_circle(pos: Vector2, radius: float, dur: float, color: Color = Color("#ff5a4a")) -> void:
	telegraphs.append({"kind": "circle", "pos": pos, "radius": radius, "color": color, "dur": dur, "t": 0.0})


func telegraph_line(a: Vector2, b: Vector2, width: float, dur: float, color: Color = Color("#ff5a4a")) -> void:
	telegraphs.append({"kind": "line", "a": a, "b": b, "width": width, "color": color, "dur": dur, "t": 0.0})


func telegraph_rect(rect: Rect2, dur: float, color: Color = Color("#ffb347")) -> void:
	telegraphs.append({"kind": "rect", "rect": rect, "color": color, "dur": dur, "t": 0.0})


func ring(pos: Vector2, r0: float, r1: float, color: Color, dur: float = 0.35, width: float = 5.0, alpha: float = 0.9, fill: bool = false) -> void:
	rings.append({"pos": pos, "r0": r0, "r1": r1, "color": color, "dur": dur, "t": 0.0, "width": width, "alpha": alpha, "fill": fill})
	if rings.size() > 32:
		rings.pop_front()


func beam(a: Vector2, b: Vector2, color: Color, width: float = 8.0, dur: float = 0.22, alpha: float = 0.95) -> void:
	beams.append({"a": a, "b": b, "color": color, "width": width, "dur": dur, "t": 0.0, "alpha": alpha})
	if beams.size() > 24:
		beams.pop_front()


func burst(pos: Vector2, count: int, color: Color, speed: float = 160.0, ttl: float = 0.45, gravity: float = 260.0, size: float = 4.0, direction: Vector2 = Vector2.ZERO, spread: float = PI, diamond: bool = false) -> void:
	var fx_level := Cfg.fx_level()
	if fx_level <= 0:
		count = maxi(2, int(count * 0.4))
	elif fx_level >= 2:
		count = int(count * 1.25)
	var base_dir := direction.angle() if direction.length() > 0.01 else 0.0
	for i in range(count):
		var ang := base_dir + randf_range(-spread, spread) if direction.length() > 0.01 else randf_range(0.0, TAU)
		var sp := speed * randf_range(0.35, 1.0)
		particles.append({"pos": pos + Vector2(randf_range(-4, 4), randf_range(-4, 4)), "vel": Vector2(cos(ang), sin(ang)) * sp + Vector2(0, -speed * 0.2),
			"grav": gravity, "color": color, "size": size * randf_range(0.6, 1.3), "ttl": ttl * randf_range(0.6, 1.2), "t": 0.0, "alpha": 1.0, "diamond": diamond})
	if particles.size() > 260:
		particles = particles.slice(particles.size() - 220)


func ember_trail(pos: Vector2, color: Color, count: int = 2) -> void:
	burst(pos, count, color, 50.0, 0.35, -40.0, 3.0)


func damage_number(pos: Vector2, amount: float, crit: bool = false, color: Color = Color("#fff2d6"), prefix: String = "") -> void:
	if not Cfg.damage_numbers:
		return
	var label := Label.new()
	label.text = prefix + str(int(round(amount)))
	label.add_theme_font_override("font", _font_bold if crit else _font_sc)
	label.add_theme_font_size_override("font_size", 22 if crit else 17)
	label.add_theme_color_override("font_color", Color("#ffd15a") if crit else color)
	label.add_theme_color_override("font_outline_color", Color("#0b0910"))
	label.add_theme_constant_override("outline_size", 6)
	label.z_index = 90
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(label)
	var off := Vector2(randf_range(-18, 18), randf_range(-6, 4))
	labels.append({"label": label, "pos": pos + off, "t": 0.0, "dur": 0.72 if not crit else 0.92, "rise": 38.0 if not crit else 54.0, "side": randf_range(-1.0, 1.0) * (8.0 if crit else 4.0)})
	label.position = pos + off
	if labels.size() > 36:
		var old: Dictionary = labels.pop_front()
		old.label.queue_free()


func popup(pos: Vector2, text: String, color: Color = Color("#ffe6a8"), size: int = 20, dur: float = 0.9) -> void:
	var label := Label.new()
	label.text = text
	label.add_theme_font_override("font", _font_bold)
	label.add_theme_font_size_override("font_size", size)
	label.add_theme_color_override("font_color", color)
	label.add_theme_color_override("font_outline_color", Color("#0b0910"))
	label.add_theme_constant_override("outline_size", 7)
	label.z_index = 95
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(label)
	label.position = pos - Vector2(text.length() * size * 0.27, 0)
	labels.append({"label": label, "pos": pos - Vector2(text.length() * size * 0.27, 0), "t": 0.0, "dur": dur, "rise": 46.0, "side": 0.0})
	if labels.size() > 40:
		var old: Dictionary = labels.pop_front()
		old.label.queue_free()


func explosion(pos: Vector2, radius: float, color: Color = Color("#ff9a45")) -> void:
	ring(pos, radius * 0.15, radius, color, 0.32, 6.0, 0.95, true)
	burst(pos, 14, color, 220.0, 0.45, 180.0, 5.0, Vector2.ZERO, PI, true)
	burst(pos, 6, Color("#fff0b0"), 130.0, 0.35, 120.0, 3.0)


func clear_all() -> void:
	for l in labels:
		if is_instance_valid(l.label):
			l.label.queue_free()
	labels.clear()
	slashes.clear(); telegraphs.clear(); rings.clear(); beams.clear(); particles.clear()
