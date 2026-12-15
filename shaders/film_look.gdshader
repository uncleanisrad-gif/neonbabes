shader_type canvas_item;
// 90s anime film look over the whole screen: grain, vignette, slight colour
// fringing. `crt` adds scanlines and a little curvature (optional setting).
uniform sampler2D screen : hint_screen_texture, filter_linear;
uniform float grain = 0.05;
uniform float vignette = 0.35;
uniform float fringe = 0.0015;
uniform bool crt = false;

float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }

void fragment() {
	vec2 uv = SCREEN_UV;
	if (crt) {
		vec2 c = uv - 0.5;
		uv = 0.5 + c * (1.0 + 0.06 * dot(c, c));
	}
	vec2 dir = (uv - 0.5) * fringe;
	vec3 col = vec3(texture(screen, uv + dir).r, texture(screen, uv).g, texture(screen, uv - dir).b);
	col += (hash(uv * 1000.0 + TIME) - 0.5) * grain;
	float v = smoothstep(0.85, 0.2, length(uv - 0.5));
	col *= mix(1.0 - vignette, 1.0, v);
	if (crt) {
		col *= 0.85 + 0.15 * sin(SCREEN_UV.y * 900.0);
		if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) col = vec3(0.0);
	}
	COLOR = vec4(col, 1.0);
}
