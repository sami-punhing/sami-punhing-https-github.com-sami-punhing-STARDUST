extends Node2D
class_name Level
## The playable world: streams room-section entities, draws visible tiles/props,
## handles hazards, chests, checkpoints, lore, shrines, random events, boss arenas,
## the walkable Sanctuary hub and the Cinderheart finale.

signal section_changed(index: int)
signal checkpoint_activated(index: int)
signal open_map_requested()

const TILE := 32
const PROJ_KEYS := ["kind", "team", "special", "speed", "radius", "damage", "ttl", "explode_radius", "explode_mult", "homing", "gravity", "pull", "status", "status_time", "raw_mods", "color", "element", "crit", "crit_chance", "crit_mult", "heavy", "charged", "guard_break", "knockback", "heal_on_hit", "stagger_mult", "source_player", "source_enemy", "source_weapon", "parryable", "rotate_visual", "delay", "split_on_end", "split_kind", "spin_speed", "leave_fire", "leave_fire_radius", "ttl_fire", "fixed_dir", "target_pos", "bounce"]
const HAZ_COL := {
	"spikes": Color("#c9d0e2"), "abyss": Color("#6fb8c4"), "poison": Color("#8de04a"),
	"holywater": Color("#a9d8ff"), "lava": Color("#ff7a32"), "none": Color("#c9d0e2"),
}
const HAZ_ELEMENT := {
	"spikes": "physical", "abyss": "ice", "poison": "poison", "holywater": "holy", "lava": "fire", "none": "physical",
}

var main = null
var gen: Dictionary = {}
var mode: String = "region"
var region_id: String = "fallen"
var region: Dictionary = {}
var width: int = 40
var height: int = 24
var grid: PackedByteArray = PackedByteArray()
var hazard_kind: String = "spikes"
var hazard_color: Color = Color("#c9d0e2")
var hazard_element: String = "physical"
var depth: float = 1.0
var cinder: bool = false

var player: Player = null
var fx: FxLayer = null
var camera: Camera2D = null
var backdrop: Backdrop = null
var companion: Companion = null
var enemies: Array = []
var projectiles: Array = []
var boss = null
var boss_arena: Dictionary = {}
var boss_active: bool = false
var bosses_defeated: Array = []
var shattered_defeated: bool = false
var dead: bool = false
var paused_external: bool = false

var gen_enemies: Array = []
var elite_pool: Array = []
var normal_pool: Array = []
var ranged_pool: Array = []
var chests: Array = []
var checkpoints: Array = []
var lore_items: Array = []
var shrines: Array = []
var events: Array = []
var props: Array = []
var movers: Array = []
var ladders: Array = []
var arenas: Array = []
var secret_walls: Array = []
var npcs: Array = []
var portal_pos: Vector2 = Vector2.ZERO
var next_door_pos: Vector2 = Vector2.ZERO
var exit_door_pos: Vector2 = Vector2.ZERO
var exit_door_next: String = ""
var campfire_pos: Vector2 = Vector2.ZERO
var heart_pos: Vector2 = Vector2.ZERO
var mirror_pos: Vector2 = Vector2.ZERO
var start_pos: Vector2 = Vector2.ZERO
var last_checkpoint_pos: Vector2 = Vector2.ZERO
var last_checkpoint_idx: int = -1
var explored: Dictionary = {}
var current_section: int = 0
var run_local := {"kills": 0, "souls": 0, "chests": 0, "start_time": 0.0, "damage_taken": 0.0, "bosses": 0}
var fever: int = 0
var fever_timer: float = 0.0
var fever_best: int = 0
var fever_flash: float = 0.0
var interact_prompt: String = ""
var interact_id: Dictionary = {}
var zones: Array = []
var pickups: Array = []
var _tex: Texture2D = null
const TILE_CHUNK := 16
var _tile_img: Image = null
var _chunk_cache: Dictionary = {}
var _chunk_order: Array = []
var _sheet: Texture2D = null
var _props_tex: Texture2D = null
var _weapons_tex: Texture2D = null
var _npc_tex: Dictionary = {}
var _rng := RandomNumberGenerator.new()
var _t: float = 0.0
var _vis_t: float = 0.0
var _redraw_timer: float = 0.0
var _last_cam: Vector2 = Vector2(-9999, -9999)
var _shake: float = 0.0
var _hazard_cd: float = 0.0
var _section_timer: float = 0.0
var _cull_timer: float = 0.0
var _hitstop_serial: int = 0
var _break_timer: Dictionary = {}
var _gate_l_body: StaticBody2D = null
var _gate_r_body: StaticBody2D = null
var _gate_l_shape: CollisionShape2D = null
var _gate_r_shape: CollisionShape2D = null
var _gate_x_l: float = 0.0
var _gate_x_r: float = 0.0
var _secret_reveal_pending: bool = false
var _events_checked: float = 0.0
var _loot_events: Dictionary = {}
var _arena_cam_zoom: float = 1.0
var _boss_bar_alpha: float = 0.0
var _toast_cd: float = 0.0
var _font_title: Font = null
var _font_door: Font = null


func configure(g: Dictionary, m) -> void:
	gen = g
	main = m


func _ready() -> void:
	_props_tex = load("res://assets/sprites/props.png")
	_weapons_tex = load("res://assets/sprites/weapons.png")
	mode = str(gen.get("mode", "region"))
	region_id = str(gen.get("region", "fallen"))
	roster_region = str(gen.get("roster_region", ""))
	cinder = bool(gen.get("cinder", false))
	# pick the region tile atlas from the gen data
	var tiles_name: String = "tiles_r1"
	if mode == "sanctuary":
		tiles_name = "tiles_r4"
	elif cinder or region_id == "cinderheart":
		tiles_name = "tiles_r5"
	else:
		var rg_t: Dictionary = DB.region(roster_region if roster_region != "" else "fallen")
		tiles_name = str(rg_t.get("tiles", "tiles_r1"))
	_tex = load("res://assets/sprites/%s.png" % tiles_name)
	_sheet = _tex
	_tile_img = null
	_chunk_cache.clear()
	_chunk_order.clear()
	if _tex != null:
		var ti: Image = _tex.get_image()
		if ti != null:
			if ti.is_compressed():
				ti.decompress()
			if ti.get_format() != Image.FORMAT_RGBA8:
				ti.convert(Image.FORMAT_RGBA8)
			_tile_img = ti
	if region_id in DB.REGION_BY_ID:
		region = DB.region(region_id)
	elif cinder:
		region = {"name": "The Cinderheart", "subtitle": "The Heart of the Flame", "music": "region5", "color": Color("#ff8b3a"), "accent": Color("#ffd36b"), "depth": 8.0, "boss": "shattered_soul", "hazard": "lava"}
	else:
		region = {"name": "The Sanctuary", "subtitle": "The Last Hearth", "music": "sanctuary", "color": Color("#d2a35e"), "accent": Color("#ffd36b"), "depth": 1.0, "boss": "", "hazard": "none"}
	width = int(gen.width)
	height = int(gen.height)
	grid = gen.grid.duplicate()
	hazard_kind = str(gen.get("hazard", "spikes"))
	hazard_color = HAZ_COL.get(hazard_kind, Color("#c9d0e2"))
	hazard_element = HAZ_ELEMENT.get(hazard_kind, "physical")
	depth = float(region.get("depth", 1.0)) + (1.0 if cinder else 0.0)
	start_pos = gen.start_pos
	last_checkpoint_pos = start_pos
	_rng.seed = int(gen.get("seed", 777)) * 31 + 17
	# runtime copies of generator data
	gen_enemies = []
	for e in gen.enemies:
		var ed: Dictionary = e.duplicate()
		ed["spawned"] = false
		ed["dead"] = false
		ed["node"] = null
		gen_enemies.append(ed)
	var rg2: Dictionary = DB.region(roster_region if roster_region != "" else "ashen_citadel")
	normal_pool = []
	for id in rg2.enemies:
		if not id in rg2.ranged:
			normal_pool.append(id)
	if normal_pool.is_empty():
		normal_pool = rg2.enemies.duplicate()
	ranged_pool = rg2.ranged.duplicate()
	if ranged_pool.is_empty():
		ranged_pool = rg2.enemies.duplicate()
	elite_pool = rg2.elite.duplicate()
	if elite_pool.is_empty():
		elite_pool = normal_pool.duplicate()
	for c in gen.chests:
		var cd: Dictionary = c.duplicate()
		cd["revealed"] = not bool(c.get("secret", false))
		chests.append(cd)
	for k in gen.checkpoints:
		checkpoints.append(k.duplicate())
	for l in gen.lore:
		var ld: Dictionary = l.duplicate()
		ld["revealed"] = not bool(l.get("secret", false))
		lore_items.append(ld)
	for s in gen.shrines:
		shrines.append(s.duplicate())
	for ev in gen.events:
		var evd: Dictionary = ev.duplicate()
		evd["guards"] = []
		evd["merchant"] = false
		evd["spawned"] = false
		evd["guards_done"] = false
		events.append(evd)
	for a in gen.boss_arenas:
		arenas.append(a.duplicate())
	props = gen.props.duplicate()
	ladders = gen.ladders.duplicate()
	secret_walls = gen.secret_walls.duplicate()
	npcs = gen.get("npcs", []).duplicate()
	portal_pos = gen.get("portal_pos", Vector2.ZERO)
	next_door_pos = gen.get("next_door_pos", Vector2.ZERO)
	exit_door_pos = gen.get("exit_pos", Vector2.ZERO)
	exit_door_next = str(gen.get("exit_region", ""))
	campfire_pos = gen.get("campfire_pos", Vector2.ZERO)
	heart_pos = gen.get("heart_pos", Vector2.ZERO)
	mirror_pos = gen.get("mirror_pos", Vector2.ZERO)
	_font_title = load("res://assets/fonts/Cinzel.ttf")
	for nid in ["orla", "archivist", "vesper", "morgrave", "carrow", "flame_child"]:
		var npath: String = "res://assets/sprites/npc_%s.png" % nid
		if ResourceLoader.exists(npath):
			_npc_tex[nid] = load(npath)
	if _font_title == null:
		_font_title = ThemeDB.fallback_font
	_font_door = load("res://assets/fonts/CinzelDecorative-Regular.ttf")
	if _font_door == null:
		_font_door = _font_title
	# layers
	var bg_layer := CanvasLayer.new()
	bg_layer.layer = -10
	add_child(bg_layer)
	backdrop = Backdrop.new()
	bg_layer.add_child(backdrop)
	backdrop.setup(str(gen.get("bg", "r1")), "fireflies" if mode == "sanctuary" else str(region.get("ambience", "ash")), region.get("accent", Color("#d2a35e")), Vector2(width * TILE, height * TILE), mode == "sanctuary")
	fx = FxLayer.new()
	add_child(fx)
	# collision & special tile bodies
	_build_collision()
	for mv in gen.movers:
		var mp := MovingPlatform.new()
		mp.setup(mv.a, mv.b, float(mv.get("speed", 95.0)), float(mv.get("phase", 0.0)))
		add_child(mp)
		movers.append(mp)
	_build_gates()
	# player
	player = Player.new()
	player.level = self
	player.main = main
	add_child(player)
	player.global_position = start_pos
	player.died.connect(_on_player_died_signal)
	player.hp_changed.connect(_on_hp_changed)
	player.damaged.connect(_on_player_damaged)
	_prebake_tile_chunks()
	setup_camera()
	run_local.start_time = Time.get_ticks_msec() / 1000.0
	explored[0] = true
	current_section = 0
	# companion
	if Profile.run.get("companion", false) and mode != "sanctuary":
		companion = Companion.new()
		companion.setup(self)
		add_child(companion)
		companion.global_position = start_pos + Vector2(-46.0, 0.0)
	# music
	if mode == "sanctuary":
		Sfx.play_music("sanctuary", 0.8)
	else:
		Sfx.play_music(str(region.get("music", "region1")), 0.8)
	# initial exploration & enemy streaming
	_stream_sections(true)
	queue_redraw()


var roster_region: String = "fallen"


func _exit_tree() -> void:
	Engine.time_scale = 1.0


# ===========================================================================
# COLLISION
# ===========================================================================
func _tile_id(tx: int, ty: int) -> int:
	if tx < 0 or tx >= width or ty < 0 or ty >= height:
		return 0
	return grid[ty * width + tx]


func _add_rect_shape(body: Node, rect: Rect2, one_way: bool = false) -> CollisionShape2D:
	var shape := CollisionShape2D.new()
	var rs := RectangleShape2D.new()
	rs.size = rect.size
	shape.shape = rs
	shape.position = rect.position + rect.size * 0.5
	if one_way:
		shape.one_way_collision = true
		shape.one_way_collision_margin = 4.0
	body.add_child(shape)
	return shape


func _build_collision() -> void:
	var solid_body := StaticBody2D.new()
	solid_body.collision_layer = 1
	solid_body.collision_mask = 0
	solid_body.name = "SolidBody"
	add_child(solid_body)
	var oneway_body := StaticBody2D.new()
	oneway_body.collision_layer = 1
	oneway_body.collision_mask = 0
	oneway_body.name = "OneWayBody"
	add_child(oneway_body)
	# greedy horizontal merge per row
	for y in range(height):
		var x := 0
		while x < width:
			var t: int = grid[y * width + x]
			if t == LevelGen.SOLID:
				var x0 := x
				while x < width and grid[y * width + x] == LevelGen.SOLID:
					x += 1
				_add_rect_shape(solid_body, Rect2(x0 * TILE, y * TILE, (x - x0) * TILE, TILE))
			elif t == LevelGen.PLATFORM:
				var x0p := x
				while x < width and grid[y * width + x] == LevelGen.PLATFORM:
					x += 1
				# thin slab at top of the tile
				_add_rect_shape(oneway_body, Rect2(x0p * TILE, y * TILE + 4.0, (x - x0p) * TILE, 8.0), true)
			else:
				x += 1
	# breakable platforms as individual toggleable bodies
	for y in range(height):
		for x in range(width):
			if grid[y * width + x] == LevelGen.BREAK_PLAT:
				var key: String = "%d,%d" % [x, y]
				var b := StaticBody2D.new()
				b.collision_layer = 1
				b.collision_mask = 0
				add_child(b)
				b.position = Vector2(x * TILE, y * TILE)
				var cs := _add_rect_shape(b, Rect2(0, 4.0, TILE, 8.0), true)
				_break_plats[key] = {"body": b, "shape": cs, "tx": x, "ty": y, "broken": false, "timer": 0.0, "crack": 0.0}
	# breakable secret walls
	for sw in secret_walls:
		var key2: String = "%d,%d" % [int(sw.tx), int(sw.ty)]
		var b2 := StaticBody2D.new()
		b2.collision_layer = 1
		b2.collision_mask = 0
		add_child(b2)
		b2.position = Vector2(int(sw.tx) * TILE, int(sw.ty) * TILE)
		var cs2 := _add_rect_shape(b2, Rect2(0, 0, TILE, TILE), false)
		_break_walls[key2] = {"body": b2, "shape": cs2, "tx": int(sw.tx), "ty": int(sw.ty), "broken": false, "hp": 1, "section": int(sw.section), "ref": sw}


var _break_plats: Dictionary = {}
var _break_walls: Dictionary = {}


