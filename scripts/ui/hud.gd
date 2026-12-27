extends Control
class_name Hud
## Lightweight custom-drawn HUD: vitals, flasks, weapon slots, dash, ultimate, souls,
## boss bar + intro + phase banners, interaction prompt, minimap, section title and FPS.

var main = null
var level = null
var font_bold: Font = null
var font_body: Font = null
var font_title: Font = null
var font_sc: Font = null
var _icons: Texture2D = null
var _weapons: Texture2D = null
var _vignette: Texture2D = null
var _ui_hud_panel: Texture2D = null
var _ui_divider: Texture2D = null
var _ui_keycap: Texture2D = null
var _ui_crest: Texture2D = null
var _sb_cache: Dictionary = {}
var _t: float = 0.0
var _loc_t: float = 0.0
var _loc_title: String = ""
var _loc_sub: String = ""
var _last_section: int = -1
var _boss_prev: float = 0.0
var _boss_lag: float = 1.0
var _toast_text: String = ""
var _toast_t: float = 0.0
var _intro_shown_for: int = -1


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_preset(Control.PRESET_FULL_RECT)
	font_bold = _load_font("res://assets/fonts/Cinzel.ttf")
	font_body = _load_font("res://assets/fonts/Spectral-Regular.ttf")
	font_title = _load_font("res://assets/fonts/CinzelDecorative-Regular.ttf")
	font_sc = _load_font("res://assets/fonts/Spectral-SemiBold.ttf")
	_icons = _load_tex("res://assets/sprites/ui_icons.png")
	_weapons = _load_tex("res://assets/sprites/weapons.png")
	_vignette = _load_tex("res://assets/sprites/vignette.png")
	_ui_hud_panel = _load_tex("res://assets/sprites/ui_hud_panel.png")
	_ui_divider = _load_tex("res://assets/sprites/ui_divider.png")
	_ui_keycap = _load_tex("res://assets/sprites/ui_keycap.png")
	_ui_crest = _load_tex("res://assets/sprites/ui_crest.png")


func _load_font(path: String) -> Font:
	if ResourceLoader.exists(path):
		return load(path)
	return ThemeDB.fallback_font


func _load_tex(path: String) -> Texture2D:
	if ResourceLoader.exists(path):
		return load(path)
	return null


func show_toast(text: String, dur: float = 2.8) -> void:
	_toast_text = text
	_toast_t = dur


func reset_transients() -> void:
	_loc_t = 0.0
	_loc_title = ""
	_loc_sub = ""
	_last_section = -1
	_toast_text = ""
	_toast_t = 0.0
	_boss_prev = 0.0
	_boss_lag = 1.0
	_intro_shown_for = -1


func _process(delta: float) -> void:
	_t += delta
	_toast_t = maxf(_toast_t - delta, 0.0)
	_loc_t = maxf(_loc_t - delta, 0.0)
	if level != null and is_instance_valid(level):
		var si: int = level.current_section
		if si != _last_section:
			_last_section = si
			var secname: String = "Sanctuary" if level.mode == "sanctuary" else str(level.region.get("name", "Elarion"))
			var subtitle: String = str(level.region.get("subtitle", ""))
			if level.mode != "sanctuary" and si < level.gen.sections.size():
				var tname: String = str(level.gen.sections[si].template)
				var pretty: String = tname.capitalize().replace("_", " ")
				subtitle = ("Cinderheart" if level.cinder else secname) + "  •  " + pretty
				secname = "The Cinderheart" if level.cinder else secname
			_loc_title = secname
			_loc_sub = subtitle
			_loc_t = 3.2
		if level.boss != null and is_instance_valid(level.boss):
			var b = level.boss
			if b.state == "intro" and _intro_shown_for != b.get_instance_id():
				_intro_shown_for = b.get_instance_id()
				_boss_lag = 1.0
			_boss_prev = b.hp / maxf(b.max_hp, 1.0)
			_boss_lag = move_toward(_boss_lag, _boss_prev, delta * 0.35) if _boss_lag > _boss_prev else _boss_prev
	queue_redraw()


func _draw() -> void:
	if main == null:
		return
	level = main.level
	var player = level.player if level != null else null
	_player_ref = player
	# visual overlays first
	if _vignette != null:
		draw_texture_rect(_vignette, Rect2(0, 0, 1280, 720), false, Color(1, 1, 1, 0.55))
	if level != null and is_instance_valid(level) and level._hit_flash_ui > 0.0:
		var a: float = clampf(level._hit_flash_ui / 0.35, 0.0, 1.0)
		draw_rect(Rect2(0, 0, 1280, 720), Color(0.75, 0.08, 0.1, 0.14 * a))
	elif player != null and not player.is_dead() and player.max_hp > 0.0 and player.hp / player.max_hp < 0.25:
		var pulse: float = 0.5 + 0.5 * sin(_t * 5.0)
		draw_rect(Rect2(0, 0, 1280, 720), Color(0.6, 0.04, 0.08, 0.05 + 0.06 * pulse))
	# draw HUD only when no fullscreen opaque modal? Main hides HUD during modal via visible flag
	if main.ui != null and main.ui.hides_hud():
		return
	if level == null or player == null:
		return
	_draw_vitals(player)
	_draw_weapons(player)
	_draw_souls(player)
	_draw_minimap()
	_draw_quest_tracker()
	_draw_fever()
	_draw_boss()
	_draw_prompt(player)
	_draw_section_title()
	_draw_fps()
	_draw_hints(player)
	_draw_toast()
	if level.mode == "sanctuary":
		pass


