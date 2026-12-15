class_name Enemy
extends Area3D
## Placeholder patrolling enemy. Spin it, slam it or land on it to defeat it;
## touching it any other way costs a life.

@export var patrol_offset := Vector3(3.0, 0.0, 0.0)
@export var speed := 2.0

var _start: Vector3
var _t := 0.0
var _defeated := false


func _ready() -> void:
	add_to_group("enemy")
	add_to_group("spinnable")
	collision_layer = 0
	collision_mask = 2  # player
	_start = position

	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(0.9, 0.9, 0.9)
	shape.shape = box
	shape.position.y = 0.45
	add_child(shape)

	var mesh := MeshInstance3D.new()
	var m := PrismMesh.new()
	m.size = Vector3(0.9, 0.9, 0.9)
	mesh.mesh = m
	mesh.position.y = 0.45
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.55, 0.2, 0.75)
	mat.diffuse_mode = BaseMaterial3D.DIFFUSE_TOON
	mesh.material_override = mat
	add_child(mesh)


func _physics_process(delta: float) -> void:
	if _defeated:
		return
	_t += delta * speed / maxf(patrol_offset.length(), 0.01)
	position = _start + patrol_offset * (0.5 - 0.5 * cos(_t * PI))
	for body in get_overlapping_bodies():
		if body is Player and not body.dead:
			_touch(body)


func _touch(player: Player) -> void:
	if player.is_spinning() or player.is_slamming():
		defeat()
	elif player.velocity.y < 0.0 and player.global_position.y > global_position.y + 0.45:
		defeat()
		player.bounce(10.0)
	else:
		player.die()


func on_spun(_player: Player) -> void:
	defeat()


func defeat() -> void:
	if _defeated:
		return
	_defeated = true
	remove_from_group("spinnable")
	remove_from_group("enemy")
	set_deferred("monitoring", false)
	var tween := create_tween().set_parallel()
	tween.tween_property(self, "position", position + Vector3(0.0, 3.0, -4.0), 0.5)
	tween.tween_property(self, "rotation", Vector3(TAU * 2.0, 0.0, 0.0), 0.5)
	tween.tween_property(self, "scale", Vector3.ONE * 0.2, 0.5)
	tween.chain().tween_callback(queue_free)
