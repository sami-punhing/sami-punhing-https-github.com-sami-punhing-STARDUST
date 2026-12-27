extends Control
class_name Hud
## Lightweight custom-drawn HUD: vitals, flasks, weapon slots, dash, ultimate, souls,
## boss bar + intro + phase banners, interaction prompt, minimap, section title and FPS.

var main = null
var level = null
var font_bold: Font = null
var font_body: Font = null
var _icons: Texture2D = null
var _weapons: Texture2D = null
var _vignette: Texture2D = null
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
	_icons = _load_tex("res://assets/sprites/ui_icons.png")
	_weapons = _load_tex("res://assets/sprites/weapons.png")
	_vignette = _load_tex("res://assets/sprites/vignette.png")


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


func _panel(rect: Rect2, alpha: float = 0.72, border: Color = Color(0.8, 0.65, 0.4, 0.55)) -> void:
	draw_rect(rect, Color(0.055, 0.045, 0.085, alpha))
	draw_rect(Rect2(rect.position.x, rect.position.y, rect.size.x, 2), border)
	draw_rect(Rect2(rect.position.x, rect.end.y - 2, rect.size.x, 2), Color(border.r, border.g, border.b, border.a * 0.5))


func _text(pos: Vector2, text: String, size: int, color: Color = Color("#f1e8d8"), bold: bool = true, align: int = HORIZONTAL_ALIGNMENT_LEFT, width: float = -1.0) -> void:
	var f: Font = font_bold if bold else font_body
	if align == HORIZONTAL_ALIGNMENT_LEFT:
		draw_string(f, pos, text, HORIZONTAL_ALIGNMENT_LEFT, -1, size, color)
	elif align == HORIZONTAL_ALIGNMENT_CENTER:
		var ww: float = width if width > 4.0 else 1280.0
		draw_string(f, Vector2(pos.x, pos.y), text, HORIZONTAL_ALIGNMENT_CENTER, ww, size, color)
	else:
		var wr: float = width if width > 4.0 else 520.0
		draw_string(f, Vector2(pos.x - wr, pos.y), text, HORIZONTAL_ALIGNMENT_RIGHT, wr, size, color)


