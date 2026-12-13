extends Node3D
## Single owner for time, route events, controls and scene transitions.
const MODELS=["Volgabus 4298.G4","Volgabus 5270.G2","МАЗ-216"]
const SPECS=["8,95 м    /    2 двери    /    138 кВт","12,0 м    /    3 двери    /    211 кВт","18,0 м    /    4 двери    /    235 кВт"]
const CAMERAS=["Сзади","Водитель","Салон","Спереди","Сверху"]
const LENGTH=[8.95,12.0,10.6]
const LIMITS=[55,95,145]
const QUALITY=["Экономно","Высоко","Ультра"]
const SETTINGS="user://preferences.cfg"
const MENU_S=-21.0
const STOP_TOL=8.5
var road=preload("res://scripts/route.gd").new()
var weather=preload("res://scripts/weather.gd").new()
var drive=preload("res://scripts/drive.gd").new()
const Sound=preload("res://scripts/sound.gd")
var sound
var cam=Camera3D.new()
var roads
var buildings
var landmarks
var traffic
var fleet
var ui
var state="menu"
var previous="menu"
var bus=1
var time_idx=0
var quality=0 if OS.has_feature("mobile") else 1
var touch=OS.has_feature("mobile")
var volume=3
var free_mode=false
var camera_id=0
var yaw_view=0.0
var tilt=0.0
var zoom=1.
var clock=0.0
var s:=MENU_S
var x:=8.65
var prev_front:=0.
var throttle:=0.
var brake:=0.
var steer_input:=0.
var door:=0.
var doors_open=false
var park=false
var lamps=false
var indicator=0
var flash=false
var people=0
var transported=0
var next=0
var finished_stops=0
var penalty=0
var infractions=0
var boarding=-1.0
var embarked=false
var board_count=0
var alight=0
var msg=""
var msg_left=0.
var collision_cooldown=0.
var speed_warning=0.0
var speeding=false
var ready_to_drive=false
var pointers={}
var input_look=-999
var fingers:Dictionary={}
var external_lights=[]
var _save:=ConfigFile.new()

var _show_ui=true
var _cam_dir:=0.
var _saved_metrics={}
var _delay=0.

func _ready():
	_read_prefs()
	for n in [weather,cam,drive]: add_child(n)
	cam.current=true
	cam.near=.045
	cam.far=490.0
	weather.setup(quality)
	weather.set_time(time_idx)
	weather.step(0.,cam)
	# Dynamic instantiation keeps only the selected vehicle resident.
	roads=_part("roads")
	buildings=_part("buildings")
	landmarks=_part("landmarks")
	traffic=_part("traffic")
	for n in [roads,buildings,landmarks,traffic]:
		n.setup(road)
	_select(bus)
	ui=load("res://scripts/ui.gd").new()
	var canvas:=CanvasLayer.new()
	add_child(canvas)
	canvas.add_child(ui)
	ui.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	ui.g=self
	_stream(0.01)
	_view(0.0)
	ready_to_drive=true
	get_tree().auto_accept_quit=false
	_audio()

func _part(id:String):
	var n=load("res://scripts/"+id+".gd").new()
	add_child(n)
	n.name=id
	return n

func _read_prefs():
	if _save.load(SETTINGS)==OK:
		quality=clampi(_save.get_value("play","quality",quality),0,2)
		bus=clampi(_save.get_value("play","bus",bus),0,2)
		touch=_save.get_value("play","touch",touch) or OS.has_feature("mobile")
		volume=clampi(_save.get_value("play","volume",volume),0,4)
		_saved_metrics=_save.get_value("play","records",{})
func _write_prefs():
	_save.set_value("play","quality",quality)
	_save.set_value("play","bus",bus)
	_save.set_value("play","volume",volume)
	_save.set_value("play","touch",touch)
	_save.set_value("play","records",_saved_metrics)
	_save.save(SETTINGS)

