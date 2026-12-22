extends Node3D

const HALF := 10.0
const TIME_LIMIT := 75.0
const RELIC_SPOTS := [Vector2(-7.5, -7), Vector2(7.5, -7), Vector2(0, -2.5), Vector2(-7.5, 6.5), Vector2(7.5, 6.5)]
const PILLARS := [Vector2(-4, -4), Vector2(4, -4), Vector2(-4, 3), Vector2(4, 3)]
const URNS := [Vector2(-9, -1), Vector2(9, 0.5), Vector2(-1.8, -8.8), Vector2(2, 8.8), Vector2(0, 2.5)]
const PATROLS := [[Vector2(-7, -2), Vector2(7, -2)], [Vector2(6, -8), Vector2(-6, -8)], [Vector2(6, 5), Vector2(-6, 5)]]
const START := Vector2(0, 8)
const SCALE := {"relic": 1.4, "explorer": 1.45, "guardian": 1.35, "pillar": 1.0, "urn": 1.1}

var state := "title"
var time_left := TIME_LIMIT
var hearts := 3
var invulnerable := 0.0
var lod := 0
var maps_on := true
var player: Node3D
var player_pos := START
var relics: Array = []
var guardians: Array = []
var swappable: Array = []
var obstacles: Array = []
var surfaces: Array = []
var hud: Label
var banner: Label
var panel: PanelContainer
var button: Button
var sounds := {}
var clock := 0.0
var report_in := 0.0


func _ready() -> void:
	_world()
	_surfaces()
	for p in PILLARS:
		_prop("pillar", p)
		obstacles.append([p, 0.75])
	for p in URNS:
		_prop("urn", p)
		obstacles.append([p, 0.55])
	for p in RELIC_SPOTS:
		var holder := _prop("relic", p)
		var light := OmniLight3D.new()
		light.light_color = Color(1.0, 0.75, 0.3)
		light.light_energy = 1.4
		light.omni_range = 3.0
		light.position.y = 1.2
		holder.add_child(light)
		relics.append({"node": holder, "pos": p, "taken": false})
	for route in PATROLS:
		guardians.append({"node": _prop("guardian", route[0]), "pos": route[0], "route": route, "goal": 1})
	player = _prop("explorer", START)
	var lantern := OmniLight3D.new()
	lantern.light_color = Color(1.0, 0.85, 0.6)
	lantern.omni_range = 5.0
	lantern.position = Vector3(0, 2.0, 0.5)
	player.add_child(lantern)
	for n in ["pickup", "hit", "win", "ambient"]:
		var s := AudioStreamPlayer.new()
		s.stream = load("res://assets/%s.wav" % n)
		add_child(s)
		sounds[n] = s
	sounds["ambient"].finished.connect(sounds["ambient"].play)
	_hud()
	_say("Lantern Courtyard\nBring home 5 gold idols before the lantern burns out.\nStone guardians cost a heart.\nMove: WASD, arrows, or hold the mouse or a finger.", "Start (Space)")


func _world() -> void:
	var camera := Camera3D.new()
	camera.fov = 41
	camera.position = Vector3(0, 21, 16.5)
	add_child(camera)
	camera.look_at(Vector3(0, 0, 0.6))
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-52, -35, 0)
	sun.light_color = Color(1.0, 0.93, 0.82)
	sun.light_energy = 1.1
	sun.shadow_enabled = true
	add_child(sun)
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.05, 0.06, 0.09)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.55, 0.6, 0.75)
	env.ambient_light_energy = 0.55
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)