func _build_gates() -> void:
	_gate_l_body = StaticBody2D.new()
	_gate_l_body.collision_layer = 1
	_gate_l_body.collision_mask = 0
	add_child(_gate_l_body)
	var rs := RectangleShape2D.new()
	rs.size = Vector2(14.0, 560.0)
	_gate_l_shape = CollisionShape2D.new()
	_gate_l_shape.shape = rs
	_gate_l_shape.position = Vector2(0.0, -280.0)
	_gate_l_shape.disabled = true
	_gate_l_body.add_child(_gate_l_shape)
	_gate_r_body = StaticBody2D.new()
	_gate_r_body.collision_layer = 1
	_gate_r_body.collision_mask = 0
	add_child(_gate_r_body)
	_gate_r_shape = CollisionShape2D.new()
	_gate_r_shape.shape = rs
	_gate_r_shape.position = Vector2(0.0, -280.0)
	_gate_r_shape.disabled = true
	_gate_r_body.add_child(_gate_r_shape)
	_gate_l_body.position = Vector2(-500.0, 0.0)
	_gate_r_body.position = Vector2(-500.0, 0.0)


func _set_gates(enabled: bool, xl: float = 0.0, xr: float = 0.0, floor_y: float = 0.0) -> void:
	if enabled:
		_gate_x_l = xl
		_gate_x_r = xr
		_gate_l_body.position = Vector2(xl, floor_y)
		_gate_r_body.position = Vector2(xr, floor_y)
		_gate_l_shape.set_deferred("disabled", false)
		_gate_r_shape.set_deferred("disabled", false)
	else:
		_gate_l_shape.set_deferred("disabled", true)
		_gate_r_shape.set_deferred("disabled", true)
	queue_redraw()


func setup_camera() -> void:
	camera = Camera2D.new()
	add_child(camera)
	camera.position_smoothing_enabled = true
	camera.position_smoothing_speed = 7.5
	camera.limit_left = 0
	camera.limit_top = 0
	camera.limit_right = width * TILE
	camera.limit_bottom = height * TILE
	camera.zoom = Vector2(1, 1)
	camera.position = start_pos + Vector2(0.0, -80.0)
	camera.make_current()


# ===========================================================================
# WORLD QUERIES (used by projectiles, enemies, player)
# ===========================================================================
func is_solid(tx: int, ty: int) -> bool:
	if tx < 0 or tx >= width:
		return true
	if ty < 0:
		return false
	if ty >= height:
		return false
	var t: int = grid[ty * width + tx]
	return t == LevelGen.SOLID or t == LevelGen.BREAK_WALL


func is_solid_px(px: float, py: float) -> bool:
	return is_solid(int(floor(px / TILE)), int(floor(py / TILE)))


func raycast_solid(a: Vector2, b: Vector2) -> bool:
	var d: Vector2 = b - a
	var steps: int = int(ceil(d.length() / 14.0))
	if steps <= 0:
		return false
	for i in range(1, steps):
		var p: Vector2 = a + d * (float(i) / float(steps))
		if is_solid_px(p.x, p.y):
			return true
	return false


func is_platform_below(player_ref) -> bool:
	if player_ref == null:
		return false
	var px: float = player_ref.global_position.x
	var py: float = player_ref.global_position.y
	var tx: int = int(floor(px / TILE))
	var ty: int = int(floor((py + 8.0) / TILE))
	for dx in [-1, 0, 1]:
		var t: int = _tile_id(tx + dx, ty)
		if t == LevelGen.PLATFORM or t == LevelGen.BREAK_PLAT:
			return true
	# also check tile immediately below feet (near the surface)
	var ty2: int = int(floor((py + 3.0) / TILE))
	for dx in [-1, 0, 1]:
		var t2: int = _tile_id(tx + dx, ty2)
		if t2 == LevelGen.PLATFORM or t2 == LevelGen.BREAK_PLAT:
			return true
	return false


func ladder_at_px(pos_px: Vector2) -> Rect2:
	for r in ladders:
		if r.has_point(pos_px):
			return r
	return Rect2()


func nearest_enemy(pos: Vector2, max_dist: float = 99999.0, exclude: Array = []) -> Node:
	var best: Node = null
	var best_d: float = max_dist
	for e in enemies:
		if not is_instance_valid(e) or not e.alive:
			continue
		if e in exclude:
			continue
		if e.get("hidden_mimic") == true:
			continue
		var d: float = pos.distance_to(e.position + Vector2(0.0, -e.hurt_height * 0.5))
		if d < best_d:
			best_d = d
			best = e
	return best


func clear_enemy_projectiles() -> void:
	for p in projectiles.duplicate():
		if is_instance_valid(p) and p.team == "enemy":
			if p.has_method("_die"):
				p._die()
			else:
				p.queue_free()
	projectiles = projectiles.filter(func(x): return is_instance_valid(x) and not x.dead)


func spawn_projectile(cfg: Dictionary) -> Projectile:
	var out: Dictionary = {}
	for k in cfg:
		if k == "pos":
			out["start_pos"] = cfg[k]
		elif k == "source":
			if str(cfg.get("team", "player")) == "player":
				out["source_player"] = cfg[k]
			else:
				out["source_enemy"] = cfg[k]
		elif k == "mods":
			out["raw_mods"] = cfg[k]
		elif k == "pierce":
			out["pierce_left"] = int(cfg[k])
		elif k in PROJ_KEYS:
			out[k] = cfg[k]
	var pr := Projectile.new()
	pr.setup(out, self)
	add_child(pr)
	pr.position = pr.start_pos
	projectiles.append(pr)
	return pr


func spawn_poison_pool(pos: Vector2, radius: float, dps: float, ttl: float) -> void:
	zones.append({"pos": pos, "radius": radius, "dps": dps, "ttl": ttl, "tick": 0.25, "color": Color("#8de04a")})
	fx.ring(pos, 8.0, radius, Color("#8de04a"), 0.35, 4.0, 0.6)


func spawn_enemy(id: String, pos: Vector2, opts: Dictionary = {}) -> Enemy:
	var e := Enemy.new()
	e.setup(id, self, pos, opts)
	add_child(e)
	e.global_position = pos
	enemies.append(e)
	return e


func add_camera_shake(amount: float) -> void:
	if not Cfg.screen_shake:
		return
	_shake = clampf(maxf(_shake, amount), 0.0, 26.0)


func hitstop(t: float) -> void:
	if not Cfg.hitstop or t <= 0.0:
		return
	_hitstop_serial += 1
	var serial := _hitstop_serial
	Engine.time_scale = 0.08
	await get_tree().create_timer(t, true, false, true).timeout
	if is_instance_valid(self) and serial == _hitstop_serial:
		Engine.time_scale = 1.0


# ===========================================================================
# PLAYER CALLBACKS
# ===========================================================================
func on_player_hurt(dmg: float) -> void:
	run_local.damage_taken = float(run_local.damage_taken) + dmg


func _on_player_damaged(dmg: float) -> void:
	_hit_flash_ui = 0.35


var _hit_flash_ui: float = 0.0


func _on_hp_changed(_hp: float, _max_hp: float) -> void:
	pass


func _on_player_died_signal() -> void:
	pass  # Level.on_player_died is invoked by the player itself


func on_player_died() -> void:
	if dead:
		return
	dead = true
	interact_prompt = ""
	Engine.time_scale = 1.0
	if main != null and main.has_method("on_player_died"):
		main.on_player_died(self)


func player_fell_in_pit(p) -> void:
	if dead or p == null:
		return
	# rescue at the last checkpoint at the cost of health
	var dmg: float = p.max_hp * 0.22
	p.global_position = last_checkpoint_pos + Vector2(0.0, -12.0)
	p.velocity = Vector2.ZERO
	p.invuln = 0.0
	clear_enemy_projectiles()
	camera.position = p.global_position + Vector2(0.0, -80.0)
	camera.reset_smoothing()
	fx.popup(p.global_position + Vector2(0.0, -72.0), "The flame pulls you back", Color("#ffd6a0"), 18, 1.2)
	fx.ring(p.global_position + Vector2(0.0, -28.0), 8.0, 90.0, Color("#ffb15a"), 0.4, 5.0, 0.9)
	Sfx.play("respawn", -4.0)
	# bypass i-frames from the teleport and apply the cost
	p.invuln = 0.0
	var res: String = p.take_damage(dmg, p.global_position + Vector2(0.0, 24.0), {"hazard": true, "parryable": false, "element": "physical"})
	if res == "dodged" or res == "ignored":
		p.hp = maxf(1.0, p.hp - dmg)
		p.emit_signal("hp_changed", p.hp, p.max_hp)


# ===========================================================================
# DAMAGE TO WORLD (breakable walls & platforms)
# ===========================================================================
func try_break_at(center: Vector2, facing: int, reach: float, heavy: bool) -> void:
	if _break_walls.is_empty():
		return
	for key in _break_walls.keys():
		var w: Dictionary = _break_walls[key]
		if bool(w.broken):
			continue
		var wx: float = (int(w.tx) + 0.5) * TILE
		var wy: float = (int(w.ty) + 0.5) * TILE
		var dx: float = (wx - center.x) * float(facing)
		if dx < -10.0 or dx > reach + 22.0:
			continue
		if absf(wy - center.y) > reach * 0.8 + 26.0:
			continue
		_break_secret_wall(key, w)


func _break_secret_wall(key: String, w: Dictionary) -> void:
	w.hp = int(w.hp) - 1
	secret_walls_update_ref(w)
	if int(w.hp) > 0:
		fx.burst(Vector2((int(w.tx) + 0.5) * TILE, (int(w.ty) + 0.5) * TILE), 4, Color("#c9b898"), 100.0, 0.3, 200.0, 3.0)
		Sfx.play("shield_block", -5.0, 0.8)
		return
	w.broken = true
	grid[int(w.ty) * width + int(w.tx)] = LevelGen.VOID_ID
	if w.shape != null:
		w.shape.set_deferred("disabled", true)
	var c := Vector2((int(w.tx) + 0.5) * TILE, (int(w.ty) + 0.5) * TILE)
	fx.burst(c, 12, Color("#c9b898"), 190.0, 0.5, 300.0, 4.0, Vector2.ZERO, PI, true)
	fx.ring(c, 6.0, 48.0, Color("#ffd36b"), 0.3, 4.0, 0.85)
	Sfx.play("break", -2.0)
	add_camera_shake(4.0)
	# reveal hidden secrets in this section
	var sec: int = int(w.section)
	for ch in chests:
		if int(ch.section) == sec and not bool(ch.revealed):
			ch["revealed"] = true
			fx.popup(ch.pos + Vector2(0.0, -42.0), "Secret found!", Color("#ffd36b"), 18, 1.2)
	for lo in lore_items:
		if int(lo.section) == sec and not bool(lo.revealed):
			lo["revealed"] = true
	queue_redraw()


func secret_walls_update_ref(w: Dictionary) -> void:
	if w.has("ref"):
		w.ref["broken"] = bool(w.broken)


func _physics_process(delta: float) -> void:
	_t += delta
	_redraw_timer += delta
	_section_timer += delta
	_cull_timer += delta
	_toast_cd = maxf(_toast_cd - delta, 0.0)
	if dead or player == null:
		return
	# hazards: spikes / liquid tiles under the player's feet
	_hazard_cd = maxf(_hazard_cd - delta, 0.0)
	_check_player_hazard(delta)
	_check_break_platforms(delta)
	_tick_zones(delta)
	# out-of-world pit rescue
	if player.global_position.y > float(height) * TILE + 96.0:
		player_fell_in_pit(player)
		return
	# interactable prompt scan
	_scan_interaction()
	if Input.is_action_just_pressed("interact") and interact_prompt != "" and not get_tree().paused:
		_interact()
	# arena triggers
	_check_arena_triggers()
	# section streaming & events
	if _section_timer >= 0.12:
		_section_timer = 0.0
		_stream_sections(false)
		_check_events_proximity()
	if _cull_timer >= 0.4:
		_cull_timer = 0.0
		_cull_enemies()
	_tick_pickups(delta)


func _process(delta: float) -> void:
	_vis_t += delta
	if player == null:
		return
	# camera follow
	if camera != null and not dead:
		var look: float = float(player.facing) * 62.0
		var target: Vector2 = player.global_position + Vector2(look, -74.0)
		camera.position = target
		if backdrop != null:
			backdrop.set_cam(camera.get_screen_center_position() if camera.is_inside_tree() else target)
		_shake = maxf(_shake - 42.0 * delta, 0.0)
		if _shake > 0.05:
			camera.offset = Vector2(randf_range(-_shake, _shake), randf_range(-_shake, _shake))
		else:
			camera.offset = Vector2.ZERO
	# redraw when the view shifts or for animation frames (throttled)
	_redraw_timer += delta
	if _redraw_timer >= 0.09:
		_redraw_timer = 0.0
		var center: Vector2 = camera.get_screen_center_position()
		if center.distance_to(_last_cam) > 3.5 or true:
			_last_cam = center
			queue_redraw()
	# events guard completion
	_events_checked -= delta
	if _events_checked <= 0.0:
		_events_checked = 0.25
		_check_event_guards()
	_tick_fever(delta)


func _scan_interaction() -> void:
	var ppos: Vector2 = player.global_position
	var best_key := ""
	var best_prompt := ""
	var best_id: Dictionary = {}
	var best_d: float = 86.0
	if mode == "sanctuary":
		if portal_pos != Vector2.ZERO and absf(portal_pos.x - ppos.x) < 74.0 and absf(portal_pos.y - ppos.y) < 80.0:
			best_key = "portal"; best_prompt = "[E]  Journey to Elarion"; best_id = {"type": "portal"}
		if next_door_pos != Vector2.ZERO and absf(next_door_pos.x - ppos.x) < 98.0 and absf(next_door_pos.y - ppos.y) < 104.0:
			var next_rid: String = Profile.next_door_region()
			if next_rid != "":
				best_d = 30.0
				best_prompt = "[E]  Enter " + str(DB.region_theme(next_rid).name)
				best_id = {"type": "next_door"}
		for i in range(npcs.size()):
			var n: Dictionary = npcs[i]
			var d: float = absf(float(n.pos.x) - ppos.x)
			if d < 70.0 and absf(float(n.pos.y) - ppos.y) < 84.0 and d < best_d:
				best_d = d; best_key = "npc"; best_prompt = "[E]  Talk to " + str(n.name); best_id = {"type": "npc", "index": i}
	else:
		for i in range(chests.size()):
			var ch: Dictionary = chests[i]
			if bool(ch.opened) or not bool(ch.revealed):
				continue
			if absf(ch.pos.x - ppos.x) < 64.0 and absf(ch.pos.y - ppos.y) < 82.0:
				best_d = 40.0; best_prompt = "[E]  Open Chest"; best_id = {"type": "chest", "index": i}
		for i in range(checkpoints.size()):
			var cp: Dictionary = checkpoints[i]
			if bool(cp.active):
				continue
			if absf(cp.pos.x - ppos.x) < 68.0 and absf(cp.pos.y - ppos.y) < 84.0:
				best_d = 40.0; best_prompt = "[E]  Kindfire Checkpoint"; best_id = {"type": "checkpoint", "index": i}
		for i in range(lore_items.size()):
			var lo: Dictionary = lore_items[i]
			if bool(lo.read) or not bool(lo.revealed):
				continue
			if absf(lo.pos.x - ppos.x) < 66.0 and absf(lo.pos.y - ppos.y) < 86.0:
				best_d = 40.0; best_prompt = "[E]  Read Lore Tablet"; best_id = {"type": "lore", "index": i}
		for i in range(shrines.size()):
			var sh: Dictionary = shrines[i]
			if bool(sh.used):
				continue
			if absf(sh.pos.x - ppos.x) < 68.0 and absf(sh.pos.y - ppos.y) < 90.0:
				best_d = 40.0; best_prompt = "[E]  Pray at Shrine"; best_id = {"type": "shrine", "index": i}
		for i in range(events.size()):
			var ev: Dictionary = events[i]
			if bool(ev.done):
				continue
			if most_event_locked(ev):
				continue
			if absf(ev.pos.x - ppos.x) < 74.0 and absf(ev.pos.y - ppos.y) < 88.0:
				best_d = 40.0; best_prompt = "[E]  " + _event_prompt(ev); best_id = {"type": "event", "index": i}
		if exit_door_pos != Vector2.ZERO and absf(exit_door_pos.x - ppos.x) < 98.0 and absf(exit_door_pos.y - ppos.y) < 104.0:
			best_d = 10.0
			best_prompt = "[E]  Enter " + str(DB.region_theme(exit_door_next).name)
			best_id = {"type": "exit_door"}
		if heart_pos != Vector2.ZERO and absf(heart_pos.x - ppos.x) < 84.0 and absf(heart_pos.y - ppos.y) < 96.0 and not boss_active:
			best_d = 20.0; best_prompt = "[E]  Approach the Eternal Flame"; best_id = {"type": "heart"}
		if mirror_pos != Vector2.ZERO and absf(mirror_pos.x - ppos.x) < 84.0 and absf(mirror_pos.y - ppos.y) < 96.0 and not boss_active:
			best_d = 24.0; best_prompt = "[E]  Gaze into the Mirror Gate"; best_id = {"type": "mirror"}
	if best_id.is_empty():
		interact_prompt = ""
		interact_id = {}
	else:
		interact_prompt = best_prompt
		interact_id = best_id


