class_name ToonMaterials
## Swaps imported (glTF) materials for the toon shader + outline, keeping each
## material's base colour, texture, normal map and emission. Alpha cut-outs keep their threshold (no outline);
## blended (see-through) materials are kept as imported.

const TOON := preload("res://shaders/toon.gdshader")
const TOON_TWO_SIDED := preload("res://shaders/toon_two_sided.gdshader")
const OUTLINE := preload("res://shaders/outline.gdshader")
const TWO_SIDED := ["Skirt", "Hair"]
const NO_OUTLINE: Array[String] = []


## point_light_scale/cap < defaults soften neon point lights on characters (light clothing blew out).
static func apply(root: Node, outline_thickness := 0.004, point_light_scale := 1.0, point_light_cap := 4.0, rim_albedo_mix := 1.0) -> void:
	for node in root.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			var src := mi.mesh.surface_get_material(i) as BaseMaterial3D
			var cutout := src != null and src.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
			if src and src.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED and not cutout:
				# See-through (blended) parts keep their imported material: the toon shader only does
				# alpha cut-outs (Astra review, 2026-12-16): better mixed shading than lost transparency.
				mi.set_surface_override_material(i, src)
				continue
			var name := src.resource_name if src else ""
			var mat := ShaderMaterial.new()
			# Two-sided by name (older assets) or because the imported material was double-sided (glTF
			# doubleSided, e.g. VRoid hair sheets and an open jacket's inside).
			var two_sided := name in TWO_SIDED or (src != null and src.cull_mode == BaseMaterial3D.CULL_DISABLED)
			mat.shader = TOON_TWO_SIDED if two_sided else TOON
			mat.set_shader_parameter("point_light_scale", point_light_scale)
			mat.set_shader_parameter("point_light_cap", point_light_cap)
			mat.set_shader_parameter("rim_albedo_mix", rim_albedo_mix)
			if src:
				mat.set_shader_parameter("albedo", src.albedo_color)
				if cutout:
					mat.set_shader_parameter("alpha_scissor_threshold", src.alpha_scissor_threshold)
				if src.albedo_texture:
					mat.set_shader_parameter("albedo_texture", src.albedo_texture)
				if src.normal_enabled and src.normal_texture:
					mat.set_shader_parameter("normal_texture", src.normal_texture)
					mat.set_shader_parameter("normal_strength", src.normal_scale)
				if src.emission_enabled:
					mat.set_shader_parameter("emission_color", src.emission)
					mat.set_shader_parameter("emission_energy", src.emission_energy_multiplier)
					if src.emission_texture:
						mat.set_shader_parameter("emission_texture", src.emission_texture)
			if name not in NO_OUTLINE and not cutout:  # an outline would trace the cut-out card, not the shape
				var outline := ShaderMaterial.new()
				outline.shader = OUTLINE
				outline.set_shader_parameter("thickness", outline_thickness)
				mat.next_pass = outline
			mi.set_surface_override_material(i, mat)
