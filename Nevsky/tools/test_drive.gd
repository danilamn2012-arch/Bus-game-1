extends SceneTree
## Regression tests for an imported project. From the Nevsky directory run:
## godot --headless --path game --script ../tools/test_drive.gd
##
## Uses the authored road geometry and actual vehicle controller. The pure
## pursuit test driver is only a fixture. No traffic, UI or rendering is run.
const Drive = preload("res://scripts/drive.gd")
const Route = preload("res://scripts/route.gd")
const Sound = preload("res://scripts/sound.gd")
const LANE := 8.55
const STEP := 1.0 / 60.0
const KMH := 3.6
var route := Route.new()
var bus := Drive.new()
var failed := 0


func _init() -> void:
	call_deferred("_test")


func expect(ok: bool, message: String) -> void:
	if not ok:
		failed += 1
		printerr("FAIL: ", message)


func _test() -> void:
	root.add_child(bus)
	for model in 3:
		bus.setup(model)
		var dry := braking_run(0, 0)
		var wet := braking_run(1, 0)
		var load := braking_run(0, 36)
		expect(wet.y > dry.y + 3.0, "Grip must drop on wet asphalt")
		expect(load.x > dry.x + 1.0, "Passenger mass must affect acceleration")
		print("Bus %d: 0–50 km/h %.2f s empty, %.2f s with 36 passengers. Stop %.2f m dry, %.2f m wet." % [
				model, dry.x, load.x, dry.y, wet.y])
		reverse_run()
		var p30 := route_run(0, 30)
		var p120 := route_run(0, 120)
		expect(p30.distance_to(p120) < 0.6, "Stop position depends on physics step")
		route_run(1, 60)
	await sound_run()
	print("Drive and sound failures: ", failed)
	quit(0 if failed == 0 else 1)


func braking_run(wet: float, people: int) -> Vector2:
	bus.warp(Vector3.ZERO, 0)
	for frame in 90:
		bus.step(STEP, 1, 0, 0, true, 0, wet, people)
	expect(bus.speed == 0 and bus.position == Vector3.ZERO, "Parking brake failed")
	var seconds := 0.0
	while bus.speed * KMH < 50.0 and seconds < 45:
		bus.step(STEP, 1, 0, 0, false, 0, wet, people)
		seconds += STEP
	expect(seconds < 45 and bus.stage >= 3, "Bad automatic gear selection")
	var at := bus.position
	for frame in 600:
		bus.step(STEP, 0, 1, 0, false, 0, wet, people)
		if bus.stop_hold:
			break
	expect(bus.speed == 0 and bus.stop_hold, "Brake failed to hold at rest")
	expect(at.distance_to(bus.position) < 35.0, "Excessive stopping distance")
	return Vector2(seconds, at.distance_to(bus.position))


func reverse_run() -> void:
	bus.warp(Vector3.ZERO, 0)
	bus.gear = -1
	for frame in 120:
		bus.step(STEP, 1, 0, 0, false, 0, 0, 20)
	expect(bus.position.z > 0 and bus.speed < 0, "Reverse gear failed")
	for frame in 480:
		bus.step(STEP, 1, 0, 1, false, 0, 0, 20)
	expect(bus.speed > -3.4, "Reverse governor")
	if bus.model == 2:
		expect(bus.articulation_lock and bus.speed == 0, "Reverse articulation limit")
		expect(absf(bus.bend) <= bus.HINGE_STOP, "Trailer jackknife")
		bus.gear = 1
		for frame in 540:
			bus.step(STEP, 0.65, 0, 0, false, 0, 0, 20)
		expect(absf(bus.bend) < 0.01, "Trailer failed to straighten")
	else:
		expect(bus.bend == 0, "Spurious articulation on a rigid bus")
	bus.impact()
	expect(bus.speed == 0 and bus.stop_hold, "Collision failed to stop bus")
	bus.gear = 1


