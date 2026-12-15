extends SceneTree
## Headless check of crate and enemy rules.
## Run: godot --headless -s res://tests/interactions.gd

var main: Node
var player: Player
var failures := 0
const ARENA := Vector3(300, 0, 0)


func _initialize() -> void:
	main = load("res://scenes/main.tscn").instantiate()
	root.add_child(main)
	_run.call_deferred()


func _frames(n: int) -> void:
	for i in n:
		await physics_frame


func _check(name: String, ok: bool) -> void:
	print(("PASS  " if ok else "FAIL  ") + name)
	if not ok:
		failures += 1


func _crate(type: Crate.Type, pos: Vector3) -> Crate:
	var c := Crate.new()
	c.type = type
	c.position = ARENA + pos
	main.level.add_child(c)
	return c


func _place(pos: Vector3, char_index := 0) -> void:
	for a in ["jump", "spin", "crouch", "special"]:
		Input.action_release(a)
	player.set_character(char_index)
	player.respawn(ARENA + pos)
	await _frames(2)


func _tap(action: String) -> void:
	Input.action_press(action)
	await _frames(2)
	Input.action_release(action)


func _run() -> void:
	player = main.player
	main.lives = 99
	var floor := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(40, 1, 40)
	shape.shape = box
	floor.add_child(shape)
	floor.position = ARENA + Vector3(0, -0.5, 0)
	main.level.add_child(floor)
	await _frames(5)

	var c := _crate(Crate.Type.BASIC, Vector3(1.0, 0, 0))
	await _place(Vector3(0, 0.05, 0))
	await _frames(10)
	await _tap("spin")
	await _frames(10)
	_check("spin breaks a basic crate", not is_instance_valid(c))

	c = _crate(Crate.Type.BASIC, Vector3(5, 0, 0))
	await _place(Vector3(5, 3, 0))
	await _frames(60)
	_check("landing on a basic crate breaks it", not is_instance_valid(c))

	c = _crate(Crate.Type.STEEL, Vector3(10, 0, 0))
	await _place(Vector3(10, 3, 0), 2)
	await _frames(5)
	await _tap("crouch")
	await _frames(60)
	_check("normal body slam does not break steel", is_instance_valid(c))
	Input.action_press("jump")
	await _frames(15)
	Input.action_release("jump")
	await _frames(15)
	await _tap("special")
	await _frames(60)
	_check("Mei's power slam breaks steel", not is_instance_valid(c))

	c = _crate(Crate.Type.EXPLOSIVE, Vector3(15.8, 0, 0))
	await _place(Vector3(15, 0.05, 0))
	await _frames(10)
	await _tap("spin")
	await _frames(5)
	_check("spinning an explosive crate hurts you", player.dead and not is_instance_valid(c))
	await _frames(150)

	var e := Enemy.new()
	e.position = ARENA + Vector3(-10, 0, 0)
	e.patrol_offset = Vector3.ZERO
	main.level.add_child(e)
	await _place(Vector3(-8.8, 0.05, 0))
	await _frames(5)
	await _tap("spin")
	await _frames(40)
	_check("spin defeats an enemy", (not is_instance_valid(e) or not e.is_in_group("enemy")) and not player.dead)

	e = Enemy.new()
	e.position = ARENA + Vector3(-15, 0, 0)
	e.patrol_offset = Vector3.ZERO
	main.level.add_child(e)
	await _place(Vector3(-14.2, 0.05, 0))
	await _frames(10)
	player.global_position = ARENA + Vector3(-14.7, 0.05, 0)
	await _frames(5)
	_check("walking into an enemy costs a life", player.dead)

	player._air_jumps_used = 1
	player._air_spin_used = true
	player._dash_used = true
	player._power_slam = true
	player._crouching = true
	player._jump_held_rising = true
	player._coyote = 0.1
	player.respawn(ARENA + Vector3(0, 5, 0))
	_check("airborne respawn clears spent abilities and stale movement state",
		player._air_jumps_used == 0 and not player._air_spin_used and not player._dash_used
		and not player._power_slam and not player._crouching and not player._jump_held_rising
		and player._coyote == 0.0 and not player._was_on_floor)

	print("%d failure(s)" % failures)
	quit(1 if failures else 0)
