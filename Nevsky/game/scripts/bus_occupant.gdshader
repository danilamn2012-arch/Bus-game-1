shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;

// The street cast and vehicle cast share the same Blender mesh and
// vertex IDs. Inside the vehicle the pivot is on the seat cushion.
uniform bool driver = false;
uniform vec3 cloth : source_color;
uniform float style = 0.3;

vec2 quarter_turn(vec2 p) {
    return vec2(-p.y,p.x);
}
void vertex() {
    float role = round(UV.x);
    float limb = round(UV.y);
    vec3 tint = COLOR.rgb;
    if (role == 6.0) tint *= cloth;
    if (role == 7.0) tint *= mix(vec3(0.026, 0.042, 0.065), vec3(0.106, 0.125, 0.218), style);
    if (role == 8.0) tint *= mix(vec3(0.56, 0.33, 0.26), vec3(1.0, 0.89, 0.85), style);
    if (role == 9.0) tint *= mix(vec3(0.022, 0.011, 0.006), vec3(0.32, 0.171, 0.073), style*style);
    if (role == 10.0) tint *= vec3(0.14, 0.074, 0.044);
    COLOR.rgb = tint;
    float height = VERTEX.y;
    if (limb == 3.0 || limb == 4.0) {
        vec2 hip = vec2(0.889, 0.0);
        vec2 upper = hip + quarter_turn(VERTEX.yz - hip);
        vec2 lower = VERTEX.yz + vec2(0.411, -0.411);
        float thigh = smoothstep(0.427, 0.536, height);
        VERTEX.yz = mix(lower, upper, thigh);
        NORMAL.yz = mix(NORMAL.yz, quarter_turn(NORMAL.yz), thigh);
    } else if (limb > 4.0) {
        vec2 elbow = vec2(1.135, 0.0);
        vec2 forward = elbow + quarter_turn(VERTEX.yz - elbow);
        float forearm = 1.0 - smoothstep(1.08, 1.17, height);
        VERTEX.yz = mix(VERTEX.yz, forward, forearm);
        NORMAL.yz = mix(NORMAL.yz, quarter_turn(NORMAL.yz), forearm);
        float flex = 1.0 - smoothstep(1.10, 1.43, height);
        VERTEX.z -= flex * (driver ? 0.154 : 0.053);
        VERTEX.y -= forearm * (driver ? 0.053 : 0.193);
        VERTEX.x *= (driver ? 0.88 : 0.81 - forearm * 0.14);
    } else {
        if (role == 6.0 && height < 0.91) VERTEX.y = 0.91;
        if (VERTEX.z > 0.138) VERTEX.z *= 0.54;
        if (height > 1.5 && !driver) {
            float sway = (style - 0.5) * 0.62;
            mat2 rot = mat2(vec2(cos(sway),sin(sway)), vec2(-sin(sway),cos(sway)));
            VERTEX.xz = rot * VERTEX.xz;
            NORMAL.xz = rot * NORMAL.xz;
        }
    }
    VERTEX.y -= 0.803;
}
void fragment() {
    ALBEDO = OUTPUT_IS_SRGB ? pow(max(COLOR.rgb, vec3(0.0)), vec3(0.4545)) : COLOR.rgb;
    ROUGHNESS = 0.73;
}
