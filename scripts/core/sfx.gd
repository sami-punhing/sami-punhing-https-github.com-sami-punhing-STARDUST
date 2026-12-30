extends Node
## Sfx - pooled sound effects and crossfading music for ASHENBOUND.
## Assets live in res://assets/audio/{sfx,music}. Missing files are ignored gracefully.

const SFX_DIR := "res://assets/audio/sfx/"
const MUSIC_DIR := "res://assets/audio/music/"
const POOL_SIZE := 14

var _streams: Dictionary = {}
var _missing: Dictionary = {}
var _pool: Array = []
var _next_player: int = 0
var _music_a: AudioStreamPlayer
var _music_b: AudioStreamPlayer
var _music_active: AudioStreamPlayer
var _music_name: String = ""
var _music_cache: Dictionary = {}
var _last_played: Dictionary = {}
var _music_tween: Tween


func _ready() -> void:
	_ensure_bus("Music")
	_ensure_bus("SFX")
	_setup_players()
	apply_volumes()


func _ensure_bus(bus_name: String) -> void:
	if AudioServer.get_bus_index(bus_name) == -1:
		AudioServer.add_bus()
		var idx := AudioServer.bus_count - 1
		AudioServer.set_bus_name(idx, bus_name)
		AudioServer.set_bus_send(idx, "Master")


func _setup_players() -> void:
	for i in range(POOL_SIZE):
		var p := AudioStreamPlayer.new()
		p.bus = "SFX"
		p.process_mode = Node.PROCESS_MODE_ALWAYS
		add_child(p)
		_pool.append(p)
	_music_a = AudioStreamPlayer.new()
	_music_a.bus = "Music"
	_music_a.process_mode = Node.PROCESS_MODE_ALWAYS
	add_child(_music_a)
	_music_b = AudioStreamPlayer.new()
	_music_b.bus = "Music"
	_music_b.process_mode = Node.PROCESS_MODE_ALWAYS
	add_child(_music_b)
	_music_active = _music_a


func apply_volumes() -> void:
	_set_bus_lin("Master", Cfg.vol_master)
	_set_bus_lin("Music", Cfg.vol_music)
	_set_bus_lin("SFX", Cfg.vol_sfx)


func _set_bus_lin(bus_name: String, value: float) -> void:
	var idx := AudioServer.get_bus_index(bus_name)
	if idx == -1:
		return
	AudioServer.set_bus_mute(idx, value <= 0.001)
	AudioServer.set_bus_volume_db(idx, linear_to_db(clampf(maxf(value, 0.001), 0.001, 1.5)))


const SFX_ALIASES := {
	"buy": "purchase",
	"forge": "equip",
	"loot_rare": "reward",
	"lore_major": "reward",
	"ui_click": "ui_confirm",
	"confirm": "ui_confirm",
	"open": "open_map",
	"flame_child": "voice_flame",
	"boss_intro_gloomroot_matriarch": "boss_intro_hollow_stag",
	"boss_die_gloomroot_matriarch": "boss_die_hollow_stag",
	"boss_intro_rimewrought_colossus": "boss_intro_buried_titan",
	"boss_die_rimewrought_colossus": "boss_die_buried_titan",
	"boss_intro_fallen_seraph": "boss_intro_silent_saint",
	"boss_die_fallen_seraph": "boss_die_silent_saint",
	"boss_intro_morning_star": "boss_intro_forgotten_king",
	"boss_die_morning_star": "boss_die_forgotten_king",
	"boss_intro_dying_god": "boss_intro_eternal_warden",
	"boss_die_dying_god": "boss_die_eternal_warden",
}


func _get_sfx(sfx_name: String) -> AudioStream:
	if _streams.has(sfx_name):
		return _streams[sfx_name]
	if _missing.has(sfx_name):
		return null
	var key: String = str(SFX_ALIASES.get(sfx_name, sfx_name))
	var path := SFX_DIR + key + ".wav"
	if not ResourceLoader.exists(path) and key == sfx_name and ResourceLoader.exists(SFX_DIR + "voice_" + key + ".wav"):
		path = SFX_DIR + "voice_" + key + ".wav"
	if ResourceLoader.exists(path):
		var s = load(path)
		if s is AudioStream:
			_streams[sfx_name] = s
			return s
	missing(sfx_name)
	return null