func _draw_vitals(player) -> void:
	var x: float = 26.0
	var y: float = 22.0
	_panel(Rect2(x - 8, y - 8, 286, 78), 0.66)
	# health bar
	var bw: float = 244.0
	var bh: float = 18.0
	var frac: float = clampf(player.hp / maxf(player.max_hp, 1.0), 0.0, 1.0)
	draw_rect(Rect2(x, y, bw, bh), Color(0.06, 0.04, 0.07, 0.95))
	draw_rect(Rect2(x + 2, y + 2, (bw - 4) * frac, bh - 4), Color("#c93e4b"))
	draw_rect(Rect2(x + 2, y + 2, (bw - 4) * frac, 5), Color("#f06a6a"))
	draw_rect(Rect2(x + 2, y + bh - 5, (bw - 4) * frac, 3), Color("#7e2130"))
	# segment marks every 25 hp
	var segs: int = maxi(1, int(player.max_hp / 25.0))
	for i in range(1, segs):
		var sx: float = x + bw * float(i) / float(segs)
		draw_rect(Rect2(sx, y, 1.5, bh), Color(0.05, 0.03, 0.06, 0.55))
	draw_rect(Rect2(x, y, bw, bh), Color(0.85, 0.72, 0.5, 0.75), false, 2.0)
	_text(Vector2(x + 8, y + 14), "%d / %d" % [int(ceil(player.hp)), int(player.max_hp)], 15, Color("#fff1dc"))
	_icon(3, Vector2(x - 26, y - 4), 26.0)
	# flasks
	var flasks: int = int(Profile.run.get("flasks_left", 0))
	var maxf_i: int = Profile.max_flasks()
	var fstep: float = 28.0 if maxf_i <= 4 else 23.0
	for i in range(maxf_i):
		var fx: float = x + i * fstep
		var fy: float = y + 26.0
		var lit: bool = i < flasks
		_icon(4, Vector2(fx, fy), 24.0, Color(1, 1, 1, 0.95) if lit else Color(0.3, 0.3, 0.38, 0.55))
		if lit:
			draw_circle(Vector2(fx + 12, fy + 12), 11.0, Color(1.0, 0.7, 0.35, 0.10))
	_text(Vector2(x + 4, y + 65), "Q / F  heal", 11, Color(0.72, 0.68, 0.62), false)
	# boon pips, laid out after the flasks so they never overlap
	var boons: Array = Profile.run.get("boons", [])
	var bx0: float = x + fstep * maxf_i + 4.0
	var avail: float = (x + 240.0) - bx0
	var n_b: int = maxi(1, boons.size())
	var bstep: float = clampf(avail / float(n_b), 14.0, 26.0)
	var bsz: float = clampf(bstep - 2.0, 14.0, 22.0)
	for i in range(boons.size()):
		var bx: float = bx0 + i * bstep
		_icon(12, Vector2(bx, y + 27.0 + (22.0 - bsz) * 0.5), bsz, Color("#ffd98a"))
	# dash indicator & ultimate
	var dx: float = x + 246.0
	var ready: bool = player.dash_cd <= 0.0
	_icon(6, Vector2(dx - 12.0, y + 26.0), 26.0, Color(1, 1, 1, 0.95) if ready else Color(0.4, 0.45, 0.55, 0.55))
	if not ready:
		var p: float = clampf(1.0 - player.dash_cd / maxf(player.dash_cd_max(), 0.01), 0.0, 1.0) if player.has_method("dash_cd_max") else 0.0
		draw_arc(Vector2(dx + 1.0, y + 39.0), 15.0, -PI * 0.5, -PI * 0.5 + TAU * p, 16, Color("#8fd4ff"), 2.5)
	var air: int = int(player.air_jumps_left)
	if int(Profile.upgrades.get("wings", 0)) > 0:
		draw_circle(Vector2(dx + 20.0, y + 24.0), 4.0, Color("#cfe9ff") if air > 0 else Color(0.3, 0.35, 0.45, 0.6))
	# ultimate meter under panel
	var ul: float = clampf(player.ult_meter / 100.0, 0.0, 1.0)
	var ux: float = 18.0
	var uy: float = 96.0
	_panel(Rect2(ux, uy, 268, 22), 0.62, Color(0.95, 0.72, 0.36, 0.6 if ul >= 1.0 else 0.35))
	draw_rect(Rect2(ux + 2, uy + 2, 264.0 * ul, 18), Color("#d98a3a") if ul >= 1.0 else Color("#6b4b2a"))
	if ul >= 1.0:
		var pulse: float = 0.65 + 0.35 * sin(_t * 6.0)
		draw_rect(Rect2(ux + 2, uy + 2, 264.0 * ul, 4), Color(1.0, 0.92, 0.65, pulse))
	_text(Vector2(ux + 8, uy + 16), "ULTIMATE  [T]", 13, Color("#fff1d6") if ul >= 1.0 else Color(0.72, 0.66, 0.58))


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
		_panel(rect, 0.78 if is_act else 0.5, Color(rcol.r, rcol.g, rcol.b, 0.95 if is_act else 0.45))
		if is_act:
			draw_rect(Rect2(bx, y0, 4, 64), rcol)
		var nm: String = _fit_text(str(w.name), 11, 126.0, true)
		_text(Vector2(bx + 9, y0 + 15), nm, 11, Color("#fff1dc") if is_act else Color(0.78, 0.75, 0.7))
		if _weapons != null:
			var idx: int = DB.WEAPON_ORDER.find(str(inst.base))
			if idx < 0: idx = 0
			draw_texture_rect_region(_weapons, Rect2(bx + 7, y0 + 20, 36, 36), Rect2((idx % 8) * 64, int(idx / 8) * 64, 64, 64), Color(1, 1, 1, 0.95 if is_act else 0.62))
		_text(Vector2(bx + 48, y0 + 31), str(r.name), 10, rcol, false)
		# special cooldown
		var scd: float = float(w.get("special_cd", 6.0))
		var left: float = float(player.special_cds.get(str(inst.get("uid", "")), 0.0))
		var cdkey := int(inst.get("uid", 0))
		left = maxf(left, float(player.special_cds.get(cdkey, 0.0)))
		var frac: float = 1.0 - clampf(left / maxf(scd, 0.1), 0.0, 1.0)
		draw_rect(Rect2(bx + 48, y0 + 36, 84, 5), Color(0.05, 0.04, 0.07, 0.9))
		draw_rect(Rect2(bx + 48, y0 + 36, 84 * frac, 5), Color("#ffb15a") if frac >= 1.0 else Color("#6b7b94"))
		_text(Vector2(bx + 48, y0 + 53), "R  special" if frac >= 1.0 else "R  %.1fs" % left, 10, Color(0.75, 0.72, 0.68), false)
		# mods dots
		for mi in range(int(inst.get("mods", []).size())):
			var mcol := Color("#ffd36b")
			draw_circle(Vector2(bx + 51 + mi * 8, y0 + 59), 2.2, mcol)
	_text(Vector2(x0 + 2, y0 + 78), "X  swap weapons", 11, Color(0.65, 0.62, 0.6), false)


