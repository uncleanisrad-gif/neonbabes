extends Node3D
## Game state, HUD and the greybox test level. The level is built in code for
## now so tuning is quick; real levels will be made in the Godot editor later.
## The player runs "into the screen" toward -Z.

const START_LIVES := 4
const SHARDS_PER_LIFE := 100
const DEATH_HEIGHT := -12.0

var lives := START_LIVES
var shards := 0
var crates_total := 0
var crates_broken := 0
var relic := false
var checkpoint := Vector3(0.0, 0.2, -2.0)
var cleared := false

var level: Node3D
var player: Player
var camera: CameraRail
var rail: Path3D
var hud: Label
var film: ColorRect
var banner: Label

var _ground_mat: StandardMaterial3D
var _wall_mat: StandardMaterial3D


func _ready() -> void:
	add_to_group("game")
	InputSetup.setup()
	process_mode = Node.PROCESS_MODE_ALWAYS
	level = Node3D.new()
	level.process_mode = Node.PROCESS_MODE_PAUSABLE
	add_child(level)
	_build_environment()
	_build_level()
	_build_player_and_camera()
	CityDressing.rain(camera)
	_build_hud()
	_update_hud()


func _process(_delta: float) -> void:
	if Input.is_action_just_pressed("pause"):
		if cleared:
			get_tree().paused = false
			get_tree().reload_current_scene()
			return
		get_tree().paused = not get_tree().paused
		banner.text = "PAUSED" if get_tree().paused else ""
	if Input.is_action_just_pressed("toggle_crt"):
		var m: ShaderMaterial = film.material
		m.set_shader_parameter("crt", not m.get_shader_parameter("crt"))
	if not player.dead and player.global_position.y < DEATH_HEIGHT:
		player.die()
	_update_hud()


# ---------------------------------------------------------------- game events (called via group "game")

func add_shards(n: int) -> void:
	shards += n
	while shards >= SHARDS_PER_LIFE:
		shards -= SHARDS_PER_LIFE
		lives += 1


func set_checkpoint(pos: Vector3) -> void:
	checkpoint = pos
	_flash_banner("CHECKPOINT")


func on_crate_broken(_crate: Node) -> void:
	crates_broken += 1


func collect_relic() -> void:
	relic = true
	_flash_banner("RELIC FOUND!")


func level_clear() -> void:
	if cleared:
		return
	cleared = true
	get_tree().paused = true
	banner.text = "LEVEL CLEAR!\nCrates %d / %d   Relic: %s\n\nPress Start to play again" % [
		crates_broken, crates_total, "yes" if relic else "no"]


func rumble(weak: float, strong: float, duration: float) -> void:
	for id in Input.get_connected_joypads():
		Input.start_joy_vibration(id, weak, strong, duration)


func _on_player_died() -> void:
	rumble(0.5, 0.7, 0.3)
	lives -= 1
	await get_tree().create_timer(1.0).timeout
	if lives < 0:
		_flash_banner("GAME OVER")
		await get_tree().create_timer(1.5).timeout
		get_tree().reload_current_scene()
		return
	player.respawn(checkpoint)
	camera.snap()


# ---------------------------------------------------------------- level

