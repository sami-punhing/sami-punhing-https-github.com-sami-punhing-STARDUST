extends RefCounted
class_name LevelGen
## Seeded procedural generation built from the hand-designed sections in LevelTemplates.
## Sections share a common floor line, so they stitch seamlessly while keeping different heights.
## Emits tiles, props, interactables, events, enemy spawns and boss arenas, then validates
## reachability from the start to the boss trigger.

const TILE := 32
const VOID_ID := 0
const SOLID := 1
const PLATFORM := 2
const BREAK_WALL := 3
const BREAK_PLAT := 4
const LADDER := 5
const SPIKE := 6
const LIQUID := 7

const EVENT_KINDS := ["merchant_trapped", "mimic_chest", "cursed_altar", "elite_vault", "lost_knight", "weapon_shrine", "corrupted_room", "hidden_boss", "secret_cache", "hunter"]


static func template_rows(template_name: String) -> Array:
	return LevelTemplates.rows(template_name)


static func generate(region_id: String, seed_val: int, mode: String = "region") -> Dictionary:
	if mode == "sanctuary":
		return _build_sanctuary()
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_val
	var cinder: bool = (mode == "cinderheart") or region_id == "cinderheart"
	var roster_region: String = "ashen_citadel" if cinder else region_id
	var reg: Dictionary = DB.region(roster_region)
	var section_names: Array = []
	if cinder:
		section_names = ["cinder_entry", "boss_arena", "boss_arena", "heart_chamber"]
	else:
		# seed-based ordering of the hand-designed interior sections (start and antechamber stay
		# anchored, every other section is shuffled; extras are occasionally inserted for variety)
		var layout: Array = reg.layout
		var interior: Array = []
		for li in range(1, maxi(1, layout.size() - 1)):
			interior.append(layout[li])
		# Fisher-Yates shuffle seeded by the run seed
		for i in range(interior.size() - 1, 0, -1):
			var j: int = rng.randi_range(0, i)
			var tmp = interior[i]
			interior[i] = interior[j]
			interior[j] = tmp
		# optional extra rooms: a generic section and a cavern section for longer, cave-heavy levels
		var extras: Array = ["bridge", "split", "vertical_up", "vertical_down", "elite", "gauntlet", "cavern", "ruins"]
		if rng.randf() < 0.7:
			var ex: String = str(extras[rng.randi_range(0, extras.size() - 1)])
			var ins: int = rng.randi_range(0, interior.size())
			interior.insert(ins, ex)
		var cave_extras: Array = ["cave_mouth", "root_hollow", "crystal_grotto", "frozen_hollow"]
		if rng.randf() < 0.72:
			var cx: String = str(cave_extras[rng.randi_range(0, cave_extras.size() - 1)])
			var cins: int = rng.randi_range(0, interior.size())
			interior.insert(cins, cx)
		section_names = [layout[0]]
		section_names.append_array(interior)
		section_names.append(layout[layout.size() - 1])
		section_names.append("boss_arena")
	# world dimensions
	var max_h := 0
	for sn in section_names:
		var rr := template_rows(sn)
		max_h = maxi(max_h, rr.size())
	var total_w := 0
	for sn in section_names:
		total_w += str(template_rows(sn)[0]).length()
	var width_tiles: int = total_w
	var height_tiles: int = max_h
	var grid := PackedByteArray()
	grid.resize(width_tiles * height_tiles)
	for i in range(grid.size()):
		grid[i] = SOLID
	var out := {
		"mode": "cinderheart" if cinder else "region",
		"region": "cinderheart" if cinder else region_id,
		"roster_region": roster_region,
		"seed": seed_val, "width": width_tiles, "height": height_tiles,
		"grid": grid, "start_pos": Vector2(96.0, float(height_tiles - 3) * TILE),
		"hazard": "lava" if cinder else str(reg.hazard), "bg": "r6" if cinder else str(reg.bg),
		"sections": [], "enemies": [], "chests": [], "checkpoints": [], "lore": [], "shrines": [],
		"events": [], "props": [], "movers": [], "ladders": [], "boss_arenas": [],
		"secret_walls": [], "cinder": cinder, "accessible": true, "validation": {},
	}
	var normal_pool: Array = []
	for id in reg.enemies:
		if not id in reg.ranged:
			normal_pool.append(id)
	if normal_pool.is_empty():
		normal_pool = reg.enemies.duplicate()
	var ranged_pool: Array = reg.ranged.duplicate()
	if ranged_pool.is_empty():
		ranged_pool = reg.enemies.duplicate()
	var elite_pool: Array = reg.elite.duplicate()
	if elite_pool.is_empty():
		elite_pool = normal_pool.duplicate()
	var floor_world_y: float = float(height_tiles - 3) * TILE
	var ox := 0
	var section_markers: Array = []
	for si in range(section_names.size()):
		var tname: String = section_names[si]
		var rows: Array = template_rows(tname)
		var th: int = rows.size()
		var tw: int = str(rows[0]).length()
		var oy: int = height_tiles - th   # bottom-aligned
		var sec_info := {"index": si, "x0": ox, "x1": ox + tw - 1, "y0": oy, "y1": height_tiles - 1, "name": tname, "template": tname}
		out.sections.append(sec_info)
		var marker_acc := {"P": [], "x": [], "a": [], "e": [], "C": [], "K": [], "O": [], "S": [], "N": [], "T": [], "E": [], "B": [], "H": [], "V": [], "m": [], "n": []}
		for ly in range(th):
			var row: String = str(rows[ly])
			for lx in range(tw):
				var ch: String = row[lx]
				var wx: int = ox + lx
				var wy: int = oy + ly
				var idx: int = wy * width_tiles + wx
				match ch:
					"#": grid[idx] = SOLID
					"=": grid[idx] = PLATFORM
					"L": grid[idx] = LADDER
					"b": grid[idx] = BREAK_PLAT
					"Q":
						grid[idx] = BREAK_WALL
						out.secret_walls.append({"tx": wx, "ty": wy, "section": si, "broken": false})
					"^": grid[idx] = SPIKE
					"~": grid[idx] = LIQUID
					".": grid[idx] = VOID_ID
					_:
						grid[idx] = VOID_ID
						if marker_acc.has(ch):
							marker_acc[ch].append(Vector2i(wx, wy))
		# process markers now that section offsets are known
		for p in marker_acc["P"]:
			out.start_pos = Vector2((p.x + 0.5) * TILE, float(p.y + 1) * TILE)
		for p in marker_acc["x"]:
			out.enemies.append({"id": str(normal_pool[rng.randi_range(0, normal_pool.size() - 1)]), "pos": Vector2((p.x + 0.5) * TILE, float(p.y + 1) * TILE), "elite": false, "section": si})
		for p in marker_acc["a"]:
			out.enemies.append({"id": str(ranged_pool[rng.randi_range(0, ranged_pool.size() - 1)]), "pos": Vector2((p.x + 0.5) * TILE, float(p.y + 1) * TILE), "elite": false, "section": si})
		for p in marker_acc["e"]:
			out.enemies.append({"id": str(elite_pool[rng.randi_range(0, elite_pool.size() - 1)]), "pos": Vector2((p.x + 0.5) * TILE, float(p.y + 1) * TILE), "elite": true, "section": si})
		for p in marker_acc["C"]:
			out.chests.append({"pos": Vector2((p.x + 0.5) * TILE, float(p.y + 1) * TILE), "section": si, "opened": false, "secret": false})
		for p in marker_acc["K"]:
			out.checkpoints.append({"pos": Vector2((p.x + 0.5) * TILE, float(p.y + 1) * TILE), "section": si, "active": false})
		for p in marker_acc["O"]:
			out.lore.append({"pos": Vector2((p.x + 0.5) * TILE, float(p.y + 1) * TILE), "section": si, "lore_id": "", "read": false, "secret": false})
		for p in marker_acc["S"]:
			out.shrines.append({"pos": Vector2((p.x + 0.5) * TILE, float(p.y + 1) * TILE), "section": si, "used": false})
		for p in marker_acc["N"]:
			out.events.append({"pos": Vector2((p.x + 0.5) * TILE, float(p.y + 1) * TILE), "section": si, "kind": "", "done": false, "spawned": false})
		for p in marker_acc["T"]:
			out.props.append({"kind": 8, "pos": Vector2((p.x + 0.5) * TILE, float(p.y + 1) * TILE - 8.0), "section": si})
		# moving platforms from m/n pairs
		var ms: Array = marker_acc["m"]
		var ns: Array = marker_acc["n"]
		for k in range(mini(ms.size(), ns.size())):
			var a: Vector2i = ms[k]
			var b: Vector2i = ns[k]
			out.movers.append({"a": Vector2((a.x + 0.5) * TILE, float(a.y + 1) * TILE), "b": Vector2((b.x + 0.5) * TILE, float(b.y + 1) * TILE), "speed": 95.0, "phase": 0.0, "section": si})
		# boss arenas
		if tname == "boss_arena":
			var arena := _arena_desc(out, si, ox, oy, tw, th, cinder, region_id, false)
			if not marker_acc["E"].is_empty():
				var e: Vector2i = marker_acc["E"][0]
				arena["trigger_x"] = float(ox + e.x) * TILE + 30.0
			if not marker_acc["B"].is_empty():
				var b: Vector2i = marker_acc["B"][0]
				arena["spawn_pos"] = Vector2(float(ox + b.x) * TILE + 16.0, floor_world_y)
			out.boss_arenas.append(arena)
		elif tname == "heart_chamber":
			var harena := _arena_desc(out, si, ox, oy, tw, th, true, region_id, true)
			harena["kind"] = "heart"
			harena["boss_id"] = "shattered_soul"
			harena["trigger_x"] = 0.0  # triggered by interacting with the mirror gate
			harena["spawn_pos"] = Vector2(float(ox + tw - 4) * TILE, floor_world_y)
			harena["hidden"] = true
			harena["arena"] = Rect2(float(ox + 5) * TILE, float(oy + 2) * TILE, float(tw - 7) * TILE, floor_world_y - float(oy + 2) * TILE)
			out.boss_arenas.append(harena)
			# altar & mirror marker positions
			if not marker_acc["H"].is_empty():
				var hp: Vector2i = marker_acc["H"][0]
				arena_marker = Vector2((hp.x + 0.5) * TILE, float(hp.y + 1) * TILE)
				out["heart_pos"] = arena_marker
				harena["gate_l"] = float(ox + 5) * TILE
				harena["gate_r"] = float(ox + tw - 2) * TILE
			if not marker_acc["V"].is_empty():
				var vp: Vector2i = marker_acc["V"][0]
				out["mirror_pos"] = Vector2((vp.x + 0.5) * TILE, float(vp.y + 1) * TILE)
			if not marker_acc["E"].is_empty():
				var ep: Vector2i = marker_acc["E"][0]
				harena["interact_x"] = float(ox + ep.x) * TILE + 16.0
		elif tname == "antechamber":
			# the shining exit door stands at the right of the antechamber, just before the
			# guardian arena — the player can press [E] at it without clearing the level or the boss
			out["exit_pos"] = Vector2((float(ox) + float(tw) - 2.5) * TILE, floor_world_y)
		ox += tw
	# end-of-level shining door (region mode): themed after the region that follows this one
	if not cinder and out.boss_arenas.size() > 0:
		if out.get("exit_pos", Vector2.ZERO) == Vector2.ZERO:
			var ea: Dictionary = out.boss_arenas[0]
			out["exit_pos"] = ea.get("exit_pos", Vector2.ZERO)
		out["exit_region"] = DB.next_region_id(region_id)
	# ladders from grid
	for x in range(width_tiles):
		var y := 0
		while y < height_tiles:
			if grid[y * width_tiles + x] == LADDER:
				var y0 := y
				while y < height_tiles and grid[y * width_tiles + x] == LADDER:
					y += 1
				out.ladders.append(Rect2(float(x) * TILE, float(y0) * TILE, TILE, float(y - y0) * TILE))
			else:
				y += 1
	# assign lore ids
	_assign_lore(out, cinder, region_id, rng)
	if cinder:
		# cinderheart: minimal events, none in boss arenas; still validated for traversal
		out.events.clear()
		var reach_c: Dictionary = compute_reachability(grid, width_tiles, height_tiles, out.start_pos, false)
		var val_c := validate(out, reach_c)
		out.validation = val_c
		out.accessible = bool(val_c.ok)
		out["reach_tiles"] = reach_c.size()
	else:
		_assign_events(out, rng, normal_pool, elite_pool)
		# secret flags & accessibility validation
		var reach: Dictionary = compute_reachability(grid, width_tiles, height_tiles, out.start_pos, false)
		_mark_secrets_and_extra(out, reach, width_tiles, height_tiles, rng, normal_pool, elite_pool)
		var val := validate(out, reach)
		out.validation = val
		out.accessible = bool(val.ok)
		out["reach_tiles"] = reach.size()
	# extra decorative props for region flavour (drawn behind gameplay, no collision)
	_add_decor_props(out, rng, cinder, region_id)
	return out


