extends CanvasLayer
class_name GameUI
## All menus, dialogs and full-screen panels of ASHENBOUND (built in code on a small
## set of styled primitives). Gameplay modals keep the HUD visible; full screens hide it.

const COL_TEXT := Color("#f1e6d2")
const COL_DIM := Color("#b3a48d")
const COL_GOLD := Color("#f2c171")
const COL_ACCENT := Color("#e0914a")
const COL_BG := Color("#0d0a0e")
const COL_PANEL := Color("#1a1518")
const COL_BORDER := Color("#b08750")
const COL_RED := Color("#e0655a")
const COL_GREEN := Color("#9cc48a")
const COL_BLUE := Color("#93c8e6")
const GAMEPLAY_MODALS := ["merchant", "lore", "boon", "loot", "event"]
const PAUSE_SCREENS := ["pause", "inventory", "map", "quests", "reward", "death", "ending", "ending_choice", "loot", "settings_pause"]

var main = null
var hud: Hud = null
var root: Control = null
var screen: String = ""
var data: Dictionary = {}
var font_title: Font = null
var font_bold: Font = null
var font_body: Font = null
var font_sc: Font = null
var _icons: Texture2D = null
var _weapons_tex: Texture2D = null
var _last_pause_state: bool = false
var credits_scroll: Control = null
var _ui_panel: Texture2D = null
var _ui_row: Texture2D = null
var _ui_divider: Texture2D = null
var _ui_crest: Texture2D = null
var _ui_frame: Texture2D = null
var _ui_fade_left: Texture2D = null
var _ui_fade_bottom: Texture2D = null
var _vignette: Texture2D = null
var _btn_tex: Dictionary = {}
var _npc_tex: Dictionary = {}
var _ui_alcove: Texture2D = null


class MapCanvas extends Control:
	var mdata: Dictionary = {}
	var map_mode: String = "region"
	var font_b: Font = null
	var font_t: Font = null
	var t_acc: float = 0.0
	var profile_ref = null

	func _process(delta: float) -> void:
		t_acc += delta
		queue_redraw()

	func _draw() -> void:
		var w: float = size.x
		var h: float = size.y
		draw_rect(Rect2(0, 0, w, h), Color(0.05, 0.04, 0.08, 0.85))
		draw_rect(Rect2(0, 0, w, h), Color(0.6, 0.48, 0.3, 0.5), false, 2.0)
		if profile_ref == null:
			return
		if map_mode == "sanctuary":
			_draw_world(w, h)
		else:
			_draw_region(w, h)

	func _ftxt(pos: Vector2, text: String, sz: int, col: Color, bold: bool = false, align: int = HORIZONTAL_ALIGNMENT_LEFT, width: float = -1.0) -> void:
		var f: Font = font_b if bold else font_t
		if align == HORIZONTAL_ALIGNMENT_LEFT:
			draw_string(f, pos, text, HORIZONTAL_ALIGNMENT_LEFT, -1, sz, col)
		elif align == HORIZONTAL_ALIGNMENT_CENTER:
			var wc: float = width if width > 4.0 else 300.0
			draw_string(f, Vector2(pos.x, pos.y), text, HORIZONTAL_ALIGNMENT_CENTER, wc, sz, col)
		else:
			var ww: float = width if width > 4.0 else 500.0
			draw_string(f, Vector2(pos.x - ww, pos.y), text, HORIZONTAL_ALIGNMENT_RIGHT, ww, sz, col)

	func _draw_world(w: float, h: float) -> void:
		var regions: Array = DB.REGIONS
		var y0: float = 46.0
		var gap: float = 4.0
		var rows: int = regions.size() + 1
		var rh: float = clampf((h - 78.0) / float(rows) - gap, 26.0, 44.0)
		_ftxt(Vector2(24, 32), "ELARION — THE HOLY WAR'S HEIRS", 20, Color("#ffe6b8"), true)
		_ftxt(Vector2(w - 24, 32), "World Map", 13, Color(0.75, 0.7, 0.64), false, HORIZONTAL_ALIGNMENT_RIGHT, 0.0)
		for i in range(regions.size()):
			var r: Dictionary = regions[i]
			var unlocked: bool = r.id in profile_ref.unlocked_regions
			var defeated: bool = profile_ref.boss_was_defeated(str(r.boss))
			var cy: float = y0 + i * (rh + gap)
			draw_rect(Rect2(24, cy, w - 48, rh), Color(0.1, 0.085, 0.14, 0.9))
			draw_rect(Rect2(24, cy, 5, rh), r.color if unlocked else Color(0.3, 0.3, 0.35))
			var ty: float = cy + rh * 0.43
			var sy: float = cy + rh * 0.83
			_ftxt(Vector2(44, ty), str(r.name), 15, Color("#ffe6b8") if unlocked else Color(0.5, 0.48, 0.46), true)
			_ftxt(Vector2(44, sy), "Guardian: %s   •   %s" % [str(DB.boss(str(r.boss)).name), "Slain" if defeated else ("Unexplored" if unlocked else "Sealed")], 11, Color(0.8, 0.76, 0.7) if unlocked else Color(0.45, 0.43, 0.42), false)
			var bx: float = w - 160.0
			_ftxt(Vector2(bx, cy + rh * 0.62), "Depth %.0f" % float(r.depth), 13, r.accent if unlocked else Color(0.4, 0.4, 0.4), true, HORIZONTAL_ALIGNMENT_CENTER, 110.0)
		# cinderheart
		var cy2: float = y0 + regions.size() * (rh + gap) + 1.0
		var c_unlocked: bool = profile_ref.cinderheart_unlocked
		draw_rect(Rect2(24, cy2, w - 48, rh), Color(0.18, 0.09, 0.07, 0.92))
		draw_rect(Rect2(24, cy2, 5, rh), Color("#ff8b3a") if c_unlocked else Color(0.3, 0.25, 0.25))
		_ftxt(Vector2(44, cy2 + rh * 0.43), "The Cinderheart", 15, Color("#ffd9b0") if c_unlocked else Color(0.5, 0.46, 0.44), true)
		_ftxt(Vector2(44, cy2 + rh * 0.83), "Beyond the Throne of Ruin — the Eternal Flame's chamber, its keepers and the Mirror Gate.", 11, Color(0.82, 0.74, 0.66) if c_unlocked else Color(0.45, 0.42, 0.4), false)
		var bx2: float = w - 160.0
		_ftxt(Vector2(bx2, cy2 + rh * 0.62), "The End", 13, Color("#ff8b3a") if c_unlocked else Color(0.4, 0.4, 0.4), true, HORIZONTAL_ALIGNMENT_CENTER, 110.0)
		_ftxt(Vector2(24, h - 24), "Endings discovered: %d / 4     Guardians slain: %d / %d     Lore: %d / %d" % [profile_ref.endings_seen.size(), profile_ref.bosses_defeated.size(), DB.BOSSES.size(), profile_ref.lore_found.size(), DB.LORE_ORDER.size()], 13, Color(0.82, 0.76, 0.66), false)
		# pulsing marker on the next unlocked, undefeated region
		for i in range(regions.size()):
			var r2: Dictionary = regions[i]
			if r2.id in profile_ref.unlocked_regions and not profile_ref.boss_was_defeated(str(r2.boss)):
				var py: float = y0 + i * (rh + gap) + rh * 0.5
				var px: float = w - 196.0 + sin(t_acc * 4.0) * 3.0
				draw_colored_polygon([Vector2(px, py - 7), Vector2(px + 8, py), Vector2(px, py + 7), Vector2(px - 8, py)], Color("#ffd36b"))
				break

	func _draw_region(w: float, h: float) -> void:
		var d: Dictionary = mdata
		if d.is_empty():
			return
		_ftxt(Vector2(24, 38), str(d.get("region_name", "Elarion")), 24, Color("#ffe6b8"), true)
		_ftxt(Vector2(w - 24, 38), "Region Map", 14, Color(0.75, 0.7, 0.64), false, HORIZONTAL_ALIGNMENT_RIGHT, 0.0)
		if bool(d.get("cinder", false)):
			_ftxt(Vector2(24, 60), "The Cinderheart — the Eternal Flame's chamber", 14, Color(0.85, 0.72, 0.56), false)
		var secs: Array = d.get("sections", [])
		var tw: float = float(int(d.width))
		var map_x: float = 34.0
		var map_w: float = w - 68.0
		var base_y: float = 190.0
		var row_h: float = 26.0
		# floor guide
		draw_line(Vector2(map_x, base_y + 120), Vector2(map_x + map_w, base_y + 120), Color(0.4, 0.36, 0.3, 0.5), 1.5)
		for s in secs:
			var expl: bool = bool(s.explored)
			var sx0: float = map_x + map_w * float(int(s.x0)) / tw
			var sx1: float = map_x + map_w * float(int(s.x1) + 1) / tw
			var rh: float = 90.0
			var ry: float = base_y
			draw_rect(Rect2(sx0 + 2, ry, sx1 - sx0 - 4, rh), Color(0.15, 0.125, 0.2, 0.9) if expl else Color(0.09, 0.08, 0.11, 0.8))
			draw_rect(Rect2(sx0 + 2, ry, sx1 - sx0 - 4, rh), Color(0.55, 0.45, 0.3, 0.75) if expl else Color(0.3, 0.28, 0.3, 0.5), false, 2.0)
			if not expl:
				_ftxt(Vector2(sx0 + 2, ry + 50), "?", 22, Color(0.45, 0.42, 0.45), true, HORIZONTAL_ALIGNMENT_CENTER, sx1 - sx0 - 4)
				continue
			_ftxt(Vector2(sx0 + 4, ry + 20), str(s.name), 11, Color("#f1e2c6"), true, HORIZONTAL_ALIGNMENT_CENTER, sx1 - sx0 - 8)
			# little floor pattern
			draw_line(Vector2(sx0 + 8, ry + rh - 14), Vector2(sx1 - 8, ry + rh - 14), Color(0.6, 0.55, 0.45, 0.5), 2.0)
		# markers
		var all_cps: Array = d.get("checkpoints", [])
		for cp in all_cps:
			var cx: float = map_x + map_w * float(cp.pos.x) / (tw * 32.0)
			var active: bool = bool(cp.active)
			draw_circle(Vector2(cx, base_y + 50), 6.0, Color("#7ff0b0") if active else Color(0.4, 0.42, 0.45))
			draw_arc(Vector2(cx, base_y + 50), 9.0, 0.0, TAU, 14, Color("#7ff0b0") if active else Color(0.3, 0.3, 0.32), 2.0)
			_ftxt(Vector2(cx - 30, base_y + 74), "Ward" if active else "", 10, Color(0.6, 0.9, 0.75), false, HORIZONTAL_ALIGNMENT_CENTER, 60.0)
		if bool(d.get("cinder", false)):
			if Vector2(d.get("heart_pos", Vector2.ZERO)) != Vector2.ZERO:
				var hx: float = map_x + map_w * float(d.heart_pos.x) / (tw * 32.0)
				var fl: float = 0.7 + 0.3 * sin(t_acc * 3.0)
				draw_circle(Vector2(hx, base_y + 44), 11.0, Color(1.0, 0.6, 0.3, 0.45 * fl))
				draw_colored_polygon([Vector2(hx, base_y + 34), Vector2(hx + 7, base_y + 48), Vector2(hx, base_y + 56), Vector2(hx - 7, base_y + 48)], Color("#ffb347"))
				_ftxt(Vector2(hx - 50, base_y + 74), "Eternal Flame", 10, Color(1.0, 0.8, 0.55), false, HORIZONTAL_ALIGNMENT_CENTER, 100.0)
			if Vector2(d.get("mirror_pos", Vector2.ZERO)) != Vector2.ZERO:
				var mx: float = map_x + map_w * float(d.mirror_pos.x) / (tw * 32.0)
				var known: bool = profile_ref.all_major_lore()
				draw_arc(Vector2(mx, base_y + 46), 8.0, 0.0, TAU, 16, Color("#bfe9ff") if known else Color(0.4, 0.43, 0.5), 2.5)
				_ftxt(Vector2(mx - 44, base_y + 74), "Mirror Gate" if known else "???", 10, Color(0.75, 0.9, 1.0) if known else Color(0.45, 0.45, 0.5), false, HORIZONTAL_ALIGNMENT_CENTER, 88.0)
		# boss marker
		var boss: Dictionary = d.get("boss", {})
		if not boss.is_empty() and not bool(boss.hidden):
			var bs: int = int(boss.section)
			var shown: bool = false
			for s in secs:
				if int(s.index) == bs and bool(s.explored):
					shown = true
			if shown:
				var bx: float = map_x + map_w * 0.86
				draw_colored_polygon([Vector2(bx, base_y + 28), Vector2(bx + 10, base_y + 40), Vector2(bx, base_y + 52), Vector2(bx - 10, base_y + 40)], Color("#8fe6a4") if bool(boss.defeated) else Color("#ff5a4a"))
				_ftxt(Vector2(bx - 70, base_y + 74), str(boss.name) if not bool(boss.defeated) else "Guardian slain", 11, Color("#ffd9b0"), false, HORIZONTAL_ALIGNMENT_CENTER, 140.0)
		# secrets/revealed chests & lore
		for ch in d.get("chests", []):
			if bool(ch.revealed) and not bool(ch.opened):
				var cx2: float = map_x + map_w * float(ch.pos.x) / (tw * 32.0)
				draw_rect(Rect2(cx2 - 3, base_y + 62, 6, 6), Color("#ffd36b"))
		for lo in d.get("lore", []):
			if bool(lo.revealed) and not bool(lo.read):
				var lx: float = map_x + map_w * float(lo.pos.x) / (tw * 32.0)
				draw_rect(Rect2(lx - 3, base_y + 62, 6, 6), Color("#9fdcff"))
		for sh in d.get("shrines", []):
			if not bool(sh.used):
				var shx: float = map_x + map_w * float(sh.pos.x) / (tw * 32.0)
				draw_circle(Vector2(shx, base_y + 64), 3.2, Color("#ffcf6a"))
		# player
		var pp: Vector2 = d.get("player_pos", Vector2.ZERO)
		var px: float = map_x + map_w * clampf(pp.x / (tw * 32.0), 0.0, 1.0)
		draw_circle(Vector2(px, base_y + 44), 6.0, Color("#ffffff"))
		draw_arc(Vector2(px, base_y + 44), 9.0 + 2.0 * sin(t_acc * 5.0), 0.0, TAU, 16, Color(1, 1, 1, 0.65), 2.0)
		_ftxt(Vector2(px - 30, base_y + 24), "You", 12, Color("#ffffff"), true, HORIZONTAL_ALIGNMENT_CENTER, 60.0)
		# legend
		var ly: float = base_y + 150.0
		draw_rect(Rect2(24, ly - 14, w - 48, 74), Color(0.08, 0.07, 0.11, 0.7))
		_ftxt(Vector2(40, ly + 8), "● you     ● kindfire ward (fast travel)     ◆ lore tablet     ■ chest     ● shrine     ▼ guardian", 13, Color(0.78, 0.74, 0.68))
		var rum: bool = profile_ref.archivist_rumor
		_ftxt(Vector2(40, ly + 30), "Explored sections: %d / %d        Archivist's rumor: %s" % [int(d.get("explored_count", 0)), secs.size(), "active — hidden chambers revealed" if rum else "not purchased"], 13, Color(0.7, 0.68, 0.64))
		_ftxt(Vector2(40, ly + 50), "Active checkpoints can be used to fast-travel from the list on the right.", 12, Color(0.6, 0.58, 0.55), false)


class TitleEmbers extends Control:
	var parts: Array = []
	var t: float = 0.0
	var rng := RandomNumberGenerator.new()

	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		set_anchors_preset(Control.PRESET_FULL_RECT)
		rng.seed = 1337
		for i in range(48):
			parts.append(_spawn(true))

	func _spawn(anywhere: bool) -> Dictionary:
		return {
			"x": rng.randf_range(0.0, 1280.0),
			"y": rng.randf_range(0.0, 720.0) if anywhere else rng.randf_range(700.0, 740.0),
			"vy": rng.randf_range(14.0, 52.0), "vx": rng.randf_range(-10.0, 18.0),
			"r": rng.randf_range(1.0, 2.7), "ph": rng.randf_range(0.0, TAU),
			"sp": rng.randf_range(1.0, 2.8), "a": rng.randf_range(0.22, 0.8),
			"warm": rng.randf() < 0.7,
		}

	func _process(delta: float) -> void:
		t += delta
		for i in range(parts.size()):
			var p: Dictionary = parts[i]
			p["y"] = float(p["y"]) - float(p["vy"]) * delta
			p["x"] = float(p["x"]) + (float(p["vx"]) + sin(t * float(p["sp"]) + float(p["ph"])) * 14.0) * delta
			if float(p["y"]) < 84.0:
				parts[i] = _spawn(false)
		queue_redraw()

	func _draw() -> void:
		for p in parts:
			var a: float = float(p["a"]) * (0.55 + 0.45 * sin(t * float(p["sp"]) * 2.0 + float(p["ph"])))
			var pos := Vector2(float(p["x"]), float(p["y"]))
			if bool(p["warm"]):
				draw_circle(pos, float(p["r"]) * 2.6, Color(1.0, 0.45, 0.16, a * 0.15))
				draw_circle(pos, float(p["r"]), Color(1.0, 0.64, 0.3, a))
			else:
				draw_circle(pos, float(p["r"]) * 0.9, Color(0.66, 0.86, 1.0, a * 0.8))


class CreditsScroll extends Control:
	var content: Control = null
	var clip_w: float = 800.0
	var content_w: float = 760.0
	var scroll_y: float = 0.0
	var speed: float = 18.0
	var hold_t: float = 1.6
	var total_h: float = 0.0
	var finished: bool = false
	var _laid_out: bool = false

	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		clip_contents = true
		process_mode = Node.PROCESS_MODE_ALWAYS
		set_process(true)

	func _process(delta: float) -> void:
		if content == null:
			return
		var need_h: float = content.get_combined_minimum_size().y
		if need_h > 1.0 and (not _laid_out or absf(need_h - total_h) > 0.5):
			total_h = need_h
			content.size = Vector2(content_w, total_h)
			var dist: float = maxf(1.0, total_h - size.y + 48.0)
			speed = clampf(dist / 156.0, 12.0, 34.0)
			_laid_out = true
		if not _laid_out or finished:
			return
		if hold_t > 0.0:
			hold_t = maxf(0.0, hold_t - delta)
			return
		scroll_y += speed * delta
		var max_scroll: float = maxf(0.0, total_h - size.y + 48.0)
		if scroll_y >= max_scroll:
			scroll_y = max_scroll
			finished = true
		content.position = Vector2((clip_w - content_w) * 0.5, -scroll_y)


