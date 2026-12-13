extends Node3D
## Метры вдоль Невского, поперечное смещение от оси, разворот фасада,
## масштаб по горизонтали и радиус объекта. Фасады собраны в Blender.
const DIR := "res://world/landmarks/"
const SITES := [
	["admiralty", -887.0, 0.0, PI, 1.0, 140.0],
	["kazan", -128.5, 19.5, -PI/2, 1.0, 111.0],
	["singer", -39.0, -20.5, PI/2, 1.221, 35.0],
	["saviour", 0.0, -310.0, PI/2, 1.0, 42.0],
	["gostiny", 366.5, 22.0, -PI/2, 1.0, 125.0],
	["theatre", 589.5, 19.8, -PI/2, 1.0, 72.0],
	["eliseev", 657.5, -19.8, PI/2, 1.0, 26.0],
	["anichkov", 805.0, 19.5, -PI/2, 1.0, 120.0],
	["horses", 978.0, 0.0, 0.0, 1.0, 33.0],
	["obelisk", 2067.5, -21.2, PI/2, 1.0, 42.0],
	["station", 2102.5, 33.5, -PI/2, 1.0, 83.0],
	["lavra", 3687.0, 14.0, 0.0, 1.0, 100.0],
]
var _road
var _instances := {}
var _surfaces := {}
var _pending := {}
var _lamps := {}
var _pos := -INF
var _dusk := -1.0

func setup(route) -> void:
	_road = route

func _material(source:StandardMaterial3D) -> StandardMaterial3D:
	var tag := source.resource_name
	if _surfaces.has(tag):
		return _surfaces[tag]
	var mat := source.duplicate() as StandardMaterial3D
	mat.vertex_color_use_as_albedo = true
	mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	match tag:
		"lm_stone", "lm_metal":
			mat.albedo_texture = load(DIR + ("masonry.png" if tag == "lm_stone" else "verdigris.png"))
			if not _road.mobile:
				mat.normal_enabled = true
				mat.normal_texture = load(DIR + "relief.png")
				mat.normal_scale = 0.29 if tag == "lm_stone" else 0.14
			mat.emission_enabled = true
			mat.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
			mat.emission_texture = mat.albedo_texture
			mat.emission = Color(1.0,0.81,0.57)
			_lamps[mat] = 0.22 if tag == "lm_stone" else 0.13
		"lm_glass", "lm_window", "lm_gallery":
			mat.albedo_texture = load(DIR + "glazing.png")
			mat.uv1_scale = Vector3(0.31,0.23,1.0)
			mat.metallic_specular = 0.70
			if tag != "lm_glass":
				mat.emission_enabled = true
				mat.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
				mat.emission = Color(1.0,0.72,0.39)
				mat.emission_texture = mat.albedo_texture
				_lamps[mat] = 0.78 if tag == "lm_window" else 0.46
		"lm_books":
			mat.albedo_texture = load(DIR + "books.png")
			mat.emission_enabled = true
			mat.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
			mat.emission = Color(1.0,0.91,0.78)
			mat.emission_texture = mat.albedo_texture
			_lamps[mat] = 0.99
		"lm_leaf":
			mat.albedo_texture = load(DIR + "leaves.png")
			mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
			mat.alpha_scissor_threshold = 0.39
			mat.cull_mode = BaseMaterial3D.CULL_DISABLED
		"lm_gold", "lm_sign":
			mat.emission_enabled = true
			mat.emission = Color(1.0,0.75,0.35)
			_lamps[mat] = 1.12 if tag == "lm_sign" else 0.25
	_surfaces[tag] = mat
	return mat

func _mount(site:Array) -> void:
	var path := DIR + String(site[0]) + ".glb"
	if not ResourceLoader.exists(path):
		push_warning("Не найдена модель " + path)
		return
	var asset:PackedScene
	if _pending.has(path):
		asset = ResourceLoader.load_threaded_get(path) as PackedScene
		_pending.erase(path)
	else:
		asset = load(path) as PackedScene
	if not asset:
		push_error("Не удалось загрузить " + path)
		return
	var node := asset.instantiate() as Node3D
	node.name = String(site[0])
	node.position = _road.point(site[1],site[2],0.151)
	node.rotation.y = _road.yaw(site[1]) + float(site[3])
	node.scale.x = float(site[4])
	for model in node.find_children("*","MeshInstance3D",true,false):
		model.lod_bias = 0.64 if _road.mobile else 1.33
		for i in model.mesh.get_surface_count():
			var material := model.mesh.surface_get_material(i) as StandardMaterial3D
			if material:
				model.set_surface_override_material(i,_material(material))
	add_child(node)
	_instances[site[0]] = node
	_dusk = -1.0

func stream(s:float, night:float) -> void:
	if absf(s - _pos) > 4.0:
		_pos = s
		for site in SITES:
			var dist := absf(s - float(site[1])) - float(site[5])
			var path := DIR + String(site[0]) + ".glb"
			if dist < 540.0 and not _instances.has(site[0]):
				_mount(site)
			elif dist < 640.0 and not _instances.has(site[0]) and not _pending.has(path):
				# Предзагрузка до появления в кадре на скорости городского потока.
				if ResourceLoader.load_threaded_request(path,"PackedScene") == OK:
					_pending[path] = true
			elif dist > 680.0:
				if _instances.has(site[0]):
					_instances[site[0]].queue_free()
					_instances.erase(site[0])
				elif _pending.has(path) and ResourceLoader.load_threaded_get_status(path) != ResourceLoader.THREAD_LOAD_IN_PROGRESS:
					ResourceLoader.load_threaded_get(path)
					_pending.erase(path)
	if absf(_dusk - night) > 0.006:
		_dusk = night
		for mat in _lamps:
			mat.emission_energy_multiplier = night * float(_lamps[mat])

func _exit_tree() -> void:
	# A player can close the game between prefetch and placement.
	for path in _pending:
		ResourceLoader.load_threaded_get(path)
	_pending.clear()
