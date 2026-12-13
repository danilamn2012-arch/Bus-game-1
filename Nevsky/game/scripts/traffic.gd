extends Node3D
## Traffic runs in route coordinates. Positions are converted to world space
## only for the streamed area. 6 car bodies, 4 walkers and 1 batch of decals.
const MODELS := preload("res://world/traffic/traffic.glb")
const LIFE := preload("res://world/traffic/life.gdshader")
const CONTACT := preload("res://world/traffic/contact.gdshader")
const TYPES := ["Sedan", "Hatch", "Estate", "Cross", "Taxi", "Delivery", "Hiker", "Coat", "Runner", "Jacket"]
const LENGTH := [4.69, 4.12, 4.734, 4.53, 4.52, 5.31]
const TRACK := [2.77, 2.52, 2.79, 2.68, 2.65, 3.126]
const TIRE := [.326, .308, .335, .370, .315, .368]
const PAINT := ["dedcda","babdc5","b1b8bd","8c98a4","2a3039","2b303c","494f55","212730","284069",
		"dddeda","665a57","c5bab1","c3c4c6","262831","f3f6fa","f1f0eb","538092","8d1c24","e2e1df",
		"ad2623","243f6a","61908c","274c65","35404c","525e6b","333d53","6c7464","6988a2"]
const WARDROBE := ["3b4658","418087","ac3442","c69157","885035","566e70","2d3941","4d4859","847588",
		"908070","4f5c80","6c7966","393236","3b4962","a64f31","405760","434548","254580","7593a1",
		"173c54","e6d9cd","865c5c","ae805c","415767","485355","d4cabe","5c6366","c2952b","344667"]
const LANES := [1.75,5.25,-1.75,-5.25,-8.75]
const DECAL := 10

class Car:
	var s:float
	var x:float
	var v:float
	var cruise:float
	var half:float
	var type:int
	var data:Color
	var wait_for:float

class Person:
	var s:float
	var x:float
	var v:float
	var heading:float
	var height:float
	var type:int
	var data:Color
	var start:Vector3

var route
var _rng := RandomNumberGenerator.new()
var _lanes := []
var _walkers:Array[Person] = []
var _alighting:Array[Person] = []
var _near_junctions := []
var _sector := INF
var _platforms := []
var _served := {}
var _signals := []
var _nearby:Array[Car] = []
var _meshes:Array[MultiMesh] = []
var _materials:Array[ShaderMaterial] = []
var _used := PackedInt32Array()
var _car_radius := 213.
var _ped_radius := 119.
var _last_s := INF
var _last_night := -1.
var _boarding := -1
var _timer := 0.
var _door := Vector3.ZERO

func setup(r) -> void:
	route=r
	_car_radius=148. if route.mobile else 213.
	_ped_radius=76. if route.mobile else 119.
	var library:=MODELS.instantiate()
	for i in TYPES.size():
		var model:MeshInstance3D=library.get_node(TYPES[i])
		var material:=ShaderMaterial.new()
		material.shader=LIFE
		if i<6:
			material.set_shader_parameter("tire",TIRE[i])
			material.set_shader_parameter("axle_half",TRACK[i]*.5)
		_batch(model.mesh,material,64)
	library.free()
	var patch:=PlaneMesh.new()
	patch.size=Vector2.ONE
	var contact:=ShaderMaterial.new()
	contact.shader=CONTACT
	_batch(patch,contact,204)
	reset()

func _batch(mesh:Mesh,mat:ShaderMaterial,capacity:int) -> void:
	var mm:=MultiMesh.new()
	mm.transform_format=MultiMesh.TRANSFORM_3D
	mm.use_custom_data=true
	# Explicit white keeps the source vertex colours on the OpenGL renderer.
	mm.use_colors=true
	mm.instance_count=capacity
	mm.mesh=mesh
	mm.visible_instance_count=0
	for i in capacity:
		mm.set_instance_color(i,Color.WHITE)
	var draw:=MultiMeshInstance3D.new()
	draw.multimesh=mm
	draw.material_override=mat
	if _meshes.size()==DECAL:
		draw.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(draw)
	_meshes.append(mm)
	_materials.append(mat)
	_used.append(0)

