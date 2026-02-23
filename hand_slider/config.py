import json
from pathlib import Path
from dataclasses import dataclass, field, asdict, fields
from typing import Dict, Tuple, Union


@dataclass
class CameraConfig:
    index: int = 0
    width: int = 640
    height: int = 480
    fps: int = 30


@dataclass
class MediaPipeConfig:
    model_path: str = "hand_landmarker.task"
    num_hands: int = 2
    detection_confidence: float = 0.5
    presence_confidence: float = 0.5
    tracking_confidence: float = 0.5


@dataclass
class KalmanConfig:
    process_noise: float = 0.03
    measurement_noise: float = 1.5


@dataclass
class PointerConfig:
    dead_zone_px: int = 10
    pinch_threshold: float = 0.06
    pinch_hold_sec: float = 0.35
    click_cooldown_sec: float = 0.45


@dataclass
class SlideConfig:
    cooldown_sec: float = 0.5
    entry_grace_sec: float = 0.3
    presentation_path: str = ""
    # ── Swipe detection ───────────────────────────────────────────────────────
    swipe_window_sec: float = 0.4        # time window for accumulating movement
    swipe_min_displacement: float = 0.06  # min normalized x travel (0–1 scale)
    swipe_min_displacement_handwidths: float = 1.25  # min x travel in palm-width units
    swipe_min_speed: float = 0.25        # min displacement / second
    swipe_direction_ratio: float = 0.65  # fraction of movement that must be horizontal
    swipe_pose_grace_frames: int = 2     # tolerate brief pose loss before clearing
    swipe_smoothing_alpha: float = 0.70  # EMA smoothing for tracked swipe point
    swipe_use_hand_scale: bool = True    # use hand-size-normalized displacement threshold


@dataclass
class VisualizationConfig:
    hand_connections: list = field(default_factory=lambda: [
        (0, 1, (200, 50, 200)), (1, 2, (200, 50, 200)), (2, 3, (200, 50, 200)), (3, 4, (200, 50, 200)),
        (0, 5, (255, 80, 0)),   (5, 6, (255, 80, 0)),   (6, 7, (255, 80, 0)),   (7, 8, (255, 80, 0)),
        (0, 9, (0, 200, 80)),   (9, 10, (0, 200, 80)),  (10, 11, (0, 200, 80)), (11, 12, (0, 200, 80)),
        (0, 13, (0, 200, 200)), (13, 14, (0, 200, 200)), (14, 15, (0, 200, 200)), (15, 16, (0, 200, 200)),
        (0, 17, (0, 60, 255)),  (17, 18, (0, 60, 255)), (18, 19, (0, 60, 255)), (19, 20, (0, 60, 255)),
        (5, 9, (220, 220, 220)), (9, 13, (220, 220, 220)), (13, 17, (220, 220, 220)),
    ])
    box_color: Dict[str, Tuple[int, int, int]] = field(
        default_factory=lambda: {'Right': (255, 120, 0), 'Left': (0, 200, 100)}
    )


@dataclass
class AppConfig:
    camera: CameraConfig = field(default_factory=CameraConfig)
    mediapipe: MediaPipeConfig = field(default_factory=MediaPipeConfig)
    kalman: KalmanConfig = field(default_factory=KalmanConfig)
    pointer: PointerConfig = field(default_factory=PointerConfig)
    slide: SlideConfig = field(default_factory=SlideConfig)
    visualization: VisualizationConfig = field(default_factory=VisualizationConfig)

    @classmethod
    def from_json(cls, path: Union[str, Path]) -> "AppConfig":
        """Load config from JSON, falling back to defaults for missing/unknown keys."""
        data = json.loads(Path(path).read_text())
        cfg = cls()
        section_map = {
            "camera": CameraConfig,
            "mediapipe": MediaPipeConfig,
            "kalman": KalmanConfig,
            "pointer": PointerConfig,
            "slide": SlideConfig,
        }
        for key, klass in section_map.items():
            if key in data:
                known = {f.name for f in fields(klass)}
                valid = {k: v for k, v in data[key].items() if k in known}
                setattr(cfg, key, klass(**valid))
        return cfg

    def to_json(self, path: Union[str, Path]) -> None:
        """Persist user-facing config sections to JSON (visualization excluded)."""
        data = {
            k: v for k, v in asdict(self).items()
            if k != "visualization"
        }
        Path(path).write_text(json.dumps(data, indent=2))