func _select(idx:int):
	bus=posmod(idx,3)
	if is_instance_valid(fleet):
		if fleet.has_method("mirror"): fleet.mirror(false)
		fleet.free()
	fleet=load("res://scripts/fleet.gd").new()
	drive.add_child(fleet)
	fleet.setup(bus)
	drive.setup(bus)
	external_lights.clear()
	for side in [-1,1]:
		var beam=SpotLight3D.new()
		fleet.add_child(beam)
		beam.position=Vector3(.92*side,.77,-LENGTH[bus]*.5-.09)
		beam.rotation_degrees=Vector3(-6,-side*7.,0.)
		beam.spot_range=36.0
		beam.spot_angle=28.0
		beam.spot_angle_attenuation=1.8
		beam.spot_attenuation=.66
		beam.light_color=Color("ffefcb")
		beam.light_energy=4.8
		external_lights.append(beam)
	for i in ([0,1] if bus==2 else [0]):
		var blob=MeshInstance3D.new()
		fleet.add_child(blob)
		blob.mesh=PlaneMesh.new()
		blob.mesh.size=Vector2(4.6,LENGTH[bus]*1.3 if i==0 else 9.0)
		blob.position=Vector3(0,.039 if i==0 else .04,0. if i==0 else 9.05)
		var m:=StandardMaterial3D.new()
		m.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED
		m.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA
		m.albedo_texture=preload("res://textures/shade.png")
		m.albedo_color=Color(1,1,1,.59)
		blob.material_override=m
		blob.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		blob.name="Contact"+str(i)
	_drive_to(MENU_S+(3.7 if bus==2 else 0.),0.)
	_visuals(0.)

func _drive_to(pos:float,across:=8.65,dir:=0.):
	s=pos
	x=across
	drive.warp(road.point(pos,x),road.yaw(pos)+dir)
	drive.gear=1
	_cam_dir=drive.rotation.y
	door=0.
	doors_open=false
	boarding=-1.
	embarked=false
	park=false
	indicator=0
	_prev_tracking()
	if is_instance_valid(traffic): traffic.reset()

func _prev_tracking():
	prev_front=road.locate(drive.position-drive.basis.z*LENGTH[bus]*.5).x

func _start():
	if not is_instance_valid(sound):
		sound=Sound.new()
		add_child(sound)
	_write_prefs()
	_change("play")
	next=0
	penalty=0
	transported=0
	people=0
	infractions=0
	finished_stops=0
	clock=0.
	drive.setup(bus)
	sound.configure(bus)
	_delay=0.
	_drive_to(road.stops[0][0])
	lamps=false
	speeding=false
	collision_cooldown=0.0
	speed_warning=0.
	msg_left=0.
	if free_mode: toast("Свободная поездка   •   Карта и перенос в меню паузы",4.)
	_camera(0,false)
	_stream(0.)
	_view(0.)
func _garage():
	_change("menu")
	if is_instance_valid(sound):
		sound.queue_free()
		sound=null
	people=0
	next=0
	_drive_to(MENU_S+(3.7 if bus==2 else 0.),0.)
	drive.setup(bus)
	_camera(0,false)
	weather.set_time(time_idx)
	clock=0.
	lamps=false
	_view(0.)
	_write_prefs()
func _finish():
	_change("end")
	var id=str(bus)
	_saved_metrics[id]=maxi(score(),_saved_metrics.get(id,0))
	_write_prefs()

func score()->int:
	return maxi(0,finished_stops*100+transported*3-penalty)

func _change(new_state:String):
	pointers.clear()
	input_look=-999
	fingers.clear()
	_show_ui=true
	state=new_state
	if ui:
		ui.visible=true
		ui.areas.clear()
	_audio()

func _audio():
	var playing=state=="play"
	AudioServer.set_bus_volume_db(0,linear_to_db([0.0,.22,.46,.74,1.][volume]*(1.0 if playing else .08)))
	if not is_instance_valid(sound): return
	for stream in sound.get_children():
		if stream is AudioStreamPlayer: stream.stream_paused=not playing

func toast(t:String,d:=2.5):
	msg=t
	msg_left=d
func fine(t:String,value:int):
	if free_mode:
		toast(t)
	else:
		penalty+=value
		infractions+=1
		toast(t+"    −%d" % value)

func can_board()->bool:
	return not free_mode and next<road.stops.size() and absf(road.stops[next][0]-s)<=STOP_TOL and x>7.05 and x<9.5 and cos(drive.rotation.y-road.yaw(s))>.935

func _toggle_doors():
	if _delay>0.: return
	if absf(drive.speed)>.12:
		toast("Сначала полностью остановитесь")
		return
	if boarding>=0.0:
		toast("Дождитесь окончания посадки",1.)
		return
	doors_open=not doors_open
	if not doors_open:
		sound.bell()
		if embarked:
			embarked=false
			if next>=road.stops.size():
				_delay=.97
	elif not can_board() and not free_mode:
		toast("Для посадки остановитесь у знака в правой полосе",3.)