func most_event_locked(ev: Dictionary) -> bool:
	if bool(ev.get("spawned", false)) and not bool(ev.get("merchant", false)):
		return true
	return false


func _event_prompt(ev: Dictionary) -> String:
	if bool(ev.get("merchant", false)):
		return "Trade with Vesper"
	var k: String = str(ev.kind)
	match k:
		"merchant_trapped": return "Free the Trapped Merchant"
		"mimic_chest": return "Open Chest"
		"cursed_altar": return "Touch the Cursed Altar"
		"elite_vault": return "Break the Reliquary Seal"
		"lost_knight": return "Talk to the Lost Knight"
		"weapon_shrine": return "Claim the Weapon"
		"corrupted_room": return "Cleanse the Corrupted Nest"
		"hidden_boss": return "Accept the Challenge"
		"secret_cache": return "Open the Hidden Cache"
		"hunter": return "Confront the Hunter"
	return "Interact"


func _interact() -> void:
	var t: String = str(interact_id.get("type", ""))
	var idx: int = int(interact_id.get("index", 0))
	match t:
		"portal":
			main.open_region_select()
		"next_door":
			_enter_next_door()
		"exit_door":
			_enter_exit_door()
		"npc":
			if idx >= 0 and idx < npcs.size():
				main.npc_talk(str(npcs[idx].id), false)
		"chest":
			_open_chest(idx)
		"checkpoint":
			_activate_checkpoint(idx)
		"lore":
			_read_lore(idx)
		"shrine":
			main.open_boon_choice(idx)
		"event":
			_event_interact(idx)
		"heart":
			_interact_heart()
		"mirror":
			_interact_mirror()


# ===========================================================================
# HAZARDS, ZONES, BREAKABLE PLATFORMS, PICKUPS
# ===========================================================================
func _check_player_hazard(_delta: float) -> void:
	var p = player
	if p == null or p.is_dead():
		return
	var tx: int = int(floor(p.global_position.x / TILE))
	# sample under both feet
	for off in [-6.0, 6.0]:
		var txx: int = int(floor((p.global_position.x + off) / TILE))
		var tyy: int = int(floor((p.global_position.y - 8.0) / TILE))
		var t: int = _tile_id(txx, tyy)
		if t == LevelGen.SPIKE or t == LevelGen.LIQUID:
			if _hazard_cd > 0.0:
				return
			var dmg: float = 8.0 + 2.5 * depth
			if t == LevelGen.LIQUID:
				if hazard_kind == "lava":
					dmg = 15.0 + 3.0 * depth
				elif hazard_kind == "poison":
					dmg = 6.0 + 1.5 * depth
				elif hazard_kind == "holywater":
					dmg = 9.0 + 2.0 * depth
				else:
					dmg = 8.0 + 2.0 * depth
			else:
				dmg = 8.0 + 2.2 * depth
			p.invuln = maxf(p.invuln, 0.0)
			var res: String = p.take_damage(dmg, p.global_position + Vector2(0.0, 10.0), {"hazard": true, "parryable": false, "element": hazard_element if t == LevelGen.LIQUID else "physical"})
			if res == "hit" or res == "dead":
				_hazard_cd = 0.55
				fx.burst(Vector2(p.global_position.x, p.global_position.y - 6.0), 5, hazard_color, 120.0, 0.35, 160.0, 3.0, Vector2(0.0, -0.6), 1.2)
			else:
				_hazard_cd = 0.12
			return


func _check_break_platforms(delta: float) -> void:
	if _break_plats.is_empty() or player == null:
		return
	var px: float = player.global_position.x
	var feet_y: float = player.global_position.y
	var on_floor: bool = absf(player.velocity.y) < 30.0
	# respawn timers & standing detection
	for key in _break_plats.keys():
		var bp: Dictionary = _break_plats[key]
		if bool(bp.broken):
			bp.timer = float(bp.timer) - delta
			if float(bp.timer) <= 0.0:
				bp.broken = false
				bp.crack = 0.0
				grid[int(bp.ty) * width + int(bp.tx)] = LevelGen.BREAK_PLAT
				if bp.shape != null:
					bp.shape.set_deferred("disabled", false)
				fx.burst(Vector2((int(bp.tx) + 0.5) * TILE, (int(bp.ty) + 0.5) * TILE), 4, Color("#c9a36a"), 80.0, 0.3, 120.0, 3.0)
			continue
		var ty: int = int(bp.ty)
		var bx: float = (int(bp.tx) + 0.5) * TILE
		var top_y: float = float(ty * TILE + 4.0)
		if absf(px - bx) < 22.0 and absf(feet_y - top_y) < 14.0 and player.velocity.y >= -20.0:
			bp.crack = float(bp.crack) + delta
			if Cfg.fx_level() > 0 and randf() < 0.3:
				fx.burst(Vector2(bx + randf_range(-10, 10), top_y + 4.0), 1, Color("#c9a36a"), 40.0, 0.3, 180.0, 3.0)
			if float(bp.crack) >= 0.52:
				bp.broken = true
				bp.timer = 4.2
				grid[ty * width + int(bp.tx)] = LevelGen.VOID_ID
				if bp.shape != null:
					bp.shape.set_deferred("disabled", true)
				fx.burst(Vector2(bx, top_y + 4.0), 10, Color("#c9a36a"), 150.0, 0.45, 300.0, 4.0, Vector2(0.0, -0.4), 1.4, true)
				Sfx.play("break", -6.0, 1.1)
		else:
			bp.crack = maxf(float(bp.crack) - delta * 0.6, 0.0)


func _tick_zones(delta: float) -> void:
	if zones.is_empty():
		return
	var keep: Array = []
	for z in zones:
		z.ttl = float(z.ttl) - delta
		if float(z.ttl) <= 0.0:
			continue
		z.tick = float(z.tick) - delta
		if float(z.tick) <= 0.0:
			z.tick = 0.32
			if player != null and not player.is_dead():
				var pc: Vector2 = player.global_position + Vector2(0.0, -10.0)
				if Vector2(player.global_position.x, player.global_position.y - 10.0).distance_to(z.pos) <= float(z.radius):
					var res: String = player.take_damage(float(z.dps), z.pos, {"hazard": false, "parryable": false, "element": "poison", "kind": "pool"})
					if res == "hit":
						pass
			if Cfg.fx_level() > 0 and randf() < 0.5:
				fx.burst(Vector2(z.pos.x + randf_range(-float(z.radius) * 0.6, float(z.radius) * 0.6), z.pos.y), 1, Color("#b6f26a"), 40.0, 0.5, -80.0, 3.0)
		keep.append(z)
	zones = keep


func _tick_pickups(_delta: float) -> void:
	pass  # pickups run their own physics


func on_pickup_collected(pick: Pickup, p) -> void:
	match pick.kind:
		"heal":
			p.heal(pick.value)
			fx.popup(p.global_position + Vector2(0.0, -72.0), "+%d HP" % int(round(pick.value)), Color("#a4ffcc"), 18, 0.8)
			Sfx.play("pickup", -5.0, 1.1)
		"soul":
			var gained: int = Profile.award_souls(pick.value, true)
			run_local.souls = int(run_local.souls) + gained
			fx.popup(p.global_position + Vector2(0.0, -72.0), "+%d" % gained, Color("#ffd98a"), 16, 0.7)
			Sfx.play("soul", -9.0, 1.2)
		"banner":
			if Profile.quest_knight == 1:
				Profile.collect_banner()
				fx.popup(p.global_position + Vector2(0.0, -86.0), "Banner of the Lost Knight recovered", Color("#ffe6a8"), 20, 1.4)
				Sfx.play("quest", -2.0)
				if main != null:
					main.show_toast("Return to Ser Carrow to complete the quest.")
		"essence":
			Profile.add_essence()
			run_local.souls = int(run_local.souls) + 1
			fx.popup(p.global_position + Vector2(0.0, -80.0), "Ash Essence +1  (Max HP +8 permanently)", Color("#bfe9ff"), 20, 1.4)
			Sfx.play("quest", -3.0, 1.1)


# ===========================================================================
# STREAMING / SECTIONS / CULLING
# ===========================================================================
func _section_at_x(wx: float) -> int:
	var tx: float = wx / TILE
	for s in gen.sections:
		if tx >= float(s.x0) - 2.0 and tx <= float(s.x1) + 2.0:
			return int(s.index)
	return -1


func _stream_sections(force_all: bool) -> void:
	if player == null:
		return
	var psec: int = _section_at_x(player.global_position.x)
	if psec < 0:
		psec = current_section
	if psec != current_section:
		current_section = psec
		section_changed.emit(current_section)
	# explored
	for s in gen.sections:
		var si: int = int(s.index)
		if explored.has(si):
			continue
		var x0: float = float(int(s.x0) * TILE) - 40.0
		var x1: float = float((int(s.x1) + 1) * TILE) + 40.0
		if player.global_position.x >= x0 and player.global_position.x <= x1:
			explored[si] = true
			section_changed.emit(si)
	# spawn enemies of sections within one room of the player
	for i in range(gen_enemies.size()):
		var ed: Dictionary = gen_enemies[i]
		if bool(ed.dead) or bool(ed.spawned):
			continue
		var si2: int = int(ed.section)
		if force_all or absi(si2 - current_section) <= 1 or si2 == 0:
			_spawn_descriptor(i)


func _spawn_descriptor(i: int) -> void:
	var ed: Dictionary = gen_enemies[i]
	ed.spawned = true
	var e: Enemy = spawn_enemy(str(ed.id), ed.pos + Vector2(0.0, -2.0), {"elite": bool(ed.elite), "uid": i})
	ed.node = e


func _cull_enemies() -> void:
	if player == null:
		return
	var ppos: Vector2 = player.global_position
	for e in enemies:
		if not is_instance_valid(e) or e.is_boss:
			continue
		var d: float = e.position.distance_to(ppos)
		if d > 1750.0:
			if e.is_physics_processing():
				e.set_physics_process(false)
				e.visible = false
		else:
			if not e.is_physics_processing() and e.alive:
				e.set_physics_process(true)
				e.visible = true


func _physics_summon_cleanup() -> void:
	pass


func kill_summons_of(owner_obj) -> void:
	for e in enemies.duplicate():
		if not is_instance_valid(e) or e.is_boss:
			continue
		if e.summoner_owner == owner_obj and e.alive:
			e.alive = false
			e.hp = 0.0
			fx.burst(e.get_center(), 10, Color("#b18cff"), 170.0, 0.5, 100.0, 4.0, Vector2.ZERO, PI, true)
			e.queue_free()


# ===========================================================================
# CHESTS / LOOT
# ===========================================================================
func _open_chest(idx: int) -> void:
	if idx < 0 or idx >= chests.size():
		return
	var ch: Dictionary = chests[idx]
	if bool(ch.opened):
		return
	ch.opened = true
	run_local.chests = int(run_local.chests) + 1
	Profile.stats.chests = int(Profile.stats.get("chests", 0)) + 1
	Sfx.play("chest_open", -2.0)
	var c: Vector2 = ch.pos + Vector2(0.0, -18.0)
	fx.ring(c, 8.0, 70.0, Color("#ffd36b"), 0.35, 4.0, 0.9)
	fx.burst(c, 14, Color("#ffd36b"), 190.0, 0.5, 120.0, 4.0, Vector2.ZERO, PI, true)
	fx.popup(c + Vector2(0.0, -34.0), "Chest opened", Color("#ffe6a8"), 16, 0.8)
	# 50% chance for a health potion on every chest (independent of the main drop)
	var potion_note: String = ""
	if _chest_potion_roll():
		var max_flasks: int = Profile.max_flasks()
		if int(Profile.run.get("flasks_left", 0)) < max_flasks:
			Profile.run.flasks_left = int(Profile.run.flasks_left) + 1
			potion_note = "Health Potion found: +1 flask charge."
		else:
			player.heal(player.max_hp * 0.22)
			potion_note = "Health Potion found: flasks were full, healed %d HP." % int(round(player.max_hp * 0.22))
		Sfx.play("heal", -2.0)
		fx.popup(c + Vector2(0.0, -54.0), "Health Potion!", Color("#ff9aa2"), 17, 1.1)
	# contents
	var roll: float = _rng.randf()
	if roll < 0.58:
		var base: String = DB.pick_loot_base({"unlocked_weapons": Profile.unlocked_weapons}, _rng, depth)
		var luck: float = float(Profile.run_stats().luck) + (0.12 if bool(ch.get("bonus", false)) or bool(ch.get("secret", false)) else 0.0)
		var rarity_min: int = 1 if (bool(ch.get("bonus", false)) or bool(ch.get("secret", false))) else 0
		var rar: int = DB.roll_rarity(_rng, depth, luck, rarity_min)
		var inst: Dictionary = DB.roll_weapon_instance(base, depth, luck, _rng, rar, 0)
		ch["_loot"] = inst
		main.open_loot_choice(inst, idx, "Chest Find", potion_note)
	elif roll < 0.8:
		var amount: int = Profile.award_souls(26.0 + 19.0 * depth, true)
		run_local.souls = int(run_local.souls) + amount
		main.show_toast("Found %d souls." % amount + ("  " + potion_note if potion_note != "" else ""))
		Sfx.play("soul", -3.0)
		fx.popup(c + Vector2(0.0, -30.0), "+%d souls" % amount, Color("#ffd98a"), 18, 1.0)
	else:
		player.heal(player.max_hp * 0.22)
		Profile.run.flasks_left = mini(int(Profile.run.flasks_left) + 1, Profile.max_flasks())
		main.show_toast("A warm ember: healed and regained a flask charge." + ("  " + potion_note if potion_note != "" else ""))
		Sfx.play("heal", -2.0)
	Profile.save_profile()
	queue_redraw()


func _chest_potion_roll() -> bool:
	return _rng.randf() < 0.5


func open_loot_choice_response(idx: int, action: String) -> void:
	# called by the UI: action = active | offhand | salvage
	var inst = null
	var is_event: bool = idx <= -2
	var ev_idx: int = -idx - 2 if is_event else -1
	if is_event:
		inst = _loot_events.get(ev_idx, null)
	else:
		if idx >= 0 and idx < chests.size():
			inst = chests[idx].get("_loot", null)
	if inst == null or not (inst is Dictionary):
		return
	var inst_d: Dictionary = inst
	var msg: String = ""
	match action:
		"active":
			Profile.add_weapon_to_run(inst_d, true)
			msg = "%s equipped." % DB.item_display_name(inst_d)
		"offhand":
			Profile.add_weapon_to_run(inst_d, false)
			msg = "%s placed in slot B." % DB.item_display_name(inst_d)
		_:
			var souls: int = Profile.award_souls(32.0 + 15.0 * float(int(inst_d.rarity)), true)
			run_local.souls = int(run_local.souls) + souls
			msg = "Salvaged for %d souls." % souls
	Sfx.play("equip", -3.0)
	main.show_toast(msg)
	if is_event and ev_idx >= 0 and ev_idx < events.size():
		events[ev_idx].done = true
		lore_reveal_noop()
	Profile.save_profile()
	queue_redraw()


