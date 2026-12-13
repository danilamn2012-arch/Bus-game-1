extends Node3D
## Street geometry in route coordinates. x increases toward the south sidewalk,
## s toward Alexander Nevsky Square. All generated meshes are chunked in metres.
const DIR := "res://world/roads/"
const STEP := 102.0
const EDGE := 10.5
const LEVEL := 0.15
const BRONZE := Color("465356")
const IRON := Color("293336")
const GRANITE := Color("a99a92")
const SILVER := Color("a5adb0")
const LIGHT := Color("fff7de")
const PAINT := Color("d3cfc5")
const YELLOW := Color("edbc36")
const DARK := Color("182026")
const SIDES := [-1, 1]

# Append geometry directly to typed arrays. A chunk costs one draw per
# material, even with repeated lamps, signs and hundreds of rail balusters.
class Batch:
	var points := PackedVector3Array()
	var normals := PackedVector3Array()
	var colors := PackedColorArray()
	var uv := PackedVector2Array()
	var heading := PackedVector2Array()
	var indices := PackedInt32Array()

	func quad(a:Vector3,b:Vector3,c:Vector3,d:Vector3,color:Color,
			t0:=Vector2.ZERO,t1:=Vector2.RIGHT,t2:=Vector2.ONE,t3:=Vector2.DOWN,
			y0:=Vector2.RIGHT,y1:=Vector2.RIGHT) -> void:
		var i:=points.size()
		points.append(a)
		points.append(b)
		points.append(c)
		points.append(d)
		var n:=(d-a).cross(b-a).normalized()
		for _k in 4:
			normals.append(n)
			colors.append(color)
		uv.append(t0)
		uv.append(t1)
		uv.append(t2)
		uv.append(t3)
		heading.append(y0)
		heading.append(y0)
		heading.append(y1)
		heading.append(y1)
		indices.append(i)
		indices.append(i+1)
		indices.append(i+2)
		indices.append(i)
		indices.append(i+2)
		indices.append(i+3)

	# u points right on the face, v down, both span half its size.
	func panel(p:Vector3,u:Vector3,v:Vector3,tint:Color,icon:int=-1) -> void:
		if icon < 0:
			quad(p-u-v,p+u-v,p+u+v,p-u+v,tint)
		else:
			var t:=Vector2(icon%4,floori(icon/4.0))*.25+Vector2.ONE*.002
			var w:=.246
			quad(p-u-v,p+u-v,p+u+v,p-u+v,tint,t,t+Vector2(w,0),t+Vector2(w,w),t+Vector2(0,w))

	func box(p:Vector3,size:Vector3,tint:Color) -> void:
		var u:=Vector3.RIGHT*size.x*.5
		var v:=Vector3.DOWN*size.y*.5
		var w:=Vector3.BACK*size.z*.5
		panel(p+w,u,v,tint)
		panel(p-w,-u,v,tint)
		panel(p+u,-w,v,tint)
		panel(p-u,w,v,tint)
		panel(p-v,u,w,tint)
		panel(p+v,u,-w,tint)

	func tube(a:Vector3,b:Vector3,r:float,tint:Color,sides:int=7,r2:float=-1.0,cap:=false) -> void:
		var up:=(b-a).normalized()
		var u:=(Vector3.RIGHT if absf(up.x)<.8 else Vector3.FORWARD).cross(up).normalized()
		var v:=u.cross(up)
		var p:=u
		if r2 < 0.0:
			r2=r
		for i in sides:
			var ang:=(i+1)*TAU/sides
			var q:=cos(ang)*u+sin(ang)*v
			quad(a+p*r,a+q*r,b+q*r2,b+p*r2,tint)
			if cap:
				quad(b+p*r2,b+q*r2,b,b,tint)
				quad(a+q*r,a+p*r,a,a,tint)
			p=q

	func copy(src:Batch,t:Transform3D) -> void:
		var count:=points.size()
		points.append_array(t*src.points)
		normals.append_array(Transform3D(t.basis.orthonormalized(),Vector3.ZERO)*src.normals)
		uv.append_array(src.uv)
		heading.append_array(src.heading)
		colors.append_array(src.colors)
		for j in src.indices:
			indices.append(j+count)

	func surface(mesh:ArrayMesh,mat:Material) -> void:
		if points.is_empty():
			return
		var arrays:=[]
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX]=points
		arrays[Mesh.ARRAY_NORMAL]=normals
		arrays[Mesh.ARRAY_TEX_UV]=uv
		arrays[Mesh.ARRAY_TEX_UV2]=heading
		arrays[Mesh.ARRAY_COLOR]=colors
		arrays[Mesh.ARRAY_INDEX]=indices
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
		mesh.surface_set_material(mesh.get_surface_count()-1,mat)

