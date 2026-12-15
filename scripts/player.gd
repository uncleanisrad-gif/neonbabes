class_name Player
extends CharacterBody3D
## The playable heroine. One body, three swappable characters that share the full
## moveset and each add one special move (Y button, in the air).
##
## Moveset: run, jump (hold for height), double jump, spin, slide, slide-jump
## (long jump), crouch high-jump, body slam, plus each character's special.

signal died

const CHARACTERS := [
	{"name": "Aiko", "color": Color(0.95, 0.42, 0.62), "hair": Color(0.86, 0.82, 0.98), "special": "glide", "hint": "Glide: hold Y in the air"},
	{"name": "Rin", "color": Color(0.32, 0.62, 1.0), "hair": Color(1.0, 0.36, 0.72), "special": "dash", "hint": "Air dash: press Y in the air"},
	{"name": "Mei", "color": Color(1.0, 0.72, 0.22), "hair": Color(0.2, 0.17, 0.26), "special": "power_slam", "hint": "Power slam: press Y in the air (breaks steel)"},
]

@export_group("Run")
@export var run_speed := 8.0
@export var ground_accel := 80.0
@export var ground_decel := 70.0
@export var air_accel := 45.0
@export var air_decel := 12.0
@export var crouch_speed := 3.0

@export_group("Jump")
@export var gravity := 42.0
@export var max_fall_speed := 30.0
@export var jump_velocity := 13.0
@export var jump_cut := 0.45 ## Upward speed kept when jump is released early.
@export var double_jump_velocity := 11.5
@export var high_jump_velocity := 17.0
@export var coyote_time := 0.1
@export var jump_buffer_time := 0.12

@export_group("Slide")
@export var slide_time := 0.42
@export var slide_speed_start := 14.0
@export var slide_speed_end := 9.0
@export var long_jump_speed := 13.0

@export_group("Spin")
@export var spin_time := 0.45
@export var spin_cooldown := 0.6
@export var spin_radius := 1.4

@export_group("Body slam")
@export var slam_hang_time := 0.12
@export var slam_speed := 36.0
@export var slam_radius := 1.6
@export var power_slam_radius := 2.8

@export_group("Specials")
@export var glide_fall_speed := 2.5
@export var glide_speed := 9.0
@export var dash_speed := 22.0
@export var dash_time := 0.18

var character_index := 0
var dead := false
var facing := Vector3.FORWARD

var _coyote := 0.0
var _jump_buffer := 0.0
var _jump_held_rising := false
var _air_jumps_used := 0
var _air_spin_used := false
var _long_jump := false
var _spin_timer := 0.0
var _spin_cooldown_timer := 0.0
var _spun_targets: Array[Node] = []
var _slide_timer := 0.0
var _slide_dir := Vector3.ZERO
var _crouching := false
var _slamming := false
var _power_slam := false
var _slam_hang := 0.0
var _dash_timer := 0.0
var _dash_dir := Vector3.ZERO
var _dash_used := false
var _gliding := false
var _was_on_floor := true

const MODEL_PATH := "res://assets/characters/heroine_base.glb"

var _visual: Node3D
var _model: Node3D
var _anim: AnimationPlayer
var _hair_materials: Array[ShaderMaterial] = []
var _body_mesh: MeshInstance3D
var _material: StandardMaterial3D
var _shadow: MeshInstance3D
var _shadow_ray: RayCast3D


func _ready() -> void:
	add_to_group("player")
	collision_layer = 2
	collision_mask = 1
	floor_snap_length = 0.3
	_build_body()
	set_character(0)


# ---------------------------------------------------------------- public API

func set_character(index: int) -> void:
	character_index = wrapi(index, 0, CHARACTERS.size())
	_material.albedo_color = CHARACTERS[character_index].color
	for m in _hair_materials:
		m.set_shader_parameter("albedo", CHARACTERS[character_index].hair)
	_gliding = false