func _draw_souls(_player) -> void:
	var x: float = 1006.0
	var y: float = 22.0
	_panel(Rect2(x, y, 250, 44), 0.66)
	_icon(5, Vector2(x + 6, y + 9), 26.0)
	var soul_txt: String = str(Profile.souls)
	_text(Vector2(x + 38, y + 29), soul_txt, 21, Color("#ffe6a8"))
	var nw: float = float(soul_txt.length()) * 11.0
	_text(Vector2(x + 42 + nw, y + 28), "SOULS", 11, Color(0.7, 0.66, 0.6), true)
	_text(Vector2(x + 242, y + 27), "Essence %d" % Profile.essences, 12, Color("#bfe9ff"), false, HORIZONTAL_ALIGNMENT_RIGHT, 76.0)
	# fs
	if _player_ref != null and _player_ref.combo_count > 1:
		_text(Vector2(1256, y + 74), "%d  COMBO" % _player_ref.combo_count, 18, Color("#ffcf6a"), true, HORIZONTAL_ALIGNMENT_RIGHT, 0.0)


var _player_ref = null


func _draw_minimap() -> void:
	if level == null or level.mode == "sanctuary":
		return
	var x: float = 1006.0
	var y: float = 78.0
	var w: float = 250.0
	var h: float = 78.0
	_panel(Rect2(x, y, w, h), 0.56)
	_text(Vector2(x + 8, y + 16), str(level.region.get("name", "Elarion")), 12, Color("#e8d8b8"))
	var map_x: float = x + 10.0
	var map_w: float = w - 20.0
	var map_y: float = y + 36.0
	var total_tiles: float = float(level.width)
	# sliding window around the player (wide enough to show nearby explored sections clearly)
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
		var col := Color(0.55, 0.52, 0.58, 0.55)
		if str(s.template) == "boss_arena":
			col = Color(0.75, 0.35, 0.3, 0.65)
		elif str(s.template) == "heart_chamber":
			col = Color(0.95, 0.6, 0.3, 0.6)
		draw_rect(Rect2(sx0 + 1, map_y, sx1 - sx0 - 2, 22), col)
		# a little floor line
		draw_rect(Rect2(sx0 + 1, map_y + 21, sx1 - sx0 - 2, 2), Color(0.85, 0.78, 0.64, 0.6))
	# secrets markers (breakable walls that are broken -> revealed via chests?)
	for ch in level.chests:
		if (bool(ch.secret) and bool(ch.revealed)) or bool(ch.get("bonus", false)):
			if not bool(ch.opened):
				var mx: float = map_x + map_w * clampf((ch.pos.x / 32.0 - win_x0) / win_tiles, 0.0, 1.0)
				draw_circle(Vector2(mx, map_y + 10), 2.6, Color("#ffd36b"))
	for lo in level.lore_items:
		if bool(lo.revealed) and not bool(lo.read):
			var lx: float = map_x + map_w * clampf((lo.pos.x / 32.0 - win_x0) / win_tiles, 0.0, 1.0)
			draw_rect(Rect2(lx - 2, map_y + 14, 4, 4), Color("#9fdcff"))
	for sh in level.shrines:
		if not bool(sh.used):
			var shx: float = map_x + map_w * clampf((sh.pos.x / 32.0 - win_x0) / win_tiles, 0.0, 1.0)
			draw_circle(Vector2(shx, map_y + 16), 2.4, Color("#ffcf6a"))
	# checkpoints active
	for cp in level.checkpoints:
		if bool(cp.active):
			var cx: float = map_x + map_w * clampf((cp.pos.x / 32.0 - win_x0) / win_tiles, 0.0, 1.0)
			draw_circle(Vector2(cx, map_y + 8), 3.4, Color("#7ff0b0"))
	# arena boss marker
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
	# player dot
	if level.player != null:
		var px2: float = map_x + map_w * clampf((p_tx - win_x0) / win_tiles, 0.0, 1.0)
		draw_circle(Vector2(px2, map_y + 11), 4.2, Color("#ffffff"))
		draw_arc(Vector2(px2, map_y + 11), 6.0 + 1.4 * sin(_t * 5.0), 0.0, TAU, 12, Color(1, 1, 1, 0.6), 1.5)
	# window edge hints
	_text(Vector2(x + w - 8, y + 16), "[M] Map", 11, Color(0.72, 0.68, 0.62), false, HORIZONTAL_ALIGNMENT_RIGHT, 0.0)


