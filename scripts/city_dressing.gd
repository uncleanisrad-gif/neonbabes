class_name CityDressing
## Lines the greybox corridor with generated city pieces: facades on both
## sides, props on the pavement, neon light pools and rain. Purely visual.

const FACADE := "res://assets/environment/facade_module.glb"
const VENDING := "res://assets/props/vending_machine.glb"
const BARRIER := "res://assets/environment/road_barrier.glb"
const NEON := [Color(1.0, 0.2, 0.65), Color(0.15, 0.9, 1.0), Color(1.0, 0.7, 0.2), Color(0.6, 0.35, 1.0)]


static func build(parent: Node3D, z_from: float, z_to: float, street_half_width := 5.5) -> void:
	var facade: PackedScene = load(FACADE) if ResourceLoader.exists(FACADE) else null
	var vending: PackedScene = load(VENDING) if ResourceLoader.exists(VENDING) else null
	var barrier: PackedScene = load(BARRIER) if ResourceLoader.exists(BARRIER) else null
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	var i := 0
	var z := z_from
	while z > z_to:
		for side in [-1, 1]:
			if facade:
				var f: Node3D = facade.instantiate()
				f.position = Vector3(side * street_half_width, -2.0, z - 2.0)
				f.rotation.y = -side * PI / 2.0  # face the street
				f.scale = Vector3.ONE * 1.4
				_toon(f)
				parent.add_child(f)
			if i % 3 == 0:
				var l := OmniLight3D.new()
				l.light_color = NEON[(i + (1 if side > 0 else 0)) % NEON.size()]
				l.light_energy = 2.5
				l.omni_range = 7.0
				l.position = Vector3(side * (street_half_width - 1.0), 2.5, z - 2.0)
				parent.add_child(l)
		if vending and i % 4 == 1:
			var v: Node3D = vending.instantiate()
			var side := -1 if rng.randf() < 0.5 else 1
			v.position = Vector3(side * (street_half_width - 0.6), -2.0, z - 1.0)
			v.rotation.y = -side * PI / 2.0
			_toon(v)
			parent.add_child(v)
		if barrier and i % 5 == 3:
			var b: Node3D = barrier.instantiate()
			b.position = Vector3(rng.randf_range(-4.5, -3.8), -2.0, z - 3.0)
			b.rotation.y = rng.randf_range(-0.4, 0.4)
			parent.add_child(b)
		z -= 5.6
		i += 1


static func _toon(node: Node) -> void:
	ToonMaterials.apply(node, 0.01)


static func rain(follow: Node3D) -> GPUParticles3D:
	var p := GPUParticles3D.new()
	p.amount = 1500
	p.lifetime = 1.2
	p.visibility_aabb = AABB(Vector3(-15, -20, -15), Vector3(30, 40, 30))
	var mat := ParticleProcessMaterial.new()
	mat.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	mat.emission_box_extents = Vector3(12, 0.5, 12)
	mat.direction = Vector3(0.1, -1, 0)
	mat.spread = 3.0
	mat.initial_velocity_min = 18.0
	mat.initial_velocity_max = 22.0
	mat.gravity = Vector3.ZERO
	p.process_material = mat
	var mesh := QuadMesh.new()
	mesh.size = Vector2(0.015, 0.5)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color(0.7, 0.8, 1.0, 0.35)
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.billboard_mode = BaseMaterial3D.BILLBOARD_FIXED_Y
	mesh.material = m
	p.draw_pass_1 = mesh
	p.position = Vector3(0, 10, -6)
	follow.add_child(p)
	return p