func _service(dt:float):
	door=move_toward(door,1. if doors_open else 0.,dt*1.12)
	if free_mode: return
	if _delay>0.:
		_delay-=dt
		if _delay<=0.: _finish()
		return
	if next>=road.stops.size(): return
	if doors_open and door>.92 and boarding<0 and can_board():
		var final:bool=next==road.stops.size()-1
		alight=people if final else mini(people,0 if next==0 else maxi(1,roundi(people*(.23+.065*(next%4)))))
		board_count=mini(LIMITS[bus]-people+alight,traffic.waiting(next))
		boarding=0.
		traffic.board(next,drive.to_global(Vector3(1.38,.15,[-3.654,-4.986,-4.286][bus])),alight,drive.to_global(Vector3(1.38,.15,[.371,-.279,.612][bus])))
	if boarding>=0:
		boarding+=dt
		if boarding>=5.:
			people+=board_count-alight
			transported+=alight
			finished_stops+=1
			boarding=-1.
			embarked=true
			next+=1
			toast("Вошли  %d     •     Вышли  %d" % [board_count,alight],1.7)
	elif s>road.stops[next][0]+24. and not doors_open:
		if next==road.stops.size()-1:
			toast("Конечная позади   •   Вернитесь к остановке",1.)
		else:
			fine("Пропуск остановки",65)
			next+=1

func _physics_process(dt):
	if not ready_to_drive or state!="play": return
	clock+=dt
	msg_left-=dt
	collision_cooldown-=dt
	_service(dt)
	_read_pedals()
	var old:Transform3D=drive.transform
	var old_bend:float=drive.bend
	var prev_v:float=drive.speed
	drive.step(dt,throttle,brake,steer_input,park,door,weather.wet,people)
	var loc:Vector2=road.locate(drive.position)
	s=loc.x
	x=loc.y
	var impact=_contact()
	if impact!="" and absf(drive.speed)>.0001:
		drive.transform=old
		drive.bend=old_bend
		var prev=road.locate(old.origin)
		s=prev.x
		x=prev.y
		drive.impact()
		if collision_cooldown<=0.:
			if absf(prev_v)>1.0:
				sound.collision()
				fine(impact,35)
			else: toast(impact+"   •   Сдайте назад или нажмите R")
			collision_cooldown=2.4
	_rules(dt)
	if drive.articulation_lock: toast("Выпрямите автобус передним ходом",1.3)
	if indicator!=0 and (fmod(clock,.78)<.39)!=flash:
		flash=not flash
		sound.tick()
	if indicator==0: flash=false
	sound.reverse(drive.gear<0)
	sound.update(dt,drive.speed,drive.rpm,throttle,brake,door,weather.rain,camera_id==1 or camera_id==2)

func _on_road(coord:Vector2,rad:float)->bool:
	if coord.x<road.start or coord.x>road.end_s: return false
	if absf(coord.y)<=10.61-rad: return true
	if absf(coord.y)>93.0: return false
	for cross in road.crossings:
		if absf(cross[0]-coord.x)<=cross[1]-rad+.18 and road.branch(cross[0],signi(int(coord.y))): return true
	return false

func _contact()->String:
	var z:float=-LENGTH[bus]*.5+1.18
	var step_len:float=(LENGTH[bus]-2.36)/6.
	for i in (12 if bus==2 else 7):
		var p:Vector3
		if i<7: p=drive.position+drive.basis.z*(z+i*step_len)
		else: p=drive.position+drive.basis.z*5.3+drive.basis.z.rotated(Vector3.UP,drive.bend)*((i-6)*1.25)
		var test:Vector2=road.locate(p)
		if not _on_road(test,1.22):
			return "Граница карты" if test.x<road.start or test.x>road.end_s or absf(test.y)>93. else "Наезд на бордюр"
		if traffic.collides(p,1.14): return "Столкновение"
	return ""

func _rules(dt):
	if absf(drive.speed)*3.6>62.:
		speed_warning+=dt
		if speed_warning>1.5 and not speeding:
			speeding=true
			fine("Превышение скорости",20)
	elif absf(drive.speed)<16.:
		speed_warning=0.
		speeding=false
	var front:float=road.locate(drive.position-drive.basis.z*LENGTH[bus]*.5).x
	for cross in road.crossings:
		var line:float=cross[0]-cross[1]-8.
		if prev_front<line and front>=line and road.light(cross[0],clock)==2:
			fine("Проезд на красный",40)
	prev_front=front