func lore_reveal_noop() -> void:
	pass


# ===========================================================================
# CHECKPOINTS / LORE / SHRINES / EVENTS
# ===========================================================================
func _activate_checkpoint(idx: int) -> void:
	if idx < 0 or idx >= checkpoints.size():
		return
	var cp: Dictionary = checkpoints[idx]
	if bool(cp.active):
		return
	cp.active = true
	last_checkpoint_pos = cp.pos
	last_checkpoint_idx = idx
	player.heal(player.max_hp * 0.35)
	Profile.run.flasks_left = mini(int(Profile.run.flasks_left) + 1, Profile.max_flasks())
	Profile.save_profile()
	fx.ring(cp.pos + Vector2(0.0, -18.0), 8.0, 110.0, Color("#ffd36b"), 0.5, 5.0, 0.95)
	fx.burst(cp.pos + Vector2(0.0, -24.0), 16, Color("#ffd36b"), 160.0, 0.6, -60.0, 4.0, Vector2(0.0, -1.0), 1.0, true)
	fx.popup(cp.pos + Vector2(0.0, -66.0), "Checkpoint kindled", Color("#ffe6a8"), 20, 1.1)
	Sfx.play("checkpoint", -1.0)
	main.show_toast("Checkpoint kindled. You can now fast-travel here from the map.")
	checkpoint_activated.emit(idx)
	queue_redraw()


func _read_lore(idx: int) -> void:
	if idx < 0 or idx >= lore_items.size():
		return
	var lo: Dictionary = lore_items[idx]
	lo.read = true
	var lid: String = str(lo.lore_id)
	var is_new: bool = Profile.learn_lore(lid)
	fx.burst(lo.pos + Vector2(0.0, -22.0), 10, Color("#bfe9ff"), 130.0, 0.5, -40.0, 4.0, Vector2(0.0, -1.0), 1.0, true)
	Sfx.play("lore", -2.0)
	queue_redraw()
	main.open_lore(lid, is_new)


func apply_shrine_boon(idx: int, boon_id: String) -> void:
	if idx < 0 or idx >= shrines.size():
		return
	var sh: Dictionary = shrines[idx]
	if bool(sh.used):
		return
	sh.used = true
	var old: String = Profile.add_or_replace_boon(boon_id)
	player.heal(player.max_hp * 0.22)
	Profile.save_profile()
	player.refresh_stats()
	var bn: String = str(DB.boon_by_id(boon_id).get("name", boon_id))
	fx.ring(sh.pos + Vector2(0.0, -20.0), 8.0, 110.0, Color("#ffd36b"), 0.5, 5.0, 0.95)
	fx.popup(sh.pos + Vector2(0.0, -70.0), "Boon: " + bn, Color("#ffe6a8"), 20, 1.3)
	Sfx.play("reward", -3.0)
	var msg := "Shrine blessing gained: " + bn
	if old != "":
		msg += " (replaced %s)" % str(DB.boon_by_id(old).get("name", old))
	main.show_toast(msg)
	queue_redraw()


func _event_interact(idx: int) -> void:
	if idx < 0 or idx >= events.size():
		return
	var ev: Dictionary = events[idx]
	if bool(ev.done):
		return
	if bool(ev.get("merchant", false)):
		main.open_merchant()
		return
	var kind: String = str(ev.kind)
	match kind:
		"merchant_trapped":
			main.open_event_modal(idx, "The Trapped Merchant", "Vesper rattles the iron cage. \"About time! Three of the Regent's leftovers have the key. Put them down and I'll make it worth your while.\"", "Break the cage", "")
		"mimic_chest":
			ev.done = true
			Sfx.play("enemy_telegraph", -3.0, 0.7)
			fx.popup(ev.pos + Vector2(0.0, -50.0), "MIMIC!", Color("#ff9a5a"), 22, 1.0)
			var e: Enemy = spawn_enemy("mimic_chest", ev.pos + Vector2(34.0, -2.0), {"hidden": false})
			e.aggro = true
			e.state = "chase"
			fx.burst(ev.pos + Vector2(0.0, -20.0), 12, Color("#ffd86a"), 170.0, 0.45, 120.0, 4.0, Vector2.ZERO, PI, true)
		"cursed_altar":
			main.open_event_modal(idx, "The Cursed Altar", "A black stone hums with stolen warmth. Accepting its bargain will grant a random Ash Boon, but sear 18 health from your body.", "Accept the curse", "Refuse")
		"elite_vault":
			main.open_event_modal(idx, "Sealed Reliquary", "A heavy chest bound in warding chains. Breaking the seal will wake the guardian bound to it — and its hoard.", "Break the seal", "Leave it")
		"lost_knight":
			ev.done = true
			Profile.knight_met_field = true
			main.npc_talk("carrow", true)
		"weapon_shrine":
			var base: String = DB.pick_loot_base({"unlocked_weapons": Profile.unlocked_weapons}, _rng, depth)
			var inst: Dictionary = Profile.new_weapon(base, -1, depth + 0.8, 0)
			_loot_events[idx] = inst
			main.open_loot_choice(inst, -2 - idx, "Weapon Shrine")
		"corrupted_room":
			main.open_event_modal(idx, "Corrupted Nest", "Blighted husks twitch in the dark, feeding on something warm. Clear them out and take what they guard.", "Cleanse the nest", "")
		"hidden_boss":
			main.open_event_modal(idx, "The Challenger's Mark", "A warrior's sigil burns on the stone. Accepting summons a champion who will not stop until one of you falls.", "Accept the challenge", "Walk away")
		"secret_cache":
			main.open_event_modal(idx, "Hidden Cache", "A hatch beneath the rubble, untouched since the Shattering. Something glints inside.", "Open it", "")
		"hunter":
			main.open_event_modal(idx, "The Hunter's Sign", "Fresh claw marks and a trail of black ichor. Whatever made them already knows you are here.", "Ready your weapon", "")


func on_event_choice(idx: int, accepted: bool) -> void:
	if idx < 0 or idx >= events.size():
		return
	var ev: Dictionary = events[idx]
	var kind: String = str(ev.kind)
	match kind:
		"merchant_trapped":
			if not accepted:
				return
			ev.spawned = true
			_profile_event_spawn_guards(ev, 3, false)
			Sfx.play("gate", -4.0, 0.8)
			fx.popup(ev.pos + Vector2(0.0, -64.0), "Ambush!", Color("#ff9a5a"), 20, 1.0)
		"cursed_altar":
			ev.done = true
			if accepted:
				var avail: Array = []
				for b in DB.BOONS:
					if not b.id in Profile.run.boons:
						avail.append(b.id)
				if avail.is_empty():
					avail.append("wrath")
				var bid: String = str(avail[_rng.randi_range(0, avail.size() - 1)])
				Profile.add_or_replace_boon(bid)
				player.hp = maxf(1.0, player.hp - 18.0)
				player.emit_signal("hp_changed", player.hp, player.max_hp)
				player.refresh_stats()
				fx.popup(ev.pos + Vector2(0.0, -66.0), "Boon: " + str(DB.boon_by_id(bid).name), Color("#ffb0a0"), 20, 1.2)
				fx.burst(ev.pos + Vector2(0.0, -24.0), 16, Color("#b18cff"), 170.0, 0.6, 0.0, 4.0, Vector2.ZERO, PI, true)
				Sfx.play("reward", -4.0, 0.85)
			else:
				fx.popup(ev.pos + Vector2(0.0, -54.0), "The altar falls silent", Color("#9aa4b8"), 16, 0.9)
		"elite_vault":
			if not accepted:
				ev.done = true
				return
			ev.spawned = true
			_profile_event_spawn_guards(ev, 1, true)
			fx.popup(ev.pos + Vector2(0.0, -64.0), "The seal breaks!", Color("#ff9a5a"), 20, 1.0)
		"corrupted_room":
			if not accepted:
				return
			ev.spawned = true
			_profile_event_spawn_guards(ev, 4, false)
			fx.popup(ev.pos + Vector2(0.0, -64.0), "The nest stirs!", Color("#8de04a"), 20, 1.0)
		"hidden_boss":
			if not accepted:
				ev.done = true
				return
			ev.spawned = true
			_profile_event_spawn_guards(ev, 1, true)
			fx.popup(ev.pos + Vector2(0.0, -64.0), "A champion answers!", Color("#ffd36b"), 20, 1.1)
		"secret_cache":
			if not accepted:
				return
			ev.done = true
			var amount: int = Profile.award_souls(38.0 + 12.0 * depth, true)
			run_local.souls = int(run_local.souls) + amount
			var base: String = DB.pick_loot_base({"unlocked_weapons": Profile.unlocked_weapons}, _rng, depth)
			var inst: Dictionary = DB.roll_weapon_instance(base, depth + 0.5, float(Profile.run_stats().luck) + 0.2, _rng, DB.roll_rarity(_rng, depth, 0.2, 2), 0)
			_loot_events[idx] = inst
			main.show_toast("The cache holds %d souls and a weapon." % amount)
			main.open_loot_choice(inst, -2 - idx, "Hidden Cache")
		"hunter":
			ev.spawned = true
			_profile_event_spawn_guards(ev, 1, true)
			Sfx.play("boss_roar", -6.0, 1.2)
			fx.popup(ev.pos + Vector2(0.0, -64.0), "Hunted!", Color("#ff5a6e"), 20, 1.0)


func _profile_event_spawn_guards(ev: Dictionary, count: int, elite_focus: bool) -> void:
	var guards: Array = ev.guards
	guards.clear()
	var pos: Vector2 = ev.pos
	var kind: String = str(ev.kind)
	for i in range(count):
		var side: float = -1.0 if i % 2 == 0 else 1.0
		var offx: float = side * (70.0 + 34.0 * float(i))
		var gpos: Vector2 = Vector2(clampf(pos.x + offx, 60.0, float(width * TILE) - 60.0), pos.y)
		# keep them on the local floor if possible
		if not is_solid_px(gpos.x, gpos.y + 12.0):
			gpos = pos + Vector2(side * 44.0, 0.0)
		var eid: String = ""
		var is_elite: bool = false
		if kind == "elite_vault" or kind == "hidden_boss":
			eid = str(elite_pool[_rng.randi_range(0, elite_pool.size() - 1)])
			is_elite = true
		elif kind == "hunter":
			if roster_region == "ashen_citadel":
				eid = "void_assassin"
			elif roster_region == "hollow_mines":
				eid = "burrowing_worm"
			elif roster_region == "cursed_forest":
				eid = "phantom_wolf"
			elif roster_region == "sunken_cathedral":
				eid = "corrupted_paladin"
			elif roster_region == "sundered_heaven":
				eid = "corrupted_paladin"
			elif roster_region == "devils_maw":
				eid = "void_assassin"
			elif roster_region == "throne_of_ruin":
				eid = "corrupted_guardian"
			else:
				eid = "rust_knight"
			is_elite = true
		elif kind == "corrupted_room":
			if i == 0:
				eid = str(elite_pool[_rng.randi_range(0, elite_pool.size() - 1)])
				is_elite = true
			elif i % 2 == 1:
				eid = str(ranged_pool[_rng.randi_range(0, ranged_pool.size() - 1)])
			else:
				eid = str(normal_pool[_rng.randi_range(0, normal_pool.size() - 1)])
		else:
			if i % 2 == 1 and not ranged_pool.is_empty():
				eid = str(ranged_pool[_rng.randi_range(0, ranged_pool.size() - 1)])
			else:
				eid = str(normal_pool[_rng.randi_range(0, normal_pool.size() - 1)])
		if elite_focus and kind == "elite_vault":
			eid = str(elite_pool[_rng.randi_range(0, elite_pool.size() - 1)])
		var e: Enemy = spawn_enemy(eid, gpos + Vector2(0.0, -2.0), {"elite": is_elite})
		if e != null:
			e.aggro = true
			guards.append(e)
	ev["guards"] = guards
	queue_redraw()


func _check_events_proximity() -> void:
	if events.is_empty() or player == null or boss_active:
		return
	for i in range(events.size()):
		var ev: Dictionary = events[i]
		if bool(ev.done) or bool(ev.spawned) or bool(ev.get("asked", false)):
			continue
		if str(ev.kind) in ["corrupted_room"] and absf(ev.pos.x - player.global_position.x) < 300.0 and absf(ev.pos.y - player.global_position.y) < 120.0:
			# the corrupted nest bursts open when approached
			main.open_event_modal(i, "Corrupted Nest", "Blighted husks spill out of the dark, feeding on something warm. Clear them out and take what they guard.", "Cleanse the nest", "")


func _check_event_guards() -> void:
	for idx in range(events.size()):
		var ev: Dictionary = events[idx]
		if bool(ev.done):
			continue
		if not bool(ev.spawned):
			continue
		if bool(ev.merchant):
			continue
		var guards: Array = ev.guards
		var any_alive := false
		for g in guards:
			if is_instance_valid(g) and g.alive:
				any_alive = true
				break
		if not any_alive and not guards.is_empty():
			if str(ev.kind) == "merchant_trapped":
				ev.merchant = true
				ev.spawned = false
				main.show_toast("Vesper is free. Talk to her to trade.")
				fx.popup(ev.pos + Vector2(0.0, -64.0), "Vesper is free!", Color("#ffd98a"), 20, 1.3)
				Sfx.play("quest", -4.0)
				if not Profile.has_boon("greed"):
					pass
			else:
				ev.done = true
				var bonus_pos: Vector2 = ev.pos
				_add_bonus_chest(bonus_pos, int(ev.section))
				fx.popup(bonus_pos + Vector2(0.0, -56.0), "The guardians fall. A reward remains.", Color("#ffd36b"), 18, 1.3)
				Sfx.play("reward", -4.0)
			queue_redraw()


func _add_bonus_chest(pos: Vector2, section: int) -> void:
	chests.append({"pos": pos, "section": section, "opened": false, "secret": false, "bonus": true, "revealed": true})
	queue_redraw()


# ===========================================================================
# ARENAS & BOSSES
# ===========================================================================
func _check_arena_triggers() -> void:
	if boss_active or dead:
		return
	for i in range(arenas.size()):
		var a: Dictionary = arenas[i]
		if bool(a.defeated) or bool(a.started) or bool(a.get("hidden", false)):
			continue
		if player.global_position.x >= float(a.trigger_x) and absf(player.global_position.y - float(a.floor_y)) < 190.0:
			start_boss_arena(i)
			return


func start_boss_arena(idx: int) -> void:
	if idx < 0 or idx >= arenas.size() or boss_active:
		return
	var a: Dictionary = arenas[idx]
	if bool(a.defeated):
		return
	a.started = true
	boss_arena = a
	boss_active = true
	_set_gates(true, float(a.gate_l), float(a.gate_r), float(a.floor_y))
	var bid: String = str(a.boss_id)
	var b := Boss.new()
	b.setup(bid, self, a.spawn_pos, {"arena": a.arena})
	add_child(b)
	b.global_position = a.spawn_pos
	b.set_arena(a.arena)
	b.main = main
	boss = b
	Sfx.play_music(str(DB.boss(bid).music), 0.45)
	interact_prompt = ""
	run_local["arena_index"] = idx
	queue_redraw()


