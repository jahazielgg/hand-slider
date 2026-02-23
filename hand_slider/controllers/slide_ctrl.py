import time
from typing import Callable, List, Optional, Tuple

from hand_slider.config import SlideConfig
from hand_slider.controllers.platform_ctrl import PlatformController
from hand_slider.gestures.two_finger_swipe import TwoFingerSwipeDetector

# Consecutive undetected frames before the grace timer truly resets.
# At ~30 fps → ~0.2 s — enough to ignore momentary detection glitches.
_NONE_RESET_FRAMES = 6


class SlideController:
    """
    Manages right-hand slide navigation via two-finger horizontal swipe.

    Activation pose: index finger + middle finger raised (peace / scissors).

    Swipe RIGHT (from user's view) → slide_next
    Swipe LEFT  (from user's view) → slide_prev

    Entry grace period suppresses firing for entry_grace_sec after the hand
    first appears (avoids entry-motion false positives).
    Grace resets only after _NONE_RESET_FRAMES consecutive absent frames so
    brief detection glitches don't restart the window.
    """

    def __init__(
        self,
        platform: PlatformController,
        cfg: SlideConfig,
        on_gesture: Optional[Callable[[str], None]] = None,
    ):
        self._platform   = platform
        self._cfg        = cfg
        self._on_gesture = on_gesture or (lambda _: None)

        self._cd_end      = 0.0
        self._in_cooldown = False

        self._swipe = TwoFingerSwipeDetector(cfg)

        self._hand_entry_t: Optional[float] = None
        self._none_frames: int = 0

    # ── Public API ────────────────────────────────────────────────────────────

    def update(self, landmarks) -> None:
        """
        Call every frame with the right-hand landmark list (or None).
        landmarks[0] is the wrist; all coordinates are normalized [0,1].
        """
        now = time.monotonic()

        if self._in_cooldown and now > self._cd_end:
            self._in_cooldown = False

        # ── Hand absent ───────────────────────────────────────────────────────
        if landmarks is None:
            self._none_frames += 1
            if self._none_frames >= _NONE_RESET_FRAMES:
                self._hand_entry_t = None
                self._swipe.reset()
            return

        # ── Hand detected ─────────────────────────────────────────────────────
        self._none_frames = 0

        if self._hand_entry_t is None:
            self._hand_entry_t = now

        # During grace or cooldown: push to keep the trail alive but don't fire
        if (now - self._hand_entry_t) < self._cfg.entry_grace_sec or self._in_cooldown:
            self._swipe.push(landmarks)
            return

        direction = self._swipe.push(landmarks)
        if direction == 'next':
            self._platform.slide_next()
            self._start_cooldown(now)
            self._on_gesture('slide_next')
        elif direction == 'prev':
            self._platform.slide_prev()
            self._start_cooldown(now)
            self._on_gesture('slide_prev')

    def update_cfg(self, cfg: SlideConfig) -> None:
        """Hot-update slide config (GIL-safe)."""
        self._cfg = cfg
        self._swipe.update_cfg(cfg)

    # ── Read-only state (UI debug strip) ─────────────────────────────────────

    @property
    def in_cooldown(self) -> bool:
        return self._in_cooldown

    @property
    def cooldown_remaining(self) -> float:
        if not self._in_cooldown:
            return 0.0
        return max(0.0, self._cd_end - time.monotonic())

    @property
    def in_grace(self) -> bool:
        if self._hand_entry_t is None:
            return False
        return (time.monotonic() - self._hand_entry_t) < self._cfg.entry_grace_sec

    @property
    def grace_remaining(self) -> float:
        if self._hand_entry_t is None:
            return 0.0
        return max(0.0, self._cfg.entry_grace_sec - (time.monotonic() - self._hand_entry_t))

    @property
    def none_frames_count(self) -> int:
        return self._none_frames

    @property
    def swipe_dx(self) -> float:
        """Accumulated x displacement in current window."""
        return self._swipe.window_dx

    @property
    def swipe_speed(self) -> float:
        """Current swipe speed in normalized units per second."""
        return self._swipe.window_speed

    @property
    def swipe_disp_threshold(self) -> float:
        """Current displacement threshold used by the swipe detector."""
        return self._swipe.displacement_threshold

    @property
    def wrist_x(self) -> Optional[float]:
        """Most recent mirrored fingertip midpoint x (0=left, 1=right). None if no pose."""
        return self._swipe.tip_x

    @property
    def swipe_trail(self) -> List[Tuple[float, float, float]]:
        """Position history as (t, mx, y) for visualization."""
        return self._swipe.trail

    # ── Private ───────────────────────────────────────────────────────────────

    def _start_cooldown(self, now: float) -> None:
        self._in_cooldown = True
        self._cd_end      = now + self._cfg.cooldown_sec