func _read_pedals():
	var eq:=pointers.values()
	throttle=float(Input.is_physical_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP) or "gas" in eq)
	brake=float(Input.is_physical_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN) or "brake" in eq)
	steer_input=float(Input.is_physical_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT) or "right" in eq)-float(Input.is_physical_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT) or "left" in eq)
	if Input.is_physical_key_pressed(KEY_SHIFT): steer_input*=.36
	if Input.is_key_pressed(KEY_SPACE): brake=1.
	if Input.get_connected_joypads().size():
		var joy:=Input.get_connected_joypads()[0]
		var axis:=Input.get_joy_axis(joy,JOY_AXIS_LEFT_X)
		if absf(axis)>.1: steer_input=axis
		throttle=maxf(throttle,Input.get_joy_axis(joy,JOY_AXIS_TRIGGER_RIGHT))
		brake=maxf(brake,Input.get_joy_axis(joy,JOY_AXIS_TRIGGER_LEFT))

func _stream(dt):
	roads.stream(s,weather.night,weather.wet,clock)
	buildings.stream(s,weather.night)
	landmarks.stream(s,weather.night)
	traffic.visible=state!="menu" and not (state in ["help","settings"] and previous=="menu")
	if traffic.visible: traffic.step(dt,s,x,drive.speed,weather.night,clock)
func _visuals(dt):
	fleet.reflections(road.point(s),road.yaw(s),weather.night,weather.wet)
	var lights=lamps or weather.night>.15 or weather.rain>.18 or weather.mist>.2
	fleet.rotation.x=drive.pitch*.18
	fleet.rotation.z=drive.roll*.5
	fleet.animate(dt,drive.speed,drive.steer,door,drive.bend,lights,brake>.08 or park or doors_open,weather.rain>.05,drive.rpm)
	if fleet.has_method("signal_lights"): fleet.signal_lights(indicator,flash)
	if fleet.has_method("service"): fleet.service(people,road.stops[mini(next,road.stops.size()-1)][1] if not free_mode else "Невский проспект")
	if bus==2:
		var shadow=fleet.get_node("Contact1")
		shadow.position=Vector3(0,.04,5.3)+Vector3.BACK.rotated(Vector3.UP,drive.bend)*3.75
		shadow.rotation.y=drive.bend
	for beam in external_lights:
		beam.visible=lights and (weather.night>.08 or weather.mist>.3 or weather.rain>.3)

func _process(dt):
	if not ready_to_drive: return
	var menu=state=="menu" or (state in ["help","settings"] and previous=="menu")
	if state=="play" or menu:
		weather.step(0. if menu else dt,cam)
		_visuals(dt if not menu else 0.)
		_stream(dt if not menu else 0.)
		_view(dt)
	ui.queue_redraw()

func _camera(idx:int,announce:=true):
	camera_id=posmod(idx,CAMERAS.size())
	yaw_view=0.
	tilt=0.
	zoom=1.
	_cam_dir=drive.rotation.y
	if fleet.has_method("mirror"):
		fleet.mirror(camera_id==1 and quality>0 and state=="play")
	if announce: toast("Камера   /   "+CAMERAS[camera_id],1.25)

func _view(dt:float):
	cam.far=330. if quality==0 else 490.
	cam.near=.06
	var menu=state=="menu" or (state in ["help","settings"] and previous=="menu")
	if menu:
		var factor:float=maxf(1.,(16./9.)/get_viewport().get_visible_rect().size.aspect())
		# Optical zoom keeps the orbit clear of the long articulated coach.
		cam.fov=rad_to_deg(2.*atan(tan(deg_to_rad(26.5))*factor*zoom))
		var pivot:Vector3=road.point(MENU_S,0.,1.67)
		var offset:=Vector3(9.8,1.15,-13.6)
		cam.position=pivot+offset.rotated(Vector3.UP,yaw_view)
		cam.look_at(pivot)
		cam.rotate_y(.17*zoom)
		return
	_cam_dir=lerp_angle(_cam_dir,drive.rotation.y,1.-exp(-dt*6.))
	var yaw:float=drive.rotation.y+yaw_view
	var base:Vector3=drive.position
	match camera_id:
		0,3:
			var rear:bool=camera_id==0
			cam.fov=rad_to_deg(2.*atan(tan(deg_to_rad(28.5))*zoom))
			var z:float=8.8+(12.7 if bus==2 and rear else LENGTH[bus]*.5)
			var offset:=Vector3(0.,0.,(z if rear else -z))
			var dir:float=_cam_dir+yaw_view
			var target:Vector3=base+Vector3.UP*1.5
			var height:float=clampf(5.65+tilt*z,1.1,14.)
			cam.position=base+offset.rotated(Vector3.UP,dir)+Vector3.UP*height
			cam.look_at(target+Vector3.FORWARD.rotated(Vector3.UP,dir)*(3.0*minf(zoom,1.) if rear else 0.))
		1,2:
			cam.position=fleet.to_global(fleet.eye if camera_id==1 else fleet.salon)
			cam.fov=(66. if camera_id==1 else 72.)*zoom
			cam.near=.032
			cam.rotation=Vector3((-.193 if camera_id==1 else -.125)+tilt+drive.pitch*.45,yaw,drive.roll*.54)
		4:
			cam.fov=53.
			cam.position=base+Vector3.UP*26.*zoom+Vector3.BACK.rotated(Vector3.UP,yaw)*5.
			cam.look_at(base,Vector3.FORWARD.rotated(Vector3.UP,yaw))