var route
var materials:Dictionary={}
var work:Dictionary={}
var templates:Dictionary={}
var chunks:Dictionary={}
var signals:Dictionary={}
var signal_shader:=Shader.new()
var mobile:=false
var last_chunk:=-9999
var last_night:=-1.0
var last_wet:=-1.0

func _batch(tag:String) -> Batch:
	if not work.has(tag):
		work[tag]=Batch.new()
	return work[tag]

func _place(key:String,s:float,x:float,h:float,angle:=0.0,scale_factor:=1.0) -> void:
	var basis_at:=Basis(Vector3.UP,route.yaw(s)+angle).scaled(Vector3.ONE*scale_factor)
	var t:=Transform3D(basis_at,route.point(s,x,h))
	for tag in templates[key]:
		_batch(tag).copy(templates[key][tag],t)

func _standard(tag:String) -> StandardMaterial3D:
	var m:=StandardMaterial3D.new()
	m.vertex_color_use_as_albedo=true
	m.vertex_color_is_srgb=true
	m.roughness=.76
	m.cull_mode=BaseMaterial3D.CULL_DISABLED
	materials[tag]=m
	return m

func _make_materials() -> void:
	for tag in ["asphalt","paving"]:
		var m:=ShaderMaterial.new()
		m.shader=load(DIR+"surface.gdshader")
		m.set_shader_parameter("diffuse_tex",load(DIR+tag+".png"))
		m.set_shader_parameter("relief",load(DIR+tag+"_n.png"))
		m.set_shader_parameter("paving",tag=="paving")
		m.set_shader_parameter("full",not mobile)
		materials[tag]=m
	var canal:=ShaderMaterial.new()
	canal.shader=load(DIR+"canal.gdshader")
	canal.set_shader_parameter("waves",load(DIR+"asphalt_n.png"))
	materials.canal=canal
	_standard("stone")
	_standard("metal").metallic=.28
	_standard("paint").roughness=.63
	var glass:=_standard("glass")
	glass.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA
	glass.roughness=.11
	glass.metallic=.24
	var glow:=_standard("glow")
	glow.emission_enabled=true
	glow.emission=Color("ffdaa2")
	for tag in ["leaves","sign","decal"]:
		var m:=_standard(tag)
		m.albedo_texture=load(DIR+("elm.png" if tag=="leaves" else "signs.png"))
		m.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
		m.alpha_scissor_threshold=.43
		m.texture_filter=BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
		if tag=="sign":
			m.emission_enabled=true
			m.emission_texture=m.albedo_texture
			m.emission=Color.WHITE
	signal_shader.code="""
shader_type spatial;
render_mode unshaded, cull_disabled;
uniform int active=0;
void fragment() {
	vec3 lit = active==0 ? vec3(.02,1.0,.38) : (active==1 ? vec3(1.,.68,.055) : vec3(1.,.04,.012));
	int lamp = COLOR.g>.5 ? 0 : (COLOR.b>.5 ? 1 : 2);
	ALBEDO = vec3(.037,.045,.05) + (lamp==active ? lit*1.6 : COLOR.rgb*.039);
}
"""
	for crossing in route.crossings:
		var m:=ShaderMaterial.new()
		m.shader=signal_shader
		signals[crossing[0]]=m
		materials["lights"+str(crossing[0])]=m

func setup(r) -> void:
	route=r
	mobile=route.mobile
	_make_materials()
	_build_templates()

func stream(s:float,night:float,wet:float,clock:float) -> void:
	var current:=floori(s/STEP)
	var reach:=3 if mobile else 5
	if current!=last_chunk:
		last_chunk=current
		for i in chunks.keys():
			if absi(i-current)>reach+1:
				chunks[i].queue_free()
				chunks.erase(i)
			else:
				chunks[i].visible=absi(i-current)<=reach
		for i in range(current-reach,current+reach+1):
			if not chunks.has(i) and i*STEP < route.end_s+100.0 and (i+1)*STEP > route.start-100.0:
				chunks[i]=_section(i*STEP,(i+1)*STEP)
	if absf(night-last_night)>.001 or absf(wet-last_wet)>.001:
		last_night=night
		last_wet=wet
		for tag in ["asphalt","paving"]:
			materials[tag].set_shader_parameter("wet",wet)
			materials[tag].set_shader_parameter("night",night)
		materials.canal.set_shader_parameter("night",night)
		materials.glow.emission_energy_multiplier=night*2.7
		materials.sign.emission_energy_multiplier=.075+night*.44
		materials.paint.roughness=.78-.43*wet
	for at in signals:
		if absf(s-at) < (reach+1)*STEP:
			signals[at].set_shader_parameter("active",route.light(at,clock))

