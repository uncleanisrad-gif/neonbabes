class_name Pickup
extends Area3D
## A collectible. kind "shard" counts toward extra lives; "relic" is the
## optional per-level secret; "goal" ends the level.

@export var kind := "shard"

var _mesh: MeshInstance3D


func _ready() -> void:
	collision_layer = 0
	collision_mask = 2
	body_entered.connect(_on_body_entered)
	var shape := CollisionShape3D.new()
	var sphere := SphereShape3D.new()
	sphere.radius = 1.2 if kind == "goal" else 0.5
	shape.shape = sphere
	shape.position.y = 0.6
	add_child(shape)

	_mesh = MeshInstance3D.new()
	var mat := StandardMaterial3D.new()
	mat.diffuse_mode = BaseMaterial3D.DIFFUSE_TOON
	mat.emission_enabled = true
	match kind:
		"shard":
			var m := PrismMesh.new()
			m.size = Vector3(0.3, 0.45, 0.15)
			_mesh.mesh = m
			mat.albedo_color = Color(1.0, 0.85, 0.2)
			mat.emission = Color(0.4, 0.3, 0.0)
		"relic":
			var m := SphereMesh.new()
			m.radius = 0.35
			m.height = 0.7
			m.radial_segments = 6
			m.rings = 2
			_mesh.mesh = m
			mat.albedo_color = Color(0.3, 1.0, 0.9)
			mat.emission = Color(0.1, 0.5, 0.45)
		"goal":
			var m := TorusMesh.new()
			m.inner_radius = 0.8
			m.outer_radius = 1.1
			_mesh.mesh = m
			_mesh.rotation.x = PI / 2.0
			mat.albedo_color = Color(1.0, 1.0, 1.0)
			mat.emission = Color(0.6, 0.6, 0.9)
	_mesh.material_override = mat
	_mesh.position.y = 0.6
	add_child(_mesh)


func _process(delta: float) -> void:
	if kind != "goal":
		_mesh.rotate_y(delta * 3.0)


func _on_body_entered(body: Node3D) -> void:
	if not body is Player or body.dead:
		return
	match kind:
		"shard":
			get_tree().call_group("game", "add_shards", 1)
		"relic":
			get_tree().call_group("game", "collect_relic")
		"goal":
			get_tree().call_group("game", "level_clear")
			return
	queue_free()