func _reset_position():
	if next>=road.stops.size() and not free_mode:
		_finish()
		return
	if boarding>=0: traffic.cancel_board()
	var pos:=clampf(s,road.start+21.,road.end_s-21.)
	if not free_mode and next<road.stops.size():
		pos=minf(pos,road.stops[next][0])
	for cross in road.crossings:
		if absf(pos-cross[0])<cross[1]+18.: pos=cross[0]-cross[1]-19.
	_drive_to(pos)
	toast("Автобус возвращён в правую полосу")
func _back():
	match state:
		"play": _change("pause")
		"pause": _change("play")
		"help","settings","map": _change(previous)
		"end": _garage()
		"menu": _change("quit")
		"quit": _change("menu")
func action(id:String):
	match id:
		"start": _start()
		"resume": _change("play")
		"over": _garage()
		"route": free_mode=false
		"free": free_mode=true
		"next": _select(bus+1)
		"prev": _select(bus-1)
		"camera": _camera(camera_id+1)
		"door": _toggle_doors()
		"horn": sound.horn()
		"reset":
			_change("play")
			_reset_position()
		"gear":
			if absf(drive.speed)<.10:
				drive.gear=-drive.gear
				toast("Задний ход" if drive.gear<0 else "Автомат   •   D")
			else: toast("Остановитесь для переключения")
		"hand": park=not park
		"ind_l": indicator=-1 if indicator!=-1 else 0
		"ind_r": indicator=1 if indicator!=1 else 0
		"light":
			lamps=not lamps
			toast("Ближний свет" if lamps else "Свет   •   Авто")
		"time":
			time_idx=(time_idx+1)%4
			weather.set_time(time_idx)
			weather.step(0.,cam)
			_refresh_world()
			if state=="play": toast("Время   •   "+weather.TIMES[time_idx])
		"sky":
			weather.set_weather((weather.mode+1)%5)
			weather.step(0.,cam)
			_refresh_world()
			if state=="play": toast("Погода   •   "+weather.NAMES[weather.mode])
		"settings","help","map":
			previous=state
			_change(id)
		"back","pause","resume_menu": _back()
		"quality":
			quality=(quality+1)%3
			weather.graphics(quality)
			if camera_id==1: fleet.mirror(quality>0)
			_write_prefs()
		"touch":
			touch=!touch
			_write_prefs()
		"volume":
			volume=(volume+1)%5
			_audio()
			_write_prefs()
		"fullscreen":
			if DisplayServer.window_get_mode()==DisplayServer.WINDOW_MODE_FULLSCREEN:
				DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED)
			else: DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN)
		"quit": _leave()
		_:
			if id.begins_with("go") and state=="map" and free_mode:
				var p=int(id.substr(2))
				_drive_to(road.stops[p][0] if p>=0 else -736.)
				_change("play")
				_refresh_world()
func _refresh_world():
	_visuals(0.)
	_stream(0.)
func _leave():
	if not ready_to_drive: return
	ready_to_drive=false
	_write_prefs()
	if is_instance_valid(sound):
		sound.queue_free()
		await get_tree().create_timer(.25).timeout
	get_tree().quit()

func _notification(what):
	if what==NOTIFICATION_WM_CLOSE_REQUEST:
		_leave()
	elif what==NOTIFICATION_WM_GO_BACK_REQUEST and ready_to_drive:
		_back()
	elif what in [NOTIFICATION_APPLICATION_FOCUS_OUT,NOTIFICATION_APPLICATION_PAUSED] and state=="play" and ready_to_drive:
		_change("pause")
