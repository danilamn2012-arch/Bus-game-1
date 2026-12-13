extends SceneTree
var fails:=0
func check(ok:bool,what:String):
	if not ok:
		fails+=1
		printerr("FAIL: ",what)
func _initialize(): call_deferred("run")
func run():
	var g=load("res://main.tscn").instantiate()
	root.add_child(g)
	g.set_process(false)
	g.set_physics_process(false)
	g._view(.1)
	var initial:Transform3D=g.cam.transform
	for i in 16:
		g._look(Vector2(TAU/16./.0042,0))
		g._view(.1)
		if i==7: check(initial.basis.z.dot(g.cam.basis.z)<-.9,"Half turn")
	check(initial.is_equal_approx(g.cam.transform),"Full circle")
	g._look(Vector2(-600,0))
	g._zoom(.62)
	g._view(.1)
	var saved:Transform3D=g.cam.transform
	var fov:float=g.cam.fov
	for i in 3:
		g._select(i)
		g._view(.1)
		check(g.cam.transform.is_equal_approx(saved) and is_equal_approx(g.cam.fov,fov),"Vehicle switch")
		check(g.fleet.finishes.size()>=4,"Paint and metals")
	g._pointer(1,Vector2(760,350),true)
	g._pointer(2,Vector2(870,350),true)
	var drag=InputEventScreenDrag.new()
	drag.index=2
	drag.position=Vector2(970,350)
	g._input(drag)
	g._view(.1)
	check(g.cam.fov<fov,"Pinch")
	g._pointer(1,Vector2.ZERO,false)
	g._pointer(2,Vector2.ZERO,false)
	g._start()
	for id in [0,1,2,3]:
		g._camera(id)
		g._view(.1)
		var before:float=g.cam.fov
		g._look(Vector2(0,100))
		g._zoom(.5)
		g._view(.1)
		check(g.tilt>0 and g.cam.fov<before,"Vertical drag and zoom")
	g.queue_free()
	await create_timer(.3).timeout
	print("Camera failures: ",fails)
	quit(fails)