func character() -> Dictionary:
	return CHARACTERS[character_index]


func is_spinning() -> bool:
	return _spin_timer > 0.0


func is_slamming() -> bool:
	return _slamming


## Called by crates and enemies the player lands on.
func bounce(strength: float) -> void:
	var held := Input.is_action_pressed("jump")
	velocity.y = strength * (1.0 if held else 0.75)
	_jump_held_rising = false
	_air_jumps_used = 0
	_air_spin_used = false
	_dash_used = false
	_slamming = false
	_coyote = 0.0


func die() -> void:
	if dead:
		return
	dead = true
	velocity = Vector3.ZERO
	_visual.visible = false
	_shadow.visible = false
	died.emit()


func respawn(at: Vector3) -> void:
	global_position = at
	velocity = Vector3.ZERO
	facing = Vector3.FORWARD
	_slamming = false
	_slide_timer = 0.0
	_spin_timer = 0.0
	_spin_cooldown_timer = 0.0
	_jump_buffer = 0.0
	_slam_hang = 0.0
	_dash_timer = 0.0
	_long_jump = false
	_gliding = false
	dead = false
	# A respawn starts a fresh movement state, including airborne spawns.
	_coyote = 0.0
	_jump_held_rising = false
	_air_jumps_used = 0
	_air_spin_used = false
	_dash_used = false
	_crouching = false
	_power_slam = false
	_was_on_floor = false
	_spun_targets.clear()
	_scale_current = Vector3.ONE
	_yaw = 0.0
	_visual.visible = true
	_shadow.visible = true
	reset_physics_interpolation()


# ---------------------------------------------------------------- update

func _physics_process(delta: float) -> void:
	if dead:
		return

	if Input.is_action_just_pressed("swap_next"):
		set_character(character_index + 1)
	elif Input.is_action_just_pressed("swap_prev"):
		set_character(character_index - 1)

	var on_floor := is_on_floor()
	var move_dir := _input_direction()
	_tick_timers(delta)

	if on_floor:
		_coyote = coyote_time
		_air_jumps_used = 0
		_air_spin_used = false
		_dash_used = false
		_gliding = false
		if not _was_on_floor:
			_on_landed()
			on_floor = is_on_floor()  # a slam may have broken the floor
	else:
		_coyote -= delta

	if Input.is_action_just_pressed("jump"):
		_jump_buffer = jump_buffer_time
	else:
		_jump_buffer -= delta

	_handle_crouch_and_slide(on_floor)
	_handle_special(on_floor, move_dir)
	_handle_spin(on_floor)
	_handle_jump()
	_apply_movement(delta, on_floor, move_dir)

	var fall_speed := velocity.y
	_was_on_floor = on_floor
	move_and_slide()
	_check_stomps(fall_speed)
	_spin_hits()
	_update_visual(delta)
	_update_shadow()


func _tick_timers(delta: float) -> void:
	_spin_timer = maxf(_spin_timer - delta, 0.0)
	_spin_cooldown_timer = maxf(_spin_cooldown_timer - delta, 0.0)
	_slide_timer = maxf(_slide_timer - delta, 0.0)
	_dash_timer = maxf(_dash_timer - delta, 0.0)
	_slam_hang = maxf(_slam_hang - delta, 0.0)


func _input_direction() -> Vector3:
	var input := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return Vector3(input.x, 0.0, input.y)
	var right := cam.global_basis.x
	right.y = 0.0
	var forward := -cam.global_basis.z
	forward.y = 0.0
	var dir := right.normalized() * input.x + forward.normalized() * -input.y
	return dir.limit_length(1.0)


func _horizontal_speed() -> float:
	return Vector2(velocity.x, velocity.z).length()


