class_name Crate
extends StaticBody3D
## Placeholder crate set. Final art and names come later.
##   BASIC      breaks on spin, stomp or slam; gives shards
##   BOUNCE     springs you high when stomped; spin breaks it
##   CHECKPOINT breaks into a respawn point
##   EXPLOSIVE  stomp lights a 3 s fuse; spin or slam blows it now (hurts you!)
##   STEEL      unbreakable, except by Mei's power slam

enum Type { BASIC, BOUNCE, CHECKPOINT, EXPLOSIVE, STEEL }

const COLORS := {
	Type.BASIC: Color(0.78, 0.55, 0.3),
	Type.BOUNCE: Color(0.45, 0.85, 0.4),
	Type.CHECKPOINT: Color(0.35, 0.75, 0.95),
	Type.EXPLOSIVE: Color(0.9, 0.2, 0.15),
	Type.STEEL: Color(0.6, 0.62, 0.68),
}
const LABELS := {Type.BOUNCE: "^", Type.CHECKPOINT: "C", Type.EXPLOSIVE: "!", Type.STEEL: ""}
const EXPLOSION_RADIUS := 2.6

@export var type: Type = Type.BASIC

var broken := false
var _material: StandardMaterial3D
var _fuse_label: Label3D
var _bounces := 0


func _ready() -> void:
	add_to_group("crate")
	if type != Type.STEEL:
		add_to_group("spinnable")

	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3.ONE
	shape.shape = box
	shape.position.y = 0.5
	add_child(shape)

	var mesh := MeshInstance3D.new()
	var box_mesh := BoxMesh.new()
	box_mesh.size = Vector3(0.96, 0.96, 0.96)
	mesh.mesh = box_mesh
	mesh.position.y = 0.5
	_material = StandardMaterial3D.new()
	_material.albedo_color = COLORS[type]
	_material.diffuse_mode = BaseMaterial3D.DIFFUSE_TOON
	mesh.material_override = _material
	add_child(mesh)

	if LABELS.get(type, "") != "":
		var label := Label3D.new()
		label.text = LABELS[type]
		label.font_size = 96
		label.outline_size = 16
		label.position = Vector3(0.0, 0.5, 0.49)
		add_child(label)


func on_spun(_player: Player) -> void:
	match type:
		Type.EXPLOSIVE:
			explode()
		Type.STEEL:
			pass
		_:
			smash()


func on_stomped(player: Player) -> void:
	match type:
		Type.BASIC, Type.CHECKPOINT:
			smash()
			player.bounce(9.0)
		Type.BOUNCE:
			player.bounce(17.0)
			_bounces += 1
			_call_game("add_shards", 1)
			if _bounces >= 5:
				smash()
		Type.EXPLOSIVE:
			player.bounce(9.0)
			_light_fuse()
		Type.STEEL:
			pass


## Called when a body slam lands nearby. Returns nothing; check `broken` if needed.
func on_slammed(_player: Player, power: bool) -> void:
	match type:
		Type.EXPLOSIVE:
			explode()
		Type.STEEL:
			if power:
				smash()
		_:
			smash()


func on_exploded() -> void:
	if type == Type.EXPLOSIVE:
		get_tree().create_timer(0.12).timeout.connect(explode)
	elif type != Type.STEEL:
		smash()


func smash() -> void:
	if broken:
		return
	broken = true
	collision_layer = 0
	remove_from_group("spinnable")
	remove_from_group("crate")
	match type:
		Type.BASIC:
			_call_game("add_shards", 2)
		Type.CHECKPOINT:
			_call_game("set_checkpoint", global_position + Vector3(0.0, 0.2, 0.0))
	_call_game("on_crate_broken", self)
	_spawn_debris()
	queue_free()


func explode() -> void:
	if broken:
		return
	broken = true
	collision_layer = 0
	remove_from_group("spinnable")
	remove_from_group("crate")
	_call_game("on_crate_broken", self)
	_call_game("rumble", 0.6, 1.0, 0.3)
	var center := global_position + Vector3(0.0, 0.5, 0.0)
	for crate in get_tree().get_nodes_in_group("crate"):
		if crate.global_position.distance_to(global_position) < EXPLOSION_RADIUS:
			crate.on_exploded()
	for enemy in get_tree().get_nodes_in_group("enemy"):
		if enemy.global_position.distance_to(center) < EXPLOSION_RADIUS:
			enemy.defeat()
	for player in get_tree().get_nodes_in_group("player"):
		if (player.global_position + Vector3(0.0, 0.8, 0.0)).distance_to(center) < EXPLOSION_RADIUS:
			player.die()
	_spawn_flash(center)
	queue_free()


func _light_fuse() -> void:
	if _fuse_label != null:
		return
	_fuse_label = Label3D.new()
	_fuse_label.font_size = 128
	_fuse_label.outline_size = 24
	_fuse_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_fuse_label.position.y = 1.6
	add_child(_fuse_label)
	for n in [3, 2, 1]:
		if broken:
			return
		_fuse_label.text = str(n)
		_material.albedo_color = Color.WHITE
		await get_tree().create_timer(0.15).timeout
		if broken:
			return
		_material.albedo_color = COLORS[type]
		await get_tree().create_timer(0.85).timeout
	explode()


func _call_game(method: StringName, arg1 = null, arg2 = null, arg3 = null) -> void:
	var args := [arg1, arg2, arg3].filter(func(a): return a != null)
	get_tree().callv("call_group", ["game", method] + args)


func _spawn_debris() -> void:
	var root := get_parent()
	for i in 6:
		var piece := MeshInstance3D.new()
		var m := BoxMesh.new()
		m.size = Vector3.ONE * 0.3
		piece.mesh = m
		piece.material_override = _material
		root.add_child(piece)
		piece.global_position = global_position + Vector3(0.0, 0.5, 0.0)
		var dir := Vector3(randf_range(-1, 1), randf_range(0.5, 1.5), randf_range(-1, 1))
		var tween := piece.create_tween().set_parallel()
		tween.tween_property(piece, "position", piece.position + dir * 1.5, 0.35).set_ease(Tween.EASE_OUT)
		tween.tween_property(piece, "scale", Vector3.ZERO, 0.35)
		tween.chain().tween_callback(piece.queue_free)


func _spawn_flash(center: Vector3) -> void:
	var flash := MeshInstance3D.new()
	var sphere := SphereMesh.new()
	sphere.radius = 0.5
	sphere.height = 1.0
	flash.mesh = sphere
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(1.0, 0.7, 0.2, 0.8)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	flash.material_override = mat
	get_parent().add_child(flash)
	flash.global_position = center
	var tween := flash.create_tween().set_parallel()
	tween.tween_property(flash, "scale", Vector3.ONE * EXPLOSION_RADIUS * 2.0, 0.25)
	tween.tween_property(mat, "albedo_color:a", 0.0, 0.3)
	tween.chain().tween_callback(flash.queue_free)
