shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

uniform sampler2D frontage : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D layers : filter_linear_mipmap, repeat_disable;
uniform float night : hint_range(0, 1) = 0.0;

varying vec3 world_pos;

void vertex() {
    world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
    vec3 tint = COLOR.rgb;
    if (!OUTPUT_IS_SRGB) {
        tint = pow(tint, vec3(2.2));
    }
    vec3 base = tint;
    float glass = 0.0;
    float glow = 0.0;
    if (UV.x >= 0.0) {
        vec3 paper = texture(frontage, UV).rgb;
        vec3 mat = texture(layers, UV).rgb;
        base = paper * mix(vec3(1.0), tint, mat.r);
        glass = mat.g;
        // Daytime reflections of the opposite wall in the glazing.
        if (glass > 0.025) {
            vec3 ray = mat3(INV_VIEW_MATRIX) * reflect(-VIEW, NORMAL);
            vec3 n = mat3(INV_VIEW_MATRIX) * NORMAL;
            vec3 opposite = world_pos + ray * 39.0 / max(0.27, dot(n, ray));
            vec2 tile = vec2(dot(opposite.xz, vec2(-n.z, n.x)) / 3.42, -opposite.y / 4.12);
            vec2 uv = (vec2(414.0, 6.0) + fract(tile) * 396.0) / 2048.0;
            vec3 reflection = textureLod(frontage, uv, 2.8).rgb * vec3(0.42, 0.48, 0.54);
            float sky = smoothstep(19.0, 23.0, opposite.y + 2.2 * sin(tile.x * 0.6));
            reflection = mix(reflection, vec3(0.39, 0.57, 0.75), sky);
            base = mix(base, reflection, glass * (0.25 + 0.23 * sky) * (1.0 - night));
        }
        // Every bay has a stable, individually chosen lighting state.
        glow = mat.b * COLOR.a * mix(0.08, 1.0, night);
        vec3 lamp = vec3(1.0, 0.69, 0.36);
        EMISSION = (lamp * (0.32 + paper.rgb * 1.55)) * glow;
    } else if (UV.x < -1.5 && UV.x > -2.5) {
        // Standing seams in the metal roofs.
        float seam = fract(UV.y);
        float lod = 1.0 - smoothstep(0.03, 0.34, fwidth(UV.y));
        base *= 1.0 + lod * (step(0.958, seam) * 0.20 - step(seam, 0.065) * 0.30);
    }
    ALBEDO = base;
    ROUGHNESS = mix(UV.x < -1.5 ? 0.58 : 0.87, 0.28, glass);
    METALLIC = glass * 0.14;
    SPECULAR = 0.27 + glass * 0.32;
}