static var arena_marker: Vector2 = Vector2.ZERO


static func _arena_desc(out: Dictionary, si: int, ox: int, oy: int, tw: int, th: int, cinder: bool, region_id: String, hidden: bool) -> Dictionary:
	var floor_world_y: float = float(int(out.height) - 3) * TILE
	var boss_id: String = ""
	if hidden:
		boss_id = "shattered_soul"
	elif cinder:
		boss_id = "flame_devourer" if si == 1 else "forgotten_king"
	else:
		boss_id = str(DB.region(region_id).boss)
	return {
		"boss_id": boss_id, "section": si, "hidden": hidden, "kind": "boss",
		"trigger_x": float(ox + 6) * TILE + 16.0,
		"spawn_pos": Vector2(float(ox + tw - 5) * TILE, floor_world_y),
		"arena": Rect2(float(ox + 5) * TILE, float(oy + 2) * TILE, float(tw - 10) * TILE, floor_world_y - float(oy + 2) * TILE),
		"gate_l": float(ox + 4) * TILE + 16.0,
		"gate_r": float(ox + tw - 4) * TILE - 16.0,
		"exit_pos": Vector2(float(ox + tw - 2) * TILE + 16.0, floor_world_y),
		"floor_y": floor_world_y, "defeated": false, "started": false,
		"label": "Boss",
	}


