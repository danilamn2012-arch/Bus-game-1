shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;
uniform vec3 paint : source_color;
uniform float metal;
uniform float finish;
uniform sampler2D frontage : source_color, filter_linear_mipmap, repeat_disable;
uniform vec2 road_right;
uniform vec2 road_origin;
uniform float night;
uniform float wet;
varying vec3 world;

void vertex() {
    world=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
}
void fragment() {
    // Project the reflected ray onto the two street walls. The horizon
    // and ground stay fixed when the observer or the vehicle moves.
    vec3 ray=mat3(INV_VIEW_MATRIX)*reflect(-VIEW,NORMAL);
    float across=dot(ray.xz,road_right);
    float lateral=dot(world.xz-road_origin,road_right);
    float dist=clamp((20.-sign(across)*lateral)/max(.02,abs(across)),0.,92.);
    vec3 wall=world+ray*dist;
    vec2 uv=fract(vec2(dot(wall.xz,vec2(road_right.y,-road_right.x))/3.35,-wall.y/4.15));
    vec3 window=textureLod(frontage,(vec2(414.,6.)+396.*uv)/2048.,1.4+finish*4.).rgb;
    float facade=smoothstep(.15,.43,abs(across))*smoothstep(-.4,.4,wall.y)*(1.-smoothstep(19.,22.,wall.y));
    float edge=pow(1.-clamp(dot(NORMAL,VIEW),0.,1.),3.);
    float shine=(.18+.45*edge+.08*wet)*(.78+metal*.55);
    vec3 tint=mix(vec3(.85,.94,1.),vec3(.68,.46,.24),night);
    ALBEDO=paint*(1.-shine*facade*.85);
    EMISSION=facade*window*shine*tint;
    METALLIC=metal;
    ROUGHNESS=max(.065,finish-wet*.045);
    SPECULAR=.65;
    CLEARCOAT=.82;
    CLEARCOAT_ROUGHNESS=.14;
}