func _material(kind: String, scale: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_texture = load("res://assets/%s_albedo.jpg" % kind)
	m.normal_enabled = true
	m.normal_texture = load("res://assets/%s_normal.jpg" % kind)
	m.roughness_texture = load("res://assets/%s_rough.jpg" % kind)
	m.uv1_triplanar = true
	m.uv1_world_triplanar = true
	m.uv1_scale = Vector3(scale, scale, scale)
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	surfaces.append(m)
	return m


func _box(size: Vector3, at: Vector3, material: Material) -> void:
	var mesh := BoxMesh.new()
	mesh.size = size
	var node := MeshInstance3D.new()
	node.mesh = mesh
	node.material_override = material
	node.position = at
	add_child(node)


func _surfaces() -> void:
	var ground := _material("ground", 0.16)
	ground.albedo_color = Color(0.62, 0.64, 0.68)
	_box(Vector3(HALF * 2 + 1, 0.4, HALF * 2 + 1), Vector3(0, -0.2, 0), ground)
	var wall := _material("wall", 0.35)
	_box(Vector3(HALF * 2 + 2, 2.2, 0.6), Vector3(0, 1.1, -HALF - 0.6), wall)
	_box(Vector3(0.6, 1.4, HALF * 2 + 1), Vector3(-HALF - 0.6, 0.7, 0), wall)
	_box(Vector3(0.6, 1.4, HALF * 2 + 1), Vector3(HALF + 0.6, 0.7, 0), wall)
	_box(Vector3(HALF * 2 + 2, 0.5, 0.6), Vector3(0, 0.25, HALF + 0.6), wall)


func _prop(asset: String, at: Vector2) -> Node3D:
	var holder := Node3D.new()
	holder.position = Vector3(at.x, 0, at.y)
	holder.scale = Vector3.ONE * SCALE[asset]
	add_child(holder)
	var entry := {"holder": holder, "asset": asset, "levels": []}
	for i in 3:
		var model: Node3D = load("res://assets/%s_lod%d.glb" % [asset, i]).instantiate()
		model.visible = i == 0
		holder.add_child(model)
		entry["levels"].append(model)
	swappable.append(entry)
	return holder


func _hud() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	hud = Label.new()
	hud.position = Vector2(14, 10)
	hud.add_theme_font_size_override("font_size", 19)
	hud.add_theme_color_override("font_outline_color", Color.BLACK)
	hud.add_theme_constant_override("outline_size", 6)
	layer.add_child(hud)
	var centre := CenterContainer.new()
	centre.set_anchors_preset(Control.PRESET_FULL_RECT)
	centre.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer.add_child(centre)
	panel = PanelContainer.new()
	var back := StyleBoxFlat.new()
	back.bg_color = Color(0.04, 0.05, 0.08, 0.86)
	back.set_corner_radius_all(14)
	back.set_content_margin_all(24)
	panel.add_theme_stylebox_override("panel", back)
	centre.add_child(panel)
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 14)
	panel.add_child(column)
	banner = Label.new()
	banner.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	banner.add_theme_font_size_override("font_size", 24)
	banner.add_theme_color_override("font_outline_color", Color.BLACK)
	banner.add_theme_constant_override("outline_size", 10)
	column.add_child(banner)
	button = Button.new()
	button.add_theme_font_size_override("font_size", 24)
	button.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	button.focus_mode = Control.FOCUS_NONE
	button.pressed.connect(_start)
	column.add_child(button)


func _say(text: String, action: String) -> void:
	banner.text = text
	button.text = action
	panel.visible = true


func _start() -> void:
	state = "play"
	time_left = TIME_LIMIT
	hearts = 3
	invulnerable = 1.0
	player_pos = START
	for r in relics:
		r["taken"] = false
		r["node"].visible = true
	for g in guardians:
		g["pos"] = g["route"][0]
		g["goal"] = 1
	panel.visible = false
	if not sounds["ambient"].playing:
		sounds["ambient"].play()


func _unhandled_key_input(event: InputEvent) -> void:
	if not event.pressed or event.echo:
		return
	var code: int = event.physical_keycode
	if code in [KEY_SPACE, KEY_ENTER] and state != "play":
		_start()
	elif code in [KEY_1, KEY_2, KEY_3]:
		lod = code - KEY_1
		for entry in swappable:
			for i in 3:
				entry["levels"][i].visible = i == lod
	elif code == KEY_N:
		maps_on = not maps_on
		for m in surfaces:
			m.normal_enabled = maps_on


