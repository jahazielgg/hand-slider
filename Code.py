# This app will use your built-in webcam to control your slides presentation.
# Cross-platform: Windows (PowerPoint COM) and macOS (AppleScript + pyautogui)
#
# Windows requirements: pip install opencv-python mediapipe pywin32
# macOS requirements:   pip install opencv-python mediapipe pyautogui
#
# Download hand_landmarker.task and place it in the same folder:
# https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task

import sys
import cv2
import numpy as np
import mediapipe as mp
import time

IS_WINDOWS = sys.platform == 'win32'
IS_MAC     = sys.platform == 'darwin'

# ── Presentation file path (edit for your system) ─────────────────────────────
PRESENTATION_PATH = (
    r"/Users/jahaziel/Library/Mobile Documents/com~apple~Keynote/Documents/slides-test.key"  if IS_WINDOWS else
    "/Users/jahaziel/Library/Mobile Documents/com~apple~Keynote/Documents/slides-test.key"
)

# ── Platform setup ────────────────────────────────────────────────────────────
if IS_WINDOWS:
    import win32com.client
    import win32api
    import win32con
    import ctypes

    _app  = win32com.client.Dispatch("PowerPoint.Application")
    _pres = _app.Presentations.Open(PRESENTATION_PATH)
    print(_pres.Name)
    _pres.SlideShowSettings.Run()

    def get_screen_size():
        return (ctypes.windll.user32.GetSystemMetrics(0),
                ctypes.windll.user32.GetSystemMetrics(1))

    def get_cursor_pos():
        return win32api.GetCursorPos()

    def set_cursor_pos(x, y):
        win32api.SetCursorPos((x, y))

    def mouse_down():
        win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0)

    def mouse_up():
        win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0)

    def slide_next():
        _pres.SlideShowWindow.View.Next()

    def slide_prev():
        _pres.SlideShowWindow.View.Previous()

elif IS_MAC:
    import subprocess
    import os
    import pyautogui
    pyautogui.FAILSAFE = False
    pyautogui.PAUSE    = 0

    # Open the presentation and start the slideshow
    if os.path.exists(PRESENTATION_PATH):
        subprocess.run(['open', '-a', 'Keynote', PRESENTATION_PATH])
        time.sleep(3)  # wait for Keynote to load
        subprocess.run(['osascript', '-e',
            'tell application "Keynote" to start front document'])
    else:
        print(f"Warning: file not found: {PRESENTATION_PATH}")
        print("Start your presentation manually before running this script.")

    def _osa(script):
        subprocess.run(['osascript', '-e', script], capture_output=True)

    def get_screen_size():
        return pyautogui.size()

    def get_cursor_pos():
        return pyautogui.position()

    def set_cursor_pos(x, y):
        pyautogui.moveTo(x, y)

    def mouse_down():
        pyautogui.mouseDown()

    def mouse_up():
        pyautogui.mouseUp()

    def slide_next():
        _osa('tell application "Keynote" to show next of front document')

    def slide_prev():
        _osa('tell application "Keynote" to show previous of front document')

else:
    raise SystemExit("Unsupported OS. Only Windows and macOS are supported.")

# ── Screen ────────────────────────────────────────────────────────────────────
screen_w, screen_h = get_screen_size()

# ── Camera ────────────────────────────────────────────────────────────────────
cap = cv2.VideoCapture(0)
cap.set(3, 900)
cap.set(4, 720)

# ── Mediapipe ─────────────────────────────────────────────────────────────────
BaseOptions           = mp.tasks.BaseOptions
HandLandmarker        = mp.tasks.vision.HandLandmarker
HandLandmarkerOptions = mp.tasks.vision.HandLandmarkerOptions
VisionRunningMode     = mp.tasks.vision.RunningMode

options = HandLandmarkerOptions(
    base_options=BaseOptions(model_asset_path='hand_landmarker.task'),
    running_mode=VisionRunningMode.VIDEO,
    num_hands=2,
    min_hand_detection_confidence=0.5,
    min_hand_presence_confidence=0.5,
    min_tracking_confidence=0.5,
)