func missing(sfx_name: String) -> void:
	_missing[sfx_name] = true


func _get_music(track_name: String) -> AudioStream:
	if _music_cache.has(track_name):
		return _music_cache[track_name]
	var path := MUSIC_DIR + track_name + ".ogg"
	if not ResourceLoader.exists(path):
		var mp3_path := MUSIC_DIR + track_name + ".mp3"
		if ResourceLoader.exists(mp3_path):
			path = mp3_path
		else:
			var wav_path := MUSIC_DIR + track_name + ".wav"
			if ResourceLoader.exists(wav_path):
				path = wav_path
			else:
				return null
	var s = load(path)
	if s is AudioStreamOggVorbis:
		s.loop = true
	elif s is AudioStreamMP3:
		# The credits ballad plays through once while the roll scrolls.
		s.loop = track_name != "blade"
	elif s is AudioStreamWAV:
		s.loop_mode = AudioStreamWAV.LOOP_FORWARD
		s.loop_end = int(s.get_length() * s.mix_rate)
	_music_cache[track_name] = s
	return s


func play(sfx_name: String, volume_db: float = 0.0, pitch: float = 1.0) -> void:
	# Light de-duplication of identical sounds in the same frame.
	var now := Time.get_ticks_msec()
	if _last_played.get(sfx_name, -1000) == now:
		return
	_last_played[sfx_name] = now
	var stream := _get_sfx(sfx_name)
	if stream == null:
		return
	var p: AudioStreamPlayer = null
	for i in range(POOL_SIZE):
		var cand: AudioStreamPlayer = _pool[(_next_player + i) % POOL_SIZE]
		if not cand.playing:
			p = cand
			_next_player = (_next_player + i + 1) % POOL_SIZE
			break
	if p == null:
		p = _pool[_next_player]
		_next_player = (_next_player + 1) % POOL_SIZE
	p.stream = stream
	p.volume_db = volume_db
	p.pitch_scale = clampf(pitch, 0.3, 3.0)
	p.play()


func play_var(sfx_name: String, pitch_min: float = 0.92, pitch_max: float = 1.08, volume_db: float = 0.0) -> void:
	play(sfx_name, volume_db, randf_range(pitch_min, pitch_max))


func play_music(track_name: String, fade: float = 0.9) -> void:
	if track_name == _music_name:
		return
	_music_name = track_name
	var stream := _get_music(track_name)
	if _music_tween != null and _music_tween.is_valid():
		_music_tween.kill()
	var old := _music_active
	if old.playing:
		_music_tween = create_tween()
		_music_tween.tween_property(old, "volume_db", -50.0, fade)
		_music_tween.tween_callback(func(): old.stop())
	if stream == null:
		return
	var next_player: AudioStreamPlayer = _music_b if _music_active == _music_a else _music_a
	_music_active = next_player
	next_player.stream = stream
	next_player.volume_db = -30.0
	next_player.play()
	var target_db := 0.0
	var tw := create_tween()
	tw.tween_property(next_player, "volume_db", target_db, fade)


func stop_music(fade: float = 0.5) -> void:
	_music_name = ""
	if _music_tween != null and _music_tween.is_valid():
		_music_tween.kill()
	for p in [_music_a, _music_b]:
		if p.playing:
			_music_tween = create_tween()
			_music_tween.tween_property(p, "volume_db", -50.0, fade)
			_music_tween.tween_callback(func(): p.stop())


func current_music() -> String:
	return _music_name


func play_ui(kind: String = "confirm") -> void:
	match kind:
		"confirm": play("ui_confirm", -4.0)
		"move": play("ui_move", -10.0)
		"back": play("ui_back", -5.0)
		"denied": play("denied", -4.0)
		"purchase": play("purchase", -2.0)


func play_voice(voice_name: String) -> void:
	if not _missing.has(voice_name):
		play(voice_name, -8.0, randf_range(0.92, 1.1))