func _handle_crouch_and_slide(on_floor: bool) -> void:
	var pressed := Input.is_action_just_pressed("crouch")
	if on_floor and pressed and _slide_timer <= 0.0 and _horizontal_speed() > run_speed * 0.5:
		_slide_timer = slide_time
		_slide_dir = Vector3(velocity.x, 0.0, velocity.z).normalized()
	_crouching = on_floor and Input.is_action_pressed("crouch") and _slide_timer <= 0.0
	if not on_floor and pressed and not _slamming:
		_start_slam(false)


func _handle_special(on_floor: bool, move_dir: Vector3) -> void:
	var kind: String = character().special
	_gliding = (kind == "glide" and not on_floor and not _slamming
			and Input.is_action_pressed("special") and velocity.y < 0.0)
	if on_floor or _slamming or not Input.is_action_just_pressed("special"):
		return
	match kind:
		"dash":
			if not _dash_used:
				_dash_used = true
				_dash_timer = dash_time
				_dash_dir = move_dir.normalized() if move_dir.length() > 0.2 else facing
				velocity.y = 0.0
		"power_slam":
			_start_slam(true)


func _handle_spin(on_floor: bool) -> void:
	if not Input.is_action_just_pressed("spin") or _spin_cooldown_timer > 0.0:
		return
	if _slamming or _slide_timer > 0.0:
		return
	_spin_timer = spin_time
	_spin_cooldown_timer = spin_cooldown
	_spun_targets.clear()
	if not on_floor and not _air_spin_used:
		_air_spin_used = true
		velocity.y = maxf(velocity.y, 2.0)  # small hover, a classic air-spin save


func _handle_jump() -> void:
	if _jump_buffer <= 0.0 or _slamming:
		return
	if _coyote > 0.0:
		if _slide_timer > 0.0:
			velocity.x = _slide_dir.x * long_jump_speed
			velocity.z = _slide_dir.z * long_jump_speed
			velocity.y = jump_velocity
			_slide_timer = 0.0
			_long_jump = true
		elif _crouching:
			velocity.y = high_jump_velocity
		else:
			velocity.y = jump_velocity
		_coyote = 0.0
	elif _air_jumps_used < 1 and _dash_timer <= 0.0:
		_air_jumps_used += 1
		velocity.y = double_jump_velocity
	else:
		return
	_jump_buffer = 0.0
	_jump_held_rising = true
	_crouching = false


func _start_slam(power: bool) -> void:
	_slamming = true
	_power_slam = power
	_slam_hang = slam_hang_time
	_gliding = false
	_dash_timer = 0.0


func _apply_movement(delta: float, on_floor: bool, move_dir: Vector3) -> void:
	if _slamming:
		velocity = Vector3.ZERO if _slam_hang > 0.0 else Vector3(0.0, -slam_speed, 0.0)
		return
	if _dash_timer > 0.0:
		velocity = _dash_dir * dash_speed
		return

	if _jump_held_rising and not Input.is_action_pressed("jump") and velocity.y > 0.0:
		velocity.y *= jump_cut
		_jump_held_rising = false
	if velocity.y <= 0.0:
		_jump_held_rising = false

	var h := Vector2(velocity.x, velocity.z)
	if _slide_timer > 0.0:
		var t := 1.0 - _slide_timer / slide_time
		h = Vector2(_slide_dir.x, _slide_dir.z) * lerpf(slide_speed_start, slide_speed_end, t)
	else:
		var max_speed := run_speed
		if _crouching:
			max_speed = crouch_speed
		elif _gliding:
			max_speed = glide_speed
		elif _long_jump and not on_floor:
			max_speed = long_jump_speed
		var target := Vector2(move_dir.x, move_dir.z) * max_speed
		var rate: float
		if on_floor:
			rate = ground_accel if move_dir.length() > 0.1 else ground_decel
		else:
			rate = air_accel if move_dir.length() > 0.1 else air_decel
		h = h.move_toward(target, rate * delta)
	velocity.x = h.x
	velocity.z = h.y

	if not on_floor:
		velocity.y -= gravity * delta
		if _gliding:
			velocity.y = maxf(velocity.y, -glide_fall_speed)
		velocity.y = maxf(velocity.y, -max_fall_speed)

	if h.length() > 0.5:
		facing = Vector3(h.x, 0.0, h.y).normalized()