func _ready() -> void:
	layer = 30
	process_mode = Node.PROCESS_MODE_ALWAYS
	font_title = _font("res://assets/fonts/CinzelDecorative-Regular.ttf")
	font_bold = _font("res://assets/fonts/Cinzel.ttf")
	font_body = _font("res://assets/fonts/Spectral-Regular.ttf")
	font_sc = _font("res://assets/fonts/Spectral-SemiBold.ttf")
	_icons = _tex("res://assets/sprites/ui_icons.png")
	_weapons_tex = _tex("res://assets/sprites/weapons.png")
	_ui_panel = _tex("res://assets/sprites/ui_panel.png")
	_ui_row = _tex("res://assets/sprites/ui_panel_row.png")
	_ui_divider = _tex("res://assets/sprites/ui_divider.png")
	_ui_crest = _tex("res://assets/sprites/ui_crest.png")
	_ui_frame = _tex("res://assets/sprites/ui_screenframe.png")
	_ui_alcove = _tex("res://assets/sprites/ui_portrait_alcove.png")
	for nid in ["orla", "archivist", "vesper", "morgrave", "carrow", "flame_child"]:
		_npc_tex[nid] = _tex("res://assets/sprites/npc_%s.png" % nid)
	_ui_fade_left = _tex("res://assets/sprites/ui_fade_left.png")
	_ui_fade_bottom = _tex("res://assets/sprites/ui_fade_bottom.png")
	_vignette = _tex("res://assets/sprites/vignette.png")
	_btn_tex.clear()
	for bv in ["iron", "gilded", "crimson", "disabled"]:
		for bs in ["normal", "hover", "pressed", "disabled"]:
			_btn_tex[bv + "_" + bs] = _tex("res://assets/sprites/ui_btn_%s_%s.png" % [bv, bs])
	hud = Hud.new()
	hud.main = main
	add_child(hud)
	root = Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)


func _font(path: String) -> Font:
	if ResourceLoader.exists(path):
		return load(path)
	return ThemeDB.fallback_font


func _tex(path: String) -> Texture2D:
	if ResourceLoader.exists(path):
		return load(path)
	return null


# ===========================================================================
# PUBLIC API
# ===========================================================================
func hides_hud() -> bool:
	return screen != "" and not (screen in GAMEPLAY_MODALS)


func pauses_gameplay() -> bool:
	return screen in ["pause", "inventory", "map", "quests", "reward", "death", "ending", "ending_choice", "loot", "settings", "lore", "boon", "event", "merchant", "npc"]


func show_toast(text: String, dur: float = 2.8) -> void:
	if hud != null:
		hud.show_toast(text, dur)


func set_screen(s_name: String, d: Dictionary = {}) -> void:
	screen = s_name
	data = d
	_rebuild()
	_notify_pause()


func clear() -> void:
	screen = ""
	data = {}
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_clear_root()
	_notify_pause()


func _notify_pause() -> void:
	if main != null and main.has_method("set_ui_pause"):
		main.set_ui_pause(screen != "" and pauses_gameplay())


func _clear_root() -> void:
	credits_scroll = null
	for c in root.get_children():
		c.queue_free()


func _rebuild() -> void:
	_clear_root()
	if screen == "":
		root.mouse_filter = Control.MOUSE_FILTER_IGNORE
		return
	root.mouse_filter = Control.MOUSE_FILTER_STOP
	match screen:
		"title": _build_title()
		"confirm_new": _build_confirm_new()
		"credits": _build_credits()
		"intro": _build_intro()
		"settings": _build_settings()
		"region_select": _build_region_select()
		"npc": _build_npc()
		"merchant": _build_merchant()
		"inventory": _build_inventory()
		"map": _build_map()
		"quests": _build_quests()
		"pause": _build_pause()
		"lore": _build_lore()
		"boon": _build_boon()
		"loot": _build_loot()
		"event": _build_event()
		"ending_choice": _build_ending_choice()
		"reward": _build_reward()
		"death": _build_death()
		"ending": _build_ending()
		_:
			screen = ""
			root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if hides_hud():
		_frame()


# ===========================================================================
# UI PRIMITIVES
# ===========================================================================
func _bg(path: String, dim_alpha: float = 0.5, dim_col: Color = Color(0.04, 0.03, 0.07, 1.0)) -> void:
	var tr := TextureRect.new()
	tr.texture = _tex(path)
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	tr.position = Vector2.ZERO
	tr.size = Vector2(1280, 720)
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(tr)
	if dim_alpha > 0.0:
		var cr := ColorRect.new()
		cr.color = Color(dim_col.r, dim_col.g, dim_col.b, dim_alpha)
		cr.position = Vector2.ZERO
		cr.size = Vector2(1280, 720)
		cr.mouse_filter = Control.MOUSE_FILTER_IGNORE
		root.add_child(cr)
	if _vignette != null:
		var vg := TextureRect.new()
		vg.texture = _vignette
		vg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		vg.stretch_mode = TextureRect.STRETCH_SCALE
		vg.position = Vector2.ZERO
		vg.size = Vector2(1280, 720)
		vg.modulate = Color(1, 1, 1, 0.8)
		vg.mouse_filter = Control.MOUSE_FILTER_IGNORE
		root.add_child(vg)


func _frame() -> void:
	if _ui_frame == null:
		return
	var fr := TextureRect.new()
	fr.texture = _ui_frame
	fr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	fr.stretch_mode = TextureRect.STRETCH_SCALE
	fr.position = Vector2.ZERO
	fr.size = Vector2(1280, 720)
	fr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(fr)


func _ornament(cx: float, y: float, w: float = 360.0, alpha: float = 0.95, parent: Node = null) -> TextureRect:
	var tr := TextureRect.new()
	tr.texture = _ui_divider
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.stretch_mode = TextureRect.STRETCH_SCALE
	tr.position = Vector2(cx - w * 0.5, y)
	tr.size = Vector2(w, 18.0)
	tr.modulate = Color(1, 1, 1, alpha)
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	(parent if parent != null else root).add_child(tr)
	return tr


func _crest(x: float, y: float, sz: float, alpha: float = 1.0, parent: Node = null) -> TextureRect:
	var tr := TextureRect.new()
	tr.texture = _ui_crest
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	tr.position = Vector2(x, y)
	tr.size = Vector2(sz, sz)
	tr.modulate = Color(1, 1, 1, alpha)
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	(parent if parent != null else root).add_child(tr)
	return tr


func _ui_tint(border: Color) -> Color:
	var m: float = maxf(border.r, maxf(border.g, border.b))
	if m <= 0.001:
		m = 0.001
	var t := Color(border.r / m, border.g / m, border.b / m, 1.0)
	var lum: float = border.r * 0.3 + border.g * 0.45 + border.b * 0.25
	var s: float = 0.58 + 0.46 * clampf(lum, 0.0, 1.0)
	return Color(t.r * s, t.g * s, t.b * s, 1.0)


func _dim(alpha: float = 0.72, col: Color = Color(0.03, 0.025, 0.055, 1.0)) -> void:
	var cr := ColorRect.new()
	cr.color = Color(col.r * 0.5, col.g * 0.5, col.b * 0.5, alpha) if col.r + col.g + col.b > 0.0 else Color(0.03, 0.025, 0.055, alpha)
	cr.position = Vector2.ZERO
	cr.size = Vector2(1280, 720)
	root.add_child(cr)


func _panel(x: float, y: float, w: float, h: float, op: float = 0.94, border: Color = COL_BORDER) -> Panel:
	var p := Panel.new()
	if _ui_panel != null:
		var sb := StyleBoxTexture.new()
		sb.texture = _ui_panel
		sb.texture_margin_left = 30.0
		sb.texture_margin_right = 30.0
		sb.texture_margin_top = 30.0
		sb.texture_margin_bottom = 30.0
		var tint := _ui_tint(border)
		sb.modulate_color = Color(tint.r, tint.g, tint.b, clampf(op, 0.12, 1.0))
		p.add_theme_stylebox_override("panel", sb)
	else:
		var sb2 := StyleBoxFlat.new()
		sb2.bg_color = Color(0.075, 0.06, 0.11, op)
		sb2.border_color = border
		sb2.set_border_width_all(2)
		sb2.set_corner_radius_all(6)
		sb2.shadow_color = Color(0, 0, 0, 0.45)
		sb2.shadow_size = 8
		p.add_theme_stylebox_override("panel", sb2)
	p.position = Vector2(x, y)
	p.size = Vector2(w, h)
	root.add_child(p)
	return p


func _label(text: String, x: float, y: float, w: float, size: int = 16, col: Color = COL_TEXT, bold: bool = false, wrap: bool = false, h: float = -1.0, align: int = HORIZONTAL_ALIGNMENT_LEFT, parent: Node = null) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font_bold if bold else font_body)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	l.add_theme_color_override("font_shadow_color", Color(0.02, 0.015, 0.02, 0.72))
	l.add_theme_constant_override("shadow_offset_x", 1)
	l.add_theme_constant_override("shadow_offset_y", 2)
	l.add_theme_constant_override("shadow_outline_size", 2)
	l.horizontal_alignment = align
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if wrap:
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.size = Vector2(w, h if h > 0.0 else 40.0)
	else:
		l.size = Vector2(w, h if h > 0.0 else float(size) + 10.0)
	l.position = Vector2(x, y)
	(parent if parent != null else root).add_child(l)
	return l


func _logo(text: String, x: float, y: float, w: float, size: int, col: Color, align: int = HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font_title)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	l.add_theme_color_override("font_outline_color", Color(0.05, 0.032, 0.035, 0.92))
	l.add_theme_constant_override("outline_size", 10)
	l.add_theme_color_override("font_shadow_color", Color(0.0, 0.0, 0.0, 0.75))
	l.add_theme_constant_override("shadow_offset_x", 2)
	l.add_theme_constant_override("shadow_offset_y", 3)
	l.add_theme_constant_override("shadow_outline_size", 4)
	l.horizontal_alignment = align
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	l.size = Vector2(w, float(size) + 16.0)
	l.position = Vector2(x, y)
	root.add_child(l)
	return l


func _button(text: String, x: float, y: float, w: float, h: float, cb: Callable, enabled: bool = true, accent: Color = COL_ACCENT, parent: Node = null, size: int = 16) -> Button:
	var b := Button.new()
	b.text = text
	b.position = Vector2(x, y)
	b.size = Vector2(w, h)
	b.custom_minimum_size = Vector2(w, h)
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_override("font", font_bold)
	b.add_theme_font_size_override("font_size", size)
	b.clip_text = true
	b.add_theme_color_override("font_color", Color("#f4e8d0"))
	b.add_theme_color_override("font_hover_color", Color("#fff3d9"))
	b.add_theme_color_override("font_pressed_color", Color("#ffe0aa"))
	b.add_theme_color_override("font_disabled_color", Color(0.52, 0.49, 0.47))
	b.add_theme_color_override("font_outline_color", Color(0.04, 0.028, 0.03, 0.85))
	b.add_theme_constant_override("outline_size", 2)
	b.disabled = not enabled
	var variant: String = "iron"
	if not enabled:
		variant = "disabled"
	elif accent.r > 0.6 and accent.g < 0.52 and accent.b < 0.52:
		variant = "crimson"
	elif accent.r > 0.72 and accent.g > 0.48 and accent.b < accent.g * 1.05:
		variant = "gilded"
	for state in ["normal", "hover", "pressed", "disabled"]:
		var st_tex: Texture2D = _btn_tex.get(variant + "_" + state, null)
		if st_tex != null:
			var sb := StyleBoxTexture.new()
			sb.texture = st_tex
			sb.texture_margin_left = 22.0
			sb.texture_margin_right = 22.0
			sb.texture_margin_top = 12.0
			sb.texture_margin_bottom = 12.0
			sb.content_margin_left = 10.0
			sb.content_margin_right = 10.0
			sb.content_margin_top = 4.0
			sb.content_margin_bottom = 4.0
			b.add_theme_stylebox_override(state, sb)
		else:
			var sf := StyleBoxFlat.new()
			sf.bg_color = Color(0.12, 0.1, 0.13, 0.95) if state != "hover" else Color(0.22, 0.17, 0.16, 0.98)
			sf.border_color = accent
			sf.set_border_width_all(2)
			sf.set_corner_radius_all(4)
			b.add_theme_stylebox_override(state, sf)
	if cb.is_valid():
		b.pressed.connect(cb)
	(parent if parent != null else root).add_child(b)
	return b


func _scroll(x: float, y: float, w: float, h: float) -> VBoxContainer:
	var sc := ScrollContainer.new()
	sc.position = Vector2(x, y)
	sc.size = Vector2(w, h)
	sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	sc.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	if _ui_row != null:
		var sbt := StyleBoxTexture.new()
		sbt.texture = _ui_row
		sbt.texture_margin_left = 14.0
		sbt.texture_margin_right = 14.0
		sbt.texture_margin_top = 14.0
		sbt.texture_margin_bottom = 14.0
		sbt.content_margin_left = 10.0
		sbt.content_margin_right = 10.0
		sbt.content_margin_top = 10.0
		sbt.content_margin_bottom = 10.0
		sbt.modulate_color = Color(0.72, 0.66, 0.58, 0.9)
		sc.add_theme_stylebox_override("panel", sbt)
	else:
		var sb := StyleBoxFlat.new()
		sb.bg_color = Color(0.045, 0.038, 0.07, 0.6)
		sb.border_color = Color(0.35, 0.29, 0.22, 0.5)
		sb.set_border_width_all(1)
		sb.set_corner_radius_all(4)
		sb.content_margin_left = 8.0
		sb.content_margin_right = 8.0
		sb.content_margin_top = 8.0
		sb.content_margin_bottom = 8.0
		sc.add_theme_stylebox_override("panel", sb)
	var th := Theme.new()
	var track := StyleBoxFlat.new()
	track.bg_color = Color(0.04, 0.032, 0.035, 0.85)
	track.border_color = Color(0.46, 0.35, 0.22, 0.75)
	track.set_border_width_all(1)
	track.content_margin_left = 3.0
	track.content_margin_right = 3.0
	th.set_stylebox("scroll", "VScrollBar", track)
	var grab := StyleBoxFlat.new()
	grab.bg_color = Color("#93703f")
	grab.border_color = Color("#dcb26f")
	grab.set_border_width_all(1)
	grab.set_corner_radius_all(2)
	th.set_stylebox("grabber", "VScrollBar", grab)
	var grab_h := grab.duplicate() as StyleBoxFlat
	grab_h.bg_color = Color("#c08f4c")
	th.set_stylebox("grabber_highlight", "VScrollBar", grab_h)
	th.set_stylebox("grabber_pressed", "VScrollBar", grab_h)
	sc.theme = th
	root.add_child(sc)
	var vb := VBoxContainer.new()
	vb.custom_minimum_size.x = w - 32.0
	vb.add_theme_constant_override("separation", 6)
	sc.add_child(vb)
	return vb


func _sep(parent: Node, h: float = 8.0) -> void:
	var c := Control.new()
	c.custom_minimum_size = Vector2(10, h)
	parent.add_child(c)


func _row_label(parent: Node, text: String, size: int = 15, col: Color = COL_TEXT, bold: bool = false, wrap: bool = true) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font_bold if bold else font_body)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	if wrap:
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	else:
		l.clip_text = true
		l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	parent.add_child(l)
	return l


func _hbox(parent: Node, sep: int = 8) -> HBoxContainer:
	var hb := HBoxContainer.new()
	hb.add_theme_constant_override("separation", sep)
	hb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	parent.add_child(hb)
	return hb


func _card(parent: Node, col: Color = Color(0.12, 0.1, 0.17, 0.9)) -> PanelContainer:
	var pc := PanelContainer.new()
	if _ui_row != null:
		var sb := StyleBoxTexture.new()
		sb.texture = _ui_row
		sb.texture_margin_left = 14.0
		sb.texture_margin_right = 14.0
		sb.texture_margin_top = 14.0
		sb.texture_margin_bottom = 14.0
		sb.content_margin_left = 10.0
		sb.content_margin_right = 10.0
		sb.content_margin_top = 6.0
		sb.content_margin_bottom = 6.0
		var lum: float = col.r * 0.3 + col.g * 0.5 + col.b * 0.2
		var active: bool = lum > 0.092
		sb.modulate_color = Color(0.96, 0.84, 0.66, clampf(col.a, 0.78, 1.0)) if active else Color(0.55, 0.5, 0.47, clampf(col.a, 0.65, 0.9))
		pc.add_theme_stylebox_override("panel", sb)
	else:
		var sb2 := StyleBoxFlat.new()
		sb2.bg_color = col
		sb2.border_color = Color(col.r + 0.2, col.g + 0.17, col.b + 0.14, 0.55)
		sb2.set_border_width_all(1)
		sb2.set_corner_radius_all(4)
		sb2.content_margin_left = 10.0
		sb2.content_margin_right = 10.0
		sb2.content_margin_top = 6.0
		sb2.content_margin_bottom = 6.0
		pc.add_theme_stylebox_override("panel", sb2)
	pc.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	parent.add_child(pc)
	return pc


func _bar(x: float, y: float, w: float, h: float, frac: float, col: Color, back: Color = Color(0.05, 0.04, 0.07, 0.95)) -> void:
	var b := ColorRect.new()
	b.color = back
	b.position = Vector2(x, y)
	b.size = Vector2(w, h)
	b.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(b)
	var f := ColorRect.new()
	f.color = col
	f.position = Vector2(x + 1, y + 1)
	f.size = Vector2(maxf(0.0, (w - 2.0) * clampf(frac, 0.0, 1.0)), h - 2.0)
	f.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(f)


func _icon_rect(icon_idx: int, x: float, y: float, sz: float, mod: Color = Color(1, 1, 1, 1), parent: Node = null) -> TextureRect:
	var tr := TextureRect.new()
	var at := AtlasTexture.new()
	at.atlas = _icons
	at.region = Rect2((icon_idx % 8) * 24, int(icon_idx / 8) * 24, 24, 24)
	tr.texture = at
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	tr.position = Vector2(x, y)
	tr.size = Vector2(sz, sz)
	tr.custom_minimum_size = Vector2(sz, sz)
	tr.modulate = mod
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	(parent if parent != null else root).add_child(tr)
	return tr


func _weapon_icon(weapon_id: String, x: float, y: float, sz: float, mod: Color = Color(1, 1, 1, 1), parent: Node = null) -> TextureRect:
	var tr := TextureRect.new()
	var idx: int = DB.WEAPON_ORDER.find(weapon_id)
	if idx < 0: idx = 0
	var at := AtlasTexture.new()
	at.atlas = _weapons_tex
	at.region = Rect2((idx % 8) * 64, int(idx / 8) * 64, 64, 64)
	tr.texture = at
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	tr.position = Vector2(x, y)
	tr.size = Vector2(sz, sz)
	tr.custom_minimum_size = Vector2(sz, sz)
	tr.modulate = mod
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	(parent if parent != null else root).add_child(tr)
	return tr


