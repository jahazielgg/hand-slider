import time
from dataclasses import dataclass
from typing import Callable, Optional, Tuple

import cv2
import numpy as np

from hand_slider.config import KalmanConfig, PointerConfig
from hand_slider.controllers.platform_ctrl import PlatformController
from hand_slider.tracking.hand_utils import lm_to_px


@dataclass
class PointerState:
    """
    Read-only snapshot returned by PointerController.update().
    Consumed by visualization.py to draw the correct overlay.
    """
    pinch_state: str                       # 'idle' | 'pre' | 'holding'
    cursor_px: Optional[Tuple[int, int]]   # pixel coords of index tip on frame
    pinch_progress: float                  # 0.0-1.0 during 'pre' phase


class PointerController:
    """
    Manages left-hand pointer control.

    Responsibilities:
      - Kalman filtering of raw index-tip screen coordinates
      - Dead-zone suppression of micro-tremor
      - Pinch state machine: idle → pre → holding (click vs drag)
      - Delegates all OS calls to the injected PlatformController

    on_gesture callback events:
      'pinch_click'      - released before pinch_hold_sec → single click fired
      'pinch_hold_start' - held >= pinch_hold_sec → mouse button went down
      'pinch_hold_end'   - pinch released from hold → mouse button went up
      'pointer_lost'     - left hand disappeared while holding (safety release)
    """

    def __init__(
        self,
        platform: PlatformController,
        pointer_cfg: PointerConfig,
        kalman_cfg: KalmanConfig,
        on_gesture: Optional[Callable[[str], None]] = None,
    ):
        self._platform   = platform
        self._cfg        = pointer_cfg
        self._on_gesture = on_gesture or (lambda _: None)

        self._kalman    = self._make_kalman(kalman_cfg)
        self._kalman_ok = False

        self._pinch_state = 'idle'
        self._pinch_start = 0.0
        self._click_last  = 0.0

        self._cur_mx, self._cur_my = platform.get_cursor_pos()

    # ── Public API ────────────────────────────────────────────────────────────

    def update(
        self,
        landmarks,
        frame_w: int,
        frame_h: int,
        screen_w: int,
        screen_h: int,
        is_pinching: bool,
        index_up: bool,
    ) -> PointerState:
        """
        Process one frame of left-hand landmarks.
        Returns a PointerState consumed by visualization.
        """
        if not index_up:
            return PointerState(
                pinch_state=self._pinch_state,
                cursor_px=None,
                pinch_progress=0.0,
            )

        now = time.monotonic()

        # Map normalised tip to screen coords (mirrored)
        tip   = landmarks[8]
        raw_x = int((1.0 - tip.x) * screen_w)
        raw_y = int(tip.y * screen_h)

        # Kalman smooth + dead zone
        kx, ky = self._kalman_update(raw_x, raw_y)
        mx, my = self._dead_zone(kx, ky, self._cur_mx, self._cur_my,
                                 self._cfg.dead_zone_px)
        self._platform.set_cursor_pos(mx, my)
        self._cur_mx, self._cur_my = mx, my

        self._run_pinch_sm(is_pinching, now)

        pinch_progress = 0.0
        if self._pinch_state == 'pre':
            pinch_progress = min(
                (now - self._pinch_start) / self._cfg.pinch_hold_sec, 1.0
            )

        return PointerState(
            pinch_state=self._pinch_state,
            cursor_px=lm_to_px(tip, frame_w, frame_h),
            pinch_progress=pinch_progress,
        )

    def on_hand_lost(self) -> None:
        """Release mouse if left hand disappears mid-hold."""
        if self._pinch_state == 'holding':
            self._platform.mouse_up()
            self._pinch_state = 'idle'
            self._on_gesture('pointer_lost')
        # Reset Kalman so the cursor doesn't jump when the hand reappears
        self._kalman_ok = False

    def update_cfg(self, cfg: PointerConfig) -> None:
        """Hot-update pointer config (GIL-safe; at most one frame uses old cfg)."""
        self._cfg = cfg

    @property
    def pinch_state(self) -> str:
        return self._pinch_state

    # ── Private helpers ───────────────────────────────────────────────────────

    def _run_pinch_sm(self, is_pinching: bool, now: float) -> None:
        cfg = self._cfg
        if self._pinch_state == 'idle':
            if is_pinching and (now - self._click_last) > cfg.click_cooldown_sec:
                self._pinch_state = 'pre'
                self._pinch_start = now

        elif self._pinch_state == 'pre':
            if not is_pinching:
                self._platform.mouse_down()
                time.sleep(0.04)
                self._platform.mouse_up()
                self._click_last  = now
                self._pinch_state = 'idle'
                self._on_gesture('pinch_click')
            elif now - self._pinch_start >= cfg.pinch_hold_sec:
                self._platform.mouse_down()
                self._pinch_state = 'holding'
                self._on_gesture('pinch_hold_start')

        elif self._pinch_state == 'holding':
            if not is_pinching:
                self._platform.mouse_up()
                self._click_last  = now
                self._pinch_state = 'idle'
                self._on_gesture('pinch_hold_end')

    @staticmethod
    def _make_kalman(cfg: KalmanConfig) -> cv2.KalmanFilter:
        kf = cv2.KalmanFilter(4, 2)
        kf.measurementMatrix   = np.array([[1, 0, 0, 0],
                                           [0, 1, 0, 0]], np.float32)
        kf.transitionMatrix    = np.array([[1, 0, 1, 0],
                                           [0, 1, 0, 1],
                                           [0, 0, 1, 0],
                                           [0, 0, 0, 1]], np.float32)
        kf.processNoiseCov     = np.eye(4, dtype=np.float32) * cfg.process_noise
        kf.measurementNoiseCov = np.eye(2, dtype=np.float32) * cfg.measurement_noise
        kf.errorCovPost        = np.eye(4, dtype=np.float32)
        return kf

    def _kalman_update(self, raw_x: int, raw_y: int) -> Tuple[int, int]:
        meas = np.array([[np.float32(raw_x)], [np.float32(raw_y)]])
        if not self._kalman_ok:
            self._kalman.statePre = np.array(
                [[np.float32(raw_x)], [np.float32(raw_y)], [0.], [0.]], np.float32
            )
            self._kalman_ok = True
        self._kalman.correct(meas)
        pred = self._kalman.predict()
        return int(pred[0][0]), int(pred[1][0])

    @staticmethod
    def _dead_zone(tx: int, ty: int, cx: int, cy: int, radius: int) -> Tuple[int, int]:
        dx, dy = tx - cx, ty - cy
        dist   = (dx * dx + dy * dy) ** 0.5
        if dist < radius:
            return cx, cy
        scale = (dist - radius) / dist
        return int(cx + dx * scale), int(cy + dy * scale)
