from typing import List, Tuple

FINGER_TIPS = [8, 12, 16, 20]
FINGER_PIPS = [6, 10, 14, 18]
THUMB_TIP   = 4
THUMB_MCP   = 2
KNUCKLES    = [5, 9, 13, 17]


def lm_to_px(lm, frame_w: int, frame_h: int) -> Tuple[int, int]:
    """
    Convert a normalized MediaPipe landmark to mirrored pixel coords.
    Mirrors on x so the camera preview matches the user's natural perspective.
    """
    return (frame_w - int(lm.x * frame_w)), int(lm.y * frame_h)


def fingers_up(landmarks, handedness_label: str) -> List[int]:
    """
    Return [thumb, index, middle, ring, pinky] as 1/0.
    Thumb uses x-axis comparison; fingers use y-axis (tip above pip = up).
    handedness_label must be 'Left' or 'Right' (MediaPipe's label, which is
    mirrored relative to the user's actual hand).
    """
    result = []
    if handedness_label == 'Right':
        result.append(1 if landmarks[THUMB_TIP].x < landmarks[THUMB_MCP].x else 0)
    else:
        result.append(1 if landmarks[THUMB_TIP].x > landmarks[THUMB_MCP].x else 0)
    for tip, pip in zip(FINGER_TIPS, FINGER_PIPS):
        result.append(1 if landmarks[tip].y < landmarks[pip].y else 0)
    return result


def hand_state(landmarks, handedness_label: str) -> str:
    """
    Classify hand gesture as 'open', 'closed', or 'neutral'.
    Uses the four non-thumb fingers (thumb excluded from count).

    Thresholds:
      >= 3 fingers up  → 'open'   (covers natural relaxed open palm)
      == 0 fingers up  → 'closed' (requires a proper fist, not just curled pinky)
      1–2 fingers up   → 'neutral' (transition zone; never triggers a slide)
    """
    count = sum(fingers_up(landmarks, handedness_label)[1:])
    if count >= 3:
        return 'open'
    if count == 0:
        return 'closed'
    return 'neutral'


def pinch_distance(landmarks) -> float:
    """
    Normalised Euclidean distance between thumb tip (4) and index tip (8).
    Returns a float in roughly [0.0, 0.3]. Values < PINCH_THRESH indicate a pinch.
    """
    t, i = landmarks[4], landmarks[8]
    return ((t.x - i.x) ** 2 + (t.y - i.y) ** 2) ** 0.5
