extends Node
## Cfg - settings, input map and lightweight display configuration for ASHENBOUND.

const SETTINGS_PATH := "user://settings.cfg"
const ACTIONS := {
	"move_left": [KEY_A, KEY_LEFT],
	"move_right": [KEY_D, KEY_RIGHT],
	"move_up": [KEY_W, KEY_UP],
	"move_down": [KEY_S, KEY_DOWN],
	"jump": [KEY_SPACE],
	"dash": [KEY_SHIFT, KEY_C],
	"attack": [KEY_J],
	"heavy": [KEY_K],
	"parry": [KEY_L],
	"special": [KEY_R],
	"ultimate": [KEY_T],
	"heal": [KEY_Q, KEY_F],
	"interact": [KEY_E],
	"swap_weapon": [KEY_X],
	"inventory": [KEY_I],
	"map": [KEY_M],
	"quests": [KEY_TAB],
	"pause": [KEY_ESCAPE],
}

var graphics: String = "medium"
var fullscreen: bool = false
var vsync: bool = true
var fps_limit: int = 60
var show_fps: bool = true
var screen_shake: bool = true
var hitstop: bool = true
var damage_numbers: bool = true
var aim_mode: String = "auto" # auto | mouse
var vol_master: float = 0.9
var vol_music: float = 0.65
var vol_sfx: float = 0.85

signal changed


func _enter_tree() -> void:
	setup_input()
	load_settings()


func setup_input() -> void:
	for action in ACTIONS:
		if not InputMap.has_action(action):
			InputMap.add_action(action, 0.35)
		for key in ACTIONS[action]:
			_add_key(action, key)
	# mouse bindings
	_add_mouse("attack", MOUSE_BUTTON_LEFT)
	_add_mouse("heavy", MOUSE_BUTTON_RIGHT)
	_add_mouse("dash", MOUSE_BUTTON_MIDDLE)
	# a few gamepad bindings for play comfort
	_add_joy("jump", JOY_BUTTON_A)
	_add_joy("dash", JOY_BUTTON_B)
	_add_joy("attack", JOY_BUTTON_X)
	_add_joy("heavy", JOY_BUTTON_Y)
	_add_joy("parry", JOY_BUTTON_LEFT_SHOULDER)
	_add_joy("special", JOY_BUTTON_RIGHT_SHOULDER)
	_add_joy("interact", JOY_BUTTON_BACK)
	_add_joy("pause", JOY_BUTTON_START)
	_add_joy("heal", JOY_BUTTON_DPAD_UP)
	_add_joy("ultimate", JOY_BUTTON_DPAD_DOWN)
	_add_joy("swap_weapon", JOY_BUTTON_DPAD_RIGHT)
	# stick / dpad movement
	_add_joy_axis("move_left", JOY_AXIS_LEFT_X, -1.0)
	_add_joy_axis("move_right", JOY_AXIS_LEFT_X, 1.0)
	_add_joy_axis("move_up", JOY_AXIS_LEFT_Y, -1.0)
	_add_joy_axis("move_down", JOY_AXIS_LEFT_Y, 1.0)


func _add_key(action: String, key: int) -> void:
	var ev := InputEventKey.new()
	ev.physical_keycode = key
	ev.keycode = key
	if not InputMap.action_has_event(action, ev):
		InputMap.action_add_event(action, ev)


func _add_mouse(action: String, button: int) -> void:
	var ev := InputEventMouseButton.new()
	ev.button_index = button
	if not InputMap.action_has_event(action, ev):
		InputMap.action_add_event(action, ev)


func _add_joy(action: String, button: int) -> void:
	var ev := InputEventJoypadButton.new()
	ev.button_index = button
	if not InputMap.action_has_event(action, ev):
		InputMap.action_add_event(action, ev)


func _add_joy_axis(action: String, axis: int, value: float) -> void:
	var ev := InputEventJoypadMotion.new()
	ev.axis = axis
	ev.axis_value = value
	if not InputMap.action_has_event(action, ev):
		InputMap.action_add_event(action, ev)