func _on_landed() -> void:
	_long_jump = false
	if _slamming:
		_slamming = false
		var radius := power_slam_radius if _power_slam else slam_radius
		for crate in get_tree().get_nodes_in_group("crate"):
			var offset: Vector3 = crate.global_position - global_position
			if Vector2(offset.x, offset.z).length() < radius and offset.y > -2.4 and offset.y < 1.0:
				crate.on_slammed(self, _power_slam)
		get_tree().call_group("game", "rumble", 0.4, 0.8 if _power_slam else 0.4, 0.15)
		_scale_current = Vector3(1.4, 0.6, 1.4)
	else:
		_scale_current = Vector3(1.15, 0.85, 1.15)


func _check_stomps(fall_speed: float) -> void:
	if fall_speed > -2.0 or _slamming:
		return
	for i in get_slide_collision_count():
		var c := get_slide_collision(i)
		if c.get_normal().y > 0.7 and c.get_collider() and c.get_collider().has_method("on_stomped"):
			c.get_collider().on_stomped(self)
			return


func _spin_hits() -> void:
	if _spin_timer <= 0.0:
		return
	for target in get_tree().get_nodes_in_group("spinnable"):
		if target in _spun_targets or not is_instance_valid(target):
			continue
		var offset: Vector3 = target.global_position - global_position
		if Vector2(offset.x, offset.z).length() < spin_radius and absf(offset.y - 0.5) < 1.3:
			_spun_targets.append(target)
			target.on_spun(self)


# ---------------------------------------------------------------- visuals

func _build_body() -> void:
	var shape := CollisionShape3D.new()
	var capsule := CapsuleShape3D.new()
	capsule.radius = 0.4
	capsule.height = 1.6
	shape.shape = capsule
	shape.position.y = 0.8
	add_child(shape)

	_visual = Node3D.new()
	add_child(_visual)
	_material = StandardMaterial3D.new()
	_material.diffuse_mode = BaseMaterial3D.DIFFUSE_TOON
	_material.specular_mode = BaseMaterial3D.SPECULAR_TOON

	if ResourceLoader.exists(MODEL_PATH):
		_build_model()
	else:
		_build_capsule()
	_build_shadow()


## Placeholder heroine body (licensed sample model, see CREDITS.md). It faces
## +Z, our "forward" is -Z, so it sits under a pivot turned around.
func _build_model() -> void:
	var pivot := Node3D.new()
	pivot.rotation.y = PI
	_visual.add_child(pivot)
	_model = (load(MODEL_PATH) as PackedScene).instantiate()
	pivot.add_child(_model)
	ToonMaterials.apply(_model, 0.006, 0.35, 0.6, 0.4)
	for node in _model.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		mi.layers = 2
		for i in mi.mesh.get_surface_count():
			var src: Material = mi.mesh.surface_get_material(i)
			if src and "hair" in src.resource_name.to_lower():
				var m := mi.get_surface_override_material(i) as ShaderMaterial
				if m == null:
					continue
				m.set_shader_parameter("albedo_texture", null)
				_hair_materials.append(m)
	var players := _model.find_children("*", "AnimationPlayer", true, false)
	if players:
		_anim = players[0] as AnimationPlayer
		for loop_name in ["idle", "run"]:
			if _anim.has_animation(loop_name):
				_anim.get_animation(loop_name).loop_mode = Animation.LOOP_LINEAR
		_anim.play("idle")