# ===========================================================================
# TITLE / INTRO / CREDITS
# ===========================================================================
func _build_title() -> void:
	_bg("res://assets/sprites/bg_title.png", 0.1, Color(0.02, 0.015, 0.025, 1.0))
	# cinematic fades: warm dark left, soft bottom
	if _ui_fade_left != null:
		var fl := TextureRect.new()
		fl.texture = _ui_fade_left
		fl.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		fl.stretch_mode = TextureRect.STRETCH_SCALE
		fl.position = Vector2.ZERO
		fl.size = Vector2(790, 720)
		fl.mouse_filter = Control.MOUSE_FILTER_IGNORE
		root.add_child(fl)
	if _ui_fade_bottom != null:
		var fb := TextureRect.new()
		fb.texture = _ui_fade_bottom
		fb.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		fb.stretch_mode = TextureRect.STRETCH_SCALE
		fb.position = Vector2(0, 470)
		fb.size = Vector2(1280, 250)
		fb.mouse_filter = Control.MOUSE_FILTER_IGNORE
		root.add_child(fb)
	var embers := TitleEmbers.new()
	root.add_child(embers)
	# emblem + masthead
	_crest(54, 46, 158, 1.0)
	var over := _label("ELARION  ·  THE AGE OF EMBERS", 228, 62, 540, 13, Color("#d8ae70"), false)
	over.add_theme_font_override("font", font_sc)
	var tsz: int = 68
	var tw: float = font_title.get_string_size("ASHENBOUND", HORIZONTAL_ALIGNMENT_LEFT, -1, tsz).x
	if tw > 536.0:
		tsz = int(floor(68.0 * 536.0 / tw))
	_logo("ASHENBOUND", 224, 84, 600, tsz, Color("#ffe1a8"))
	var tag := _label("THE FLAME REMEMBERS. THE KINGDOM DOES NOT.", 230, 168, 540, 15, Color("#f0d199"), false)
	tag.add_theme_font_override("font", font_sc)
	_ornament(448, 196, 440, 0.95)
	_label("A dark-fantasy action roguelite. Rise as the Ashenbound, carve through the ruined kingdom of Elarion, uncover the truth of the Shattering, and decide the fate of the Eternal Flame.", 76, 228, 620, 16, Color("#eadcc5"), false, true, 130.0)
	# carved menu tablet
	var created: bool = Profile.created
	var ph: float = 424.0 if created else 352.0
	_panel(812, 140, 376, ph, 0.94)
	_label("THE LAST HEARTH", 824, 158, 352, 17, Color("#ffe2b0"), true, false, -1, HORIZONTAL_ALIGNMENT_CENTER)
	_ornament(1000, 186, 270, 0.9)
	var y: float = 240.0
	if created:
		var st := _label("SOULS %d  ◆  ESSENCES %d  ◆  GUARDIANS %d/%d" % [Profile.souls, Profile.essences, Profile.bosses_defeated.size(), DB.BOSSES.size()], 824, 211, 352, 11, Color("#e2cda8"), false, false, -1, HORIZONTAL_ALIGNMENT_CENTER)
		st.add_theme_font_override("font", font_sc)
		_button("CONTINUE", 834, y, 332, 46, func(): main.on_title_continue(), true, COL_GOLD, null, 18)
		y += 54.0
		_button("NEW PILGRIMAGE", 834, y, 332, 44, func(): set_screen("confirm_new"), true, COL_ACCENT, null, 15)
		y += 52.0
	else:
		_label("No ember burns yet. Begin your first pilgrimage.", 834, 210, 332, 14, Color("#c9b594"), false, true, 44.0, HORIZONTAL_ALIGNMENT_CENTER)
		_button("BEGIN THE PILGRIMAGE", 834, 258, 332, 48, func(): main.on_new_profile_confirmed(), true, COL_GOLD, null, 18)
		y = 318.0
	_button("SETTINGS", 834, y, 332, 42, func(): open_settings("title"), true, COL_ACCENT, null, 14)
	y += 50.0
	_button("CREDITS", 834, y, 332, 42, func(): set_screen("credits"), true, COL_ACCENT, null, 14)
	y += 50.0
	_button("QUIT", 834, y, 332, 42, func(): main.quit_game(), true, COL_ACCENT, null, 14)
	if created:
		var note := "Ser Carrow's banner still waits in the ruins." if Profile.quest_knight == 1 else "The Hearth keeps every lesson the dark takes from you."
		var nl := _label(note, 824, 522, 352, 12, Color("#c2ab86"), false, true, 34.0, HORIZONTAL_ALIGNMENT_CENTER)
		nl.add_theme_font_override("font", font_sc)
	var foot := _label("WASD move  •  Space jump  •  Shift roll / air dash  •  J attack  •  K heavy  •  L parry  •  R special  •  T ultimate", 0, 688, 1280, 12, Color("#d3bf9f"), false, false, -1, HORIZONTAL_ALIGNMENT_CENTER)
	foot.add_theme_font_override("font", font_sc)


func _build_confirm_new() -> void:
	_dim(0.8)
	_panel(360, 230, 560, 250, 0.96, COL_RED)
	_label("ERASE THE OLD EMBER?", 390, 256, 500, 26, Color("#ffb0a0"), true)
	_label("A new pilgrimage would wipe every unlocked weapon, skin, armor set, permanent upgrade, lore page and ending you have found. This cannot be undone.", 390, 304, 500, 16, COL_TEXT, false, true, 90.0)
	_button("Erase everything and begin anew", 390, 414, 300, 42, func(): main.on_new_profile_confirmed(), true, COL_RED)
	_button("Cancel", 708, 414, 180, 42, func(): open_title())


func _build_credits() -> void:
	Sfx.play_music("blade", 1.4)
	_bg("res://assets/sprites/bg_title.png", 0.84, Color(0.015, 0.012, 0.016, 1.0))
	var embers := TitleEmbers.new()
	embers.position = Vector2.ZERO
	embers.size = Vector2(1280, 720)
	root.add_child(embers)
	var shade := ColorRect.new()
	shade.color = Color(0.024, 0.018, 0.022, 0.66)
	shade.position = Vector2(216, 78)
	shade.size = Vector2(848, 538)
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(shade)
	var cr := CreditsScroll.new()
	cr.position = Vector2(240, 84)
	cr.size = Vector2(800, 516)
	root.add_child(cr)
	var vb := VBoxContainer.new()
	vb.position = Vector2(20, 0)
	vb.size = Vector2(760, 10)
	vb.add_theme_constant_override("separation", 8)
	cr.content = vb
	cr.add_child(vb)
	credits_scroll = cr

	var ct := TextureRect.new()
	ct.texture = _ui_crest
	ct.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	ct.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	ct.custom_minimum_size = Vector2(760, 112)
	ct.modulate = Color(1, 1, 1, 0.95)
	ct.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vb.add_child(ct)
	_credit_label(vb, "ASHENBOUND", 42, Color("#ffe1a8"), "title", 0)
	_credit_rule(vb)
	_credit_label(vb, "THE BALLAD OF THE FALLEN KING", 25, Color("#f2c171"), "title", 2)
	_credit_label(vb, "A story of Elarion, and the crown that was never meant to last", 13, Color("#c9b08b"), "sc", 4)
	_credit_gap(vb, 12)
	_credit_label(vb, "Before Elarion had maps, it had a king.\nBefore it had a flame, it had a winter.", 16, Color("#d8c5aa"), "body", 7)
	_credit_gap(vb, 10)

	var chapters: Array = [
		["— I · THE DYING CROWN —", "His name was written in every chronicle once. It is written in none of them now.\n\nHe was young when the snow came early and did not leave. The harvest blackened in the fields. The bells of the capital rang for the dead until the bellringers themselves fell silent. The court spoke of surrender. The priests spoke of penance. The young king spoke to no one. He wrapped himself in a grey cloak, took off his crown, and walked alone into the dark beneath the citadel, where the old fires were said to sleep."],
		["— II · THE BARGAIN —", "At the root of the world he found a flame no larger than a coal. It did not burn him. It asked what he would give to keep his kingdom alive.\n\n\"Anything,\" he said.\n\n\"Even your name?\"\n\nHe thought of the children in the snow, the empty granaries, the bells. A king is only a servant with a heavier cloak. If his people lived, let them forget the servant.\n\nHe said yes. He carried the flame up into the light, and the winter broke."],
		["— III · THE GOLDEN AGE —", "For a hundred years Elarion did not know death. The fields yielded gold. Towers rose higher than the mountains. The king's face never aged, though his friends did; he buried every one of them, and then their children, and then theirs. His scribes wrote of the King Who Endures. They no longer wrote his name. It slid from the pages like snow from a roof, and when he opened his own mouth to speak it, only the title came out.\n\nHe wore a crown of iron and told himself it was worth it. The Flame asked for nothing, at first. It only asked to be fed."],
		["— IV · THE FIRST CRACK —", "The first crack was not made by an enemy. A plague-doctor demanded a cure. A general demanded a victory. A mother demanded her son. The Flame answered every prayer, and every answer cost a life somewhere the king could not see. He learned that the kingdom's light was a wick, and the wax was its people.\n\nHe tried to close the gates. He tried to starve the flame. He ordered the first guardians to bind it. Each oath he swore to protect Elarion became another chain around the same old coal. The court turned on itself. The Regent sealed the throne behind him. The first cracks spread through the floor of heaven, and the bells of Elarion rang all at once."],
		["— V · THE KING WITHOUT A NAME —", "When the Flame shattered, the kingdom did not die. It only began to remember how. The king remained in the Cinderheart, neither alive nor gone, guarding a throne that had never truly been his. He forgot the grey cloak. He forgot the bargain. He forgot the boy who had once wanted only to save a field of wheat. What remained was a crown, a sword, and a question he could no longer answer: was I the king who saved them, or the king who ate them?\n\nThe histories call him the Forgotten King. They are kinder than he is. He does not ask to be remembered. He only asks that someone come far enough to hear the whole story."],
		["— EPILOGUE · THE EMPTY THRONE —", "Every flame asks a price. Every kingdom chooses who pays it. The fallen king waits beneath the ash, not to keep his crown, but to see whether anyone will come who can finally refuse the bargain.\n\nThat is the story the Sanctuary tells in the dark. It is not a happy story. It is a true one. And somewhere below the ruined citadel, an empty throne still listens for footsteps."],
	]
	for ch in chapters:
		_credit_label(vb, str(ch[0]), 15, Color("#e8b96f"), "sc", 4)
		_credit_label(vb, str(ch[1]), 17, Color("#eadfcd"), "body", 7)
		_credit_gap(vb, 14)

	_credit_label(vb, "— BEFORE THE KING · THE HOLY WAR —", 15, Color("#e8b96f"), "sc", 4)
	_credit_label(vb, "Before Elarion, there was God and the Devil.\n\nGod shaped the sky and demanded that every knee bow. The Devil — first and brightest of the angels, the Morning Star — refused. For a thousand years heaven and hell broke against each other, and neither could win. God's final blow drove the Devil into the pit beneath the world, but it shattered God's own heart. From that wound fell one spark. A young king found it in the dark, and called it the Eternal Flame.\n\nElarion was built on the grave of God and the prison of the Devil. The holy war never ended. It only learned to speak through the Flame — and in the ruins of the Sundered Heaven, the Devil's Maw and the Throne of Ruin, its last soldiers are still waiting for someone to finish it.", 17, Color("#eadfcd"), "body", 7)
	_credit_gap(vb, 22)

	_credit_rule(vb)
	_credit_gap(vb, 8)
	_credit_label(vb, "ASHENBOUND", 30, Color("#ffe1a8"), "title", 0)
	_credit_label(vb, "An original dark-fantasy action roguelite built in Godot 4.3", 14, Color("#cfbea4"), "sc", 4)
	_credit_gap(vb, 12)

	_credit_label(vb, "— THE SANCTUARY —", 15, Color("#ffd36b"), "sc", 6)
	_credit_label(vb, "Orla, the Blacksmith  ·  The Archivist  ·  Vesper, the Merchant\nMorgrave, the Bonekeeper  ·  Ser Carrow, the Lost Knight  ·  The Flame Child", 15, Color("#e9dcc6"), "body", 7)
	_credit_gap(vb, 10)

	_credit_label(vb, "— THE GUARDIANS —", 15, Color("#ffd36b"), "sc", 6)
	_credit_label(vb, "The Iron Regent  ·  The Buried Titan  ·  Gloomroot Matriarch  ·  The Hollow Stag\nThe Silent Saint  ·  Rimewrought Colossus  ·  The Eternal Warden\nThe Fallen Seraph  ·  The Morning Star  ·  The Dying God\nThe Flame Devourer  ·  The Forgotten King  ·  The Shattered Soul", 15, Color("#e9dcc6"), "body", 7)
	_credit_gap(vb, 10)

	_credit_label(vb, "— WORLD OF ELARION —", 15, Color("#ffd36b"), "sc", 6)
	_credit_label(vb, "Ten ruined regions and the Cinderheart\n25 weapons  ·  6 rarity tiers  ·  11 modifiers  ·  39 enemies  ·  13 bosses\n16 Ash Boons  ·  9 permanent upgrade lines  ·  8 armor sets  ·  10 weapon skins\n35 lore entries  ·  4 endings", 15, Color("#e9dcc6"), "body", 7)
	_credit_gap(vb, 10)

	_credit_label(vb, "— MUSIC —", 15, Color("#ffd36b"), "sc", 6)
	_credit_label(vb, "Featured credits song — \"Blade\"\nOriginal ASHENBOUND score and soundscape\n13 music tracks  ·  106 sound effects", 15, Color("#e9dcc6"), "body", 7)
	_credit_gap(vb, 10)

	_credit_label(vb, "— CREATED WITH —", 15, Color("#ffd36b"), "sc", 6)
	_credit_label(vb, "Godot 4.3  ·  GDScript\nOriginal world, lore, characters, weapons, enemies and art created for this game", 15, Color("#e9dcc6"), "body", 7)
	_credit_gap(vb, 18)

	_credit_rule(vb)
	_credit_gap(vb, 10)
	_credit_label(vb, "THE FLAME REMEMBERS", 28, Color("#ffd98f"), "title", 2)
	_credit_label(vb, "Thank you for playing.", 16, Color("#e6d6bd"), "sc", 4)
	_credit_gap(vb, 56)

	# Top and bottom fades soften the roll like a cinematic curtain.
	var ft := TextureRect.new()
	ft.texture = _ui_fade_bottom
	ft.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	ft.stretch_mode = TextureRect.STRETCH_SCALE
	ft.flip_v = true
	ft.position = Vector2(240, 84)
	ft.size = Vector2(800, 82)
	ft.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(ft)
	var fb := TextureRect.new()
	fb.texture = _ui_fade_bottom
	fb.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	fb.stretch_mode = TextureRect.STRETCH_SCALE
	fb.position = Vector2(240, 518)
	fb.size = Vector2(800, 82)
	fb.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(fb)

	_label("ESC — return to title", 86, 664, 300, 11, Color(0.64, 0.56, 0.46), false, false, -1, HORIZONTAL_ALIGNMENT_LEFT)
	_label("Music · \"Blade\"", 894, 664, 300, 11, Color(0.64, 0.56, 0.46), false, false, -1, HORIZONTAL_ALIGNMENT_RIGHT)
	_button("Return to Title", 530, 652, 220, 36, func(): _credits_close(), true, COL_ACCENT, null, 14)


func _credits_close() -> void:
	Sfx.play_ui("back")
	Sfx.play_music("menu", 0.9)
	open_title()


func _unhandled_input(event: InputEvent) -> void:
	if screen == "credits" and event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		_credits_close()


func _credit_label(parent: Node, text: String, size: int, col: Color, kind: String = "body", line_spacing: int = 6) -> Label:
	var l := Label.new()
	l.text = text
	var f: Font = font_body
	if kind == "title":
		f = font_title
	elif kind == "bold":
		f = font_bold
	elif kind == "sc":
		f = font_sc
	l.add_theme_font_override("font", f)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	l.add_theme_color_override("font_shadow_color", Color(0.02, 0.015, 0.02, 0.78))
	l.add_theme_constant_override("shadow_offset_x", 1)
	l.add_theme_constant_override("shadow_offset_y", 2)
	l.add_theme_constant_override("shadow_outline_size", 2)
	l.add_theme_constant_override("line_spacing", line_spacing)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.custom_minimum_size = Vector2(760, 0)
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(l)
	return l


func _credit_gap(parent: Node, h: float) -> void:
	var sp := Control.new()
	sp.custom_minimum_size = Vector2(0, h)
	sp.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(sp)


func _credit_rule(parent: Node) -> void:
	var dr := TextureRect.new()
	dr.texture = _ui_divider
	dr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	dr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	dr.custom_minimum_size = Vector2(760, 18)
	dr.modulate = Color(1, 1, 1, 0.82)
	dr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(dr)


func _build_intro() -> void:
	_bg("res://assets/sprites/bg_sanctuary.png", 0.62)
	_panel(240, 104, 800, 512, 0.9)
	_logo("THE EMBER WAKES", 280, 122, 720, 34, Color("#ffe1a8"), HORIZONTAL_ALIGNMENT_CENTER)
	_ornament(640, 168, 400, 0.88)
	_label("Elarion is dying.\n\nWhen the Eternal Flame shattered, the dead rose, the land curdled, and the last guardians forgot their oaths. You are the Ashenbound — a soldier pulled back from the dark by a coal that still burns inside your chest, carrying no memories and one stubborn refusal: not to go out.\n\nThe Sanctuary is the last safe hearth. Six survivors keep it. Beyond its waygate lie ten ruined regions, thirteen guardians, and the truth of what the Flame really is. Yet an older story sleeps beneath Elarion: a holy war between God and the Devil, whose last wound became the Flame itself.\n\nEvery death returns you here. The world reshuffles. The flame keeps burning.", 310, 194, 660, 15, COL_TEXT, false, true, 326.0)
	_button("Wake in the Sanctuary", 460, 544, 360, 46, func(): main.on_intro_done(), true, COL_GOLD, null, 18)