func _icon(index: int, pos: Vector2, size: float, mod: Color = Color(1, 1, 1, 1)) -> void:
	if _icons == null:
		return
	var src := Rect2((index % 8) * 24, int(index / 8) * 24, 24, 24)
	draw_texture_rect_region(_icons, Rect2(pos.x, pos.y, size, size), src, mod)


func _fit_text(text: String, size: int, max_w: float, bold: bool = true) -> String:
	var f: Font = font_bold if bold else font_body
	if f.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x <= max_w:
		return text
	var t: String = text
	while t.length() > 1 and f.get_string_size(t + "…", HORIZONTAL_ALIGNMENT_LEFT, -1, size).x > max_w:
		t = t.substr(0, t.length() - 1)
	return t + "…"


func _hud_tint(border: Color) -> Color:
	var m: float = maxf(border.r, maxf(border.g, border.b))
	if m <= 0.001:
		m = 0.001
	var t := Color(border.r / m, border.g / m, border.b / m, 1.0)
	var lum: float = border.r * 0.3 + border.g * 0.45 + border.b * 0.25
	var s: float = 0.62 + 0.46 * clampf(lum, 0.0, 1.0)
	return Color(t.r * s, t.g * s, t.b * s, 1.0)


func _panel(rect: Rect2, alpha: float = 0.72, border: Color = Color(0.8, 0.65, 0.4, 0.55)) -> void:
	if _ui_hud_panel != null and rect.size.y >= 32.0 and rect.size.x >= 32.0:
		var key: String = "%d_%s" % [int(round(alpha * 20.0)), border.to_html()]
		if not _sb_cache.has(key):
			var sb := StyleBoxTexture.new()
			sb.texture = _ui_hud_panel
			sb.texture_margin_left = 12.0
			sb.texture_margin_right = 12.0
			sb.texture_margin_top = 12.0
			sb.texture_margin_bottom = 12.0
			var tint := _hud_tint(border)
			sb.modulate_color = Color(tint.r, tint.g, tint.b, clampf(alpha * 1.18, 0.0, 1.0))
			_sb_cache[key] = sb
		draw_style_box(_sb_cache[key], rect)
		return
	# slim bars and fallbacks: carved metal strip
	draw_rect(rect, Color(0.04, 0.032, 0.038, alpha))
	draw_rect(Rect2(rect.position.x + 2.0, rect.position.y + 2.0, rect.size.x - 4.0, rect.size.y - 4.0), Color(0.0, 0.0, 0.0, 0.32), false, 1.0)
	draw_rect(Rect2(rect.position.x, rect.position.y, rect.size.x, 2.0), border)
	draw_rect(Rect2(rect.position.x, rect.end.y - 2.0, rect.size.x, 2.0), Color(border.r * 0.48, border.g * 0.48, border.b * 0.48, border.a * 0.9))
	_diamond(Vector2(rect.position.x + 4.0, rect.position.y + 4.0), 2.0, border)
	_diamond(Vector2(rect.end.x - 4.0, rect.position.y + 4.0), 2.0, border)


func _diamond(pos: Vector2, r: float, col: Color) -> void:
	draw_colored_polygon([pos + Vector2(0, -r), pos + Vector2(r, 0), pos + Vector2(0, r), pos + Vector2(-r, 0)], col)


func _text_shadow(pos: Vector2, text: String, size: int, color: Color, f: Font, align: int = HORIZONTAL_ALIGNMENT_LEFT, width: float = -1.0) -> void:
	if align == HORIZONTAL_ALIGNMENT_LEFT:
		draw_string(f, pos + Vector2(1.5, 2.0), text, HORIZONTAL_ALIGNMENT_LEFT, -1, size, Color(0.015, 0.01, 0.015, 0.7 * color.a))
		draw_string(f, pos, text, HORIZONTAL_ALIGNMENT_LEFT, -1, size, color)
	elif align == HORIZONTAL_ALIGNMENT_CENTER:
		var ww: float = width if width > 4.0 else 1280.0
		draw_string(f, Vector2(pos.x + 1.5, pos.y + 2.0), text, HORIZONTAL_ALIGNMENT_CENTER, ww, size, Color(0.015, 0.01, 0.015, 0.7 * color.a))
		draw_string(f, Vector2(pos.x, pos.y), text, HORIZONTAL_ALIGNMENT_CENTER, ww, size, color)
	else:
		var wr: float = width if width > 4.0 else 520.0
		draw_string(f, Vector2(pos.x - wr + 1.5, pos.y + 2.0), text, HORIZONTAL_ALIGNMENT_RIGHT, wr, size, Color(0.015, 0.01, 0.015, 0.7 * color.a))
		draw_string(f, Vector2(pos.x - wr, pos.y), text, HORIZONTAL_ALIGNMENT_RIGHT, wr, size, color)


func _text(pos: Vector2, text: String, size: int, color: Color = Color("#f1e8d8"), bold: bool = true, align: int = HORIZONTAL_ALIGNMENT_LEFT, width: float = -1.0) -> void:
	var f: Font = font_bold if bold else font_body
	_text_shadow(pos, text, size, color, f, align, width)


func _text_sc(pos: Vector2, text: String, size: int, color: Color, align: int = HORIZONTAL_ALIGNMENT_LEFT, width: float = -1.0) -> void:
	_text_shadow(pos, text, size, color, font_sc if font_sc != null else font_bold, align, width)


func _text_title(pos: Vector2, text: String, size: int, color: Color, align: int = HORIZONTAL_ALIGNMENT_LEFT, width: float = -1.0) -> void:
	_text_shadow(pos, text, size, color, font_title if font_title != null else font_bold, align, width)


