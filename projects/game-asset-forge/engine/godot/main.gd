extends Node3D
# Unzip an engine pack into res://pack/ and press play.

func _ready() -> void:
	var camera := Camera3D.new()
	add_child(camera)
	camera.look_at_from_position(Vector3(0, 2.5, 6), Vector3.ZERO)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, 30, 0)
	add_child(sun)
	var failed := false
	var x := -1.8
	for file in ["crystal.glb", "rock.glb"]:
		var model := load_glb("res://pack/" + file)
		if model == null:
			push_error("could not load " + file)
			failed = true
			continue
		add_child(model)
		model.position.x = x
		x += 3.6
		var meshes := model.find_children("*", "MeshInstance3D", true, false)
		for i in meshes.size():
			meshes[i].visible = i == 0
		var players := model.find_children("*", "AnimationPlayer", true, false)
		for player in players:
			for clip in player.get_animation_list():
				player.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
				player.play(clip)
		var tris: int = meshes[0].mesh.surface_get_array_index_len(0) / 3
		print("%s: %d meshes, LOD0 %d tris, %d animation player(s)" % [file, meshes.size(), tris, players.size()])
	if "--check" in OS.get_cmdline_user_args():
		get_tree().quit(1 if failed else 0)

func load_glb(path: String) -> Node3D:
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	if doc.append_from_file(path, state) != OK:
		return null
	return doc.generate_scene(state) as Node3D