func _draw(id:int,basis:Basis,pos:Vector3,data:Color) -> void:
	var mm:=_meshes[id]
	var slot:=_used[id]
	if slot>=mm.instance_count:
		return
	mm.set_instance_transform(slot,Transform3D(basis,pos))
	mm.set_instance_custom_data(slot,data)
	_used[id]+=1

func _dye(rgb:String) -> Color:
	var tint:=Color(rgb)
	# r: gait / wheel phase; g: gait weight / brake; b+a: compressed paint.
	return Color(_rng.randf(),0.,(roundf(tint.r*15.)*16.+roundf(tint.g*15.))/255.,tint.b)

func _person() -> Person:
	var p:=Person.new()
	p.type=_rng.randi_range(6,9)
	p.height=_rng.randf_range(.915,1.066)
	if p.type in [7,9]:
		p.height*=.953
	p.data=_dye(WARDROBE[_rng.randi()%WARDROBE.size()])
	return p

func _character(p:Person,at:Vector3,angle:float,gait:float) -> void:
	var pose:=Basis(Vector3.UP,angle).scaled(Vector3.ONE*p.height)
	p.data.g=gait
	_draw(p.type,pose,at,p.data)
	_draw(DECAL,Basis.from_scale(Vector3(1.,1.,.71)),at+Vector3.UP*.021,Color.RED)

func reset() -> void:
	_rng.seed=78124
	_last_s=INF
	_served.clear()
	_platforms.clear()
	_nearby.clear()
	_signals.clear()
	_alighting.clear()
	_sector=INF
	_boarding=-1
	for i in route.stops.size():
		var queue:Array[Person]=[]
		var count:=0 if i==route.stops.size()-1 else _rng.randi_range(4,8)
		for j in count:
			var p:=_person()
			# Passengers face traffic. Stagger them in front of the shelter.
			p.s=route.stops[i][0]+3.7-j*.88+_rng.randf_range(-.135,.135)
			p.x=_rng.randf_range(11.62,12.76)
			p.heading=route.yaw(p.s)+_rng.randf_range(1.44,2.52)
			p.start=route.point(p.s,p.x,.15)
			queue.append(p)
		_platforms.append(queue)
	for junction in route.crossings:
		var crowd:Array[Person]=[]
		for dir in [-1,1]:
			for j in _rng.randi_range(2,4):
				var p:=_person()
				p.s=junction[0]+dir*(junction[1]+4.)+(j-1.5)*.8
				p.x=11.8 if j%2==0 else -11.8
				p.v=_rng.randf_range(1.59,1.85)
				crowd.append(p)
		_signals.append(crowd)
	for mm in _meshes:
		mm.visible_instance_count=0

func waiting(i:int) -> int:
	if i<0 or i>=_platforms.size() or _served.has(i):
		return 0
	return _platforms[i].size()

func board(stop_index:int,target:Vector3,alight:=0,exit:Vector3=Vector3.ZERO) -> void:
	if _boarding==stop_index or stop_index<0 or stop_index>=_platforms.size():
		return
	if waiting(stop_index)==0 and alight<=0:
		return
	_boarding=stop_index
	_door=target
	_timer=0.
	if alight<=0:
		return
	# Passengers leave through the central doors and disperse along the street.
	# Each group continues on the pavement after the doors close.
	var loc:Vector2=route.locate(exit)
	for i in mini(alight,12):
		var p:=_person()
		p.start=exit
		p.v=-_rng.randf_range(1.13,1.56)
		p.s=loc.x-_rng.randf_range(1.1,2.4)
		p.x=_rng.randf_range(11.45,12.79)
		p.heading=-4.25*i/maxf(1.,mini(alight,12)-1)
		_alighting.append(p)

