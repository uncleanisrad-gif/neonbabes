extends Node3D
## Art-direction look test (owner request, 2026-12-15): a short rainy neon street built from the
## owner's city references (late-80s sci-fi noir megacity: teal haze, warm pinpoint windows,
## cyan/magenta neon, steam, searchlights, giant video billboard, flying traffic, cables,
## megastructures). Not a level: no gameplay, no collisions. The placeholder heroine idles where
## the rail camera would frame her.
##
## Run:      godot --path . scenes/look_test.tscn
## Capture:  godot --path . scenes/look_test.tscn -- --capture=/abs/path/frame.png [--frames=120]
## Walk:     godot --path . --write-movie /abs/out.avi --fixed-fps 30 --quit-after 300 scenes/look_test.tscn \
##             -- --walk [--heroine=res://path/heroine.glb]
##           (needs a real window/GPU, not --headless)
## Props:    add --prop=res://path.glb@x,z,yaw_degrees (repeatable) to place generated static assets on the
##           street for review, toon-shaded like the heroine.

const HEROINE := "res://assets/characters/heroine_base.glb"
const BILLBOARD_IMAGE := "res://assets/environment/look_test/billboard_face.png"
const BILLBOARD_SHADER := preload("res://shaders/billboard_screen.gdshader")
const FILM := preload("res://shaders/film_look.gdshader")
const STREET_LENGTH := 70.0
const HALF_WIDTH := 5.5

var _cars: Array[Dictionary] = []
var _capture_path := ""
var _capture_frames := 120
var _frame := 0
var _heroine_path := HEROINE
var _walk := false
var _hero: Node3D
var _anim: AnimationPlayer
var _cam: Camera3D
var _t := 0.0
var _shot := ""  # camera-only fly-throughs: dolly, crane, skim
var _no_heroine := false
var _props: Array[String] = []


func _ready() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--capture="):
			_capture_path = arg.trim_prefix("--capture=")
		elif arg.begins_with("--frames="):
			_capture_frames = int(arg.trim_prefix("--frames="))
		elif arg.begins_with("--heroine="):
			_heroine_path = arg.trim_prefix("--heroine=")
		elif arg == "--walk":
			_walk = true
		elif arg.begins_with("--shot="):
			_shot = arg.trim_prefix("--shot=")
		elif arg == "--no-heroine":
			_no_heroine = true
		elif arg.begins_with("--prop="):
			_props.append(arg.trim_prefix("--prop="))
	_environment()
	_street()
	CityDressing.build(self, 2.0, -STREET_LENGTH)
	_cables()
	_steam(Vector3(-3.6, 0.0, -9.0))
	_steam(Vector3(3.2, 0.0, -21.0))
	_steam(Vector3(-2.5, 0.0, -34.0))
	_skyline()
	_pyramid(Vector3(14.0, -10.0, -230.0))
	_billboard(Vector3(-11.0, 19.0, -44.0))
	for i in 3:
		_car(i)
	for spec in _props:
		_prop(spec)
	if not _no_heroine:
		_heroine()
	_camera_and_film()


func _process(delta: float) -> void:
	_t += delta
	if _walk and _hero:
		_walk_step(delta)
	elif _shot != "":
		_shot_step()
	for c in _cars:
		var n: Node3D = c.node
		n.position.x += c.speed * delta
		if absf(n.position.x) > 120.0:
			n.position.x = -signf(c.speed) * 120.0
	if _capture_path != "":
		_frame += 1
		if _frame == _capture_frames:
			var img := get_viewport().get_texture().get_image()
			img.save_png(_capture_path)
			print("look_test: saved ", _capture_path, " ", img.get_size())
			get_tree().quit()


func _prop(spec: String) -> void:
	var parts := spec.split("@")
	var scene := load(parts[0]) as PackedScene
	if scene == null:
		push_error("look_test: cannot load prop " + parts[0])
		return
	var node := scene.instantiate() as Node3D
	var nums := (parts[1] if parts.size() > 1 else "0,-6,0").split(",")
	node.position = Vector3(float(nums[0]), 0.0, float(nums[1]))
	node.rotation_degrees.y = float(nums[2]) if nums.size() > 2 else 0.0
	add_child(node)
	ToonMaterials.apply(node, 0.004, 0.35, 0.6, 0.4)


