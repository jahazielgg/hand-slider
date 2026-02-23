"""
WristSwipeDetector — reference implementation (sprint 1).

Tracks the wrist landmark (lm 0) regardless of hand pose.
Any horizontal wrist movement that meets displacement + speed +
directionality thresholds triggers a slide gesture.

Kept as catalog reference; not used in the main thread.
"""

import time
from collections import deque
from typing import List, Optional, Tuple

from hand_slider.config import SlideConfig


class WristSwipeDetector:
    """
    Detects horizontal wrist swipes using a sliding time window.

    Coordinates expected: mirrored normalized space so that
    moving right on screen = increasing x (matches user's intuition).

    Returns 'next' (swipe right) or 'prev' (swipe left) when all
    three conditions are met simultaneously:
      1. |dx| >= swipe_min_displacement  (enough travel)
      2. |dx|/dt >= swipe_min_speed      (fast enough)
      3. |dx|/(|dx|+|dy|) >= direction_ratio  (mostly horizontal)
    """

    def __init__(self, cfg: SlideConfig):
        self._cfg = cfg
        self._buf: deque = deque()  # (timestamp, mirrored_x, y)

    # ── Public ────────────────────────────────────────────────────────────────

    def push(self, landmarks) -> Optional[str]:
        """
        landmarks: MediaPipe landmark list for the right hand.
        Tracks the wrist (lm 0) position.
        Returns 'next', 'prev', or None.
        """
        wrist = landmarks[0]
        mx = 1.0 - wrist.x
        my = wrist.y
        return self._push_coords(mx, my)

    def _push_coords(self, mx: float, y: float) -> Optional[str]:
        now = time.time()
        self._buf.append((now, mx, y))

        cutoff = now - self._cfg.swipe_window_sec
        while self._buf and self._buf[0][0] < cutoff:
            self._buf.popleft()

        if len(self._buf) < 2:
            return None

        t0, x0, y0 = self._buf[0]
        dt = now - t0
        if dt < 0.08:
            return None

        dx = mx - x0
        dy = y  - y0
        adx, ady = abs(dx), abs(dy)
        total = adx + ady

        if total < 1e-6:
            return None

        if adx / total < self._cfg.swipe_direction_ratio:
            return None
        if adx < self._cfg.swipe_min_displacement:
            return None
        if adx / dt < self._cfg.swipe_min_speed:
            return None

        direction = 'next' if dx > 0 else 'prev'
        self._buf.clear()
        return direction

    def reset(self) -> None:
        self._buf.clear()

    # ── Debug properties ──────────────────────────────────────────────────────

    @property
    def trail(self) -> List[Tuple[float, float, float]]:
        return list(self._buf)

    @property
    def window_dx(self) -> float:
        if len(self._buf) < 2:
            return 0.0
        return self._buf[-1][1] - self._buf[0][1]

    @property
    def window_speed(self) -> float:
        if len(self._buf) < 2:
            return 0.0
        dt = self._buf[-1][0] - self._buf[0][0]
        return abs(self.window_dx) / dt if dt > 1e-6 else 0.0

    @property
    def tip_x(self) -> Optional[float]:
        """Most recent mirrored wrist x, or None if buffer is empty."""
        return self._buf[-1][1] if self._buf else None