func cancel_board() -> void:
	_alighting.clear()
	_boarding=-1

func _disperse(dt:float) -> void:
	for i in range(_alighting.size()-1,-1,-1):
		var p:=_alighting[i]
		p.heading+=dt
		if p.heading<=0:
			continue
		var goal:Vector3=route.point(p.s,p.x,.15)
		var walk:=p.start.distance_to(goal)
		var t:=clampf(p.heading*1.77/maxf(walk,.15),0.,1.)
		if t>=1.:
			p.heading=PI
			_walkers.append(p)
			_alighting.remove_at(i)
			continue
		var at:=p.start.lerp(goal,t)
		at.y=.15+.22*(1.-smoothstep(.0,.32,t))
		var yaw:=lerp_angle(atan2(p.start.x-goal.x,p.start.z-goal.z),PI+route.yaw(p.s),smoothstep(.7,1.,t))
		p.data.r=fposmod(p.data.r+dt*1.16,1.)
		_character(p,at,yaw,.94)

func _platform(s:float,dt:float,clock:float) -> void:
	if _boarding>=0:
		_timer+=dt
		if _timer>=5.:
			_served[_boarding]=true
			_boarding=-1
	for i in _platforms.size():
		if _served.has(i) or absf(route.stops[i][0]-s)>_ped_radius:
			continue
		var queue:Array=_platforms[i]
		for j in queue.size():
			var p:Person=queue[j]
			var at:=p.start
			var angle:=p.heading+sin(clock*.79+j*3.1)*.063
			var gait:=0.
			if i==_boarding:
				var arrival:=1.52+3.41*j/maxf(1.,queue.size()-1)
				if _timer>=arrival:
					continue
				var distance:=p.start.distance_to(_door)
				var duration:=minf(arrival,maxf(.72,distance/1.53))
				var progress:=clampf(1.-(arrival-_timer)/duration,0.,1.)
				at=p.start.lerp(_door,progress)
				at.y=.15+smoothstep(.73,1.,progress)*.19
				angle=lerp_angle(angle,atan2(p.start.x-_door.x,p.start.z-_door.z),minf(1.,progress*5.))
				if progress>0.:
					gait=.87
					p.data.r=fposmod(p.data.r+dt*1.126,1.)
			_character(p,at,angle,gait)

func _crosswalk(s:float,clock:float) -> void:
	# Two zebras per junction. Enter after yellow with enough time left
	# to clear all six lanes even at the slowest walking speed.
	for i in route.crossings.size():
		var center:float=route.crossings[i][0]
		if absf(s-center)>_ped_radius:
			continue
		var red_time:=fposmod(clock-center/12.+13.,52.)-33.
		var turn:=int(floorf((clock-center/12.+13.)/52.))%2
		var crowd:Array=_signals[i]
		for j in crowd.size():
			var p:Person=crowd[j]
			var side:=signf(p.x) if turn==0 else -signf(p.x)
			var progress:=clampf((red_time-.85-(j%3)*.51)*p.v/23.6,0.,1.)
			var x:=side*lerpf(11.8,-11.8,progress)
			var h:=smoothstep(10.21,10.87,absf(x))*.15
			var yaw:float=route.yaw(p.s)+PI*.5*side
			var gait:=0.
			if progress>0. and progress<1.:
				gait=minf(1.,minf(progress,1.-progress)*22.)
				p.data.r=fposmod(progress*16.36,1.)
			elif progress>=1.:
				yaw+=PI*smoothstep(0.,1.,red_time-17.)
			_character(p,route.point(p.s,x,h),yaw,gait)

func _new_walker(s:float,side:float,d:float) -> Person:
	var p:=_person()
	p.s=s
	p.v=d*_rng.randf_range(1.06,1.62)
	p.x=side*(_rng.randf_range(12.1,12.68) if side*d>0 else _rng.randf_range(15.26,15.78))
	p.heading=PI if d<0 else 0.
	return p