func on_boss_killed(b, info: Dictionary) -> void:
	if b == null:
		return
	boss_active = false
	_set_gates(false)
	var bid: String = str(b.boss_id)
	if boss_arena is Dictionary and not boss_arena.is_empty():
		boss_arena.defeated = true
		boss_arena.started = true
		boss_arena["info"] = info
	run_local.bosses = int(run_local.bosses) + 1
	bosses_defeated.append(bid)
	# rewards
	var bd: Dictionary = DB.boss(bid)
	var first: bool = Profile.first_boss_kill(bid)
	Profile.mark_boss_defeated(bid)
	var first_bonus: Dictionary = {}
	if first:
		first_bonus = Profile.unlock_first_clear_bonuses(bid)
	var essence_gain: int = 1
	Profile.add_essence()
	var souls_gain: int = 0
	if not first:
		souls_gain = Profile.award_souls(float(bd.get("first_souls", 80)) * 0.6, false)
	# randomized weapon from the boss pool
	var pool: Array = bd.get("pool", ["iron_verdict"])
	var base: String = str(pool[_rng.randi_range(0, pool.size() - 1)])
	var d6: float = depth + 2.0
	var luck_b: float = float(Profile.run_stats().luck) + 0.25
	var min_tier: int = 3 + (1 if first else 0)
	var rar: int = DB.roll_rarity(_rng, d6, luck_b, min_tier)
	var inst: Dictionary = DB.roll_weapon_instance(base, d6, luck_b, _rng, rar, 0)
	Profile.unlock_weapon(base)
	var replaced: Dictionary = Profile.add_weapon_to_run(inst, true)
	# extra randomized bonus roll
	var extra_kind: String = ""
	var extra_text: String = ""
	var eroll: float = _rng.randf()
	if eroll < 0.22:
		var locked_sk: Array = Profile.locked_skins()
		if not locked_sk.is_empty():
			var sk: String = str(locked_sk[_rng.randi_range(0, locked_sk.size() - 1)])
			if Profile.unlock_skin(sk):
				extra_kind = "skin"; extra_text = "New weapon skin unlocked: " + str(DB.skin_by_id(sk).name)
	if extra_kind == "" and eroll < 0.42:
		var locked_ar: Array = Profile.locked_armor_sets()
		if not locked_ar.is_empty():
			var aset: String = str(locked_ar[_rng.randi_range(0, locked_ar.size() - 1)])
			if Profile.unlock_armor_set(aset):
				extra_kind = "armor"; extra_text = "New armor set unlocked: " + str(DB.armor_set(aset).name)
	if extra_kind == "" and eroll < 0.6:
		var avail: Array = []
		for bn in DB.BOONS:
			if not bn.id in Profile.run.boons:
				avail.append(bn.id)
		if not avail.is_empty():
			var bid2: String = str(avail[_rng.randi_range(0, avail.size() - 1)])
			Profile.add_or_replace_boon(bid2)
			extra_kind = "boon"; extra_text = "Boss boon: " + str(DB.boon_by_id(bid2).name)
	if extra_kind == "" and eroll < 0.78:
		var extra_souls: int = Profile.award_souls(60.0 + 25.0 * depth, false)
		extra_kind = "souls"; extra_text = "Refined souls: +%d" % extra_souls
	if extra_kind == "":
		if Profile.unlock_armor_set("hollow"):
			extra_kind = "armor"; extra_text = "New armor set unlocked: Hollow Saint (or a rare cache if already owned)"
		else:
			var s2: int = Profile.award_souls(50.0, false)
			extra_kind = "souls"; extra_text = "Refined souls: +%d" % s2
	Profile.save_profile()
	# boss-soul record on the run
	var souls_list: Array = Profile.run.get("boss_souls", [])
	souls_list.append(str(bd.get("soul_name", "Boss Soul")))
	Profile.run["boss_souls"] = souls_list
	Profile.save_profile()
	var reward := {
		"boss_id": bid, "boss_name": str(bd.name), "title": str(bd.title), "first": first,
		"first_bonus": first_bonus, "soul_name": str(bd.get("soul_name", "Boss Soul")),
		"weapon": inst, "replaced": replaced, "essence": essence_gain, "souls": souls_gain,
		"extra_kind": extra_kind, "extra_text": extra_text, "lore": DB.boss_lore_id(bid),
	}
	if main != null:
		main.on_boss_defeated(self, b, reward)
	# soft audio return to exploration after the death sting
	await get_tree().create_timer(2.6, true, false, true).timeout
	if is_instance_valid(self) and mode == "cinderheart" and not dead:
		if Sfx.current_music() != "sanctuary":
			Sfx.play_music("region5", 1.4)


func on_boss_reward_continue(boss_id: String) -> void:
	if mode == "region":
		# the shining door at the end of the level always leads back to the Sanctuary; after a
		# guardian falls, remind the player where it stands (in the antechamber before the arena)
		if exit_door_pos == Vector2.ZERO or exit_door_next == "":
			if main != null:
				main.finish_run_to_sanctuary("victory")
			return
		if main != null:
			var nname: String = str(DB.region_theme(exit_door_next).name)
			main.show_toast("Guardian slain. Walk back to the shining door before the arena and press [E] to return to the Sanctuary — its twin on the right leads to %s." % nname, 5.0)
		return
	if mode == "cinderheart":
		if boss_id == "shattered_soul":
			shattered_defeated = true
			fx.popup(player.global_position + Vector2(0.0, -80.0), "The mirror is silent. The Flame awaits.", Color("#bfe9ff"), 20, 1.6)
		else:
			fx.popup(player.global_position + Vector2(0.0, -80.0), "The way forward opens.", Color("#ffe6a8"), 18, 1.3)
		queue_redraw()


func _enter_exit_door() -> void:
	if mode != "region" or exit_door_pos == Vector2.ZERO:
		return
	interact_prompt = ""
	interact_id = {}
	Sfx.play("gate", -2.0)
	if main != null:
		main.on_exit_door_entered(exit_door_next)


func _enter_next_door() -> void:
	if mode != "sanctuary":
		return
	var rid: String = Profile.next_door_region()
	if rid == "":
		return
	interact_prompt = ""
	interact_id = {}
	Sfx.play("gate", -2.0)
	if main != null:
		main.on_next_door_entered(rid)


func _interact_mirror() -> void:
	if cinder and mode == "cinderheart":
		if shattered_defeated:
			main.show_toast("The mirror is silent now.")
			return
		if not Profile.all_major_lore():
			Sfx.play_ui("denied")
			main.show_toast("The mirror is clouded. Only one who has found all %d major lore fragments can see through it. (%d/%d)" % [DB.major_lore_total(), Profile.major_lore_count(), DB.major_lore_total()])
			return
		# find hidden arena
		for i in range(arenas.size()):
			var a: Dictionary = arenas[i]
			if bool(a.get("hidden", false)) and not bool(a.defeated):
				start_boss_arena(i)
				return


func _interact_heart() -> void:
	if not cinder:
		return
	if arenas.size() < 2 or not bool(arenas[0].defeated) or not bool(arenas[1].defeated):
		Sfx.play_ui("denied")
		main.show_toast("The two guardians still bar the Flame.")
		return
	main.open_ending_choice()


func get_ending_options() -> Array:
	var out: Array = []
	for eid in DB.ending_order():
		var e: Dictionary = DB.ENDINGS[eid]
		var locked: bool = false
		var reason: String = ""
		if eid == "truth":
			if not Profile.all_major_lore():
				locked = true
				reason = "Requires all %d major lore fragments (%d/%d)" % [DB.major_lore_total(), Profile.major_lore_count(), DB.major_lore_total()]
			elif not shattered_defeated:
				locked = true
				reason = "Requires defeating the hidden boss behind the Mirror Gate"
		out.append({"id": eid, "title": str(e.get("title", eid)), "subtitle": str(e.get("subtitle", "")), "text": str(e.get("text", "")), "color": e.get("color", Color("#ffd36b")), "locked": locked, "reason": reason})
	return out


# ===========================================================================
# EMBER FEVER (kill-chain reward loop)
# ===========================================================================
func fever_window_seconds() -> float:
	return 4.5 + 1.0 * float(int(Profile.upgrades.get("fever", 0)))


func _tick_fever(delta: float) -> void:
	fever_flash = maxf(fever_flash - delta, 0.0)
	if fever_timer > 0.0 and not dead:
		fever_timer = maxf(fever_timer - delta, 0.0)
		if fever_timer <= 0.0:
			if fever >= 5 and player != null and is_instance_valid(player):
				fx.popup(player.global_position + Vector2(0.0, -86.0), "Ember Fever faded — chain x%d" % fever, Color("#ffb066"), 14, 0.9)
			fever = 0


# ===========================================================================
# ON ENEMY KILLED
# ===========================================================================
func on_enemy_killed(enemy, info: Dictionary) -> void:
	if enemy == null:
		return
	run_local.kills = int(run_local.kills) + 1
	Profile.stats.kills = int(Profile.stats.get("kills", 0)) + 1
	var data: Dictionary = enemy.data if enemy.get("data") != null else {}
	var base_souls: float = float(data.get("souls", 8))
	var is_elite: bool = bool(enemy.elite) if enemy.get("elite") != null else false
	var summoner = enemy.summoner_owner if enemy.get("summoner_owner") != null else null
	var uid: int = int(enemy.spawn_uid) if enemy.get("spawn_uid") != null else -1
	var raw: float = base_souls * (2.3 if is_elite else 1.0)
	if summoner != null:
		raw *= 0.4
	# Ember Fever: rapid kills build a chain that boosts soul gain and detonates milestones
	var fever_rank: int = int(Profile.upgrades.get("fever", 0))
	var chain_bonus: float = 1.0
	if summoner == null:
		fever += 1
		fever_timer = fever_window_seconds()
		fever_flash = 0.4
		if fever > fever_best:
			fever_best = fever
		if fever > int(Profile.stats.get("best_fever", 0)):
			Profile.stats["best_fever"] = fever
		chain_bonus = 1.0 + float(mini(fever, 25)) * (0.045 + 0.01 * float(fever_rank))
	raw *= chain_bonus
	var gained: int = Profile.award_souls(raw, true)
	run_local.souls = int(run_local.souls) + gained
	var c: Vector2 = enemy.position + Vector2(0.0, -enemy.hurt_height * 0.5)
	if summoner == null and uid >= 0 and uid < gen_enemies.size():
		gen_enemies[uid].dead = true
		gen_enemies[uid].node = null
	# drops & bonus chests
	if summoner == null:
		if is_elite:
			_add_bonus_chest(enemy.position, current_section)
			Sfx.play("reward", -6.0, 1.1)
		else:
			var roll: float = randf()
			var heal_cut: float = 0.10 + 0.003 * float(mini(fever, 25))
			var soul_cut: float = heal_cut + 0.16 + 0.004 * float(mini(fever, 25))
			if roll < heal_cut:
				_spawn_pickup("heal", c + Vector2(0.0, -10.0), 14.0 + depth * 2.0)
			elif roll < soul_cut:
				_spawn_pickup("soul", c + Vector2(0.0, -10.0), 10.0 + depth * 2.5)
		if summoner == null and fever >= 5 and fever % 5 == 0:
			var bonus: int = int(round((14.0 + 7.0 * depth) * (1.0 + 0.08 * float(fever_rank)) * (1.0 + 0.3 * float(mini(fever / 5, 4)))))
			var gained_b: int = Profile.award_souls(float(bonus), false)
			run_local.souls = int(run_local.souls) + gained_b
			fever_flash = 0.8
			var fcol: Color = Color("#ffb066") if fever < 15 else Color("#9eeeff")
			fx.popup(c + Vector2(0.0, -40.0), "EMBER FEVER x%d   +%d souls" % [fever, gained_b], fcol, 18, 1.2)
			fx.ring(c, 12.0, 96.0, fcol, 0.45, 5.0, 0.9)
			fx.burst(c, 12, fcol, 185.0, 0.5, 30.0, 4.0, Vector2.UP, PI * 0.85, true)
			Sfx.play("reward", -8.0, 1.12 + 0.025 * float(mini(fever, 20)))
			if player != null and is_instance_valid(player) and player.hp < player.max_hp:
				player.heal(4.0 + float(mini(fever / 5, 4)))
			_spawn_pickup("soul", c + Vector2(0.0, -6.0), 6.0 + depth * 2.0 + float(fever) * 0.5)
	# small soul feedback
	if Cfg.damage_numbers and gained > 0 and randf() < 0.6:
		fx.popup(c + Vector2(0.0, -18.0), "+%d" % gained, Color("#ffd98a"), 14, 0.6)
	Sfx.play_var("soul", 1.1, 1.3, -14.0)
	# event guards references are checked in _check_event_guards
	# profile signals
	Profile.profile_changed.emit()
	queue_redraw()


func _spawn_pickup(kind: String, pos: Vector2, value: float) -> Pickup:
	var p := Pickup.new()
	p.setup(kind, pos, value, self)
	add_child(p)
	pickups.append(p)
	return p


func spawn_banner_pickup(pos: Vector2) -> void:
	var p := Pickup.new()
	p.setup("banner", pos, 0.0, self)
	add_child(p)
	pickups.append(p)


# ===========================================================================
# MAP / FAST TRAVEL
# ===========================================================================
func fast_travel_to_checkpoint(cp_idx: int) -> bool:
	if dead or boss_active or mode == "sanctuary":
		return false
	if cp_idx < 0 or cp_idx >= checkpoints.size():
		return false
	if not bool(checkpoints[cp_idx].active):
		return false
	player.global_position = checkpoints[cp_idx].pos + Vector2(0.0, -10.0)
	player.velocity = Vector2.ZERO
	player.invuln = maxf(player.invuln, 0.8)
	clear_enemy_projectiles()
	camera.position = player.global_position + Vector2(0.0, -80.0)
	camera.reset_smoothing()
	fx.ring(player.global_position + Vector2(0.0, -24.0), 8.0, 90.0, Color("#ffd36b"), 0.4, 5.0, 0.9)
	Sfx.play("teleport", -4.0)
	return true


func get_map_data() -> Dictionary:
	var secs: Array = []
	for s in gen.sections:
		var si: int = int(s.index)
		secs.append({"index": si, "x0": int(s.x0), "x1": int(s.x1), "name": str(s.name), "explored": explored.has(si)})
	var cps: Array = []
	for i in range(checkpoints.size()):
		var cp: Dictionary = checkpoints[i]
		cps.append({"index": i, "pos": cp.pos, "active": bool(cp.active), "section": int(cp.section)})
	var boss_info := {}
	if arenas.size() > 0:
		var a: Dictionary = arenas[0]
		boss_info = {"boss_id": str(a.boss_id), "name": str(DB.boss(str(a.boss_id)).name), "defeated": bool(a.defeated), "section": int(a.section), "hidden": bool(a.get("hidden", false))}
	return {
		"mode": mode, "region": region_id, "region_name": str(region.get("name", "Elarion")),
		"width": width, "height": height, "sections": secs, "checkpoints": cps, "boss": boss_info,
		"player_pos": player.global_position if player != null else start_pos,
		"chests": chests, "lore": lore_items, "shrines": shrines, "events": events,
		"cinder": cinder, "arenas": arenas, "mirror_pos": mirror_pos, "heart_pos": heart_pos,
		"can_fast_travel": not dead and not boss_active and mode != "sanctuary",
	}


func get_run_summary() -> Dictionary:
	var t: float = Time.get_ticks_msec() / 1000.0 - float(run_local.start_time)
	return {
		"region": str(region.get("name", "Elarion")), "kills": int(run_local.kills), "souls": int(run_local.souls),
		"chests": int(run_local.chests), "bosses": int(run_local.bosses), "time": t,
		"damage_taken": float(run_local.damage_taken), "depth": depth,
		"best_fever": fever_best,
	}


# ===========================================================================
# DRAWING
# ===========================================================================
func _invalidate_tile_chunks() -> void:
	_chunk_cache.clear()
	_chunk_order.clear()