# ---------------------------------------------------------------- atmosphere

func _environment() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.02, 0.05, 0.08)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.35, 0.55, 0.7)
	env.ambient_light_energy = 0.18
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.glow_enabled = true
	env.glow_intensity = 1.1
	env.glow_bloom = 0.15
	env.glow_hdr_threshold = 0.9
	env.ssr_enabled = true
	env.ssr_max_steps = 96
	# Teal haze that lights catch, like the references' smoky air.
	env.volumetric_fog_enabled = true
	env.volumetric_fog_density = 0.022
	env.volumetric_fog_albedo = Color(0.55, 0.75, 0.85)
	env.volumetric_fog_emission = Color(0.01, 0.03, 0.05)
	env.volumetric_fog_emission_energy = 1.0
	env.volumetric_fog_length = 90.0
	var world := WorldEnvironment.new()
	world.environment = env
	add_child(world)

	var moon := DirectionalLight3D.new()  # cold top light, no real sun in this city
	moon.rotation_degrees = Vector3(-60, 25, 0)
	moon.light_color = Color(0.5, 0.7, 0.9)
	moon.light_energy = 0.25
	moon.shadow_enabled = true
	add_child(moon)


func _street() -> void:
	var road := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(HALF_WIDTH * 2.0 + 4.0, STREET_LENGTH + 20.0)
	road.mesh = plane
	road.position = Vector3(0, 0, -STREET_LENGTH / 2.0)
	var wet := StandardMaterial3D.new()  # near-black, mirror-wet asphalt for neon reflections
	wet.albedo_color = Color(0.03, 0.035, 0.045)
	wet.roughness = 0.06
	wet.metallic = 0.3
	road.material_override = wet
	add_child(road)
	# Street lamps receding into the fog, as in the references' long avenues.
	var z := -6.0
	while z > -STREET_LENGTH:
		for side in [-1, 1]:
			var lamp := OmniLight3D.new()
			lamp.light_color = Color(0.55, 0.85, 0.95)
			lamp.light_energy = 1.6
			lamp.omni_range = 6.0
			lamp.light_volumetric_fog_energy = 2.0
			lamp.position = Vector3(side * (HALF_WIDTH - 0.5), 5.0, z)
			add_child(lamp)
		z -= 12.0
	CityDressing.rain(self)


func _cables() -> void:
	var mat := _flat(Color(0.01, 0.01, 0.015))
	var z := -4.0
	var rng := RandomNumberGenerator.new()
	rng.seed = 11
	while z > -STREET_LENGTH:
		var h := rng.randf_range(7.0, 11.0)
		_catenary(Vector3(-HALF_WIDTH, h, z), Vector3(HALF_WIDTH, h + rng.randf_range(-1.5, 1.5), z - rng.randf_range(-3.0, 3.0)),
			rng.randf_range(0.8, 2.0), mat)
		z -= rng.randf_range(3.0, 7.0)


func _catenary(a: Vector3, b: Vector3, sag: float, mat: Material) -> void:
	const SEGMENTS := 12
	var prev := a
	for i in range(1, SEGMENTS + 1):
		var t := float(i) / SEGMENTS
		var p := a.lerp(b, t) - Vector3(0, sag * 4.0 * t * (1.0 - t), 0)
		var seg := MeshInstance3D.new()
		var cyl := CylinderMesh.new()
		cyl.top_radius = 0.025
		cyl.bottom_radius = 0.025
		cyl.height = prev.distance_to(p)
		cyl.radial_segments = 4
		seg.mesh = cyl
		seg.material_override = mat
		add_child(seg)
		seg.look_at_from_position((prev + p) * 0.5, p, Vector3.UP if absf((p - prev).normalized().y) < 0.99 else Vector3.RIGHT)
		seg.rotate_object_local(Vector3.RIGHT, PI / 2.0)
		prev = p