# ── Skeleton ──────────────────────────────────────────────────────────────────
HAND_CONNECTIONS = [
    (0, 1, (200, 50, 200)), (1, 2, (200, 50, 200)), (2, 3, (200, 50, 200)), (3, 4, (200, 50, 200)),
    (0, 5, (255, 80, 0)),   (5, 6, (255, 80, 0)),   (6, 7, (255, 80, 0)),   (7, 8, (255, 80, 0)),
    (0, 9, (0, 200, 80)),   (9, 10, (0, 200, 80)),  (10, 11, (0, 200, 80)), (11, 12, (0, 200, 80)),
    (0, 13, (0, 200, 200)), (13, 14, (0, 200, 200)),(14, 15, (0, 200, 200)),(15, 16, (0, 200, 200)),
    (0, 17, (0, 60, 255)),  (17, 18, (0, 60, 255)), (18, 19, (0, 60, 255)), (19, 20, (0, 60, 255)),
    (5, 9, (220, 220, 220)), (9, 13, (220, 220, 220)), (13, 17, (220, 220, 220)),
]
BOX_COLOR    = {'Right': (255, 120, 0), 'Left': (0, 200, 100)}
FINGER_TIPS  = [8, 12, 16, 20]
FINGER_PIPS  = [6, 10, 14, 18]
THUMB_TIP, THUMB_MCP = 4, 2
KNUCKLES     = [5, 9, 13, 17]

# ── Pointer tuning ────────────────────────────────────────────────────────────
DEAD_ZONE_PX  = 10    # screen-px: tremor below this is ignored
PINCH_THRESH  = 0.06  # normalised thumb-index distance to trigger click


# ── Kalman filter (2-D position + velocity) ───────────────────────────────────
def make_kalman():
    kf = cv2.KalmanFilter(4, 2)          # state=[x,y,vx,vy]  meas=[x,y]
    kf.measurementMatrix  = np.array([[1,0,0,0],
                                      [0,1,0,0]], np.float32)
    kf.transitionMatrix   = np.array([[1,0,1,0],
                                      [0,1,0,1],
                                      [0,0,1,0],
                                      [0,0,0,1]], np.float32)
    # processNoiseCov  → higher = follows raw signal more closely (more jitter)
    # measurementNoiseCov → higher = trusts measurements less (smoother)
    kf.processNoiseCov    = np.eye(4, dtype=np.float32) * 0.03
    kf.measurementNoiseCov= np.eye(2, dtype=np.float32) * 1.5
    kf.errorCovPost       = np.eye(4, dtype=np.float32)
    return kf


kalman     = make_kalman()
kalman_ok  = False   # becomes True after first correction


def kalman_update(raw_x, raw_y):
    """Feed measurement; return smoothed (x, y)."""
    global kalman_ok
    meas = np.array([[np.float32(raw_x)], [np.float32(raw_y)]])
    if not kalman_ok:
        kalman.statePre = np.array([[np.float32(raw_x)],
                                    [np.float32(raw_y)],
                                    [0.], [0.]], np.float32)
        kalman_ok = True
    kalman.correct(meas)
    pred = kalman.predict()
    return int(pred[0][0]), int(pred[1][0])


# ── Dead zone ─────────────────────────────────────────────────────────────────
def dead_zone(tx, ty, cx, cy, radius):
    """
    If the smoothed target (tx,ty) is within `radius` px of the current
    cursor position (cx,cy), stay put.  Otherwise slide toward it, but
    subtract the dead-zone radius so there's no sudden jump.
    """
    dx, dy = tx - cx, ty - cy
    dist   = (dx*dx + dy*dy) ** 0.5
    if dist < radius:
        return cx, cy
    scale = (dist - radius) / dist
    return int(cx + dx * scale), int(cy + dy * scale)


# ── Helpers ───────────────────────────────────────────────────────────────────
def lm_to_px(lm, w, h):
    return (w - int(lm.x * w)), int(lm.y * h)


