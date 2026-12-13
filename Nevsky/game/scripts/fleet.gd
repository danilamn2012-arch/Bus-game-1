extends Node3D
## Blender exports have independent pivots for the axles, hinges and dash.
## In local metres the front is -Z. Positive steering input turns right.
const FRONT := [-4.475, -6.0, -5.3]
const STEER_AXIS := Vector3(0, 0.83425, 0.55138)
const DIAL_AXIS := Vector3(0, 0.52439, 0.85148)
var eye := Vector3.ZERO
var salon := Vector3.ZERO
const SEATED := preload("res://scripts/bus_occupant.gdshader")
const WARDROBE := ["3b4658", "418087", "ac3442", "c69157", "885035", "566e70", "2d3941", "4d4859", "847588", "a64f31", "574649", "3e72a2"]
var _model: Node3D
var _cast: Array[MeshInstance3D] = []
var _driver: MeshInstance3D
var _stop: Label3D
var _interior: Array[OmniLight3D] = []
var _count := -1
var _station := ""
var _left: StandardMaterial3D
var _right: StandardMaterial3D
var _trailer: Node3D
var _steering: Node3D
var _speed: Node3D
var _rpm: Node3D
var _wiper_l: Node3D
var _wiper_r: Node3D
var _front: Array[Node3D] = []
var _rear: Array[Node3D] = []
var _doors: Array[Node3D] = []
var _bellows: Array[Node3D] = []
var _emission := {}
var _radius := 0.485
var _spin := 0.0
var _sweep := 0.0
var _rpm_level := 0.23
var _center := Vector3.ZERO
var _glass := ShaderMaterial.new()
var _water := 0.0
var _age := 0.0
var _view: SubViewport
var _rear_camera: Camera3D
var _mirror_plane: MeshInstance3D
var _clock := 0.0

const FINISHES = {"Baltic blue": [.32,.19], "Enamel cap": [.27,.21], "Alloy": [.78,.24], "Trim": [.89,.12], "Brushed": [.66,.29]}
var finishes := {}

func _finish(source:StandardMaterial3D) -> ShaderMaterial:
    var key := source.resource_name
    if not finishes.has(key):
        var coat := ShaderMaterial.new()
        coat.shader = preload("res://scripts/coachwork.gdshader")
        coat.set_shader_parameter("frontage",preload("res://world/facades/nevsky.png"))
        coat.set_shader_parameter("paint",source.albedo_color)
        coat.set_shader_parameter("metal",FINISHES[key][0])
        coat.set_shader_parameter("finish",FINISHES[key][1])
        finishes[key]=coat
    return finishes[key]

func reflections(center:Vector3, heading:float, night:float, wet:float):
    for coat in finishes.values():
        coat.set_shader_parameter("road_origin",Vector2(center.x,center.z))
        coat.set_shader_parameter("road_right",Vector2(cos(heading),-sin(heading)))
        coat.set_shader_parameter("night",night)
        coat.set_shader_parameter("wet",wet)

func setup(index: int) -> void:
    if is_instance_valid(_model):
        mirror(false)
        remove_child(_model)
        _model.queue_free()
    _front.clear()
    _interior.clear()
    _cast.clear()
    _count = -1
    _station = ""
    _age = 0.0
    _sweep = 0.0
    _rear.clear()
    _bellows.clear()
    _doors.clear()
    _emission.clear()
    _radius = 0.435 if index == 0 else 0.485
    _model = load("res://models/bus%d.glb" % index).instantiate()
    add_child(_model)
    eye = Vector3(-0.675, 1.83, FRONT[index] + 1.386)
    salon = Vector3(0, 1.94, 1.45)
    _center = Vector3(-1.505 if index == 0 else -1.53, 2.029, FRONT[index] + 0.298)
    _glass.shader = preload("res://scripts/bus_glass.gdshader")
    _trailer = _part("Trailer")
    _wiper_l = _part("WiperL")
    _wiper_r = _part("WiperR")
    _steering = _part("Steering")
    _speed = _part("SpeedNeedle")
    _rpm = _part("RpmNeedle")
    for suffix in ["L", "R"]:
        _front.append(_part("Front" + suffix))
        _rear.append(_part("Rear1" + suffix))
        if _trailer:
            _rear.append(_part("Rear2" + suffix))
    for j in range(index + 2):
        _doors.append(_part("DoorA%d" % j))
        _doors.append(_part("DoorB%d" % j))
    if _trailer:
        for i in range(13):
            _bellows.append(_part("Pleat%02d" % i))
    # Emissive overrides are per vehicle, so changing one never modifies the GLB resource.
    for node: MeshInstance3D in _model.find_children("*", "MeshInstance3D", true, false):
        for slot in node.mesh.get_surface_count():
            var mat := node.mesh.surface_get_material(slot) as StandardMaterial3D
            if mat and mat.resource_name == "Windshield":
                node.set_surface_override_material(slot, _glass)
            elif mat and FINISHES.has(mat.resource_name):
                node.set_surface_override_material(slot, _finish(mat))
            elif mat and mat.resource_name in ["Brake lights", "Lamps", "Markers", "SignalLeft", "SignalRight"]:
                var key := mat.resource_name
                if not _emission.has(key):
                    _emission[key] = mat.duplicate()
                node.set_surface_override_material(slot, _emission[key])
    _left = _emission.get("SignalLeft")
    _right = _emission.get("SignalRight")
    _make_interior(index)
    animate(0, 0, 0, 0, 0, false, false, false)

