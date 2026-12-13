shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;

// Both surfaces share a continuous road-space UV chart (metres). UV2 stores
// cos and sin of road heading so the reflected ray follows the bend, too.
uniform sampler2D diffuse_tex : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D relief : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform float wet : hint_range(0, 1) = 0.0;
uniform float night : hint_range(0, 1) = 0.0;
uniform bool paving = false;
uniform bool full = true;

vec3 scene_color(vec3 rgb) {
	return OUTPUT_IS_SRGB ? rgb : pow(max(rgb, vec3(0.0)), vec3(2.2));
}

float line(float dist, float radius, float aa) {
	return 1.0 - smoothstep(radius - aa, radius + aa, abs(dist));
}

float hash(vec2 p) {
	vec3 p3 = fract(p.xyx * vec3(0.1031, 0.1030, 0.0973));
	p3 += dot(p3, p3.yxz + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

void fragment() {
	vec2 suv = UV / (paving ? 4.8 : 5.75);
	vec4 road = texture(diffuse_tex, suv);
	vec3 grain = texture(relief, suv).xyz;
	vec2 bump = grain.xy * 2.0 - 1.0;
	float x = abs(UV.x);
	float y = UV.y;
	vec3 base = road.rgb;
	float stripe = 0.0;
	float water = wet;
	float speck = 0.5;
	if (!paving) {
		// Blend two non-commensurate repeats to hide tiling. The alpha
		// channel describes aggregate height, stains, and drainage.
		vec4 patch = texture(diffuse_tex, (mat2(vec2(.7,.71),vec2(-.71,.7))*suv) * .234);
		base = mix(base, patch.rgb, .27) * (.84 + .31*patch.a);
		speck = patch.a*.69 + road.a*.31;
		water *= .32 + .68*(1.0 - smoothstep(.29, .72, speck));
		float track = abs(mod(x, 3.5) - 1.75);
		float groove = (1.0-smoothstep(.04,.44,abs(track-.92))) * COLOR.r;
		base *= 1.0 - groove*.124 - .24*smoothstep(9.8,10.55,x)*COLOR.r;
		if (COLOR.r > .5) {
			float aa = clamp(fwidth(x)*.68,.005,.35);
			float dash = line(mod(y,9.0)-4.5, 1.5, clamp(fwidth(y),.025,1.55));
			float center = line(x-.14,.065,aa);
			float edge = line(x-10.23,.063,aa);
			float lane = line(x-3.5,.07,aa)*dash;
			float bus = line(x-7.0,.084,aa)*mix(1.0,dash,COLOR.g);
			float wear = smoothstep(.08,.38,road.a);
			stripe = max(max(center,edge),max(lane,bus)) * (.68+.28*wear);
			base = mix(base, scene_color(vec3(.85,.846,.79))*(.78+.38*road.a),stripe);
		}
	}
	vec3 right = vec3(UV2.x, 0.0, -UV2.y);
	vec3 along = vec3(-UV2.y, 0.0, -UV2.x);
	vec3 n = normalize(vec3(0.0,1.0,0.0) + (bump.x*right+bump.y*along) * mix(.86,.14,water));
	NORMAL = (VIEW_MATRIX * vec4(n,0.0)).xyz;
	float gloss = clamp(water*1.35,0.0,1.0);
	ALBEDO = base * (1.0 - wet * (.35-.17*stripe));
	ROUGHNESS = mix(.91-.18*stripe,.184,gloss);
	SPECULAR = mix(.21, .53, gloss);
	// A soft photometric footprint per pair of lamps: no per-light shadow
	// maps, runs in Compatibility on mobile as well.
	float pool = 0.0;
	if(night > .001) {
		float dx = x-8.6;
		float dy = mod(y+17.0,34.0)-17.0;
		pool = 1.0 / (1.0 + .022*dx*dx + .024*dy*dy);
		EMISSION += ALBEDO * vec3(1.0,.755,.466) * (night*pool*.81);
	}
	if (wet > .006 && !paving) {
		vec3 view = (INV_VIEW_MATRIX * vec4(VIEW,0.0)).xyz;
		vec3 ray = reflect(-view, vec3(0.0,1.0,0.0));
		float across = dot(ray,right);
		float ahead = dot(ray,along);
		float depth = clamp((sign(across)*18.7-UV.x) / (across+.00001),0.0,1200.0);
		vec2 wall = vec2(y+ahead*depth,ray.y*depth);
		wall += bump*vec2(.65,1.7) + (speck-.5)*vec2(.33,1.8);
		float fresnel = .14 + .86*pow(1.0-clamp(view.y,0.0,1.0),3.0);
		float reflection = water * fresnel;
		if(full) {
			// A virtual city wall approximates out-of-frame reflections without
			// a second camera or access to a screen texture. Sky is supplied
			// by Godot's environment specular.
			vec2 cells = wall / vec2(3.21,4.35);
			float block = hash(vec2(floor(wall.x*.035),2.0));
			float face = (1.0-smoothstep(14.5+block*6.0,20.0+block*6.0,wall.y));
			vec2 cut = abs(fract(cells)-.5);
			float pane = (1.0-smoothstep(.16,.27,cut.x)) * (1.0-smoothstep(.19,.36,cut.y));
			vec3 facade = mix(vec3(.26,.26,.25),vec3(.39,.335,.245),block);
			facade = mix(facade,vec3(.10,.145,.16),.84*pane);
			float lit = step(.58,hash(floor(cells)));
			facade = mix(facade,vec3(.046,.05,.083)+lit*pane*vec3(.58,.39,.2),night);
			EMISSION += scene_color(facade)*face*reflection*.72;
		}
		// Vertical amber streaks under luminaires in puddles.
		if(night > .001) {
			float reach = 8.5/max(.02,ray.y);
			vec2 source = UV+vec2(across,ahead)*reach;
			float side = abs(source.x)-8.6+bump.x*1.55;
			float lengthwise = mod(source.y+17.0,34.0)-17.0;
			float streak = 1.0/(1.0+2.6*side*side+.035*lengthwise*lengthwise);
			EMISSION += vec3(1.0,.68,.32)*streak*night*water*.67;
		}
	}
}