func _chunk_has_tiles(cx: int, cy: int) -> bool:
	for dy in range(TILE_CHUNK):
		var y: int = cy * TILE_CHUNK + dy
		if y < 0 or y >= height:
			continue
		for dx in range(TILE_CHUNK):
			var x: int = cx * TILE_CHUNK + dx
			if x < 0 or x >= width:
				continue
			var t: int = grid[y * width + x]
			if t == LevelGen.SOLID or t == LevelGen.PLATFORM:
				return true
	return false


func _prebake_tile_chunks() -> void:
	_chunk_cache.clear()
	_chunk_order.clear()
	if _tile_img == null:
		return
	var rows: int = int(ceil(float(height) / float(TILE_CHUNK)))
	var cols: int = int(ceil(float(width) / float(TILE_CHUNK)))
	for cy in range(rows):
		for cx in range(cols):
			if _chunk_has_tiles(cx, cy):
				_tile_chunk_texture(cx, cy)


func _tile_chunk_texture(cx: int, cy: int) -> ImageTexture:
	var key := Vector2i(cx, cy)
	if _chunk_cache.has(key):
		var cached = _chunk_cache[key]
		return cached if cached is ImageTexture else null
	var img := Image.create(TILE_CHUNK * TILE, TILE_CHUNK * TILE, false, Image.FORMAT_RGBA8)
	img.fill(Color(0.0, 0.0, 0.0, 0.0))
	var has_any: bool = false
	for dy in range(TILE_CHUNK):
		var y: int = cy * TILE_CHUNK + dy
		if y < 0 or y >= height:
			continue
		for dx in range(TILE_CHUNK):
			var x: int = cx * TILE_CHUNK + dx
			if x < 0 or x >= width:
				continue
			var t: int = grid[y * width + x]
			var src := Rect2i(0, 0, TILE, TILE)
			if t == LevelGen.SOLID:
				var above_solid: bool = _tile_id(x, y - 1) == LevelGen.SOLID
				var below_solid: bool = _tile_id(x, y + 1) == LevelGen.SOLID
				var variant: int = (x * 7 + y * 13 + (x / 3) * 5) % 4
				if not above_solid and y > 0:
					src.position = Vector2i(variant * TILE, 0)
				elif not below_solid:
					src.position = Vector2i(variant * TILE, TILE)
				else:
					src.position = Vector2i((4 + variant) * TILE, 0)
			elif t == LevelGen.PLATFORM:
				var variant2: int = (x * 5 + y * 3) % 4
				src.position = Vector2i((4 + variant2) * TILE, TILE)
			else:
				continue
			img.blit_rect(_tile_img, src, Vector2i(dx * TILE, dy * TILE))
			has_any = true
	if not has_any:
		_chunk_cache[key] = false
		return null
	var tex := ImageTexture.create_from_image(img)
	_chunk_cache[key] = tex
	_chunk_order.append(key)
	return tex


func _draw() -> void:
	if camera == null:
		return
	var center: Vector2 = camera.get_screen_center_position()
	var view := Rect2(center - Vector2(700.0, 410.0), Vector2(1400.0, 820.0))
	# background decor props
	for pr in props:
		if bool(pr.get("decor", false)) and view.grow(60.0).has_point(pr.pos):
			_draw_prop_at(int(pr.kind), pr.pos, 1.55, 0.62)
	# tiles
	var tx0: int = maxi(0, int(floor(view.position.x / TILE)))
	var tx1: int = mini(width - 1, int(floor(view.end.x / TILE)))
	var ty0: int = maxi(0, int(floor(view.position.y / TILE)))
	var ty1: int = mini(height - 1, int(floor(view.end.y / TILE)))
	if _tex != null:
		# Static masonry and platforms are baked once into small 16x16-tile ImageTextures per chunk,
		# keeping the ceiling-heavy cave levels at the same draw-call cost as flat ones.
		if _tile_img != null:
			var cx0: int = int(floor(float(tx0) / float(TILE_CHUNK)))
			var cx1: int = int(floor(float(tx1) / float(TILE_CHUNK)))
			var cy0: int = int(floor(float(ty0) / float(TILE_CHUNK)))
			var cy1: int = int(floor(float(ty1) / float(TILE_CHUNK)))
			for cy in range(cy0, cy1 + 1):
				for cx in range(cx0, cx1 + 1):
					var ctex: ImageTexture = _tile_chunk_texture(cx, cy)
					if ctex != null:
						draw_texture(ctex, Vector2(cx * TILE_CHUNK * TILE, cy * TILE_CHUNK * TILE))
		for y in range(ty0, ty1 + 1):
			for x in range(tx0, tx1 + 1):
				var t: int = grid[y * width + x]
				if t == LevelGen.SOLID or t == LevelGen.PLATFORM:
					if _tile_img == null:
						var above_solid2: bool = _tile_id(x, y - 1) == LevelGen.SOLID
						var below_solid2: bool = _tile_id(x, y + 1) == LevelGen.SOLID
						var variant3: int = (x * 7 + y * 13 + (x / 3) * 5) % 4
						var cell2 := Vector2(0, 0)
						if not above_solid2 and y > 0:
							cell2 = Vector2(variant3, 0)
						elif not below_solid2:
							cell2 = Vector2(variant3, 1)
						else:
							cell2 = Vector2(4 + variant3, 0)
						draw_texture_rect_region(_tex, Rect2(x * TILE, y * TILE, TILE, TILE), Rect2(cell2.x * TILE, cell2.y * TILE, TILE, TILE))
					continue
				elif t == LevelGen.BREAK_PLAT:
					var key: String = "%d,%d" % [x, y]
					var bp: Dictionary = _break_plats.get(key, {})
					if bp.is_empty() or not bool(bp.broken):
						_draw_break_platform(x, y, float(bp.get("crack", 0.0)) if not bp.is_empty() else 0.0)
					elif float(bp.get("timer", 0.0)) > 0.0:
						draw_rect(Rect2(x * TILE + 8, y * TILE + 12, TILE - 16, 3), Color(0.8, 0.65, 0.45, 0.25))
				elif t == LevelGen.LADDER:
					_draw_ladder_tile(x, y)
				elif t == LevelGen.SPIKE:
					_draw_spikes_tile(x, y)
				elif t == LevelGen.LIQUID:
					_draw_liquid_tile(x, y)
				elif t == LevelGen.BREAK_WALL:
					# breakable wall masonry
					draw_rect(Rect2(x * TILE, y * TILE, TILE, TILE), Color("#3a3344"))
					draw_rect(Rect2(x * TILE + 2, y * TILE + 2, TILE - 4, TILE - 4), Color("#51455c"))
					draw_line(Vector2(x * TILE + 4, y * TILE + 16), Vector2(x * TILE + TILE - 4, y * TILE + 16), Color("#2a2433"), 2.0)
					draw_line(Vector2(x * TILE + 16, y * TILE + 2), Vector2(x * TILE + 16, y * TILE + 16), Color("#2a2433"), 2.0)
					draw_line(Vector2(x * TILE + 10, y * TILE + 16), Vector2(x * TILE + 10, y * TILE + TILE - 2), Color("#2a2433"), 2.0)
					draw_circle(Vector2(x * TILE + 22, y * TILE + 23), 2.0, Color("#ffd36b"))
	# animated fissure marks on breakable walls that were hit? none needed
	# foreground props (torches etc.)
	for pr in props:
		if not bool(pr.get("decor", false)) and view.grow(60.0).has_point(pr.pos):
			if int(pr.kind) == 8:
				_draw_torch(pr.pos)
			else:
				_draw_prop_at(int(pr.kind), pr.pos, 1.5, 0.95)
	# zones (poison pools)
	for z in zones:
		var a: float = clampf(float(z.ttl) / 0.6, 0.0, 1.0)
		draw_set_transform(Vector2(z.pos.x, z.pos.y), 0.0, Vector2(1.0, 0.35))
		draw_circle(Vector2.ZERO, float(z.radius), Color(0.42, 0.8, 0.25, 0.28 * a))
		draw_arc(Vector2.ZERO, float(z.radius), 0.0, TAU, 24, Color(0.65, 0.95, 0.4, 0.55 * a), 2.0)
		draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	# sanctuary portal, campfire & NPCs
	if mode == "sanctuary":
		_draw_sanctuary()
	# interactables
	_draw_interactables(view)
	# end-of-level shining door (region mode)
	if mode == "region" and exit_door_pos != Vector2.ZERO:
		_draw_shining_door(exit_door_pos, exit_door_next, true)
	# gates
	if boss_active:
		_draw_gate(_gate_x_l, float(boss_arena.get("floor_y", 0.0)))
		_draw_gate(_gate_x_r, float(boss_arena.get("floor_y", 0.0)))
	# foreground vignette-ish bottom gradient handled by UI


func _draw_prop_at(kind: int, pos: Vector2, scale_f: float = 1.5, alpha: float = 1.0) -> void:
	if _props_tex == null:
		return
	var src := Rect2((kind % 8) * 32, int(kind / 8) * 32, 32, 32)
	var sz: float = 32.0 * scale_f
	draw_texture_rect_region(_props_tex, Rect2(pos.x - sz * 0.5, pos.y - sz, sz, sz), src, Color(1, 1, 1, alpha))


func _draw_torch(pos: Vector2) -> void:
	if _props_tex == null:
		return
	var flick: float = 0.75 + 0.25 * sin(_vis_t * 9.0 + pos.x * 0.2)
	draw_circle(Vector2(pos.x, pos.y - 34.0), 34.0 * flick, Color(1.0, 0.62, 0.25, 0.10))
	draw_circle(Vector2(pos.x, pos.y - 34.0), 18.0 * flick, Color(1.0, 0.72, 0.32, 0.10))
	var src := Rect2(0 * 32, 1 * 32, 32, 32)
	var sz: float = 46.0
	draw_texture_rect_region(_props_tex, Rect2(pos.x - sz * 0.5, pos.y - sz, sz, sz), src)


func _draw_ladder_tile(x: int, y: int) -> void:
	var px: float = x * TILE
	var py: float = y * TILE
	var up: bool = _tile_id(x, y - 1) == LevelGen.LADDER
	var down: bool = _tile_id(x, y + 1) == LevelGen.LADDER
	draw_rect(Rect2(px + 6, py, 4, TILE), Color("#7a5c3e"))
	draw_rect(Rect2(px + 22, py, 4, TILE), Color("#7a5c3e"))
	draw_rect(Rect2(px + 6, py, 1.5, TILE), Color("#a98258"))
	draw_rect(Rect2(px + 22, py, 1.5, TILE), Color("#a98258"))
	draw_rect(Rect2(px + 7, py + 12, 18, 3), Color("#9b7952"))
	draw_rect(Rect2(px + 7, py + 26, 18, 3), Color("#9b7952"))
	if not up:
		draw_rect(Rect2(px + 4, py, 24, 4), Color("#b08a5e"))


func _draw_spikes_tile(x: int, y: int) -> void:
	var px: float = x * TILE
	var py: float = y * TILE
	var col: Color = hazard_color
	for i in range(3):
		var bx: float = px + 4.0 + i * 9.0
		draw_colored_polygon([Vector2(bx, py + TILE), Vector2(bx + 4.5, py + 12), Vector2(bx + 9, py + TILE)], Color(col.r * 0.55, col.g * 0.55, col.b * 0.65, 1.0))
		draw_colored_polygon([Vector2(bx + 2.5, py + TILE), Vector2(bx + 4.5, py + 12), Vector2(bx + 9, py + TILE)], Color(col.r, col.g, col.b, 0.85))


func _draw_liquid_tile(x: int, y: int) -> void:
	var px: float = x * TILE
	var py: float = y * TILE
	var col: Color = hazard_color
	var top: float = py + 5.0 + sin(_vis_t * 3.0 + x * 0.9) * 2.0
	draw_rect(Rect2(px, top, TILE, TILE - (top - py)), Color(col.r * 0.42, col.g * 0.42, col.b * 0.5, 0.92))
	draw_rect(Rect2(px, top, TILE, 3.0), Color(col.r, col.g, col.b, 0.85))
	# foam / bubble
	var bubble: float = fposmod(_vis_t * 18.0 + x * 11.0, 20.0)
	draw_circle(Vector2(px + 10.0 + (x % 3) * 5.0, py + 24.0 - bubble * 0.6), 1.8, Color(col.r, col.g, col.b, 0.55))


func _draw_break_platform(x: int, y: int, crack: float) -> void:
	var px: float = x * TILE
	var py: float = y * TILE
	draw_rect(Rect2(px + 2, py + 6, TILE - 4, 10), Color("#3a2f3c"))
	draw_rect(Rect2(px + 2, py + 6, TILE - 4, 3), Color("#9b7750"))
	draw_rect(Rect2(px + 6, py + 10, 4, 4), Color("#5d4a3d"))
	draw_rect(Rect2(px + 20, py + 10, 4, 4), Color("#5d4a3d"))
	if crack > 0.05:
		var c: float = clampf(crack / 0.52, 0.0, 1.0)
		var col := Color(0.1, 0.06, 0.08, 0.5 + 0.4 * c)
		draw_line(Vector2(px + 8, py + 6), Vector2(px + 14, py + 14), col, 1.5)
		draw_line(Vector2(px + 24, py + 6), Vector2(px + 18 + c * 4.0, py + 15), col, 1.5)