func _divider_at(cx: float, y: float, w: float, a: float) -> void:
	if _ui_divider == null:
		return
	draw_texture_rect(_ui_divider, Rect2(cx - w * 0.5, y, w, 16.0), false, Color(1, 1, 1, a))


func _draw_vitals(player) -> void:
	var x: float = 26.0
	var y: float = 22.0
	_panel(Rect2(x - 10, y - 10, 292, 82), 0.86)
	var bw: float = 244.0
	var bh: float = 18.0
	var frac: float = clampf(player.hp / maxf(player.max_hp, 1.0), 0.0, 1.0)
	draw_rect(Rect2(x - 3, y - 3, bw + 6, bh + 6), Color(0.03, 0.022, 0.026, 0.96))
	draw_rect(Rect2(x - 3, y - 3, bw + 6, 1.5), Color(0.78, 0.6, 0.36, 0.9))
	draw_rect(Rect2(x - 3, y + bh + 1.5, bw + 6, 1.5), Color(0.32, 0.24, 0.17, 0.9))
	_diamond(Vector2(x - 8.0, y + bh * 0.5), 4.0, Color("#e5b872"))
	_diamond(Vector2(x + bw + 8.0, y + bh * 0.5), 4.0, Color("#e5b872"))
	draw_rect(Rect2(x, y, bw, bh), Color(0.075, 0.032, 0.038, 0.98))
	if frac > 0.0:
		draw_rect(Rect2(x + 2, y + 2, (bw - 4) * frac, bh - 4), Color("#9b2833"))
		draw_rect(Rect2(x + 2, y + 2, (bw - 4) * frac, 7), Color("#d24b53"))
		draw_rect(Rect2(x + 2, y + 2, (bw - 4) * frac, 2), Color("#ff8f80"))
		draw_rect(Rect2(x + 2, y + bh - 5, (bw - 4) * frac, 3), Color("#6b1a26"))
	var segs: int = maxi(1, int(player.max_hp / 25.0))
	for i in range(1, segs):
		var sx: float = x + bw * float(i) / float(segs)
		draw_rect(Rect2(sx, y + 2, 1.2, bh - 4), Color(0.04, 0.025, 0.03, 0.72))
	draw_rect(Rect2(x + 1, y + 1, bw - 2, bh - 2), Color(0.96, 0.8, 0.52, 0.32), false, 1.0)
	_text(Vector2(x + 9, y + 14), "%d / %d" % [int(ceil(player.hp)), int(player.max_hp)], 14, Color("#fff1dc"))
	_icon(3, Vector2(x - 27, y - 4), 26.0)
	var flasks: int = int(Profile.run.get("flasks_left", 0))
	var maxf_i: int = Profile.max_flasks()
	var fstep: float = 28.0 if maxf_i <= 4 else 23.0
	for i in range(maxf_i):
		var fx: float = x + i * fstep
		var fy: float = y + 26.0
		var lit: bool = i < flasks
		draw_circle(Vector2(fx + 12.0, fy + 12.0), 12.5, Color(0.07, 0.05, 0.05, 0.92) if lit else Color(0.045, 0.04, 0.042, 0.8))
		draw_arc(Vector2(fx + 12.0, fy + 12.0), 12.0, 0.0, TAU, 18, Color(0.82, 0.62, 0.34, 0.8) if lit else Color(0.34, 0.3, 0.27, 0.5), 1.4)
		if lit:
			draw_circle(Vector2(fx + 12.0, fy + 12.0), 16.0, Color(1.0, 0.65, 0.3, 0.10))
		_icon(4, Vector2(fx, fy), 24.0, Color(1, 1, 1, 0.96) if lit else Color(0.34, 0.34, 0.4, 0.5))
	_text_sc(Vector2(x + 3, y + 65), "Q / F  HEAL", 10, Color(0.74, 0.68, 0.6), HORIZONTAL_ALIGNMENT_LEFT)
	var boons: Array = Profile.run.get("boons", [])
	var bx0: float = x + fstep * maxf_i + 10.0
	var avail: float = (x + 234.0) - bx0
	var n_b: int = maxi(1, boons.size())
	var bstep: float = clampf(avail / float(n_b), 16.0, 26.0)
	var bsz: float = clampf(bstep - 4.0, 12.0, 20.0)
	for i in range(boons.size()):
		var bx: float = bx0 + i * bstep
		var byy: float = y + 27.0 + (22.0 - bsz) * 0.5
		_diamond(Vector2(bx + bsz * 0.5, byy + bsz * 0.5), bsz * 0.68, Color(0.22, 0.16, 0.1, 0.9))
		_icon(12, Vector2(bx, byy), bsz, Color("#ffd68a"))
	var dx: float = x + 248.0
	var ready: bool = player.dash_cd <= 0.0
	draw_circle(Vector2(dx + 1.0, y + 39.0), 16.0, Color(0.04, 0.032, 0.038, 0.9))
	draw_arc(Vector2(dx + 1.0, y + 39.0), 15.0, 0.0, TAU, 18, Color(0.62, 0.49, 0.3, 0.7), 1.2)
	_icon(6, Vector2(dx - 12.0, y + 26.0), 26.0, Color(1, 1, 1, 0.96) if ready else Color(0.4, 0.45, 0.55, 0.5))
	if not ready:
		var p: float = clampf(1.0 - player.dash_cd / maxf(player.dash_cd_max(), 0.01), 0.0, 1.0) if player.has_method("dash_cd_max") else 0.0
		draw_arc(Vector2(dx + 1.0, y + 39.0), 15.0, -PI * 0.5, -PI * 0.5 + TAU * p, 16, Color("#9cd8f2"), 2.6)
	var air: int = int(player.air_jumps_left)
	if int(Profile.upgrades.get("wings", 0)) > 0:
		draw_circle(Vector2(dx + 20.0, y + 24.0), 4.0, Color("#cfe9ff") if air > 0 else Color(0.3, 0.35, 0.45, 0.6))
	_text_sc(Vector2(dx - 21.0, y + 65), "ROLL", 9, Color(1.0, 0.86, 0.62, 0.95) if ready else Color(0.55, 0.55, 0.6, 0.8), HORIZONTAL_ALIGNMENT_CENTER, 44.0)
	var ul: float = clampf(player.ult_meter / 100.0, 0.0, 1.0)
	var ux: float = 18.0
	var uy: float = 99.0
	draw_rect(Rect2(ux - 3, uy - 3, 274, 26), Color(0.03, 0.022, 0.026, 0.95))
	draw_rect(Rect2(ux - 3, uy - 3, 274, 1.5), Color(0.78, 0.6, 0.36, 0.9 if ul >= 1.0 else 0.55))
	draw_rect(Rect2(ux - 3, uy + 22, 274, 1.5), Color(0.32, 0.24, 0.17, 0.85))
	_diamond(Vector2(ux - 8.0, uy + 10.0), 3.5, Color(0.85, 0.65, 0.36, 0.9 if ul >= 1.0 else 0.55))
	_diamond(Vector2(ux + 274.0, uy + 10.0), 3.5, Color(0.85, 0.65, 0.36, 0.9 if ul >= 1.0 else 0.55))
	draw_rect(Rect2(ux + 1, uy + 1, 264, 18), Color(0.075, 0.05, 0.04, 0.96))
	if ul > 0.0:
		draw_rect(Rect2(ux + 2, uy + 2, 262.0 * ul, 16), Color("#b65924") if ul >= 1.0 else Color("#6d4526"))
		draw_rect(Rect2(ux + 2, uy + 2, 262.0 * ul, 6), Color("#ff9847") if ul >= 1.0 else Color("#8a5a30"))
		draw_rect(Rect2(ux + 2, uy + 2, 262.0 * ul, 2), Color(1.0, 0.86, 0.58, 0.85 if ul >= 1.0 else 0.35))
	for qi in range(1, 4):
		draw_rect(Rect2(ux + 2 + 260.0 * float(qi) / 4.0, uy + 3, 1.0, 14), Color(0.04, 0.03, 0.03, 0.55))
	if ul >= 1.0:
		var pulse: float = 0.55 + 0.45 * sin(_t * 6.0)
		draw_rect(Rect2(ux - 2, uy - 2, 272, 24), Color(1.0, 0.72, 0.36, 0.35 * pulse), false, 1.5)
		_text_sc(Vector2(ux + 10, uy + 15), "ASHEN JUDGMENT  [T]", 11, Color("#fff0d2"))
	else:
		_text_sc(Vector2(ux + 10, uy + 15), "ULTIMATE  [T]", 11, Color(0.74, 0.66, 0.55, 0.9))


