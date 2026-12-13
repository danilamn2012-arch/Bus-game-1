extends Node
## Vehicle audio and onboard announcements. Inputs use SI units except RPM.
## All layers and speech are baked to Vorbis; no synthesis on the target device.
const IDLE = [preload("res://audio/idle0.ogg"), preload("res://audio/idle1.ogg"), preload("res://audio/idle2.ogg")]
const LOAD = [preload("res://audio/load0.ogg"), preload("res://audio/load1.ogg"), preload("res://audio/load2.ogg")]
const IDLE_RPM = [720.0, 660.0, 600.0]
const LOAD_RPM = [1800.0, 1680.0, 1560.0]
const STOPS = [
	preload("res://audio/stop0.ogg"), preload("res://audio/stop1.ogg"), preload("res://audio/stop2.ogg"),
	preload("res://audio/stop3.ogg"), preload("res://audio/stop4.ogg"), preload("res://audio/stop5.ogg"),
	preload("res://audio/stop6.ogg"), preload("res://audio/stop7.ogg"), preload("res://audio/stop8.ogg"),
]
const OPEN = preload("res://audio/open.ogg")
const CLOSE = preload("res://audio/close.ogg")

var _model := 0
var _ready_for_audio := false
var _exterior_bus: StringName
var _lowpass: AudioEffectLowPassFilter
var _idle: AudioStreamPlayer
var _load: AudioStreamPlayer
var _wiper: AudioStreamPlayer
var _retarder: AudioStreamPlayer
var _wiper_tick := 0.0
var _city: AudioStreamPlayer
var _road: AudioStreamPlayer
var _turbo: AudioStreamPlayer
var _rain: AudioStreamPlayer
var _doors: AudioStreamPlayer
var _valve: AudioStreamPlayer
var _bell: AudioStreamPlayer
var _horn: AudioStreamPlayer
var _impact: AudioStreamPlayer
var _indicator: AudioStreamPlayer
var _reverse: AudioStreamPlayer
var _pa: AudioStreamPlayer
var _last_door := 0.0
var _door_dir := 0
var _inside := 0.0
var _pedal := 0.0
var _backing := false
var _reverse_timer := 0.0
var _tick_high := false
var _brake_pressure := 0.0
var _vent_cooldown := 0.0
var _duck := 1.0


func _ready() -> void:
	# Muffle outside sources when the camera moves behind glass. Interior
	# signals stay clear. Do not modify the game's master bus or user volume.
	var index := AudioServer.bus_count
	AudioServer.add_bus()
	_exterior_bus = StringName("Exterior_%s" % get_instance_id())
	AudioServer.set_bus_name(index, _exterior_bus)
	_lowpass = AudioEffectLowPassFilter.new()
	_lowpass.cutoff_hz = 17500
	_lowpass.resonance = 0.45
	AudioServer.add_bus_effect(index, _lowpass)
	_idle = _player(IDLE[_model], 0.0, true, true)
	_load = _player(LOAD[_model], 0.0, true, true)
	_turbo = _player(preload("res://audio/turbo.ogg"), 0.0, true, true)
	_road = _player(preload("res://audio/road.ogg"), 0.0, true, true)
	_wiper = _player(preload("res://audio/wiper.ogg"), 0.08)
	_retarder = _player(preload("res://audio/retarder.ogg"), 0., true, true)
	_city = _player(preload("res://audio/city.ogg"), 0.0, true, true)
	_rain = _player(preload("res://audio/rain.ogg"), 0.0, true, true)
	_doors = _player(OPEN, 0.38)
	_valve = _player(preload("res://audio/valve.ogg"), 0.29, true)
	_bell = _player(preload("res://audio/bell.ogg"), 0.30)
	_horn = _player(preload("res://audio/horn.ogg"), 0.44, true)
	_reverse = _player(preload("res://audio/reverse.ogg"), 0.105, true)
	_impact = _player(preload("res://audio/impact.ogg"), 0.46)
	_indicator = _player(preload("res://audio/tick.ogg"), 0.16)
	_pa = _player(STOPS[0], 0.5)
	_ready_for_audio = true


func _exit_tree() -> void:
	var index := AudioServer.get_bus_index(_exterior_bus)
	if index > 0:
		AudioServer.remove_bus(index)
	_ready_for_audio = false


func _player(clip: AudioStreamOggVorbis, gain: float, exterior := false, loop := false) -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	clip.loop = loop
	p.stream = clip
	p.volume_linear = gain
	if exterior:
		p.bus = _exterior_bus
	add_child(p)
	if loop:
		p.play()
	return p