static func _assign_lore(out: Dictionary, cinder: bool, region_id: String, rng: RandomNumberGenerator) -> void:
	if out.lore.is_empty():
		return
	var major_id: String = "" if cinder else DB.major_lore_for_region(region_id)
	var region_pool: Array = []
	var generic_pool: Array = []
	for lid in DB.LORE_ORDER:
		if lid == major_id:
			continue
		var ld: Dictionary = DB.LORE[lid]
		if ld.kind == "major":
			continue
		if str(ld.region) == region_id and not cinder:
			region_pool.append(lid)
		elif str(ld.region) == "" or cinder:
			generic_pool.append(lid)
	# prefer unlearned lore, then known (re-readable)
	var unlearned := []
	for lid in region_pool:
		if not lid in Profile.lore_found:
			unlearned.append(lid)
	_shuffle(unlearned, rng)
	var unlearned_gen := []
	for lid in generic_pool:
		if not lid in Profile.lore_found:
			unlearned_gen.append(lid)
	_shuffle(unlearned_gen, rng)
	var pool: Array = []
	pool.append_array(unlearned)
	pool.append_array(unlearned_gen)
	pool.append_array(region_pool)
	pool.append_array(generic_pool)
	# major lore goes to a later "antechamber" tablet so it is hard to miss
	var major_slot := 0
	for i in range(out.lore.size()):
		if str(out.sections[int(out.lore[i].section)].template) == "antechamber":
			major_slot = i
			break
	var used := {}
	var pi := 0
	for i in range(out.lore.size()):
		var lid2 := ""
		if i == major_slot and major_id != "":
			lid2 = major_id
		else:
			while pi < pool.size():
				var cand: String = pool[pi]
				pi += 1
				if not used.has(cand):
					lid2 = cand
					break
			if lid2 == "":
				lid2 = str(pool[rng.randi_range(0, pool.size() - 1)]) if not pool.is_empty() else "minor_shattering"
		used[lid2] = true
		out.lore[i].lore_id = lid2


