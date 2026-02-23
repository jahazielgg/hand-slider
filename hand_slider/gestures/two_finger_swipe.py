"""
TwoFingerSwipeDetector — start/end pose implementation.

Records the hand position when the two-finger pose is entered, then fires
as soon as the displacement threshold is crossed. Works at any gesture speed.
"""

import math
import time
from collections import deque
from typing import Deque, List, Optional, Tuple

from hand_slider.config import SlideConfig
from hand_slider.tracking.hand_utils import fingers_up

# Frames the pose must be continuously held before start_x is locked.
# Prevents entry motion from being counted as part of the swipe.
_POSE_SETTLE_FRAMES = 3

# Maximum trail length to keep in memory while holding the pose.
_TRAIL_MAXLEN = 90  # ~3 s at 30 fps


class TwoFingerSwipeDetector:
    """
    Detects horizontal swipes performed with index + middle fingers raised.

    Returns 'next' (swipe right) or 'prev' (swipe left) when:
      1. Both index and middle fingers are up (peace / scissors pose)
      2. Pose has been held for _POSE_SETTLE_FRAMES (debounce on entry)
      3. |dx| from pose-start to current >= displacement threshold
      4. |dx|/(|dx|+|dy|) >= swipe_direction_ratio (mostly horizontal)

    Fires the moment the threshold is crossed — no minimum speed required.
    Resets when the pose is broken or after a gesture fires.
    """

    def __init__(self, cfg: SlideConfig):
        self._cfg = cfg
        self._pose_frames    = 0               # consecutive frames pose is held
        self._start_x: Optional[float] = None
        self._start_y: Optional[float] = None
        self._start_t: Optional[float] = None
        self._ema_x: Optional[float] = None
        self._ema_y: Optional[float] = None
        self._pose_missing_frames = 0
        self._last_hand_width: Optional[float] = None
        self._last_disp_threshold = cfg.swipe_min_displacement
        self._trail: Deque[Tuple[float, float, float]] = deque(maxlen=_TRAIL_MAXLEN)

    # ── Public ────────────────────────────────────────────────────────────────

    def push(self, landmarks) -> Optional[str]:
        """
        landmarks: MediaPipe landmark list for the right hand.
        Returns 'next', 'prev', or None.
        """
        # Gate: index AND middle must be raised
        f_up = fingers_up(landmarks, 'Right')
        pose_ok = bool(f_up[1] and f_up[2])

        if not pose_ok:
            self._pose_missing_frames += 1
            if self._pose_missing_frames > self._cfg.swipe_pose_grace_frames:
                self._reset_pose()
            return None
        self._pose_missing_frames = 0
        self._pose_frames += 1

        # Tracked point: midpoint of index-tip (8) and middle-tip (12), mirrored
        raw_x = 1.0 - (landmarks[8].x + landmarks[12].x) / 2.0
        raw_y =       (landmarks[8].y + landmarks[12].y) / 2.0

        # Palm width proxy for adaptive threshold
        idx_mcp = landmarks[5]
        pnk_mcp = landmarks[17]
        self._last_hand_width = math.hypot(
            idx_mcp.x - pnk_mcp.x, idx_mcp.y - pnk_mcp.y
        )

        # EMA smoothing
        alpha = min(1.0, max(0.0, self._cfg.swipe_smoothing_alpha))
        if self._ema_x is None:
            self._ema_x, self._ema_y = raw_x, raw_y
        else:
            self._ema_x = alpha * raw_x + (1.0 - alpha) * self._ema_x
            self._ema_y = alpha * raw_y + (1.0 - alpha) * self._ema_y

        now = time.monotonic()
        self._trail.append((now, self._ema_x, self._ema_y))

        # Debounce: wait for pose to settle before locking start position
        if self._pose_frames < _POSE_SETTLE_FRAMES:
            return None

        # Lock start position on the first frame after settle
        if self._start_x is None:
            self._start_x = self._ema_x
            self._start_y = self._ema_y
            self._start_t = now
            return None

        dx = self._ema_x - self._start_x
        dy = self._ema_y - self._start_y
        adx, ady = abs(dx), abs(dy)
        total = adx + ady

        if total < 1e-6:
            return None

        # ① Directionality
        if adx / total < self._cfg.swipe_direction_ratio:
            return None

        # ② Displacement (optionally hand-scale adaptive)
        disp_threshold = self._cfg.swipe_min_displacement
        if (self._cfg.swipe_use_hand_scale
                and self._last_hand_width
                and self._last_hand_width > 1e-6):
            disp_threshold = (self._cfg.swipe_min_displacement_handwidths
                              * self._last_hand_width)
        self._last_disp_threshold = disp_threshold

        if adx < disp_threshold:
            return None

        # Confirmed — reset so the same motion can't re-trigger
        direction = 'next' if dx > 0 else 'prev'
        self._reset_pose()
        return direction

    def update_cfg(self, cfg: SlideConfig) -> None:
        """Hot-update swipe config (GIL-safe)."""
        self._cfg = cfg

    def reset(self) -> None:
        self._reset_pose()
        self._last_hand_width = None
        self._last_disp_threshold = self._cfg.swipe_min_displacement

    # ── Private ───────────────────────────────────────────────────────────────

    def _reset_pose(self) -> None:
        self._pose_frames         = 0
        self._start_x             = None
        self._start_y             = None
        self._start_t             = None
        self._ema_x               = None
        self._ema_y               = None
        self._pose_missing_frames = 0
        self._trail.clear()

    # ── Debug properties ──────────────────────────────────────────────────────

    @property
    def trail(self) -> List[Tuple[float, float, float]]:
        """Current trail as (t, mx, y) for visualization."""
        return list(self._trail)

    @property
    def window_dx(self) -> float:
        """Displacement from pose start to current position."""
        if self._start_x is None or self._ema_x is None:
            return 0.0
        return self._ema_x - self._start_x

    @property
    def window_speed(self) -> float:
        """Average speed since pose start in normalized units per second."""
        if self._start_t is None:
            return 0.0
        dt = time.monotonic() - self._start_t
        return abs(self.window_dx) / dt if dt > 1e-6 else 0.0

    @property
    def tip_x(self) -> Optional[float]:
        """Most recent mirrored fingertip midpoint x, or None if no pose."""
        return self._ema_x

    @property
    def displacement_threshold(self) -> float:
        """Current displacement threshold in normalized x units."""
        return self._last_disp_threshold
