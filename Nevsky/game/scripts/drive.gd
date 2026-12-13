extends Node3D
## Horizontal, single-track dynamics. Origin is the centre of the first body
## on the road, facing -Z. Speed at its rear axle is positive going forwards.
## Distances in m, masses in kg, angles in rad, steering positive to the right.
##
## Approximate specs for the pictured fleet, not manufacturer test curves.
##                4298.G4    5270.G2     MAZ-216
const EMPTY_KG = [9300.0,    11600.0,    16600.0]
const LENGTH   = [8.95,      12.0,       18.0]
const BASE     = [4.50,       5.90,       5.80]
const AXLE_Z   = [2.15,       2.60,       3.20]
const RADIUS   = [0.435,      0.485,      0.485]
const LOCK_DEG = [42.0,      44.0,       39.0]
const TORQUE   = [680.0,   1130.0,      1370.0]
const POWER_W  = [138000.0, 211000.0,   235000.0]
const IDLE     = [730.0,     670.0,      610.0]
const REDLINE  = [2560.0,   2330.0,     2130.0]
const FINAL    = [5.45,      5.73,       5.73]
const BRAKE_N  = [57000.0, 71500.0,   101500.0]
const BIAS     = [0.63,      0.63,       0.38]  # weight on driven axle
const RATIOS   = [4.23, 3.36, 1.91, 1.42, 1.00, 0.72, 0.61] # R, 1..6
const G = 9.81
const JOINT_FROM_AXLE = 2.10
const JOINT_TO_TRAILER_AXLE = 4.45
const HINGE_STOP = 0.96 # 55 degrees

var model: int = 0
var gear: int = 1
var stage: int = 1
var speed: float = 0.0
var steer: float = 0.0
var bend: float = 0.0
var rpm: float = 730.0
var roll: float = 0.0
var pitch: float = 0.0
var odometer: float = 0.0
var stop_hold: bool = true
var articulation_lock: bool = false
var _roll_rate: float = 0.0
var _pitch_rate: float = 0.0
var _pedal: float = 0.0
var _pressure: float = 0.0
var _shift: float = 0.0
var _shift_wait: float = 0.0
var _wheel_rpm: float = 0.0
var _distance: float = 0.0


func setup(index: int) -> void:
	model = clampi(index, 0, 2)
	gear = 1
	odometer = 0.0
	_distance = 0.0
	warp(position, rotation.y)


func warp(at: Vector3, yaw: float) -> void:
	position = at
	rotation = Vector3(0, yaw, 0)
	speed = 0.0
	steer = 0.0
	bend = 0.0
	stage = 1
	rpm = IDLE[model]
	roll = 0.0
	pitch = 0.0
	_roll_rate = 0.0
	_pitch_rate = 0.0
	_pedal = 0.0
	_pressure = 0.0
	_shift = 0.0
	_shift_wait = 0.0
	_wheel_rpm = 0.0
	articulation_lock = false
	stop_hold = true


func impact() -> void:
	_pitch_rate -= clampf(speed * 0.065, -0.33, 0.33)
	speed = 0.0
	_pedal = 0.0
	_pressure = 0.0
	_shift = 0.0
	_shift_wait = 0.0
	stop_hold = true
	stage = 1


func step(dt: float, throttle: float, brake: float, steering: float, handbrake: bool,
		door: float, wet: float, people: int) -> void:
	# Bounded integration step keeps the body springs, shift controller and
	# articulation stable at both 30 Hz and 120 Hz physics settings.
	var n := maxi(1, ceili(dt * 60.0))
	if dt <= 0.0:
		return
	for i in n:
		_advance(dt / n, clampf(throttle, 0, 1), clampf(brake, 0, 1),
				clampf(steering, -1, 1), handbrake, door > 0.001,
				clampf(wet, 0, 1), maxi(people, 0))


