extends Control
## Interface in viewport units, including hit areas for simultaneous touches.
const REG=preload("res://fonts/OpenSans-Regular.ttf")
const SEMI=preload("res://fonts/OpenSans-Semibold.ttf")
const BOLD=preload("res://fonts/OpenSans-ExtraBold.ttf")
const COND=preload("res://fonts/OpenSans-CondBold.ttf")
const MILK=Color("f7f8f2")
const MUTED=Color("bdcbd5")
const INK=Color("0c1a28")
const PANEL=Color("091926ed")
const TEAL=Color("6fe6e2")
const GOLD=Color("ffcc5c")
const SOFT=Color("ffffff19")
const CLEAR=Color.TRANSPARENT
const RED=Color("ff775e")
var g
var areas={}
var w:float
var h:float
var hover:Vector2
var _styles={}
func hit(p:Vector2)->String:
	for k in areas:
		if areas[k].has_point(p): return k
	return ""

func box(x:float,y:float,a:float,b:float,col:Color,r:=0):
	if r<1:
		draw_rect(Rect2(x,y,a,b),col)
	else:
		var key=col.to_html()+str(r)
		if not _styles.has(key):
			var st=StyleBoxFlat.new()
			st.bg_color=col
			st.set_corner_radius_all(r)
			_styles[key]=st
		draw_style_box(_styles[key],Rect2(x,y,a,b))