func _section(a:float,b:float) -> Node3D:
	work={}
	_ground(a,b)
	_street(a,b)
	for j in route.crossings:
		if j[0]>=a and j[0]<b:
			_crossing(j[0],j[1])
	for i in route.stops.size():
		var at:float=route.stops[i][0]
		if at>=a and at<b:
			_stop(at,i)
	for j in route.bridges:
		if j[0]>=a and j[0]<b:
			_bridge(j[0],j[1],j[2])
	var panel:=Node3D.new()
	panel.name="Street_%d" % int(a)
	add_child(panel)
	var flat:=ArrayMesh.new()
	var solid:=ArrayMesh.new()
	for tag in work:
		var target:=solid if tag in ["metal","stone","leaves","sign","glow"] else flat
		work[tag].surface(target,materials[tag])
	for mesh in [flat,solid]:
		if mesh.get_surface_count()==0:
			continue
		var obj:=MeshInstance3D.new()
		obj.mesh=mesh
		if mesh==flat:
			obj.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		panel.add_child(obj)
	work={}
	return panel

func _sheet(tag:String,a:float,b:float,x:float,z:float,h:float,col:Color) -> void:
	var ya:float=route.yaw(a)
	var yb:float=route.yaw(b)
	_batch(tag).quad(route.point(b,x,h),route.point(b,z,h),route.point(a,z,h),route.point(a,x,h),col,
		Vector2(x,b),Vector2(z,b),Vector2(z,a),Vector2(x,a),
		Vector2(cos(yb),sin(yb)),Vector2(cos(ya),sin(ya)))

func _ground(a:float,b:float) -> void:
	# Slices coincide with every change of material and curb geometry.
	var cuts:=[a,b]
	for group in [route.crossings,route.bridges]:
		for j in group:
			for side in SIDES:
				for distance in [0.0,8.0,27.0]:
					var s:float=j[0]+side*(j[1]+distance)
					if s>a and s<b:
						cuts.append(s)
	for k in range(1,34):
		cuts.append(a+k*3.0)
	cuts.sort()
	for i in range(1,cuts.size()):
		var low:float=cuts[i-1]
		var high:float=cuts[i]
		var s:float=(high+low)*.5
		if high-low<.0005:
			continue
		var buffer:=9999.0
		var nearest:=0.0
		for j in route.crossings:
			var d:float=absf(s-j[0])-j[1]
			if d<buffer:
				nearest=j[0]
				buffer=d
		var over_water:=false
		for j in route.bridges:
			if absf(s-j[0])<j[1]:
				over_water=true
		var paint:=Color(1 if buffer>8.0 else 0,1 if buffer<27 else 0,0)
		_sheet("asphalt",low,high,-EDGE,EDGE,0,paint)
		for side in SIDES:
			var end:float=16.68 if over_water else 142.0
			if buffer<0 and route.branch(nearest,side):
				_sheet("asphalt",low,high,minf(side*EDGE,side*end),maxf(side*EDGE,side*end),0,Color.BLACK)
			else:
				_sheet("paving",low,high,minf(side*(EDGE+.24),side*end),maxf(side*(EDGE+.24),side*end),LEVEL,Color.WHITE)
				_curb(route.point(low,side*EDGE,0),route.point(high,side*EDGE,0),route.point(high,side*(EDGE+.24),0)-route.point(high,side*EDGE,0),
					route.point(low,side*(EDGE+.24),0)-route.point(low,side*EDGE,0),i)

func _curb(a:Vector3,b:Vector3,ob:Vector3,oa:Vector3,idx:int) -> void:
	var curb:=_batch("stone")
	var top:=Vector3.UP*(LEVEL+.004)
	var bevel:=Vector3.UP*.021
	var c:=Color("b1aca6") if idx%3 else Color("b9b3a9")
	curb.quad(a,b,b+top-bevel,a+top-bevel,c.darkened(.21))
	curb.quad(a+top-bevel,b+top-bevel,b+top+ob*.11,a+top+oa*.11,c.lightened(.11))
	curb.quad(a+top+oa*.11,b+top+ob*.11,b+top+ob,a+top+oa,c)