func _build_level() -> void:
	_ground_mat = _toon(Color(0.2, 0.21, 0.26))
	_ground_mat.metallic = 0.4
	_ground_mat.roughness = 0.15  # wet asphalt: reflects the neon
	_wall_mat = _toon(Color(0.32, 0.3, 0.38))

	# Rail for the camera: straight down the corridor with a gentle bend.
	rail = Path3D.new()
	var curve := Curve3D.new()
	curve.bake_interval = 0.5
	for p in [Vector3(0, 0, 4), Vector3(0, 0, -40), Vector3(0, 0, -90), Vector3(2, 0, -120), Vector3(2, 0, -145)]:
		curve.add_point(p)
	rail.curve = curve
	level.add_child(rail)

	# --- Section 1: start, basic crates, a short pit.
	_block(Vector3(0, -0.5, -9), Vector3(7, 1, 26))
	_label(Vector3(0, 2.5, -3), "Stick: run   A: jump (hold = higher)   A in air: double jump\nX: spin   B/RT: crouch, slide, body slam (in air)\nLB/RB: swap heroine   Y: heroine special   Back/C: CRT filter")
	_crate(Vector3(-1.5, 0, -8))
	_crate(Vector3(1.5, 0, -8))
	_crate(Vector3(0, 0, -12))
	_crate(Vector3(0, 1, -12))
	_crate(Vector3(2, 0, -15), Crate.Type.BOUNCE)
	_shards_line(Vector3(0, 0.3, -4), Vector3(0, 0.3, -18), 5)
	# pit from z -22 to -26

	# --- Section 2: enemy, checkpoint, high ledge.
	_block(Vector3(0, -0.5, -43), Vector3(7, 1, 34))
	_crate(Vector3(0, 0, -28), Crate.Type.CHECKPOINT)
	_enemy(Vector3(-2.5, 0, -33), Vector3(5, 0, 0))
	_crate(Vector3(-2, 0, -37))
	_crate(Vector3(2, 0, -37), Crate.Type.EXPLOSIVE)
	_crate(Vector3(2.5, 0, -38.2))
	_shards_line(Vector3(0, 0.3, -30), Vector3(0, 0.3, -40), 4)
	_label(Vector3(0, 3, -42), "Hold B/RT to crouch, then A: high jump.\nAdd a double jump to reach the ledge.")
	_block(Vector3(0, 2.2, -52), Vector3(7, 4.4, 16))  # ledge top at y 4.4, z -44..-60
	_crate(Vector3(-2, 4.4, -50))
	_crate(Vector3(-2, 5.4, -50))
	_crate(Vector3(-2, 6.4, -50))
	_crate(Vector3(2, 4.4, -55), Crate.Type.CHECKPOINT)
	_label(Vector3(0, 7.5, -57), "Run, press B/RT to slide, then A: long jump.")
	# pit from z -60 to -71

	# --- Section 3: high walkway, then drop to the lower floor.
	_block(Vector3(0, -2.8, -80.5), Vector3(7, 14.4, 19))  # top at y 4.4, z -71..-90
	_enemy(Vector3(-2, 4.4, -78), Vector3(4, 0, 0), 3.0)
	_crate(Vector3(0, 4.4, -84), Crate.Type.EXPLOSIVE)
	_crate(Vector3(1, 4.4, -84))
	_crate(Vector3(-1, 4.4, -84))
	_shards_line(Vector3(0, 4.7, -72), Vector3(0, 4.7, -88), 5)
	_label(Vector3(0, 7.5, -88), "Bonus platform ahead: glide (Aiko) or air dash (Rin).\nThe relic is sealed in steel: only Mei's power slam breaks it.")

	# Bonus platform with the relic sealed in steel crates.
	_block(Vector3(0, 6.25, -105.5), Vector3(5, 0.5, 6))  # top at y 6.5, z -102.5..-108.5
	for x in [-1, 0, 1]:
		for z in [-104.5, -105.5, -106.5]:
			for y in [6.5, 7.5]:
				if not (x == 0 and z == -105.5 and y == 6.5):
					_crate(Vector3(x, y, z), Crate.Type.STEEL)
	_pickup(Vector3(0, 6.5, -105.5), "relic")

	# --- Section 4: lower floor to the goal.
	_block(Vector3(1, -0.5, -117.5), Vector3(8, 1, 55))  # z -90..-145
	_block(Vector3(-3.5, 1.5, -96), Vector3(1, 4, 12), _wall_mat)
	_enemy(Vector3(2, 0, -115), Vector3(0, 0, 5))
	_crate(Vector3(0, 0, -120))
	_crate(Vector3(1, 0, -120))
	_crate(Vector3(2, 0, -120))
	_crate(Vector3(1, 1, -120))
	_crate(Vector3(3, 0, -126), Crate.Type.BOUNCE)
	_shards_line(Vector3(1, 0.3, -112), Vector3(2, 0.3, -138), 8)
	_pickup(Vector3(2, 0.2, -141), "goal")

	# Generated city pieces along the street (visual only; the floor is 2 m below the walkway).
	CityDressing.build(level, 0.0, -145.0)
	var street := MeshInstance3D.new()
	var street_mesh := PlaneMesh.new()
	street_mesh.size = Vector2(14, 160)
	street.mesh = street_mesh
	street.material_override = _ground_mat
	street.position = Vector3(1, -2.0, -70)
	level.add_child(street)