func _sidewalks(s:float,dt:float,clock:float) -> void:
	for i in range(_walkers.size()-1,-1,-1):
		var p:=_walkers[i]
		var advance:=p.v*dt
		var height:=.15
		for j in _near_junctions:
			var dist:float=j[0]-p.s
			if absf(dist)>j[1]+2.5 or not route.branch(j[0],int(signf(p.x))):
				continue
			height=smoothstep(j[1]-.1,j[1]+.55,absf(dist))*.15
			if absf(dist)>j[1]+.7 and dist*p.v>0. and route.light(j[0],clock)!=0:
				advance=0.
			break
		p.s+=advance
		if absf(p.s-s)>_ped_radius+6.:
			_walkers.remove_at(i)
			continue
		p.data.r=fposmod(p.data.r+absf(advance)/(1.46*p.height),1.)
		var gait:=clampf(absf(p.v)*.65,.58,.98) if advance!=0 else 0.
		_character(p,route.point(p.s,p.x,height),route.yaw(p.s)+p.heading,gait)
	var count:=18 if route.mobile else 36
	while _walkers.size()<count:
		var side:=1. if _rng.randi()%2==0 else -1.
		var d:=1. if _rng.randi()%2==0 else -1.
		var edge:=-d if is_equal_approx(_last_s,s) else signf(s-_last_s)
		var loc:=s+(_ped_radius+_rng.randf_range(.3,5.7))*edge
		if is_inf(_last_s):
			loc=s+_rng.randf_range(-_ped_radius,_ped_radius)
		_walkers.append(_new_walker(loc,side,d))

func _new_car(s:float,lane:int,clock:float) -> Car:
	var c:=Car.new()
	c.type=_rng.randi_range(0,5)
	if c.type>3 and _rng.randf()<.56:
		c.type=_rng.randi_range(0,3)
	c.s=s
	c.x=LANES[lane]+_rng.randf_range(-.129,.129)
	c.half=LENGTH[c.type]*.5+.08
	c.cruise=_rng.randf_range(10.23,15.9)-absf(c.x)*.36
	c.v=c.cruise
	c.wait_for=-INF
	var color:String=PAINT[_rng.randi()%PAINT.size()]
	if c.type==4:
		color="f9bd15" if _rng.randf()<.71 else "f4e3bf"
	elif c.type==5:
		color="e7e6e2" if _rng.randf()<.69 else "9caab4"
	c.data=_dye(color)
	# No initial vehicles in the middle of occupied pedestrian crossings.
	for j in _near_junctions:
		if absf(j[0]-s)<j[1]+9. and route.light(j[0],clock)!=0:
			return null
	return c

func _spawn(s:float,clock:float) -> void:
	_lanes.clear()
	_walkers.clear()
	_last_s=INF
	for i in LANES.size():
		var d:=signf(LANES[i])
		var line:Array[Car]=[]
		var next:=_car_radius-_rng.randf_range(0.,22.)
		while next>-_car_radius:
			var c:=_new_car(s+d*next,i,clock)
			if c!=null and absf(next)>11.:
				line.append(c)
			next-=_rng.randf_range(24.,62.)
		_lanes.append(line)