func _draw_weapons(player) -> void:
	var weapons: Array = Profile.run.get("weapons", [])
	if weapons.is_empty():
		return
	var active: int = int(Profile.run.get("active", 0))
	var x0: float = 18.0
	var y0: float = 124.0
	for i in range(weapons.size()):
		var inst: Dictionary = weapons[i]
		var w: Dictionary = DB.weapon(str(inst.base))
		var is_act: bool = i == active
		var r: Dictionary = DB.rarity_by_index(int(inst.get("rarity", 0)))
		var rcol: Color = r.get("color", Color("#c9c9c9"))
		var bx: float = x0 + i * 150.0
		var rect := Rect2(bx, y0, 140, 64)
		_panel(rect, 0.9 if is_act else 0.68, Color(rcol.r, rcol.g, rcol.b, 0.95 if is_act else 0.5))
		if is_act:
			draw_rect(Rect2(bx + 3, y0 + 3, 3, 58), rcol)
			draw_rect(Rect2(bx + 3, y0 + 3, 58, 2), Color(0.95, 0.76, 0.44, 0.8))
		var nm: String = _fit_text(str(w.name), 11, 120.0, true)
		_text(Vector2(bx + 10, y0 + 15), nm, 11, Color("#fff1dc") if is_act else Color(0.8, 0.77, 0.7))
		if _weapons != null:
			var idx: int = DB.WEAPON_ORDER.find(str(inst.base))
			if idx < 0: idx = 0
			draw_circle(Vector2(bx + 25, y0 + 39), 18.0, Color(0.04, 0.032, 0.036, 0.85))
			draw_arc(Vector2(bx + 25, y0 + 39), 18.0, 0.0, TAU, 20, Color(rcol.r, rcol.g, rcol.b, 0.55 if is_act else 0.3), 1.2)
			draw_texture_rect_region(_weapons, Rect2(bx + 7, y0 + 21, 36, 36), Rect2((idx % 8) * 64, int(idx / 8) * 64, 64, 64), Color(1, 1, 1, 0.95 if is_act else 0.62))
		var rl := str(r.name).to_upper()
		_text_sc(Vector2(bx + 48, y0 + 31), rl, 10, rcol)
		var scd: float = float(w.get("special_cd", 6.0))
		var left: float = float(player.special_cds.get(str(inst.get("uid", "")), 0.0))
		var cdkey := int(inst.get("uid", 0))
		left = maxf(left, float(player.special_cds.get(cdkey, 0.0)))
		var frac: float = 1.0 - clampf(left / maxf(scd, 0.1), 0.0, 1.0)
		draw_rect(Rect2(bx + 48, y0 + 36, 84, 6), Color(0.035, 0.028, 0.03, 0.92))
		draw_rect(Rect2(bx + 49, y0 + 37, 82 * frac, 4), Color("#f0b25f") if frac >= 1.0 else Color("#58677c"))
		if frac >= 1.0:
			draw_rect(Rect2(bx + 49, y0 + 37, 82, 1), Color(1.0, 0.88, 0.64, 0.75))
		_text_sc(Vector2(bx + 48, y0 + 53), "R  SPECIAL" if frac >= 1.0 else "R  %.1fs" % left, 10, Color(0.8, 0.76, 0.7))
		for mi in range(int(inst.get("mods", []).size())):
			_diamond(Vector2(bx + 52 + mi * 8, y0 + 59), 2.6, Color("#f4c26e"))
		_diamond(Vector2(bx + 132, y0 + 10), 2.6, rcol if is_act else Color(rcol.r, rcol.g, rcol.b, 0.45))
	_text_sc(Vector2(x0 + 2, y0 + 82), "X  SWAP WEAPONS", 10, Color(0.74, 0.68, 0.6, 0.9))


