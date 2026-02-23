"""
TwoFingerSwipeDetector — sprint 2 gesture (active implementation).

Requires index finger (lm 8) AND middle finger (lm 12) to be raised
on the right hand.  When the pose is broken the buffer clears instantly,
making the gesture intentional and distinguishable from natural speech
movement.

Tracked point: midpoint of index-tip and middle-tip (mirrored).
"""

import time
import math
from collections import deque
from typing import List, Optional, Tuple

from hand_slider.config import SlideConfig
from hand_slider.tracking.hand_utils import fingers_up


class TwoFingerSwipeDetector:
    """
    Detects horizontal swipes performed with index + middle fingers raised.

    Returns 'next' (swipe right) or 'prev' (swipe left) when:
      1. Both index and middle fingers are up (peace / scissors pose)
      2. |dx| >= swipe_min_displacement  (enough travel)
      3. |dx|/dt >= swipe_min_speed      (fast enough)
      4. |dx|/(|dx|+|dy|) >= swipe_direction_ratio  (mostly horizontal)

    Buffer is cleared immediately when the finger pose is broken, so
    entering the pose always starts a fresh swipe window.
    """

    def __init__(self, cfg: SlideConfig):
        self._cfg = cfg
        self._buf: deque = deque()  # (timestamp, mx, y)
        self._pose_missing_frames = 0
        self._ema_mx: Optional[float] = None
        self._ema_my: Optional[float] = None
        self._last_hand_width: Optional[float] = None
        self._last_disp_threshold = cfg.swipe_min_displacement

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
                self.reset()
            return None
        self._pose_missing_frames = 0

        # Tracked point: midpoint of index-tip (8) and middle-tip (12), mirrored
        raw_mx = 1.0 - (landmarks[8].x + landmarks[12].x) / 2.0
        raw_my =       (landmarks[8].y + landmarks[12].y) / 2.0

        # Palm width proxy in normalized space (MCP index ↔ MCP pinky)
        idx_mcp = landmarks[5]
        pnk_mcp = landmarks[17]
        self._last_hand_width = math.hypot(idx_mcp.x - pnk_mcp.x, idx_mcp.y - pnk_mcp.y)

        # EMA smoothing to reduce micro-jitter in the swipe trajectory
        alpha = min(1.0, max(0.0, float(self._cfg.swipe_smoothing_alpha)))
        if self._ema_mx is None:
            self._ema_mx, self._ema_my = raw_mx, raw_my
        else:
            self._ema_mx = alpha * raw_mx + (1.0 - alpha) * self._ema_mx
            self._ema_my = alpha * raw_my + (1.0 - alpha) * self._ema_my
        mx, my = self._ema_mx, self._ema_my

        now = time.time()
        self._buf.append((now, mx, my))

        # Prune entries outside the sliding window
        cutoff = now - self._cfg.swipe_window_sec
        while self._buf and self._buf[0][0] < cutoff:
            self._buf.popleft()

        if len(self._buf) < 2:
            return None

        t0, x0, y0 = self._buf[0]
        dt = now - t0
        if dt < 0.03:          # window too young (~1.5 frames @ 30 fps)
            return None

        dx = mx - x0
        dy = my - y0
        adx, ady = abs(dx), abs(dy)
        total = adx + ady

        if total < 1e-6:
            return None

        # ① Directionality
        if adx / total < self._cfg.swipe_direction_ratio:
            return None

        # ② Displacement (optionally hand-scale adaptive)
        disp_threshold = self._cfg.swipe_min_displacement
        if self._cfg.swipe_use_hand_scale and self._last_hand_width and self._last_hand_width > 1e-6:
            disp_threshold = self._cfg.swipe_min_displacement_handwidths * self._last_hand_width
        self._last_disp_threshold = disp_threshold
        if adx < disp_threshold:
            return None

        # ③ Speed
        if adx / dt < self._cfg.swipe_min_speed:
            return None

        # Confirmed — clear so the same motion can't re-trigger
        direction = 'next' if dx > 0 else 'prev'
        self._buf.clear()
        return direction

    def reset(self) -> None:
        self._buf.clear()
        self._pose_missing_frames = 0
        self._ema_mx = None
        self._ema_my = None
        self._last_hand_width = None
        self._last_disp_threshold = self._cfg.swipe_min_displacement

    # ── Debug properties ──────────────────────────────────────────────────────

    @property
    def trail(self) -> List[Tuple[float, float, float]]:
        """Current window as list of (t, mx, y) for visualization."""
        return list(self._buf)

    @property
    def window_dx(self) -> float:
        """Accumulated x displacement over the current window."""
        if len(self._buf) < 2:
            return 0.0
        return self._buf[-1][1] - self._buf[0][1]

    @property
    def window_speed(self) -> float:
        """Current |dx|/dt in normalized units per second."""
        if len(self._buf) < 2:
            return 0.0
        dt = self._buf[-1][0] - self._buf[0][0]
        return abs(self.window_dx) / dt if dt > 1e-6 else 0.0

    @property
    def tip_x(self) -> Optional[float]:
        """Most recent mirrored fingertip midpoint x, or None if buffer is empty."""
        return self._buf[-1][1] if self._buf else None

    @property
    def displacement_threshold(self) -> float:
        """Current displacement threshold in normalized x units."""
        return self._last_disp_threshold
