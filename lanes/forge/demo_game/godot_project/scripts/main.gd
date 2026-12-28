extends Node3D

const WIN_SCORE := 100
const POINTS_PER_ORB := 10
const STARTING_LIVES := 3
const LANE_BOUNDS_X := 4.2
const ORB_SPEED := 8.5
const HAZARD_SPEED := 10.5
const ORB_COLOR := Color("#00FF88")
const HAZARD_COLOR := Color("#FF3366")
const WIN_TEXT := "STAGE CLEAR!"
const LOSE_TEXT := "SIGNAL LOST"

var score: int = 0
var lives: int = STARTING_LIVES
var game_over: bool = false
var active_items: Array[Dictionary] = []

@onready var player: Area3D = $Player
@onready var spawn_timer: Timer = $SpawnTimer
@onready var score_label: Label = $HUD/ScoreLabel
@onready var lives_label: Label = $HUD/LivesLabel
@onready var status_label: Label = $HUD/StatusLabel
@onready var restart_button: Button = $HUD/RestartButton


func _ready() -> void:
	player.orb_collected.connect(_on_orb_collected)
	player.hazard_hit.connect(_on_hazard_hit)
	spawn_timer.timeout.connect(_on_spawn_timeout)
	restart_button.pressed.connect(_on_restart_pressed)
	_reset_game()


func _process(delta: float) -> void:
	if game_over:
		return
	var kept: Array[Dictionary] = []
	for item in active_items:
		var node: Area3D = item["node"]
		if not is_instance_valid(node):
			continue
		var speed: float = item["speed"]
		node.position.z += speed * delta
		if node.position.z > 6.0:
			node.queue_free()
		else:
			kept.append(item)
	active_items = kept


func _on_spawn_timeout() -> void:
	if game_over:
		return
	var is_orb := randf() < 0.62
	var item := Area3D.new()
	var col := CollisionShape3D.new()
	var shape := SphereShape3D.new()
	shape.radius = 0.45
	col.shape = shape
	item.add_child(col)
	var mesh_inst := MeshInstance3D.new()
	var mat := StandardMaterial3D.new()
	if is_orb:
		var sphere := SphereMesh.new()
		sphere.radius = 0.42
		sphere.height = 0.84
		mesh_inst.mesh = sphere
		mat.albedo_color = ORB_COLOR
		mat.emission_enabled = true
		mat.emission = ORB_COLOR
		item.add_to_group("orbs")
	else:
		var box := BoxMesh.new()
		box.size = Vector3(0.85, 0.85, 0.85)
		mesh_inst.mesh = box
		mat.albedo_color = HAZARD_COLOR
		mat.emission_enabled = true
		mat.emission = HAZARD_COLOR
		item.add_to_group("hazards")
	mesh_inst.material_override = mat
	item.add_child(mesh_inst)
	var spawn_x := randf_range(-LANE_BOUNDS_X, LANE_BOUNDS_X)
	item.position = Vector3(spawn_x, 0.5, -24.0)
	add_child(item)
	active_items.append({"node": item, "speed": ORB_SPEED if is_orb else HAZARD_SPEED})


func _on_orb_collected() -> void:
	score += POINTS_PER_ORB
	_update_hud()
	if score >= WIN_SCORE:
		_end_game(WIN_TEXT)


func _on_hazard_hit() -> void:
	lives = maxi(0, lives - 1)
	_update_hud()
	if lives <= 0:
		_end_game(LOSE_TEXT)


func _end_game(message: String) -> void:
	game_over = true
	player.is_active = false
	spawn_timer.stop()
	status_label.text = message
	status_label.visible = true
	restart_button.visible = true


func _on_restart_pressed() -> void:
	_reset_game()


func _reset_game() -> void:
	for item in active_items:
		var node: Area3D = item["node"]
		if is_instance_valid(node):
			node.queue_free()
	active_items.clear()
	score = 0
	lives = STARTING_LIVES
	game_over = false
	player.reset_player()
	status_label.visible = false
	restart_button.visible = false
	spawn_timer.start()
	_update_hud()


func _update_hud() -> void:
	score_label.text = "SCORE: %d / %d" % [score, WIN_SCORE]
	lives_label.text = "LIVES: %d" % lives
