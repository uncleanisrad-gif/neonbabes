extends SceneTree
## Engine-side asset check: load each imported GLB, build collision, check the
## skeleton, render a toon-shaded thumbnail and write a JSON report.
## xvfb-run godot --rendering-driver opengl3 -s res://tests/asset_check.gd -- <out_dir> res://a.glb:prop res://b.glb:environment ...

var vp: SubViewport
var cam: Camera3D
var world: Node3D


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var out: String = args[0]
	if OS.get_environment("POSE_ANIM") != "":
		pose_anim = OS.get_environment("POSE_ANIM")
		pose_time = float(OS.get_environment("POSE_TIME"))
	vp = SubViewport.new()
	vp.size = Vector2i(512, 512)
	vp.own_world_3d = true
	vp.msaa_3d = Viewport.MSAA_4X
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(vp)
	world = Node3D.new()
	vp.add_child(world)
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.09, 0.09, 0.14)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.5, 0.55, 0.75)
	env.ambient_light_energy = 0.5
	env.glow_enabled = true
	var we := WorldEnvironment.new()
	we.environment = env
	world.add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-40, 35, 0)
	world.add_child(sun)
	cam = Camera3D.new()
	world.add_child(cam)

	var results := []
	for item in args.slice(1):
		var parts: PackedStringArray = item.rsplit(":", true, 1)
		results.append(await _check(parts[0], parts[1], out))
	var f := FileAccess.open(out + "/godot_report.json", FileAccess.WRITE)
	f.store_string(JSON.stringify(results, " "))
	print(JSON.stringify(results))
	quit()


var pose_anim := "run"
var pose_time := 0.15


func _check(path: String, category: String, out: String) -> Dictionary:
	var r := {"asset": path, "category": category, "ok": false, "errors": []}
	var t0 := Time.get_ticks_msec()
	var scene: PackedScene = load(path)
	if scene == null:
		r.errors.append("failed to load (not imported?)")
		return r
	var node: Node3D = scene.instantiate()
	r.load_ms = Time.get_ticks_msec() - t0
	world.add_child(node)

	var aabb := AABB()
	var first := true
	var tris := 0
	var meshes := node.find_children("*", "MeshInstance3D", true, false)
	for mi in meshes:
		var m: Mesh = mi.mesh
		for s in m.get_surface_count():
			var arr := m.surface_get_arrays(s)
			var idx = arr[Mesh.ARRAY_INDEX]
			tris += (idx.size() if idx != null else arr[Mesh.ARRAY_VERTEX].size()) / 3
		var box: AABB = mi.global_transform * mi.get_aabb()
		aabb = box if first else aabb.merge(box)
		first = false
	r.triangles = tris
	r.size_m = [snappedf(aabb.size.x, 0.01), snappedf(aabb.size.y, 0.01), snappedf(aabb.size.z, 0.01)]
	if meshes.is_empty():
		r.errors.append("no meshes")

	# Collision: trimesh for level geometry, convex hull for props, capsule for characters.
	t0 = Time.get_ticks_msec()
	match category:
		"environment":
			for mi in meshes:
				var shape: Shape3D = mi.mesh.create_trimesh_shape()
				if shape == null:
					r.errors.append("trimesh collision failed")
		"prop":
			var shape: Shape3D = meshes[0].mesh.create_convex_shape(true, true) if meshes.size() == 1 else null
			if meshes.size() > 1:
				for mi in meshes:
					if mi.mesh.create_convex_shape(true, true) == null:
						r.errors.append("convex collision failed")
			elif shape == null:
				r.errors.append("convex collision failed")
		"character":
			var skel := node.find_children("*", "Skeleton3D", true, false)
			if skel.is_empty():
				r.errors.append("no Skeleton3D")
			else:
				r.bones = skel[0].get_bone_count()
			var players := node.find_children("*", "AnimationPlayer", true, false)
			r.animations = players[0].get_animation_list() if players else []
			if players and players[0].has_animation(pose_anim):
				players[0].play(pose_anim)
				players[0].seek(pose_time, true)
	r.collision_ms = Time.get_ticks_msec() - t0

	# Toon thumbnail, 3/4 view framed to the bounds.
	ToonMaterials.apply(node, 0.004 * maxf(aabb.size.length() / 2.0, 1.0))
	var c := aabb.get_center()
	var radius := aabb.size.length() * 0.5
	cam.fov = 35.0
	cam.position = c + Vector3(0.7, 0.35, 1.0).normalized() * radius / tan(deg_to_rad(cam.fov / 2.0)) * 1.05
	cam.look_at(c)
	for i in 6:
		await process_frame
	var name := path.get_file().get_basename() + ("_" + OS.get_environment("SHOT_SUFFIX") if OS.get_environment("SHOT_SUFFIX") != "" else "")
	vp.get_texture().get_image().save_png("%s/%s.png" % [out, name])
	r.thumbnail = "%s/%s.png" % [out, name]
	node.queue_free()
	await process_frame
	r.ok = r.errors.is_empty()
	return r
