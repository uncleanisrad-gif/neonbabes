extends SceneTree
## ToonMaterials keeps normal maps and emission, toon-shades alpha cut-outs with their threshold and leaves
## blended materials as imported (Astra review).
func _init():
	var bad := 0
	for p in ["res://shaders/toon.gdshader", "res://shaders/toon_two_sided.gdshader"]:
		var sh: Shader = load(p)
		var names := []
		for u in sh.get_shader_uniform_list(): names.append(u.name)
		var ok := sh != null and "normal_texture" in names and "emission_energy" in names
		print(p, " uniforms_ok=", ok)
		if not ok: bad += 1
	var m := StandardMaterial3D.new()
	m.emission_enabled = true; m.emission = Color(1, 0.2, 0.6); m.emission_energy_multiplier = 3.0
	var mesh := BoxMesh.new(); mesh.surface_set_material(0, m)
	var mi := MeshInstance3D.new(); mi.mesh = mesh
	var root := Node3D.new(); root.add_child(mi)
	ToonMaterials.apply(root)
	var out := mi.get_surface_override_material(0) as ShaderMaterial
	var e = out.get_shader_parameter("emission_energy")
	print("emission carried: ", e)
	if e != 3.0: bad += 1
	var c := StandardMaterial3D.new(); c.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
	c.alpha_scissor_threshold = 0.4
	mesh.surface_set_material(0, c); ToonMaterials.apply(root)
	var co := mi.get_surface_override_material(0) as ShaderMaterial
	var thr = co.get_shader_parameter("alpha_scissor_threshold") if co else null
	print("cut-out toon threshold: ", thr, " outline: ", co.next_pass if co else null)
	if co == null or not is_equal_approx(thr, 0.4) or co.next_pass != null: bad += 1
	var t := StandardMaterial3D.new(); t.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mesh.surface_set_material(0, t); ToonMaterials.apply(root)
	print("blended kept: ", mi.get_surface_override_material(0) == t)
	if mi.get_surface_override_material(0) != t: bad += 1
	root.free()
	print(bad, " failure(s)")
	quit(bad)
