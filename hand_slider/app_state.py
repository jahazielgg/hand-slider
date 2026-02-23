import json
from dataclasses import asdict
from pathlib import Path
from typing import Optional

from hand_slider.config import AppConfig, CameraConfig, MediaPipeConfig, KalmanConfig, PointerConfig, SlideConfig

_STATE_DIR  = Path.home() / ".hand_slider"
_STATE_FILE = _STATE_DIR / "state.json"
_MAX_RECENTS = 5


class AppState:
    """
    Persists recent file paths and named presets across sessions.
    State is saved to ~/.hand_slider/state.json on every change.
    """

    def __init__(self):
        self._recents: list[str] = []
        self._presets: dict[str, dict] = {}
        self._load()

    # ── Recents ───────────────────────────────────────────────────────────────

    def add_recent(self, path: str) -> None:
        path = str(path)
        if path in self._recents:
            self._recents.remove(path)
        self._recents.insert(0, path)
        self._recents = self._recents[:_MAX_RECENTS]
        self._save()

    def get_recents(self) -> list[str]:
        return list(self._recents)

    # ── Presets ───────────────────────────────────────────────────────────────

    def save_preset(self, name: str, cfg: AppConfig) -> None:
        data = asdict(cfg)
        data.pop("visualization", None)
        self._presets[name] = data
        self._save()

    def get_presets(self) -> dict[str, dict]:
        return dict(self._presets)

    def load_preset(self, name: str) -> Optional[AppConfig]:
        data = self._presets.get(name)
        if data is None:
            return None
        cfg = AppConfig()
        section_map = {
            "camera": CameraConfig,
            "mediapipe": MediaPipeConfig,
            "kalman": KalmanConfig,
            "pointer": PointerConfig,
            "slide": SlideConfig,
        }
        for key, klass in section_map.items():
            if key in data:
                setattr(cfg, key, klass(**data[key]))
        return cfg

    def delete_preset(self, name: str) -> None:
        self._presets.pop(name, None)
        self._save()

    # ── Persistence ───────────────────────────────────────────────────────────

    def _load(self) -> None:
        if not _STATE_FILE.exists():
            return
        try:
            raw = json.loads(_STATE_FILE.read_text())
            self._recents = raw.get("recents", [])[:_MAX_RECENTS]
            self._presets = raw.get("presets", {})
        except Exception:
            pass

    def _save(self) -> None:
        _STATE_DIR.mkdir(parents=True, exist_ok=True)
        _STATE_FILE.write_text(
            json.dumps({"recents": self._recents, "presets": self._presets}, indent=2)
        )
