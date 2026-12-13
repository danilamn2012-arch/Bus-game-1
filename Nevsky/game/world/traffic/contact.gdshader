shader_type spatial;
render_mode cull_disabled, unshaded, depth_draw_never, shadows_disabled;

// A soft contact shadow and the two diffuse headlight footprints. A single
// plane per car keeps the number of real shadow-casting lights independent of
// the number of cars on screen.
uniform float night : hint_range(0,1);
varying flat float kind;
void vertex() {
    kind = INSTANCE_CUSTOM.x;
}
void fragment() {
    vec2 uv = UV - vec2(.5);
    float bright = 0.0;
    float shadow;
    if (kind > .5) {
        shadow = (1.0-smoothstep(.04,.5,length(uv)))*.41;
    } else {
        vec2 q = vec2(uv.x*2.7,(uv.y-.236)*1.95);
        shadow = (1.0-smoothstep(.26,.497,length(pow(abs(q),vec2(1.7)))))*.51;
        vec2 h = vec2(abs(uv.x)-.123,uv.y+.20);
        bright = night*.31*(1.-smoothstep(.0,.295,length(h*vec2(1.91,.92))));
    }
    ALBEDO = bright>shadow ? vec3(.87,.884,.93) : vec3(.026,.034,.042);
    ALPHA = max(bright,shadow);
}
