extends Node3D
## Nevsky frontage builder. Address footprints and levels come from route.houses().
## Facade details and shop identities are an artistic interpretation, not survey data.

const WALLS := preload("res://world/facades/walls.gdshader")
const FRONTAGE := preload("res://world/facades/nevsky.png")
const LAYERS := preload("res://world/facades/lights.png")
const PLASTER := ["f1cf8e", "dfb395", "b3c9b8", "d2c4ae", "edcd98", "e8c1ad",
	"b2c4cb", "cd937f", "c6bf99", "cdb795", "e3dbca", "ccb2a0", "cfbe93", "c9c6bd"]
const METAL := ["586163", "495853", "5a696d", "71584b", "5c6563", "6d7675"]
const AWNING := ["78382f", "25493e", "344252", "834632", "614a40"]
const WHITE := Color("efe7d5")
const IRON := Color("303537")
const STONE := Color("93877e")
# Window styles decrease in scale/composition at the attic.
const WINDOWS := [
	[0, 1, 2, 2], [4, 6, 3, 6], [3, 0, 2, 7], [5, 5, 8, 2], [9, 4, 6, 2],
	[8, 1, 5, 7], [7, 5, 7, 7], [1, 11, 0, 2], [10, 10, 4, 2], [2, 5, 2, 2],
]
# Colour, ornament family, architectural treatment. Supplement the OSM data by address.
const ADDRESS := {
	"1/4": ["96887b", 4, "bank"], "3": ["ddc393", 2, ""], "5": ["beb295", 1, ""],
	"7-9": ["d8b48e", 4, ""], "11/2": ["d9baa8", 5, ""], "13/9": ["d5c6b6", 7, ""],
	"14": ["a7c7b9", 0, "colonnade"], "17": ["e3c88a", 3, ""], "19": ["bfcebd", 6, ""],
	"18": ["e6d3aa", 0, "colonnade"], "20": ["edc688", 0, "colonnade"],
	"21": ["bbb4a7", 9, "mertens"], "22": ["edceb0", 3, ""], "22-24": ["edceb0", 3, ""],
	"16/26": ["cac1ae", 1, "bank"], "18-20": ["e5c692", 0, "colonnade"],
	"29-31": ["edce97", 5, "arcade"], "30": ["f2cea1", 0, "engelhardt"],
	"32-34": ["ead4a6", 7, "colonnade"], "1/7": ["cfbfac", 4, "bank"],
	"38/4": ["ded8ca", 5, "colonnade"], "40-42": ["dfb587", 3, "classic"],
	"44": ["ada594", 4, "bank"], "46": ["d4af94", 7, ""], "48": ["d8bd94", 5, "passage"],
	"13-15/50": ["d1c9b9", 2, ""], "14/52": ["ead5a9", 7, ""], "3/54": ["dbaf88", 4, ""],
	"58": ["c5cec7", 3, ""], "60": ["dec29c", 1, ""], "62": ["d8b883", 2, ""],
	"11/64": ["c2b9a2", 4, "bank"], "29/66": ["d9b8a1", 0, ""],
	"41": ["bd6b6b", 5, "palace"], "68А": ["d5cdc0", 2, "colonnade"],
	"70": ["ecd7ab", 0, ""], "72": ["c4cab9", 1, ""], "74-76": ["d5c2ad", 4, ""],
	"114-116": ["b4b1a3", 9, "bank"], "87/2": ["e4b7a3", 5, "colonnade"],
}

class Plot:
	var s: float
	var loc: Transform3D
	var width: float
	var addr: String
	var level: int
	var depth := 19.0
	var left := false
	var right := false
	var side_street := false
	var rng_seed: int
	var mesh: MeshInstance3D
	var fine: MeshInstance3D
	var shrine := -1

