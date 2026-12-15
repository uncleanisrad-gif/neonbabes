shader_type spatial;
// Giant city video billboard: the image shows through a grid of glowing bulbs
// with dark gaps, plus a slow brightness flicker and scan bands.
render_mode unshaded, cull_disabled;

uniform sampler2D image : source_color, filter_linear_mipmap;
uniform vec2 cells = vec2(96.0, 96.0);     // bulbs across and down
uniform float bulb_size = 0.62;            // 0..1 of a cell
uniform float brightness = 2.2;
uniform vec4 tint : source_color = vec4(1.0, 0.92, 0.8, 1.0);

void fragment() {
	vec2 cell = floor(UV * cells);
	vec2 centre = (cell + 0.5) / cells;
	vec2 local = fract(UV * cells) - 0.5;
	float bulb = 1.0 - smoothstep(bulb_size * 0.35, bulb_size * 0.5, length(local));
	vec3 col = texture(image, centre).rgb * tint.rgb;
	float scan = 0.85 + 0.15 * sin(UV.y * 40.0 - TIME * 3.0);
	float flicker = 0.94 + 0.06 * sin(TIME * 17.0) * sin(TIME * 5.3);
	ALBEDO = vec3(0.0);
	EMISSION = col * bulb * brightness * scan * flicker + col * 0.06;
}