func _input(e):
	if not ready_to_drive: return
	if e is InputEventKey and e.pressed and not e.echo:
		var key=e.physical_keycode if e.physical_keycode else e.keycode
		if key==KEY_ESCAPE: _back()
		elif key==KEY_F11: action("fullscreen")
		elif key==KEY_F1 and state in ["menu","play","pause"]: action("help")
		elif key in [KEY_ENTER,KEY_KP_ENTER]:
			match state:
				"menu","end": _start()
				"quit": action("quit")
				"pause","map","help","settings": _back()
		elif state=="menu":
			match key:
				KEY_A,KEY_LEFT: action("prev")
				KEY_D,KEY_RIGHT: action("next")
				KEY_T: action("time")
				KEY_P: action("sky")
				KEY_TAB: free_mode=not free_mode
		elif state=="play":
			var click={KEY_C:"camera",KEY_E:"door",KEY_R:"reset",KEY_V:"gear",KEY_B:"hand",KEY_T:"time",KEY_P:"sky",KEY_L:"light",KEY_H:"horn",KEY_Z:"ind_l",KEY_X:"ind_r",KEY_M:"map"}
			if key in click: action(click[key])
			if key>=KEY_1 and key<=KEY_5: _camera(key-KEY_1)
			if key==KEY_F2 and not touch:
				_show_ui=not _show_ui
				ui.visible=_show_ui
	if e is InputEventJoypadButton and e.pressed:
		if e.button_index==JOY_BUTTON_START and state=="menu": _start()
		elif e.button_index==JOY_BUTTON_START: _back()
		elif state=="play":
			var pads={JOY_BUTTON_A:"door",JOY_BUTTON_B:"hand",JOY_BUTTON_X:"gear",JOY_BUTTON_Y:"camera",JOY_BUTTON_LEFT_SHOULDER:"ind_l",JOY_BUTTON_RIGHT_SHOULDER:"ind_r",JOY_BUTTON_BACK:"reset"}
			if e.button_index in pads: action(pads[e.button_index])
		elif state=="menu":
			if e.button_index==JOY_BUTTON_A: _start()
			if e.button_index==JOY_BUTTON_DPAD_LEFT: action("prev")
			if e.button_index==JOY_BUTTON_DPAD_RIGHT: action("next")
	if e is InputEventMouseButton:
		if e.button_index==MOUSE_BUTTON_LEFT: _pointer(-1,e.position,e.pressed)
		if e.button_index==MOUSE_BUTTON_RIGHT and e.pressed and state in ["menu","play"]: _camera(camera_id,false)
		if e.pressed and e.button_index in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_DOWN]:
			_zoom(pow(1.11, (1. if e.button_index==MOUSE_BUTTON_WHEEL_DOWN else -1.) * maxf(e.factor,0.2)))
	elif e is InputEventScreenTouch:
		_pointer(e.index,e.position,e.pressed)
	elif e is InputEventMouseMotion and input_look==-1:
		_look(e.relative)
	elif e is InputEventScreenDrag:
		if fingers.has(e.index):
			var old_span:=_span()
			fingers[e.index]=e.position
			if fingers.size()==2:
				var span:=_span()
				if minf(old_span,span)>10.: _zoom(old_span/span)
			elif fingers.size()==1: _look(e.relative)
		elif pointers.get(e.index,"") in ["left","right","brake","gas"]:
			var under=ui.hit(e.position)
			if under in ["left","right","brake","gas"]: pointers[e.index]=under
func _pointer(id:int,pos:Vector2,down:bool):
	if not down:
		pointers.erase(id)
		fingers.erase(id)
		if id==input_look: input_look=-999
		return
	var what:String=ui.hit(pos) if ui.visible else ""
	if what=="" and state in ["menu","play"]:
		if id>=0: fingers[id]=pos
		else: input_look=id
	elif what!="":
		pointers[id]=what
		action(what)
func _span()->float:
	if fingers.size()!=2: return 0.
	var points:=fingers.values()
	return points[0].distance_to(points[1])

func _zoom(scale_factor:float):
	if state not in ["menu","play"]: return
	zoom=clampf(zoom*scale_factor,.32,1.45 if state=="menu" or camera_id in [0,3,4] else 1.25)

func _look(motion:Vector2):
	yaw_view=wrapf(yaw_view-motion.x*.0042*minf(zoom,1.),-PI,PI)
	if state=="play":
		tilt=clampf(tilt+motion.y*.003*minf(zoom,1.),-.6,.66)