func _paint(s:float,x:float,width:float,length:float,tint:=PAINT,icon:=-1,side:=1) -> void:
	var r:=Basis(Vector3.UP,route.yaw(s))
	_batch("paint" if icon<0 else "decal").panel(route.point(s,x,.013),r.x*(side*width*.5),r.z*(side*length*.5),tint,icon)

func _stroke(p:Vector3,q:Vector3,width:float,col:Color) -> void:
	var off:=(q-p).normalized().cross(Vector3.UP)*(.5*width)
	_batch("paint").quad(p-off,p+off,q+off,q-off,col)

# Templates use +X toward the shops, +Z toward the approaching driver.
func _build_templates() -> void:
	work={}
	_lamp()
	templates.lamp=work
	work={}
	_shelter()
	templates.shelter=work
	work={}
	_signal_frame()
	templates.signal=work
	work={}
	_tree()
	templates.tree=work
	work={}
	_furniture()
	templates.furniture=work
	work={}

func _lamp() -> void:
	var m:=_batch("metal")
	# Tapered cast iron standard with an octagonal pedestal, collars and finial.
	var last:=0.0
	for section in [[.17,.245,.245],[.27,.23,.197],[.98,.181,.13],[1.08,.16,.16],
			[1.20,.155,.091],[6.68,.092,.063],[6.78,.108,.103],[8.03,.076,.065],
			[8.16,.101,.092],[8.37,.072,.013]]:
		m.tube(Vector3.UP*last,Vector3.UP*section[0],section[1],BRONZE,8,section[2])
		last=section[0]
	for h in [.16,1.0,6.65,8.05]:
		var radius:=.25 if h<.2 else (.17 if h<2.0 else .108)
		m.tube(Vector3.UP*(h-.028),Vector3.UP*(h+.028),radius,IRON,9)
	m.tube(Vector3(0,7.83,0),Vector3(-2.87,7.83,0),.052,IRON,7,.035,true)
	m.tube(Vector3(0,8.13,0),Vector3(-2.65,7.85,0),.023,BRONZE,5)
	var p:=Vector3(0,6.96,0)
	for i in range(1,7):
		var f:=i/6.0
		var q:=Vector3(-2.18*f,6.96+(.82*sqrt(f)),0)
		m.tube(p,q,.028,BRONZE,5)
		p=q
	if not mobile:
		for i in range(3):
			var x:=.26+.455*i
			var r:=.26/(1.0+.49*i)
			p=Vector3(-x+r,7.80-r,0)
			for k in range(1,9):
				var t:=TAU*k/8
				var q:=Vector3(-x+cos(t)*r,7.80-r+sin(t)*r,0)
				m.tube(p,q,.019,BRONZE,4)
				p=q
	for n in [-2.54,.72]:
		var scale_lamp:=1.0 if n<0 else .79
		var h:=7.80 if n<0 else 5.6
		if n>0:
			m.tube(Vector3(0,h,0),Vector3(n+.22,h,0),.044,IRON,6)
			m.tube(Vector3(0,h-.6,0),Vector3(n,h,0),.027,BRONZE,5)
		var center:=Vector3(n,h,0)
		m.tube(center,center+Vector3.DOWN*.18,.043,BRONZE,6)
		m.tube(center+Vector3.DOWN*.17,center+Vector3.DOWN*.32,.085,IRON,8,.33*scale_lamp)
		m.tube(center+Vector3.DOWN*.32,center+Vector3.DOWN*.39,.34*scale_lamp,BRONZE,8)
		_batch("glow").tube(center+Vector3.DOWN*.39,center+Vector3.DOWN*.58,.283*scale_lamp,LIGHT,9,.16*scale_lamp,true)
		m.tube(center+Vector3.DOWN*.58,center+Vector3.DOWN*.65,.168*scale_lamp,IRON,7,.063,true)
	# Tension clamp and short insulator at the transverse support.
	m.tube(Vector3(-.25,6.46,0),Vector3(0,6.46,0),.043,SILVER,6)