func route_run(wet: float, hz: int) -> Vector3:
	var dt := 1.0 / hz
	var start: float = route.stops[0][0]
	bus.warp(route.point(start, LANE), route.yaw(start))
	var max_offset := 0.0
	var max_error := 0.0
	var max_bend := 0.0
	var gates := 0
	for i in route.stops.size():
		var marker: float = route.stops[i][0]
		var people := 3 + i * 4
		var reached := false
		for frame in 105 * hz:
			var lane_pos := route.locate(bus.position)
			var remaining := marker - lane_pos.x
			max_offset = maxf(max_offset, absf(LANE - lane_pos.y))
			max_bend = maxf(max_bend, absf(bus.bend))
			if remaining <= 0.55 and bus.speed == 0.0:
				reached = true
				max_error = maxf(max_error, absf(remaining))
				gates += 1
				break
			if remaining < -2 or max_offset > 1.2:
				break
			var target := minf(44.0 / KMH, sqrt(2.0 * 1.45 * maxf(remaining - 0.15, 0.0)))
			var request := (target - bus.speed) * 2.0
			var throttle := clampf((request + 0.33) / 1.6, 0.0, 1.0)
			var brake := clampf((-request - 0.33) / 4.7, 0.0, 1.0)
			if remaining <= 0.55:
				brake = 0.72
				throttle = 0
			bus.step(dt, throttle, brake, track_lane(), false, 0, wet, people)
		if not reached:
			expect(false, "At %s after %d stops, position %s, v=%.3f" % [
					route.stops[i][1], gates, route.locate(bus.position), bus.speed])
			break
		# Dwell with the parking brake off to test the pneumatic door interlock.
		var at := bus.position
		for frame in hz:
			bus.step(dt, 1, 0, 0, false, 1.0, wet, people)
		expect(at == bus.position, "Moving with an open door")
	expect(max_offset < 0.60 and max_error < 0.85, "Lane or stop tolerance exceeded")
	if bus.model == 2:
		expect(max_bend > 0.01, "No trailer motion at the bend")
	print("  %3d Hz wet=%.0f: %d stops, max offset %.3f m, max stop error %.3f m" % [
			hz, wet, gates, max_offset, max_error])
	return bus.position


func track_lane() -> float:
	var rear := bus.position + bus.basis.z * float(bus.AXLE_Z[bus.model])
	var s := route.locate(rear).x
	var target := route.point(s + maxf(7.0, bus.speed * 1.05), LANE)
	var delta := target - rear
	var curve := 2.0 * delta.dot(bus.basis.x) / maxf(delta.length_squared(), 0.01)
	var wb: float = bus.BASE[bus.model]
	var desired := atan((wb + 0.0045 * bus.speed * bus.speed) * curve)
	var lock := minf(deg_to_rad(bus.LOCK_DEG[bus.model]), atan(wb * 3.75 / maxf(0.01, bus.speed * bus.speed)))
	return clampf(1.46 * desired / lock, -1.0, 1.0)


func sound_run() -> void:
	# Let a fresh idle frame elapse after the CPU-bound physics sweeps.
	await process_frame
	await process_frame
	var initial := AudioServer.bus_count
	var capture := AudioEffectCapture.new()
	capture.buffer_length = 1
	var slot := AudioServer.get_bus_effect_count(0)
	AudioServer.add_bus_effect(0, capture)
	var sound := Sound.new()
	root.add_child(sound)
	expect(AudioServer.bus_count == initial + 1, "Exterior audio bus missing")
	for model in 3:
		sound.configure(model)
		sound.reverse(model == 2)
		for frame in 25:
			sound.update(0.02, 12, 1500, 1.0, 0.0, 0.0, 0.75, model == 1)
		sound.tick()
		sound.announce(model)
		# Headless Godot may catch up simulation time after a long frame.
		# Wait on the independent audio thread, with a wall-clock timeout.
		var deadline := Time.get_ticks_msec() + 1800
		while capture.get_frames_available() < 16384 and Time.get_ticks_msec() < deadline:
			await process_frame
		var frames := capture.get_buffer(capture.get_frames_available())
		var peak := 0.0
		for frame in frames:
			peak = maxf(peak, maxf(absf(frame.x), absf(frame.y)))
		expect(sound._idle.playing and sound._load.playing, "Engine playback failed")
		expect(sound._rain.playing and sound._road.playing, "Ambience playback failed")
		expect(sound._pa.playing, "Announcement playback failed")
		expect(peak > 0.01 and peak < 1.0, "Silent or clipping audio mix")
		print("  Audio %d: %d frames, peak %.3f" % [model, frames.size(), peak])
	expect(sound.STOPS.size() == route.stops.size(), "Announcement count")
	for clip in sound.STOPS:
		expect(clip.get_length() > 3.0, "Short PA clip")
	sound.queue_free()
	var cleanup := Time.get_ticks_msec() + 220
	while Time.get_ticks_msec() < cleanup:
		await process_frame
	AudioServer.remove_bus_effect(0, slot)
	expect(AudioServer.bus_count == initial, "Audio bus not removed on exit")