# One indexed mesh and material per building, plus a short-range ornament mesh.
# Quads are specified bottom left, bottom right, top right, top left, facing +Z.
class Batch:
	var points := PackedVector3Array()
	var colors := PackedColorArray()
	var uvs := PackedVector2Array()
	var normals := PackedVector3Array()
	var triangles := PackedInt32Array()
	var frame := Transform3D.IDENTITY

	func quad(a: Vector3, b: Vector3, c: Vector3, d: Vector3, col: Color, tile := -1) -> void:
		var j := points.size()
		points.append(frame * a)
		points.append(frame * b)
		points.append(frame * c)
		points.append(frame * d)
		var n := frame.basis * (b-a).cross(d-a).normalized()
		for i in 4:
			colors.append(col)
			normals.append(n)
		var x := float(tile)
		var y := 0.0
		var r := x
		var t := 0.0
		if tile >= 0:
			x = ((tile % 5) * 408.0 + 4.5) / 2048.0
			r = x + 399.0 / 2048.0
			t = (floori(tile / 5.0) * 408.0 + 4.5) / 2048.0 if tile < 20 else (1636.5 + floori((tile - 20) / 5.0) * 68.0) / 2048.0
			y = t + (399.0 if tile < 20 else 59.0) / 2048.0
		if tile == -2:
			uvs.append(Vector2(-2,0))
			uvs.append(Vector2(-2,a.distance_to(b) * 1.65))
			uvs.append(Vector2(-2,a.distance_to(b) * 1.65))
			uvs.append(Vector2(-2,0))
		else:
			uvs.append(Vector2(x,y))
			uvs.append(Vector2(r,y))
			uvs.append(Vector2(r,t))
			uvs.append(Vector2(x,t))
		triangles.append(j)
		triangles.append(j+2)
		triangles.append(j+1)
		triangles.append(j)
		triangles.append(j+3)
		triangles.append(j+2)

	func panel(x:float, y:float, z:float, w:float, h:float, col:Color, tile:=-1) -> void:
		var l := x - w*0.5
		var r := x + w*0.5
		quad(Vector3(l,y,z),Vector3(r,y,z),Vector3(r,y+h,z),Vector3(l,y+h,z),col,tile)

	# X midpoint, Y bottom, Z back. The rear face is hidden in most cornices.
	func box(x:float, y:float, z:float, w:float, h:float, depth:float, col:Color, rear:=false) -> void:
		var l := x - w*0.5
		var r := x + w*0.5
		var f := z + depth
		var t := y + h
		panel(x,y,f,w,h,col)
		quad(Vector3(l,y,z),Vector3(l,y,f),Vector3(l,t,f),Vector3(l,t,z),col.darkened(0.055))
		quad(Vector3(r,y,f),Vector3(r,y,z),Vector3(r,t,z),Vector3(r,t,f),col.darkened(0.055))
		quad(Vector3(l,t,f),Vector3(r,t,f),Vector3(r,t,z),Vector3(l,t,z),col.lightened(0.06))
		quad(Vector3(l,y,z),Vector3(r,y,z),Vector3(r,y,f),Vector3(l,y,f),col.darkened(0.23))
		if rear:
			panel(x,y,z,-w,h,col.darkened(0.08))

	func attach(parent:Node3D, mat:ShaderMaterial, label:String) -> MeshInstance3D:
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = points
		arrays[Mesh.ARRAY_NORMAL] = normals
		arrays[Mesh.ARRAY_TEX_UV] = uvs
		arrays[Mesh.ARRAY_COLOR] = colors
		arrays[Mesh.ARRAY_INDEX] = triangles
		var result := MeshInstance3D.new()
		result.name = label
		result.mesh = ArrayMesh.new()
		result.mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		result.material_override = mat
		parent.add_child(result)
		return result

var _route
var _material := ShaderMaterial.new()
var _plots: Array[Plot] = []
var _last_s := -INF
var _mobile := false

func setup(route) -> void:
	_route = route
	_mobile = route.mobile
	_material.shader = WALLS
	_material.set_shader_parameter("frontage", FRONTAGE)
	_material.set_shader_parameter("layers", LAYERS)
	for side in [-1,1]:
		var data: Array = route.houses(side)
		for block in route.blocks(side):
			_frontage(block[0],block[1],side,data)
		for crossing in route.crossings:
			if route.branch(crossing[0],side):
				_branches(crossing[0],crossing[1]+3.2,side)
		for river in route.bridges:
			_branches(river[0],river[1]+10.0,side)
	# Malaya Konyushennaya is a pedestrian street.
	_branches(-101.0,16.0,-1)
	# Courtyards at the Lutheran church, the Catholic basilica and the Armenian church.
	var courts := [[-185.0,-159.0,97.0,31.0],[116.0,156.0,84.0,42.0],[315.0,326.0,72.0,29.0]]
	for i in courts.size():
		var court: Array = courts[i]
		var s: float = (court[0]+court[1])*0.5
		var p := _plot(s,route.point(s,-court[2]),Vector3.FORWARD,court[3],0,"")
		p.shrine = i
		for hand in [-1,1]:
			var d:float = court[2] - 41.0
			var x:float = (court[0] if hand == -1 else court[1]) + hand*0.12
			var wing := _plot(s,route.point(x,-41.0-d*0.5),Vector3.RIGHT*hand,d,4,"")
			wing.side_street = true