func _shelter() -> void:
	var m:=_batch("metal")
	var g:=_batch("glass")
	var sign:=_batch("sign")
	var b:=Color("204451")
	var wood:=Color("a27250")
	var tint:=Color(.45,.64,.69,.32)
	for z in [-3.0,-1.47,0.0,1.47,3.0]:
		m.box(Vector3(.73,1.27,z),Vector3(.095,2.54,.088),b)
		m.box(Vector3(.73,.09,z),Vector3(.21,.18,.18),IRON)
	for z in [-2.23,-.735,.735,2.23]:
		g.panel(Vector3(.73,1.32,z),Vector3.BACK*.73,Vector3.DOWN*1.14,tint)
	for y in [.18,1.06,2.45]:
		m.box(Vector3(.73,y,0),Vector3(.075,.052,6.04),SILVER)
	for z in [-3.0,3.0]:
		m.box(Vector3(-.85,1.25,z),Vector3(.08,2.50,.085),b)
		m.box(Vector3(-.85,.06,z),Vector3(.19,.12,.19),IRON)
		m.box(Vector3(-.055,.23,z),Vector3(1.59,.05,.058),SILVER)
	g.panel(Vector3(-.03,1.335,-3),Vector3.RIGHT*.763,Vector3.DOWN*1.09,tint)
	# Roof, rear LED strip and front fascia.
	m.box(Vector3(-.15,2.53,0),Vector3(2.15,.18,6.36),b)
	m.box(Vector3(-.15,2.64,0),Vector3(2.19,.06,6.41),SILVER)
	_batch("glow").box(Vector3(-.26,2.421,0),Vector3(.115,.05,5.92),LIGHT)
	m.box(Vector3(-1.231,2.53,0),Vector3(.022,.048,6.28),Color("00bbb3"))
	for j in [-1,1]:
		m.box(Vector3(.31,.24,j*1.29),Vector3(.36,.48,.075),IRON)
	for j in 4:
		m.box(Vector3(.121+j*.127,.48,.0),Vector3(.113,.072,3.64),wood)
	for y in [.72,.88]:
		m.box(Vector3(.575,y,0),Vector3(.064,.135,3.64),wood)
	# Double-faced poster and printed schedule.
	m.box(Vector3(-.04,1.31,3),Vector3(1.51,2.1,.105),b)
	for side in SIDES:
		sign.panel(Vector3(-.04,1.31,3+side*.056),Vector3.RIGHT*.703*side,Vector3.DOWN*.987,Color.WHITE,8 if side>0 else 9)
	m.box(Vector3(.67,1.53,-2.27),Vector3(.087,1.28,1.08),SILVER)
	sign.panel(Vector3(.623,1.53,-2.27),Vector3.BACK*.493,Vector3.DOWN*.593,Color.WHITE,10)
	for side in SIDES:
		for h in [1.73,2.03]:
			m.box(Vector3(-.85,h,side*3),Vector3(.095,.038,.102),YELLOW)

func _signal_frame() -> void:
	var m:=_batch("metal")
	m.tube(Vector3.ZERO,Vector3(0,6.56,0),.102,SILVER,8,.07,true)
	m.tube(Vector3.ZERO,Vector3(0,.37,0),.17,IRON,8,.14,true)
	m.tube(Vector3(0,6.35,0),Vector3(-5.96,6.35,0),.083,SILVER,7,.067,true)
	m.tube(Vector3(0,5.53,0),Vector3(-1.63,6.35,0),.053,SILVER,7)
	for p in [Vector3(-.27,3.64,0),Vector3(-5.67,5.69,0)]:
		m.box(p,Vector3(.455,1.175,.235),DARK)
		m.box(p+Vector3.BACK*.112,Vector3(.477,1.195,.044),SILVER)
		m.box(p+Vector3.BACK*.138,Vector3(.435,1.153,.014),DARK)
		for j in range(-1,2):
			var q:Vector3=p+Vector3.UP*j*.363+Vector3.BACK*.15
			m.tube(q,q+Vector3.BACK*.066,.168,Color("080e11"),9,.165,true)
			# Short sun hood above each lens.
			for k in 5:
				var u:=q+Vector3(cos(PI*k/5.0),sin(PI*k/5.0),0)*.167
				var v:=q+Vector3(cos(PI*(k+1)/5.0),sin(PI*(k+1)/5.0),0)*.167
				m.quad(u,v,v+Vector3.BACK*.287,u+Vector3.BACK*.287,DARK)
	var plate:=_batch("sign")
	plate.panel(Vector3(-.14,2.5,.165),Vector3.RIGHT*.375,Vector3.DOWN*.375,Color.WHITE,1)
	plate.panel(Vector3(-.14,4.76,.165),Vector3.RIGHT*.368,Vector3.DOWN*.368,Color.WHITE,5)
	plate.panel(Vector3(-2.44,5.98,.102),Vector3.RIGHT*.415,Vector3.DOWN*.415,Color.WHITE,7)