func _steam(at: Vector3) -> void:
	var p := GPUParticles3D.new()
	p.amount = 48
	p.lifetime = 5.0
	p.preprocess = 5.0
	p.position = at
	p.visibility_aabb = AABB(Vector3(-6, -1, -6), Vector3(12, 16, 12))
	var pm := ParticleProcessMaterial.new()
	pm.direction = Vector3(0.15, 1, 0)
	pm.spread = 12.0
	pm.initial_velocity_min = 0.8
	pm.initial_velocity_max = 1.6
	pm.gravity = Vector3(0.2, 0.15, 0)
	pm.scale_min = 1.0
	pm.scale_max = 2.0
	var grow := Curve.new()
	grow.add_point(Vector2(0, 0.5))
	grow.add_point(Vector2(1, 2.5))
	var grow_tex := CurveTexture.new()
	grow_tex.curve = grow
	pm.scale_curve = grow_tex
	p.process_material = pm
	var quad := QuadMesh.new()
	quad.size = Vector2(2.2, 2.2)
	var puff := GradientTexture2D.new()
	puff.fill = GradientTexture2D.FILL_RADIAL
	puff.fill_from = Vector2(0.5, 0.5)
	puff.fill_to = Vector2(0.5, 0.0)
	var g := Gradient.new()
	g.set_color(0, Color(1, 1, 1, 0.22))
	g.set_color(1, Color(1, 1, 1, 0.0))
	puff.gradient = g
	var m := StandardMaterial3D.new()
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_texture = puff
	m.albedo_color = Color(0.75, 0.9, 1.0)
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.shading_mode = BaseMaterial3D.SHADING_MODE_PER_PIXEL
	m.disable_receive_shadows = true
	quad.material = m
	p.draw_pass_1 = quad
	add_child(p)


# ---------------------------------------------------------------- the city beyond the street

func _windows_texture(seed_value: int, warm := true) -> ImageTexture:
	var img := Image.create(128, 256, false, Image.FORMAT_RGB8)
	img.fill(Color(0, 0, 0))
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value
	for y in range(2, 256, 4):
		for x in range(2, 128, 3):
			if rng.randf() < 0.28:
				var c := Color(1.0, 0.78, 0.45) if warm and rng.randf() < 0.8 else Color(0.5, 0.9, 1.0)
				img.set_pixel(x, y, c * rng.randf_range(0.4, 1.0))
	return ImageTexture.create_from_image(img)


func _tower(pos: Vector3, size: Vector3, seed_value: int) -> void:
	var mi := MeshInstance3D.new()
	var box := BoxMesh.new()
	box.size = size
	mi.mesh = box
	mi.position = pos + Vector3(0, size.y / 2.0, 0)
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.015, 0.025, 0.035)
	m.roughness = 0.9
	m.emission_enabled = true
	m.emission_texture = _windows_texture(seed_value)
	m.emission_energy_multiplier = 4.0
	m.uv1_scale = Vector3(size.x / 12.0, size.y / 24.0, 1.0)
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	mi.material_override = m
	add_child(mi)


func _skyline() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 23
	for i in 34:
		var side := -1.0 if i % 2 == 0 else 1.0
		var x := side * rng.randf_range(18.0, 70.0)
		var z := rng.randf_range(-40.0, -200.0)
		_tower(Vector3(x, -5.0, z), Vector3(rng.randf_range(8, 22), rng.randf_range(40, 120), rng.randf_range(8, 22)), i)