def draw_hand(img, landmarks, w, h, label, state=None):
    pts   = [lm_to_px(lm, w, h) for lm in landmarks]
    color = BOX_COLOR.get(label, (255, 255, 255))
    for s, e, c in HAND_CONNECTIONS:
        cv2.line(img, pts[s], pts[e], c, 2)
    for pt in pts:
        cv2.circle(img, pt, 5, (255, 255, 255), cv2.FILLED)
        cv2.circle(img, pt, 5, (80, 80, 80), 1)
    for k in KNUCKLES:
        cv2.circle(img, pts[k], 7, (0, 230, 255), cv2.FILLED)
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    pad = 20
    x1, y1 = max(0, min(xs)-pad), max(0, min(ys)-pad)
    x2, y2 = min(w, max(xs)+pad), min(h, max(ys)+pad)
    box_col = (0,0,255) if state=='closed' else (0,255,0) if state=='open' else color
    cv2.rectangle(img, (x1,y1), (x2,y2), box_col, 2)
    cv2.putText(img, f"{label} [{state}]" if state else label,
                (x1, y1-8), cv2.FONT_HERSHEY_SIMPLEX, 0.7, box_col, 2)


def fingers_up(landmarks, handedness_label):
    result = []
    if handedness_label == 'Right':
        result.append(1 if landmarks[THUMB_TIP].x < landmarks[THUMB_MCP].x else 0)
    else:
        result.append(1 if landmarks[THUMB_TIP].x > landmarks[THUMB_MCP].x else 0)
    for tip, pip in zip(FINGER_TIPS, FINGER_PIPS):
        result.append(1 if landmarks[tip].y < landmarks[pip].y else 0)
    return result


def hand_state(landmarks, handedness_label):
    count = sum(fingers_up(landmarks, handedness_label)[1:])
    if count >= 3: return 'open'
    if count <= 1: return 'closed'
    return 'neutral'


def pinch_distance(landmarks):
    """Normalised Euclidean distance between thumb tip and index tip."""
    t, i = landmarks[4], landmarks[8]
    return ((t.x-i.x)**2 + (t.y-i.y)**2) ** 0.5


# ── State ─────────────────────────────────────────────────────────────────────
right_prev_state = None
slide_cooldown   = False
slide_cd_end     = 0.0
last_action      = ''

# Pinch state machine: 'idle' → 'pre' → 'holding'
#   idle    : no pinch
#   pre     : pinch detected, waiting to decide click vs hold
#   holding : pinch held long enough → mouse button is down
PINCH_HOLD_SEC = 0.35   # shorter than this → click,  longer → hold/drag
CLICK_COOLDOWN = 0.45   # min seconds between clicks (prevents flicker double-fires)
pinch_state    = 'idle'
pinch_start    = 0.0
click_last     = 0.0
left_detected  = False

cur_mx, cur_my = get_cursor_pos()