func _draw_souls(_player) -> void:
	var x: float = 1006.0
	var y: float = 22.0
	_panel(Rect2(x, y, 250, 44), 0.82, Color(0.84, 0.66, 0.4, 0.7))
	draw_circle(Vector2(x + 21, y + 22), 15.0, Color(0.05, 0.04, 0.038, 0.9))
	draw_arc(Vector2(x + 21, y + 22), 15.0, 0.0, TAU, 18, Color(0.82, 0.64, 0.36, 0.65), 1.2)
	_icon(5, Vector2(x + 8, y + 9), 26.0)
	var soul_txt: String = str(Profile.souls)
	_text(Vector2(x + 42, y + 29), soul_txt, 21, Color("#ffe4a2"))
	var nw: float = float(soul_txt.length()) * 11.0
	_text_sc(Vector2(x + 46 + nw, y + 28), "SOULS", 10, Color(0.76, 0.69, 0.57))
	_text_sc(Vector2(x + 242, y + 27), "ESSENCE %d" % Profile.essences, 10, Color("#b8def2"), HORIZONTAL_ALIGNMENT_RIGHT, 86.0)
	if _player_ref != null and _player_ref.combo_count > 1:
		_diamond(Vector2(1258, y + 66), 3.0, Color("#f4c26e"))
		_text(Vector2(1248, y + 74), "%d  COMBO" % _player_ref.combo_count, 18, Color("#ffd27c"), true, HORIZONTAL_ALIGNMENT_RIGHT, 0.0)


var _player_ref = null


func _draw_minimap() -> void:
	if level == null or level.mode == "sanctuary":
		return
	var x: float = 1006.0
	var y: float = 78.0
	var w: float = 250.0
	var h: float = 78.0
	_panel(Rect2(x, y, w, h), 0.74)
	_text_sc(Vector2(x + 10, y + 17), str(level.region.get("name", "Elarion")), 12, Color("#f2dcae"))
	var map_x: float = x + 10.0
	var map_w: float = w - 20.0
	var map_y: float = y + 36.0
	draw_rect(Rect2(map_x - 3, map_y - 4, map_w + 6, 30), Color(0.035, 0.028, 0.03, 0.86))
	draw_rect(Rect2(map_x - 3, map_y - 4, map_w + 6, 30), Color(0.62, 0.48, 0.29, 0.55), false, 1.0)
	var total_tiles: float = float(level.width)
	var win_tiles: float = 84.0
	var p_tx: float = (level.player.global_position.x / 32.0) if level.player != null else 0.0
	var win_x0: float = clampf(p_tx - win_tiles * 0.5, 0.0, maxf(0.0, total_tiles - win_tiles))
	if total_tiles < win_tiles:
		win_x0 = 0.0
	for s in level.gen.sections:
		var si: int = int(s.index)
		if not level.explored.has(si):
			continue
		var sx0: float = map_x + map_w * clampf((float(s.x0) - win_x0) / win_tiles, 0.0, 1.0)
		var sx1: float = map_x + map_w * clampf((float(int(s.x1) + 1) - win_x0) / win_tiles, 0.0, 1.0)
		if sx1 - sx0 < 2.0:
			continue
		var col := Color(0.52, 0.46, 0.42, 0.78)
		if str(s.template) == "boss_arena":
			col = Color(0.7, 0.3, 0.26, 0.85)
		elif str(s.template) == "heart_chamber":
			col = Color(0.9, 0.56, 0.27, 0.85)
		draw_rect(Rect2(sx0 + 1, map_y, sx1 - sx0 - 2, 22), col)
		draw_rect(Rect2(sx0 + 1, map_y + 21, sx1 - sx0 - 2, 2), Color(0.92, 0.82, 0.62, 0.62))
	for ch in level.chests:
		if (bool(ch.secret) and bool(ch.revealed)) or bool(ch.get("bonus", false)):
			if not bool(ch.opened):
				var mx: float = map_x + map_w * clampf((ch.pos.x / 32.0 - win_x0) / win_tiles, 0.0, 1.0)
				_diamond(Vector2(mx, map_y + 10), 3.0, Color("#ffd36b"))
	for lo in level.lore_items:
		if bool(lo.revealed) and not bool(lo.read):
			var lx: float = map_x + map_w * clampf((lo.pos.x / 32.0 - win_x0) / win_tiles, 0.0, 1.0)
			draw_rect(Rect2(lx - 2, map_y + 14, 4, 4), Color("#9fdcff"))
	for sh in level.shrines:
		if not bool(sh.used):
			var shx: float = map_x + map_w * clampf((sh.pos.x / 32.0 - win_x0) / win_tiles, 0.0, 1.0)
			draw_circle(Vector2(shx, map_y + 16), 2.4, Color("#ffcf6a"))
	for cp in level.checkpoints:
		if bool(cp.active):
			var cx: float = map_x + map_w * clampf((cp.pos.x / 32.0 - win_x0) / win_tiles, 0.0, 1.0)
			draw_circle(Vector2(cx, map_y + 8), 3.4, Color("#7fe2aa"))
	for a in level.arenas:
		if bool(a.get("hidden", false)):
			if level.cinder and Profile.all_major_lore() and not level.shattered_defeated:
				var hx: float = map_x + map_w * 0.93
				draw_circle(Vector2(hx, map_y + 8), 3.6, Color("#bfe9ff"))
			continue
		if not level.explored.has(int(a.section)):
			continue
		var atx: float = float(a.spawn_pos.x) / 32.0 - 6.0
		var ax: float = map_x + map_w * clampf((atx - win_x0) / win_tiles, 0.0, 1.0)
		var col2: Color = Color("#ffd36b") if bool(a.defeated) else Color("#ff5a4a")
		draw_colored_polygon([Vector2(ax, map_y + 3), Vector2(ax + 5, map_y + 11), Vector2(ax, map_y + 19), Vector2(ax - 5, map_y + 11)], col2)
	if level.player != null:
		var px2: float = map_x + map_w * clampf((p_tx - win_x0) / win_tiles, 0.0, 1.0)
		draw_circle(Vector2(px2, map_y + 11), 4.2, Color("#fff6e0"))
		draw_arc(Vector2(px2, map_y + 11), 6.0 + 1.4 * sin(_t * 5.0), 0.0, TAU, 12, Color(1, 0.92, 0.75, 0.65), 1.5)
	_text_sc(Vector2(x + w - 8, y + 17), "[M] MAP", 10, Color(0.82, 0.74, 0.6), HORIZONTAL_ALIGNMENT_RIGHT, 60.0)