# ===========================================================================
# SETTINGS
# ===========================================================================
func _build_settings() -> void:
	_dim(0.88)
	_panel(150, 44, 980, 632)
	_logo("SETTINGS", 190, 54, 500, 29, Color("#ffe1a8"))
	_label("Graphics: %s. Changes apply immediately and are saved." % Cfg.graphics.capitalize(), 520, 80, 560, 13, Color(0.7, 0.66, 0.6), false, false, -1, HORIZONTAL_ALIGNMENT_RIGHT)
	var y: float = 118.0
	var rowh: float = 42.0
	# graphics quality
	_label("Graphics Quality", 190, y + 8, 220, 16, COL_TEXT)
	var gx: float = 420.0
	for q in ["low", "medium", "high"]:
		var qn: String = q.capitalize()
		var is_cur: bool = Cfg.graphics == q
		_button(qn + ("  ✓" if is_cur else ""), gx, y, 150, 34, func(): Cfg.set_graphics(q); _rebuild(), true, COL_GOLD if is_cur else COL_ACCENT, null, 14)
		gx += 160.0
	y += rowh
	_setting_toggle("Fullscreen", 190, y, "fullscreen", Cfg.fullscreen)
	_setting_toggle("V-Sync", 700, y, "vsync", Cfg.vsync)
	y += rowh
	# FPS limit cycle
	_label("FPS Limit", 190, y + 8, 220, 16, COL_TEXT)
	var opts: Array = [30, 60, 90, 120, 144, 0]
	var cur_i: int = opts.find(Cfg.fps_limit)
	if cur_i < 0: cur_i = 1
	var lbl_txt: String = "Unlimited" if Cfg.fps_limit <= 0 else str(Cfg.fps_limit)
	_button("◀", 420, y, 40, 34, func(): _cycle_fps(-1), true, COL_ACCENT, null, 14)
	_label(lbl_txt, 464, y + 8, 140, 16, COL_GOLD, true, false, -1, HORIZONTAL_ALIGNMENT_CENTER)
	_button("▶", 608, y, 40, 34, func(): _cycle_fps(1), true, COL_ACCENT, null, 14)
	y += rowh
	_setting_toggle("Show FPS counter", 190, y, "show_fps", Cfg.show_fps)
	_setting_toggle("Damage numbers", 700, y, "damage_numbers", Cfg.damage_numbers)
	y += rowh
	_setting_toggle("Screen shake", 190, y, "screen_shake", Cfg.screen_shake)
	_setting_toggle("Hit-stop on heavy blows", 700, y, "hitstop", Cfg.hitstop)
	y += rowh
	# aim mode
	_label("Aim mode", 190, y + 8, 220, 16, COL_TEXT)
	_button("Auto-target" + ("  ✓" if Cfg.aim_mode == "auto" else ""), 420, y, 150, 34, func(): Cfg.set_setting("aim_mode", "auto"); _rebuild(), true, COL_GOLD if Cfg.aim_mode == "auto" else COL_ACCENT, null, 14)
	_button("Mouse aim" + ("  ✓" if Cfg.aim_mode == "mouse" else ""), 580, y, 150, 34, func(): Cfg.set_setting("aim_mode", "mouse"); _rebuild(), true, COL_GOLD if Cfg.aim_mode == "mouse" else COL_ACCENT, null, 14)
	y += rowh + 4.0
	# volume sliders
	_label("Volume", 190, y + 4, 220, 16, COL_GOLD, true)
	y += 28.0
	_volume_row("Master", 190, y, "vol_master", Cfg.vol_master)
	_volume_row("Music", 500, y, "vol_music", Cfg.vol_music)
	_volume_row("Effects", 810, y, "vol_sfx", Cfg.vol_sfx)
	y += 46.0
	# controls summary
	_label("CONTROLS", 190, y, 300, 14, Color("#c9a875"), true)
	y += 24.0
	_label("Move: A/D or ←/→   Jump: Space   Roll / Air Dash: Shift or C   Attack: J / LMB   Heavy: K / RMB (hold to charge)\nParry: L   Special: R   Ultimate: T   Heal: Q/F   Interact: E   Swap weapon: X\nInventory: I   Map: M   Quests: Tab   Pause: Esc   Gamepad supported", 190, y, 900, 13, Color(0.78, 0.75, 0.7), false, true, 70.0)
	_button("Back", 560, 624, 360, 40, func(): _settings_back())


func _setting_toggle(label_text: String, x: float, y: float, key: String, value: bool) -> void:
	_label(label_text, x, y + 8, 230, 16, COL_TEXT)
	_button(("ON" if value else "OFF"), x + 230, y, 90, 34, func():
		Cfg.set_setting(key, not value)
		_rebuild()
	, true, COL_GOLD if value else Color("#6b6670"), null, 14)


func _cycle_fps(dir: int) -> void:
	var opts: Array = [30, 60, 90, 120, 144, 0]
	var cur_i: int = opts.find(Cfg.fps_limit)
	if cur_i < 0: cur_i = 1
	cur_i = posmod(cur_i + dir, opts.size())
	Cfg.set_setting("fps_limit", int(opts[cur_i]))
	_rebuild()


func _slider_theme() -> Theme:
	var th := Theme.new()
	var track := StyleBoxFlat.new()
	track.bg_color = Color(0.045, 0.036, 0.04, 0.96)
	track.border_color = Color(0.52, 0.39, 0.24, 0.85)
	track.set_border_width_all(1)
	track.set_corner_radius_all(2)
	track.content_margin_top = 4.0
	track.content_margin_bottom = 4.0
	th.set_stylebox("slider", "HSlider", track)
	var fill := StyleBoxFlat.new()
	fill.bg_color = Color("#9c5f30")
	fill.border_color = Color("#dcae68")
	fill.set_border_width_all(1)
	fill.set_corner_radius_all(2)
	th.set_stylebox("grabber_area", "HSlider", fill)
	th.set_stylebox("grabber_area_highlight", "HSlider", fill)
	var img := Image.create(18, 18, false, Image.FORMAT_RGBA8)
	img.fill(Color(0, 0, 0, 0))
	for yy in range(18):
		for xx in range(18):
			var d: int = abs(xx - 8) + abs(yy - 8)
			if d <= 7:
				var c := Color("#f8d997") if d <= 3 else (Color("#d19c54") if d <= 5 else Color("#4b2f1f"))
				img.set_pixel(xx, yy, c)
	var tex := ImageTexture.create_from_image(img)
	th.set_icon("grabber", "HSlider", tex)
	th.set_icon("grabber_highlight", "HSlider", tex)
	return th


func _volume_row(label_text: String, x: float, y: float, key: String, value: float) -> void:
	_label(label_text, x, y, 120, 15, COL_TEXT)
	var val_lbl := Label.new()
	val_lbl.text = "%d%%" % int(round(value * 100.0))
	val_lbl.position = Vector2(x + 220, y)
	val_lbl.size = Vector2(56, 24)
	val_lbl.add_theme_font_override("font", font_bold)
	val_lbl.add_theme_font_size_override("font_size", 14)
	val_lbl.add_theme_color_override("font_color", COL_GOLD)
	val_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	root.add_child(val_lbl)
	var sl := HSlider.new()
	sl.min_value = 0.0
	sl.max_value = 1.0
	sl.step = 0.05
	sl.value = value
	sl.position = Vector2(x, y + 24)
	sl.size = Vector2(270, 20)
	sl.focus_mode = Control.FOCUS_NONE
	sl.theme = _slider_theme()
	sl.value_changed.connect(func(v: float):
		Cfg.set_setting(key, v)
		val_lbl.text = "%d%%" % int(round(v * 100.0))
	)
	root.add_child(sl)


func _settings_back() -> void:
	Cfg.save_settings()
	if str(data.get("prev", "title")) == "pause":
		open_pause()
	else:
		open_title()


func open_settings(prev: String = "title") -> void:
	set_screen("settings", {"prev": prev})


# ===========================================================================
# REGION SELECT
# ===========================================================================
func _build_region_select() -> void:
	_bg("res://assets/sprites/bg_sanctuary.png", 0.72)
	_logo("THE WAYGATE", 92, 16, 760, 28, Color("#ffe1a8"))
	_label("Choose where the Ashenbound walks next. Each region's guardian seals the one beyond it.", 94, 54, 1050, 12, Color("#d6c4a5"), false)
	var infos: Array = data.get("regions", [])
	var wide: bool = infos.size() > 9
	var cols: int = 4 if wide else 3
	var card_w: float = 296.0 if wide else 392.0
	var card_h: float = 164.0 if wide else 172.0
	var step_x: float = 302.0 if wide else 402.0
	var step_y: float = 172.0 if wide else 176.0
	var start_x: float = 34.0 if wide else 42.0
	var idx: int = 0
	for info in infos:
		var col: int = idx % cols
		var row: int = int(idx / cols)
		var x: float = start_x + col * step_x
		var y: float = 74.0 + row * step_y
		var locked: bool = bool(info.locked)
		var r: Dictionary = DB.region(str(info.id))
		var rcol: Color = Color("#ff8b3a") if str(info.id) == "cinderheart" else Color(r.color.r, r.color.g, r.color.b)
		_panel(x, y, card_w, card_h, 0.94, rcol if not locked else Color(0.32, 0.3, 0.34))
		var inner: float = card_w - 20.0
		var title_w: float = inner - 66.0 if wide else inner - 94.0
		_label(str(info.name), x + 10, y + 6, title_w, 14 if wide else 18, Color("#ffe6b8") if not locked else Color(0.55, 0.52, 0.5), true, true, 24.0 if wide else 30.0)
		var status: String = "Locked" if locked else ("Cleared" if bool(info.get("cleared", false)) else "Open")
		_label(status, x + card_w - 78, y + 10, 68, 9 if wide else 12, COL_GREEN if status == "Cleared" else (COL_GOLD if status == "Open" else COL_RED), true, false, -1, HORIZONTAL_ALIGNMENT_RIGHT)
		_label(str(info.subtitle), x + 10, y + 31 if wide else y + 37, inner, 11 if wide else 12, Color(0.8, 0.65, 0.45) if not locked else Color(0.5, 0.48, 0.48), false, false, 16.0 if wide else -1.0)
		_label(str(info.desc), x + 10, y + 47 if wide else y + 53, inner, 10 if wide else 11, Color(0.85, 0.82, 0.78) if not locked else Color(0.6, 0.58, 0.56), false, true, 34.0 if wide else 40.0)
		_label("Guardian: %s   •   Depth %.0f" % [str(info.boss_name), float(info.depth)], x + 10, y + 86 if wide else y + 96, inner, 10 if wide else 11, Color(0.85, 0.78, 0.66) if not locked else Color(0.55, 0.52, 0.5), false, false, 16.0 if wide else -1.0)
		if locked:
			var lt: String = str(info.lock_text)
			var lt_max: int = 78 if wide else 94
			if lt.length() > lt_max:
				lt = lt.substr(0, lt_max - 3) + "…"
			_label(lt, x + 10, y + 108 if wide else y + 117, card_w - 122.0, 9 if wide else 10, Color(0.85, 0.55, 0.5), false, true, 30.0 if wide else 34.0)
			_button("SEALED", x + card_w - 102, y + 112 if wide else y + 122, 92, 30 if wide else 32, Callable(), false, COL_ACCENT, null, 11 if wide else 12)
		else:
			var rid: String = str(info.id)
			_button("TRAVEL", x + card_w - 102, y + 112 if wide else y + 122, 92, 30 if wide else 32, func(): main.travel_to_region(rid), true, COL_GOLD, null, 11 if wide else 13)
		idx += 1
	_button("Return to the Sanctuary", 96, 644, 270, 38, func(): _close_modal("region_select"))
	_label("Souls %d   ◆   Essences %d   ◆   Lore %d / %d" % [Profile.souls, Profile.essences, Profile.lore_found.size(), DB.LORE_ORDER.size()], 810, 652, 370, 13, Color("#eccb8e"), true, false, -1, HORIZONTAL_ALIGNMENT_RIGHT)

# ===========================================================================
# NPC DIALOG
# ===========================================================================
func _npc_info(id: String) -> Dictionary:
	var role: String = id
	if id == "orla": return {"name": "Orla, the Blacksmith", "role": "blacksmith", "icon": 0, "col": Color("#c96a4a")}
	if id == "archivist": return {"name": "The Archivist", "role": "archivist", "icon": 24, "col": Color("#5a7fc9")}
	if id == "vesper": return {"name": "Vesper, the Merchant", "role": "merchant", "icon": 27, "col": Color("#c99a3a")}
	if id == "morgrave": return {"name": "Morgrave, the Bonekeeper", "role": "bonekeeper", "icon": 15, "col": Color("#7d9a78")}
	if id == "carrow": return {"name": "Ser Carrow, the Lost Knight", "role": "knight", "icon": 8, "col": Color("#7a8fc4")}
	return {"name": "The Flame Child", "role": "flame_child", "icon": 18, "col": Color("#e07a3a")}


func _npc_line(id: String) -> String:
	match id:
		"orla":
			if Profile.boss_was_defeated("eternal_warden"):
				return "\"You actually came back from the Citadel. Most of my customers don't.\" Orla wipes soot on her apron. \"Bring me a blade and enough souls, and I'll make it worthy of the stories they'll tell about you.\""
			return "\"Metal keeps its promises better than people,\" Orla says without looking up from the anvil. \"Bring me souls, and I'll teach your weapons new tricks. I can raise a weapon's rarity in the field too — but here, I can also wake its mastery and change its skin.\""
		"archivist":
			if Profile.all_major_lore():
				return "\"You found all %d pages.\" The Archivist's quill stops. \"The war between God and the Devil, the Flame that locks the pit, the Dying God behind the throne — you already know what the Warden knows. The Mirror Gate in the Cinderheart will show you the rest, if you can bear to look.\"" % DB.major_lore_total()
			return "\"Every fragment of the truth is kept here,\" the Archivist says, adjusting a stack of scrolls. \"Bring me what you discover in the ruins and I will keep it safe. I also keep records of the creatures you face — one page at a time.\""
		"vesper":
			return "\"A market is the only kingdom that never falls,\" Vesper grins, spreading her wares on a worn pack. \"Souls are heavy. Let me take them off your hands.\""
		"morgrave":
			return "\"Every soul that passes through the Sanctuary is counted,\" Morgrave rasps from beneath her veil. \"Spend yours well. I can teach your body to hold more of the flame — for a price.\""
		"carrow":
			if Profile.quest_knight == 0:
				return "\"I guarded a banner once. Not a king — the cloth itself.\" Ser Carrow's hollow helm turns toward you. \"It was lost in the Fallen Kingdom when the walls came down. If you find it... bring it back. I would like to keep one promise.\""
			if Profile.quest_knight == 1:
				return "\"The banner is still out there, in the Fallen Kingdom. Crimson, with a silver sun. I can feel it pulling.\" He pauses. \"I would go myself, but the dead here keep trying to walk out. Someone must hold the hearth.\""
			if Profile.quest_knight == 2:
				return "\"You found it!\" Carrow's voice cracks. \"Then let me keep my oath properly — as a shield beside you. The Sanctuary will manage. I have asked it to.\""
			return "\"A knight without a lord is just a man with heavy luggage,\" Carrow says, and you can hear the smile in it. \"Say the word and I will walk with you again.\""
		"flame_child":
			if Profile.all_major_lore() and Profile.boss_was_defeated("shattered_soul"):
				return "The Flame Child looks at you and, for the first time, does not flicker. \"You've seen it all. The holy war, the cycle, the Dying God, the thing behind the mirror. Now only the choice is left.\""
			if Profile.all_major_lore():
				return "\"You carry all %d pages now. The holy war, the lock, the dying light of Heaven — the Mirror Gate will know you.\" The Flame Child's embers drift toward the waygate. \"Beyond it waits the Shattered Soul — what the flame sees when it looks at you.\"" % DB.major_lore_total()
			return "\"You keep coming back,\" the Flame Child says softly. The little fire above her head leans toward you like a curious animal. \"That's good. The kingdom isn't done with you yet.\""
	return ""


func open_npc(id: String, in_field: bool = false, tab: String = "", msg: String = "") -> void:
	var default_tab := "forge"
	if id == "archivist": default_tab = "lore"
	if id == "carrow" or id == "flame_child": default_tab = "talk"
	set_screen("npc", {"id": id, "in_field": in_field, "tab": tab if tab != "" else default_tab, "msg": msg})


func _build_npc() -> void:
	var id: String = str(data.get("id", "orla"))
	var in_field: bool = bool(data.get("in_field", false))
	var info: Dictionary = _npc_info(id)
	_dim(0.72)
	# left dialogue card with framed character portrait
	_panel(44, 60, 350, 600, 0.95)
	if _ui_alcove != null:
		var alc := TextureRect.new()
		alc.texture = _ui_alcove
		alc.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		alc.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		alc.position = Vector2(45, 64)
		alc.size = Vector2(128, 144)
		alc.mouse_filter = Control.MOUSE_FILTER_IGNORE
		root.add_child(alc)
	else:
		_panel(50, 68, 118, 132, 0.9, Color(info.col.r, info.col.g, info.col.b, 0.9))
	var ptex: Texture2D = _npc_tex.get(id, null)
	if ptex != null:
		var spr := TextureRect.new()
		spr.texture = ptex
		spr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		spr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		if id == "flame_child":
			# smaller figure: scale up so the cloak and ember core fill the alcove
			spr.position = Vector2(39, 42)
			spr.size = Vector2(140, 160)
		else:
			spr.position = Vector2(55, 71)
			spr.size = Vector2(108, 126)
		spr.mouse_filter = Control.MOUSE_FILTER_IGNORE
		root.add_child(spr)
	else:
		_icon_rect(int(info.icon), 78, 92, 64.0, Color(1, 1, 1, 1))
	var nsz: int = 18 if str(info.name).length() <= 20 else 16
	var short_name: bool = str(info.name).length() <= 15
	_label(str(info.name), 184, 98 if short_name else 88, 200, nsz, Color("#ffe6b8"), true, true, 52.0)
	_label("In the field" if in_field else "Sanctuary", 186, 146, 190, 12, Color(info.col))
	_label(_npc_line(id), 68, 212, 302, 15, Color(0.88, 0.84, 0.78), false, true, 224.0)
	var msg_txt: String = str(data.get("msg", ""))
	if msg_txt != "":
		_label(msg_txt, 68, 444, 302, 14, COL_GOLD, false, true, 96.0)
	_button("Leave", 68, 590, 302, 42, func(): _close_modal("npc"))
	# right content
	_panel(412, 60, 824, 600, 0.95)
	var res_lbl := _label("SOULS  %d   ◆   ESSENCES  %d" % [Profile.souls, Profile.essences], 438, 76, 360, 11, Color("#e8c88c"), false)
	res_lbl.add_theme_font_override("font", font_sc)
	if id == "carrow" or id == "flame_child":
		_build_knight_or_flame(id, in_field)
		return
	# tabs
	var tabs: Array = []
	if id == "orla": tabs = [["forge", "Forge & Mastery"], ["temper", "Temper Rarity"], ["skins", "Skins"]]
	elif id == "archivist": tabs = [["lore", "Lore"], ["bestiary", "Bestiary"], ["bosses", "Guardians"]]
	elif id == "vesper": tabs = [["shop", "Wares"]]
	elif id == "morgrave": tabs = [["upgrades", "Permanent Upgrades"]]
	var tx: float = 438.0
	for t in tabs:
		var tid: String = str(t[0])
		var active: bool = str(data.get("tab", "")) == tid
		_button(str(t[1]), tx, 102, 176, 34, func(): open_npc(id, in_field, tid, str(data.get("msg", ""))), true, COL_GOLD if active else COL_ACCENT, null, 14)
		tx += 184.0
	var tab: String = str(data.get("tab", ""))
	if id == "orla":
		if tab == "forge": _npc_orla_forge()
		elif tab == "temper": _npc_orla_temper()
		else: _npc_orla_skins()
	elif id == "archivist":
		if tab == "lore": _npc_archivist_lore()
		elif tab == "bestiary": _npc_archivist_bestiary()
		else: _npc_archivist_bosses()
	elif id == "vesper":
		_npc_vesper()
	elif id == "morgrave":
		_npc_morgrave()