func _advance(dt: float, gas: float, brake: float, wheel: float, park: bool,
		doors: bool, wet: float, people: int) -> void:
	var v := absf(speed)
	var mass: float = EMPTY_KG[model] + people * 75.0
	var mu := lerpf(0.82, 0.43, wet)
	var wb: float = BASE[model]
	# Progressive steering rate and centring. Lock-to-lock takes 3.6 s when
	# stationary. The power assist reduces sensitivity at road speed.
	var limit := minf(deg_to_rad(LOCK_DEG[model]), atan(wb * 3.75 / maxf(v * v, 0.01)))
	var demand := limit * wheel * (0.66 + 0.34 * absf(wheel))
	var return_to_center := absf(demand) < absf(steer) or demand * steer < 0
	var slew := minf(0.44, 0.09 + 0.86 * limit)
	steer = move_toward(steer, demand, dt * slew * (1.72 if return_to_center else 1.0))
	var curvature := tan(steer) / (wb + (0.0038 + wet * 0.002) * v * v)
	# Automatic pneumatic brake on opening doors. Deliberate throttle is
	# required to release the stop hold, including after a direction change.
	var blocked := park or doors or gear == 0
	if doors:
		brake = maxf(brake, 0.65)
	if blocked or brake > 0.025:
		gas = 0.0
	if gas > 0.01:
		stop_hold = false
	_pedal = move_toward(_pedal, gas, dt * (2.65 if gas > _pedal else 5.4))
	if blocked or brake > 0.025:
		_pedal = 0.0
	_pressure += (brake - _pressure) * (1.0 - exp(-dt * (8.5 if brake > _pressure else 6.0)))
	var tyre_grip := mu * G
	var lateral := clampf(v * v * curvature, -tyre_grip * 0.96, tyre_grip * 0.96)
	var grip := sqrt(maxf(0.0, tyre_grip * tyre_grip - lateral * lateral))
	# Converter, engine torque and driven axle grip. Add 4% effective inertia
	# for wheels, gearbox and engine. No extra force near zero speed.
	var traction := _powertrain(dt, v, _pedal)
	var drive_accel := minf(traction / (1.04 * mass), grip * BIAS[model])
	var service: float = _pressure * BRAKE_N[model] / mass
	var brakes := maxf(service, 3.0 if park else 0.0)
	var rolling := G * (0.0095 + 0.003 * wet)
	var aero := 0.5 * 1.225 * 5.75 * v * v / mass
	var engine_drag := minf(v * 0.14, 0.09 + 0.000063 * rpm) * (1.0 - _pedal)
	if gear == 0:
		engine_drag = 0.0
	var decel := minf(brakes + engine_drag, grip) + rolling + aero
	var old_speed := speed
	speed = move_toward(speed + signf(gear) * drive_accel * dt, 0, decel * dt)
	if absf(speed) < 0.035 and (blocked or brake > 0.025 or gas <= 0.01):
		stop_hold = true
	if stop_hold:
		speed = 0.0
	# Combined tyre force limit. This also handles sudden acceleration with
	# steering still near full lock and emergency braking on a wet bend.
	var accel := (speed - old_speed) / dt
	var available := sqrt(maxf(0.0, tyre_grip * tyre_grip - accel * accel))
	var max_curve := available / maxf(v * v, 0.0001)
	curvature = clampf(curvature, -max_curve, max_curve)
	var distance := 0.5 * (old_speed + speed) * dt
	if model == 2:
		if not _joint(distance, curvature):
			stop_hold = true
			speed = 0.0
			distance = 0.0
	_move_axle(distance, curvature)
	odometer += absf(distance)
	_distance += distance
	_suspension(dt, accel, speed * speed * curvature, v)


