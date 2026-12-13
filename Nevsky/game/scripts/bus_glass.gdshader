shader_type spatial;
render_mode cull_disabled, blend_mix, depth_draw_never;

// Surface coordinates in metres follow the two real wiper pivots.
varying vec2 pane;
uniform float water = 0.0;
uniform float phase = 0.0;
uniform float elapsed = 0.0;

void vertex() {
    pane = VERTEX.xy;
}

vec3 hash_cell(vec2 id) {
    vec3 n = fract(id.xyx * vec3(0.1031, 0.103, 0.0973));
    n += dot(n, n.yzx + 33.33);
    return fract((n.xxy + n.yxx) * n.zyx);
}

vec2 bead(vec2 pos, float coverage, float frequency) {
    vec2 grid = pos * frequency;
    vec3 cell = hash_cell(floor(grid));
    vec2 delta = fract(grid) - 0.23 - cell.xy * 0.54;
    float radius = 0.086 + 0.09 * cell.z;
    vec2 q = delta * vec2(1.0, 0.77) / radius;
    float edge = 1.0 - smoothstep(0.53, 1.1, dot(q, q));
    float opacity = edge * smoothstep(cell.z, cell.z + 0.18, coverage);
    float highlight = 1.0 - smoothstep(0.0, 0.51, length(q - vec2(-0.2, 0.49)));
    return vec2(opacity, opacity * highlight);
}

void fragment() {
    vec3 glass_color = FRONT_FACING ? vec3(0.028, 0.061, 0.095) : vec3(0.055, 0.095, 0.113);
    float base_alpha = FRONT_FACING ? 0.31 : 0.073;
    float fresnel = 1.0 - max(0.0, dot(NORMAL, VIEW));
    vec2 drops = vec2(0.0);
    if (water > 0.005 && !FRONT_FACING) {
        vec2 radius = vec2(0.828 - abs(pane.x), pane.y - 1.1);
        float angle = atan(radius.y, radius.x);
        float reach = length(radius);
        float pass = acos(clamp(1.0 - (angle - 0.25) / 0.648, -1.0, 1.0));
        float last = min(mod(phase - pass, TAU), mod(phase + pass, TAU));
        float swept = smoothstep(0.133, 0.18, reach) * (1.0 - smoothstep(0.912, 0.96, reach));
        swept *= smoothstep(0.22, 0.27, angle) * (1.0 - smoothstep(1.53, 1.57, angle));
        float coverage = water * mix(1.0, 0.58 * smoothstep(0.1, 4.1, last), swept);
        drops = bead(pane, coverage, 34.0);
        drops += bead(pane + vec2(0.0, 0.033 * elapsed), coverage, 19.0) * 0.74;
    }
    ALBEDO = glass_color + vec3(0.58, 0.69, 0.79) * drops.y;
    EMISSION = vec3(0.37, 0.46, 0.57) * drops.y;
    METALLIC = FRONT_FACING ? 0.42 : 0.04;
    ROUGHNESS = 0.082 + 0.10 * drops.x;
    SPECULAR = 0.71;
    ALPHA = clamp(base_alpha + 0.16 * fresnel * fresnel + 0.39 * drops.x, 0.0, 0.94);
}