static func _assign_events(out: Dictionary, rng: RandomNumberGenerator, normal_pool: Array, elite_pool: Array) -> void:
	var anchors: Array = out.events
	# guarantee at least two random event anchors on non-boss sections
	var want: int = 2
	if anchors.size() < want:
		var w: int = int(out.width)
		var h: int = int(out.height)
		var grid: PackedByteArray = out.grid
		var tries := 0
		while anchors.size() < want and tries < 120:
			tries += 1
			var si: int = rng.randi_range(1, maxi(out.sections.size() - 2, 1))
			var sec: Dictionary = out.sections[si]
			if sec.template in ["boss_arena", "heart_chamber"]:
				continue
			var tx: int = rng.randi_range(int(sec.x0) + 5, int(sec.x1) - 5)
			var ty: int = h - 4
			if grid[ty * w + tx] != VOID_ID:
				continue
			if grid[(ty + 1) * w + tx] != SOLID:
				continue
			if grid[(ty - 1) * w + tx] != VOID_ID:
				continue
			var pos := Vector2((tx + 0.5) * TILE, float(ty + 1) * TILE)
			var too_close := false
			for a in anchors:
				if a.pos.distance_to(pos) < 220.0:
					too_close = true
					break
			for c in out.checkpoints:
				if c.pos.distance_to(pos) < 150.0:
					too_close = true
			if too_close:
				continue
			anchors.append({"pos": pos, "section": si, "kind": "", "done": false, "spawned": false})
	# assign kinds: prefer merchant + knight when relevant, no duplicates
	var kinds: Array = []
	var merchant_chance: float = 0.72
	if anchors.size() > 0 and rng.randf() < merchant_chance:
		kinds.append("merchant_trapped")
	if not "lost_knight" in kinds and anchors.size() > kinds.size():
		var kc: float = Profile.knight_field_appearance_chance()
		if kc > 0.0 and rng.randf() < kc:
			kinds.append("lost_knight")
	var bag: Array = EVENT_KINDS.duplicate()
	_shuffle(bag, rng)
	for k in bag:
		if kinds.size() >= anchors.size():
			break
		if k in kinds:
			continue
		if k == "lost_knight":
			continue
		if k == "merchant_trapped" and kinds.has("merchant_trapped"):
			continue
		kinds.append(k)
	for i in range(anchors.size()):
		anchors[i].kind = kinds[i] if i < kinds.size() else str(bag[i % bag.size()])