func _tree() -> void:
	var m:=_batch("stone")
	var leaves:=_batch("leaves")
	var bark:=Color("594e43")
	var rng:=RandomNumberGenerator.new()
	rng.seed=341
	m.box(Vector3(0,.013,0),Vector3(1.14,.026,1.14),Color("564e45"))
	m.tube(Vector3.ZERO,Vector3(0,3.21,0),.17,bark,8,.108)
	m.tube(Vector3(0,3.21,0),Vector3(.101,5.36,0),.108,bark,7,.048)
	for i in (8 if mobile else 14):
		var theta:=i*2.39
		var u:=Vector3(cos(theta),0,sin(theta))
		var h:=2.2+i*.125
		var p:=u*rng.randf_range(.27,.61)+Vector3.UP*(h+.73)
		var q:=p+u*rng.randf_range(.47,1.02)+Vector3.UP*rng.randf_range(.63,1.91)
		m.tube(Vector3.UP*h,p,.069,bark,5,.045)
		m.tube(p,q,.044,bark,4,.012)
		var tint:=Color.WHITE.darkened(rng.randf_range(.0,.21))
		for j in (2 if mobile else 3):
			var angle:=theta+j*PI/3
			var width:=Vector3(cos(angle),0,sin(angle))*rng.randf_range(1.27,1.84)
			var height:=Vector3.DOWN*rng.randf_range(1.23,1.98)+u*rng.randf_range(.07,.55)
			if j==2:
				height=width.cross(Vector3.UP)+Vector3.DOWN*.54
			leaves.panel(q,width,height,tint)

func _furniture() -> void:
	var m:=_batch("metal")
	for y in [.036,.22,.79,.852]:
		m.tube(Vector3.UP*y,Vector3.UP*(y+.047),.238,IRON,9,.241,true)
	m.tube(Vector3.UP*.1,Vector3.UP*.81,.187,BRONZE,9,.227)
	m.tube(Vector3.UP*.895,Vector3.UP*.902,.183,DARK,9,.18,true)
	for j in 9:
		var v:=Vector3(cos(j*TAU/9.0),0,sin(j*TAU/9.0))
		m.tube(v*.19+Vector3.UP*.17,v*.228+Vector3.UP*.773,.015,IRON,4)

func _sign(s:float,x:float,icon:int,side:int,half:=.36,h:=2.68) -> void:
	var p:Vector3=route.point(s,x,LEVEL)
	var rot:=Basis(Vector3.UP,route.yaw(s))
	_batch("metal").tube(p,p+Vector3.UP*(h+half*.77),.044,SILVER,7)
	_batch("sign").panel(p+Vector3.UP*h+rot.z*side*.051,rot.x*half*side,Vector3.DOWN*half,Color.WHITE,icon)

func _stop(s:float,idx:int) -> void:
	_place("shelter",s,14.2,LEVEL)
	_place("furniture",s-4,14.26,LEVEL)
	_sign(s+6,11.38,0,1,.435,2.89)
	var r:=Basis(Vector3.UP,route.yaw(s))
	var sign:=_batch("sign")
	sign.panel(route.point(s+6,11.38,2.237)+r.z*.061,r.x*.302,Vector3.DOWN*.333,Color.WHITE,10)
	if idx in [0,1,4,8]:
		_sign(s-6.7,14.88,3,1,.565,3.34)
		sign.panel(route.point(s-6.7,14.88,LEVEL+3.34)-r.z*.061,-r.x*.565,Vector3.DOWN*.565,Color.WHITE,3)
	# Marking 1.17.1: stop zone sawtooth along the curb, at road level.
	for i in range(14):
		var z:=s-14+i*2
		var x:=8.42 if i%2 else 10.02
		_stroke(route.point(z,x,.017),route.point(z+2,18.44-x,.017),.142,YELLOW)
	_paint(s-14,9.12,2.13,.14,YELLOW)
	_paint(s+14,9.12,2.13,.14,YELLOW)

