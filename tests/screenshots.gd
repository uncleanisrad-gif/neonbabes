extends SceneTree
## Saves screenshots at a few points in the level. Needs a display (xvfb works):
## xvfb-run godot --rendering-driver opengl3 -s res://tests/screenshots.gd -- <out_dir>

func _initialize() -> void:
	var main: Node = load("res://scenes/main.tscn").instantiate()
	root.add_child(main)
	_run.call_deferred(main)


func _run(main: Node) -> void:
	var out: String = OS.get_cmdline_user_args()[0] if OS.get_cmdline_user_args().size() > 0 else "user://"
	var shots := [["start", Vector3(0, 0.1, -2), 0], ["ledge", Vector3(0, 0.1, -38), 1], ["walkway", Vector3(0, 4.5, -73), 2], ["bonus", Vector3(0, 4.5, -88), 0]]
	for s in shots:
		main.player.respawn(s[1])
		main.player.set_character(s[2])
		main.camera.snap()
		for i in 30:
			await process_frame
		root.get_viewport().get_texture().get_image().save_png("%s/%s.png" % [out, s[0]])
	quit()