func load_settings() -> void:
	var cf := ConfigFile.new()
	if cf.load(SETTINGS_PATH) == OK:
		graphics = str(cf.get_value("settings", "graphics", graphics))
		fullscreen = bool(cf.get_value("settings", "fullscreen", fullscreen))
		vsync = bool(cf.get_value("settings", "vsync", vsync))
		fps_limit = int(cf.get_value("settings", "fps_limit", fps_limit))
		show_fps = bool(cf.get_value("settings", "show_fps", show_fps))
		screen_shake = bool(cf.get_value("settings", "screen_shake", screen_shake))
		hitstop = bool(cf.get_value("settings", "hitstop", hitstop))
		damage_numbers = bool(cf.get_value("settings", "damage_numbers", damage_numbers))
		aim_mode = str(cf.get_value("settings", "aim_mode", aim_mode))
		vol_master = float(cf.get_value("settings", "vol_master", vol_master))
		vol_music = float(cf.get_value("settings", "vol_music", vol_music))
		vol_sfx = float(cf.get_value("settings", "vol_sfx", vol_sfx))
	if not graphics in ["low", "medium", "high"]:
		graphics = "medium"
	if not aim_mode in ["auto", "mouse"]:
		aim_mode = "auto"


func save_settings() -> void:
	var cf := ConfigFile.new()
	cf.set_value("settings", "graphics", graphics)
	cf.set_value("settings", "fullscreen", fullscreen)
	cf.set_value("settings", "vsync", vsync)
	cf.set_value("settings", "fps_limit", fps_limit)
	cf.set_value("settings", "show_fps", show_fps)
	cf.set_value("settings", "screen_shake", screen_shake)
	cf.set_value("settings", "hitstop", hitstop)
	cf.set_value("settings", "damage_numbers", damage_numbers)
	cf.set_value("settings", "aim_mode", aim_mode)
	cf.set_value("settings", "vol_master", vol_master)
	cf.set_value("settings", "vol_music", vol_music)
	cf.set_value("settings", "vol_sfx", vol_sfx)
	cf.save(SETTINGS_PATH)


func apply_window() -> void:
	Engine.max_fps = 0 if fps_limit <= 0 else fps_limit
	if DisplayServer.get_name() == "headless":
		return
	var win := get_window()
	if win:
		win.mode = Window.MODE_FULLSCREEN if fullscreen else Window.MODE_WINDOWED
		if not fullscreen and (win.size.x > 1500 or win.size.y > 900 or win.size.x < 900):
			win.size = Vector2i(1280, 720)
		win.content_scale_size = Vector2i(1280, 720)
		win.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
		win.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_KEEP
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if vsync else DisplayServer.VSYNC_DISABLED)


func fx_level() -> int:
	return {"low": 0, "medium": 1, "high": 2}.get(graphics, 1)


func set_graphics(value: String) -> void:
	graphics = value
	save_settings()
	apply_window()
	changed.emit()


func set_setting(key: String, value: Variant) -> void:
	if key in ["graphics", "fullscreen", "vsync", "fps_limit", "show_fps", "screen_shake", "hitstop", "damage_numbers", "aim_mode", "vol_master", "vol_music", "vol_sfx"]:
		set(key, value)
		save_settings()
		if key in ["fullscreen", "vsync", "fps_limit", "graphics"]:
			apply_window()
		if key.begins_with("vol_"):
			Sfx.apply_volumes()
		changed.emit()


func key_label(action: String) -> String:
	var names := {
		"move_left": "A / ←", "move_right": "D / →", "move_up": "W / ↑", "move_down": "S / ↓",
		"jump": "Space", "dash": "Shift / C", "attack": "J / LMB", "heavy": "K / RMB",
		"parry": "L", "special": "R", "ultimate": "T", "heal": "Q / F", "interact": "E",
		"swap_weapon": "X", "inventory": "I", "map": "M", "quests": "Tab", "pause": "Esc",
	}
	return names.get(action, action)