func _draw_quest_tracker() -> void:
	if Profile.quest_knight == 1 or Profile.quest_knight == 2:
		var txt: String = "Ser Carrow's Banner — find it in the ruins" if Profile.quest_knight == 1 else "Ser Carrow's Banner — return to him"
		var x: float = 1006.0
		var y: float = 162.0
		_panel(Rect2(x, y, 250, 42), 0.5)
		_icon(28, Vector2(x + 5, y + 9), 22.0)
		_text(Vector2(x + 32, y + 26), txt.substr(0, 30), 11, Color("#ffe6a8"), false)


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
		# cinematic intro overlay
		var t: float = b.intro_timer
		var a: float = clampf(minf((2.35 - t) / 0.35, t / 0.4), 0.0, 1.0)
		draw_rect(Rect2(0, 170, 1280, 260), Color(0.02, 0.015, 0.04, 0.72 * a))
		draw_rect(Rect2(0, 170, 1280, 2), Color(0.85, 0.65, 0.35, 0.6 * a))
		draw_rect(Rect2(0, 428, 1280, 2), Color(0.85, 0.65, 0.35, 0.6 * a))
		_text(Vector2(0, 232), b.boss_name, 48, Color(1.0, 0.92, 0.78, a), true, HORIZONTAL_ALIGNMENT_CENTER, 1280.0)
		_text(Vector2(0, 264), b.title_text, 20, Color(0.88, 0.74, 0.52, a), false, HORIZONTAL_ALIGNMENT_CENTER, 1280.0)
		var intro_text: String = str(DB.boss(b.boss_id).get("intro", ""))
		draw_multiline_string(font_body, Vector2(240, 306), intro_text, HORIZONTAL_ALIGNMENT_CENTER, 800.0, 18, 3, Color(0.92, 0.88, 0.82, a))
		return
	if b.state == "dead":
		return
	var frac: float = clampf(b.hp / b.max_hp, 0.0, 1.0)
	_panel(Rect2(bx - 22, by - 26, bw + 44, 74), 0.7, Color(0.8, 0.62, 0.36, 0.7))
	_text(Vector2(bx, by - 4), b.boss_name, 20, Color("#ffe6b8"))
	_text(Vector2(bx + bw, by - 4), b.title_text, 13, Color(0.76, 0.7, 0.64), false, HORIZONTAL_ALIGNMENT_RIGHT, 0.0)
	var bar_y: float = by + 8.0
	draw_rect(Rect2(bx, bar_y, bw, 20), Color(0.05, 0.03, 0.06, 0.95))
	# lagging damage bar
	draw_rect(Rect2(bx + 2, bar_y + 2, (bw - 4) * clampf(_boss_lag, 0.0, 1.0), 16), Color(0.95, 0.9, 0.82, 0.55))
	var bcol: Color = level.region.get("accent", Color("#e24a5c")) if level.region.get("accent", null) != null else Color("#e24a5c")
	draw_rect(Rect2(bx + 2, bar_y + 2, (bw - 4) * frac, 16), Color("#d84a52") if level.mode == "region" else Color("#e07a3a"))
	draw_rect(Rect2(bx + 2, bar_y + 2, (bw - 4) * frac, 4), Color(1.0, 0.78, 0.62, 0.75))
	# phase ticks
	for th in b.phase_thresholds:
		var tx2: float = bx + 2 + (bw - 4) * float(th)
		draw_rect(Rect2(tx2, bar_y + 1, 2, 18), Color(0.95, 0.85, 0.65, 0.8))
	draw_rect(Rect2(bx, bar_y, bw, 20), Color(0.85, 0.72, 0.5, 0.8), false, 2.0)
	# phase pips
	var total_phases: int = b.phase_thresholds.size() + 1
	for i in range(total_phases):
		var c: Color = Color("#ffd36b") if i <= b.phase_index else Color(0.35, 0.32, 0.36, 0.8)
		draw_circle(Vector2(bx + 8 + i * 14, by + 42), 4.0, c)
	if b.exposed_timer > 0.0:
		_text(Vector2(bx + bw, by + 46), "VULNERABLE  %.1fs" % b.exposed_timer, 13, Color("#9be9ff"), true, HORIZONTAL_ALIGNMENT_RIGHT, 0.0)
	elif b.state == "stagger":
		_text(Vector2(bx + bw, by + 46), "STAGGERED", 13, Color("#ffe6a8"), true, HORIZONTAL_ALIGNMENT_RIGHT, 0.0)
	if b.phase_flash_timer > 0.0 and b.state != "intro":
		var pa: float = clampf(b.phase_flash_timer / 0.5, 0.0, 1.0)
		var phase_txt: String = "PHASE " + ["I", "II", "III", "IV", "V"][clampi(b.phase_index, 0, 4)] if b.phase_index > 0 else "THE GUARDIAN STIRS"
		if b.phase_index > 0:
			_text(Vector2(0, 132), phase_txt, 34, Color(1.0, 0.82, 0.55, minf(pa, 1.0)), true, HORIZONTAL_ALIGNMENT_CENTER, 1280.0)