func _plot(s:float, pos:Vector3, axis:Vector3, width:float, levels:int, addr:String) -> Plot:
	var p := Plot.new()
	p.loc = Transform3D(Basis(axis,Vector3.UP,axis.cross(Vector3.UP)),pos)
	p.width = width
	p.s = s
	p.level = levels
	p.addr = addr
	p.rng_seed = hash(Vector2i(roundi(pos.x*4.0),roundi(pos.z*4.0)))
	_plots.append(p)
	return p

func _frontage(start:float, finish:float, side:int, data:Array) -> void:
	# Leave the three recessed church forecourts and the pedestrian connection open.
	if side == -1:
		for gap in [[-185.0,-159.0],[-117.0,-85.0],[116.0,156.0],[315.0,326.0]]:
			if start < gap[0] and finish > gap[1]:
				_frontage(start,gap[0],side,data)
				_frontage(gap[1],finish,side,data)
				return
	var cursor := start
	var parts := []
	for h in data:
		var a := maxf(cursor,h[0])
		var b := minf(h[1],finish)
		if b-a < 6.0:
			continue
		if a-cursor > 9.0:
			_fill(parts,cursor,a)
		else:
			a = cursor
		parts.append([a,b,h[2],h[3],h[4]])
		cursor = b
	if finish-cursor > 8.0 or parts.is_empty():
		_fill(parts,cursor,finish)
	else:
		parts.back()[1] = finish
	for j in parts.size():
		var h: Array = parts[j]
		var s: float = (h[0]+h[1])*0.5
		var x: float = side*(h[4] if h[4] > 0 else _route.width(s)+7.8)
		var a: Vector3 = _route.point(h[0] if side < 0 else h[1],x)
		var b: Vector3 = _route.point(h[1] if side < 0 else h[0],x)
		var p := _plot(s,(a+b)*0.5,a.direction_to(b),a.distance_to(b),h[2],h[3])
		p.left = j == (0 if side < 0 else parts.size()-1)
		p.right = j == (parts.size()-1 if side < 0 else 0)

func _fill(parts:Array, start:float, finish:float) -> void:
	var count := maxi(1,roundi((finish-start)/36.0))
	for j in count:
		parts.append([lerpf(start,finish,float(j)/count),lerpf(start,finish,float(j+1)/count),0,"",0.0])

func _branches(s:float, offset:float, side:int) -> void:
	var b := Basis(Vector3.UP,_route.yaw(s))
	for hand in [-1,1]:
		var axis:Vector3 = b * Vector3.RIGHT * hand
		for j in 2:
			var at:Vector3 = _route.point(s) + b*Vector3(side*(59.0+42.0*j),0.0,-hand*offset)
			var p := _plot(s,at,axis,42.0,0,"")
			p.side_street = true
			p.depth = 15.0
			p.left = j == 1 and hand != side
			p.right = j == 1 and hand == side

func stream(s:float, night:float) -> void:
	_material.set_shader_parameter("night",night)
	if absf(s-_last_s) < 6.0:
		return
	_last_s = s
	var far := 275.0 if _mobile else 437.0
	var near := 59.0 if _mobile else 111.0
	for p in _plots:
		var dist := maxf(0.0, absf(p.s-s)-p.width*0.5)
		var limit := far * (0.66 if p.side_street else 1.0)
		if dist < limit:
			if not p.mesh:
				_build(p)
			if p.fine:
				p.fine.visible = dist < near
		elif dist > limit + 45.0 and p.mesh:
			p.mesh.queue_free()
			p.mesh = null
			p.fine = null

var _rng := RandomNumberGenerator.new()
var _main: Batch
var _detail: Batch
var _paint: Color
var _trim: Color
var _roof: Color
var _family: int
var _kind: String
var _ground: float
var _floor: float
var _levels: int
var _height: float

func _choice(list: Array):
	return list[_rng.randi_range(0,list.size()-1)]