static func _mark_secrets_and_extra(out: Dictionary, reach: Dictionary, w: int, h: int, rng: RandomNumberGenerator, normal_pool: Array, elite_pool: Array) -> void:
	for c in out.chests:
		if not reach.has(_cell_key(c.pos.x, c.pos.y, w, h)):
			c.secret = true
	for l in out.lore:
		if not reach.has(_cell_key(l.pos.x, l.pos.y, w, h)):
			l.secret = true


static func _add_decor_props(out: Dictionary, rng: RandomNumberGenerator, cinder: bool, region_id: String) -> void:
	# background props placed strictly in empty cells two tiles above a support/floor
	var w: int = int(out.width)
	var h: int = int(out.height)
	var grid: PackedByteArray = out.grid
	var theme_props: Array = []
	if cinder || region_id == "ashen_citadel":
		theme_props = [9, 10, 19, 20, 23, 30, 15]
	elif region_id == "sunken_cathedral":
		theme_props = [16, 17, 10, 29, 19, 11, 20]
	elif region_id == "cursed_forest":
		theme_props = [18, 13, 14, 31, 12, 11, 5]
	elif region_id == "hollow_mines":
		theme_props = [12, 22, 23, 19, 32, 5, 20]
	elif region_id == "gloomroot_warrens":
		theme_props = [18, 13, 14, 31, 12, 11, 23]
	elif region_id == "frostveil_depths":
		theme_props = [16, 17, 10, 29, 32, 19, 20]
	elif region_id == "sundered_heaven":
		theme_props = [16, 17, 10, 29, 19, 11, 20]
	elif region_id == "devils_maw":
		theme_props = [9, 10, 19, 20, 23, 30, 15]
	elif region_id == "throne_of_ruin":
		theme_props = [16, 17, 10, 29, 23, 20, 15]
	else:
		theme_props = [10, 9, 19, 11, 20, 15, 5]
	for si in range(1, out.sections.size() - 1):
		var sec: Dictionary = out.sections[si]
		var count: int = 2 + rng.randi_range(0, 2)
		var attempts := 0
		var placed := 0
		while placed < count and attempts < 40:
			attempts += 1
			var tx: int = rng.randi_range(int(sec.x0) + 2, int(sec.x1) - 2)
			var ty: int = h - 5 - rng.randi_range(0, 2)
			if ty < int(sec.y0) + 3:
				continue
			# background prop cells are walkable; only place where no marker/tile exists and not near floor action
			var i0: int = ty * w + tx
			if grid[i0] != VOID_ID or grid[(ty + 1) * w + tx] != VOID_ID:
				continue
			if grid[(ty + 2) * w + tx] != SOLID:
				continue
			var blocked := false
			for pr in out.props:
				if absf(pr.pos.x - (tx + 0.5) * TILE) < 70.0 and absf(pr.pos.y - float(ty + 1) * TILE) < 70.0:
					blocked = true
					break
			if blocked: continue
			out.props.append({"kind": int(theme_props[rng.randi_range(0, theme_props.size() - 1)]), "pos": Vector2((tx + 0.5) * TILE, float(ty + 1) * TILE), "section": si, "decor": true})
			placed += 1