func _draw_prompt(player) -> void:
	if level == null:
		return
	if level.interact_prompt != "":
		var t: String = level.interact_prompt
		if not (level.mode == "sanctuary" and level.interact_id.get("type", "") == "npc"):
			var w: float = 46.0 + len(t) * 9.0
			var x: float = 640.0 - w * 0.5
			var y: float = 612.0
			_panel(Rect2(x, y, w, 38), 0.8, Color(0.9, 0.75, 0.45, 0.7))
			_text(Vector2(x + 14, y + 25), t, 17, Color("#ffeccd"))
		else:
			var w2: float = 46.0 + len(t) * 9.0
			var x2: float = 640.0 - w2 * 0.5
			_panel(Rect2(x2, 612.0, w2, 38), 0.8, Color(0.9, 0.75, 0.45, 0.7))
			_text(Vector2(x2 + 14, 637.0), t, 17, Color("#ffeccd"))
	# charge indicator above player
	if player != null and player.heavy_charging:
		var cr: float = clampf(player.charge_time / 0.75, 0.0, 1.0)
		var px: float = player.global_position.x - camera_left_x()
		# world-to-screen for the camera; use get_viewport().get_canvas_transform()
		var screen: Vector2 = get_viewport().get_canvas_transform() * (player.global_position + Vector2(0.0, -78.0))
		draw_arc(screen, 16.0, -PI * 0.5, -PI * 0.5 + TAU * cr, 22, Color("#ffcf6a"), 4.0)
		if cr >= 1.0:
			draw_circle(screen, 4.0, Color("#fff2c8"))


