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
                    _right_state   = ""   # raw state for debug strip

                    seen = set()
                    for i, hand_lm in enumerate(result.hand_landmarks):
                        label = result.handedness[i][0].display_name
                        if label in seen:
                            continue
                        seen.add(label)

                        state = hand_state(hand_lm, label)
                        viz.draw_hand(frame, hand_lm, w, h, label, state, cfg.visualization)

                        if label == 'Left':
                            left_detected = True
                            if not self._pause_flag:
                                f_up      = fingers_up(hand_lm, label)
                                ptr_state = self._pointer_ctrl.update(
                                    landmarks=hand_lm,
                                    frame_w=w,
                                    frame_h=h,
                                    screen_w=screen_w,
                                    screen_h=screen_h,
                                    is_pinching=pinch_distance(hand_lm) < cfg.pointer.pinch_threshold,
                                    index_up=bool(f_up[1]),
                                )
                                viz.draw_pointer_overlay(frame, ptr_state, cfg.pointer, screen_w, w)

                        elif label == 'Right':
                            right_detected = True
                            _right_state   = state
                            if not self._pause_flag:
                                self._slide_ctrl.update(hand_lm)

                    if not right_detected:
                        if not self._pause_flag:
                            self._slide_ctrl.update(None)

                    # Draw swipe trail on the mirrored frame
                    trail = self._slide_ctrl.swipe_trail
                    if trail:
                        viz.draw_swipe_trail(frame, trail, w, h)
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