func _build(p:Plot) -> void:
	_rng.seed = p.rng_seed
	_main = Batch.new()
	_detail = Batch.new()
	_paint = Color(_choice(PLASTER))
	_family = _rng.randi_range(0,WINDOWS.size()-1)
	_kind = ""
	if ADDRESS.has(p.addr):
		var style: Array = ADDRESS[p.addr]
		_paint = Color(style[0])
		_family = style[1]
		_kind = style[2]
	_trim = WHITE.lerp(_paint,0.12)
	_roof = Color(_choice(METAL))
	_ground = _rng.randf_range(4.64,5.25)
	_levels = p.level if p.level > 0 else _rng.randi_range(4,5)
	_floor = clampf(4.2 + (4-_levels)*0.39 + _rng.randf_range(-0.25,0.24),3.12,5.2)
	if _kind == "palace":
		_floor = 6.25
		_ground = 6.0
		_roof = Color("596867")
	if _kind == "engelhardt":
		_ground = 5.35
		_floor = 3.78
	_height = _ground + (_levels-1)*_floor
	if p.shrine >= 0:
		_church(p)
	else:
		_house(p)
	p.mesh = _main.attach(self,_material,"Nevsky " + p.addr)
	p.mesh.transform = p.loc
	if not _detail.points.is_empty():
		p.fine = _detail.attach(p.mesh,_material,"Ornaments")
		p.fine.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if _mobile else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	_main = null
	_detail = null

func _house(p:Plot) -> void:
	var w := p.width
	var d := p.depth
	var h := _height
	var l := w*0.5
	_wall(w,not p.side_street)
	_main.panel(0,0,-d,-w,h,_paint.darkened(0.12))
	var pitch := _rng.randf_range(2.44,4.35)
	for hand in [-1,1]:
		var edge := Transform3D(Basis(Vector3.UP,hand*PI*0.5),Vector3(hand*l,0,-d*0.5))
		_main.frame = edge
		if (p.left and hand < 0) or (p.right and hand > 0):
			_wall(d,false)
		else:
			_main.panel(0,0,-0.005,d,h,_paint.darkened(0.1))
		_main.quad(Vector3(-d*0.5,h,0),Vector3(d*0.5,h,0),Vector3(0,h+pitch,0),Vector3(0,h+pitch,0),_paint.darkened(0.16))
	_main.frame = Transform3D.IDENTITY
	var crest := h + pitch
	_main.quad(Vector3(-l,h,0.26),Vector3(l,h,0.26),Vector3(l,crest,-d*0.5),Vector3(-l,crest,-d*0.5),_roof,-2)
	_main.quad(Vector3(l,h,-d),Vector3(-l,h,-d),Vector3(-l,crest,-d*0.5),Vector3(l,crest,-d*0.5),_roof,-2)
	for j in maxi(1,int(w/10.0)):
		var x := -l + _rng.randf_range(1.0,6.0) + j*10.0
		var z := _rng.randf_range(-9.0,-5.0)
		var rise := pitch * (-z*2/d) + _rng.randf_range(1.0,2.4)
		_main.box(x,h,z,0.91,rise,0.67,_paint.darkened(0.25),true)
		_main.box(x,h+rise,z-0.09,1.08,0.22,0.85,_roof,true)
	if p.side_street:
		return
	if _kind in ["colonnade","palace","classic"] or (_family % 3 == 0 and w > 17):
		_pediment(0,h+0.08,0.59,minf(w*0.71,17.0),minf(w*0.14,3.8))
	if _family in [1,4,8] or _kind in ["palace","passage"]:
		var count := maxi(1,roundi(w/7.6))
		for j in count:
			var x := -l + (j+0.5)*w/count
			_main.box(x,h,-5.0,2.75,1.99,3.89,_roof)
			_main.panel(x,h,-1.07,2.58,2.02,_trim,2)
			_pediment(x,h+1.93,-1.0,3.14,0.84)

func _pediment(x:float,y:float,z:float,w:float,h:float) -> void:
	var l := x-w*0.5
	var r := x+w*0.5
	var apex := Vector3(x,y+h,z)
	_main.quad(Vector3(l,y,z),Vector3(r,y,z),apex,apex,_paint)
	_main.box(x,y-0.12,z-0.94,w+0.27,0.27,1.07,_trim,true)
	var a := Vector3(l-0.12,y+0.06,z+0.1)
	var b := Vector3(x,y+h+0.1,z+0.1)
	var c := Vector3(r+0.12,y+0.06,z+0.1)
	for pair in [[a,b],[b,c]]:
		var v: Vector3 = pair[0]
		var u: Vector3 = pair[1]
		_main.quad(v,u,u+Vector3.UP*0.21,v+Vector3.UP*0.21,_trim)
		_main.quad(v+Vector3.UP*0.21,u+Vector3.UP*0.21,u+Vector3(0,0.21,-1.7),v+Vector3(0,0.21,-1.7),_roof)
		_main.quad(v+Vector3.FORWARD*1.7,u+Vector3.FORWARD*1.7,u,v,_trim.darkened(0.25))
	if w > 5.5:
		_roundel(x,y+h*0.42,z+0.05,minf(0.76,h*0.29),_trim,IRON)