func camera_left_x() -> float:
	return 0.0


func _draw_section_title() -> void:
	if _loc_t <= 0.0:
		return
	if level != null and level.boss_active and level.boss != null and is_instance_valid(level.boss):
		return
	var a: float = clampf(_loc_t / 0.5, 0.0, 1.0) * clampf((3.2 - _loc_t) / 0.35, 0.0, 1.0)
	_text(Vector2(0, 196), _loc_title, 38, Color(1.0, 0.92, 0.78, a * 0.95), true, HORIZONTAL_ALIGNMENT_CENTER, 1280.0)
	_text(Vector2(0, 224), _loc_sub, 17, Color(0.86, 0.78, 0.62, a * 0.85), false, HORIZONTAL_ALIGNMENT_CENTER, 1280.0)
	draw_rect(Rect2(520, 234, 240 * a, 1.5), Color(0.85, 0.7, 0.45, a * 0.7))


func _draw_fps() -> void:
	if not Cfg.show_fps:
		return
	var fps: int = int(Engine.get_frames_per_second())
	var col: Color = Color("#9be9a8") if fps >= 55 else (Color("#ffd36b") if fps >= 35 else Color("#ff8a7a"))
	_text(Vector2(1256, 712), "%d FPS" % fps, 13, col, false, HORIZONTAL_ALIGNMENT_RIGHT, 0.0)


func _draw_hints(player) -> void:
	if level == null or level.mode != "region" and level.mode != "cinderheart":
		return
	if _loc_t > 0.0:
		return
	var y: float = 704.0
	var hint: String = "[I] Inventory   [M] Map   [Tab] Quests   [Esc] Pause   [Shift] Roll / Air Dash"
	if player != null and player.state == 3:
		hint = "W/S climb   Space jump off"
	_text(Vector2(24, y), hint, 12, Color(0.72, 0.68, 0.62, 0.7), false)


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
	var col: Color = Color("#ffd15c") if f < 15 else Color("#9eeeff")
	_panel(Rect2(x, y, w, h), 0.6 + 0.18 * flash, Color(col.r, col.g, col.b, 0.45 + 0.45 * flash))
	if f >= 1:
		_text(Vector2(x + 10, y + 15), "EMBER FEVER", 11, Color("#ffe3a6"), true)
		_text(Vector2(x + w - 10, y + 18), "x%d" % f, 18, col, true, HORIZONTAL_ALIGNMENT_RIGHT, 120.0)
		draw_rect(Rect2(x + 8, y + 23, w - 16, 6), Color(0.12, 0.1, 0.09, 0.85))
		draw_rect(Rect2(x + 8, y + 23, (w - 16) * t, 6), col)
		if best > f:
			_text(Vector2(x + 10, y + 47), "Best x%d" % best, 10, Color(0.82, 0.78, 0.7, 0.8), false)
	else:
		_text(Vector2(x + 10, y + 24), "Best Ember Fever x%d" % best, 12, Color(0.85, 0.8, 0.72, 0.9), true)


func _draw_toast() -> void:
	if _toast_t <= 0.0 or _toast_text == "":
		return
	var a: float = clampf(_toast_t / 0.35, 0.0, 1.0)
	var w: float = clampf(len(_toast_text) * 9.2 + 60.0, 280.0, 880.0)
	var x: float = 640.0 - w * 0.5
	_panel(Rect2(x, 560.0, w, 38), 0.78 * a, Color(0.9, 0.75, 0.45, 0.6 * a))
	_text(Vector2(x + 16, 585.0), _toast_text, 15, Color(1.0, 0.9, 0.75, a))