func _npc_orla_forge() -> void:
	var tip := _label("Train weapon mastery (permanent stat bonuses), switch a weapon's preferred skin, or forge a locked blueprint with souls.  Tempered weapons in hand can be raised in the Temper Rarity tab.", 438, 144, 772, 12, Color(0.72, 0.68, 0.63), false, true, 32.0)
	var vb: VBoxContainer = _scroll(430, 182, 790, 458)
	var unlocked_skins: Array = Profile.unlocked_skins
	for base in DB.WEAPON_ORDER:
		var w: Dictionary = DB.weapon(base)
		var unlocked: bool = base in Profile.unlocked_weapons
		var card: PanelContainer = _card(vb, Color(0.11, 0.095, 0.155, 0.9) if unlocked else Color(0.08, 0.075, 0.095, 0.85))
		var hb: HBoxContainer = _hbox(card, 8)
		_weapon_icon(base, 0, 0, 38.0, Color(1, 1, 1, 1) if unlocked else Color(0.45, 0.45, 0.5, 0.6), hb)
		var vbinfo := VBoxContainer.new()
		vbinfo.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		vbinfo.add_theme_constant_override("separation", 0)
		hb.add_child(vbinfo)
		var rk: int = int(Profile.weapon_mastery.get(base, 0))
		var nm: String = str(w.name) + ("   [%s]" % str(w.tag) if unlocked else "   — locked blueprint")
		_row_label(vbinfo, nm, 15, Color("#ffe6c0") if unlocked else Color(0.6, 0.58, 0.56), true, false)
		if unlocked:
			var skin_id: String = str(Profile.weapon_skins.get(base, "rusted"))
			_row_label(vbinfo, "Mastery %d/5   •   Skin: %s" % [rk, str(DB.skin_by_id(skin_id).name)], 12, Color(0.76, 0.73, 0.68), false, false)
		else:
			var cost: int = int(w.get("cost", 150))
			_row_label(vbinfo, "Forge blueprint: %d souls   •   %s" % [cost, str(w.mechanic)], 12, Color(0.7, 0.66, 0.6), false, false)
		if unlocked:
			var mc: int = Profile.mastery_cost(base)
			var bl: String = "Mastery (cost)" if mc >= 0 else "Mastered"
			var b1: Button = _button("Train  %d" % mc if mc >= 0 else bl, 0, 0, 120, 30, func(): _orla_do_mastery(base), mc >= 0 and Profile.souls >= mc, COL_GOLD, hb, 12)
			b1.size_flags_vertical = Control.SIZE_SHRINK_CENTER
			var next_skin: String = _next_unlocked_skin(base)
			var b2: Button = _button("Skin: " + str(DB.skin_by_id(next_skin).name), 0, 0, 150, 30, func(): _orla_cycle_skin(base), unlocked_skins.size() > 1, COL_ACCENT, hb, 12)
			b2.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		else:
			var cost2: int = int(w.get("cost", 150))
			var b3: Button = _button("Forge  %d" % cost2, 0, 0, 120, 30, func(): _orla_forge(base), Profile.souls >= cost2, COL_GOLD, hb, 12)
			b3.size_flags_vertical = Control.SIZE_SHRINK_CENTER


func _orla_do_mastery(base: String) -> void:
	if Profile.buy_mastery(base):
		open_npc("orla", false, "forge", "Mastery deepened: %s is now rank %d." % [str(DB.weapon(base).name), int(Profile.weapon_mastery.get(base, 0))])
		main.on_profile_changed_ui()
	else:
		open_npc("orla", false, "forge", "Not enough souls.")


func _orla_forge(base: String) -> void:
	if Profile.forge_blueprint(base):
		open_npc("orla", false, "forge", "Blueprint forged: %s is now yours to find and wield." % str(DB.weapon(base).name))
		Sfx.play("reward", -4.0)
		main.on_profile_changed_ui()
	else:
		open_npc("orla", false, "forge", "Not enough souls for that blueprint.")


func _next_unlocked_skin(base: String) -> String:
	var cur: String = str(Profile.weapon_skins.get(base, "rusted"))
	var unlocked: Array = Profile.unlocked_skins
	var ci: int = unlocked.find(cur)
	if ci < 0: ci = 0
	return str(unlocked[(ci + 1) % unlocked.size()])


func _orla_cycle_skin(base: String) -> void:
	var nxt: String = _next_unlocked_skin(base)
	if Profile.apply_preferred_skin(base, nxt):
		open_npc("orla", false, "forge", "%s now wears the %s skin." % [str(DB.weapon(base).name), str(DB.skin_by_id(nxt).name)])
		main.on_weapon_changed()


func _npc_orla_temper() -> void:
	_label("Raise the rarity of a weapon in your hands. Higher rarity multiplies damage and adds random modifiers. Costs souls; the tempered weapon stays with you through the next regions until you fall.", 438, 144, 772, 12, Color(0.72, 0.68, 0.63), false, true, 34.0)
	var vb: VBoxContainer = _scroll(430, 186, 790, 454)
	var weapons: Array = Profile.run.get("weapons", [])
	if weapons.is_empty():
		_row_label(vb, "You carry no weapons. Step through the waygate and pick up a blade first.", 15, COL_DIM)
		return
	for i in range(weapons.size()):
		var inst: Dictionary = weapons[i]
		var w: Dictionary = DB.weapon(str(inst.base))
		var r: Dictionary = DB.rarity_by_index(int(inst.rarity))
		var card: PanelContainer = _card(vb, Color(0.11, 0.095, 0.155, 0.9))
		var hb: HBoxContainer = _hbox(card, 10)
		_weapon_icon(str(inst.base), 0, 0, 42.0, Color(1, 1, 1, 1), hb)
		var vbi := VBoxContainer.new()
		vbi.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		vbi.add_theme_constant_override("separation", 0)
		hb.add_child(vbi)
		_row_label(vbi, "%s  —  %s%s" % [DB.item_display_name(inst), str(r.name), "  (active)" if i == int(Profile.run.get("active", 0)) else ""], 16, r.color, true, false)
		var cost: int = Profile.build_weapon_cost(inst)
		var nxt_txt: String = "Max rarity reached" if cost < 0 else "Next: %s  (x%.2f damage, +%d mods)" % [str(DB.rarity_by_index(int(inst.rarity) + 1).name), float(DB.rarity_by_index(int(inst.rarity) + 1).mult), int(DB.rarity_by_index(int(inst.rarity) + 1).mods)]
		_row_label(vbi, nxt_txt, 12, Color(0.76, 0.73, 0.68), false, false)
		if cost >= 0:
			var b: Button = _button("Temper  %d" % cost, 0, 0, 130, 32, func(): _orla_temper(i), Profile.souls >= cost, COL_GOLD, hb, 13)
			b.size_flags_vertical = Control.SIZE_SHRINK_CENTER


func _orla_temper(slot: int) -> void:
	if Profile.upgrade_run_weapon_rarity(slot):
		var inst: Dictionary = Profile.run.weapons[slot]
		open_npc("orla", false, "temper", "%s is now %s." % [str(DB.weapon(str(inst.base)).name), str(DB.rarity_by_index(int(inst.rarity)).name)])
		Sfx.play("forge", -3.0)
		main.on_weapon_changed()
	else:
		open_npc("orla", false, "temper", "Not enough souls.")


func _npc_orla_skins() -> void:
	_label("Skins change a weapon's appearance and energy colour. UI keeps the weapon's stats fair — skins are cosmetic. Unlock them from bosses, merchants, quests and the endings.", 438, 144, 772, 12, Color(0.72, 0.68, 0.63), false, true, 34.0)
	var vb: VBoxContainer = _scroll(430, 186, 790, 454)
	for s in DB.SKINS:
		var unlocked: bool = s.id in Profile.unlocked_skins
		var card: PanelContainer = _card(vb, Color(0.11, 0.095, 0.155, 0.9) if unlocked else Color(0.08, 0.075, 0.095, 0.85))
		var hb: HBoxContainer = _hbox(card, 10)
		var swatch := ColorRect.new()
		swatch.color = s.tint if unlocked else Color(0.3, 0.3, 0.34)
		swatch.custom_minimum_size = Vector2(26, 26)
		hb.add_child(swatch)
		var vbi := VBoxContainer.new()
		vbi.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		vbi.add_theme_constant_override("separation", 0)
		hb.add_child(vbi)
		_row_label(vbi, str(s.name) + ("   — unlocked" if unlocked else "   — locked"), 15, Color(s.fx) if unlocked else Color(0.6, 0.58, 0.56), true, false)
		_row_label(vbi, str(s.desc), 12, Color(0.76, 0.73, 0.68), false, false)


func _npc_archivist_lore() -> void:
	_label("Lore you have found: %d / %d   •   Major truth fragments: %d / %d (needed for the Mirror Gate)" % [Profile.lore_found.size(), DB.LORE_ORDER.size(), Profile.major_lore_count(), DB.major_lore_total()], 438, 144, 772, 13, Color(0.8, 0.76, 0.68), false, true, 22.0)
	var vb: VBoxContainer = _scroll(430, 176, 790, 464)
	for lid in DB.LORE_ORDER:
		var lo: Dictionary = DB.LORE[lid]
		var known: bool = lid in Profile.lore_found
		var card: PanelContainer = _card(vb, Color(0.11, 0.095, 0.155, 0.9) if known else Color(0.08, 0.075, 0.095, 0.8))
		var hb: HBoxContainer = _hbox(card, 10)
		var vbi := VBoxContainer.new()
		vbi.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		vbi.add_theme_constant_override("separation", 0)
		hb.add_child(vbi)
		var kind_txt: String = "MAJOR TRUTH" if str(lo.kind) == "major" else "Fragment"
		_row_label(vbi, ("%s   [%s]" % [str(lo.title), kind_txt]) if known else "???  [%s]" % kind_txt, 15, Color("#ffe6c0") if known else Color(0.58, 0.56, 0.54), true, false)
		_row_label(vbi, ("Found in: " + str(DB.region(str(lo.region)).name)) if known and str(lo.region) != "" else ("" if known else "Still hidden in Elarion."), 12, Color(0.72, 0.68, 0.63), false, false)
		if known:
			var b: Button = _button("Read", 0, 0, 76, 30, func(): open_lore(str(lid), false, {"npc_id": "archivist", "npc_tab": "lore"}), true, COL_ACCENT, hb, 12)
			b.size_flags_vertical = Control.SIZE_SHRINK_CENTER


func _npc_archivist_bestiary() -> void:
	_label("Records unlocked for regions you have opened: %d. Defeat each region's guardian to open the next chapter of the bestiary." % Profile.unlocked_regions.size(), 438, 144, 772, 12, Color(0.72, 0.68, 0.63), false, true, 32.0)
	var vb: VBoxContainer = _scroll(430, 182, 790, 458)
	for eid in DB.ENEMY_ORDER:
		var e: Dictionary = DB.enemy(eid)
		var known: bool = false
		for rg in e.regions:
			if rg in Profile.unlocked_regions:
				known = true
		var card: PanelContainer = _card(vb, Color(0.11, 0.095, 0.155, 0.9) if known else Color(0.08, 0.075, 0.095, 0.8))
		var vbi := VBoxContainer.new()
		vbi.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		vbi.add_theme_constant_override("separation", 0)
		card.add_child(vbi)
		_row_label(vbi, ("%s   —   %s" % [str(e.name), str(e.role).capitalize()]) if known else "Unrecorded creature", 15, Color("#ffe6c0") if known else Color(0.58, 0.56, 0.54), true, false)
		if known:
			_row_label(vbi, "Health %d   Damage %d   Souls %d   |   %s" % [int(e.hp), int(e.dmg), int(e.souls), str(e.desc)], 12, Color(0.78, 0.75, 0.7), false, true)
			_row_label(vbi, "Weakness: " + str(e.weakness), 12, Color("#9fd8ff"), false, true)


func _npc_archivist_bosses() -> void:
	var rumor_txt: String = "Rumor active: hidden chambers and secret chests are marked on your map during the next journey." if Profile.archivist_rumor else "Purchase a rumor for 40 souls: secret chambers and hidden caches will be marked on your map for the next journey."
	_label("Guardians defeated: %d / %d" % [Profile.bosses_defeated.size(), DB.BOSSES.size()], 438, 144, 300, 13, Color(0.8, 0.76, 0.68), true)
	_button("Buy rumor  (40 souls)", 1000, 138, 200, 32, func(): _archivist_rumor(), not Profile.archivist_rumor and Profile.souls >= 40, COL_ACCENT, null, 13)
	var vb: VBoxContainer = _scroll(430, 180, 790, 406)
	for bid in DB.BOSS_ORDER:
		var bd: Dictionary = DB.boss(bid)
		var known: bool = Profile.boss_was_defeated(bid) or bid in Profile.boss_seen
		var card: PanelContainer = _card(vb, Color(0.11, 0.095, 0.155, 0.9) if known else Color(0.08, 0.075, 0.095, 0.8))
		var vbi := VBoxContainer.new()
		vbi.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		vbi.add_theme_constant_override("separation", 0)
		card.add_child(vbi)
		if known:
			_row_label(vbi, "%s  —  %s%s" % [str(bd.name), str(bd.title), "  (defeated)" if Profile.boss_was_defeated(bid) else ""], 15, Color("#ffe6c0"), true, false)
			_row_label(vbi, "Health %d   |   %s" % [int(bd.hp), str(bd.intro)], 12, Color(0.8, 0.77, 0.72), false, true)
			_row_label(vbi, "Tactics: " + str(bd.weakness), 12, Color("#9fd8ff"), false, true)
		else:
			_row_label(vbi, "No record — face this guardian to fill the page.", 14, Color(0.58, 0.56, 0.54), true, false)
	_label(rumor_txt, 438, 600, 772, 12, COL_GOLD if Profile.archivist_rumor else Color(0.72, 0.68, 0.63), false, true, 32.0)


func _archivist_rumor() -> void:
	if Profile.archivist_rumor:
		return
	if Profile.spend_souls(40):
		Profile.archivist_rumor = true
		Profile.save_profile()
		Sfx.play("reward", -5.0)
		open_npc("archivist", false, "bosses", "Rumor bought. Secret chambers and hidden caches will be marked on your map.")
		main.on_profile_changed_ui()
	else:
		open_npc("archivist", false, "bosses", "Not enough souls.")


func _npc_merchant() -> void:
	if Profile.shop_stock.is_empty():
		Profile.refresh_shop()


func _npc_vesper() -> void:
	_npc_merchant()
	_label("Souls: %d   •   Refresh stock: 35 souls" % Profile.souls, 438, 150, 400, 15, COL_GOLD, true)
	_button("Refresh stock (35)", 970, 142, 160, 30, func(): _refresh_shop(), Profile.souls >= 35, COL_ACCENT, null, 12)
	_button("Buy", 0, 0, 0, 0, Callable(), false)
	root.get_child(root.get_child_count() - 1).queue_free()
	var msg: String = str(data.get("msg", ""))
	if msg != "":
		_label(msg, 438, 176, 772, 13, COL_GOLD, false)
	_build_shop_list(430, 200, 790, 434)


func _refresh_shop() -> void:
	if not Profile.spend_souls(35):
		return
	Profile.refresh_shop()
	Sfx.play("buy", -5.0)
	open_npc("vesper", false, "shop", "Vesper lays out fresh wares.")


func _build_shop_list(x: float, y: float, w: float, h: float) -> void:
	var vb: VBoxContainer = _scroll(x, y, w, h)
	for i in range(Profile.shop_stock.size()):
		var offer: Dictionary = Profile.shop_stock[i]
		var col: Color = DB.rarity_by_index(int(offer.get("rarity", 0))).color
		var card: PanelContainer = _card(vb, Color(0.11, 0.095, 0.155, 0.9) if not bool(offer.sold) else Color(0.07, 0.065, 0.085, 0.8))
		var hb: HBoxContainer = _hbox(card, 10)
		var vbi := VBoxContainer.new()
		vbi.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		vbi.add_theme_constant_override("separation", 0)
		hb.add_child(vbi)
		_row_label(vbi, str(offer.name), 15, col if not bool(offer.sold) else Color(0.5, 0.48, 0.47), true, false)
		_row_label(vbi, str(offer.desc), 12, Color(0.78, 0.75, 0.7) if not bool(offer.sold) else Color(0.48, 0.46, 0.45), false, true)
		if bool(offer.sold):
			_label("SOLD", 0, 0, 70, 13, Color(0.55, 0.52, 0.5), true, false, 32.0, HORIZONTAL_ALIGNMENT_CENTER, hb)
		else:
			var cost: int = int(offer.cost)
			var b: Button = _button("Buy  %d" % cost, 0, 0, 96, 32, func(): _buy_offer(i), Profile.souls >= cost, COL_GOLD, hb, 13)
			b.size_flags_vertical = Control.SIZE_SHRINK_CENTER


func _buy_offer(i: int) -> void:
	var res: Dictionary = Profile.buy_shop_offer(i)
	if bool(res.get("ok", false)):
		Sfx.play("buy", -3.0)
		main.on_shop_purchased(res)
		if screen == "merchant":
			data["msg"] = str(res.get("msg", ""))
			_rebuild()
		else:
			open_npc("vesper", false, "shop", str(res.get("msg", "")))
	else:
		Sfx.play_ui("denied")
		if screen == "merchant":
			data["msg"] = str(res.get("msg", ""))
			_rebuild()
		else:
			open_npc("vesper", false, "shop", str(res.get("msg", "")))


func _npc_morgrave() -> void:
	_label("Souls: %d. Spend them on permanent gifts that persist through every death." % Profile.souls, 438, 146, 772, 13, Color(0.8, 0.76, 0.68), false, true, 24.0)
	var vb: VBoxContainer = _scroll(430, 184, 790, 456)
	for u in DB.UPGRADES:
		var uid: String = str(u.id)
		var rank: int = int(Profile.upgrades.get(uid, 0))
		var mx: int = int(u.max)
		var cost: int = Profile.upgrade_cost(uid)
		var req_ok: bool = Profile.upgrade_requirement_met(uid)
		var card: PanelContainer = _card(vb, Color(0.11, 0.095, 0.155, 0.9))
		var hb: HBoxContainer = _hbox(card, 10)
		_icon_rect(int(u.get("icon", 5)), 0, 0, 30.0, Color(1, 1, 1, 1), hb)
		var vbi := VBoxContainer.new()
		vbi.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		vbi.add_theme_constant_override("separation", 0)
		hb.add_child(vbi)
		var pips: String = ""
		for j in range(mx):
			pips += "◆" if j < rank else "◇"
		_row_label(vbi, "%s   %s" % [str(u.name), pips], 15, Color("#ffe6c0"), true, false)
		_row_label(vbi, str(u.desc), 12, Color(0.78, 0.75, 0.7), false, true)
		if not req_ok:
			var req_id: String = str(u.get("requires", ""))
			_row_label(vbi, "Requires defeating %s." % str(DB.boss(req_id).name), 12, Color("#ff9a8a"), false, false)
		if rank >= mx:
			_label("MAX", 0, 0, 90, 13, COL_GREEN, true, false, 32.0, HORIZONTAL_ALIGNMENT_CENTER, hb)
		else:
			var b: Button = _button("Learn  %d" % cost, 0, 0, 110, 32, func(): _buy_upgrade(uid), req_ok and Profile.souls >= cost, COL_GOLD, hb, 13)
			b.size_flags_vertical = Control.SIZE_SHRINK_CENTER


func _buy_upgrade(uid: String) -> void:
	if Profile.buy_upgrade(uid):
		Sfx.play("reward", -4.0)
		open_npc("morgrave", false, "upgrades", "%s improved!" % str(DB.UPGRADE_BY_ID[uid].name))
		main.on_upgrade_bought(uid)
	else:
		open_npc("morgrave", false, "upgrades", "Not enough souls, or you have not earned that gift yet.")