func _powertrain(dt: float, v: float, gas: float) -> float:
	var idle: float = IDLE[model]
	var red: float = REDLINE[model]
	# Axle speed expressed in engine RPM at gearbox ratio 1.
	_wheel_rpm = v * 60.0 * FINAL[model] / (TAU * 0.975 * RADIUS[model])
	_shift = maxf(0, _shift - dt)
	_shift_wait = maxf(0, _shift_wait - dt)
	if gear <= 0 or v < 0.4:
		stage = 1
	elif _shift_wait <= 0:
		var old := stage
		var output: float = _wheel_rpm * RATIOS[stage]
		var up_at := red * (0.652 + 0.264 * gas)
		var down_at := idle * 1.21 + 465.0 * gas
		if stage < 6 and output > up_at and gas > 0.03:
			stage += 1
		elif stage > 1 and output < down_at and _wheel_rpm * RATIOS[stage-1] < up_at * 0.94:
			stage -= 1
		if old != stage:
			_shift = 0.38
			_shift_wait = 0.93
	var ratio: float = RATIOS[0 if gear < 0 else stage]
	var linked := _wheel_rpm * ratio
	var slip := clampf(1.0 - linked / 1420.0, 0.0, 1.0)
	var target := maxf(linked + slip * gas * 475.0, idle + slip * gas * 640.0)
	rpm += (minf(target, red) - rpm) * (1.0 - exp(-dt * 8.2))
	# Approximate low-speed torque rise, flat torque band, constant power at
	# high rpm. A torque reduction smooths the automatic clutch transfer.
	var torque: float = TORQUE[model] * lerpf(0.63, 1.0, smoothstep(idle, 1240.0, rpm))
	torque = minf(torque, POWER_W[model] * 60.0 / (TAU * rpm))
	var force: float = torque * ratio * FINAL[model] * 0.91 / (0.975 * RADIUS[model])
	force *= (1.0 + 0.29 * slip) * gas * (1.0 - 0.62 * sin(PI * _shift / 0.38))
	# Urban launch calibration limits jerk and peak acceleration. Speed
	# governor at 83 km/h forward and 12 km/h in reverse.
	force = minf(force, EMPTY_KG[model] * (1.93 if gear > 0 else 1.20) * gas)
	var governor := 23.06 if gear > 0 else 3.34
	return force * (1.0 - smoothstep(governor * 0.94, governor, v))


func _joint(distance: float, curvature: float) -> bool:
	# Project hinge velocity onto the trailer axle's lateral normal. Integrate
	# relative rather than absolute angles so crossing +/-PI is continuous.
	var mid := bend + 0.5 * distance * _joint_rate(bend, curvature)
	var next := bend + distance * _joint_rate(mid, curvature)
	articulation_lock = absf(next) >= HINGE_STOP and distance < 0 and absf(next) > absf(bend)
	if articulation_lock:
		return false
	bend = clampf(next, -HINGE_STOP, HINGE_STOP)
	return true


func _joint_rate(theta: float, curvature: float) -> float:
	return curvature + (JOINT_FROM_AXLE * curvature * cos(theta) - sin(theta)) / JOINT_TO_TRAILER_AXLE


func _move_axle(distance: float, curvature: float) -> void:
	if distance == 0:
		return
	# Integrate the circular arc about the rear axle, then convert the result
	# back to body-centre coordinates without a turn-in-place artefact.
	var dyaw := -distance * curvature
	var yaw := rotation.y
	var midpoint := yaw + 0.5 * dyaw
	var chord := distance if absf(dyaw) < 0.00001 else distance * (2.0 * sin(dyaw * 0.5) / dyaw)
	var along := Vector3(-sin(midpoint), 0.0, -cos(midpoint))
	var right := Vector3(cos(midpoint), 0.0, -sin(midpoint))
	position += along * chord - right * (2.0 * AXLE_Z[model] * sin(dyaw * 0.5))
	rotation.y = yaw + dyaw


func _suspension(dt: float, longitudinal: float, lateral: float, v: float) -> void:
	# Damped air suspension, with two small road undulations tied to distance.
	var ripple := minf(v / 8.0, 1.0)
	var bank := clampf(lateral, -6.0, 6.0) * 0.0083 + 0.0012 * ripple * sin(_distance * 0.78)
	var dive := clampf(longitudinal, -6.0, 4.0) * 0.0040 + 0.0015 * ripple * sin(_distance * 1.38)
	_roll_rate += (56.0 * (bank - roll) - 9.0 * _roll_rate) * dt
	_pitch_rate += (73.0 * (dive - pitch) - 10.1 * _pitch_rate) * dt
	roll += _roll_rate * dt
	pitch += _pitch_rate * dt
