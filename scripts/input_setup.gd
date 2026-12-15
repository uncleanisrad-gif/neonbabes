class_name InputSetup
## Builds the input map in code so bindings live in one readable place.
## Button names use the Xbox layout; Godot maps PlayStation pads to the same slots
## (A = Cross, B = Circle, X = Square, Y = Triangle).

const STICK_DEADZONE := 0.2
const TRIGGER_DEADZONE := 0.4


static func setup() -> void:
	_add("move_left", [_key(KEY_A), _key(KEY_LEFT), _axis(JOY_AXIS_LEFT_X, -1.0), _btn(JOY_BUTTON_DPAD_LEFT)])
	_add("move_right", [_key(KEY_D), _key(KEY_RIGHT), _axis(JOY_AXIS_LEFT_X, 1.0), _btn(JOY_BUTTON_DPAD_RIGHT)])
	_add("move_forward", [_key(KEY_W), _key(KEY_UP), _axis(JOY_AXIS_LEFT_Y, -1.0), _btn(JOY_BUTTON_DPAD_UP)])
	_add("move_back", [_key(KEY_S), _key(KEY_DOWN), _axis(JOY_AXIS_LEFT_Y, 1.0), _btn(JOY_BUTTON_DPAD_DOWN)])
	_add("jump", [_key(KEY_SPACE), _btn(JOY_BUTTON_A)])
	_add("spin", [_key(KEY_J), _btn(JOY_BUTTON_X)])
	_add("crouch", [_key(KEY_SHIFT), _key(KEY_K), _btn(JOY_BUTTON_B), _axis(JOY_AXIS_TRIGGER_RIGHT, 1.0)], TRIGGER_DEADZONE)
	_add("special", [_key(KEY_L), _btn(JOY_BUTTON_Y)])
	_add("swap_prev", [_key(KEY_Q), _btn(JOY_BUTTON_LEFT_SHOULDER)])
	_add("swap_next", [_key(KEY_E), _btn(JOY_BUTTON_RIGHT_SHOULDER)])
	_add("toggle_crt", [_key(KEY_C), _btn(JOY_BUTTON_BACK)])
	_add("pause", [_key(KEY_ESCAPE), _key(KEY_ENTER), _btn(JOY_BUTTON_START)])


static func _add(action: StringName, events: Array, deadzone := STICK_DEADZONE) -> void:
	if InputMap.has_action(action):
		InputMap.erase_action(action)
	InputMap.add_action(action, deadzone)
	for e in events:
		InputMap.action_add_event(action, e)


static func _key(code: Key) -> InputEventKey:
	var e := InputEventKey.new()
	e.physical_keycode = code
	return e


static func _btn(index: JoyButton) -> InputEventJoypadButton:
	var e := InputEventJoypadButton.new()
	e.button_index = index
	return e


static func _axis(axis: JoyAxis, value: float) -> InputEventJoypadMotion:
	var e := InputEventJoypadMotion.new()
	e.axis = axis
	e.axis_value = value
	return e