func _build_knight_or_flame(id: String, in_field: bool) -> void:
	var vb: VBoxContainer = _scroll(438, 110, 774, 530)
	if id == "carrow":
		var q: int = Profile.quest_knight
		_card_title(vb, "SER CARROW'S BANNER")
		_row_label(vb, "Status: " + ["Not yet begun", "Searching — the banner lies somewhere in the Fallen Kingdom", "Banner recovered — return to Ser Carrow", "Oath fulfilled — Carrow walks beside you"][clampi(q, 0, 3)], 16, Color("#ffe6c0"), true, false)
		_sep(vb)
		_row_label(vb, "Carrow once swore to guard a banner rather than a king. When the Fallen Kingdom fell, the banner was lost. Find it in the ruins and he will name you his charge — and his friend.", 14, Color(0.82, 0.78, 0.72))
		_sep(vb)
		var msg: String = str(data.get("msg", ""))
		if msg != "":
			_row_label(vb, msg, 14, COL_GOLD, false)
		if q == 0:
			_button("I will find your banner.", 0, 0, 280, 38, func(): _knight_action("start"), true, COL_GOLD, vb, 14)
			_row_label(vb, "Quest reward: 80 souls, the Banner's Oath lore, the Bone Warrior armor set, and Ser Carrow as a companion.", 13, Color(0.75, 0.72, 0.66))
		elif q == 1:
			_row_label(vb, "Look for the crimson banner somewhere in the middle of each region. Carrow may also appear in the field to help.", 13, Color(0.75, 0.72, 0.66))
		elif q == 2:
			_button("Here is your banner, Ser Carrow.", 0, 0, 320, 40, func(): _knight_action("complete"), true, COL_GOLD, vb, 15)
		if q >= 3:
			var has_comp: bool = bool(Profile.run.get("companion", false))
			_row_label(vb, "Companion: " + ("Ser Carrow fights beside you" if has_comp else "Carrow waits in the Sanctuary"), 14, Color("#bfe9ff"), true, false)
			_button("Ask Carrow to stay behind" if has_comp else "Ask Carrow to fight beside you", 0, 0, 340, 38, func(): _knight_action("toggle_companion"), true, COL_ACCENT, vb, 14)
			_row_label(vb, "In the field, Carrow can join your current run immediately once his oath is fulfilled.", 13, Color(0.75, 0.72, 0.66))
		if in_field and Profile.quest_knight >= 1:
			_sep(vb)
			_row_label(vb, "Carrow has tracked the banner's scent to this region. He raises his blade in greeting.", 14, Color(0.82, 0.78, 0.72))
	else:
		var cleared: int = Profile.main_bosses_cleared.size()
		_card_title(vb, "THE FLAME CHILD")
		_row_label(vb, "Guardians remembered: %d / %d     Major truth fragments: %d / %d" % [cleared, DB.REGIONS.size(), Profile.major_lore_count(), DB.major_lore_total()], 15, Color("#ffe6c0"), true, false)
		_sep(vb)
		var line: String = _npc_line("flame_child")
		_row_label(vb, line, 15, Color(0.86, 0.82, 0.76))
		_sep(vb)
		var msg: String = str(data.get("msg", ""))
		if msg != "":
			_row_label(vb, msg, 14, COL_GOLD, false)
		_button("Listen to the flame", 0, 0, 220, 38, func(): _flame_action("listen"), true, COL_GOLD, vb, 14)
		_button("Ask about the Eternal Flame", 0, 0, 280, 38, func(): _flame_action("ask"), true, COL_ACCENT, vb, 14)
		_button("Ask about the endings", 0, 0, 240, 38, func(): _flame_action("endings"), true, COL_ACCENT, vb, 14)
		_sep(vb)
		_row_label(vb, "Listen each time you slay a new guardian to earn souls and memories. When all %d major lore fragments are found and the Mirror Gate has been faced, the fourth ending opens to you." % DB.major_lore_total(), 13, Color(0.75, 0.72, 0.66))


func _card_title(vb: VBoxContainer, text: String) -> void:
	_row_label(vb, text, 18, Color("#ffe6c0"), true, false)


func _knight_action(act: String) -> void:
	var msg: String = ""
	match act:
		"start":
			Profile.start_knight_quest()
			Sfx.play("quest", -4.0)
			msg = "Ser Carrow bows. \"Thank you. Look for the crimson banner in the Fallen Kingdom.\""
		"complete":
			if Profile.complete_knight_quest():
				Sfx.play("quest", -2.0)
				Profile.run["companion"] = true
				msg = "Carrow takes the banner and wraps it around his arm. \"Then I will carry it beside you.\" Companion unlocked, Bone Warrior armor set gained, 80 souls awarded."
				open_lore("minor_knight", true, {"npc_id": "carrow"})
				main.on_companion_changed()
				return
		"toggle_companion":
			Profile.run["companion"] = not bool(Profile.run.get("companion", false))
			Profile.save_profile()
			msg = "Carrow will fight beside you." if bool(Profile.run.get("companion", false)) else "Carrow will hold the Sanctuary."
			main.on_companion_changed()
	open_npc("carrow", bool(data.get("in_field", false)), "talk", msg)
	main.on_profile_changed_ui()


func _flame_action(act: String) -> void:
	var msg: String = ""
	if act == "listen":
		var res: Dictionary = Profile.flame_child_talk()
		if int(res.get("souls", 0)) > 0:
			msg = "The Flame Child whispers of who you were. +%d souls." % int(res.souls)
		else:
			msg = "\"The fire knows you,\" she says. \"It just isn't ready to tell you why.\""
		if str(res.get("lore", "")) != "":
			msg += " A memory surfaces: The Ashenbound."
		Sfx.play("lore", -5.0)
	elif act == "ask":
		msg = "\"The Flame was lit to keep death out of Elarion. It did. It kept everything else out, too.\" She looks toward the waygate. \"The Warden at the Citadel knows the rest. He's very old, and very tired, and he will try to kill you.\""
	elif act == "endings":
		if Profile.all_major_lore() and Profile.boss_was_defeated("shattered_soul"):
			msg = "Four doors stand before you: rekindle the Flame, end it, take its throne as guardian... or, with all %d pages in hand and the Shattered Soul behind you, open the Flame like a hand. The last door is the only one that was never locked." % DB.major_lore_total()
		elif Profile.all_major_lore():
			msg = "Three fates are clear to you: rekindle, destroy, or become the guardian. A fourth waits behind the Mirror Gate in the Cinderheart — but only for one who carries all %d pages of the truth. Face the Shattered Soul there." % DB.major_lore_total()
		else:
			msg = "Three fates wait at the Eternal Flame: restore it, unmake it, or take its throne. The old stories hint at a fourth — but the mirror in the Cinderheart keeps its secrets from those who have not gathered the %d pages of truth." % DB.major_lore_total()
		msg = "\"Restore the Flame, unmake it, or hold its door yourself. Those are the honest choices. And then there is the door the Flame would rather you never open.\"\n\n" + msg
	Sfx.play("ui_click", -8.0)
	open_npc("flame_child", bool(data.get("in_field", false)), "talk", msg)
	main.on_profile_changed_ui()


# ===========================================================================
# MERCHANT MODAL
# ===========================================================================
func _build_merchant() -> void:
	_dim(0.68)
	_panel(230, 90, 820, 560, 0.96)
	_label("VESPER'S WARES", 262, 112, 400, 24, Color("#ffe6b8"), true)
	_label("Souls: %d" % Profile.souls, 262, 150, 300, 16, COL_GOLD, true)
	_button("Refresh stock (35)", 880, 112, 150, 32, func(): _refresh_shop_modal(), Profile.souls >= 35, COL_ACCENT, null, 12)
	var msg: String = str(data.get("msg", ""))
	if msg != "":
		_label(msg, 262, 178, 760, 13, COL_GOLD, false)
	_build_shop_list(250, 184 if msg == "" else 200, 790, 396 if msg == "" else 384)
	_button("Leave", 640, 602, 200, 34, func(): _close_modal("merchant"))


func _refresh_shop_modal() -> void:
	if not Profile.spend_souls(35):
		return
	Profile.refresh_shop()
	Sfx.play("buy", -5.0)
	if screen == "merchant":
		data["msg"] = "Vesper lays out fresh wares."
		_rebuild()
	else:
		open_npc("vesper", false, "shop", "Vesper lays out fresh wares.")


# ===========================================================================
# INVENTORY
# ===========================================================================
func _build_inventory() -> void:
	_dim(0.84)
	_logo("INVENTORY & CHARACTER", 92, 18, 700, 25, Color("#ffe1a8"))
	_label("Souls %d   •   Essences %d" % [Profile.souls, Profile.essences], 800, 34, 420, 15, COL_GOLD, true, false, -1, HORIZONTAL_ALIGNMENT_RIGHT)
	# left column: character
	_panel(40, 76, 400, 606, 0.95)
	_label("THE ASHENBOUND", 62, 90, 300, 18, Color("#ffe6c0"), true)
	var st: Dictionary = Profile.run_stats()
	# armor slots
	var slots: Array = [["helm", "Helm"], ["chest", "Chest"], ["boots", "Boots"]]
	for i in range(slots.size()):
		var slot: String = str(slots[i][0])
		var pid: String = str(Profile.equipped_armor.get(slot, ""))
		var p: Dictionary = DB.armor_piece(pid)
		var y: float = 124.0 + i * 66.0
		_panel(56, y, 368, 58, 0.7, Color(0.45, 0.38, 0.28, 0.7))
		_icon_rect(13, 66, y + 14, 28.0)
		_label("%s: %s" % [str(slots[i][1]), str(p.get("name", "—"))], 104, y + 6, 200, 13, Color("#ffe6c0"), true)
		_label(_armor_stats_line(p), 104, y + 24, 200, 11, Color(0.78, 0.75, 0.7), false, true, 28.0)
		var idx: int = i
		_button("Change", 296, y + 14, 116, 30, func(): _cycle_armor_slot(slot), _armor_options_for(slot).size() > 1, COL_ACCENT, null, 12)
	# set status
	var set_line: String = ""
	for s in DB.ARMOR_SETS:
		if Profile.has_full_set(s.id):
			set_line = "Full set: %s — %s" % [str(s.name), str(s.bonus_text)]
			break
	if set_line == "":
		set_line = "No full set equipped. Mix pieces freely; matching all three of a set grants its bonus."
	_label(set_line, 62, 328, 360, 12, COL_GOLD if str(set_line).begins_with("Full") else Color(0.72, 0.69, 0.64), false, true, 32.0)
	# stats
	_label("STATS", 62, 372, 200, 15, Color("#ffe6c0"), true)
	var sx: float = 62.0
	var sy: float = 396.0
	var stat_rows: Array = [
		["Max Health", "%d" % int(st.max_hp)],
		["Damage", "x%.2f" % float(st.damage_mult)],
		["Attack Speed", "x%.2f" % float(st.attack_speed)],
		["Crit Bonus", "+%d%%" % int(round(float(st.crit_bonus) * 100.0))],
		["Crit Damage", "%d%%" % int(round(float(st.crit_damage) * 100.0))],
		["Move Speed", "x%.2f" % float(st.move_speed)],
		["Dash Cooldown", "x%.2f" % float(st.dash_cd_mult)],
		["Defense", "%d" % int(round(float(st.defense)))],
		["Elemental Res", "%d%%" % int(round(float(st.elem_res) * 100.0))],
		["Healing", "+%d%%" % int(round(float(st.heal_bonus) * 100.0))],
		["Souls Gained", "+%d%%" % int(round((float(st.soul_gain) - 1.0) * 100.0))],
		["Luck", "+%d%%" % int(round(float(st.luck) * 100.0))],
		["Ultimate Charge", "x%.2f" % float(st.ultimate_charge)],
		["Air Dashes", "%d" % int(st.air_dash)],
	]
	for i in range(stat_rows.size()):
		var col: int = i % 2
		var row: int = int(i / 2)
		var x2: float = sx + col * 184.0
		var y2: float = sy + row * 24.0
		_label(str(stat_rows[i][0]), x2, y2, 100, 13, Color(0.75, 0.72, 0.67), false)
		_label(str(stat_rows[i][1]), x2, y2, 168, 13, Color("#ffe6c0"), true, false, -1, HORIZONTAL_ALIGNMENT_RIGHT)
	# boons
	_label("ASH BOONS  (%d / %d slots)" % [Profile.run.get("boons", []).size(), Profile.max_boons()], 62, 574, 360, 13, Color("#ffe6c0"), true)
	var by: float = 596.0
	if Profile.run.get("boons", []).is_empty():
		_label("None. Pray at shrines, buy from Vesper, or accept a curse.", 62, by, 360, 12, Color(0.68, 0.65, 0.6), false)
	else:
		for b in Profile.run.boons:
			var bd: Dictionary = DB.boon_by_id(str(b))
			_label("◆ %s — %s" % [str(bd.name), str(bd.desc)], 62, by, 360, 12, bd.get("color", COL_GOLD), false, true, 28.0)
			by += 26.0
	# right column: weapons
	_panel(456, 76, 790, 606, 0.95)
	_label("WEAPONS", 480, 90, 300, 18, Color("#ffe6c0"), true)
	_label("Your two carried weapons. Damage shown includes your permanent and boon bonuses.", 480, 114, 700, 12, Color(0.7, 0.67, 0.62), false)
	var weapons: Array = Profile.run.get("weapons", [])
	if weapons.is_empty():
		_label("No weapons carried. The Blacksmith and Merchant can help you prepare; weapons are found in chests, shrines, bosses and shops.", 480, 170, 720, 15, COL_DIM, false, true, 60.0)
	else:
		var active: int = int(Profile.run.get("active", 0))
		for i in range(weapons.size()):
			var inst: Dictionary = weapons[i]
			_draw_weapon_card(480, 140 + i * 262, 742, 250, inst, i, i == active)
	# close button
	_button("Close  [I]", 600, 686, 160, 28, func(): _close_modal("inventory"), true, COL_ACCENT, null, 13)


func _armor_options_for(slot: String) -> Array:
	var out: Array = []
	for sid in DB.ARMOR_SETS:
		if str(sid.id) in Profile.armor_unlocked:
			var pid: String = str(sid.id) + "_" + slot
			if DB.ARMOR_PIECES.has(pid):
				out.append(pid)
	return out


func _armor_stats_line(p: Dictionary) -> String:
	if p.is_empty():
		return ""
	var st: Dictionary = p.get("stats", {})
	var parts: Array = []
	if float(st.get("def", 0)) > 0: parts.append("Def %d" % int(st.def))
	if float(st.get("res", 0)) > 0: parts.append("Res %d" % int(st.res))
	if float(st.get("speed", 0)) != 0: parts.append("Spd %+d%%" % int(st.speed))
	if float(st.get("dash_cd", 0)) != 0: parts.append("Dash CD %+d%%" % int(st.dash_cd))
	if float(st.get("crit", 0)) != 0: parts.append("Crit %+d%%" % int(st.crit))
	return "  ".join(parts)


func _cycle_armor_slot(slot: String) -> void:
	var opts: Array = _armor_options_for(slot)
	if opts.size() <= 1:
		return
	var cur: String = str(Profile.equipped_armor.get(slot, ""))
	var ci: int = opts.find(cur)
	ci = (ci + 1) % opts.size()
	if Profile.equip_piece(str(opts[ci])):
		Sfx.play("equip", -4.0)
		main.on_armor_changed()
		_rebuild()


func _draw_weapon_card(x: float, y: float, w: float, h: float, inst: Dictionary, slot: int, is_active: bool) -> void:
	var wd: Dictionary = DB.weapon(str(inst.base))
	var r: Dictionary = DB.rarity_by_index(int(inst.rarity))
	var st: Dictionary = Profile.run_stats()
	_panel(x, y, w, h, 0.86 if is_active else 0.66, Color(r.color.r, r.color.g, r.color.b, 0.9 if is_active else 0.5))
	_weapon_icon(str(inst.base), x + 12, y + 10, 52.0)
	_label(DB.item_display_name(inst), x + 74, y + 10, 470, 19, r.color, true)
	_label("%s   •   %s   •   %s" % [str(r.name), str(wd.tag).capitalize(), str(wd.type).capitalize()], x + 74, y + 36, 420, 13, Color(0.8, 0.76, 0.7))
	if is_active:
		_label("ACTIVE", x + w - 100, y + 14, 84, 13, COL_GOLD, true, false, -1, HORIZONTAL_ALIGNMENT_RIGHT)
	else:
		_button("Set active", x + w - 110, y + 10, 92, 28, func(): _set_active_slot(slot), true, COL_ACCENT, null, 12)
	# stats line
	var dmg: float = float(wd.dmg) * float(r.mult) * float(st.damage_mult)
	var interval: float = float(wd.interval) / maxf(float(st.attack_speed), 0.1)
	var critc: float = (float(wd.crit) + float(st.crit_bonus)) * 100.0
	_label("DMG %.0f     Speed %.2f/s     Range %d     Crit %.0f%%     Crit x%.2f" % [dmg, 1.0 / maxf(interval, 0.05), int(wd.get("range", 60)), critc, float(st.crit_damage)], x + 14, y + 72, w - 28, 13, Color("#ffe6c8"), true)
	_label(str(wd.mechanic), x + 14, y + 94, w - 28, 13, Color(0.84, 0.8, 0.75), false, true, 36.0)
	_label("Special [R]: %s  (%.1fs cooldown)     Heavy [K]: %s  (hold to charge)" % [str(wd.special_name), float(wd.special_cd), str(wd.heavy_name)], x + 14, y + 132, w - 28, 12, Color("#9fd8ff"), false, true, 32.0)
	_label("Base type: %s.  %s" % [str(wd.tag), str(wd.desc)], x + 14, y + 162, w - 28, 11, Color(0.72, 0.69, 0.64), false, true, 36.0)
	# mods
	var mods: Array = inst.get("mods", [])
	if mods.is_empty():
		_label("No modifiers", x + 14, y + 186, w - 28, 12, Color(0.62, 0.6, 0.57), false)
	else:
		var mtext: String = ""
		for m in mods:
			var md: Dictionary = DB.mod_by_id(str(m))
			mtext += ("%s  •  " % str(md.get("name", m)))
		_label("Modifiers: " + mtext, x + 14, y + 186, w - 28, 12, Color("#ffd98a"), false, true, 20.0)
	# temper in field
	if bool(Profile.run.get("in_region", false)) and true:
		var cost: int = Profile.build_weapon_cost(inst)
		_button("Temper to %s  (%d souls)" % [str(DB.rarity_by_index(int(inst.rarity) + 1).name), cost] if cost >= 0 else "Mythic", x + 14, y + h - 36, 260, 28, func(): _temper_slot(slot), cost >= 0 and Profile.souls >= cost, COL_GOLD, null, 12)


func _set_active_slot(slot: int) -> void:
	Profile.set_active_weapon(slot)
	main.on_weapon_changed()
	_rebuild()