func _wall(w:float, rich:bool) -> void:
	var l := w*0.5
	var bays := maxi(2,roundi(w/_rng.randf_range(3.21,3.98)))
	if _kind in ["engelhardt","palace","passage","arcade"]:
		bays = maxi(3,roundi(w/4.2))
	var dx := w/bays
	var ground_col := _paint.lerp(WHITE,0.27)
	if _kind == "bank":
		ground_col = _paint.darkened(0.13)
	var mod_id := _rng.randi_range(0,6)
	var oriels := rich and bays >= 7 and (_kind == "palace" or (_kind == "" and mod_id in [2,3,5]))
	var columns := rich and (_kind in ["palace","colonnade","engelhardt","bank","passage"] or _family in [0,5])
	var bal := rich and _kind not in ["arcade","mertens"] and (_kind == "palace" or mod_id != 4)
	var center := (bays-1) * 0.5
	var projected := 0.78 if _kind != "palace" else 0.58
	if _kind == "mertens" and rich:
		_mertens(w)
	else:
		_street_level(w,ground_col,rich)
		for j in bays:
			var x := -l + (j+0.5)*dx
			var from_edge := mini(j,bays-1-j)
			var bay := oriels and (from_edge == 1 or (_kind == "palace" and absf(j-center)<1.4))
			var z := projected if bay else 0.0
			if bay:
				_main.box(x,_ground-0.18,-0.01,dx,_height-_ground+0.31,z,_paint.darkened(0.055))
				_main.box(x,_ground-0.31,-0.03,dx+0.1,0.26,z+0.17,_trim)
				_main.box(x,_height-0.12,-0.02,dx+0.17,0.35,z+0.17,_trim)
			for k in range(1,_levels):
				var tile: int = WINDOWS[_family][mini(k-1,3)]
				if _kind == "engelhardt": tile = [0,9,0,5,2,2][mini(k,5)]
				if _kind == "palace": tile = 8 if k == 1 else 0
				var y := _ground + (k-1)*_floor
				var warm := _rng.randf_range(0.44,1.0) if _rng.randf() < 0.38 else _rng.randf_range(0.015,0.11)
				var tint := _paint
				if bay:
					tint = tint.lightened(0.115)
				tint.a = warm
				_main.panel(x,y,z,dx,_floor,tint,tile)
				if not rich:
					continue
				var balcony := bal and ((k == 1 and (absf(j-center) < 0.9 or (bays >= 8 and from_edge == 1))) or (bay and k == 2) or (k == 2 and mod_id == 3 and from_edge == 0))
				if balcony:
					_balcony(x,y+_floor*0.092,z,dx*0.91)
				else:
					_detail.box(x,y+_floor*0.135,z-0.015,dx*0.65,0.087,0.19,_trim)
				if tile in [0,3,5,7,11]:
					_detail.box(x,y+_floor*(0.78 if tile in [0,5,11] else 0.728),z-0.012,dx*0.65,0.10,0.195,_trim)
				if bay or _kind == "palace":
					for signum in [-1,1]:
						_detail.box(x+signum*dx*0.417,y,z-0.025,0.19,_floor,0.135,_trim)
		if _levels > 1:
			_main.box(0,_ground-0.14,-0.015,w,0.23,0.245,_trim)
			if _levels > 3 and (_kind != "" or mod_id % 2 == 0):
				_main.box(0,_height-_floor,-0.025,w,0.16,0.192,_trim)
			if columns:
				for j in range(1,bays):
					var x := -l+j*dx
					if _kind == "palace" or j%3 != 0:
						var col_height := _height-_ground-0.33
						if _kind == "engelhardt": col_height -= _floor
						_pilaster(x,_ground+0.07,col_height,minf(dx*0.165,0.61),_kind in ["palace","colonnade","engelhardt"])
	_main.box(0,_height-0.26,-0.03,w+0.05,0.34,0.48,_trim)
	if rich:
		_detail.box(0,_height-0.56,-0.018,w,0.105,0.24,_trim)
		_detail.box(0,_height-0.085,-0.07,w+0.25,0.145,0.72,_trim)
		if columns:
			var count := roundi(w/0.61)
			for j in count:
				var x := -l+(j+0.5)*w/count
				_detail.box(x,_height-0.49,-0.012,0.22,0.27,0.34,_trim)
		for hand in [-1,1]:
			var px:float = hand*(l-0.29)
			_detail.box(px,_ground,-0.035,0.49,maxf(0.1,_height-_ground-0.4),0.17,_trim)
			if mod_id % 2 == 0:
				_detail.box(px-hand*0.26,0.32,0.14,0.116,_height-0.55,0.151,_roof)
				for k in _levels:
					_detail.box(px-hand*0.26,1.7+k*_floor,0.09,0.17,0.105,0.25,IRON)