func _direction() -> Vector2:
	var d := Vector2.ZERO
	if Input.is_physical_key_pressed(KEY_A) or Input.is_physical_key_pressed(KEY_LEFT):
		d.x -= 1
	if Input.is_physical_key_pressed(KEY_D) or Input.is_physical_key_pressed(KEY_RIGHT):
		d.x += 1
	if Input.is_physical_key_pressed(KEY_W) or Input.is_physical_key_pressed(KEY_UP):
		d.y -= 1
	if Input.is_physical_key_pressed(KEY_S) or Input.is_physical_key_pressed(KEY_DOWN):
		d.y += 1
	if d == Vector2.ZERO and Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT):
		var camera := get_viewport().get_camera_3d()
		var mouse := get_viewport().get_mouse_position()
		var hit = Plane(Vector3.UP, 0).intersects_ray(camera.project_ray_origin(mouse), camera.project_ray_normal(mouse))
		if hit != null:
			var to := Vector2(hit.x, hit.z) - player_pos
			if to.length() > 0.3:
				d = to
	return d.normalized()


func _blocked(p: Vector2) -> Vector2:
	p = p.clamp(Vector2(-HALF + 0.5, -HALF + 0.5), Vector2(HALF - 0.5, HALF - 0.5))
	for o in obstacles:
		var away: Vector2 = p - o[0]
		var reach: float = o[1] + 0.35
		if away.length() < reach:
			p = o[0] + away.normalized() * reach
	return p


func _process(delta: float) -> void:
	clock += delta
	for r in relics:
		r["node"].rotation.y += delta * 1.6
	if state == "play":
		_play(delta)
	var bob := absf(sin(clock * 11.0)) * 0.12 if state == "play" and _direction() != Vector2.ZERO else 0.0
	player.position = Vector3(player_pos.x, bob, player_pos.y)
	player.visible = invulnerable <= 0.0 or int(clock * 12) % 2 == 0
	var found := relics.filter(func(r): return r["taken"]).size()
	var tris := int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME))
	hud.text = "Idols %d/5   Hearts %d   Lantern %ds\nLOD%d (keys 1 2 3)   normal maps %s (key N)\n%d triangles drawn" % [
		found, hearts, ceili(time_left), lod, "on" if maps_on else "off", tris]
	report_in -= delta
	if report_in <= 0.0 and OS.has_feature("web"):
		report_in = 0.1
		var data := {"state": state, "found": found, "hearts": hearts, "time": time_left, "lod": lod, "triangles": tris,
			"player": [player_pos.x, player_pos.y],
			"relics": relics.filter(func(r): return not r["taken"]).map(func(r): return [r["pos"].x, r["pos"].y]),
			"guardians": guardians.map(func(g): return [g["pos"].x, g["pos"].y])}
		JavaScriptBridge.eval("window.gameState = %s;" % JSON.stringify(data), true)


func _play(delta: float) -> void:
	time_left -= delta
	invulnerable = maxf(0.0, invulnerable - delta)
	var d := _direction()
	if d != Vector2.ZERO:
		player_pos = _blocked(player_pos + d * 6.0 * delta)
		player.rotation.y = atan2(d.x, d.y)
	for r in relics:
		if not r["taken"] and player_pos.distance_to(r["pos"]) < 0.9:
			r["taken"] = true
			r["node"].visible = false
			sounds["pickup"].play()
	for g in guardians:
		var goal: Vector2 = g["route"][g["goal"]]
		var step: Vector2 = goal - g["pos"]
		if step.length() < 0.15:
			g["goal"] = 1 - g["goal"]
		g["pos"] += step.normalized() * 2.6 * delta
		g["node"].position = Vector3(g["pos"].x, absf(sin(clock * 5.0)) * 0.15, g["pos"].y)
		g["node"].rotation.y = atan2(step.x, step.y)
		g["node"].rotation.z = sin(clock * 5.0) * 0.08
		if invulnerable <= 0.0 and player_pos.distance_to(g["pos"]) < 1.1:
			hearts -= 1
			invulnerable = 1.8
			sounds["hit"].play()
	if relics.all(func(r): return r["taken"]):
		state = "won"
		sounds["win"].play()
		_say("All 5 idols recovered with %d seconds of light left." % ceili(time_left), "Play again (Space)")
	elif hearts <= 0:
		state = "lost"
		_say("The guardians got you.", "Try again (Space)")
	elif time_left <= 0.0:
		state = "lost"
		_say("The lantern burned out.", "Try again (Space)")