# ── Main loop ─────────────────────────────────────────────────────────────────
with HandLandmarker.create_from_options(options) as landmarker:
    while True:
        success, img = cap.read()
        if not success:
            break

        h, w = img.shape[:2]

        img_rgb  = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=img_rgb)
        ts_ms    = int(time.time() * 1000)
        result   = landmarker.detect_for_video(mp_image, ts_ms)

        img = cv2.flip(img, 1)

        now = time.time()
        if slide_cooldown and now > slide_cd_end:
            slide_cooldown = False

        right_detected = False
        left_detected  = False

        if result.hand_landmarks:
            seen_labels = set()
            for i, hand_lm in enumerate(result.hand_landmarks):
                label = result.handedness[i][0].display_name
                if label in seen_labels:
                    continue   # ignore duplicate hands of the same type
                seen_labels.add(label)
                state = hand_state(hand_lm, label)

                # ── LEFT HAND ─────────────────────────────────────────────────
                if label == 'Left':
                    left_detected = True
                    draw_hand(img, hand_lm, w, h, label, state)
                    f = fingers_up(hand_lm, label)[1:]   # [index, middle, ring, pinky]

                    # Pointer mode: index finger up (regardless of other fingers)
                    if f[0] == 1:
                        tip      = hand_lm[8]
                        raw_x    = int((1 - tip.x) * screen_w)
                        raw_y    = int(tip.y        * screen_h)

                        # 1. Kalman smooth
                        kx, ky   = kalman_update(raw_x, raw_y)

                        # 2. Dead zone
                        mx, my   = dead_zone(kx, ky, cur_mx, cur_my, DEAD_ZONE_PX)
                        set_cursor_pos(mx, my)
                        cur_mx, cur_my = mx, my

                        # 3. Pinch state machine
                        is_pinching = pinch_distance(hand_lm) < PINCH_THRESH

                        if pinch_state == 'idle':
                            if is_pinching and now - click_last > CLICK_COOLDOWN:
                                pinch_state = 'pre'
                                pinch_start = now

                        elif pinch_state == 'pre':
                            if not is_pinching:
                                # Released quickly → single click
                                mouse_down()
                                time.sleep(0.04)
                                mouse_up()
                                click_last  = now
                                pinch_state = 'idle'
                            elif now - pinch_start >= PINCH_HOLD_SEC:
                                # Held long enough → enter drag mode
                                mouse_down()
                                pinch_state = 'holding'

                        elif pinch_state == 'holding':
                            if not is_pinching:
                                mouse_up()
                                click_last  = now
                                pinch_state = 'idle'

                        # Visual feedback
                        px, py = lm_to_px(tip, w, h)
                        if pinch_state == 'pre':
                            progress  = min((now - pinch_start) / PINCH_HOLD_SEC, 1.0)
                            dot_col   = (0, 200, 0)           # green → building up
                            label_txt = "CLICK..."
                            # Progress arc: shows how close to hold mode
                            axes = (20, 20)
                            angle = int(360 * progress)
                            cv2.ellipse(img, (px, py), axes, -90, 0, angle,
                                        (0, 255, 100), 3)
                        elif pinch_state == 'holding':
                            dot_col   = (0, 60, 255)           # red → holding
                            label_txt = "HOLDING"
                        else:
                            dot_col   = (0, 200, 255)          # cyan → pointer
                            label_txt = "POINTER"
                        cv2.circle(img, (px, py), 16, dot_col, cv2.FILLED)
                        cv2.circle(img, (px, py),  5, (255, 255, 255), cv2.FILLED)
                        cv2.putText(img, label_txt, (px+18, py+5),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, dot_col, 2)

                        # Dead-zone ring on camera
                        dz_cam = int(DEAD_ZONE_PX * w / screen_w)
                        cv2.circle(img, (px, py), dz_cam + 16, (80, 80, 80), 1)

                # ── RIGHT HAND ────────────────────────────────────────────────
                if label == 'Right':
                    right_detected = True
                    draw_hand(img, hand_lm, w, h, label, state)

                    if not slide_cooldown and state != 'neutral':
                        if state == 'closed' and right_prev_state == 'open':
                            print("Next")
                            slide_next()
                            last_action    = 'NEXT >>>'
                            slide_cooldown = True
                            slide_cd_end   = now + 1.2
                        elif state == 'open' and right_prev_state == 'closed':
                            print("Previous")
                            slide_prev()
                            last_action    = '<<< PREV'
                            slide_cooldown = True
                            slide_cd_end   = now + 1.2
                        right_prev_state = state

        if not right_detected:
            right_prev_state = None

        # Safety: release mouse if left hand disappeared mid-hold
        if not left_detected and pinch_state == 'holding':
            mouse_up()
            pinch_state = 'idle'

        # Action flash
        if slide_cooldown:
            cv2.putText(img, last_action, (w//2 - 110, h//2),
                        cv2.FONT_HERSHEY_DUPLEX, 1.8, (0, 255, 255), 3)

        # Legend
        cv2.putText(img, "R: fist=NEXT  open=PREV", (10, h-40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180, 180, 180), 1)
        cv2.putText(img, "L: index=POINTER  pinch=CLICK / HOLD", (10, h-18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180, 180, 180), 1)

        cv2.imshow("Image", img)
        if cv2.waitKey(1) == ord('q'):
            break

cap.release()
cv2.destroyAllWindows()