func _draw_quest_tracker() -> void:
	if Profile.quest_knight == 1 or Profile.quest_knight == 2:
		var txt: String = "Ser Carrow's Banner — find it in the ruins" if Profile.quest_knight == 1 else "Ser Carrow's Banner — return to him"
		var x: float = 1006.0
		var y: float = 162.0
		_panel(Rect2(x, y, 250, 42), 0.66)
		_icon(28, Vector2(x + 6, y + 10), 22.0)
		_text_sc(Vector2(x + 34, y + 18), "BANNER OATH", 9, Color("#f0cf8c"))
		_text(Vector2(x + 34, y + 33), _fit_text(txt, 11, 206.0, false), 11, Color("#e8d8bc"), false)


func _draw_boss() -> void:
	if level == null or level.boss == null or not is_instance_valid(level.boss):
		return
	var b = level.boss
	if b.state == "dead" and b.dead_timer <= 0.2:
		return
	var bx: float = 320.0
	var by: float = 26.0
	var bw: float = 640.0
	if b.state == "intro":
		var t: float = b.intro_timer
		var a: float = clampf(minf((2.35 - t) / 0.35, t / 0.4), 0.0, 1.0)
		draw_rect(Rect2(0, 166, 1280, 270), Color(0.025, 0.018, 0.02, 0.82 * a))
		draw_rect(Rect2(0, 166, 1280, 2), Color(0.86, 0.66, 0.36, 0.7 * a))
		draw_rect(Rect2(0, 434, 1280, 2), Color(0.86, 0.66, 0.36, 0.7 * a))
		draw_rect(Rect2(0, 171, 1280, 1), Color(0.5, 0.38, 0.22, 0.5 * a))
		draw_rect(Rect2(0, 429, 1280, 1), Color(0.5, 0.38, 0.22, 0.5 * a))
		if _ui_crest != null:
			draw_texture_rect(_ui_crest, Rect2(540, 176, 200, 200), false, Color(1, 1, 1, 0.17 * a))
		_text_title(Vector2(0, 228), b.boss_name, 44, Color(1.0, 0.9, 0.74, a), HORIZONTAL_ALIGNMENT_CENTER, 1280.0)
		_text_sc(Vector2(0, 258), String(b.title_text).to_upper(), 16, Color(0.92, 0.76, 0.52, a), HORIZONTAL_ALIGNMENT_CENTER, 1280.0)
		_divider_at(640, 270, 360, a * 0.95)
		var intro_text: String = str(DB.boss(b.boss_id).get("intro", ""))
		draw_multiline_string(font_body, Vector2(240, 308), intro_text, HORIZONTAL_ALIGNMENT_CENTER, 800.0, 17, 3, Color(0.92, 0.87, 0.8, a))
		return
	if b.state == "dead":
		return
	var frac: float = clampf(b.hp / b.max_hp, 0.0, 1.0)
	_panel(Rect2(bx - 26, by - 28, bw + 52, 80), 0.84, Color(0.86, 0.66, 0.36, 0.85))
	_text(Vector2(bx, by - 3), b.boss_name, 19, Color("#ffe4b4"))
	_text_sc(Vector2(bx + bw, by - 4), String(b.title_text).to_upper(), 11, Color(0.84, 0.76, 0.64), HORIZONTAL_ALIGNMENT_RIGHT, 0.0)
	var bar_y: float = by + 8.0
	_diamond(Vector2(bx - 10, bar_y + 10), 5.0, Color("#e5b872"))
	_diamond(Vector2(bx + bw + 10, bar_y + 10), 5.0, Color("#e5b872"))
	draw_rect(Rect2(bx - 4, bar_y - 4, bw + 8, 28), Color(0.03, 0.022, 0.026, 0.96))
	draw_rect(Rect2(bx - 4, bar_y - 4, bw + 8, 1.5), Color(0.82, 0.62, 0.36, 0.9))
	draw_rect(Rect2(bx - 4, bar_y + 22, bw + 8, 1.5), Color(0.34, 0.25, 0.17, 0.9))
	draw_rect(Rect2(bx, bar_y, bw, 20), Color(0.075, 0.03, 0.035, 0.98))
	draw_rect(Rect2(bx + 2, bar_y + 2, (bw - 4) * clampf(_boss_lag, 0.0, 1.0), 16), Color(0.93, 0.86, 0.76, 0.62))
	var main_col: Color = Color("#a92c38") if level.mode == "region" else Color("#b55424")
	var hi_col: Color = Color("#dd5558") if level.mode == "region" else Color("#f08c46")
	if frac > 0.0:
		draw_rect(Rect2(bx + 2, bar_y + 2, (bw - 4) * frac, 16), main_col)
		draw_rect(Rect2(bx + 2, bar_y + 2, (bw - 4) * frac, 6), hi_col)
		draw_rect(Rect2(bx + 2, bar_y + 2, (bw - 4) * frac, 2), Color(1.0, 0.82, 0.66, 0.75))
		draw_rect(Rect2(bx + 2, bar_y + 14, (bw - 4) * frac, 4), Color(0.22, 0.06, 0.08, 0.55))
	for th in b.phase_thresholds:
		var tx2: float = bx + 2 + (bw - 4) * float(th)
		_diamond(Vector2(tx2, bar_y + 10), 5.0, Color(0.06, 0.045, 0.04, 0.95))
		_diamond(Vector2(tx2, bar_y + 10), 3.4, Color("#f0c878"))
		draw_rect(Rect2(tx2 - 1, bar_y, 2, 20), Color(0.95, 0.85, 0.62, 0.45))
	draw_rect(Rect2(bx + 1, bar_y + 1, bw - 2, 18), Color(0.97, 0.8, 0.5, 0.32), false, 1.0)
	var total_phases: int = b.phase_thresholds.size() + 1
	for i in range(total_phases):
		var c: Color = Color("#f4c670") if i <= b.phase_index else Color(0.34, 0.3, 0.3, 0.85)
		_diamond(Vector2(bx + 8 + i * 15, by + 43), 4.6, c)
	if b.exposed_timer > 0.0:
		_text_sc(Vector2(bx + bw, by + 47), "VULNERABLE  %.1fs" % b.exposed_timer, 12, Color("#9fe3ff"), HORIZONTAL_ALIGNMENT_RIGHT, 0.0)
	elif b.state == "stagger":
		_text_sc(Vector2(bx + bw, by + 47), "STAGGERED", 12, Color("#ffe6a8"), HORIZONTAL_ALIGNMENT_RIGHT, 0.0)
	if b.phase_flash_timer > 0.0 and b.state != "intro":
		var pa: float = clampf(b.phase_flash_timer / 0.5, 0.0, 1.0)
		var phase_txt: String = "PHASE " + ["I", "II", "III", "IV", "V"][clampi(b.phase_index, 0, 4)] if b.phase_index > 0 else "THE GUARDIAN STIRS"
		if b.phase_index > 0:
			_text_title(Vector2(0, 136), phase_txt, 34, Color(1.0, 0.82, 0.55, minf(pa, 1.0)), HORIZONTAL_ALIGNMENT_CENTER, 1280.0)


