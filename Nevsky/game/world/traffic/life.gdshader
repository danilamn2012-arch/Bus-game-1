shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;

uniform float night : hint_range(0,1);
uniform float axle_half;
uniform float tire;
varying flat float role;
varying flat float brake;

vec2 turn(vec2 p, float a) {
    float c = cos(a), s = sin(a);
    return vec2(p.x*c-p.y*s, p.x*s+p.y*c);
}

void vertex() {
    // All colours authored in Blender in linear RGB. In the compatibility
    // renderer the lighting calculation itself takes place in sRGB space.
    role = round(UV.x);
    float motion = round(UV.y);
    float phase = INSTANCE_CUSTOM.x * TAU;
    brake = INSTANCE_CUSTOM.y;
    float seed = INSTANCE_CUSTOM.z + INSTANCE_CUSTOM.w;
    vec3 paint = COLOR.rgb;
    if (role == 1.0 || role == 6.0) {
        float rg = round(INSTANCE_CUSTOM.z * 255.);
        vec3 dye = vec3(floor(rg/16.)/15., mod(rg,16.)/15., INSTANCE_CUSTOM.w);
        paint *= dye*dye;
    } else if (role == 7.0) {
        paint *= mix(vec3(0.024,0.036,0.058),vec3(.091,.141,.231),fract(seed*65.04));
    } else if (role == 8.0) {
        paint *= mix(vec3(.30,.204,.151),vec3(1.0,.89,.82),fract(seed*43.3));
    } else if (role == 9.0) {
        paint *= mix(vec3(.024,.012,.007),vec3(.28,.158,.066),pow(fract(seed*13.7),2.0));
    } else if (role == 10.0) {
        paint *= mix(vec3(.034,.024,.021),vec3(.41,.202,.084),fract(seed*7.42));
    }
    COLOR.rgb = paint;
    if (motion > 0.0 && motion < 3.0) {
        // Front and rear wheel spokes orbit their own axle.
        vec2 center = vec2(tire, (motion == 1.0 ? -axle_half : axle_half) - .02);
        VERTEX.yz = turn(VERTEX.yz-center, -phase) + center;
        NORMAL.yz = turn(NORMAL.yz, -phase);
    } else if (axle_half < .1) {
        float stride = INSTANCE_CUSTOM.y;
        VERTEX.y += (.5-.5*cos(phase*2.0))*stride*.024;
        if (motion >= 3.0) {
            float side = mod(motion,2.0) < .5 ? 1. : -1.;
            float wave = sin(phase)*side;
            vec2 pivot;
            float angle;
            if (motion < 5.) {
                pivot = vec2(.887,0.);
                angle = wave*.439*stride;
                if (VERTEX.y < .50) {
                    vec2 knee = vec2(.478,-.014);
                    float bend = -.467*stride*max(0.,-cos(phase)*side);
                    VERTEX.yz = turn(VERTEX.yz-knee,bend)+knee;
                    NORMAL.yz = turn(NORMAL.yz,bend);
                }
            } else {
                pivot = vec2(1.392,.01);
                angle = -wave*.318*stride;
            }
            VERTEX.yz = turn(VERTEX.yz-pivot,angle)+pivot;
            NORMAL.yz = turn(NORMAL.yz,angle);
        }
    }
}

void fragment() {
    vec3 tint = COLOR.rgb;
    if (OUTPUT_IS_SRGB) {
        tint = pow(max(tint,vec3(0.)),vec3(.4545));
    }
    float polish = 0.68;
    float metallic = 0.;
    vec3 glow = vec3(0.);
    if (role == 1.) {
        metallic = .265;
        polish = .215;
    } else if (role == 2.) {
        // The narrow reflected skyline keeps glass legible in outdoor fog.
        vec3 refl = mat3(INV_VIEW_MATRIX) * reflect(-VIEW,NORMAL);
        float sky = smoothstep(.015,.38,refl.y);
        float edge = pow(1.-clamp(dot(NORMAL,VIEW),0.,1.),3.);
        glow = mix(vec3(.045,.054,.072),vec3(.202,.28,.37),sky)*(1.-night*.88)*(1.+edge);
        tint *= .66;
        metallic = .62;
        polish = .128;
    } else if (role == 3.) {
        metallic = .72;
        polish = .24;
    } else if (role == 4.) {
        glow = vec3(.92,.961,1.) * (.48+night*1.35);
        polish = .125;
    } else if (role == 5.) {
        glow = vec3(1.,.026,.009) * (.135+night*.495+brake*1.38);
        polish = .185;
    }
    ALBEDO = tint;
    ROUGHNESS = polish;
    METALLIC = metallic;
    EMISSION = glow;
}