func _pilaster(x:float, y:float, h:float, width:float, fluted:bool) -> void:
	_main.box(x,y,-0.024,width,h,0.265,_trim)
	_main.box(x,y+h-0.34,-0.025,width*1.35,0.29,0.395,_trim)
	_detail.box(x,y,-0.025,width*1.34,0.26,0.35,_trim)
	_detail.box(x,y+h-0.435,-0.025,width*1.17,0.109,0.295,_trim)
	if fluted:
		for i in [-1,0,1]:
			_detail.box(x+width*i*0.282,y+0.34,0.236,width*0.139,h-0.91,0.031,_trim.darkened(0.086))
		for signum in [-1,1]:
			_roundel(x+signum*width*0.51,y+h-0.195,0.389,0.14,_trim,_trim.darkened(0.18),_detail)

func _balcony(x:float,y:float,z:float,w:float) -> void:
	_main.box(x,y-0.19,z-0.035,w,0.218,1.33,_trim)
	_main.box(x,y+0.94,z+1.15,w,0.086,0.107,IRON,true)
	for hand in [-1,1]:
		var px:float = x+hand*(w*0.5-0.055)
		_main.box(px,y+0.94,z,0.106,0.086,1.18,IRON)
		_main.box(px,y+0.022,z+1.14,0.11,0.963,0.115,IRON,true)
		var xx:float = x + w*hand*0.303
		_main.box(xx,y-0.395,z-0.018,0.295,0.216,1.013,_trim)
		_detail.box(xx,y-0.59,z-0.018,0.244,0.23,0.692,_trim)
		_detail.box(xx,y-0.698,z-0.018,0.218,0.17,0.411,_trim)
		for i in range(1,6):
			_detail.box(px,y+0.02,z+i*0.191,0.026,0.925,0.035,IRON,true)
	_main.panel(x,y+0.118,z+1.229,w,0.055,IRON)
	_detail.panel(x,y+0.79,z+1.229,w,0.046,IRON)
	var n := maxi(5,roundi(w/0.237))
	for j in range(1,n):
		var xx := x-w*0.5+j*w/n
		_detail.panel(xx,y+0.027,z+1.223,0.036,0.932,IRON)
		_detail.panel(xx,y+0.381,z+1.225,0.093,0.15,IRON)

func _street_level(w:float, paint:Color, rich:bool) -> void:
	var bays := maxi(1,roundi(w/_rng.randf_range(3.68,4.31)))
	var dx := w / bays
	var stride := _rng.randi_range(2,4)
	var shop := _rng.randi_range(0,4)
	var cloth := Color(_choice(AWNING))
	var passage := _rng.randi_range(1,bays-2) if bays > 4 and _rng.randf() < 0.57 else -1
	var grand := _kind in ["palace","arcade"]
	if grand: passage = -1
	var width := minf(6.11,dx*1.47)
	var last_sign := -1
	for j in bays:
		var x := -w*0.5 + (j+0.5)*dx
		var entrance := (j%stride == 0 and j != passage) or (j == bays-1 and j > 1 and bays%stride == 0)
		if entrance:
			shop = (shop + _rng.randi_range(1,4))%5
		var tile: int = [12,13,14,17,18][shop]
		if entrance:
			tile = 15 if _family % 2 == 0 else 16
		if j == passage:
			tile = 19
		if _kind in ["palace","arcade"]:
			tile = 19 if j%4 == 2 else 4
		var tint := paint
		tint.a = _rng.randf_range(0.49,0.92) if tile != 19 else 0.05
		_main.panel(x,0,0,dx,_ground,tint,tile)
		if not rich:
			continue
		if j != 0:
			_detail.box(x-dx*0.5,0.11,-0.025,0.283,_ground-0.15,0.17,paint)
			_detail.box(x-dx*0.5,0.11,-0.025,0.37,0.63,0.264,STONE)
		if entrance and not grand:
			var label: int = _choice([[0,10,17,23],[1,5,6,13,16,24,26],[2,4,8,12,14,19,22,27],[3,7,18,21,28],[9,11,15,20,25]][shop])
			if label == last_sign: label = (label+5)%29
			last_sign = label
			var sign_x := clampf(x+dx*0.25,-w*0.5+width*0.5+0.13,w*0.5-width*0.5-0.13)
			if _kind in ["passage","engelhardt"]: label = 5 if j%2 == 0 else 17
			var sign_w := minf(w-0.42,width*_rng.randf_range(0.75,1.0))
			var sign_h := minf(0.696,sign_w*0.139)
			var bottom := _ground*0.904-sign_h*0.5
			_main.box(sign_x,bottom-0.028,-0.021,sign_w+0.075,sign_h+0.062,0.216,IRON)
			_main.panel(sign_x,bottom,0.207,sign_w,sign_h,Color.WHITE,20+label)
			for k in 2:
				_detail.box(x,0.105+k*0.112,-0.021,dx*(0.761-k*0.067),0.13,0.66-k*0.321,STONE.lightened(0.09*k))
		elif not grand and tile in [12,13,14] and _rng.randf()<0.54:
			_awning(x,_ground*0.769,dx*0.824,cloth)
		if _kind == "arcade":
			_main.box(x-dx*0.5+0.181,0,-0.04,0.5,_ground,1.33,WHITE)
			_main.box(x,_ground-0.72,-0.02,dx,0.7,1.414,WHITE)

