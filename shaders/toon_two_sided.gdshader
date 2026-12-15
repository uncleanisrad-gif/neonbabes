shader_type spatial;
// Same as toon.gdshader but drawn from both sides (skirts, capes, hair sheets).
render_mode cull_disabled;

uniform vec4 albedo : source_color = vec4(1.0);
uniform sampler2D albedo_texture : source_color, filter_linear_mipmap, hint_default_white;
uniform vec4 shade_tint : source_color = vec4(0.62, 0.58, 0.78, 1.0);
uniform float band_softness = 0.03;
uniform vec4 rim_color : source_color = vec4(1.0, 1.0, 1.0, 1.0);
uniform float rim_strength = 0.35;
uniform float rim_width = 0.3;

void fragment() {
	ALBEDO = albedo.rgb * texture(albedo_texture, UV).rgb;
	vec3 n = FRONT_FACING ? NORMAL : -NORMAL;
	NORMAL = n;
	float fresnel = 1.0 - clamp(dot(n, VIEW), 0.0, 1.0);
	float rim = smoothstep(1.0 - rim_width, 1.0 - rim_width + 0.05, fresnel);
	EMISSION = rim_color.rgb * rim * rim_strength * ALBEDO;
}

void light() {
	float ndl = dot(NORMAL, LIGHT);
	float lit = smoothstep(-band_softness, band_softness, ndl) * ATTENUATION;
	// Only the main (directional) light fills the dark side with the shade tint;
	// point lights such as neon signs light only what faces them.
	vec3 band = LIGHT_IS_DIRECTIONAL ? mix(shade_tint.rgb, vec3(1.0), lit) : vec3(lit);
	DIFFUSE_LIGHT += band * LIGHT_COLOR / PI;
}
