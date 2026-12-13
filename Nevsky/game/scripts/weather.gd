extends Node3D
const NAMES = ["Ясно", "Облачно", "Дождь", "Туман", "Переменная"]
const HOURS = [12.0,18.0,0.0,6.0]
const TIMES = ["День","Закат","Ночь","Рассвет"]
const SKY = preload("res://scripts/sky.gdshader")
var world := WorldEnvironment.new()
var sun := DirectionalLight3D.new()
var sky_mat := ShaderMaterial.new()
var env := Environment.new()
var rain_fx := CPUParticles3D.new()
var mist := 0.0
var rain := 0.0
var cover := 0.0
var night := 0.0
var wet := 0.0
var hour := 12.0
var mode := 0
var skytime := 0.0
var quality:=1
var _time_since := 10.0
func setup(q:int):
	quality=q
	add_child(world)
	add_child(sun)
	sky_mat.shader=SKY
	sky_mat.set_shader_parameter("clouds",preload("res://textures/cloud.png"))
	env.background_mode=Environment.BG_SKY
	env.sky=Sky.new()
	env.sky.sky_material=sky_mat
	env.sky.radiance_size=Sky.RADIANCE_SIZE_128
	env.sky.process_mode=Sky.PROCESS_MODE_REALTIME
	env.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
	env.reflected_light_source=Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode=Environment.TONE_MAPPER_FILMIC
	env.tonemap_exposure=.97
	env.tonemap_white=4.2
	env.fog_enabled=true
	env.fog_sky_affect=0.16
	env.fog_sun_scatter=0.1
	world.environment=env
	sun.shadow_enabled=true
	sun.directional_shadow_mode=DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.directional_shadow_blend_splits=true
	sun.shadow_bias=0.028
	sun.shadow_normal_bias=1.3
	sun.light_angular_distance=0.55
	sun.shadow_blur=1.25
	sun.directional_shadow_max_distance=155.0
	sun.directional_shadow_split_1=0.09
	sun.directional_shadow_split_2=0.21
	sun.directional_shadow_split_3=0.48
	_make_rain()
	graphics(q)

func graphics(q:int):
	quality=q
	var vp:=get_viewport()
	vp.msaa_3d=[Viewport.MSAA_DISABLED,Viewport.MSAA_2X,Viewport.MSAA_4X][q]
	vp.scaling_3d_scale=[0.78,1.0,1.0][q]
	sun.directional_shadow_max_distance=[73.,155.,220.][q]
	sun.directional_shadow_mode=DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS if q==0 else DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.directional_shadow_split_1=0.28 if q==0 else 0.09
	rain_fx.amount=780 if q==0 else 2150

func _make_rain():
	add_child(rain_fx)
	rain_fx.lifetime=0.97
	rain_fx.emission_shape=CPUParticles3D.EMISSION_SHAPE_BOX
	rain_fx.emission_box_extents=Vector3(14,1,14)
	rain_fx.direction=Vector3(0.13,-1,0.03)
	rain_fx.spread=3.0
	rain_fx.initial_velocity_min=14.
	rain_fx.initial_velocity_max=19.
	rain_fx.gravity=Vector3(0,-2,0)
	var mesh := QuadMesh.new()
	mesh.size=Vector2(0.019,0.39)
	var mat:=StandardMaterial3D.new()
	mat.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.billboard_mode=BaseMaterial3D.BILLBOARD_FIXED_Y
	mesh.material=mat
	rain_fx.mesh=mesh
	rain_fx.emitting=false
	rain_fx.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

func set_time(idx:int):
	hour=HOURS[idx]
	_time_since=1.

func set_weather(idx:int):
	mode=idx
	_time_since=1.
	_set_state(100.0)
func _set_state(d:float):
	var real_mode := mode
	if mode == 4:
		real_mode=[0,1,2,1,3,1][int(skytime/100.0)%6]
	mist=move_toward(mist,1.0 if real_mode==3 else 0.0, d*.062)
	cover=move_toward(cover,[0.0,0.72,1.0,0.68][real_mode],d*.05)
	rain=move_toward(rain,1.0 if real_mode==2 else 0.0,d*.12)
	wet=move_toward(wet,1.0 if real_mode==2 else 0.0,d*(.07 if real_mode==2 else .013))

func step(d:float, camera:Camera3D):
	skytime+=d
	# 24 game hours in 2400 real seconds. Horizon crossings at 06:00 and 18:00.
	hour=fposmod(hour+d/100.0,24.0)
	_time_since+=d
	rain_fx.global_position=camera.global_position+Vector3(-1,11,0)-camera.global_basis.z*6.5
	if _time_since<.12: return
	_set_state(_time_since if _time_since<.8 else 0.0)
	_time_since=0.
	var angle := (hour-6.0)*PI/12.
	var elevation := sin(angle)
	var twilight := smoothstep(.34,0.0,absf(elevation))
	night=smoothstep(.045,-.20,elevation)
	var vector := Vector3(0.44+0.38*elevation,0.91*elevation,-cos(angle)-.32*elevation).normalized()
	sky_mat.set_shader_parameter("sun",vector)
	sky_mat.set_shader_parameter("twilight",twilight)
	sky_mat.set_shader_parameter("night",night)
	sky_mat.set_shader_parameter("cover",cover)
	sky_mat.set_shader_parameter("scroll",skytime*.0011)
	var dir:=vector
	if dir.y<.14:
		dir.y=.14+maxf(-dir.y,0.)*.65
	sun.look_at(-dir,Vector3.UP)
	sun.light_color=Color("ffecca").lerp(Color("ff9853"),twilight).lerp(Color("aec9ff"),night)
	sun.light_energy=lerpf(.65,0.29,cover)*lerpf(1.0,.38,twilight)*(1.-night)+.14*night
	sun.shadow_opacity=lerpf(.88,.34,cover)
	env.ambient_light_color=Color("c4d6fa").lerp(Color("bfc8d3"),cover).lerp(Color("8098cb"),night)
	env.ambient_light_energy=lerpf(.49,.24,night)*(1.-.20*cover)
	env.fog_light_color=Color("c4d8ec").lerp(Color("a2afbf"),cover).lerp(Color("edaa84"),twilight*.54).lerp(Color("1d304b"),night)
	env.fog_density=.0019+.0015*cover+.018*mist+.002*rain+(.0018 if quality==0 else 0.)
	rain_fx.emitting=rain>.01
	rain_fx.mesh.material.albedo_color=Color(.75,.85,1.,rain*(.28-night*.12))

func digital()->String:
	return "%02d:%02d" % [int(hour),int(fmod(hour*60.,60.))]