static func _shuffle(arr: Array, rng: RandomNumberGenerator) -> void:
	for i in range(arr.size() - 1, 0, -1):
		var j: int = rng.randi_range(0, i)
		var tmp = arr[i]
		arr[i] = arr[j]
		arr[j] = tmp


# ===========================================================================
# ACCESSIBILITY VALIDATION
# ===========================================================================
static func _cell_key(px: float, py: float, w: int, h: int) -> int:
	# markers stand with feet on the top edge of the support tile; the standable cell is one above
	var tx: int = int(floor(px / TILE))
	var ty: int = int(floor((py - 2.0) / TILE))
	if tx < 0: tx = 0
	if tx >= w: tx = w - 1
	if ty < 0: ty = 0
	if ty >= h: ty = h - 1
	return ty * w + tx


static func _passable_tile(v: int, break_walls: bool) -> bool:
	if v == SOLID: return false
	if v == BREAK_WALL: return break_walls
	return true


static func _support_tile(v: int) -> bool:
	return v == SOLID or v == PLATFORM or v == BREAK_PLAT or v == BREAK_WALL


static func _is_standable(grid: PackedByteArray, w: int, h: int, x: int, y: int, break_walls: bool = false) -> bool:
	if x < 0 or x >= w or y < 0 or y >= h:
		return false
	var v: int = grid[y * w + x]
	if not _passable_tile(v, break_walls):
		return false
	if y + 1 >= h:
		return v == LADDER
	var below: int = grid[(y + 1) * w + x]
	if _support_tile(below):
		return true
	if v == LADDER and below == LADDER:
		return true
	return false


