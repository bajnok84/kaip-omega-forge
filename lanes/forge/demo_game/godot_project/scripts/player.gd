extends Area3D

signal orb_collected
signal hazard_hit

const MOVE_SPEED := 9.0
const LANE_BOUNDS_X := 4.2

var target_x: float = 0.0
var is_active: bool = true


func _ready() -> void:
	area_entered.connect(_on_area_entered)


func _unhandled_input(event: InputEvent) -> void:
	if not is_active:
		return
	if event is InputEventScreenDrag:
		var drag := event as InputEventScreenDrag
		target_x = clampf(target_x + drag.relative.x * 0.015, -LANE_BOUNDS_X, LANE_BOUNDS_X)
	elif event is InputEventScreenTouch and event.pressed:
		var touch := event as InputEventScreenTouch
		var vp_width: float = get_viewport().get_visible_rect().size.x
		var norm_x: float = (touch.position.x / maxf(vp_width, 1.0)) * 2.0 - 1.0
		target_x = clampf(norm_x * LANE_BOUNDS_X, -LANE_BOUNDS_X, LANE_BOUNDS_X)


func _process(delta: float) -> void:
	if not is_active:
		return
	var axis := Input.get_axis("ui_left", "ui_right")
	if not is_zero_approx(axis):
		target_x = clampf(target_x + axis * MOVE_SPEED * delta, -LANE_BOUNDS_X, LANE_BOUNDS_X)
	position.x = lerpf(position.x, target_x, minf(1.0, delta * 14.0))


func reset_player() -> void:
	target_x = 0.0
	position.x = 0.0
	is_active = true


func _on_area_entered(other: Area3D) -> void:
	if not is_active:
		return
	if other.is_in_group("orbs"):
		other.queue_free()
		orb_collected.emit()
	elif other.is_in_group("hazards"):
		other.queue_free()
		hazard_hit.emit()
