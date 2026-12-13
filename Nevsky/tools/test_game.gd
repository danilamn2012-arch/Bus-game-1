extends SceneTree
# Integration check using the production world and physics with scripted pedals.
# Launch in a separate profile. No score or preferences are persisted by this test.
class Pilot extends "res://scripts/main.gd":
	var target:=0.
	var automatic:=true
	func _read_prefs(): pass
	func _write_prefs(): pass
	func _read_pedals():
		if not automatic:
			super._read_pedals()
			return
		var distance:float=target-s
		var wanted:=minf(12.,sqrt(2.9*maxf(0.,distance-.15)))
		var req:float=(wanted-drive.speed)*2.
		throttle=clampf((req+.33)/1.6,0.,1.)
		brake=clampf((-req-.33)/4.7,0.,1.)
		if distance<.56:
			brake=.72
			throttle=0.
		var rear:Vector3=drive.position+drive.basis.z*float(drive.AXLE_Z[bus])
		var aim:Vector3=road.point(road.locate(rear).x+maxf(7.,drive.speed*1.05),8.55)-rear
		var curve:=2.*aim.dot(drive.basis.x)/maxf(aim.length_squared(),.01)
		var wb:float=drive.BASE[bus]
		var desired:=atan((wb+.0045*drive.speed*drive.speed)*curve)
		var limit:=minf(deg_to_rad(drive.LOCK_DEG[bus]),atan(wb*3.75/maxf(.01,drive.speed*drive.speed)))
		steer_input=clampf(1.46*desired/limit,-1.,1.)
var g=Pilot.new()
var failures:=0
func check(ok:bool,what:String):
	if not ok:
		printerr("FAIL: ",what)
		failures+=1
func _initialize():
	call_deferred("run")
func progress(n:int):
	for k in n:
		g._physics_process(1./30.)
		if k%4==0: g._process(4./30.)
func run():
	root.add_child(g)
	g.set_process(false)
	g.set_physics_process(false)
	for i in 3:
		g._select(i)
		g._start()
		for j in 5:
			g._camera(j)
			g._process(.05)
			check(g.cam.position.is_finite(),"Invalid camera")
		g._back()
		var old=g.clock
		progress(3)
		check(g.clock==old,"Pause advanced time")
		g._back()
		if i<2:
			g._garage()
			continue
		g._camera(0)
		g.weather.set_weather(2)
		for j in 9:
			g.target=g.road.stops[j][0]
			for k in 800:
				if absf(g.s-g.target)<1. and g.drive.speed==0: break
				progress(4)
			check(g.can_board() and g.drive.speed==0.,"Failed to arrive at "+str(j))
			if failures:break
			g.action("door")
			progress(190)
			check(g.embarked and g.next==j+1,"Stop "+str(j))
			g.action("door")
			progress(34)
			print("Stop %d: s=%.1f, aboard=%d, transported=%d" % [j,g.s,g.people,g.transported])
			await process_frame
		check(g.state=="end" and g.finished_stops==9 and g.transported>0 and g.people==0,"Incomplete route")
	g._garage()
	g.action("free")
	g._start()
	g.action("map")
	g.action("go-1")
	check(g.s==-736 and g.state=="play","Free drive spawn")
	g.touch=true
	g.automatic=false
	g.pointers[0]="gas"
	progress(90)
	check(g.drive.speed>2.0,"Touch throttle")
	g.pointers[0]="brake"
	progress(120)
	check(g.drive.speed==0.0,"Touch brake")
	g.action("gear")
	check(g.drive.gear==-1,"Reverse")
	g.weather.set_time(3)
	g.weather.step(1200.,g.cam)
	check(is_equal_approx(g.weather.hour,18.),"20 min day")
	g.weather.step(1200.,g.cam)
	check(is_equal_approx(g.weather.hour,6.),"20 min night")
	g.queue_free()
	await create_timer(.4).timeout
	print("Integration failures: ",failures)
	quit(failures)