func _build_capsule() -> void:
	_body_mesh = MeshInstance3D.new()
	var mesh := CapsuleMesh.new()
	mesh.radius = 0.4
	mesh.height = 1.6
	_body_mesh.mesh = mesh
	_body_mesh.material_override = _material
	_body_mesh.position.y = 0.8
	_body_mesh.layers = 2
	_visual.add_child(_body_mesh)

	# A visor so you can tell which way she faces.
	var visor := MeshInstance3D.new()
	var visor_mesh := BoxMesh.new()
	visor_mesh.size = Vector3(0.5, 0.18, 0.2)
	visor.mesh = visor_mesh
	var visor_mat := StandardMaterial3D.new()
	visor_mat.albedo_color = Color(0.1, 0.1, 0.15)
	visor.material_override = visor_mat
	visor.position = Vector3(0.0, 1.25, -0.33)
	visor.layers = 2
	_visual.add_child(visor)


func _build_shadow() -> void:
	# Blob shadow straight down: the main depth cue for 3D jumps.
	_shadow_ray = RayCast3D.new()
	_shadow_ray.target_position = Vector3(0.0, -40.0, 0.0)
	_shadow_ray.position.y = 0.2
	_shadow_ray.collision_mask = 1
	add_child(_shadow_ray)

	_shadow = MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(1.0, 1.0)
	_shadow.mesh = plane
	var grad := Gradient.new()
	grad.set_color(0, Color(0, 0, 0, 0.6))
	grad.set_color(1, Color(0, 0, 0, 0.0))
	var tex := GradientTexture2D.new()
	tex.gradient = grad
	tex.fill = GradientTexture2D.FILL_RADIAL
	tex.fill_from = Vector2(0.5, 0.5)
	tex.fill_to = Vector2(1.0, 0.5)
	var shadow_mat := StandardMaterial3D.new()
	shadow_mat.albedo_texture = tex
	shadow_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	shadow_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_shadow.material_override = shadow_mat
	_shadow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_shadow.top_level = true
	add_child(_shadow)


func _update_visual(delta: float) -> void:
	var squash := Vector3.ONE
	if _slide_timer > 0.0:
		squash = Vector3(1.1, 0.5, 1.1)
	elif _crouching:
		squash = Vector3(1.15, 0.6, 1.15)
	elif _slamming:
		squash = Vector3(0.8, 1.2, 0.8)
	# Landing sets _scale_current directly for a squash that springs back.
	_scale_current = _scale_current.lerp(squash, minf(delta * 14.0, 1.0))

	_yaw = lerp_angle(_yaw, atan2(-facing.x, -facing.z), minf(delta * 18.0, 1.0))
	var spin_angle := 0.0
	if _spin_timer > 0.0:
		spin_angle = (1.0 - _spin_timer / spin_time) * TAU * 3.0
	_visual.basis = Basis(Vector3.UP, _yaw + spin_angle).scaled_local(_scale_current)
	_update_animation()


func _update_animation() -> void:
	if _anim == null:
		return
	var wanted := "idle"
	var speed := 1.0
	if _spin_timer > 0.0:
		wanted = "spin"
	elif not is_on_floor():
		wanted = "jump" if velocity.y > 0.0 else "fall"
	elif _horizontal_speed() > 0.5:
		wanted = "run"
		speed = clampf(_horizontal_speed() / run_speed, 0.5, 1.6)
	if _anim.current_animation != wanted:
		_anim.play(wanted, 0.08)
	_anim.speed_scale = speed


var _scale_current := Vector3.ONE
var _yaw := 0.0


func _update_shadow() -> void:
	_shadow_ray.force_raycast_update()
	if _shadow_ray.is_colliding():
		var hit := _shadow_ray.get_collision_point()
		var height := global_position.y - hit.y
		var s := clampf(1.0 - height / 20.0, 0.4, 1.0)
		_shadow.global_transform = Transform3D(Basis().scaled(Vector3(s, 1.0, s)), hit + Vector3(0.0, 0.03, 0.0))
		_shadow.visible = true
	else:
		_shadow.visible = false