func label(x:float,y:float,s:String,px:=20,c:=MILK,f:Font=SEMI,align:=0):
	var start=x
	if align: start-=f.get_string_size(s,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x*(.5 if align==1 else 1.)
	draw_string(f,Vector2(roundf(start),roundf(y)),s,HORIZONTAL_ALIGNMENT_LEFT,-1,px,c)
func line(x1,y1,x2,y2,c,weight:=1.):
	draw_line(Vector2(x1,y1),Vector2(x2,y2),c,weight,true)
func arrow(x,y,d,c,sz:=7.):
	draw_polyline(PackedVector2Array([Vector2(x-d*sz*.4,y-sz),Vector2(x+d*sz*.55,y),Vector2(x-d*sz*.4,y+sz)]),c,2.5,true)
func zone(k,x,y,a,b)->bool:
	var rect=Rect2(x,y,a,b)
	areas[k]=rect
	return k in g.pointers.values() or (not g.touch and rect.has_point(hover))

func button(k,x,y,a,b,t,main:=false,px:=19):
	var hot=zone(k,x,y,a,b)
	var bg=GOLD if main else (TEAL if k in g.pointers.values() else SOFT)
	if hot: bg=bg.lerp(MILK,.17)
	box(x,y,a,b,bg,8)
	label(x+a*.5,y+b*.5+px*.35,t,px,INK if main or bg==TEAL else MILK,BOLD if main else SEMI,1)

func _draw():
	if not g: return
	w=size.x
	h=size.y
	areas.clear()
	hover=get_local_mouse_position()
	match g.state:
		"menu": _menu()
		"play": _hud()
		_: _sheet()
	mouse_default_cursor_shape=CURSOR_POINTING_HAND if hit(hover)!="" else CURSOR_ARROW

func _menu():
	var anchor=(h-810)*.5
	var x=65.
	var a=432.
	for j in 159:
		var opacity=1.-smoothstep(350.,755.,j*5.)
		box(j*5,0,5,h,Color(.018,.056,.102,opacity*.94))
	for j in 30:
		box(0,h-4*(j+1),w,4,Color(.02,.05,.08,.56*pow((30.-j)/30.,2)))
	var y=anchor+63.
	# Custom route mark — front silhouette of a tramway-style city bus.
	box(x,y-24,33,32,TEAL,7)
	box(x+4,y-15,25,11,INK,2)
	box(x+10,y-20,13,2,INK)
	for xx in [x+7,x+26]:
		draw_circle(Vector2(xx,y+2),2.,INK)
		box(xx-2,y+7,4,4,TEAL,1)
	label(x+49,y,"С А Н К Т - П Е Т Е Р Б У Р Г",17,TEAL,BOLD)
	label(x-5,y+102,"НЕВСКИЙ",86,MILK,BOLD)
	label(x+1,y+140,"СИМУЛЯТОР  АВТОБУСА",23,MUTED,SEMI)
	y+=201
	for j in 2:
		var selected=g.free_mode==(j==1)
		var xx=x+j*216
		var hot=zone(["route","free"][j],xx,y-18,216,54)
		var col=TEAL if selected else (MILK if hot else MUTED)
		label(xx+108,y+12,["Маршрут 24","Свободная езда"][j],20,col,BOLD if selected else SEMI,1)
		box(xx,y+30,216,3 if selected else 1,col if selected else SOFT)
	if g.free_mode:
		label(x,y+76,"Весь Невский проспект",21)
		label(x,y+106,"4,4 км    /    без расписания",18,MUTED,REG)
	else:
		label(x,y+76,"Невский проспект   —   пл. Ал. Невского",20)
		label(x,y+106,"3,56 км    /    9 остановок",18,MUTED,REG)
	y+=163
	label(x,y,"А В Т О Б У С",15,TEAL,BOLD)
	label(x+a,y,"0%d    /    03"%[g.bus+1],16,MUTED,SEMI,2)
	y+=16
	for j in 2:
		var xx=x+j*(a-54)
		var hot=zone(["prev","next"][j],xx,y,54,70)
		box(xx,y,54,70,Color("ffffff38") if hot else SOFT,7)
		arrow(xx+27,y+35,j*2-1,MILK,10)
	label(x+a*.5,y+29,g.MODELS[g.bus],25,MILK,BOLD,1)
	label(x+a*.5,y+58,g.SPECS[g.bus],16,MUTED,REG,1)
	y+=102
	for j in 2:
		var xx=x+222*j
		var hot=zone(["time","sky"][j],xx,y,210,76)
		box(xx,y,210,76,Color("ffffff38") if hot else SOFT,7)
		label(xx+15,y+25,["ВРЕМЯ СУТОК","ПОГОДА"][j],13,MUTED,SEMI)
		label(xx+15,y+56,[g.weather.TIMES[g.time_idx],g.weather.NAMES[g.weather.mode]][j],20,MILK,SEMI)
		arrow(xx+188,y+39,1,TEAL)
	y+=106
	var ready=zone("start",x,y,a,71)
	box(x,y,a,71,Color("ffdf8a") if ready else GOLD,8)
	label(x+24,y+45,"Начать поездку" if g.free_mode else "Выйти на линию",25,INK,BOLD)
	line(x+a-64,y+36,x+a-26,y+36,INK,3.)
	arrow(x+a-32,y+36,1,INK,12.)
	y+=95
	for j in 2:
		var xx=x+j*217
		var hot=zone(["help","settings"][j],xx,y-8,207,47)
		label(xx,y+22,["Управление","Настройки"][j],19,TEAL if hot else MILK,SEMI)
		arrow(xx+145,y+15,1,TEAL,6.)
	label(w-34,h-25,"© OpenStreetMap contributors",14,MILK,SEMI,2)
	if not OS.has_feature("mobile"):
		var close_hover=zone("back",w-84,25,55,50)
		box(w-84,25,55,50,Color("263f54") if close_hover else PANEL,10)
		label(w-56,60,"×",31,MILK,SEMI,1)

func _sheet():
	box(0,0,w,h,Color("03101dbb"))
	var wide=g.state in ["help","map"]
	var a=820. if wide else 552.
	var b=690. if wide else 620.
	var x=(w-a)/2.
	var y=(h-b)/2.
	box(x,y,a,b,PANEL,15)
	box(x+29,y+36,5,29,TEAL,2)
	var title={"pause":"Пауза","settings":"Настройки","map":"Невский проспект","end":"Рейс завершён","quit":"Выйти из игры?","help":"Управление"}[g.state]
	label(x+52,y+62,title,31,MILK,BOLD)
	if g.state!="end": button("back",x+a-78,y+24,50,50,"×",false,30)
	x+=32
	y+=100
	a-=64
	match g.state:
		"help":
			var rows=[
				["W / S","Газ и тормоз"],["A / D","Руль"],["Shift","Плавный поворот"],["Пробел","Резкое торможение"],
				["E","Открыть / закрыть двери"],["V","Сменить D / R"],["B","Стояночный тормоз"],
				["Z / X","Поворотники"],["H / L","Гудок / ближний свет"],
				["C / 1–5","Смена камеры"],["Мышь","Тянуть для обзора"],["Колесо","Приближение"],["ПКМ","Вернуть ракурс"],
				["P / T","Погода / время"],["R","Вернуться на дорогу"],["M","Схема маршрута"],["Esc / F1","Пауза / подсказки"],["F2 / F11","Интерфейс / весь экран"]]
			for i in rows.size():
				var xx=x+(i/9)*393
				var yy=y+(i%9)*46
				box(xx,yy,92,36,SOFT,6)
				label(xx+46,yy+24,rows[i][0],17,TEAL,BOLD,1)
				label(xx+107,yy+24,rows[i][1],17,MILK,SEMI)
			line(x,y+428,x+a,y+428,SOFT)
			label(x,y+469,"Остановитесь в правой полосе у знака, откройте двери и дождитесь посадки.",18,GOLD)
			label(x,y+504,"Закройте двери после посадки. Следите за светофорами и лимитом 60 км/ч.",18)
			label(x,y+539,"На телефоне удерживайте педали и стрелки. Для обзора проведите по экрану.",17,MUTED,REG)
		"pause":
			label(x,y+22,g.MODELS[g.bus]+"    /    "+g.weather.digital(),19,TEAL)
			button("resume",x,y+48,a,65,"Продолжить",true,22)
			button("map",x,y+127,a,62,"Схема маршрута")
			button("reset",x,y+203,a,62,"Вернуть автобус на дорогу")
			button("settings",x,y+279,a/2-6,62,"Настройки")
			button("help",x+a/2+6,y+279,a/2-6,62,"Управление")
			button("over",x,y+355,a,62,"Завершить поездку")
			label(x,y+469,"Пробег   %.2f км" % (g.drive.odometer/1000.),18,MUTED)
			if not g.free_mode: label(x+a,y+469,"%d очков"%g.score(),18,TEAL,BOLD,2)
		"settings":
			var rows=[["quality","Графика",g.QUALITY[g.quality]],["volume","Громкость",str(g.volume*25)+" %"],["sky","Погода",g.weather.NAMES[g.weather.mode]],["time","Время суток",g.weather.TIMES[g.time_idx]],["touch","Сенсорные кнопки","Вкл." if g.touch else "Выкл."]]
			if not OS.has_feature("mobile"): rows.append(["fullscreen","Во весь экран","Вкл." if DisplayServer.window_get_mode()==DisplayServer.WINDOW_MODE_FULLSCREEN else "Выкл."])
			for i in rows.size():
				var row=rows[i]
				var yy=y+i*71
				label(x+3,yy+34,row[1],19)
				button(row[0],x+260,yy,228,54,row[2]+"    ›",false,18)
			label(x,y+468,"День и ночь длятся по 20 минут.",17,MUTED,REG)
		"map":
			var stations=[[-736.,"Адмиралтейская"]]+g.road.stops
			line(x+16,y+17,x+16,y+465,Color("447988"),4)
			for i in stations.size():
				var yy=y+i*49
				var d=stations[i][0]-g.s
				var on=absf(d)<20 or (not g.free_mode and i-1==g.next)
				if g.free_mode and zone("go"+str(i-1),x,yy-3,a,46): box(x,yy-3,a,46,SOFT,5)
				var col=GOLD if on else TEAL
				draw_circle(Vector2(x+16,yy+18),9,col)
				draw_circle(Vector2(x+16,yy+18),4,INK)
				label(x+48,yy+25,stations[i][1],20,GOLD if on else MILK)
				label(x+a-17,yy+25,("Перейти    ›" if g.free_mode else ("Здесь" if absf(d)<10 else "%+d м"%roundi(d))),18,col,SEMI,2)
			label(x,y+542,"Коснитесь названия, чтобы переместиться." if g.free_mode else "№ 24    /    9 остановок     •     До Адмиралтейской можно доехать в свободном режиме.",17,MUTED)
		"end":
			label(x,y+21,g.MODELS[g.bus],20,TEAL)
			label(x,y+102,"%d очков"%g.score(),50,GOLD,BOLD)
			var rows=["Обслужено остановок     %d / 9"%g.finished_stops,"Перевезено пассажиров     %d"%g.transported,"Нарушения     %d    (−%d)"%[g.infractions,g.penalty],"Рекорд на модели     %d"%g._saved_metrics.get(str(g.bus),0)]
			for i in 4: label(x,y+166+i*47,rows[i],20)
			button("start",x,y+378,235,70,"Ещё рейс",true)
			button("over",x+249,y+378,239,70,"В меню")
		"quit":
			label(x,y+120,"Настройки и рекорды сохранены.",22,MUTED)
			button("quit",x,y+194,a,72,"Выйти",true)
			button("resume_menu",x,y+287,a,72,"Остаться")

func _hud():
	var mobile:bool=g.touch
	var v:float=absf(g.drive.speed)*3.6
	var gear="P" if g.park else ("R" if g.drive.gear<0 else "D"+str(g.drive.stage))
	var i:int=mini(8,g.next)
	var dist:float=g.road.stops[i][0]-g.s
	var tx=28.
	var ty=25.
	var stop:String="Невский проспект" if g.free_mode else g.road.stops[i][1]
	var suffix="%.2f км"%(g.drive.odometer/1000.) if g.free_mode else "%d м"%roundi(absf(dist))
	var tag="СВОБОДНАЯ ПОЕЗДКА" if g.free_mode else ("КОНЕЧНАЯ" if i==8 else "ОСТАНОВКА    %02d / 09"%(i+1))
	box(tx,ty,497,91,PANEL,11)
	box(tx+14,ty+15,66,60,TEAL,7)
	label(tx+47,ty+57,"А" if g.free_mode else "24",31,INK,BOLD,1)
	label(tx+97,ty+32,tag,14,TEAL,BOLD)
	label(tx+97,ty+65,stop,20,MILK,SEMI)
	label(tx+475,ty+32,suffix,17,GOLD,BOLD,2)
	zone("map",tx,ty,497,91)
	box(w-324,ty,221,59,PANEL,10)
	label(w-302,ty+38,g.weather.digital(),24,MILK,BOLD)
	line(w-213,ty+13,w-213,ty+46,SOFT)
	if g.free_mode:
		label(w-159,ty+37,"60 км/ч",18,MUTED,SEMI,1)
	else:
		draw_circle(Vector2(w-183,ty+22),6.,TEAL)
		box(w-192,ty+30,18,14,TEAL,5)
		label(w-144,ty+38,str(g.people),22,MILK,BOLD,1)
	var hot=zone("pause",w-88,ty,60,59)
	box(w-88,ty,60,59,Color("263f54") if hot else PANEL,10)
	for dx in [-67,-55]: box(w+dx,ty+19,6,22,MILK,1)
	# Count down to the physical stop line on approach.
	if absf(g.x)<10.7:
		for cross in g.road.crossings:
			var gap:float=cross[0]-cross[1]-8.-g.prev_front
			if gap>=0 and gap<=105 and cos(g.drive.rotation.y-g.road.yaw(g.s))>.8:
				box(tx,ty+105,131,49,PANEL,8)
				draw_circle(Vector2(tx+25,ty+130),10,[TEAL,GOLD,RED][g.road.light(cross[0],g.clock)])
				label(tx+50,ty+137,"%d м"%ceili(gap),21,MILK,BOLD)
				break
	# Compact instruments. Keep the centre of the windshield unobstructed.
	var x=w-287. if not mobile else w*.5-129.
	var y=h-148. if not mobile else h-140.
	box(x,y,259,119,PANEL,12)
	label(x+104,y+77,"%02d"%roundi(v),65,RED if v>60 else MILK,COND,2)
	label(x+117,y+41,gear,25,TEAL,BOLD)
	label(x+117,y+72,"км/ч",18,MUTED)
	var cc=Vector2(x+206,y+51)
	draw_circle(cc,28.,Color("ed5447"),true,-1.,true)
	draw_circle(cc,22.,MILK,true,-1.,true)
	label(cc.x,cc.y+9,"60",25,INK,BOLD,1)
	for j in 28:
		box(x+20+j*7.9,y+96,5.6,7,GOLD if j/28.0<g.drive.rpm/3000. else SOFT,1)
	if g.indicator!=0 and g.flash:
		arrow(x+130+g.indicator*88,y-24,g.indicator,TEAL,11.)
	var hint=""
	var showkey=""
	if g.msg_left>0 and (g.msg.contains("−") or g.msg.begins_with("Граница") or g.msg.contains("бордюр")):
		hint=g.msg
	elif g.park:
		hint="Снимите стояночный тормоз"
		showkey="B"
	elif g.boarding>=0.:
		hint="Посадка и высадка    %d с"%ceili(5.-g.boarding)
	elif g.doors_open:
		hint="Закройте двери"
		showkey="E"
	elif g.door>.01: hint="Двери закрываются"
	elif g.can_board():
		hint="Остановитесь для посадки" if v>.35 else "Откройте двери"
		if v<=.35: showkey="E"
	elif not g.free_mode and absf(dist)<28.:
		hint="Остановитесь у правого края" if dist>=-g.STOP_TOL else "Остановка позади"
	elif g.msg_left>0: hint=g.msg
	elif g.clock<15. and not mobile: hint="W   Газ      S   Тормоз      C   Камера      F1   Помощь"
	var hy=h-84 if not mobile else h-208
	if hint!="":
		if showkey!="" and not mobile: hint=showkey+"     /     "+hint
		var length=SEMI.get_string_size(hint,HORIZONTAL_ALIGNMENT_LEFT,-1,20).x+51.
		box(w*.5-length*.5,hy,length,54,PANEL,9)
		label(w*.5,hy+35,hint,20,GOLD if showkey!="" else MILK,SEMI,1)
		if g.boarding>=0.:
			box(w*.5-length*.5+5,hy+50,(length-10)*g.boarding/5.,4,TEAL,1)
	if not mobile:
		box(28,h-86,314,57,PANEL,9)
		label(49,h-51,"C",20,TEAL,BOLD)
		label(77,h-51,g.CAMERAS[g.camera_id],18)
		line(190,h-73,190,h-42,SOFT)
		label(208,h-51,"F1",18,TEAL,BOLD)
		label(244,h-51,"Помощь",17,MUTED)
		zone("camera",28,h-86,156,57)
		zone("help",191,h-86,151,57)
	else:
		_touch_controls(gear)
func _key(k,x,y,a,b,t):
	var down=zone(k,x,y,a,b)
	box(x,y,a,b,TEAL if down else Color("091926c9"),14)
	if k in ["left","right"]:
		arrow(x+a*.5,y+b*.5,1 if k=="right" else -1,INK if down else MILK,17.)
	else:
		label(x+a*.5,y+b*.5+8.,t,22,INK if down else MILK,BOLD,1)
func _touch_controls(gear):
	_key("left",31,h-158,132,126,"")
	_key("right",177,h-158,132,126,"")
	_key("camera",31,h-251,167,76,"Камера")
	_key("horn",210,h-251,99,76,"Звук")
	_key("brake",w-312,h-165,140,133,"Тормоз")
	_key("gas",w-157,h-192,128,160,"Газ")
	_key("door",w-312,h-284,177,76,"Закрыть" if g.doors_open else "Двери")
	_key("gear",w-123,h-284,94,76,gear)