func _crossing(s:float,half:float) -> void:
	for side in SIDES:
		var wait:float=s-side*(half+8)
		var walk:float=s-side*(half+4)
		_paint(wait,5.25*side,10.36,.41)
		for k in range(-10,11):
			_paint(walk,float(k),.5,4.0)
		# The shorter approaches have little room between junctions.
		var approach:float=wait-side*12.5
		var arrows:=true
		for j in route.crossings:
			if j[0]!=s and absf(approach-j[0])<j[1]+13:
				arrows=false
		if arrows:
			for lane in [1.75,5.25]:
				_paint(approach,side*lane,1.20,4.65,PAINT,15,side)
			_paint(approach,side*8.75,1.29,3.5,PAINT,14,side)
		var pos:float=wait+side*1.36
		var angle:=0.0 if side>0 else PI
		_place("signal",pos,side*11.34,LEVEL,angle)
		var tr:=Transform3D(Basis(Vector3.UP,route.yaw(pos)+angle),route.point(pos,side*11.34,LEVEL))
		var lenses:=_batch("lights"+str(s))
		for p in [Vector3(-.27,3.64,0),Vector3(-5.67,5.69,0)]:
			for i in 3:
				var c:Color=[Color.GREEN,Color.BLUE,Color.RED][i]
				var q:Vector3=p+Vector3(0,(i-1)*.363,.22)
				lenses.tube(tr*q,tr*(q+Vector3.BACK*.016),.142,c,10,.14,true)
		if route.branch(s,side):
			for d in SIDES:
				var z:float=s+d*half
				var off:Vector3=route.point(z+d*.24,0)-route.point(z,0)
				_curb(route.point(z,side*EDGE),route.point(z,side*142),off,off,1)
			var count:=int(half-.5)
			for k in range(-count,count+1):
				_paint(s+k,side*13.39,3.58,.5)
			_paint(s,side*77,118,.145)
			_paint(s+side*half*.5,side*17,half-.1,.36)
			if not mobile:
				for n in [34.0,68.0,102.0]:
					_place("lamp",s+half+1,side*n,LEVEL,-PI*.5)

func _rail(a:Vector3,b:Vector3,ornate:bool) -> void:
	var m:=_batch("metal")
	var base:=_batch("stone")
	var distance:=a.distance_to(b)
	var step:=ceili(distance/2.68)
	var delta:=(b-a)/step
	var along:=delta.normalized()
	var across:=Vector3.UP.cross(along)
	var top:=Vector3.UP*1.14
	m.tube(a+top,b+top,.059,BRONZE,6)
	m.tube(a+top*.88,b+top*.88,.03,IRON,4)
	m.tube(a+top*.20,b+top*.20,.042,IRON,5)
	base.quad(a+across*.16+Vector3.UP*.135,b+across*.16+Vector3.UP*.135,
		b-across*.16+Vector3.UP*.135,a-across*.16+Vector3.UP*.135,GRANITE)
	for k in SIDES:
		base.quad(a+across*.16*k,b+across*.16*k,b+across*.16*k+Vector3.UP*.135,a+across*.16*k+Vector3.UP*.135,GRANITE.darkened(.08))
	for i in range(step+1):
		var p:=a+delta*i
		if i%4==0 or i==step:
			base.box(p+Vector3.UP*.589,Vector3(.34,1.18,.34),GRANITE)
			base.box(p+Vector3.UP*1.20,Vector3(.39,.085,.39),GRANITE)
		else:
			m.tube(p,p+Vector3.UP*1.19,.058,IRON,6,.053,true)
		if i==step:
			break
		var units:=6 if mobile else 10
		for j in range(1,units):
			var q:=p+delta*(float(j)/units)
			m.quad(q+top*.21-along*.016,q+top*.21+along*.016,q+top*.88+along*.016,q+top*.88-along*.016,IRON)
		if ornate:
			# Forged diamond panels and brass medallions on the bridge.
			for j in [0.25,0.75]:
				var q:Vector3=p+delta*j+top*.53
				var ring:=[q+along*.49,q+Vector3.UP*.37,q-along*.49,q-Vector3.UP*.37]
				for n in 4:
					m.tube(ring[n],ring[(n+1)%4],.027,BRONZE,4)
				m.tube(q-across*.032,q+across*.032,.121,Color("857052"),8,.118,true)

