from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap, QImage
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSizePolicy, QProgressBar, QFrame,
)

from hand_slider.config import PointerConfig, SlideConfig


# ── Gesture-status mini widgets ───────────────────────────────────────────────

class _WristBar(QWidget):
    """Wrist / fingertip x-position as a dot on a horizontal track."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(80, 18)
        self._x: Optional[float] = None

    def set_x(self, x: Optional[float]) -> None:
        self._x = x
        self.update()

    def paintEvent(self, _event):
        from PySide6.QtGui import QPainter, QColor, QPen
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cy = h // 2
        # Track
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#302D2C"))
        p.drawRoundedRect(0, cy - 2, w, 4, 2, 2)
        # Dot
        if self._x is not None:
            dot_x = int(self._x * (w - 8)) + 4
            p.setBrush(QColor("#F9941F"))
            p.drawEllipse(dot_x - 4, cy - 4, 8, 8)


class _SwipeMeter(QWidget):
    """Swipe displacement bar: amber = next direction, blue = prev direction."""

    _MAX_DX = 0.5

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(80, 18)
        self._dx    = 0.0
        self._speed = 0.0

    def set_swipe(self, dx: float, speed: float) -> None:
        self._dx    = dx
        self._speed = speed
        self.update()

    def paintEvent(self, _event):
        from PySide6.QtGui import QPainter, QColor, QPen
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx = w // 2
        cy = h // 2
        # Track
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#302D2C"))
        p.drawRoundedRect(0, cy - 2, w, 4, 2, 2)
        # Bar from center
        frac = max(-1.0, min(1.0, self._dx / self._MAX_DX))
        bar_w = int(abs(frac) * (w // 2))
        if frac > 0:
            p.setBrush(QColor("#F9941F"))
            p.drawRoundedRect(cx, cy - 2, bar_w, 4, 2, 2)
        elif frac < 0:
            p.setBrush(QColor("#4a8cc4"))
            p.drawRoundedRect(cx - bar_w, cy - 2, bar_w, 4, 2, 2)
        # Center tick
        p.setPen(QPen(QColor("#4a4644"), 1))
        p.drawLine(cx, cy - 5, cx, cy + 5)


class _TimerBar(QWidget):
    """Label + slim progress bar + countdown for a time-limited block."""

    def __init__(self, label: str, bar_color: str, parent=None):
        super().__init__(parent)
        self._total = 1.0

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        lbl = QLabel(label)
        lbl.setFixedWidth(38)
        lbl.setStyleSheet(
            "color: #4a4644; font-size: 10px; font-weight: 600;"
            " letter-spacing: 0.5px; background: transparent;"
        )
        lay.addWidget(lbl)

        self._bar = QProgressBar()
        self._bar.setRange(0, 100)
        self._bar.setValue(0)
        self._bar.setFixedHeight(4)
        self._bar.setTextVisible(False)
        self._bar.setStyleSheet(
            f"QProgressBar {{ border:none; background:#282625; border-radius:2px; }}"
            f"QProgressBar::chunk {{ background:{bar_color}; border-radius:2px; }}"
        )
        lay.addWidget(self._bar)

        self._time_lbl = QLabel("0.0s")
        self._time_lbl.setFixedWidth(30)
        self._time_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._time_lbl.setStyleSheet(
            "color: #4a4644; font-size: 10px; background: transparent;"
        )
        lay.addWidget(self._time_lbl)

    def update_timer(self, remaining: float, total: float) -> None:
        self._total = max(total, 0.001)
        pct = int((remaining / self._total) * 100)
        self._bar.setValue(pct)
        self._time_lbl.setText(f"{remaining:.1f}s")
        self.setEnabled(remaining > 0.01)


class _AbsentDot(QLabel):
    """Small dot that lights up when the hand is absent for several frames."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(8, 8)
        self._update_color(0)

    def update_count(self, n: int) -> None:
        self._update_color(n)

    def _update_color(self, n: int) -> None:
        color = "#DC2828" if n >= 3 else "#302D2C"
        self.setStyleSheet(
            f"background: {color}; border-radius: 4px;"
        )


