from PySide6.QtCore import Signal, QPropertyAnimation, QEasingCurve
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QSlider, QFrame,
    QCheckBox, QScrollArea,
)
from PySide6.QtCore import Qt

from hand_slider.config import PointerConfig, SlideConfig


class _LabeledSlider(QWidget):
    """A compact slider with amber value indicator."""

    valueChanged = Signal(float)

    def __init__(self, label: str, min_val: float, max_val: float,
                 step: float, initial: float, fmt: str = "{:.2f}", parent=None):
        super().__init__(parent)
        self._step = step
        self._min  = min_val
        self._fmt  = fmt

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)

        # Header row: label + value
        header = QHBoxLayout()
        lbl = QLabel(label)
        lbl.setStyleSheet("color: #C4BFBA; font-size: 11px; background: transparent;")

        self._val_label = QLabel(fmt.format(initial))
        self._val_label.setFixedWidth(36)
        self._val_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._val_label.setStyleSheet(
            "color: #F9941F; font-size: 11px; font-weight: 600; background: transparent;"
        )

        header.addWidget(lbl, 1)
        header.addWidget(self._val_label)
        lay.addLayout(header)

        # Slider
        self._slider = QSlider(Qt.Orientation.Horizontal)
        n_steps = round((max_val - min_val) / step)
        self._slider.setRange(0, n_steps)
        self._slider.setValue(round((initial - min_val) / step))
        self._slider.setTickInterval(max(1, n_steps // 10))
        self._slider.setFixedHeight(20)
        lay.addWidget(self._slider)

        self._slider.valueChanged.connect(self._on_slider_changed)

    def _on_slider_changed(self, tick: int) -> None:
        val = self._min + tick * self._step
        self._val_label.setText(self._fmt.format(val))
        self.valueChanged.emit(val)

    def get_value(self) -> float:
        return self._min + self._slider.value() * self._step

    def set_value(self, val: float) -> None:
        tick = round((val - self._min) / self._step)
        self._slider.setValue(tick)


class SettingsDrawer(QWidget):
    """
    Slide-in settings panel with grouped sliders for live parameter tuning.
    Opens/closes via QPropertyAnimation on maximumWidth.
    """

    config_changed = Signal(PointerConfig, SlideConfig)

    _CLOSED_WIDTH = 0
    _OPEN_WIDTH   = 290

    def __init__(self, pointer_cfg: PointerConfig, slide_cfg: SlideConfig, parent=None):
        super().__init__(parent)
        self._pointer_cfg = PointerConfig(**pointer_cfg.__dict__)
        self._slide_cfg   = SlideConfig(**slide_cfg.__dict__)

        self.setMaximumWidth(self._CLOSED_WIDTH)
        self._visible = False

        self._anim = QPropertyAnimation(self, b"maximumWidth")
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutQuad)

        self._build_ui()

    # ── Public API ────────────────────────────────────────────────────────────

    def toggle(self) -> None:
        if self._visible:
            self._close()
        else:
            self._open()

    def update_configs(self, pointer_cfg: PointerConfig, slide_cfg: SlideConfig) -> None:
        self._pointer_cfg = pointer_cfg
        self._slide_cfg   = slide_cfg
        self._pinch_thresh.set_value(pointer_cfg.pinch_threshold)
        self._pinch_hold.set_value(pointer_cfg.pinch_hold_sec)
        self._slide_cd.set_value(slide_cfg.cooldown_sec)
        self._dead_zone.set_value(pointer_cfg.dead_zone_px)
        self._swipe_disp.set_value(slide_cfg.swipe_min_displacement)
        self._swipe_disp_hw.set_value(slide_cfg.swipe_min_displacement_handwidths)
        self._swipe_speed.set_value(slide_cfg.swipe_min_speed)
        self._swipe_window.set_value(slide_cfg.swipe_window_sec)
        self._swipe_dir_ratio.set_value(slide_cfg.swipe_direction_ratio)
        self._swipe_pose_grace.set_value(slide_cfg.swipe_pose_grace_frames)
        self._swipe_smoothing.set_value(slide_cfg.swipe_smoothing_alpha)
        self._swipe_use_scale.setChecked(slide_cfg.swipe_use_hand_scale)

    # ── Private ───────────────────────────────────────────────────────────────

    def _open(self) -> None:
        self._visible = True
        self._anim.setStartValue(self.maximumWidth())
        self._anim.setEndValue(self._OPEN_WIDTH)
        self._anim.start()

    def _close(self) -> None:
        self._visible = False
        self._anim.setStartValue(self.maximumWidth())
        self._anim.setEndValue(self._CLOSED_WIDTH)
        self._anim.start()

    def _build_ui(self) -> None:
        # Outer container with border
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Left border line
        self.setStyleSheet(
            "background: #1D1C1B; border-left: 1px solid #302D2C;"
        )

        # Header
        header = QWidget()
        header.setStyleSheet(
            "background: #1A1918; border-bottom: 1px solid #302D2C;"
        )
        header.setFixedHeight(44)
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(14, 0, 14, 0)
        title = QLabel("Settings")
        title.setStyleSheet(
            "color: #EDEAE5; font-size: 13px; font-weight: 600; background: transparent;"
        )
        h_lay.addWidget(title)
        root.addWidget(header)

        # Scrollable content
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("border: none; background: transparent;")

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        c_lay = QVBoxLayout(content)
        c_lay.setContentsMargins(14, 14, 14, 14)
        c_lay.setSpacing(20)

        # ── Pointer section ───────────────────────────────────────────────────
        c_lay.addWidget(self._section_label("POINTER"))

        self._pinch_thresh = _LabeledSlider(
            "Pinch threshold", 0.02, 0.15, 0.01,
            self._pointer_cfg.pinch_threshold, "{:.2f}"
        )
        self._pinch_thresh.valueChanged.connect(self._on_pinch_threshold)
        c_lay.addWidget(self._pinch_thresh)

        self._pinch_hold = _LabeledSlider(
            "Pinch hold (s)", 0.10, 1.00, 0.05,
            self._pointer_cfg.pinch_hold_sec, "{:.2f}"
        )
        self._pinch_hold.valueChanged.connect(self._on_pinch_hold)
        c_lay.addWidget(self._pinch_hold)

        self._dead_zone = _LabeledSlider(
            "Dead zone (px)", 0, 40, 1,
            self._pointer_cfg.dead_zone_px, "{:.0f}"
        )
        self._dead_zone.valueChanged.connect(self._on_dead_zone)
        c_lay.addWidget(self._dead_zone)

        c_lay.addWidget(self._divider())

        # ── Slide section ─────────────────────────────────────────────────────
        c_lay.addWidget(self._section_label("SLIDES"))

        self._slide_cd = _LabeledSlider(
            "Cooldown (s)", 0.1, 3.0, 0.1,
            self._slide_cfg.cooldown_sec, "{:.1f}"
        )
        self._slide_cd.valueChanged.connect(self._on_slide_cooldown)
        c_lay.addWidget(self._slide_cd)

        c_lay.addWidget(self._divider())

        # ── Swipe detection section ───────────────────────────────────────────
        c_lay.addWidget(self._section_label("SWIPE DETECTION"))

        self._swipe_disp = _LabeledSlider(
            "Min displacement", 0.05, 0.50, 0.01,
            self._slide_cfg.swipe_min_displacement, "{:.2f}"
        )
        self._swipe_disp.valueChanged.connect(self._on_swipe_disp)
        c_lay.addWidget(self._swipe_disp)

        self._swipe_speed = _LabeledSlider(
            "Min speed (u/s)", 0.10, 2.00, 0.05,
            self._slide_cfg.swipe_min_speed, "{:.2f}"
        )
        self._swipe_speed.valueChanged.connect(self._on_swipe_speed)
        c_lay.addWidget(self._swipe_speed)

        self._swipe_disp_hw = _LabeledSlider(
            "Min disp (hands)", 0.50, 3.00, 0.05,
            self._slide_cfg.swipe_min_displacement_handwidths, "{:.2f}"
        )
        self._swipe_disp_hw.valueChanged.connect(self._on_swipe_disp_hw)
        c_lay.addWidget(self._swipe_disp_hw)

        self._swipe_window = _LabeledSlider(
            "Window (s)", 0.10, 1.00, 0.05,
            self._slide_cfg.swipe_window_sec, "{:.2f}"
        )
        self._swipe_window.valueChanged.connect(self._on_swipe_window)
        c_lay.addWidget(self._swipe_window)

        self._swipe_dir_ratio = _LabeledSlider(
            "Direction ratio", 0.40, 0.95, 0.01,
            self._slide_cfg.swipe_direction_ratio, "{:.2f}"
        )
        self._swipe_dir_ratio.valueChanged.connect(self._on_swipe_dir_ratio)
        c_lay.addWidget(self._swipe_dir_ratio)

        self._swipe_pose_grace = _LabeledSlider(
            "Pose grace (fr)", 0, 8, 1,
            self._slide_cfg.swipe_pose_grace_frames, "{:.0f}"
        )
        self._swipe_pose_grace.valueChanged.connect(self._on_swipe_pose_grace)
        c_lay.addWidget(self._swipe_pose_grace)

        self._swipe_smoothing = _LabeledSlider(
            "Smoothing α", 0.05, 1.00, 0.05,
            self._slide_cfg.swipe_smoothing_alpha, "{:.2f}"
        )
        self._swipe_smoothing.valueChanged.connect(self._on_swipe_smoothing)
        c_lay.addWidget(self._swipe_smoothing)

        self._swipe_use_scale = QCheckBox("Adaptive hand-scale threshold")
        self._swipe_use_scale.setChecked(self._slide_cfg.swipe_use_hand_scale)
        self._swipe_use_scale.toggled.connect(self._on_swipe_use_scale)
        c_lay.addWidget(self._swipe_use_scale)

        c_lay.addStretch()

        scroll.setWidget(content)
        root.addWidget(scroll)

    @staticmethod
    def _section_label(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(
            "color: #4a4644; font-size: 10px; font-weight: 700;"
            " letter-spacing: 0.8px; background: transparent;"
        )
        return lbl

    @staticmethod
    def _divider() -> QFrame:
        f = QFrame()
        f.setFrameShape(QFrame.Shape.HLine)
        f.setFixedHeight(1)
        f.setStyleSheet("background: #282625; border: none;")
        return f

    def _emit(self) -> None:
        self.config_changed.emit(self._pointer_cfg, self._slide_cfg)

    def _on_pinch_threshold(self, val: float) -> None:
        self._pointer_cfg.pinch_threshold = val
        self._emit()

    def _on_pinch_hold(self, val: float) -> None:
        self._pointer_cfg.pinch_hold_sec = val
        self._emit()

    def _on_slide_cooldown(self, val: float) -> None:
        self._slide_cfg.cooldown_sec = val
        self._emit()

    def _on_dead_zone(self, val: float) -> None:
        self._pointer_cfg.dead_zone_px = int(val)
        self._emit()

    def _on_swipe_disp(self, val: float) -> None:
        self._slide_cfg.swipe_min_displacement = val
        self._emit()

    def _on_swipe_speed(self, val: float) -> None:
        self._slide_cfg.swipe_min_speed = val
        self._emit()

    def _on_swipe_window(self, val: float) -> None:
        self._slide_cfg.swipe_window_sec = val
        self._emit()

    def _on_swipe_disp_hw(self, val: float) -> None:
        self._slide_cfg.swipe_min_displacement_handwidths = val
        self._emit()

    def _on_swipe_dir_ratio(self, val: float) -> None:
        self._slide_cfg.swipe_direction_ratio = val
        self._emit()

    def _on_swipe_pose_grace(self, val: float) -> None:
        self._slide_cfg.swipe_pose_grace_frames = int(val)
        self._emit()

    def _on_swipe_smoothing(self, val: float) -> None:
        self._slide_cfg.swipe_smoothing_alpha = val
        self._emit()

    def _on_swipe_use_scale(self, checked: bool) -> None:
        self._slide_cfg.swipe_use_hand_scale = checked
        self._emit()
