extends SceneTree
## Headless GLTFDocument check: no import cache, display, screenshots or OCR.
## godot --headless -s tests/asset_check.gd -- report.json absolute.glb category

const REQUIRED_ANIMATIONS := ["idle", "run", "jump", "fall", "spin"]

func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 3 or args[2] not in ["prop", "environment", "character"]:
		printerr("Expected: report.json asset.glb prop|environment|character")
		quit(2)
		return
	var report := {"asset": args[1], "category": args[2], "ok": false, "errors": [], "art_quality": "not_evaluated"}
	var state := GLTFState.new()
	var doc := GLTFDocument.new()
	var code := doc.append_from_file(args[1], state)
	var scene: Node3D = null
	if code != OK:
		report.errors.append("GLB load failed: %s" % code)
	else:
		scene = doc.generate_scene(state)
		if scene == null:
			report.errors.append("GLB produced no scene")
		else:
			root.add_child(scene)
			inspect(scene, args[2], report)
	if scene != null:
		scene.queue_free()
		await process_frame
	report.ok = report.errors.is_empty()
	report.engine = Engine.get_version_info().string
	var file := FileAccess.open(args[0], FileAccess.WRITE)
	if file == null:
		printerr("Unable to write report")
		quit(2)
		return
	file.store_string(JSON.stringify(report, "  "))
	file.close()
	print(JSON.stringify(report))
	quit(0 if report.ok else 1)

func inspect(scene: Node3D, category: String, report: Dictionary) -> void:
	var meshes := scene.find_children("*", "MeshInstance3D", true, false)
	if scene is MeshInstance3D:
		meshes.push_front(scene)
	report.meshes = meshes.size()
	report.triangles = 0
	if meshes.is_empty():
		report.errors.append("No meshes")
	for mi in meshes:
		if mi.mesh == null:
			report.errors.append("Null mesh")
			continue
		for s in mi.mesh.get_surface_count():
			var arrays = mi.mesh.surface_get_arrays(s)
			var indices = arrays[Mesh.ARRAY_INDEX]
			var vertices = arrays[Mesh.ARRAY_VERTEX]
			report.triangles += int((indices.size() if indices != null and not indices.is_empty() else vertices.size()) / 3)
			if mi.get_active_material(s) == null:
				report.errors.append("Missing surface material: " + mi.name)
			if category == "character" and (arrays[Mesh.ARRAY_BONES] == null or arrays[Mesh.ARRAY_WEIGHTS] == null):
				report.errors.append("Character surface missing skin data: " + mi.name)
		if category == "character":
			if mi.skin == null or mi.get_node_or_null(mi.skeleton) == null:
				report.errors.append("Character mesh lacks bound skin/skeleton: " + mi.name)
		else:
			var shape: Shape3D = mi.mesh.create_trimesh_shape() if category == "environment" else mi.mesh.create_convex_shape()
			if shape == null:
				report.errors.append("Collision generation failed: " + mi.name)
	if category == "character":
		var skeletons := scene.find_children("*", "Skeleton3D", true, false)
		if skeletons.is_empty() or skeletons[0].get_bone_count() == 0:
			report.errors.append("No populated Skeleton3D")
		var players := scene.find_children("*", "AnimationPlayer", true, false)
		var clips := {}
		for player in players:
			for clip in player.get_animation_list():
				var anim: Animation = player.get_animation(clip)
				if anim.length > 0 and anim.get_track_count() > 0:
					clips[clip] = true
		report.animations = clips.keys()
		for required in REQUIRED_ANIMATIONS:
			if not clips.has(required):
				report.errors.append("Missing playable animation: " + required)
