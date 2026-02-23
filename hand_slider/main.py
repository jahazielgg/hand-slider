import cv2

from hand_slider.config import AppConfig
from hand_slider.controllers.platform_ctrl import make_platform_controller
from hand_slider.controllers.pointer_ctrl import PointerController
from hand_slider.controllers.slide_ctrl import SlideController
from hand_slider.tracking.detector import HandDetector
from hand_slider.tracking.hand_utils import fingers_up, hand_state, pinch_distance
from hand_slider import visualization as viz


def run(cfg: AppConfig = None) -> None:
    if cfg is None:
        cfg = AppConfig()

    platform = make_platform_controller(cfg.slide.presentation_path)
    screen_w, screen_h = platform.get_screen_size()

    # Mutable HUD label updated by the slide callback
    last_slide_action = ['']

    def on_slide_gesture(event: str) -> None:
        last_slide_action[0] = 'NEXT >>>' if event == 'slide_next' else '<<< PREV'

    pointer_ctrl = PointerController(
        platform=platform,
        pointer_cfg=cfg.pointer,
        kalman_cfg=cfg.kalman,
    )
    slide_ctrl = SlideController(
        platform=platform,
        cfg=cfg.slide,
        on_gesture=on_slide_gesture,
    )

    cap = cv2.VideoCapture(cfg.camera.index)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  cfg.camera.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cfg.camera.height)
    cap.set(cv2.CAP_PROP_FPS,          cfg.camera.fps)

    with HandDetector(cfg.mediapipe) as detector:
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            h, w   = frame.shape[:2]
            rgb    = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = detector.detect(rgb)

            frame = cv2.flip(frame, 1)

            right_detected = False
            left_detected  = False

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
                    f_up      = fingers_up(hand_lm, label)
                    ptr_state = pointer_ctrl.update(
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
                    slide_ctrl.update(hand_lm)

            if not right_detected:
                slide_ctrl.update(None)

            trail = slide_ctrl.swipe_trail
            if trail:
                viz.draw_swipe_trail(frame, trail, w, h)
            if not left_detected:
                pointer_ctrl.on_hand_lost()

            if slide_ctrl.in_cooldown:
                viz.draw_slide_flash(frame, last_slide_action[0], w, h)

            viz.draw_legend(frame, h)

            cv2.imshow("Hand Slider", frame)
            if cv2.waitKey(1) == ord('q'):
                break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == '__main__':
    run()
