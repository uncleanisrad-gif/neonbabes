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
// Characters: neon point lights tint instead of blowing out light clothing (owner, 2026-12-16).
uniform float point_light_scale = 1.0;
// 1 = rim tinted by the surface colour (old look); lower keeps dark-clothed characters readable at night.
uniform float rim_albedo_mix = 1.0;
uniform float point_light_cap = 4.0;
// Channels carried over from the imported material (Astra review, 2026-12-16): before, normal maps and
// glow were dropped, so baked detail and neon signs went flat. Defaults are neutral (flat normal, no glow).
uniform sampler2D normal_texture : hint_normal, filter_linear_mipmap;
uniform float normal_strength = 1.0;
uniform vec4 emission_color : source_color = vec4(0.0, 0.0, 0.0, 1.0);
uniform sampler2D emission_texture : source_color, filter_linear_mipmap, hint_default_white;
uniform float emission_energy = 1.0;
// Cut-out (alpha scissor) materials such as VRoid clothing edges, lashes and hair tips. 0 keeps every pixel.
uniform float alpha_scissor_threshold = 0.0;

void fragment() {
	vec4 tex = texture(albedo_texture, UV);
	ALBEDO = albedo.rgb * tex.rgb;
	ALPHA = albedo.a * tex.a;
	ALPHA_SCISSOR_THRESHOLD = alpha_scissor_threshold;
	vec3 n = FRONT_FACING ? NORMAL : -NORMAL;
	NORMAL = n;
	float fresnel = 1.0 - clamp(dot(n, VIEW), 0.0, 1.0);
	float rim = smoothstep(1.0 - rim_width, 1.0 - rim_width + 0.05, fresnel);
	NORMAL_MAP = texture(normal_texture, UV).rgb;
	NORMAL_MAP_DEPTH = normal_strength;
	EMISSION = rim_color.rgb * rim * rim_strength * mix(vec3(0.6), ALBEDO, rim_albedo_mix)
		+ emission_color.rgb * texture(emission_texture, UV).rgb * emission_energy;
}

void light() {
	float ndl = dot(NORMAL, LIGHT);
	float lit = smoothstep(-band_softness, band_softness, ndl) * ATTENUATION;
	// Only the main (directional) light fills the dark side with the shade tint;
	// point lights such as neon signs light only what faces them.
	if (LIGHT_IS_DIRECTIONAL) {
		DIFFUSE_LIGHT += mix(shade_tint.rgb, vec3(1.0), lit) * LIGHT_COLOR / PI;
	} else {
		DIFFUSE_LIGHT += min(vec3(lit) * LIGHT_COLOR * point_light_scale, vec3(point_light_cap)) / PI;
	}
}