func _draw_interactables(view: Rect2) -> void:
	# chests
	for ch in chests:
		if not bool(ch.revealed) or not view.grow(80.0).has_point(ch.pos):
			continue
		var kind: int = 1 if bool(ch.opened) else 0
		if bool(ch.get("bonus", false)) and not bool(ch.opened):
			var pulse: float = 0.5 + 0.5 * sin(_vis_t * 4.0)
			draw_circle(ch.pos + Vector2(0.0, -20.0), 34.0 + pulse * 6.0, Color(1.0, 0.83, 0.42, 0.10))
		_draw_prop_at(kind, ch.pos + Vector2(0.0, 2.0), 1.7)
	# checkpoints
	for cp in checkpoints:
		if not view.grow(80.0).has_point(cp.pos):
			continue
		var lit: bool = bool(cp.active)
		var kind2: int = 3 if lit else 2
		if lit:
			draw_circle(cp.pos + Vector2(0.0, -28.0), 64.0, Color(1.0, 0.72, 0.32, 0.08))
		_draw_prop_at(kind2, cp.pos + Vector2(0.0, 2.0), 2.1)
	# lore tablets
	for lo in lore_items:
		if not bool(lo.revealed) or not view.grow(80.0).has_point(lo.pos):
			continue
		draw_circle(lo.pos + Vector2(0.0, -24.0), 30.0, Color(0.55, 0.85, 1.0, 0.07 + 0.03 * sin(_vis_t * 2.5)))
		_draw_prop_at(24, lo.pos + Vector2(0.0, 2.0), 1.7)
	# shrines
	for sh in shrines:
		if not view.grow(80.0).has_point(sh.pos):
			continue
		if not bool(sh.used):
			draw_circle(sh.pos + Vector2(0.0, -24.0), 48.0 + 4.0 * sin(_vis_t * 2.2), Color(1.0, 0.82, 0.42, 0.08))
		_draw_prop_at(25, sh.pos + Vector2(0.0, 2.0), 1.9)
	# events
	for i in range(events.size()):
		var ev: Dictionary = events[i]
		if not view.grow(100.0).has_point(ev.pos):
			continue
		if bool(ev.done):
			continue
		var k: String = str(ev.kind)
		if bool(ev.get("merchant", false)):
			_draw_prop_at(26, ev.pos + Vector2(0.0, 2.0), 1.7)
			draw_circle(ev.pos + Vector2(0.0, -22.0), 28.0, Color(1.0, 0.85, 0.45, 0.08))
			continue
		if bool(ev.get("spawned", false)):
			continue
		match k:
			"merchant_trapped":
				# iron cage with Vesper inside
				_draw_prop_at(26, ev.pos + Vector2(0.0, 2.0), 1.4)
				var cx: float = ev.pos.x
				var cy: float = ev.pos.y
				draw_rect(Rect2(cx - 26, cy - 58, 52, 58), Color(0.15, 0.13, 0.2, 0.35))
				for j in range(5):
					draw_rect(Rect2(cx - 26 + j * 12.0, cy - 60, 3, 60), Color("#a0a8bd"))
				draw_rect(Rect2(cx - 28, cy - 62, 56, 4), Color("#c3cadb"))
				draw_circle(Vector2(cx, cy - 32), 5, Color("#ffd98a"))
			"mimic_chest":
				_draw_prop_at(0, ev.pos + Vector2(0.0, 2.0), 1.7)
			"cursed_altar":
				draw_circle(ev.pos + Vector2(0.0, -26.0), 42.0 + 5.0 * sin(_vis_t * 2.8), Color(0.66, 0.45, 1.0, 0.12))
				_draw_prop_at(6, ev.pos + Vector2(0.0, 2.0), 1.9)
			"elite_vault":
				draw_circle(ev.pos + Vector2(0.0, -24.0), 40.0, Color(1.0, 0.62, 0.35, 0.10))
				_draw_prop_at(0, ev.pos + Vector2(0.0, 2.0), 2.0)
				draw_arc(ev.pos + Vector2(0.0, -18.0), 28.0, 0.0, TAU, 18, Color(0.85, 0.7, 0.45, 0.7), 2.0)
			"lost_knight":
				_draw_knight_npc(ev.pos)
			"weapon_shrine":
				_draw_prop_at(4, ev.pos + Vector2(0.0, 2.0), 1.7)
				var wob: float = sin(_vis_t * 2.4) * 4.0
				draw_circle(ev.pos + Vector2(0.0, -52.0), 26.0, Color(1.0, 0.85, 0.5, 0.10))
				_draw_weapon_icon_at("duskrend", ev.pos + Vector2(0.0, -60.0 + wob), 0.9, 0.0)
			"corrupted_room":
				draw_circle(ev.pos + Vector2(0.0, -26.0), 46.0 + 5.0 * sin(_vis_t * 3.0), Color(0.55, 0.88, 0.3, 0.12))
				_draw_prop_at(25, ev.pos + Vector2(0.0, 2.0), 1.6)
				draw_circle(ev.pos + Vector2(0.0, -36.0), 8.0, Color(0.55, 0.9, 0.3, 0.5))
			"hidden_boss":
				draw_circle(ev.pos + Vector2(0.0, -26.0), 40.0 + 4.0 * sin(_vis_t * 3.4), Color(1.0, 0.4, 0.35, 0.12))
				_draw_prop_at(6, ev.pos + Vector2(0.0, 2.0), 1.8)
				_draw_weapon_icon_at("iron_verdict", ev.pos + Vector2(0.0, -58.0), 0.8, 0.4)
			"secret_cache":
				_draw_prop_at(0, ev.pos + Vector2(0.0, 2.0), 1.4, 0.9)
				draw_arc(ev.pos + Vector2(0.0, -16.0), 30.0, 0.0, TAU, 16, Color(0.85, 0.9, 1.0, 0.35), 2.0)
			"hunter":
				_draw_prop_at(11, ev.pos + Vector2(0.0, 2.0), 1.6)
				draw_circle(ev.pos + Vector2(0.0, -22.0), 28.0 + 3.0 * sin(_vis_t * 5.0), Color(1.0, 0.35, 0.4, 0.12))
	# heart & mirror in Cinderheart
	if cinder:
		if mirror_pos != Vector2.ZERO:
			var active_mirror: bool = Profile.all_major_lore() and not shattered_defeated
			var mc: Color = Color("#bfe9ff") if active_mirror else Color("#6b7280")
			draw_set_transform(mirror_pos + Vector2(0.0, -64.0), 0.0, Vector2(1.0, 1.45))
			draw_circle(Vector2.ZERO, 34.0, Color(mc.r, mc.g, mc.b, 0.15 + 0.05 * sin(_vis_t * 3.0)))
			draw_arc(Vector2.ZERO, 34.0, 0.0, TAU, 28, mc, 4.0)
			draw_arc(Vector2.ZERO, 25.0, _vis_t * 0.6, _vis_t * 0.6 + PI * 1.4, 20, Color(mc.r, mc.g, mc.b, 0.55), 2.0)
			draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
			draw_rect(Rect2(mirror_pos.x - 6.0, mirror_pos.y - 36.0, 12.0, 36.0), Color("#5d6478"))
			draw_rect(Rect2(mirror_pos.x - 22.0, mirror_pos.y - 4.0, 44.0, 6.0), Color("#7a8499"))
		if heart_pos != Vector2.ZERO:
			_draw_heart_altar(heart_pos)
	# banner pickup is a Pickup node, no draw needed here
	# npcs
	if mode == "sanctuary":
		for i in range(npcs.size()):
			_draw_sanctuary_npc(i, npcs[i])


func _draw_weapon_icon_at(weapon_id: String, pos: Vector2, scale_f: float, rot: float) -> void:
	if _weapons_tex == null:
		return
	var idx: int = DB.WEAPON_ORDER.find(weapon_id)
	if idx < 0:
		idx = 0
	var src := Rect2((idx % 8) * 64, int(idx / 8) * 64, 64, 64)
	var sz: float = 64.0 * scale_f
	draw_set_transform(pos, rot + PI * 0.25, Vector2(scale_f, scale_f))
	draw_texture_rect_region(_weapons_tex, Rect2(-32, -32, 64, 64), src)
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)


func _draw_heart_altar(pos: Vector2) -> void:
	var t: float = _vis_t
	draw_circle(pos + Vector2(0.0, -34.0), 110.0 + 8.0 * sin(t * 1.8), Color(1.0, 0.55, 0.25, 0.07))
	draw_circle(pos + Vector2(0.0, -34.0), 60.0 + 5.0 * sin(t * 2.6), Color(1.0, 0.72, 0.36, 0.10))
	_draw_prop_at(30, pos + Vector2(0.0, 2.0), 2.4)
	# the Eternal Flame
	for i in range(4):
		var ph: float = t * 3.2 + i * 1.3
		var sway: float = sin(ph) * 7.0
		var h: float = 56.0 - i * 9.0
		var w: float = 22.0 - i * 4.0
		var col := Color("#ff6a2a") if i < 2 else Color("#ffb347") if i == 2 else Color("#fff0c0")
		draw_colored_polygon([Vector2(pos.x - w * 0.5 + sway * 0.4, pos.y - 92.0), Vector2(pos.x + sway, pos.y - 92.0 - h), Vector2(pos.x + w * 0.5 + sway * 0.4, pos.y - 92.0), Vector2(pos.x + sway * 0.2, pos.y - 86.0)], col)
	# orbiting sparks
	for i in range(6):
		var a: float = t * 1.5 + i * TAU / 6.0
		var r: float = 42.0 + 8.0 * sin(t * 2.0 + i)
		draw_circle(Vector2(pos.x + cos(a) * r, pos.y - 120.0 + sin(a) * r * 0.45), 3.0, Color(1.0, 0.8, 0.45, 0.8))
	draw_circle(pos + Vector2(0.0, -122.0), 90.0, Color(1.0, 0.6, 0.3, 0.05))


func _draw_gate(x: float, floor_y: float) -> void:
	var col: Color = region.get("accent", Color("#ffb15a"))
	var top: float = floor_y - 330.0
	var pulse: float = 0.65 + 0.25 * sin(_vis_t * 6.0)
	draw_rect(Rect2(x - 12.0, top, 24.0, 330.0), Color(col.r, col.g, col.b, 0.18))
	for i in range(5):
		var yy: float = top + fposmod(_vis_t * 90.0 + i * 66.0, 330.0)
		draw_rect(Rect2(x - 12.0, yy, 24.0, 18.0), Color(col.r, col.g, col.b, 0.28 * pulse))
	draw_rect(Rect2(x - 14.0, top, 4.0, 330.0), Color(col.r, col.g, col.b, 0.75))
	draw_rect(Rect2(x + 10.0, top, 4.0, 330.0), Color(col.r, col.g, col.b, 0.75))
	draw_rect(Rect2(x - 15.0, floor_y - 8.0, 30.0, 8.0), Color(col.r * 0.6, col.g * 0.6, col.b * 0.6, 0.9))
	draw_rect(Rect2(x - 15.0, top - 8.0, 30.0, 8.0), Color(col.r * 0.6, col.g * 0.6, col.b * 0.6, 0.9))


func _draw_shining_door(pos: Vector2, next_id: String, _lit: bool = true) -> void:
	# a radiant stone archway filled with the light of the next region (glowing biome door)
	var th: Dictionary = DB.region_theme(next_id)
	var col: Color = th.get("color", Color("#6fb8c4"))
	var acc: Color = th.get("accent", Color("#ffd36b"))
	var t: float = _vis_t
	var pulse: float = 0.5 + 0.5 * sin(t * 2.1)
	var breathe: float = 0.5 + 0.5 * sin(t * 1.3 + 0.7)
	var cx: float = pos.x
	var fy: float = pos.y
	var hw: float = 40.0
	var h_out: float = 54.0
	var open_top: float = fy - 134.0
	var arch_cy: float = open_top + hw
	var arch_c: Vector2 = Vector2(cx, arch_cy)
	var bottom: float = fy - 6.0
	# ---- soft layered aura around the doorway ----
	var vivid: Color = Color.from_hsv(col.h, clampf(col.s * 1.55 + 0.28, 0.0, 0.95), clampf(col.v * 1.12, 0.0, 1.0))
	var glow: Color = vivid.lightened(0.06)
	draw_set_transform(Vector2(cx, fy - 64.0), 0.0, Vector2(1.0, 1.15))
	for i in range(7):
		var r: float = 152.0 - i * 16.0 + pulse * 6.0 + breathe * 4.0
		draw_circle(Vector2.ZERO, r, Color(glow.r, glow.g, glow.b, 0.028 + 0.019 * i))
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	# light fanning upward out of the portal
	for i in range(6):
		var ang: float = -PI * 0.5 + (i - 2.5) * 0.23 + 0.04 * sin(t * 0.8 + i * 1.4)
		var ln: float = 165.0 + 16.0 * sin(t * 1.5 + i * 1.9)
		var dv: Vector2 = Vector2(cos(ang), sin(ang))
		var side: Vector2 = Vector2(-dv.y, dv.x) * 12.0
		var bp: Vector2 = Vector2(cx, fy - 96.0)
		draw_colored_polygon([bp, bp + dv * ln + side, bp + dv * ln - side], Color(glow.r, glow.g, glow.b, 0.035 + 0.02 * pulse))
	# pool of light spilling onto the floor
	draw_set_transform(Vector2(cx, fy + 2.0), 0.0, Vector2(1.0, 0.26))
	draw_circle(Vector2.ZERO, 88.0 + 5.0 * pulse, Color(glow.r, glow.g, glow.b, 0.20))
	draw_circle(Vector2.ZERO, 56.0 + 4.0 * breathe, Color(glow.r, glow.g, glow.b, 0.20))
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	# ---- outer stone frame ----
	var stone_dark: Color = col.darkened(0.78).lerp(Color(0.05, 0.08, 0.1), 0.4)
	var stone_mid: Color = col.darkened(0.55).lerp(Color(0.1, 0.14, 0.16), 0.3)
	var stone_hi: Color = col.darkened(0.25).lerp(Color(0.75, 0.8, 0.78), 0.35)
	for s in [-1.0, 1.0]:
		var px: float = cx + s * (h_out + 10.0)
		draw_rect(Rect2(px - 9.0, fy - 30.0, 18.0, 30.0), stone_dark)
		draw_rect(Rect2(px - 11.0, fy - 36.0, 22.0, 7.0), stone_mid)
		draw_rect(Rect2(px - 7.0, fy - 26.0, 3.0, 22.0), Color(stone_hi.r, stone_hi.g, stone_hi.b, 0.30))
	draw_circle(arch_c, h_out, stone_dark)
	draw_rect(Rect2(cx - h_out, arch_cy, h_out * 2.0, fy - arch_cy - 2.0), stone_dark)
	draw_rect(Rect2(cx - h_out - 10.0, fy - 6.0, (h_out + 10.0) * 2.0, 8.0), stone_mid)
	draw_rect(Rect2(cx - h_out - 2.0, fy - 12.0, (h_out + 2.0) * 2.0, 7.0), stone_dark)
	for j in range(3):
		var yy: float = arch_cy + 12.0 + j * 22.0
		draw_line(Vector2(cx - h_out + 2.0, yy), Vector2(cx - hw - 2.0, yy), Color(0, 0, 0, 0.30), 2.0)
		draw_line(Vector2(cx + hw + 2.0, yy), Vector2(cx + h_out - 2.0, yy), Color(0, 0, 0, 0.30), 2.0)
	draw_arc(arch_c, h_out - 1.5, PI, TAU, 32, Color(stone_hi.r, stone_hi.g, stone_hi.b, 0.55), 2.5)
	draw_arc(arch_c, hw + 4.0, PI, TAU, 28, Color(stone_mid.r, stone_mid.g, stone_mid.b, 0.9), 5.0)
	draw_line(Vector2(cx - h_out, arch_cy + 2.0), Vector2(cx - h_out, fy - 8.0), Color(stone_hi.r, stone_hi.g, stone_hi.b, 0.28), 2.0)
	draw_line(Vector2(cx + h_out, arch_cy + 2.0), Vector2(cx + h_out, fy - 8.0), Color(stone_hi.r, stone_hi.g, stone_hi.b, 0.28), 2.0)
	# ---- light bleeding over the stone frame ----
	draw_set_transform(Vector2(cx, fy - 68.0), 0.0, Vector2(1.0, 1.16))
	draw_circle(Vector2.ZERO, h_out + 12.0 + pulse * 3.0, Color(vivid.r, vivid.g, vivid.b, 0.16))
	draw_circle(Vector2.ZERO, hw + 8.0, Color(vivid.lightened(0.2).r, vivid.lightened(0.2).g, vivid.lightened(0.2).b, 0.22))
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	# ---- portal opening filled with layered neon light ----
	var deep: Color = vivid.darkened(0.38)
	draw_circle(arch_c, hw, deep)
	draw_rect(Rect2(cx - hw, arch_cy, hw * 2.0, bottom - arch_cy), deep)
	var layers: int = 8
	for i in range(layers):
		var f: float = float(i) / float(layers - 1)
		var rr2: float = hw * (1.0 - 0.82 * f)
		var cc: Color = vivid.lightened(0.06 + 0.36 * f).lerp(Color(0.90, 1.0, 0.97), 0.38 * f * f)
		cc.a = 0.95
		var cy2: float = lerpf(arch_cy - 4.0, fy - 36.0, f * 0.74)
		draw_circle(Vector2(cx, cy2), rr2, cc)
		draw_rect(Rect2(cx - rr2, cy2, rr2 * 2.0, maxf(0.0, bottom - cy2)), cc)
	# luminous rim on the opening edge
	var rim: Color = vivid.lightened(0.45)
	draw_arc(arch_c, hw, PI, TAU, 32, Color(rim.r, rim.g, rim.b, 0.55), 2.5)
	draw_line(Vector2(cx - hw + 1.5, arch_cy), Vector2(cx - hw + 1.5, bottom), Color(rim.r, rim.g, rim.b, 0.45), 2.5)
	draw_line(Vector2(cx + hw - 1.5, arch_cy), Vector2(cx + hw - 1.5, bottom), Color(rim.r, rim.g, rim.b, 0.45), 2.5)
	# shimmering veils drifting up through the light
	for i in range(4):
		var vt: float = fposmod(t * 0.33 + i * 0.21, 1.0)
		var vy: float = lerpf(fy - 26.0, open_top + 28.0, vt)
		var vw: float = 5.0 + 2.0 * sin(t * 2.0 + i)
		draw_rect(Rect2(cx - hw * 0.5 + i * hw * 0.32 - vw * 0.5, vy, vw, 20.0), Color(1, 1, 1, 0.16 * (1.0 - vt)))
	# rising sparkles and plus-shaped glints
	for i in range(9):
		var ph: float = fposmod(t * 0.30 + i * 0.137, 1.0)
		var sx: float = cx + sin(t * 0.9 + i * 2.3) * (hw - 12.0)
		var sy: float = fy - 12.0 - ph * 130.0
		var sa: float = clampf(1.0 - ph, 0.0, 1.0)
		var sc: Color = acc.lerp(Color(1, 1, 1), 0.5)
		var ss: float = 2.4 + 2.6 * (1.0 - ph)
		draw_circle(Vector2(sx, sy), 2.0, Color(sc.r, sc.g, sc.b, 0.85 * sa))
		if i % 2 == 0:
			draw_line(Vector2(sx - ss, sy), Vector2(sx + ss, sy), Color(1, 1, 1, 0.7 * sa), 1.5)
			draw_line(Vector2(sx, sy - ss), Vector2(sx, sy + ss), Color(1, 1, 1, 0.7 * sa), 1.5)
	draw_arc(arch_c, hw, PI, TAU, 30, Color(0, 0, 0, 0.28), 2.0)
	# keystone gem
	var kc: Vector2 = Vector2(cx, open_top - 6.0)
	draw_circle(kc, 10.0 + 2.0 * pulse, Color(glow.r, glow.g, glow.b, 0.25))
	draw_circle(kc, 5.5, acc)
	draw_circle(kc, 2.2, Color(1, 0.98, 0.92, 0.95))
	# rune lamps set into the pillars
	for s in [-1.0, 1.0]:
		for j in range(2):
			var ly: float = arch_cy + 22.0 + j * 34.0
			var lx: float = cx + s * (hw + (h_out - hw) * 0.5 + 1.0)
			draw_circle(Vector2(lx, ly), 8.0 + 2.0 * pulse, Color(glow.r, glow.g, glow.b, 0.16))
			draw_circle(Vector2(lx, ly), 3.2, acc.lerp(Color(1, 1, 1), 0.25))
	# ---- gold region name above the arch ----
	var name_font: Font = _font_door if _font_door != null else _font_title
	if name_font != null:
		var nm: String = str(th.get("name", "Elarion"))
		var fsize: int = 21
		var name_w: float = name_font.get_string_size(nm, HORIZONTAL_ALIGNMENT_LEFT, -1, fsize).x
		var map_right: float = float(width) * TILE - 12.0
		var lx2: float = clampf(cx - name_w * 0.5, 10.0, maxf(10.0, map_right - name_w))
		var ly2: float = open_top - 34.0
		var shadow: Color = Color(0.08, 0.05, 0.02, 0.92)
		for ox in [-2.0, 0.0, 2.0]:
			for oy in [-2.0, 0.0, 2.0]:
				if ox != 0.0 or oy != 0.0:
					draw_string(name_font, Vector2(lx2 + ox, ly2 + oy), nm, HORIZONTAL_ALIGNMENT_LEFT, -1, fsize, shadow)
		draw_string(name_font, Vector2(lx2, ly2), nm, HORIZONTAL_ALIGNMENT_LEFT, -1, fsize, Color("#ffe08a"))
		draw_string(name_font, Vector2(lx2, ly2 - 1.0), nm, HORIZONTAL_ALIGNMENT_LEFT, -1, fsize, Color(1.0, 0.95, 0.72, 0.35))


