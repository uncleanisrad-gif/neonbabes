shader_type spatial;
// Inverted-hull outline: draws the back faces pushed out along the normal.
render_mode unshaded, cull_front;

uniform vec4 outline_color : source_color = vec4(0.09, 0.07, 0.12, 1.0);
uniform float thickness = 0.004;

void vertex() {
	VERTEX += NORMAL * thickness;
}

void fragment() {
	ALBEDO = outline_color.rgb;
}
