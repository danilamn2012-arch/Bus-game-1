extends RefCounted
## Local chainage in metres. The origin is at the Kazansky bridge.
## Road centreline and building extents derived from © OpenStreetMap contributors.
## www.openstreetmap.org/copyright • ODbL 1.0, see also tools/osm_frontages.py

const start := -819.0
const end_s := 3588.0
const TURN := 0.375
const ARC := 130.0
const ENTRY := 2235.0
const R := ARC / TURN
var mobile: bool = OS.has_feature("mobile")
var crossings = [
	[-636.0,6.0,"Малая Морская улица"],
	[-504.0,7.0,"Большая Морская улица"],
	[-248.0,6.0,"Большая Конюшенная улица"],
	[230.0,7.0,"Михайловская улица"],
	[501.0,9.0,"Садовая улица"],
	[675.0,5.0,"Площадь Островского"],
	[839.0,5.0,"Караванная улица"],
	[1139.0,5.0,"Улица Рубинштейна"],
	[1238.0,10.0,"Литейный проспект"],
	[1576.0,5.0,"Улица Маяковского"],
	[1682.0,6.0,"Улица Марата"],
	[1824.0,5.0,"Пушкинская улица"],
	[1930.0,6.0,"Улица Восстания"],
	[1998.0,11.0,"Лиговский проспект"],
	[2263.0,10.0,"Суворовский проспект"],
	[2475.0,5.0,"Дегтярная улица"],
	[2651.0,6.0,"Полтавская улица"],
	[2765.0,5.0,"Харьковская улица"],
	[2937.0,5.0,"Перекупной переулок"],
	[3134.0,6.0,"Исполкомская улица"],
	[3173.0,5.0,"Улица Профессора Ивашенцова"],
	[3413.0,5.0,"Улица Александра Невского"]
]
var bridges = [[-387.0,16.0,"Мойка"],[0.0,11.0,"Канал Грибоедова"],[978.0,28.0,"Фонтанка"]]
var stops = [
	[-79.0,"Метро «Невский проспект»"],
	[354.0,"Гостиный двор"],
	[716.0,"Дворец творчества юных"],
	[1179.0,"Литейный проспект"],
	[1770.0,"Площадь Восстания"],
	[2446.0,"Суворовский проспект"],
	[2711.0,"Полтавская улица"],
	[3052.0,"Исполкомская улица"],
	[3480.0,"Площадь Александра Невского"]
]
var frontages = preload("res://world/addresses.gd")
func houses(side:int) -> Array:
	return frontages.SOUTH if side == 1 else frontages.NORTH

func branch(s:float, side:int) -> bool:
	if int(s) in [-248,839,1576,1930,2263,2475,2937,3134,3413]: return side == -1
	if int(s) in [-636,675,1139,1682,1824,2651,3173]: return side == 1
	return true

func blocks(side:int) -> Array:
	var cuts = [[-234,-23],[249,484],[523,656],[687,923],[2022,2183]] if side==1 else [[-56,-22],[634,681],[2015,2120]]
	for b in bridges:
		cuts.append([b[0]-b[1]-10.0,b[0]+b[1]+10.0])
	for b in crossings:
		if branch(b[0],side):
			cuts.append([b[0]-b[1]-3.2,b[0]+b[1]+3.2])
	cuts.sort_custom(func(a,b):return a[0]<b[0])
	var cur := start
	var out := []
	for cut in cuts:
		if cut[0]-cur>7.5: out.append([cur,cut[0]])
		cur=maxf(cut[1],cur)
	out.append([cur,end_s-13.0])
	return out

func light(s:float, clock:float) -> int:
	var sec := fposmod(clock - s/12.0 + 13.0,52.0)
	return 0 if sec<30.0 else (1 if sec<33.0 else 2)

func width(_s:float)->float:
	return 10.5

func yaw(s:float)->float:
	return -clampf((s-ENTRY)/R,0,TURN)

func point(s:float,x:float=0,h:float=0)->Vector3:
	if s<=ENTRY: return Vector3(x,h,-s)
	var a := -yaw(s)
	var d := maxf(s-ENTRY-ARC,0)
	return Vector3(R-(R-x)*cos(a)+d*sin(a),h,-ENTRY-(R-x)*sin(a)-d*cos(a))

func locate(p:Vector3)->Vector2:
	if -p.z<=ENTRY: return Vector2(-p.z,p.x)
	var f:float = -p.z-ENTRY
	var a:=clampf(atan2(f,R-p.x),0.0,TURN)
	return Vector2(ENTRY+R*a+f*cos(a)-(R-p.x)*sin(a),R-f*sin(a)-(R-p.x)*cos(a))