class _StatusBar(QWidget):
    """
    Slim status strip showing live gesture detection data.
    Layout: POS [track] · SWIPE [meter] speed thr · GRACE bar · COOL bar · ●
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(28)
        self.setStyleSheet(
            "background: #1A1918; border-top: 1px solid #282625;"
        )

        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 12, 0)
        lay.setSpacing(10)

        # Position
        _sl = self._stat_label
        lay.addWidget(_sl("POS"))
        self._wrist_bar = _WristBar()
        lay.addWidget(self._wrist_bar)

        lay.addWidget(self._divider())

        # Swipe
        lay.addWidget(_sl("SWIPE"))
        self._swipe_meter = _SwipeMeter()
        lay.addWidget(self._swipe_meter)
        self._speed_lbl = _sl("0.00/s")
        self._speed_lbl.setFixedWidth(44)
        lay.addWidget(self._speed_lbl)
        self._disp_thr_lbl = _sl("thr 0.00")
        self._disp_thr_lbl.setFixedWidth(52)
        lay.addWidget(self._disp_thr_lbl)

        lay.addWidget(self._divider())

        # Timers
        self._grace_bar = _TimerBar("GRACE", "#F9941F")
        self._cool_bar  = _TimerBar("COOL",  "#4a8cc4")
        lay.addWidget(self._grace_bar, 1)
        lay.addWidget(self._cool_bar,  1)

        lay.addWidget(self._divider())

        # Absent dot
        self._absent_dot = _AbsentDot()
        lay.addWidget(self._absent_dot)

    @staticmethod
    def _stat_label(text: str = "") -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(
            "color: #4a4644; font-size: 10px; font-weight: 600;"
            " letter-spacing: 0.3px; background: transparent;"
        )
        return lbl

    @staticmethod
    def _divider() -> QFrame:
        f = QFrame()
        f.setFrameShape(QFrame.Shape.VLine)
        f.setFixedWidth(1)
        f.setStyleSheet("background: #282625; border: none;")
        return f

    def update_data(self, data: dict) -> None:
        wx = data.get("slide_wrist_x")
        self._wrist_bar.set_x(wx)

        dx       = data.get("slide_swipe_dx",           0.0)
        speed    = data.get("slide_swipe_speed",        0.0)
        disp_thr = data.get("slide_swipe_disp_thresh",  0.0)
        self._swipe_meter.set_swipe(dx, speed)
        self._speed_lbl.setText(f"{speed:.2f}/s")
        self._disp_thr_lbl.setText(f"thr {disp_thr:.2f}")

        self._grace_bar.update_timer(
            data.get("slide_grace_remaining", 0.0),
            data.get("slide_grace_total",     0.3),
        )
        self._cool_bar.update_timer(
            data.get("slide_cooldown_remaining", 0.0),
            data.get("slide_cooldown_total",     0.5),
        )
        self._absent_dot.update_count(data.get("slide_none_frames", 0))


# ── LiveScreen ────────────────────────────────────────────────────────────────

class LiveScreen(QWidget):
    """
    Page 1 of the stacked widget.
    Shows the annotated camera feed, a gesture status bar, and controls.
    """

    stop_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tracking_thread = None
        self._paused          = False
        self._build_ui()

    # ── Public API ────────────────────────────────────────────────────────────

    def start(self, thread) -> None:
        self._tracking_thread = thread
        thread.frame_ready.connect(self._on_frame)
        thread.indicators.connect(self._on_indicators)
        thread.error_occurred.connect(self._on_error)
        self._paused = False
        self._pause_btn.setText("⏸  Pause")

        cfg = thread._cfg
        from hand_slider.ui.settings_drawer import SettingsDrawer
        self._rebuild_drawer(cfg.pointer, cfg.slide)

    def stop(self) -> None:
        if self._tracking_thread is not None:
            self._tracking_thread.frame_ready.disconnect()
            self._tracking_thread.indicators.disconnect()
            self._tracking_thread.error_occurred.disconnect()
            self._tracking_thread = None
        self._frame_label.clear()
        self._frame_label.setText("Stopping…")

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        main_area = QVBoxLayout()
        main_area.setContentsMargins(0, 0, 0, 0)
        main_area.setSpacing(0)

        # Camera feed
        self._frame_label = QLabel("Starting…")
        self._frame_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._frame_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._frame_label.setStyleSheet(
            "background: #131211; color: #4a4644; font-size: 14px;"
        )
        main_area.addWidget(self._frame_label)

        # Gesture status bar
        self._status_bar = _StatusBar()
        main_area.addWidget(self._status_bar)

        # Control bar
        main_area.addWidget(self._build_control_bar())

        root.addLayout(main_area)
        self._drawer = None

    def _build_control_bar(self) -> QWidget:
        bar = QWidget()
        bar.setFixedHeight(52)
        bar.setStyleSheet(
            "background: #1D1C1B; border-top: 1px solid #302D2C;"
        )

        lay = QHBoxLayout(bar)
        lay.setContentsMargins(14, 0, 14, 0)
        lay.setSpacing(6)

        # ── Left: playback controls ───────────────────────────────────────────
        self._pause_btn = QPushButton("⏸  Pause")
        self._pause_btn.setFixedWidth(96)
        self._pause_btn.clicked.connect(self._on_pause_resume)
        lay.addWidget(self._pause_btn)

        stop_btn = QPushButton("⏹  Stop")
        stop_btn.setFixedWidth(84)
        stop_btn.clicked.connect(self.stop_requested.emit)
        lay.addWidget(stop_btn)

        # Vertical separator
        vsep = QFrame()
        vsep.setFrameShape(QFrame.Shape.VLine)
        vsep.setFixedWidth(1)
        vsep.setStyleSheet("background: #302D2C; border: none; margin: 10px 2px;")
        lay.addWidget(vsep)

        settings_btn = QPushButton("⚙  Settings")
        settings_btn.setFixedWidth(96)
        settings_btn.clicked.connect(self._on_toggle_settings)
        lay.addWidget(settings_btn)

        lay.addStretch()

        # ── Right: hand status badges ─────────────────────────────────────────
        hands_lbl = QLabel("Hands")
        hands_lbl.setStyleSheet(
            "color: #4a4644; font-size: 11px; font-weight: 600;"
            " letter-spacing: 0.3px; background: transparent;"
        )
        lay.addWidget(hands_lbl)

        self._ind_left  = self._make_badge("L",    "#302D2C")
        self._ind_pinch = self._make_badge("idle", "#302D2C")

        vsep2 = QFrame()
        vsep2.setFrameShape(QFrame.Shape.VLine)
        vsep2.setFixedWidth(1)
        vsep2.setStyleSheet("background: #302D2C; border: none; margin: 10px 4px;")

        self._ind_right    = self._make_badge("R", "#302D2C")
        self._ind_cooldown = self._make_badge("●", "#302D2C")

        for w in (self._ind_left, self._ind_pinch, vsep2,
                  self._ind_right, self._ind_cooldown):
            lay.addWidget(w)

        return bar

    @staticmethod
    def _make_badge(text: str, bg: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setFixedHeight(26)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet(
            f"background:{bg}; color:#EDEAE5; border-radius:13px;"
            " padding:0 10px; font-weight:600; font-size:11px;"
        )
        return lbl

    def _rebuild_drawer(self, pointer_cfg: PointerConfig, slide_cfg: SlideConfig) -> None:
        from hand_slider.ui.settings_drawer import SettingsDrawer
        if self._drawer is not None:
            self._drawer.setParent(None)
            self._drawer = None
        self._drawer = SettingsDrawer(pointer_cfg, slide_cfg)
        self._drawer.config_changed.connect(self._on_config_changed)
        self.layout().addWidget(self._drawer)

    # ── Slots ─────────────────────────────────────────────────────────────────

    def _on_frame(self, img: QImage) -> None:
        pix = QPixmap.fromImage(img).scaled(
            self._frame_label.width(),
            self._frame_label.height(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._frame_label.setPixmap(pix)

    def _on_indicators(self, data: dict) -> None:
        self._status_bar.update_data(data)

        # Left / pointer hand
        left  = data.get("left", False)
        pinch = data.get("pinch_state", "idle")

        self._ind_left.setStyleSheet(
            f"background:{'#1e5c2a' if left else '#302D2C'};"
            f" color:{'#4ade80' if left else '#867D79'};"
            " border-radius:13px; padding:0 10px; font-weight:600; font-size:11px;"
        )

        pinch_map = {
            "idle":    ("#302D2C", "#867D79"),
            "pre":     ("#1a3c6e", "#60a5fa"),
            "holding": ("#3b1760", "#c084fc"),
        }
        pbg, pfg = pinch_map.get(pinch, ("#302D2C", "#867D79"))
        self._ind_pinch.setText(pinch)
        self._ind_pinch.setStyleSheet(
            f"background:{pbg}; color:{pfg};"
            " border-radius:13px; padding:0 10px; font-weight:600; font-size:11px;"
        )

        # Right / slide hand
        right = data.get("right", False)
        cd    = data.get("in_cooldown", False)

        self._ind_right.setStyleSheet(
            f"background:{'#5c3010' if right else '#302D2C'};"
            f" color:{'#F9941F' if right else '#867D79'};"
            " border-radius:13px; padding:0 10px; font-weight:600; font-size:11px;"
        )
        self._ind_cooldown.setStyleSheet(
            f"background:{'#5c1010' if cd else '#302D2C'};"
            f" color:{'#f87171' if cd else '#867D79'};"
            " border-radius:13px; padding:0 10px; font-weight:600; font-size:11px;"
        )

    def _on_error(self, msg: str) -> None:
        self._frame_label.setText(f"Error: {msg}")

    def _on_pause_resume(self) -> None:
        if self._tracking_thread is None:
            return
        if self._paused:
            self._tracking_thread.resume()
            self._pause_btn.setText("⏸  Pause")
        else:
            self._tracking_thread.pause()
            self._pause_btn.setText("▶  Resume")
        self._paused = not self._paused

    def _on_toggle_settings(self) -> None:
        if self._drawer is not None:
            self._drawer.toggle()

    def _on_config_changed(self, pointer_cfg: PointerConfig, slide_cfg: SlideConfig) -> None:
        if self._tracking_thread is not None:
            self._tracking_thread.set_pointer_cfg(pointer_cfg)
            self._tracking_thread.set_slide_cfg(slide_cfg)