func _draw_prompt(player) -> void:
	if level == null:
		return
	if level.interact_prompt != "":
		var t: String = level.interact_prompt
		if not (level.mode == "sanctuary" and level.interact_id.get("type", "") == "npc"):
			if t.begins_with("[E]"):
				var rest: String = t.substr(3).strip_edges()
				var tw: float = font_body.get_string_size(rest, HORIZONTAL_ALIGNMENT_LEFT, -1, 16).x
				var w: float = tw + 78.0
				var x: float = 640.0 - w * 0.5
				var y: float = 608.0
				_panel(Rect2(x, y, w, 42), 0.9, Color(0.9, 0.73, 0.42, 0.8))
				if _ui_keycap != null:
					draw_texture_rect(_ui_keycap, Rect2(x + 12, y + 4, 34, 34), false)
				_text(Vector2(x + 16, y + 27), "E", 17, Color("#ffe6b4"), true, HORIZONTAL_ALIGNMENT_CENTER, 26.0)
				_text(Vector2(x + 54, y + 27), rest, 16, Color("#ffeed2"), false)
			else:
				var w2: float = 52.0 + len(t) * 8.8
				var x2: float = 640.0 - w2 * 0.5
				_panel(Rect2(x2, 608.0, w2, 42), 0.9, Color(0.9, 0.73, 0.42, 0.8))
				_text(Vector2(x2 + 16, 634.0), t, 16, Color("#ffeed2"), false)
	if player != null and player.heavy_charging:
		var cr: float = clampf(player.charge_time / 0.75, 0.0, 1.0)
		var px: float = player.global_position.x - camera_left_x()
		var screen: Vector2 = get_viewport().get_canvas_transform() * (player.global_position + Vector2(0.0, -78.0))
		draw_arc(screen, 16.0, -PI * 0.5, -PI * 0.5 + TAU * cr, 22, Color("#ffcf6a"), 4.0)
		_diamond(screen, 4.0, Color("#fff2c8"))


