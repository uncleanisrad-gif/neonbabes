extends SceneTree
## Renders a character model sheet with the game's toon shading.
## xvfb-run godot --rendering-driver opengl3 -s res://tests/render_character.gd -- <model.glb> <out_dir>

var vp: SubViewport
var cam: Camera3D


func _initialize() -> void:
	_run.call_deferred()


func _shot(size: Vector2i, pos: Vector3, look: Vector3, fov: float) -> Image:
	vp.size = size
	cam.fov = fov
	cam.position = pos
	cam.look_at(look)
	for i in 8:
		await process_frame
	return vp.get_texture().get_image()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var model: Node3D = load(args[0]).instantiate()
	var out := args[1]

	vp = SubViewport.new()
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	vp.msaa_3d = Viewport.MSAA_4X
	vp.own_world_3d = true
	root.add_child(vp)
	var world := Node3D.new()
	vp.add_child(world)
	world.add_child(model)
	ToonMaterials.apply(model)
	cam = Camera3D.new()
	world.add_child(cam)

	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	var we := WorldEnvironment.new()
	we.environment = env
	world.add_child(we)
	var sun := DirectionalLight3D.new()
	world.add_child(sun)

	var floor := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(6, 6)
	floor.mesh = plane
	var floor_mat := StandardMaterial3D.new()
	floor.material_override = floor_mat
	world.add_child(floor)

	# --- Neutral studio light: judge the model itself.
	env.background_color = Color(0.82, 0.84, 0.9)
	env.ambient_light_color = Color(0.75, 0.75, 0.85)
	env.ambient_light_energy = 0.45
	sun.rotation_degrees = Vector3(-35, 30, 0)
	sun.light_energy = 1.0
	floor_mat.albedo_color = Color(0.7, 0.72, 0.78)

	var sheet := Image.create(1920, 720, false, Image.FORMAT_RGBA8)
	var views := [Vector3(0, 0, 1), Vector3(0.75, 0, 0.75), Vector3(1, 0, 0), Vector3(0, 0, -1)]
	for i in views.size():
		var dir: Vector3 = views[i].normalized()
		var img: Image = await _shot(Vector2i(480, 720), Vector3(0, 0.95, 0) + dir * 5.2 + Vector3(0, 0.15, 0), Vector3(0, 0.93, 0), 22.0)
		img.convert(Image.FORMAT_RGBA8)
		sheet.blit_rect(img, Rect2i(0, 0, 480, 720), Vector2i(i * 480, 0))
	sheet.save_png(out + "/mei_turnaround.png")

	var face: Image = await _shot(Vector2i(720, 720), Vector3(0.35, 1.68, 1.25), Vector3(0, 1.62, 0), 22.0)
	face.save_png(out + "/mei_face.png")

	# --- Neon night mood test: dark, cool key light, magenta and cyan rims.
	env.background_color = Color(0.02, 0.02, 0.05)
	env.ambient_light_color = Color(0.25, 0.3, 0.5)
	env.ambient_light_energy = 0.35
	env.glow_enabled = true
	sun.light_color = Color(0.55, 0.6, 1.0)
	sun.light_energy = 0.6
	floor_mat.albedo_color = Color(0.05, 0.05, 0.08)
	floor_mat.metallic = 0.6
	floor_mat.roughness = 0.15
	for spec in [[Vector3(-1.3, 1.6, -0.9), Color(1.0, 0.2, 0.7)], [Vector3(1.3, 1.2, -0.9), Color(0.1, 0.9, 1.0)]]:
		var l := OmniLight3D.new()
		l.position = spec[0]
		l.light_color = spec[1]
		l.light_energy = 2.0
		l.omni_range = 4.0
		world.add_child(l)
	for node in model.find_children("*", "MeshInstance3D", true, false):
		for i in node.mesh.get_surface_count():
			var m: ShaderMaterial = node.get_surface_override_material(i)
			m.set_shader_parameter("rim_strength", 0.8)
	var neon: Image = await _shot(Vector2i(720, 720), Vector3(1.2, 1.1, 3.6), Vector3(0, 0.95, 0), 30.0)
	neon.save_png(out + "/mei_neon.png")
	quit()