func configure(index: int) -> void:
	_model = clampi(index, 0, 2)
	if not _ready_for_audio:
		return
	_idle.stream = IDLE[_model]
	_load.stream = LOAD[_model]
	_idle.stream.loop = true
	_load.stream.loop = true
	_idle.volume_linear = 0.0
	_load.volume_linear = 0.0
	_idle.pitch_scale = 1.0
	_load.pitch_scale = 1.0
	_turbo.volume_linear = 0.0
	_road.volume_linear = 0.0
	_rain.volume_linear = 0.0
	_retarder.volume_linear = 0.0
	_wiper.stop()
	_wiper_tick = 0.0
	_idle.play()
	_load.play()
	for player in [_pa, _doors, _valve, _bell, _horn, _impact, _indicator, _reverse]:
		player.stop()
	_last_door = 0
	_door_dir = 0
	_pedal = 0
	_brake_pressure = 0
	_vent_cooldown = 0.0
	_duck = 1.0
	_inside = 0.0
	_tick_high = false
	reverse(false)


func update(dt: float, speed: float, rpm: float, throttle: float, brake: float,
		door: float, rain: float, interior: bool) -> void:
	if not _ready_for_audio:
		return
	var v := absf(speed)
	var wet := clampf(rain, 0, 1)
	var smooth := 1.0 - exp(-dt * 7.5)
	_inside = lerpf(_inside, 1.0 if interior else 0.0, smooth)
	var enclosure := _inside * (1.0 - 0.47 * door)
	_lowpass.cutoff_hz = lerpf(17500, 2020, enclosure)
	_duck = lerpf(_duck, 0.64 if _pa.playing else 1.0, smooth)
	var outside := (1.0 - enclosure * 0.37) * _duck
	var power := throttle if brake <= 0.025 and door <= 0.001 else 0.0
	_pedal = lerpf(_pedal, power, smooth)
	# Equal-power transition. RPM drives the firing frequency independently of
	# vehicle speed so the torque converter and each gear change are audible.
	var rev := clampf(rpm, 500.0, 2700.0)
	var u := smoothstep(IDLE_RPM[_model], LOAD_RPM[_model], rev)
	var motor := 0.14 + 0.089 * _pedal + 0.034 * u
	_idle.pitch_scale = rev / IDLE_RPM[_model]
	_load.pitch_scale = rev / LOAD_RPM[_model]
	_idle.volume_linear = sqrt(1.0 - u) * motor * outside
	_load.volume_linear = sqrt(u) * motor * outside
	_turbo.pitch_scale = lerpf(_turbo.pitch_scale, 0.48 + 0.00039 * rev, smooth)
	_turbo.volume_linear = 0.081 * _pedal * (0.25 + 0.75 * u) * outside
	_road.pitch_scale = 0.59 + minf(v, 25.0) * 0.032
	_road.volume_linear = (0.164 + 0.091 * wet) * minf(v / 17.0, 1.2) * outside
	_city.volume_linear = 0.18 * outside
	_rain.volume_linear = lerpf(_rain.volume_linear, wet * 0.202 * outside, smooth)
	_indicator.volume_linear = 0.098 + 0.09 * _inside
	_pa.volume_linear = 0.45 + 0.10 * _inside
	_retarder.pitch_scale = clampf(v / 13.0, 0.44, 1.65)
	_retarder.volume_linear = lerpf(_retarder.volume_linear, 0.12 * outside * brake * smoothstep(2.0, 12.0, v), smooth)
	_wiper_tick -= dt
	if wet > 0.05 and _wiper_tick <= 0.0:
		_wiper_tick = PI / 3.95
		_wiper.volume_linear = 0.12 * _inside * wet
		_wiper.play()
	# One sound per motion even if doors reverse part way.
	if door != _last_door:
		var direction := 1 if door > _last_door else -1
		if direction != _door_dir:
			_doors.stream = OPEN if direction > 0 else CLOSE
			_doors.play()
			_door_dir = direction
		_last_door = door
	# Brake air only vents after a substantial application, with hysteresis
	# to suppress repeated sound when tapping the pedal.
	_vent_cooldown = maxf(0, _vent_cooldown - dt)
	if brake > 0.12 and v > 0.08:
		_brake_pressure = minf(1, _brake_pressure + dt * brake * 2.8)
	elif brake < 0.05 or v <= 0.08:
		if _brake_pressure > 0.27 and _vent_cooldown == 0:
			_valve.volume_linear = _brake_pressure * 0.31
			_valve.play()
			_vent_cooldown = 1.48
		_brake_pressure = 0.0
	if _backing:
		_reverse_timer -= dt
		if _reverse_timer <= 0:
			_reverse.play()
			_reverse_timer = 0.91


func bell() -> void:
	if _ready_for_audio:
		_bell.play()


func horn() -> void:
	if _ready_for_audio and not _horn.playing:
		_horn.play()


func collision() -> void:
	if _ready_for_audio and not _impact.playing:
		_impact.play()


func reverse(on: bool) -> void:
	_backing = on
	if not on:
		_reverse_timer = 0.0


func tick() -> void:
	if _ready_for_audio:
		_tick_high = not _tick_high
		_indicator.pitch_scale = 1.04 if _tick_high else 0.81
		_indicator.play()


func announce(index: int) -> void:
	if _ready_for_audio and index >= 0 and index < STOPS.size():
		_pa.stream = STOPS[index]
		_pa.play()