func _pyramid(base: Vector3) -> void:
	# A stepped megastructure, our own take on the references' giant tower.
	var w := 90.0
	var y := base.y
	var step := 0
	while w > 12.0:
		_tower(Vector3(base.x, y, base.z), Vector3(w, 14.0, w), 100 + step)
		y += 14.0
		w -= 13.0
		step += 1
	var beam := MeshInstance3D.new()
	var cone := CylinderMesh.new()
	cone.top_radius = 9.0
	cone.bottom_radius = 0.6
	cone.height = 160.0
	beam.mesh = cone
	var bm := StandardMaterial3D.new()
	bm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	bm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	bm.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	bm.cull_mode = BaseMaterial3D.CULL_DISABLED
	bm.albedo_color = Color(0.3, 0.6, 1.0, 0.08)
	beam.material_override = bm
	beam.position = Vector3(base.x, y + 80.0, base.z)
	beam.rotation_degrees = Vector3(0, 0, 8)
	add_child(beam)


func _billboard(at: Vector3) -> void:
	var screen := MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = Vector2(14.0, 14.0)
	screen.mesh = quad
	var m := ShaderMaterial.new()
	m.shader = BILLBOARD_SHADER
	m.set_shader_parameter("image", load(BILLBOARD_IMAGE))
	screen.material_override = m
	screen.position = at
	screen.rotation_degrees = Vector3(0, 30, 0)  # high on the left, turned toward the street
	add_child(screen)
	var glow := OmniLight3D.new()  # the screen lights the haze and the wet road
	glow.light_color = Color(1.0, 0.75, 0.6)
	glow.light_energy = 3.0
	glow.omni_range = 22.0
	glow.light_volumetric_fog_energy = 3.0
	glow.position = at + Vector3(2.0, -2.0, 4.0)
	add_child(glow)


func _car(i: int) -> void:
	var car := Node3D.new()
	var body := MeshInstance3D.new()
	var box := BoxMesh.new()
	box.size = Vector3(5.0, 1.1, 2.4)
	body.mesh = box
	body.material_override = _flat(Color(0.02, 0.02, 0.025))
	car.add_child(body)
	var head := SpotLight3D.new()
	head.light_color = Color(1.0, 0.9, 0.7)
	head.light_energy = 8.0
	head.spot_range = 40.0
	head.spot_angle = 18.0
	head.light_volumetric_fog_energy = 4.0
	var dir := 1.0 if i % 2 == 0 else -1.0
	head.rotation_degrees = Vector3(-8, -90 * dir, 0)
	head.position = Vector3(2.6 * dir, 0, 0)
	car.add_child(head)
	var lamp := MeshInstance3D.new()
	var s := SphereMesh.new()
	s.radius = 0.35
	s.height = 0.7
	lamp.mesh = s
	var lm := StandardMaterial3D.new()
	lm.emission_enabled = true
	lm.emission = Color(1.0, 0.9, 0.7)
	lm.emission_energy_multiplier = 6.0
	lamp.material_override = lm
	lamp.position = head.position
	car.add_child(lamp)
	car.position = Vector3(-60.0 + i * 45.0, 24.0 + i * 9.0, -45.0 - i * 30.0)
	add_child(car)
	_cars.append({"node": car, "speed": 9.0 * dir})


# ---------------------------------------------------------------- heroine and camera

func _heroine() -> void:
	if not ResourceLoader.exists(_heroine_path):
		push_warning("look_test: no heroine at " + _heroine_path)
		return
	_hero = Node3D.new()  # glTF models face +Z; this node turns her
	_hero.position = Vector3(0, 0, -5.0)
	add_child(_hero)
	var model: Node3D = (load(_heroine_path) as PackedScene).instantiate()
	_hero.add_child(model)
	ToonMaterials.apply(model, 0.006, 0.35, 0.6, 0.4)
	var players := model.find_children("*", "AnimationPlayer", true, false)
	if players:
		_anim = players[0] as AnimationPlayer
		for loop_name in ["idle", "walk", "run"]:
			if _anim.has_animation(loop_name):
				_anim.get_animation(loop_name).loop_mode = Animation.LOOP_LINEAR
		_anim.play("walk" if _walk and _anim.has_animation("walk") else "idle")
	# Neon rim light that travels with her: magenta from behind, cyan from the front.
	var key := OmniLight3D.new()
	key.light_color = Color(1.0, 0.25, 0.7)
	key.light_energy = 2.5
	key.omni_range = 5.0
	key.position = Vector3(1.6, 2.2, -1.5)
	_hero.add_child(key)
	var fill := OmniLight3D.new()
	fill.light_color = Color(0.2, 0.85, 1.0)
	fill.light_energy = 1.6
	fill.omni_range = 6.0
	fill.position = Vector3(-2.0, 2.0, 2.5)
	_hero.add_child(fill)