func _lane(i:int,s:float,x:float,v:float,clock:float,dt:float) -> void:
	var d:=signf(LANES[i])
	var line:Array=_lanes[i]
	var leader:Car=null
	# Front to rear lane order lets every car use its leader's new position.
	for c:Car in line:
		var limit:=c.cruise
		var space:=INF
		if leader!=null:
			var gap:float=(leader.s-c.s)*d-leader.half-c.half
			space=minf(space,maxf(gap-1.32,0.))
			var follow:=maxf(0.,gap-2.1-leader.v*1.18)
			limit=minf(limit,sqrt(leader.v*leader.v+5.21*follow))
		var to_bus:float=(s-c.s)*d
		if absf(x-c.x)<2.35 and to_bus>0.:
			var buffer:=13.0 if d>0 else 6.
			var gap:=maxf(0.,to_bus-buffer-c.half-1.2)
			space=minf(space,gap)
			limit=minf(limit,sqrt(maxf(0.,v*d)*maxf(0.,v*d)+5.6*maxf(0.,gap-2.-v*d)))
		for j in _near_junctions:
			var gap:float=(j[0]-c.s)*d-j[1]-8.-c.half
			if gap<-.12 or gap>70.:
				continue
			var light:int=route.light(j[0],clock)
			if light==0 or (light==1 and gap<c.v*c.v/8.):
				continue
			space=minf(space,maxf(0.,gap-.41))
			limit=minf(limit,sqrt(maxf(0.,gap-.41)*5.35))
		if limit<.08:
			c.wait_for=clock+.38
		elif c.v<.07 and clock<c.wait_for:
			limit=0.
		var prior:=c.v
		c.v=move_toward(c.v,limit,dt*(1.85 if limit>c.v else 4.85))
		var distance:=minf(space,c.v*dt)
		if dt>0. and distance<c.v*dt:
			c.v=distance/dt
		c.s+=distance*d
		c.data.r=fposmod(c.data.r+distance/(TIRE[c.type]*TAU),1.)
		c.data.g=1. if prior>c.v+.002 or c.v<.28 else 0.
		if absf(c.s-s)<28.:
			_nearby.append(c)
		var heading:float=route.yaw(c.s)+(PI if d<0. else 0.)
		var pose:=Basis(Vector3.UP,heading)
		var at:Vector3=route.point(c.s,c.x,.006)
		_draw(c.type,pose,at,c.data)
		var shade:=pose*Basis.from_scale(Vector3(5.7,1.,c.half*4.29))
		_draw(DECAL,shade,at+Vector3.UP*.018-pose.z*c.half,Color.BLACK)
		leader=c
	while not line.is_empty() and (line[0].s-s)*d>_car_radius+10.:
		line.pop_front()
	while not line.is_empty() and (line.back().s-s)*d<-_car_radius-10.:
		line.pop_back()
	if line.is_empty() or (line.back().s-s)*d>36.-_car_radius:
		var new_car:=_new_car(s-d*_car_radius,i,clock)
		if new_car!=null:
			line.append(new_car)
	if line.is_empty() or (line[0].s-s)*d<_car_radius-51.:
		var ahead:=_new_car(s+d*_car_radius,i,clock)
		if ahead!=null:
			line.push_front(ahead)

func collides(pos:Vector3,radius:float) -> bool:
	var rel:Vector2=route.locate(pos)
	for c:Car in _nearby:
		var ax:=maxf(0.,absf(rel.x-c.s)-c.half)
		var az:=maxf(0.,absf(rel.y-c.x)-.902)
		if ax*ax+az*az<radius*radius:
			return true
	return false

func step(dt:float,s:float,x:float,v:float,night:float,clock:float) -> void:
	if dt==0. and is_equal_approx(s,_last_s) and absf(_last_night-night)<.003:
		return
	_used.fill(0)
	if absf(_last_night-night)>.003:
		_last_night=night
		for mat in _materials:
			mat.set_shader_parameter("night",night)
	_nearby.clear()
	if absf(_sector-s)>64.:
		_sector=s
		_near_junctions.clear()
		for j in route.crossings:
			if absf(j[0]-s)<_car_radius+184.:
				_near_junctions.append(j)
	if is_inf(_last_s) or absf(_last_s-s)>46.:
		_spawn(s,clock)
	for i in LANES.size():
		_lane(i,s,x,v,clock,dt)
	_sidewalks(s,dt,clock)
	_crosswalk(s,clock)
	_platform(s,dt,clock)
	_disperse(dt)
	_last_s=s
	for i in _meshes.size():
		_meshes[i].visible_instance_count=_used[i]
