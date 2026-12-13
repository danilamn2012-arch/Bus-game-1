shader_type spatial;
render_mode cull_disabled;
uniform sampler2D waves : hint_normal, repeat_enable, filter_linear_mipmap;
uniform float night=0.0;
void fragment() {
	vec2 w=UV*vec2(.07,.18);
	vec2 a=texture(waves,w+vec2(TIME*.006,0.0)).xy-.5;
	vec2 b=texture(waves,w.yx*.37+vec2(-TIME*.005,TIME*.013)).xy-.5;
	vec3 n=normalize(vec3(a.x+b.x,2.1,a.y+b.y));
	NORMAL=(VIEW_MATRIX*vec4(n,0.)).xyz;
	float f=pow(1.0-clamp(dot(NORMAL,VIEW),0.0,1.0),3.0);
	ALBEDO=vec3(.044,.12,.143)*(OUTPUT_IS_SRGB ? 1.0 : .29);
	ROUGHNESS=.178;
	SPECULAR=.8;
	float lamp=abs(mod(UV.x+17.0,34.0)-17.0);
	EMISSION=vec3(.62,.42,.18)*f*night/(1.0+lamp*lamp*1.3)*clamp((a.y+b.y+.2)*4.0,0.,1.0);
}