static func compute_reachability(grid: PackedByteArray, w: int, h: int, start_pos: Vector2, break_walls: bool = false) -> Dictionary:
	var seen := {}
	var start_key: int = _cell_key(start_pos.x, start_pos.y, w, h)
	var sx: int = start_key % w
	var sy: int = int(start_key / w)
	if not _is_standable(grid, w, h, sx, sy, break_walls):
		# try one tile around for robustness
		var found := false
		for dx in [-1, 1, 0]:
			for dy in [0, -1, 1]:
				if _is_standable(grid, w, h, sx + dx, sy + dy, break_walls):
					sx += dx; sy += dy; found = true; break
			if found: break
	var queue: Array = [Vector2i(sx, sy)]
	seen[sy * w + sx] = true
	var head := 0
	while head < queue.size():
		var cur: Vector2i = queue[head]
		head += 1
		var x: int = cur.x
		var y: int = cur.y
		var cands: Array = []
		# walk / step up one tile
		for d in [-1, 1]:
			if _is_standable(grid, w, h, x + d, y, break_walls):
				cands.append(Vector2i(x + d, y))
			if _is_standable(grid, w, h, x + d, y - 1, break_walls) and _passable_tile(_tile_at(grid, w, h, x + d, y - 2), break_walls) and _passable_tile(_tile_at(grid, w, h, x, y - 1), break_walls):
				cands.append(Vector2i(x + d, y - 1))
		# walk off ledges and fall with horizontal drift
		for d in [-1, 1]:
			for drift in range(0, 5):
				var cx: int = x + d * (drift + 1)
				if not _passable_tile(_tile_at(grid, w, h, cx, y), break_walls) or not _passable_tile(_tile_at(grid, w, h, cx, y - 1), break_walls):
					break
				if _is_standable(grid, w, h, cx, y, break_walls):
					cands.append(Vector2i(cx, y))
					break
				var yy: int = y + 1
				while yy < h and _passable_tile(_tile_at(grid, w, h, cx, yy), break_walls):
					if _is_standable(grid, w, h, cx, yy, break_walls):
						cands.append(Vector2i(cx, yy))
						break
					yy += 1
		# jump: 5 tile horizontal reach, up to 2 tiles up, landing up to 8 tiles below
		for dx in range(-5, 6):
			for up in range(0, 3):
				var ytop: int = y - up
				var ok := true
				for k in range(1, up + 2):
					if not _passable_tile(_tile_at(grid, w, h, x, y - k), break_walls):
						ok = false
						break
				if not ok:
					continue
				var step: int = 1 if dx > 0 else -1
				var cx2: int = x
				while cx2 != x + dx + step:
					if not _passable_tile(_tile_at(grid, w, h, cx2, ytop), break_walls) or not _passable_tile(_tile_at(grid, w, h, cx2, ytop - 1), break_walls):
						ok = false
						break
					cx2 += step
				if not ok:
					continue
				for yy2 in range(ytop, mini(ytop + 9, h)):
					if not _passable_tile(_tile_at(grid, w, h, x + dx, yy2), break_walls):
						break
					if _is_standable(grid, w, h, x + dx, yy2, break_walls):
						cands.append(Vector2i(x + dx, yy2))
						break
		# ladders
		if _tile_at(grid, w, h, x, y) == LADDER:
			if _tile_at(grid, w, h, x, y - 1) == LADDER and _is_standable(grid, w, h, x, y - 1, break_walls):
				cands.append(Vector2i(x, y - 1))
			if _tile_at(grid, w, h, x, y + 1) == LADDER and _is_standable(grid, w, h, x, y + 1, break_walls):
				cands.append(Vector2i(x, y + 1))
			for d in [-1, 1]:
				if _is_standable(grid, w, h, x + d, y, break_walls):
					cands.append(Vector2i(x + d, y))
		for c in cands:
			var kk: int = c.y * w + c.x
			if not seen.has(kk) and _is_standable(grid, w, h, c.x, c.y, break_walls):
				seen[kk] = true
				queue.append(c)
	return seen


static func _tile_at(grid: PackedByteArray, w: int, h: int, x: int, y: int) -> int:
	if x < 0 or x >= w or y < 0 or y >= h:
		return SOLID
	return grid[y * w + x]


static func validate(out: Dictionary, reach: Dictionary) -> Dictionary:
	var w: int = int(out.width)
	var h: int = int(out.height)
	var problems: Array = []
	var important: Array = []
	for c in out.chests:
		if not c.secret:
			important.append({"name": "chest", "pos": c.pos, "section": c.section})
	for k in out.checkpoints:
		important.append({"name": "checkpoint", "pos": k.pos, "section": k.section})
	for l in out.lore:
		if not l.secret:
			important.append({"name": "lore " + str(l.lore_id), "pos": l.pos, "section": l.section})
	for s in out.shrines:
		important.append({"name": "shrine", "pos": s.pos, "section": s.section})
	for ev in out.events:
		important.append({"name": "event " + str(ev.kind), "pos": ev.pos, "section": ev.section})
	for a in out.boss_arenas:
		if not a.hidden:
			var trigger_key: int = _cell_key(float(a.trigger_x), float(a.spawn_pos.y), w, h)
			if not reach.has(trigger_key):
				problems.append("boss trigger unreachable in section %d" % int(a.section))
	for item in important:
		var key: int = _cell_key(item.pos.x, item.pos.y, w, h)
		if not reach.has(key):
			problems.append("%s unreachable at section %d" % [item.name, int(item.section)])
	# main path: reach last non-hidden section's right side (or heart altar)
	var last_sec: Dictionary = out.sections[out.sections.size() - 1]
	var goal_x: float = float(int(last_sec.x1) - 2) * TILE
	var goal_y: float = float(h - 3) * TILE
	if not reach.has(_cell_key(goal_x, goal_y, w, h)):
		problems.append("exit unreachable")
	# the shining door must always be reachable without fighting anything
	var exit_pos: Vector2 = out.get("exit_pos", Vector2.ZERO)
	if exit_pos != Vector2.ZERO:
		if not reach.has(_cell_key(exit_pos.x, exit_pos.y, w, h)):
			problems.append("shining door unreachable")
	return {"ok": problems.is_empty(), "problems": problems, "reachable_tiles": reach.size()}