func _bridge(s:float,half:float,river:String) -> void:
	var stone:=_batch("stone")
	var depth:=-2.64
	_sheet("canal",s-half,s+half,-325,325,depth,Color.WHITE)
	stone.box(route.point(s,0,-.538),Vector3(33.32,1.052,half*2),GRANITE)
	for side in SIDES:
		var x:float=side*16.45
		var gap:=1.73 if river=="Фонтанка" else .18
		_rail(route.point(s-half+gap,x,LEVEL),route.point(s+half-gap,x,LEVEL),true)
		stone.box(route.point(s,x,-.21),Vector3(.66,.34,half*2),Color("8a817d"))
		stone.box(route.point(s,x,-.038),Vector3(.75,.114,half*2),GRANITE)
		# Granite parapet and dark tide line on both banks.
		var z:float=s+half*side
		stone.box(route.point(z+side*.21,0,-1.34),Vector3(285,2.966,.39),GRANITE)
		stone.box(route.point(z+side*.19,0,-2.36),Vector3(285,.68,.44),Color("655954"))
		for j in SIDES:
			var begin:float=j*(18.06 if river=="Фонтанка" else 16.7)
			_rail(route.point(z+side*.15,begin,LEVEL),route.point(z+side*.15,j*53.0,LEVEL),false)
			for k in range(3):
				_place("lamp",z+side*1.48,j*(31+k*28),LEVEL,-PI*.5*side)
			for row in range(1,5):
				var h:float=-.49*row
				stone.quad(route.point(z,j*16.8,h),route.point(z,j*110,h),route.point(z,j*110,h-.044),route.point(z,j*16.8,h-.044),Color("695f5b"))
	# Distant pedestrian bridge finishes the canal vista.
	for j in SIDES:
		stone.box(route.point(s,j*134,-.37),Vector3(5.4,.86,half*2.15),GRANITE)
		for y in [.24,.76]:
			stone.box(route.point(s,j*132,y),Vector3(.15,.128,half*2.1),BRONZE)

func _clear(s:float,radius:float,side:int,include_stops:=true) -> bool:
	for j in route.crossings:
		if absf(s-j[0])<j[1]+radius and route.branch(j[0],side):
			return false
		if absf(s-j[0])<j[1]+7.5 and absf(s-j[0])>j[1]+4.8:
			return false
	for j in route.bridges:
		if absf(s-j[0])<j[1]+radius:
			return false
	if include_stops and side>0:
		for j in route.stops:
			if absf(s-j[0])<radius+7.0:
				return false
	return not (side>0 and s>=-28 and s<=-10)

func _street(a:float,b:float) -> void:
	var metal:=_batch("metal")
	# Contact wires follow the road curve. Separate support strands hang from
	# tensioned cross-spans anchored on the standards.
	for k in 3:
		var s:=a+k*34.0
		var supported:=true
		for side in SIDES:
			if _clear(s,1.1,side,false):
				_place("lamp",s,side*11.37,LEVEL,0.0 if side>0 else PI)
			else:
				supported=false
		if supported:
			metal.tube(route.point(s,-11.33,6.61),route.point(s,11.33,6.61),.012,IRON,4)
			for side in SIDES:
				for x in [4.96,5.55]:
					metal.tube(route.point(s,side*x,6.59),route.point(s,side*x,6.08),.018,IRON,4)
					metal.tube(route.point(s,side*x,6.48),route.point(s,side*x,6.35),.067,IRON,5)
		for side in SIDES:
			for x in [4.96,5.55]:
				var p:Vector3=route.point(s,side*x,6.11)
				for k2 in range(1,5):
					var t:=k2*.25
					var q:Vector3=route.point(s+34*t,side*x,6.11-.13*sin(PI*t))
					metal.tube(p,q,.013,Color("3e3a34"),4)
					p=q
			if _clear(s+5.0,1.0,side,false):
				_paint(s+5,side*9.97,.59,.78,Color.WHITE,13,side)
	# Lane stencils, sewer covers, and sparse furniture do not obscure
	# protected viewpoints or the historic cornice line in the centre.
	for side in SIDES:
		var m:=a+(19 if side>0 else 76)
		if _clear(m,22,side):
			_paint(m,8.75*side,1.29,3.54,PAINT,14,side)
		if _clear(m+12,1,side,false):
			_paint(m+12,5.48*side,.777,.777,Color.WHITE,12,side)
		var d:=a+(52 if side>0 else 28)
		if _clear(d,8,side):
			var code:int=[2,2,7,6,2][posmod(floori(a/STEP)+side,5)]
			_sign(d,side*11.34,code,side)
			if not mobile:
				_place("furniture",d-1.42,side*11.42,LEVEL)
		for k in [12,47,83]:
			var s:float=a+k
			if !_clear(s,7,side):
				continue
			var garden:bool=side==1 and ((s>540 and s<644) or (s>718 and s<905))
			var boulevard:bool=s>2100 or s< -674 or (s>1100 and s<1350)
			if garden or boulevard:
				_place("tree",s,side*(15.9 if garden else 12.22),LEVEL,sin(s)*PI,.95+.16*cos(s*.122))
