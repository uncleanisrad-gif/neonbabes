extends SceneTree

var meshes := 0
var surfaces := 0
var missing_materials := 0
var collision_shapes := 0

func visit(node: Node) -> void:
    if node is MeshInstance3D and node.mesh != null:
        meshes += 1
        surfaces += node.mesh.get_surface_count()
        for i in range(node.mesh.get_surface_count()):
            if node.get_active_material(i) == null:
                missing_materials += 1
        var shape = node.mesh.create_convex_shape()
        if shape != null:
            collision_shapes += 1
    for child in node.get_children():
        visit(child)

func _initialize() -> void:
    var args = OS.get_cmdline_user_args()
    if args.size() != 2:
        printerr("Usage: -- asset.glb engine.json")
        quit(2)
        return
    var document = GLTFDocument.new()
    var state = GLTFState.new()
    var err = document.append_from_file(args[0], state)
    var scene = null
    if err == OK:
        scene = document.generate_scene(state)
        if scene != null:
            visit(scene)
    var passed = err == OK and meshes > 0 and surfaces > 0 and missing_materials == 0 and collision_shapes == meshes
    var report = {
        "passed": passed, "import_error": err, "meshes": meshes,
        "surfaces": surfaces, "missing_materials": missing_materials,
        "convex_collision_shapes": collision_shapes,
        "godot_version": Engine.get_version_info(),
        "note": "Load/material/collision smoke check only; no art-quality or gameplay assertion."
    }
    var file = FileAccess.open(args[1], FileAccess.WRITE)
    if file == null:
        printerr("Cannot write engine report")
        quit(2)
        return
    file.store_string(JSON.stringify(report, "  "))
    file.close()
    if scene != null:
        scene.free()
    print(JSON.stringify(report))
    quit(0 if passed else 1)