func _temper_slot(slot: int) -> void:
	if Profile.upgrade_run_weapon_rarity(slot):
		Sfx.play("forge", -4.0)
		main.on_weapon_changed()
		main.on_profile_changed_ui()
		_rebuild()


# ===========================================================================
# MAP
# ===========================================================================
func _build_map() -> void:
	_dim(0.86)
	var md: Dictionary = data.get("map", {})
	_logo("THE ATLAS OF ELARION", 92, 18, 720, 25, Color("#ffe1a8"))
	# count explored
	var ex: int = 0
	for s in md.get("sections", []):
		if bool(s.explored): ex += 1
	md["explored_count"] = ex
	var map_mode: String = "sanctuary" if str(md.get("mode", "region")) == "sanctuary" else "region"
	var mc: MapCanvas = MapCanvas.new()
	mc.position = Vector2(40, 84)
	mc.size = Vector2(810, 540)
	mc.mdata = md
	mc.map_mode = map_mode
	mc.font_b = font_bold
	mc.font_t = font_body
	mc.profile_ref = Profile
	root.add_child(mc)
	# right side panel
	_panel(870, 84, 370, 540, 0.94)
	if map_mode == "sanctuary":
		_label("WHERE WILL YOU WALK?", 892, 100, 330, 17, Color("#ffe6c0"), true)
		_label("The world of Elarion, its ten regions and the Cinderheart beyond the Throne of Ruin. Slain guardians are marked; sealed paths wait for the guardian before them to fall.", 892, 132, 326, 13, Color(0.8, 0.77, 0.72), false, true, 80.0)
		_sep_line(892, 228, 326)
		_label("Lore fragments: %d / %d\nMajor truth: %d / %d\nGuardians slain: %d / %d\nCinderheart: %s" % [Profile.lore_found.size(), DB.LORE_ORDER.size(), Profile.major_lore_count(), DB.major_lore_total(), Profile.bosses_defeated.size(), DB.BOSSES.size(), "Open" if Profile.cinderheart_unlocked else "Sealed"], 892, 246, 326, 14, Color(0.86, 0.82, 0.76), false, true, 110.0)
		_button("Open the Waygate", 892, 390, 326, 42, func(): _close_modal("map"); main.open_region_select(), true, COL_GOLD, null, 15)
	else:
		_label("CHECKPOINTS", 892, 100, 330, 17, Color("#ffe6c0"), true)
		var cps: Array = md.get("checkpoints", [])
		var cps_y: float = 132.0
		if cps.is_empty():
			_label("No checkpoints in this region.", 892, cps_y, 326, 13, COL_DIM)
		var can_ft: bool = bool(md.get("can_fast_travel", false))
		for cp in cps:
			var active: bool = bool(cp.active)
			_panel(884, cps_y, 342, 42, 0.6, Color(0.5, 0.42, 0.3, 0.6))
			_label("Ward %d — %s" % [int(cp.index) + 1, "kindled" if active else "unlit"], 894, cps_y + 10, 180, 13, COL_GREEN if active else Color(0.55, 0.54, 0.52), true)
			if active:
				var ci: int = int(cp.index)
				_button("Fast travel", 1088, cps_y + 6, 130, 30, func(): _fast_travel(ci), can_ft, COL_GOLD, null, 12)
			cps_y += 48.0
		_label("Objective", 892, cps_y + 12, 300, 15, Color("#ffe6c0"), true)
		var obj: String = "Press [E] at the glowing shining door at the end of the level to return to the Sanctuary — the guardian is optional, and you need not clear every foe. In the Sanctuary, upgrade your weapons at Orla, then take the shining door on the right to the next region."
		if bool(md.get("cinder", false)):
			obj = "Defeat the Flame Devourer and the Forgotten King, then approach the Eternal Flame. The Mirror Gate opens only for one who carries all %d truth fragments." % DB.major_lore_total()
		elif not md.get("boss", {}).is_empty():
			obj = "Find the glowing shining door at the end of the level and press [E] to return to the Sanctuary — %s is optional. Then take the shining door on the right to the next region." % str(md.boss.name)
		_label(obj, 892, cps_y + 38, 326, 13, Color(0.82, 0.79, 0.74), false, true, 80.0)
		_label("Explore: %d / %d sections" % [ex, md.get("sections", []).size()], 892, cps_y + 130, 326, 13, Color(0.75, 0.72, 0.67), false)
	_button("Close  [M]", 950, 640, 210, 34, func(): _close_modal("map"), true, COL_ACCENT, null, 14)
	# legend strip under map
	_label("You can fast-travel between kindled kindfire checkpoints from this screen while the region guardian lives. Legend: ● player   ● kindled ward   ◆ unread lore   ■ unopened chest   ● shrine   ▼ guardian", 50, 640, 800, 12, Color(0.72, 0.69, 0.64), false, true, 46.0)


func _sep_line(x: float, y: float, w: float) -> void:
	var line := ColorRect.new()
	line.color = Color(0.55, 0.45, 0.3, 0.5)
	line.position = Vector2(x, y)
	line.size = Vector2(w, 1.5)
	root.add_child(line)


func _fast_travel(cp_idx: int) -> void:
	if main.fast_travel(cp_idx):
		_close_modal("map")


# ===========================================================================
# QUEST LOG
# ===========================================================================
func _build_quests() -> void:
	_dim(0.86)
	_logo("QUEST LOG & RECORDS", 92, 16, 720, 25, Color("#ffe1a8"))
	_panel(40, 70, 590, 592, 0.94)
	_panel(650, 70, 590, 592, 0.94)
	# left: quests & progression
	_label("QUESTS", 64, 86, 300, 18, Color("#ffe6c0"), true)
	var qy: float = 116.0
	# knight quest
	var qstate: String = ["Not started — speak with Ser Carrow in the Sanctuary", "Find the Banner of the Lost Knight in the Fallen Kingdom", "Return the banner to Ser Carrow", "Complete — Carrow can fight beside you (toggle in his dialogue)"][clampi(Profile.quest_knight, 0, 3)]
	_label("Ser Carrow's Banner", 64, qy, 400, 15, Color("#ffd36b"), true)
	_label(qstate, 64, qy + 22, 540, 13, COL_TEXT, false, true, 44.0)
	qy += 74.0
	# flame child
	_label("The Flame Child's Memories", 64, qy, 400, 15, Color("#ffd36b"), true)
	_label("Guardians remembered: %d / %d. Speak with the Flame Child after each new guardian falls. Each memory brings souls and lore." % [Profile.main_bosses_cleared.size(), DB.REGIONS.size()], 64, qy + 22, 540, 13, COL_TEXT, false, true, 46.0)
	qy += 76.0
	# archivist
	_label("The Archivist's Records", 64, qy, 400, 15, Color("#ffd36b"), true)
	_label("Recover lore fragments (%d / %d) and open the bestiary by defeating guardians. The Mirror Gate needs all %d major truth fragments (%d / %d); the Archivist's rumor reveals hidden chambers." % [Profile.lore_found.size(), DB.LORE_ORDER.size(), DB.major_lore_total(), Profile.major_lore_count(), DB.major_lore_total()], 64, qy + 22, 540, 13, COL_TEXT, false, true, 64.0)
	qy += 92.0
	# cinderheart
	_label("The Eternal Flame", 64, qy, 400, 15, Color("#ffd36b"), true)
	var ch_txt: String = "Sealed. Defeat the Dying God in the Throne of Ruin to open the Cinderheart."
	if Profile.cinderheart_unlocked:
		ch_txt = "The Cinderheart is open. Defeat the Flame Devourer and the Forgotten King, then choose the fate of the Flame."
		if Profile.boss_was_defeated("shattered_soul"):
			ch_txt = "The Shattered Soul has been faced. Every ending is now open at the Eternal Flame."
		elif Profile.all_major_lore():
			ch_txt = "The Mirror Gate can see you now. Face the Shattered Soul to unlock the fourth ending."
	_label(ch_txt, 64, qy + 22, 540, 13, COL_TEXT, false, true, 60.0)
	qy += 92.0
	# endings
	_label("ENDINGS", 64, qy, 300, 17, Color("#ffe6c0"), true)
	qy += 28.0
	for eid in DB.ending_order():
		var e: Dictionary = DB.ENDINGS[eid]
		var seen: bool = eid in Profile.endings_seen
		_label(("◆ " if seen else "◇ ") + str(e.title), 64, qy, 540, 13, Color(e.color) if seen else Color(0.66, 0.63, 0.6), true, false)
		qy += 22.0
		if eid == "truth" and not seen:
			_label("Requires all %d truth fragments and the Shattered Soul." % DB.major_lore_total(), 84, qy - 2, 520, 12, Color(0.72, 0.55, 0.52), false)
			qy += 20.0
	# right : summary stats
	_label("RECORDS", 674, 96, 300, 18, Color("#ffe6c0"), true)
	var lines: Array = [
		["Souls currently held", str(Profile.souls)],
		["Total souls gathered", str(Profile.total_souls)],
		["Pilgrimages (runs)", str(Profile.runs)],
		["Deaths", str(Profile.deaths)],
		["Enemies slain", str(int(Profile.stats.get("kills", 0)))],
		["Guardians slain", str(int(Profile.stats.get("boss_kills", 0)))],
		["Chests opened", str(int(Profile.stats.get("chests", 0)))],
		["Best combo", str(int(Profile.stats.get("best_combo", 0)))],
		["Lore fragments", "%d / %d" % [Profile.lore_found.size(), DB.LORE_ORDER.size()]],
		["Weapons known", "%d / %d" % [Profile.unlocked_weapons.size(), DB.WEAPON_ORDER.size()]],
		["Skins unlocked", "%d / %d" % [Profile.unlocked_skins.size(), DB.SKINS.size()]],
		["Armor sets unlocked", "%d / %d" % [Profile.armor_unlocked.size(), DB.ARMOR_SETS.size()]],
		["Ash Essences", str(Profile.essences)],
		["Play time", "%d min" % int(float(Profile.stats.get("playtime", 0.0)) / 60.0)],
		["Active companion", "Ser Carrow" if bool(Profile.run.get("companion", false)) else "None"],
		["Ash Boons", "%d / %d" % [Profile.run.get("boons", []).size(), Profile.max_boons()]],
	]
	var ly: float = 120.0
	for ln in lines:
		_label(str(ln[0]), 678, ly, 330, 14, Color(0.78, 0.75, 0.7), false)
		_label(str(ln[1]), 1040, ly, 180, 14, Color("#ffe6c0"), true, false, -1, HORIZONTAL_ALIGNMENT_RIGHT)
		ly += 25.0
	_button("Close  [Tab]", 520, 674, 240, 34, func(): _close_modal("quests"), true, COL_ACCENT, null, 14)


# ===========================================================================
# PAUSE
# ===========================================================================
func open_pause() -> void:
	set_screen("pause")


func _build_pause() -> void:
	_dim(0.8)
	_panel(430, 100, 420, 510, 0.96)
	_logo("PAUSED", 460, 112, 360, 28, Color("#ffe1a8"), HORIZONTAL_ALIGNMENT_CENTER)
	_ornament(640, 154, 250, 0.85)
	var in_region: bool = bool(Profile.run.get("in_region", false))
	var y: float = 186.0
	_button("RESUME", 470, y, 340, 44, func(): _close_modal("pause"), true, COL_GOLD, null, 17)
	y += 54.0
	_button("Inventory", 470, y, 340, 40, func(): main.open_inventory())
	y += 48.0
	_button("Map", 470, y, 340, 40, func(): main.open_map())
	y += 48.0
	_button("Quest Log", 470, y, 340, 40, func(): main.open_quests())
	y += 48.0
	_button("Settings", 470, y, 340, 40, func(): open_settings("pause"))
	y += 56.0
	if in_region:
		_button("Abandon Journey (return to Sanctuary)", 470, y, 340, 40, func(): main.abandon_run(), true, COL_RED, null, 13)
		y += 48.0
	_button("Return to Title", 470, y, 340, 40, func(): main.return_to_title())
	y += 48.0
	_button("Quit Game", 470, y, 340, 40, func(): main.quit_game())
	_label("Progress is saved automatically at every checkpoint, purchase and discovery.", 470, 570, 340, 12, Color(0.65, 0.62, 0.58), false, true, 28.0, HORIZONTAL_ALIGNMENT_CENTER)


# ===========================================================================
# LORE MODAL
# ===========================================================================
func open_lore(lore_id: String, is_new: bool = false, back: Dictionary = {}) -> void:
	set_screen("lore", {"lore_id": lore_id, "is_new": is_new, "back": back})


func _build_lore() -> void:
	_dim(0.72)
	var lid: String = str(data.get("lore_id", ""))
	var lo: Dictionary = DB.LORE.get(lid, {"title": "Unknown", "text": "", "kind": "minor", "region": ""})
	var major: bool = str(lo.get("kind", "")) == "major"
	_panel(270, 110, 740, 500, 0.96, COL_GOLD if major else Color(0.5, 0.55, 0.65))
	_icon_rect(24, 300, 134, 38.0, Color(1, 1, 1, 1))
	_label("LORE FRAGMENT", 350, 140, 400, 13, Color(0.72, 0.68, 0.63), true)
	_label("MAJOR TRUTH  •  %d / %d" % [Profile.major_lore_count(), DB.major_lore_total()] if major else "Fragment  •  %d / %d collected" % [Profile.lore_found.size(), DB.LORE_ORDER.size()], 700, 140, 280, 13, COL_GOLD if major else Color(0.72, 0.68, 0.63), true, false, -1, HORIZONTAL_ALIGNMENT_RIGHT)
	_label(str(lo.title), 300, 176, 680, 27, Color("#ffe6c0") if major else Color("#dfe8ff"), true)
	var region_txt: String = ""
	if str(lo.region) != "":
		region_txt = "Found in " + str(DB.region(str(lo.region)).name)
	_label(("NEW ENTRY — " if bool(data.get("is_new", false)) else "") + region_txt, 300, 216, 680, 13, COL_GOLD)
	_label(str(lo.text), 300, 250, 680, 17, Color(0.9, 0.86, 0.8), false, true, 270.0)
	_button("Close", 520, 556, 240, 38, func(): _lore_close())
	if major:
		Sfx.play("lore_major", -6.0)


func _lore_close() -> void:
	var back: Dictionary = data.get("back", {})
	if back.has("npc_id"):
		screen = ""
		open_npc(str(back.npc_id), false, str(back.get("npc_tab", "")), "")
	else:
		_close_modal("lore")


# ===========================================================================
# BOON CHOICE
# ===========================================================================
func open_boon(shrine_idx: int) -> void:
	var pool: Array = []
	for b in DB.BOONS:
		if not b.id in Profile.run.get("boons", []):
			pool.append(b)
	# deterministic-ish shuffle per opening
	var rng := RandomNumberGenerator.new()
	rng.seed = int(Time.get_ticks_msec()) + shrine_idx * 977
	var choices: Array = []
	var copy_pool: Array = pool.duplicate()
	for i in range(3):
		if copy_pool.is_empty():
			break
		var k: int = rng.randi_range(0, copy_pool.size() - 1)
		choices.append(copy_pool[k])
		copy_pool.remove_at(k)
	if choices.is_empty():
		for i in range(3):
			choices.append(DB.BOONS[(shrine_idx + i) % DB.BOONS.size()])
	set_screen("boon", {"shrine_idx": shrine_idx, "choices": choices})


func _build_boon() -> void:
	_dim(0.76)
	var idx: int = int(data.get("shrine_idx", 0))
	_label("SHRINE OF ASH", 0, 86, 1280, 36, Color("#ffe2b0"), true, false, -1, HORIZONTAL_ALIGNMENT_CENTER)
	_label("Choose one Ash Boon for this journey. Boons last until you fall.  (%d / %d slots used)" % [Profile.run.get("boons", []).size(), Profile.max_boons()], 0, 134, 1280, 15, Color(0.82, 0.78, 0.72), false, false, -1, HORIZONTAL_ALIGNMENT_CENTER)
	var choices: Array = data.get("choices", [])
	var n: int = choices.size()
	var total_w: float = n * 340.0 + (n - 1) * 24.0
	var sx: float = 640.0 - total_w * 0.5
	for i in range(n):
		var b: Dictionary = choices[i]
		var x: float = sx + i * 364.0
		var col: Color = b.get("color", COL_GOLD)
		_panel(x, 190, 340, 320, 0.96, Color(col.r, col.g, col.b, 0.8))
		_icon_rect(12, x + 146, 212, 48.0, col)
		_label(str(b.name), x + 14, 274, 312, 22, col, true, false, -1, HORIZONTAL_ALIGNMENT_CENTER)
		_label(str(b.desc), x + 26, 316, 288, 15, Color(0.88, 0.84, 0.78), false, true, 86.0, HORIZONTAL_ALIGNMENT_CENTER)
		var bid: String = str(b.id)
		_button("Take this boon", x + 40, 446, 260, 42, func(): _boon_pick(idx, bid), true, col, null, 15)
	_button("Refuse  (heal 15%)", 520, 552, 240, 40, func(): _boon_pick(idx, ""), true, Color("#8a7a66"), null, 14)


func _boon_pick(idx: int, boon_id: String) -> void:
	screen = ""
	data = {}
	_clear_root()
	main.resolve_boon(idx, boon_id)


# ===========================================================================
# LOOT CHOICE
# ===========================================================================
func open_loot(inst: Dictionary, idx: int, title: String = "Chest Find", note: String = "") -> void:
	set_screen("loot", {"inst": inst, "idx": idx, "title": title, "note": note})