## The walk: 0-6 s away from the camera down the street with a gentle weave, a turn,
## then back toward the camera so her front and shading are seen. About 1.1 m/s.
func _walk_target(t: float) -> Vector3:
	const SPEED := 1.1
	if t < 6.0:
		return Vector3(1.2 * sin(t * 0.9), 0, -5.0 - SPEED * t)
	var back := t - 6.8
	var far := -5.0 - SPEED * 6.0
	if back < 0.0:  # turning on the spot
		return Vector3(1.2 * sin(6.0 * 0.9), 0, far)
	return Vector3(1.2 * sin(6.0 * 0.9) * (1.0 - back / 3.2), 0, far + SPEED * back)


func _walk_step(delta: float) -> void:
	var p := _walk_target(_t)
	var ahead := _walk_target(_t + 0.25)
	var dir := ahead - p
	if dir.length() > 0.01:
		var yaw := atan2(dir.x, dir.z)
		_hero.rotation.y = lerp_angle(_hero.rotation.y, yaw, clampf(delta * 6.0, 0.0, 1.0))
	if _anim:
		var moving := dir.length() > 0.05
		var want := "walk" if moving else "idle"
		if _anim.has_animation(want) and _anim.current_animation != want:
			_anim.play(want, 0.25)
	_hero.position = p
	# Rail-style camera: behind and above while she walks away, backing up as she returns.
	var cam_z := p.z + 5.5 if _t < 6.8 else minf(_cam.position.z, p.z + 4.5)
	var cam_target := Vector3(p.x * 0.4, 2.3, cam_z)
	_cam.position = _cam.position.lerp(cam_target, clampf(delta * 3.0, 0.0, 1.0))
	_cam.look_at(Vector3(p.x * 0.6, 1.3, p.z - 1.5))


## Camera-only shots, 10 s each, for showing the street in motion.
func _shot_step() -> void:
	var k := clampf(_t / 10.0, 0.0, 1.0)
	var e := k * k * (3.0 - 2.0 * k)  # ease in/out
	match _shot:
		"dolly":  # eye-level walk down the street, slight handheld sway
			var z := 0.5 - 14.0 * k
			_cam.position = Vector3(0.6 * sin(_t * 0.7), 1.7 + 0.03 * sin(_t * 4.4), z)
			_cam.look_at(Vector3(0.4 * sin(_t * 0.35), 2.4, z - 12.0))
		"crane":  # rise from the wet road to reveal the skyline and the stepped tower
			_cam.position = Vector3(1.5, lerpf(0.4, 26.0, e), lerpf(-4.0, -16.0, e))
			_cam.look_at(Vector3(4.0, lerpf(1.5, 22.0, e), -80.0))
		"skim":  # fast and low over the reflections, like a passing bike
			var z := 2.0 - 45.0 * e
			_cam.position = Vector3(-2.2 + 3.0 * e, 0.45, z)
			_cam.look_at(Vector3(-1.0 + 2.0 * e, 1.6, z - 10.0))
			_cam.rotate_object_local(Vector3.FORWARD, deg_to_rad(-6.0 + 9.0 * e))


func _camera_and_film() -> void:
	_cam = Camera3D.new()
	_cam.fov = 55.0
	add_child(_cam)
	_cam.look_at_from_position(Vector3(0.0, 2.3, 0.5), Vector3(0.0, 1.3, -6.5))
	var layer := CanvasLayer.new()
	var rect := ColorRect.new()
	rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var fm := ShaderMaterial.new()
	fm.shader = FILM
	rect.material = fm
	layer.add_child(rect)
	add_child(layer)


func _flat(c: Color) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = 1.0
	return m
