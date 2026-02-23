import time
import cv2
import numpy as np

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from hand_slider.config import AppConfig, PointerConfig, SlideConfig
from hand_slider.controllers.platform_ctrl import make_platform_controller
from hand_slider.controllers.pointer_ctrl import PointerController
from hand_slider.controllers.slide_ctrl import SlideController
from hand_slider.tracking.detector import HandDetector
from hand_slider.tracking.hand_utils import fingers_up, hand_state, pinch_distance
from hand_slider import visualization as viz


def cv_to_qimage(frame_bgr) -> QImage:
    rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    h, w, ch = rgb.shape
    return QImage(bytes(rgb.data), w, h, ch * w, QImage.Format.Format_RGB888)


class TrackingThread(QThread):
    """
    Runs the full hand-tracking loop in a background thread.
    Replaces cv2.imshow with Qt signals so the UI can consume frames.
    """

    frame_ready    = Signal(QImage)
    indicators     = Signal(dict)
    gesture_event  = Signal(str)
    error_occurred = Signal(str)

    def __init__(self, cfg: AppConfig, parent=None):
        super().__init__(parent)
        self._cfg         = cfg
        self._stop_flag   = False
        self._pause_flag  = False

        self._pointer_ctrl = None
        self._slide_ctrl   = None

        # Pending cfg updates (applied at start of next frame)
        self._pending_pointer_cfg = None
        self._pending_slide_cfg   = None

        # Hand classification stabilization (time-based, FPS-independent).
        # A hand must be continuously detected for _HAND_ACTIVATE_SEC before
        # being processed. Brief gaps up to _HAND_GAP_TOL_SEC are tolerated.
        self._left_enter_t:  float | None = None  # when left hand first appeared
        self._left_last_t:   float | None = None  # last frame left hand was seen
        self._right_enter_t: float | None = None
        self._right_last_t:  float | None = None

    # ── Public API ────────────────────────────────────────────────────────────

    def stop(self) -> None:
        self._stop_flag = True

    def pause(self) -> None:
        self._pause_flag = True

    def resume(self) -> None:
        self._pause_flag = False

    def set_pointer_cfg(self, cfg: PointerConfig) -> None:
        self._pending_pointer_cfg = cfg

    def set_slide_cfg(self, cfg: SlideConfig) -> None:
        self._pending_slide_cfg = cfg

    # ── QThread.run ───────────────────────────────────────────────────────────

    def run(self) -> None:
        cfg = self._cfg

        # Reset time-based stability state for a clean start each run
        self._left_enter_t  = self._left_last_t  = None
        self._right_enter_t = self._right_last_t = None

        try:
            platform = make_platform_controller(cfg.slide.presentation_path)
        except Exception as exc:
            self.error_occurred.emit(f"Platform init failed: {exc}")
            return

        screen_w, screen_h = platform.get_screen_size()
        last_slide_action = ['']

        def on_gesture(event: str) -> None:
            last_slide_action[0] = 'NEXT >>>' if event == 'slide_next' else '<<< PREV'
            self.gesture_event.emit(event)

        self._pointer_ctrl = PointerController(
            platform=platform,
            pointer_cfg=cfg.pointer,
            kalman_cfg=cfg.kalman,
            on_gesture=on_gesture,
        )
        self._slide_ctrl = SlideController(
            platform=platform,
            cfg=cfg.slide,
            on_gesture=on_gesture,
        )

        cap = cv2.VideoCapture(cfg.camera.index)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH,  cfg.camera.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cfg.camera.height)
        cap.set(cv2.CAP_PROP_FPS,          cfg.camera.fps)

        if not cap.isOpened():
            self.error_occurred.emit(f"Cannot open camera {cfg.camera.index}")
            return

        try:
            with HandDetector(cfg.mediapipe) as detector:
                while not self._stop_flag:
                    # Apply pending config hot-updates
                    if self._pending_pointer_cfg is not None:
                        self._pointer_ctrl.update_cfg(self._pending_pointer_cfg)
                        self._pending_pointer_cfg = None
                    if self._pending_slide_cfg is not None:
                        self._slide_ctrl.update_cfg(self._pending_slide_cfg)
                        self._pending_slide_cfg = None

                    ok, frame = cap.read()
                    if not ok:
                        self.error_occurred.emit("Camera read failed")
                        break

                    h, w  = frame.shape[:2]
                    rgb   = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    result = detector.detect(rgb)
                    frame  = cv2.flip(frame, 1)

                    right_detected = False
                    left_detected  = False

                    # Track raw detections this frame (before stability filter)
                    raw_left = False
                    raw_right = False
                    left_landmarks = None
                    right_landmarks = None

                    seen = set()
                    for i, hand_lm in enumerate(result.hand_landmarks):
                        label = result.handedness[i][0].display_name
                        if label in seen:
                            continue
                        seen.add(label)

                        state = hand_state(hand_lm, label)
                        viz.draw_hand(frame, hand_lm, w, h, label, state, cfg.visualization)

                        if label == 'Left':
                            raw_left = True
                            left_landmarks = hand_lm
                        elif label == 'Right':
                            raw_right = True
                            right_landmarks = hand_lm

                    # ── Time-based stability (FPS-independent) ────────────────
                    # Activate after _HAND_ACTIVATE_SEC of continuous detection.
                    # Tolerate gaps up to _HAND_GAP_TOL_SEC without resetting.
                    _ACTIVATE = 0.10   # seconds to consider a hand stable
                    _GAP_TOL  = 0.067  # seconds of missing frames to tolerate

                    now_t = time.monotonic()

                    if raw_left:
                        if self._left_enter_t is None:
                            self._left_enter_t = now_t
                        self._left_last_t = now_t
                        left_stable = (now_t - self._left_enter_t) >= _ACTIVATE
                    else:
                        gap = now_t - self._left_last_t if self._left_last_t else _GAP_TOL + 1
                        if gap > _GAP_TOL:
                            self._left_enter_t = self._left_last_t = None
                            left_stable = False
                        else:
                            left_stable = (
                                self._left_enter_t is not None and
                                (self._left_last_t - self._left_enter_t) >= _ACTIVATE
                            )

                    if raw_right:
                        if self._right_enter_t is None:
                            self._right_enter_t = now_t
                        self._right_last_t = now_t
                        right_stable = (now_t - self._right_enter_t) >= _ACTIVATE
                    else:
                        gap = now_t - self._right_last_t if self._right_last_t else _GAP_TOL + 1
                        if gap > _GAP_TOL:
                            self._right_enter_t = self._right_last_t = None
                            right_stable = False
                        else:
                            right_stable = (
                                self._right_enter_t is not None and
                                (self._right_last_t - self._right_enter_t) >= _ACTIVATE
                            )

                    # Process left hand (pointer) only if stable
                    if raw_left and left_stable:
                        left_detected = True
                        if not self._pause_flag:
                            f_up      = fingers_up(left_landmarks, 'Left')
                            ptr_state = self._pointer_ctrl.update(
                                landmarks=left_landmarks,
                                frame_w=w,
                                frame_h=h,
                                screen_w=screen_w,
                                screen_h=screen_h,
                                is_pinching=pinch_distance(left_landmarks) < cfg.pointer.pinch_threshold,
                                index_up=bool(f_up[1]),
                            )
                            viz.draw_pointer_overlay(frame, ptr_state, cfg.pointer, screen_w, w)

                    # Process right hand (slides) only if stable
                    if raw_right and right_stable:
                        right_detected = True
                        if not self._pause_flag:
                            self._slide_ctrl.update(right_landmarks)

                    if not right_detected:
                        if not self._pause_flag:
                            self._slide_ctrl.update(None)

                    # Draw swipe trail on the mirrored frame
                    trail = self._slide_ctrl.swipe_trail
                    if trail:
                        viz.draw_swipe_trail(frame, trail, w, h)
                    # Reset pointer if left hand is not stable (includes not detected)
                    if not left_detected:
                        if not self._pause_flag:
                            self._pointer_ctrl.on_hand_lost()

                    if self._slide_ctrl.in_cooldown:
                        viz.draw_slide_flash(frame, last_slide_action[0], w, h)

                    viz.draw_legend(frame, h)

                    # Emit frame and indicator state
                    self.frame_ready.emit(cv_to_qimage(frame))

                    sc = self._slide_ctrl
                    self.indicators.emit({
                        # Pointer hand
                        "left":        left_detected,
                        "pinch_state": self._pointer_ctrl.pinch_state,

                        # Slide hand
                        "right":       right_detected,
                        "in_cooldown": sc.in_cooldown,

                        # ── Swipe debug info ──────────────────────────────────
                        "slide_wrist_x":          sc.wrist_x,          # 0–1, mirrored
                        "slide_swipe_dx":         sc.swipe_dx,         # –1…+1
                        "slide_swipe_disp_thresh": sc.swipe_disp_threshold,
                        "slide_swipe_speed":      sc.swipe_speed,      # units/s
                        "slide_in_grace":         sc.in_grace,
                        "slide_grace_remaining":  sc.grace_remaining,
                        "slide_grace_total":      cfg.slide.entry_grace_sec,
                        "slide_cooldown_remaining": sc.cooldown_remaining,
                        "slide_cooldown_total":     cfg.slide.cooldown_sec,
                        "slide_none_frames":      sc.none_frames_count,
                    })

        except Exception as exc:
            self.error_occurred.emit(str(exc))
        finally:
            cap.release()
            self._pointer_ctrl = None
            self._slide_ctrl   = None
