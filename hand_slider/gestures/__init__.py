# Gesture detector catalog.
# Each module exposes a detector with the same interface:
#   push(landmarks) -> Optional['next' | 'prev']
#   reset()
#   trail, window_dx, window_speed, tip_x (or wrist_x) debug properties