func camera_left_x() -> float:
	return 0.0


func _draw_section_title() -> void:
	if _loc_t <= 0.0:
		return
	if level != null and level.boss_active and level.boss != null and is_instance_valid(level.boss):
		return
	var a: float = clampf(_loc_t / 0.5, 0.0, 1.0) * clampf((3.2 - _loc_t) / 0.35, 0.0, 1.0)
	draw_rect(Rect2(0, 156, 1280, 104), Color(0.03, 0.022, 0.024, a * 0.34))
	draw_rect(Rect2(220, 156, 840, 1), Color(0.8, 0.62, 0.36, a * 0.35))
	draw_rect(Rect2(220, 259, 840, 1), Color(0.8, 0.62, 0.36, a * 0.25))
	_text_title(Vector2(0, 200), _loc_title, 36, Color(1.0, 0.92, 0.78, a * 0.97), HORIZONTAL_ALIGNMENT_CENTER, 1280.0)
	_divider_at(640, 208, 360, a * 0.9)
	_text_sc(Vector2(0, 246), String(_loc_sub).to_upper(), 14, Color(0.9, 0.79, 0.6, a * 0.95), HORIZONTAL_ALIGNMENT_CENTER, 1280.0)


func _draw_fps() -> void:
	if not Cfg.show_fps:
		return
	var fps: int = int(Engine.get_frames_per_second())
	var col: Color = Color("#a6dba0") if fps >= 55 else (Color("#f2c171") if fps >= 35 else Color("#f08a7a"))
	_text(Vector2(1256, 710), "%d FPS" % fps, 12, col, false, HORIZONTAL_ALIGNMENT_RIGHT, 0.0)


func _draw_hints(player) -> void:
	if level == null or level.mode != "region" and level.mode != "cinderheart":
		return
	if _loc_t > 0.0:
		return
	var y: float = 706.0
	var hint: String = "[I] Inventory   ◆   [M] Map   ◆   [Tab] Quests   ◆   [Esc] Pause   ◆   [Shift] Roll / Air Dash"
	if player != null and player.state == 3:
		hint = "W/S climb   ◆   Space jump off"
	_text_sc(Vector2(24, y), hint, 10, Color(0.78, 0.71, 0.6, 0.72))


func _draw_fever() -> void:
	if level == null or not is_instance_valid(level):
		return
	var f: int = int(level.fever)
	var best: int = maxi(int(level.fever_best), int(Profile.stats.get("best_fever", 0)))
	if f < 1 and best < 1:
		return
	var x: float = 1006.0
	var y: float = 210.0
	var w: float = 250.0
	var h: float = 38.0
	var t: float = clampf(float(level.fever_timer) / maxf(level.fever_window_seconds(), 0.01), 0.0, 1.0)
	var flash: float = clampf(float(level.fever_flash), 0.0, 1.0)
	var hot: bool = f >= 15
	var col: Color = Color("#f4c670") if not hot else Color("#9ee3ff")
	_panel(Rect2(x, y, w, h), 0.74 + 0.2 * flash, Color(col.r, col.g, col.b, 0.55 + 0.4 * flash))
	if f >= 1:
		_text_sc(Vector2(x + 11, y + 15), "EMBER FEVER", 10, Color("#ffe1a4"))
		_text(Vector2(x + w - 10, y + 19), "x%d" % f, 18, col, true, HORIZONTAL_ALIGNMENT_RIGHT, 100.0)
		draw_rect(Rect2(x + 9, y + 22, w - 18, 8), Color(0.035, 0.028, 0.03, 0.92))
		if t > 0.0:
			draw_rect(Rect2(x + 10, y + 23, (w - 20) * t, 6), col.darkened(0.18) if not hot else Color("#3c84b8"))
			draw_rect(Rect2(x + 10, y + 23, (w - 20) * t, 2), col if hot else Color("#ffb066"))
		for mk in range(1, 4):
			draw_rect(Rect2(x + 10 + (w - 20) * float(mk) / 4.0, y + 23, 1.0, 6), Color(0.05, 0.04, 0.04, 0.45))
		if best > f:
			_text_sc(Vector2(x + 11, y + 47), "BEST  x%d" % best, 9, Color(0.82, 0.76, 0.66, 0.85))
	else:
		_text_sc(Vector2(x + 11, y + 25), "BEST EMBER FEVER", 10, Color(0.86, 0.8, 0.7, 0.9))
		_text(Vector2(x + w - 10, y + 26), "x%d" % best, 15, Color("#c9a86e"), true, HORIZONTAL_ALIGNMENT_RIGHT, 60.0)


func _draw_toast() -> void:
	if _toast_t <= 0.0 or _toast_text == "":
		return
	var a: float = clampf(_toast_t / 0.35, 0.0, 1.0)
	var w: float = clampf(len(_toast_text) * 9.2 + 76.0, 300.0, 880.0)
	var x: float = 640.0 - w * 0.5
	_panel(Rect2(x, 560.0, w, 40), 0.88 * a, Color(0.92, 0.74, 0.42, 0.75 * a))
	_diamond(Vector2(x + 8, 580.0), 3.2, Color(1.0, 0.84, 0.52, a))
	_diamond(Vector2(x + w - 8, 580.0), 3.2, Color(1.0, 0.84, 0.52, a))
	_text(Vector2(x + 18, 586.0), _toast_text, 14, Color(1.0, 0.92, 0.78, a), false)
