import cv2

from hand_slider.config import PointerConfig, VisualizationConfig
from hand_slider.controllers.pointer_ctrl import PointerState
from hand_slider.tracking.hand_utils import lm_to_px, KNUCKLES


def draw_hand(
    img,
    landmarks,
    frame_w: int,
    frame_h: int,
    label: str,
    state: str,
    viz_cfg: VisualizationConfig,
) -> None:
    """Render skeleton, bounding box, and label for one detected hand."""
    pts   = [lm_to_px(lm, frame_w, frame_h) for lm in landmarks]
    color = viz_cfg.box_color.get(label, (255, 255, 255))

    for s, e, c in viz_cfg.hand_connections:
        cv2.line(img, pts[s], pts[e], c, 2)
    for pt in pts:
        cv2.circle(img, pt, 5, (255, 255, 255), cv2.FILLED)
        cv2.circle(img, pt, 5, (80, 80, 80), 1)
    for k in KNUCKLES:
        cv2.circle(img, pts[k], 7, (0, 230, 255), cv2.FILLED)

    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    pad = 20
    x1, y1 = max(0, min(xs) - pad), max(0, min(ys) - pad)
    x2, y2 = min(frame_w, max(xs) + pad), min(frame_h, max(ys) + pad)
    box_col = (0, 0, 255) if state == 'closed' else (0, 255, 0) if state == 'open' else color
    cv2.rectangle(img, (x1, y1), (x2, y2), box_col, 2)
    cv2.putText(
        img,
        f"{label} [{state}]" if state else label,
        (x1, y1 - 8),
        cv2.FONT_HERSHEY_SIMPLEX, 0.7, box_col, 2,
    )


def draw_pointer_overlay(
    img,
    pointer_state: PointerState,
    pointer_cfg: PointerConfig,
    screen_w: int,
    frame_w: int,
) -> None:
    """
    Render the index-tip dot, pinch progress arc, and state label.
    Does nothing if cursor_px is None (index finger not up).
    """
    if pointer_state.cursor_px is None:
        return

    px, py = pointer_state.cursor_px
    ps     = pointer_state.pinch_state

    if ps == 'pre':
        dot_col   = (0, 200, 0)
        label_txt = "CLICK..."
        progress  = pointer_state.pinch_progress
        angle     = int(360 * progress)
        cv2.ellipse(img, (px, py), (20, 20), -90, 0, angle, (0, 255, 100), 3)
    elif ps == 'holding':
        dot_col   = (0, 60, 255)
        label_txt = "HOLDING"
    else:
        dot_col   = (0, 200, 255)
        label_txt = "POINTER"

    cv2.circle(img, (px, py), 16, dot_col, cv2.FILLED)
    cv2.circle(img, (px, py),  5, (255, 255, 255), cv2.FILLED)
    cv2.putText(img, label_txt, (px + 18, py + 5),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, dot_col, 2)

    dz_cam = int(pointer_cfg.dead_zone_px * frame_w / screen_w)
    cv2.circle(img, (px, py), dz_cam + 16, (80, 80, 80), 1)


def draw_slide_flash(img, action: str, frame_w: int, frame_h: int) -> None:
    """Render the large centered action label ('NEXT >>>' / '<<< PREV')."""
    if not action:
        return
    cv2.putText(
        img, action,
        (frame_w // 2 - 110, frame_h // 2),
        cv2.FONT_HERSHEY_DUPLEX, 1.8, (0, 255, 255), 3,
    )


def draw_swipe_trail(img, trail: list, frame_w: int, frame_h: int) -> None:
    """
    Draw the wrist position history as a fading dot trail.
    trail: list of (t, mx, y) where mx is mirrored-normalized x (0=left, 1=right).
    Dots grow and brighten toward the most recent position.
    """
    n = len(trail)
    if n < 2:
        return

    # Compute direction of overall movement for color: right=cyan, left=orange
    dx_total = trail[-1][1] - trail[0][1]
    if dx_total > 0:
        base_color = (220, 220, 0)    # cyan-ish (BGR)
    else:
        base_color = (0, 140, 255)    # orange (BGR)

    for i, (_, mx, my) in enumerate(trail):
        alpha  = (i + 1) / n                          # 0=oldest … 1=newest
        radius = max(2, int(10 * alpha))
        color  = tuple(int(c * alpha) for c in base_color)
        px = int(mx * frame_w)
        py = int(my * frame_h)
        cv2.circle(img, (px, py), radius, color, cv2.FILLED)

    # Arrow at the tip showing direction
    if n >= 2:
        _, mx1, my1 = trail[-2]
        _, mx2, my2 = trail[-1]
        p1 = (int(mx1 * frame_w), int(my1 * frame_h))
        p2 = (int(mx2 * frame_w), int(my2 * frame_h))
        cv2.arrowedLine(img, p1, p2, base_color, 2, tipLength=0.5)


def draw_legend(img, frame_h: int) -> None:
    """Render static control hints at the bottom of the frame."""
    cv2.putText(img, "R: swipe right=NEXT  swipe left=PREV",
                (10, frame_h - 40), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180, 180, 180), 1)
    cv2.putText(img, "L: index=POINTER  pinch=CLICK / HOLD",
                (10, frame_h - 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180, 180, 180), 1)
