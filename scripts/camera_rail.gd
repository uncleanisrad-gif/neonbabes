class_name CameraRail
extends Camera3D
## Fixed-track camera. It slides along a Path3D (the "rail") to the point
## nearest the player and looks down the track. The player never steers it.
## Bend the path to make corridors turn; later, sections can swap the offset to
## get chase-toward-camera or side-on views.

@export var rail: Path3D
@export var target: Node3D
@export var offset := Vector3(0.0, 4.4, 8.0) ## x: sideways, y: up, z: behind
@export var lateral_follow := 0.6 ## how much the camera drifts sideways with the player
@export var look_ahead := 3.0
@export var follow_speed := 6.0
@export var height_follow_speed := 3.0

var _rail_offset := 0.0
var _height := 0.0


func _ready() -> void:
	if target:
		_height = target.global_position.y
	snap()


func snap() -> void:
	if rail == null or target == null:
		return
	_rail_offset = rail.curve.get_closest_offset(rail.to_local(target.global_position))
	_height = target.global_position.y
	_update(1.0)
	reset_physics_interpolation()


func _physics_process(delta: float) -> void:
	if rail == null or target == null:
		return
	_update(delta)


func _update(delta: float) -> void:
	var curve := rail.curve
	var wanted := curve.get_closest_offset(rail.to_local(target.global_position))
	_rail_offset = lerpf(_rail_offset, wanted, minf(delta * follow_speed, 1.0))

	var here := rail.to_global(curve.sample_baked(_rail_offset))
	var ahead := rail.to_global(curve.sample_baked(minf(_rail_offset + 1.0, curve.get_baked_length())))
	var forward := ahead - here
	forward.y = 0.0
	forward = forward.normalized() if forward.length() > 0.001 else Vector3.FORWARD
	var right := forward.cross(Vector3.UP)

	# Only follow height while grounded, so jumps don't bob the camera.
	var player := target as Player
	if player == null or player.is_on_floor() or target.global_position.y < _height - 1.0:
		_height = lerpf(_height, target.global_position.y, minf(delta * height_follow_speed, 1.0))

	var lateral := (target.global_position - here).dot(right)
	var base := Vector3(here.x, _height, here.z) + right * lateral * lateral_follow
	global_position = base - forward * offset.z + Vector3.UP * offset.y + right * offset.x
	look_at(base + forward * look_ahead + Vector3.UP * 1.0, Vector3.UP)