func _block(center: Vector3, size: Vector3, mat: Material = null) -> void:
	var body := StaticBody3D.new()
	body.position = center
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = size
	shape.shape = box
	body.add_child(shape)
	var mesh := MeshInstance3D.new()
	var m := BoxMesh.new()
	m.size = size
	mesh.mesh = m
	mesh.material_override = mat if mat else _ground_mat
	body.add_child(mesh)
	level.add_child(body)


func _crate(pos: Vector3, type := Crate.Type.BASIC) -> void:
	var c := Crate.new()
	c.type = type
	c.position = pos
	level.add_child(c)
	crates_total += 1


func _enemy(pos: Vector3, patrol: Vector3, speed := 2.0) -> void:
	var e := Enemy.new()
	e.position = pos
	e.patrol_offset = patrol
	e.speed = speed
	level.add_child(e)


func _pickup(pos: Vector3, kind: String) -> void:
	var p := Pickup.new()
	p.kind = kind
	p.position = pos
	level.add_child(p)


func _shards_line(from: Vector3, to: Vector3, count: int) -> void:
	for i in count:
		_pickup(from.lerp(to, float(i) / maxf(count - 1, 1)), "shard")


func _label(pos: Vector3, text: String) -> void:
	var l := Label3D.new()
	l.text = text
	l.position = pos
	l.font_size = 40
	l.outline_size = 10
	l.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
	level.add_child(l)


func _toon(color: Color) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.diffuse_mode = BaseMaterial3D.DIFFUSE_TOON
	m.specular_mode = BaseMaterial3D.SPECULAR_TOON
	return m


# ---------------------------------------------------------------- setup

func _build_environment() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.03, 0.03, 0.07)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.45, 0.5, 0.8)
	env.ambient_light_energy = 0.55
	env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	env.glow_enabled = true
	env.glow_intensity = 0.9
	env.glow_bloom = 0.1
	env.fog_enabled = true
	env.fog_light_color = Color(0.12, 0.1, 0.22)
	env.fog_density = 0.025
	env.ssr_enabled = true
	var world := WorldEnvironment.new()
	world.environment = env
	add_child(world)

	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-55, 30, 0)
	sun.shadow_enabled = true
	sun.light_energy = 0.45
	sun.light_color = Color(0.6, 0.65, 1.0)
	add_child(sun)


func _build_player_and_camera() -> void:
	player = Player.new()
	player.position = checkpoint
	player.died.connect(_on_player_died)
	level.add_child(player)

	camera = CameraRail.new()
	camera.rail = rail
	camera.target = player
	camera.fov = 60.0
	level.add_child(camera)
	camera.make_current()
	camera.snap()


func _build_hud() -> void:
	var post := CanvasLayer.new()
	post.layer = -1
	add_child(post)
	film = ColorRect.new()
	film.set_anchors_preset(Control.PRESET_FULL_RECT)
	film.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var film_mat := ShaderMaterial.new()
	film_mat.shader = load("res://shaders/film_look.gdshader")
	film.material = film_mat
	post.add_child(film)

	var layer := CanvasLayer.new()
	add_child(layer)
	hud = Label.new()
	hud.position = Vector2(24, 16)
	hud.add_theme_font_size_override("font_size", 26)
	hud.add_theme_constant_override("outline_size", 8)
	hud.add_theme_color_override("font_outline_color", Color.BLACK)
	layer.add_child(hud)

	banner = Label.new()
	banner.set_anchors_preset(Control.PRESET_FULL_RECT)
	banner.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	banner.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	banner.add_theme_font_size_override("font_size", 48)
	banner.add_theme_constant_override("outline_size", 12)
	banner.add_theme_color_override("font_outline_color", Color.BLACK)
	layer.add_child(banner)


func _update_hud() -> void:
	var c := player.character()
	hud.text = "%s  —  %s\nLives %d    Shards %d    Crates %d/%d%s" % [
		c.name, c.hint, lives, shards, crates_broken, crates_total, "    RELIC" if relic else ""]


func _flash_banner(text: String) -> void:
	banner.text = text
	await get_tree().create_timer(1.2).timeout
	if banner.text == text and not cleared:
		banner.text = ""