# ===========================================================================
# SANCTUARY HUB
# ===========================================================================
static func _build_sanctuary() -> Dictionary:
	var w := 46
	var h := 24
	var grid := PackedByteArray()
	grid.resize(w * h)
	for i in range(grid.size()):
		grid[i] = SOLID
	# carve the hall: rows 2..20, columns 1..44, with a domed ceiling
	for y in range(2, 21):
		for x in range(1, 45):
			grid[y * w + x] = VOID_ID
	# raised one-way balconies
	for x in range(5, 11):
		grid[17 * w + x] = PLATFORM
	for x in range(35, 41):
		grid[17 * w + x] = PLATFORM
	for x in range(18, 28):
		grid[13 * w + x] = PLATFORM
	# ladders to balconies
	for y in range(16, 21):
		grid[y * w + 8] = LADDER
	for y in range(16, 21):
		grid[y * w + 38] = LADDER
	for y in range(12, 21):
		grid[y * w + 20] = LADDER
	for y in range(12, 21):
		grid[y * w + 26] = LADDER
	var ladders: Array = []
	for x in [8, 38, 20, 26]:
		var y0: int = 16 if x in [8, 38] else 12
		ladders.append(Rect2(float(x) * TILE, float(y0) * TILE, TILE, float(21 - y0) * TILE))
	var floor_y: float = 21.0 * TILE
	var out := {
		"mode": "sanctuary", "region": "sanctuary", "roster_region": "", "seed": 0,
		"width": w, "height": h, "grid": grid, "start_pos": Vector2(23.5 * TILE, floor_y),
		"hazard": "none", "bg": "sanctuary", "sections": [{"index": 0, "x0": 0, "x1": w - 1, "y0": 0, "y1": h - 1, "name": "sanctuary", "template": "sanctuary"}],
		"enemies": [], "chests": [], "checkpoints": [], "lore": [], "shrines": [], "events": [], "props": [], "movers": [], "ladders": ladders,
		"boss_arenas": [], "secret_walls": [], "cinder": false, "accessible": true, "validation": {"ok": true, "problems": []},
		"npcs": [
			{"id": "orla", "name": "Orla, the Blacksmith", "role": "blacksmith", "pos": Vector2(8.5 * TILE, floor_y)},
			{"id": "archivist", "name": "The Archivist", "role": "archivist", "pos": Vector2(15.5 * TILE, floor_y)},
			{"id": "vesper", "name": "Vesper, the Merchant", "role": "merchant", "pos": Vector2(20.5 * TILE, floor_y)},
			{"id": "morgrave", "name": "Morgrave, the Bonekeeper", "role": "bonekeeper", "pos": Vector2(28.5 * TILE, floor_y)},
			{"id": "carrow", "name": "Ser Carrow, the Lost Knight", "role": "knight", "pos": Vector2(34.5 * TILE, floor_y)},
			{"id": "flame_child", "name": "The Flame Child", "role": "flame_child", "pos": Vector2(39.0 * TILE, floor_y)},
		],
		"portal_pos": Vector2(3.5 * TILE, floor_y),
		"next_door_pos": Vector2(43.0 * TILE, floor_y),
		"campfire_pos": Vector2(24.0 * TILE, floor_y),
	}
	for tx in [2, 6, 12, 18, 24, 31, 35]:
		out.props.append({"kind": 8, "pos": Vector2((tx + 0.5) * TILE, floor_y - 100.0), "section": 0, "decor": true})
	for tx in [13, 30]:
		out.props.append({"kind": 10, "pos": Vector2((tx + 0.5) * TILE, floor_y), "section": 0, "decor": true})
	out.props.append({"kind": 9, "pos": Vector2(12.5 * TILE, floor_y), "section": 0, "decor": true})
	out.props.append({"kind": 9, "pos": Vector2(31.5 * TILE, floor_y), "section": 0, "decor": true})
	out.props.append({"kind": 27, "pos": Vector2(16.5 * TILE, floor_y), "section": 0, "decor": true})
	return out
