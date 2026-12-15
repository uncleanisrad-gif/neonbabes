extends SceneTree
## Headless check that the moveset fits the level layout.
## Run: godot --headless -s res://tests/jump_metrics.gd

var main: Node
var player: Player
const ARENA := Vector3(200, 0, 0)


func _initialize() -> void:
	main = load("res://scenes/main.tscn").instantiate()
	root.add_child(main)
	_run.call_deferred()


func _release_all() -> void:
	for a in ["jump", "spin", "crouch", "special", "move_forward"]:
		Input.action_release(a)


func _frames(n: int) -> void:
	for i in n:
		await physics_frame


func _reset(char_index := 0) -> void:
	_release_all()
	player.set_character(char_index)
	player.respawn(ARENA + Vector3(0, 0.1, 0))
	await _frames(20)


## Track the jump until the player falls back below `floor_y`.
## Returns [max height, forward distance where y >= target_y on the way down].
func _track(target_y: float) -> Array:
	var start := player.global_position
	var max_h := 0.0
	var reach := 0.0
	for i in 600:
		await physics_frame
		var p := player.global_position
		max_h = maxf(max_h, p.y - start.y)
		if p.y - start.y >= target_y:
			reach = maxf(reach, start.z - p.z)
		if i > 5 and player.is_on_floor():
			break
	_release_all()
	return [max_h, reach]


func _run() -> void:
	player = main.player
	var arena := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(20, 1, 400)
	shape.shape = box
	arena.add_child(shape)
	arena.position = ARENA + Vector3(0, -0.5, -150)
	root.add_child(arena)
	await _frames(5)

	# 1. standing jump, held
	await _reset()
	Input.action_press("jump")
	print("jump height: %.2f" % (await _track(99))[0])

	# 2. jump + double at apex
	await _reset()
	Input.action_press("jump")
	_double_at_apex()
	print("jump+double height: %.2f" % (await _track(99))[0])

	# 3. crouch high jump + double  (ledge needs 4.4)
	await _reset()
	Input.action_press("crouch")
	await _frames(10)
	Input.action_press("jump")
	_double_at_apex()
	print("high jump+double height: %.2f  (ledge 4.4)" % (await _track(99))[0])

	# 4. running jump + double distance back to takeoff height (pit 2 is 11 wide)
	await _reset()
	Input.action_press("move_forward")
	await _frames(60)
	Input.action_press("jump")
	_double_at_apex()
	print("running jump+double distance: %.2f  (pit 11)" % (await _track(0.0))[1])

	# 5. slide jump + double
	await _reset()
	Input.action_press("move_forward")
	await _frames(60)
	Input.action_press("crouch")
	await _frames(6)
	Input.action_release("crouch")
	Input.action_press("jump")
	_double_at_apex()
	var r: Array = await _track(0.0)
	print("long jump+double distance: %.2f  (pit 11)" % r[1])

	# 6. bonus platform: from y 4.4, needs to land 2.1 higher, 14 ahead
	for c in [[0, "slide-jump only"], [0, "Aiko glide"], [1, "Rin dash"]]:
		await _reset(c[0])
		Input.action_press("move_forward")
		await _frames(60)
		Input.action_press("crouch")
		await _frames(6)
		Input.action_release("crouch")
		Input.action_press("jump")
		_double_at_apex(c[1] != "slide-jump only", c[1] == "Rin dash")
		print("%s reach at +2.1 high: %.2f  (needs 12.5)" % [c[1], (await _track(2.1))[1]])

	quit()


func _double_at_apex(special := false, dash := false) -> void:
	while player.velocity.y < 1.0:
		await physics_frame
	while player.velocity.y > 0.5:
		await physics_frame
	Input.action_release("jump")
	await physics_frame
	Input.action_press("jump")
	await _frames(2)
	if not special:
		return
	while player.velocity.y > -1.0:
		await physics_frame
	Input.action_press("special")
	if dash:
		await _frames(2)
		Input.action_release("special")