func _draw_sanctuary() -> void:
	# the shining door on the right, leading to the next region
	if next_door_pos != Vector2.ZERO:
		var next_rid: String = Profile.next_door_region()
		if next_rid != "":
			_draw_shining_door(next_door_pos, next_rid, true)
	# portal arch
	if portal_pos != Vector2.ZERO:
		var pulse: float = 0.6 + 0.25 * sin(_vis_t * 2.0)
		draw_circle(portal_pos + Vector2(0.0, -46.0), 54.0 + 5.0 * sin(_vis_t * 1.7), Color(0.55, 0.8, 1.0, 0.08))
		_draw_prop_at(5, portal_pos + Vector2(0.0, 2.0), 2.3)
		for i in range(4):
			var a: float = _vis_t * 0.9 + i * TAU / 4.0
			draw_circle(portal_pos + Vector2(cos(a) * 30.0, -54.0 + sin(a) * 26.0), 2.4, Color(0.75, 0.9, 1.0, 0.7 * pulse))
	# campfire
	if campfire_pos != Vector2.ZERO:
		draw_circle(campfire_pos + Vector2(0.0, -26.0), 120.0 + 8.0 * sin(_vis_t * 7.0), Color(1.0, 0.55, 0.22, 0.07))
		_draw_prop_at(30, campfire_pos + Vector2(0.0, 2.0), 2.2)
		for i in range(3):
			var sway: float = sin(_vis_t * 8.0 + i * 1.7) * 4.0
			var h: float = 34.0 - i * 7.0
			var w: float = 16.0 - i * 4.0
			var col := Color("#ff6a2a") if i < 1 else Color("#ffb347") if i == 1 else Color("#fff0c0")
			draw_colored_polygon([Vector2(campfire_pos.x - w * 0.5 + sway * 0.3, campfire_pos.y - 40.0), Vector2(campfire_pos.x + sway, campfire_pos.y - 40.0 - h), Vector2(campfire_pos.x + w * 0.5 + sway * 0.3, campfire_pos.y - 40.0)], col)
		for i in range(5):
			var fx2: float = campfire_pos.x + sin(_vis_t * 1.4 + i * 2.1) * 46.0
			var fy2: float = campfire_pos.y - 50.0 - fposmod(_vis_t * 34.0 + i * 17.0, 90.0)
			draw_circle(Vector2(fx2, fy2), 2.0, Color(1.0, 0.75, 0.4, 0.65))
	# name sign texts are shown by UI prompt


func _npc_visual(id: String) -> Dictionary:
	match id:
		"orla":
			return {"accent": Color("#ff9a4a"), "top": 103.0, "label": "ORLA  ·  BLACKSMITH", "aura": 0.10}
		"archivist":
			return {"accent": Color("#82ccff"), "top": 108.0, "label": "THE ARCHIVIST", "aura": 0.09}
		"vesper":
			return {"accent": Color("#ffd166"), "top": 111.0, "label": "VESPER  ·  MERCHANT", "aura": 0.09}
		"morgrave":
			return {"accent": Color("#8ff0b4"), "top": 120.0, "label": "MORGRAVE  ·  BONEKEEPER", "aura": 0.11}
		"carrow":
			return {"accent": Color("#a8d8ff"), "top": 118.0, "label": "SER CARROW  ·  LOST KNIGHT", "aura": 0.11}
		"flame_child":
			return {"accent": Color("#ff9a3c"), "top": 76.0, "label": "THE FLAME CHILD", "aura": 0.16}
	return {"accent": Color("#e8c27a"), "top": 104.0, "label": "WANDERER", "aura": 0.09}


func _draw_npc_nameplate(bx: float, by: float, info: Dictionary, near: bool, t_phase: float) -> void:
	if _font_title == null:
		return
	var label: String = str(info.label)
	var acc: Color = info.accent
	var fsize: int = 11
	var tw: float = _font_title.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, fsize).x
	var w: float = tw + 36.0
	var h: float = 18.0
	var px: float = clampf(bx - w * 0.5, 6.0, float(width) * TILE - 6.0 - w)
	var py: float = by - float(info.top) - 28.0 + sin(_vis_t * 1.7 + t_phase) * 0.8
	var a: float = 1.0 if near else 0.88
	# plaque body with chamfered feel
	draw_rect(Rect2(px + 1.0, py + 2.0, w, h), Color(0, 0, 0, 0.38 * a))
	draw_rect(Rect2(px, py, w, h), Color(0.045, 0.035, 0.04, 0.84 * a))
	draw_rect(Rect2(px, py, w, 1.0), Color(0.86, 0.68, 0.4, (0.82 if near else 0.55) * a))
	draw_rect(Rect2(px, py + h - 1.0, w, 1.0), Color(0.34, 0.25, 0.18, 0.8 * a))
	draw_rect(Rect2(px, py, 1.0, h), Color(acc.r, acc.g, acc.b, (0.85 if near else 0.5) * a))
	draw_rect(Rect2(px + w - 1.0, py, 1.0, h), Color(acc.r, acc.g, acc.b, (0.85 if near else 0.5) * a))
	# accent diamonds at both ends
	for dx in [px + 7.0, px + w - 7.0]:
		draw_colored_polygon([Vector2(dx, py + 5.0), Vector2(dx + 3.0, py + h * 0.5), Vector2(dx, py + h - 5.0), Vector2(dx - 3.0, py + h * 0.5)], Color(acc.r, acc.g, acc.b, 0.95 * a))
	# text with dark shadow
	var tx: float = px + (w - tw) * 0.5
	var ty: float = py + 12.9
	var col: Color = Color(1.0, 0.94, 0.8, a) if near else Color(0.94, 0.86, 0.72, a)
	draw_string(_font_title, Vector2(tx + 1.0, ty + 1.2), label, HORIZONTAL_ALIGNMENT_LEFT, -1, fsize, Color(0.02, 0.015, 0.02, 0.9))
	draw_string(_font_title, Vector2(tx, ty), label, HORIZONTAL_ALIGNMENT_LEFT, -1, fsize, col)


func _draw_npc_character(pos: Vector2, id: String, phase: float) -> void:
	var info: Dictionary = _npc_visual(id)
	var acc: Color = info.accent
	var bx: float = pos.x
	var by: float = pos.y
	var bob: float = sin(_vis_t * 1.8 + phase * 1.4) * 1.15
	var near: bool = false
	if player != null:
		near = absf(player.global_position.x - bx) < 62.0 and absf(player.global_position.y - by) < 90.0
	# contact shadow
	draw_set_transform(Vector2(bx, by - 1.5), 0.0, Vector2(1.0, 0.30))
	draw_circle(Vector2.ZERO, 23.0, Color(0, 0, 0, 0.42))
	draw_circle(Vector2.ZERO, 14.0, Color(0, 0, 0, 0.28))
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	# ground light pool and soft aura behind the figure
	var pulse: float = 0.5 + 0.5 * sin(_vis_t * 1.9 + phase)
	draw_set_transform(Vector2(bx, by - 5.0), 0.0, Vector2(1.0, 0.42))
	draw_circle(Vector2.ZERO, 34.0 + 3.0 * pulse, Color(acc.r, acc.g, acc.b, float(info.aura) * 0.9))
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	draw_circle(Vector2(bx, by - 52.0 + bob), 34.0 + 3.0 * pulse, Color(acc.r, acc.g, acc.b, float(info.aura) * 0.42))
	# character sprite
	var tex: Texture2D = _npc_tex.get(id, null)
	if tex != null:
		draw_texture_rect(tex, Rect2(bx - 56.0, by - 122.0 + bob, 112.0, 128.0), false)
	else:
		draw_rect(Rect2(bx - 12.0, by - 64.0, 24.0, 64.0), acc.darkened(0.35))
		draw_circle(Vector2(bx, by - 72.0), 9.0, Color("#d9c2a8"))
	# faint front glow so faces and gear stay readable even in the darkest corners
	draw_circle(Vector2(bx, by - 54.0 + bob), 28.0, Color(acc.r, acc.g, acc.b, 0.025))
	# role-specific rising motes / glints
	var n_motes: int = 7 if id != "flame_child" else 13
	for i in range(n_motes):
		var tt: float = fposmod(_vis_t * (0.26 + 0.04 * (i % 3)) + i * 0.173 + phase * 0.11, 1.0)
		var side: float = sin(_vis_t * 0.8 + i * 2.4 + phase) * (16.0 + (i % 4) * 7.0)
		var mx: float = bx + side + (24.0 if id == "orla" else (-20.0 if id == "vesper" else 0.0))
		var my: float = by - 26.0 - tt * (74.0 if id != "flame_child" else 58.0)
		var ma: float = clampf(1.0 - tt, 0.0, 1.0) * (0.55 + 0.35 * sin(_vis_t * 3.0 + i))
		var mr: float = 1.2 + 1.0 * (1.0 - tt)
		match id:
			"orla":
				draw_circle(Vector2(mx, my), mr * 2.4, Color(1.0, 0.5, 0.2, ma * 0.15))
				draw_circle(Vector2(mx, my), mr, Color(1.0, 0.68, 0.32, ma))
			"archivist":
				draw_rect(Rect2(mx - 1.5, my - 1.5, 3.0 + 2.0 * (1.0 - tt), 3.0), Color(0.62, 0.86, 1.0, ma * 0.85))
				draw_circle(Vector2(mx, my - 3.0), 1.2, Color(0.85, 0.95, 1.0, ma))
			"vesper":
				var tw: float = 1.8 + 2.6 * absf(sin(_vis_t * 3.2 + i * 1.7))
				draw_line(Vector2(mx - tw, my), Vector2(mx + tw, my), Color(1.0, 0.86, 0.48, ma * 0.8), 1.0)
				draw_line(Vector2(mx, my - tw), Vector2(mx, my + tw), Color(1.0, 0.86, 0.48, ma * 0.8), 1.0)
				draw_circle(Vector2(mx, my), 1.1, Color(1.0, 0.94, 0.7, ma))
			"morgrave":
				draw_circle(Vector2(mx, my), mr * 2.2, Color(0.55, 0.95, 0.7, ma * 0.12))
				draw_circle(Vector2(mx, my), mr * 0.9, Color(0.66, 1.0, 0.8, ma * 0.85))
			"carrow":
				draw_circle(Vector2(mx, my), mr * 2.0, Color(0.6, 0.82, 1.0, ma * 0.12))
				draw_circle(Vector2(mx, my), mr * 0.85, Color(0.78, 0.92, 1.0, ma * 0.85))
			"flame_child":
				var swirl: float = _vis_t * 1.3 + i * 1.31
				mx = bx + cos(swirl) * (12.0 + (i % 3) * 7.0)
				my = by - 48.0 + sin(swirl * 1.3) * 22.0 - tt * 22.0
				draw_circle(Vector2(mx, my), mr * 1.9, Color(1.0, 0.48, 0.16, ma * 0.18))
				draw_circle(Vector2(mx, my), mr * 0.85, Color(1.0, 0.76, 0.36, ma))
	# nameplate
	_draw_npc_nameplate(bx, by, info, near, phase)


func _draw_knight_npc(pos: Vector2) -> void:
	_draw_npc_character(pos, "carrow", 4.0)


func _draw_sanctuary_npc(i: int, n: Dictionary) -> void:
	_draw_npc_character(n.pos, str(n.id), float(i))


# ===========================================================================
# BANNER / QUEST PICKUP & MISC
# ===========================================================================
func spawn_quest_items() -> void:
	if mode == "sanctuary":
		return
	if Profile.quest_knight == 1 and not Profile.banner_found:
		# place the lost banner somewhere in the middle-right of the map
		var target_sec: int = clampi(int(gen.sections.size() / 2), 1, gen.sections.size() - 2)
		var sec: Dictionary = gen.sections[target_sec]
		var wx: float = (int(sec.x0) + int(sec.x1)) * 0.5 * TILE
		var wy: float = float(height - 3) * TILE
		spawn_banner_pickup(Vector2(wx, wy - 4.0))