func _awning(x:float,y:float,w:float,cloth:Color) -> void:
	var l := x-w*0.5
	var r := x+w*0.5
	_main.quad(Vector3(l,y-0.64,1.47),Vector3(r,y-0.64,1.47),Vector3(r,y,0.018),Vector3(l,y,0.018),cloth)
	_main.quad(Vector3(l,y,0.018),Vector3(r,y,0.018),Vector3(r,y-0.64,1.47),Vector3(l,y-0.64,1.47),cloth.darkened(0.25))
	_main.panel(x,y-0.83,1.47,w,0.204,cloth)
	_detail.panel(x,y-0.804,1.475,w,0.035,WHITE)
	for a in [l+0.14,r-0.21]:
		_detail.quad(Vector3(a,y-0.619,1.48),Vector3(a+0.067,y-0.619,1.48),Vector3(a+0.067,y+0.02,0.018),Vector3(a,y+0.02,0.018),WHITE)

func _mertens(w:float) -> void:
	# Monumental semicircular openings and delicate steel glazing bars.
	var dx := w/3.0
	var h := _height
	for j in 3:
		var x := (j-1)*dx
		var tint := _paint
		tint.a = 0.57
		_main.panel(x,0,0,dx,h-4.1,tint,18)
		_main.panel(x,h-4.1,0,dx*0.5,4.1,tint,7)
		_main.panel(x-dx*0.375,h-4.1,0,dx*0.25,4.1,_paint)
		_main.panel(x+dx*0.375,h-4.1,0,dx*0.25,4.1,_paint)
		_main.box(x,0.15,-0.015,dx*0.861,0.39,0.53,STONE)
		for k in range(1,4):
			_main.box(x,0.73+k*3.23,0.022,dx*0.689,0.15,0.17,IRON)
		for k in range(-2,3):
			_main.box(x+dx*k*0.114,0.63,0.014,0.09,h-10.0,0.18,IRON)
		_main.panel(x,h-6.49,0.034,dx*0.762,0.89,Color.WHITE,20+[6,16,18][j])
	for j in 4:
		_pilaster((j-1.5)*(w-0.73)/3.0,0.15,h-0.51,0.734,false)

func _roundel(x:float,y:float,z:float,r:float,outer:Color,inner:Color,batch:Batch=null) -> void:
	var dest := batch if batch else _main
	var count := 20 if r > 0.6 else 8
	var mid := Vector3(x,y,z)
	for j in count:
		var a := TAU*j/count
		var b := TAU*(j+1)/count
		var u := Vector3(cos(a),sin(a),0)*r
		var v := Vector3(cos(b),sin(b),0)*r
		dest.quad(mid+u*0.707,mid+u,mid+v,mid+v*0.707,outer)
		dest.quad(mid,mid+u*0.707,mid+v*0.707,mid+v*0.707,inner)

