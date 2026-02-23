import time
from dataclasses import dataclass
from typing import Optional

import mediapipe as mp

from hand_slider.config import MediaPipeConfig


@dataclass
class DetectionResult:
    """
    Framework-agnostic result from one frame of detection.
    Avoids leaking MediaPipe types into controller logic.
    """
    hand_landmarks: list   # list of landmark lists (one per hand)
    handedness: list       # parallel list of handedness results


class HandDetector:
    """
    Wraps MediaPipe HandLandmarker in VIDEO running mode.
    Use as a context manager:

        with HandDetector(cfg.mediapipe) as detector:
            result = detector.detect(rgb_frame)
    """

    def __init__(self, cfg: MediaPipeConfig):
        self._cfg = cfg
        self._landmarker = None

    def __enter__(self) -> "HandDetector":
        BaseOptions           = mp.tasks.BaseOptions
        HandLandmarker        = mp.tasks.vision.HandLandmarker
        HandLandmarkerOptions = mp.tasks.vision.HandLandmarkerOptions
        VisionRunningMode     = mp.tasks.vision.RunningMode

        options = HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=self._cfg.model_path),
            running_mode=VisionRunningMode.VIDEO,
            num_hands=self._cfg.num_hands,
            min_hand_detection_confidence=self._cfg.detection_confidence,
            min_hand_presence_confidence=self._cfg.presence_confidence,
            min_tracking_confidence=self._cfg.tracking_confidence,
        )
        self._landmarker = HandLandmarker.create_from_options(options).__enter__()
        return self

    def __exit__(self, *args):
        if self._landmarker:
            self._landmarker.__exit__(*args)

    def detect(self, rgb_frame) -> DetectionResult:
        """
        Run inference on one RGB frame (numpy array, already converted by caller).
        Returns DetectionResult with empty lists if no hands are found.
        """
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        ts_ms    = int(time.time() * 1000)
        raw      = self._landmarker.detect_for_video(mp_image, ts_ms)
        return DetectionResult(
            hand_landmarks=raw.hand_landmarks or [],
            handedness=raw.handedness or [],
        )