func _part(id: String) -> Node3D:
    return _model.find_child(id, true, false) as Node3D

func animate(delta: float, speed: float, steer: float, door: float, bend: float,
        lights: bool, brake: bool, rain: bool, rpm: float = 0.0) -> void:
    _spin = fposmod(_spin - delta * speed / _radius, TAU)
    for wheel in _front:
        wheel.basis = Basis(Vector3.UP, -steer) * Basis(Vector3.RIGHT, _spin)
    for wheel in _rear:
        wheel.rotation.x = _spin
    _steering.basis = Basis(STEER_AXIS.normalized(), -steer * 15.0)
    var dial := DIAL_AXIS.normalized()
    _speed.basis = Basis(dial, deg_to_rad(222.0 - 264.0 * clampf(absf(speed) * 0.03, 0, 1)))
    var rev_target := clampf(rpm / 3000.0, 0.0, 1.0) if rpm > 0.0 else 0.23
    _rpm_level = lerpf(_rpm_level, rev_target, 1.0 - exp(-delta * 5.2))
    _rpm.basis = Basis(dial, deg_to_rad(222.0 - 264.0 * _rpm_level))
    for i in _doors.size():
        _doors[i].rotation.y = smoothstep(0.0, 1.0, door) * (-1.51 if i % 2 == 0 else 1.51)
    if rain or _sweep > 0.0:
        _sweep += delta * 3.95
        if _sweep >= TAU:
            _sweep = fmod(_sweep, TAU) if rain else 0.0
        _wiper_l.rotation.z = 0.648 * (1.0 - cos(_sweep))
        _wiper_r.rotation.z = -_wiper_l.rotation.z
    if rain or _water > 0.0:
        _water = move_toward(_water, 1.0 if rain else 0.0, delta * 0.57)
        _age = fmod(_age + delta, 900.0)
        _glass.set_shader_parameter("elapsed", _age)
        _glass.set_shader_parameter("water", _water)
        _glass.set_shader_parameter("phase", _sweep)
    if _trailer:
        _trailer.rotation.y = bend
        var start := Vector3(0, 0, 4.7)
        var end := Vector3(0, 0, 5.3) + _trailer.basis.z * 0.6
        for i in _bellows.size():
            var t := i / 12.0
            var fold := _bellows[i]
            fold.position = start.lerp(end, t)
            fold.rotation.y = t * bend
            fold.scale.z = 1.0 + absf(bend) * 0.76
    if _emission.has("Brake lights"):
        _emission["Brake lights"].emission_energy_multiplier = 9.0 if brake else (2.1 if lights else 0.38)
    if _emission.has("Lamps"):
        _emission["Lamps"].emission_energy_multiplier = 7.0 if lights else 0.34
    if _emission.has("Markers"):
        _emission["Markers"].emission_energy_multiplier = 2.0 if lights else 0.31
    var cam := get_viewport().get_camera_3d()
    if cam:
        var local := to_local(cam.global_position)
        var at_wheel := local.distance_squared_to(eye) < 0.33
        var in_cabin := at_wheel or local.distance_squared_to(salon) < 0.33
        _driver.visible = not at_wheel
        for bulb in _interior:
            bulb.visible = lights and in_cabin
    if _mirror_plane and _mirror_plane.visible:
        _clock += delta
        if _clock >= 0.055:
            _clock = fmod(_clock, 0.055)
            _rear_camera.global_transform = global_transform * Transform3D(Basis(Vector3.UP, PI - 0.115) * Basis(Vector3.RIGHT, -0.105), _center + Vector3(-0.02, 0, 0.062))
            _view.render_target_update_mode = SubViewport.UPDATE_ONCE