func _build_loot() -> void:
	_dim(0.78)
	var inst: Dictionary = data.get("inst", {})
	var w: Dictionary = DB.weapon(str(inst.base))
	var r: Dictionary = DB.rarity_by_index(int(inst.get("rarity", 0)))
	var idx: int = int(data.get("idx", -1))
	_panel(300, 76, 680, 580, 0.97, Color(r.color.r, r.color.g, r.color.b, 0.9))
	_label(str(data.get("title", "Chest Find")), 330, 94, 400, 13, Color(0.75, 0.7, 0.64), true)
	_label(DB.item_display_name(inst), 330, 116, 540, 28, r.color, true)
	_weapon_icon(str(inst.base), 888, 98, 62.0)
	_label("%s   •   %s   •   %s" % [str(r.name), str(w.tag).capitalize(), str(w.type).capitalize()], 330, 154, 540, 14, Color(0.82, 0.78, 0.72))
	var st: Dictionary = Profile.run_stats()
	var dmg: float = float(w.dmg) * float(r.mult) * float(st.damage_mult)
	_label("Damage %.0f     Attack Speed %.2f/s     Range %d     Crit %.0f%%     Knockback %.0f" % [dmg, float(st.attack_speed) / maxf(float(w.interval), 0.05), int(w.get("range", 60)), (float(w.crit) + float(st.crit_bonus)) * 100.0, float(w.get("kb", 120))], 330, 184, 620, 13, Color("#ffe6c8"), true)
	_label(str(w.mechanic), 330, 210, 620, 14, Color(0.86, 0.82, 0.76), false, true, 40.0)
	_label("Special [R]: %s  (%.1fs)     Heavy [K]: %s  (hold to charge)" % [str(w.special_name), float(w.special_cd), str(w.heavy_name)], 330, 254, 620, 13, Color("#9fd8ff"), false, true, 36.0)
	_label("Base type: %s.  %s" % [str(w.tag), str(w.desc)], 330, 294, 620, 12, Color(0.78, 0.75, 0.7), false, true, 36.0)
	# mods
	var my: float = 326.0
	_label("MODIFIERS", 330, my, 300, 13, Color("#c9a875"), true)
	my += 22.0
	var mods: Array = inst.get("mods", [])
	if mods.is_empty():
		_label("None.", 330, my, 620, 13, Color(0.65, 0.62, 0.58))
		my += 24.0
	else:
		for m in mods:
			var md: Dictionary = DB.mod_by_id(str(m))
			_label("◆ %s — %s" % [str(md.get("name", m)), str(md.get("desc", ""))], 330, my, 620, 12, md.get("color", COL_GOLD), false, true, 30.0)
			my += 28.0
	# compare with current
	var weapons: Array = Profile.run.get("weapons", [])
	var act_i: int = clampi(int(Profile.run.get("active", 0)), 0, maxi(0, weapons.size() - 1))
	var act_txt: String = "—"
	var off_txt: String = "empty"
	if not weapons.is_empty():
		var act_inst: Dictionary = weapons[act_i]
		var aw: Dictionary = DB.weapon(str(act_inst.base))
		var admg: float = float(aw.dmg) * float(DB.rarity_by_index(int(act_inst.rarity)).mult) * float(st.damage_mult)
		var delta: float = dmg - admg
		act_txt = "%s (%.0f dmg, %s)" % [DB.item_display_name(act_inst), admg, "better" if delta < -0.5 else ("weaker" if delta > 0.5 else "equal")] + ("  [%+.0f]" % delta if absf(delta) > 0.5 else "")
		if weapons.size() > 1:
			var oi: int = 1 - act_i
			var oinst: Dictionary = weapons[oi]
			off_txt = DB.item_display_name(oinst)
	_label("Active now: " + act_txt, 330, my + 8, 620, 13, Color(0.85, 0.82, 0.76), false, true, 24.0)
	_label("Slot B: " + off_txt, 330, my + 34, 620, 13, Color(0.8, 0.77, 0.72), false)
	var sal: int = int(32.0 + 15.0 * float(int(inst.get("rarity", 0))))
	var note_txt: String = str(data.get("note", ""))
	if note_txt != "":
		_label("✚ " + note_txt, 330, 520, 620, 14, Color("#ffb3b8"), true, true, 44.0)
	var by: float = 588.0
	_button("Equip Active", 324, by, 190, 40, func(): _loot_pick(idx, "active"), true, COL_GOLD, null, 14)
	_button("Put in Slot B", 526, by, 190, 40, func(): _loot_pick(idx, "offhand"), true, COL_ACCENT, null, 14)
	_button("Salvage  +%d souls" % sal, 728, by, 226, 40, func(): _loot_pick(idx, "salvage"), true, Color("#b08a5e"), null, 14)


func _loot_pick(idx: int, action: String) -> void:
	screen = ""
	data = {}
	_clear_root()
	main.resolve_loot(idx, action)


# ===========================================================================
# EVENT MODAL
# ===========================================================================
func open_event(idx: int, title: String, text: String, accept_text: String, decline_text: String = "") -> void:
	set_screen("event", {"idx": idx, "title": title, "text": text, "accept": accept_text, "decline": decline_text})


func _build_event() -> void:
	_dim(0.76)
	_panel(330, 170, 620, 360, 0.97)
	_label(str(data.get("title", "")), 360, 194, 560, 25, Color("#ffe2b0"), true)
	_label(str(data.get("text", "")), 360, 240, 560, 16, Color(0.88, 0.84, 0.78), false, true, 150.0)
	var idx: int = int(data.get("idx", 0))
	var dtext: String = str(data.get("decline", ""))
	_button(str(data.get("accept", "Continue")), 360, 470, 260, 42, func(): _event_pick(idx, true), true, COL_GOLD, null, 15)
	if dtext != "":
		_button(dtext, 640, 470, 260, 42, func(): _event_pick(idx, false), true, Color("#8a7a66"), null, 15)
	else:
		_button("Leave", 660, 470, 240, 42, func(): _event_pick(idx, false), true, Color("#8a7a66"), null, 15)


func _event_pick(idx: int, accepted: bool) -> void:
	screen = ""
	data = {}
	_clear_root()
	main.resolve_event(idx, accepted)


# ===========================================================================
# ENDING CHOICE
# ===========================================================================
func open_ending_choice(options: Array) -> void:
	set_screen("ending_choice", {"options": options})


func _build_ending_choice() -> void:
	_dim(0.82)
	_logo("THE ETERNAL FLAME", 0, 34, 1280, 34, Color("#ffe1a8"), HORIZONTAL_ALIGNMENT_CENTER)
	_ornament(640, 80, 360, 0.9)
	_label("The flame waits in the brazier, older than the kingdom and very tired. You carry all %d pages of the truth: a holy war between God and the Devil, a Flame forged from God's broken heart to lock the pit, and a cycle that spends lives to hold death back. What happens next is yours to decide." % DB.major_lore_total(), 240, 104, 800, 15, Color(0.86, 0.82, 0.76), false, true, 68.0, HORIZONTAL_ALIGNMENT_CENTER)
	var options: Array = data.get("options", [])
	var n: int = options.size()
	var card_w: float = 290.0
	var gap: float = 16.0
	var total: float = n * card_w + (n - 1) * gap
	var sx: float = 640.0 - total * 0.5
	for i in range(n):
		var o: Dictionary = options[i]
		var x: float = sx + i * (card_w + gap)
		var col: Color = o.get("color", COL_GOLD)
		var locked: bool = bool(o.get("locked", false))
		_panel(x, 190, card_w, 410, 0.95, Color(col.r, col.g, col.b, 0.85 if not locked else 0.35))
		_label((str(o.subtitle) if not locked else "SEALED"), x + 12, 208, card_w - 24, 13, Color(0.78, 0.72, 0.64) if not locked else Color(0.55, 0.52, 0.5), true, false, -1, HORIZONTAL_ALIGNMENT_CENTER)
		_label(str(o.title) if not locked else "A HIDDEN FATE", x + 12, 236, card_w - 24, 15, col if not locked else Color(0.55, 0.52, 0.5), true, true, 54.0, HORIZONTAL_ALIGNMENT_CENTER)
		if locked:
			_label(str(o.reason), x + 24, 330, card_w - 48, 14, Color(0.78, 0.6, 0.56), false, true, 100.0, HORIZONTAL_ALIGNMENT_CENTER)
		else:
			var excerpt: String = str(o.text)
			if excerpt.length() > 330:
				excerpt = excerpt.substr(0, 327) + "..."
			_label(excerpt, x + 18, 302, card_w - 36, 12, Color(0.86, 0.82, 0.76), false, true, 230.0)
		var oid: String = str(o.id)
		if locked:
			_button("SEALED", x + 30, 548, card_w - 60, 38, Callable(), false, col, null, 14)
		else:
			_button("Choose this fate", x + 30, 548, card_w - 60, 38, func(): _ending_pick(oid), true, col, null, 14)
	_button("Not yet — step back from the flame", 500, 630, 280, 38, func(): _close_modal("ending_choice"), true, Color("#8a7a66"), null, 14)


func _ending_pick(eid: String) -> void:
	screen = ""
	data = {}
	_clear_root()
	main.resolve_ending_choice(eid)


# ===========================================================================
# BOSS REWARD
# ===========================================================================
func open_reward(reward: Dictionary) -> void:
	set_screen("reward", {"reward": reward})


func _build_reward() -> void:
	_dim(0.82)
	var rw: Dictionary = data.get("reward", {})
	var inst: Dictionary = rw.get("weapon", {})
	var w: Dictionary = DB.weapon(str(inst.get("base", "rustfang")))
	var r: Dictionary = DB.rarity_by_index(int(inst.get("rarity", 0)))
	var gf := _label("GUARDIAN FELLED", 0, 24, 1280, 12, Color("#c9a875"), false, false, -1, HORIZONTAL_ALIGNMENT_CENTER)
	gf.add_theme_font_override("font", font_sc)
	_logo("%s  —  %s" % [str(rw.get("boss_name", "")), str(rw.get("title", ""))], 0, 46, 1280, 26, Color("#ffe1a8"), HORIZONTAL_ALIGNMENT_CENTER)
	if bool(rw.get("first", false)):
		_label("FIRST CLEAR", 590, 98, 100, 13, COL_GOLD, true, false, -1, HORIZONTAL_ALIGNMENT_CENTER)
	# weapon card
	_panel(320, 128, 640, 356, 0.97, Color(r.color.r, r.color.g, r.color.b, 0.9))
	_weapon_icon(str(inst.base), 340, 142, 60.0)
	_label("GUARDIAN'S ARMAMENT", 414, 146, 400, 12, Color(0.72, 0.67, 0.6), true)
	_label(DB.item_display_name(inst), 414, 166, 520, 28, r.color, true)
	var st: Dictionary = Profile.run_stats()
	var dmg: float = float(w.dmg) * float(r.mult) * float(st.damage_mult)
	_label("Damage %.0f     Speed %.2f/s     Range %d     Crit %.0f%%" % [dmg, float(st.attack_speed) / maxf(float(w.interval), 0.05), int(w.get("range", 60)), (float(w.crit) + float(st.crit_bonus)) * 100.0], 344, 214, 600, 13, Color("#ffe6c8"), true)
	_label(str(w.mechanic), 344, 238, 600, 13, Color(0.86, 0.82, 0.76), false, true, 36.0)
	_label("Special [R]: %s  (%.1fs)     Heavy [K]: %s" % [str(w.special_name), float(w.special_cd), str(w.heavy_name)], 344, 280, 600, 12, Color("#9fd8ff"), false, true, 32.0)
	var my: float = 320.0
	var mods: Array = inst.get("mods", [])
	if mods.is_empty():
		_label("No modifiers", 344, my, 600, 12, Color(0.65, 0.62, 0.58))
	else:
		for m in mods:
			var md: Dictionary = DB.mod_by_id(str(m))
			_label("◆ %s — %s" % [str(md.get("name", m)), str(md.get("desc", ""))], 344, my, 600, 12, md.get("color", COL_GOLD), false, true, 28.0)
			my += 26.0
	var rep: Dictionary = rw.get("replaced", {})
	var eq_txt: String = "Equipped to your active weapon slot."
	if not rep.is_empty():
		eq_txt += "  Replaced: %s (its value was not lost — it remains in your unlocked arsenal)." % DB.item_display_name(rep)
	_label(eq_txt, 344, 442, 600, 12, Color(0.82, 0.78, 0.72), false, true, 32.0)
	# bonus panel
	_panel(320, 494, 640, 130, 0.94)
	var by: float = 506.0
	_label("Soul of the fallen: %s" % str(rw.get("soul_name", "Guardian Soul")), 340, by, 600, 14, Color("#bfe9ff"), true)
	by += 22.0
	_label("Ash Essence +%d  —  permanent: maximum health +%d." % [int(rw.get("essence", 1)), int(rw.get("essence", 1)) * 8], 340, by, 600, 13, Color("#ffd98a"), false)
	by += 20.0
	var fb: Dictionary = rw.get("first_bonus", {})
	if not fb.is_empty():
		var first_bits: Array = []
		if str(fb.get("title", "")) != "": first_bits.append("Title: %s" % str(fb.title))
		if str(fb.get("skin", "")) != "": first_bits.append("Skin: %s" % str(DB.skin_by_id(str(fb.skin)).name))
		if str(fb.get("armor", "")) != "": first_bits.append("Armor set: %s" % str(DB.armor_set(str(fb.armor)).name))
		if str(fb.get("upgrade", "")) != "": first_bits.append("Upgrade: %s" % str(DB.UPGRADE_BY_ID[str(fb.upgrade)].name))
		if int(fb.get("souls", 0)) > 0: first_bits.append("%d souls" % int(fb.souls))
		_label("First-clear gifts: " + "  •  ".join(first_bits), 340, by, 600, 12, COL_GOLD, false, true, 28.0)
		by += 22.0
	if str(rw.get("extra_text", "")) != "":
		_label(str(rw.extra_text), 340, by, 600, 12, Color("#b6f2c8"), false, true, 22.0)
		by += 20.0
	if int(rw.get("souls", 0)) > 0:
		_label("Refined souls: +%d" % int(rw.souls), 340, by, 600, 12, Color("#ffd98a"), false)
	_button("Continue", 510, 640, 260, 40, func(): _reward_continue(), true, COL_GOLD, null, 16)


func _reward_continue() -> void:
	var rw: Dictionary = data.get("reward", {})
	screen = ""
	data = {}
	_clear_root()
	main.on_reward_continue(str(rw.get("boss_id", "")))


# ===========================================================================
# DEATH / ENDING
# ===========================================================================
func open_death(summary: Dictionary) -> void:
	set_screen("death", {"summary": summary})


func _build_death() -> void:
	_dim(0.84, Color(0.05, 0.012, 0.02, 1.0))
	var s: Dictionary = data.get("summary", {})
	_logo("THE FLAME REMEMBERS", 0, 78, 1280, 40, Color("#ffb0a0"), HORIZONTAL_ALIGNMENT_CENTER)
	_label("You fall in %s. The coal in your chest refuses to go out — you wake again in the Sanctuary." % str(s.get("region", "Elarion")), 300, 152, 680, 17, Color(0.86, 0.8, 0.76), false, true, 54.0, HORIZONTAL_ALIGNMENT_CENTER)
	_panel(410, 232, 460, 292, 0.95, Color(0.7, 0.32, 0.3, 0.7))
	var y: float = 256.0
	var rows: Array = [
		["Enemies slain", str(int(s.get("kills", 0)))],
		["Souls gathered", "+%d" % int(s.get("souls", 0))],
		["Chests opened", str(int(s.get("chests", 0)))],
		["Guardians felled", str(int(s.get("bosses", 0)))],
		["Damage taken", "%d" % int(round(float(s.get("damage_taken", 0.0))))],
		["Time in the region", "%d:%02d" % [int(float(s.get("time", 0.0)) / 60.0), int(float(s.get("time", 0.0))) % 60]],
		["Best Ember Fever", "x%d" % int(s.get("best_fever", 0))],
	]
	for rw in rows:
		_label(str(rw[0]), 442, y, 260, 15, Color(0.8, 0.76, 0.72), false)
		_label(str(rw[1]), 640, y, 200, 15, Color("#ffe6c0"), true, false, -1, HORIZONTAL_ALIGNMENT_RIGHT)
		y += 32.0
	_label("Permanent progress is kept: souls, upgrades, weapons, skins, armor, lore and the Sanctuary's memory of you.", 320, 548, 640, 13, Color(0.78, 0.74, 0.68), false, true, 34.0, HORIZONTAL_ALIGNMENT_CENTER)
	_button("Return to the Sanctuary", 480, 620, 320, 44, func(): _death_ack(), true, COL_GOLD, null, 17)


func _death_ack() -> void:
	screen = ""
	data = {}
	_clear_root()
	main.on_death_ack()


func open_ending(ending_id: String, meta: Dictionary = {}) -> void:
	set_screen("ending", {"ending_id": ending_id, "meta": meta})


func _build_ending() -> void:
	_bg("res://assets/sprites/bg_r6_far.png", 0.72, Color(0.03, 0.02, 0.05, 1.0))
	var eid: String = str(data.get("ending_id", "restore"))
	var e: Dictionary = DB.ENDINGS[eid]
	var col: Color = e.color
	_panel(200, 50, 880, 620, 0.9, Color(col.r, col.g, col.b, 0.8))
	_logo(str(e.title), 230, 72, 820, 30, col, HORIZONTAL_ALIGNMENT_CENTER)
	_label(str(e.subtitle), 230, 122, 820, 16, Color(0.85, 0.8, 0.74), false, false, -1, HORIZONTAL_ALIGNMENT_CENTER)
	_ornament(640, 150, 460, 0.85)
	_label(str(e.text), 250, 184, 780, 16, Color(0.92, 0.88, 0.82), false, true, 330.0)
	var meta: Dictionary = data.get("meta", {})
	var note: String = ""
	var skin_id: String = str(e.get("unlock_skin", ""))
	if skin_id != "":
		note = "Weapon skin unlocked: %s." % str(DB.skin_by_id(skin_id).name)
	if bool(meta.get("new_skin", false)):
		note += "  (New!)"
	_label("Ending recorded: %d / 4     %s" % [Profile.endings_seen.size(), note], 250, 534, 780, 13, COL_GOLD, false, false, -1, HORIZONTAL_ALIGNMENT_CENTER)
	if eid != "truth" and not ("truth" in Profile.endings_seen):
		_label("One ending still waits behind the Mirror Gate, for those who gather all %d truth fragments." % DB.major_lore_total(), 250, 560, 780, 12, Color(0.68, 0.66, 0.62), false, true, 24.0, HORIZONTAL_ALIGNMENT_CENTER)
	_button("Return to the Sanctuary", 470, 604, 340, 42, func(): _ending_done(), true, col, null, 16)


func _ending_done() -> void:
	screen = ""
	data = {}
	_clear_root()
	main.on_ending_done()


# ===========================================================================
# UTIL CLOSE
# ===========================================================================
func _close_modal(which: String) -> void:
	match which:
		"region_select": main.close_region_select()
		"npc": screen = ""; data = {}; _clear_root(); _notify_pause(); main.on_npc_closed()
		"merchant": screen = ""; data = {}; _clear_root(); _notify_pause(); main.on_merchant_closed()
		"inventory": screen = ""; data = {}; _clear_root(); _notify_pause(); main.on_modal_closed("inventory")
		"map": screen = ""; data = {}; _clear_root(); _notify_pause(); main.on_modal_closed("map")
		"quests": screen = ""; data = {}; _clear_root(); _notify_pause(); main.on_modal_closed("quests")
		"pause": screen = ""; data = {}; _clear_root(); _notify_pause(); main.on_modal_closed("pause")
		"lore": screen = ""; data = {}; _clear_root(); _notify_pause(); main.on_lore_closed()
		"ending_choice": screen = ""; data = {}; _clear_root(); _notify_pause(); main.on_ending_choice_closed()
		_: screen = ""; data = {}; _clear_root(); _notify_pause()


func open_title() -> void:
	set_screen("title")


func open_region_select(infos: Array) -> void:
	set_screen("region_select", {"regions": infos})


func open_inventory() -> void:
	set_screen("inventory")


func open_map(md: Dictionary) -> void:
	set_screen("map", {"map": md})


func open_quests() -> void:
	set_screen("quests")


func open_reward_screen(reward: Dictionary) -> void:
	set_screen("reward", {"reward": reward})


func open_ending_screen(ending_id: String, meta: Dictionary = {}) -> void:
	set_screen("ending", {"ending_id": ending_id, "meta": meta})


func force_clear() -> void:
	screen = ""
	data = {}
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_clear_root()
	_notify_pause()


func force_clear_no_signal() -> void:
	screen = ""
	data = {}
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_clear_root()