func _lathe(center:Vector3, rings:Array, col:Color) -> void:
	var count := 20
	for k in range(1,rings.size()):
		var low: Vector2 = rings[k-1]
		var high: Vector2 = rings[k]
		for j in count:
			var a := TAU*j/count
			var b := TAU*(j+1)/count
			var u := Vector3(sin(a),0,cos(a))
			var v := Vector3(sin(b),0,cos(b))
			var lo := center+Vector3.UP*low.y
			var hi := center+Vector3.UP*high.y
			_main.quad(lo+u*low.x,lo+v*low.x,hi+v*high.x,hi+u*high.x,col)

func _church(p:Plot) -> void:
	var w := p.width
	var i := p.shrine
	var h := 22.0 if i != 2 else 16.8
	_paint = Color(["e5cb9a","e3c28e","95b3bf"][i])
	_trim = WHITE
	_roof = Color("586560")
	_main.box(0.0,0.0,-29.0,w,h,29.0,_paint,true)
	_main.box(0.0,h-1.09,-29.1,w+0.9,1.14,29.74,_trim,true)
	_main.box(0.0,0.0,-0.41,w,1.36,0.96,STONE)
	for j in 6:
		_main.box(0.0,0.1+j*0.195,0.37,w*0.72-j*0.51,0.28,5.02-j*0.52,STONE)
	if i == 0:
		# Petrikirche. Twin square towers, paired belfry openings and dial.
		for hand in [-1,1]:
			var x:float = 10.91*hand
			_main.box(x,0.0,-10.0,8.35,32.52,11.37,_paint,true)
			for k in 2:
				_main.panel(x,1.41+k*10.36,1.43,8.1,10.36,_paint,9)
			_main.box(x,21.08,-10.13,8.96,0.83,11.87,WHITE,true)
			_main.box(x,31.72,-10.14,8.96,0.78,11.94,WHITE,true)
			for xx in [x-1.73,x+1.73]:
				_main.panel(xx,22.94,1.39,3.8,7.61,_paint,1)
			_main.box(x,32.66,-10.19,9.32,0.38,12.05,IRON,true)
			_main.box(x,32.42,-10.11,9.06,0.39,11.96,_trim,true)
			_main.box(x,33.02,-8.71,7.11,0.87,9.68,WHITE,true)
			_roundel(x,18.3,1.69,1.79,WHITE,IRON)
		_pediment(0,h,0.78,14.3,3.89)
		_main.panel(0,1.05,0.35,13.41,19.5,_paint,1)
		_main.box(0,25.89,0.31,0.29,2.4,0.27,IRON,true)
		_main.box(0,27.21,0.31,1.55,0.23,0.27,IRON,true)
	else:
		var r := 8.6 if i == 1 else 5.84
		var base := Vector3(0,h,-12.39)
		_lathe(base,[Vector2(r,0),Vector2(r,5.0),Vector2(r+0.7,5.61),Vector2(r+0.7,5.99)],_paint)
		_lathe(base,[Vector2(r+0.7,5.99),Vector2(r,7.8),Vector2(r*0.84,10),Vector2(r*0.52,12.42),Vector2(1.09,13.68)],_roof)
		_lathe(base,[Vector2(1.11,13.58),Vector2(1.04,15.77),Vector2(0.18,16.51)],_trim)
		var gold := Color("ded09a")
		_main.box(0,h+16.45,-12.4,0.31,3.32,0.31,gold,true)
		_main.box(0,h+18.47,-12.4,2.44,0.25,0.33,gold,true)
		var pitch := 4.26 if i == 1 else 3.32
		_pediment(0,h,2.31,w*0.664,pitch)
		for hand in [-1,1]:
			_main.panel(hand*w*0.379,2.22,0.064,w*0.19,h-3.59,_paint,8)
			for off in [0.19,0.274]:
				var x: float = hand*w*off
				_main.box(x,1.22,0.013,1.31,h-1.33,1.99,_trim)
				_main.box(x,h-2.27,0.014,2.19,1.42,2.23,_trim)
				_main.box(x,1.24,0.047,2.04,1.34,2.17,_trim)
		_main.panel(0,1.09,0.13,w*0.316,h-2.0,_paint,1)
	_main.panel(0,1.22,0.62,5.2,6.83,_paint,19)
	for k in range(2):
		var x := -w*0.322 if k == 0 else w*0.322
		_main.box(x,0.24,4.91,1.26,2.23,1.18,STONE,true)
		_lathe(Vector3(x,2.41,5.48),[Vector2(0.67,0.0),Vector2(0.52,0.96),Vector2(0.36,1.59),Vector2(0.21,2.01)],WHITE)