func mirror(on: bool) -> void:
    if on and not _view:
        _view = SubViewport.new()
        _view.size = Vector2i(126, 256)
        _view.world_3d = get_viewport().world_3d
        _view.render_target_update_mode = SubViewport.UPDATE_DISABLED
        _view.positional_shadow_atlas_size = 0
        add_child(_view)
        _rear_camera = Camera3D.new()
        _rear_camera.fov = 63.0
        _rear_camera.far = 150.0
        _rear_camera.near = 0.075
        _view.add_child(_rear_camera)
        _mirror_plane = MeshInstance3D.new()
        var surface := QuadMesh.new()
        surface.size = Vector2(0.185, 0.377)
        _mirror_plane.mesh = surface
        _mirror_plane.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        var mat := StandardMaterial3D.new()
        mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
        mat.uv1_scale = Vector3(-1, 1, 1)
        mat.uv1_offset = Vector3(1, 0, 0)
        mat.albedo_texture = _view.get_texture()
        _mirror_plane.material_override = mat
        add_child(_mirror_plane)
    if _mirror_plane:
        _mirror_plane.visible = on
        _mirror_plane.position = _center
        _clock = 1.0
        if not on:
            _view.render_target_update_mode = SubViewport.UPDATE_DISABLED

func _make_interior(index: int) -> void:
    var front: float = FRONT[index]
    for z in [front + 1.7, front + 4.26, front + 7.24]:
        var bulb := OmniLight3D.new()
        _model.add_child(bulb)
        bulb.position = Vector3(0, 2.37, z)
        bulb.light_color = Color("fff3dc")
        bulb.light_energy = 0.38
        bulb.omni_range = 2.68
        bulb.omni_attenuation = 0.89
        bulb.visible = false
        _interior.append(bulb)
    var library: Node3D = load("res://world/traffic/traffic.glb").instantiate()
    _driver = _rider(library.get_node("Hiker").mesh, Color("2c4b65"), 0.66, true)
    _model.add_child(_driver)
    _driver.position = Vector3(-0.675, 0.911, front + 1.281)
    var seats := _model.find_children("Seat*", "Node3D", true, false)
    var rng := RandomNumberGenerator.new()
    rng.seed = 1924 + index
    # Keep seats in the two sections attached to their own coach.
    while not seats.is_empty():
        var seat: Node3D = seats.pop_at(rng.randi_range(0, seats.size() - 1))
        var species: String = ["Hiker", "Runner", "Jacket"][rng.randi_range(0, 2)]
        var cloth := Color(WARDROBE[rng.randi_range(0, WARDROBE.size() - 1)])
        var character := _rider(library.get_node(species).mesh, cloth, rng.randf_range(0.13, 0.95), false)
        seat.add_child(character)
        character.rotation.y = PI if seat.name.begins_with("SeatB") else 0.0
        character.scale = Vector3(0.87, rng.randf_range(0.88, 1.015), 0.9)
        character.visible = false
        _cast.append(character)
    library.free()
    _stop = Label3D.new()
    _model.add_child(_stop)
    _stop.position = Vector3(0, 2.485, front + 2.07)
    _stop.font_size = 64
    _stop.pixel_size = 0.00118
    _stop.modulate = Color("ffbf58")
    _stop.outline_size = 0
    _stop.double_sided = false
    _stop.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    var plate := MeshInstance3D.new()
    plate.mesh = QuadMesh.new()
    plate.mesh.size = Vector2(0.994, 0.14)
    var blank := StandardMaterial3D.new()
    blank.albedo_color = Color("111923")
    plate.material_override = blank
    plate.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    plate.position.z = -0.003
    _stop.add_child(plate)
    service(0, "Невский проспект")

func _rider(mesh: Mesh, cloth: Color, style: float, driver: bool) -> MeshInstance3D:
    var person := MeshInstance3D.new()
    person.mesh = mesh
    person.extra_cull_margin = 0.7
    var mat := ShaderMaterial.new()
    mat.shader = SEATED
    mat.set_shader_parameter("driver", driver)
    mat.set_shader_parameter("style", style)
    mat.set_shader_parameter("cloth", cloth)
    person.material_override = mat
    return person

func service(people: int, stop_name: String) -> void:
    if people != _count:
        _count = people
        for i in _cast.size():
            _cast[i].visible = i < people
    if _station != stop_name:
        _station = stop_name
        _stop.text = stop_name.replace("Метро «", "").replace("»", "").to_upper()
        _stop.font_size = mini(64, int(1090.0 / maxf(_stop.text.length(), 1.0)))

func signal_lights(indicator: int, flash: bool) -> void:
    if _left and _right:
        _left.emission_energy_multiplier = 9.0 if flash and indicator == -1 else 0.13
        _right.emission_energy_multiplier = 9.0 if flash and indicator == 1 else 0.13
