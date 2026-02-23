from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap, QImage
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QSlider,
    QProgressBar, QDialogButtonBox, QFrame, QWidget, QPushButton,
)

from hand_slider.config import PointerConfig
from hand_slider.preview_thread import PreviewThread


class CalibrateDialog(QDialog):
    """
    Modal dialog: live camera preview + pinch-distance meter + threshold sliders.
    Allows the user to tune pointer parameters while watching real-time feedback.
    """

    def __init__(self, parent, camera_index: int, pointer_cfg: PointerConfig):
        super().__init__(parent)
        self.setWindowTitle("Calibrate Pointer")
        self.setMinimumSize(480, 560)

        self._pointer_cfg   = PointerConfig(**pointer_cfg.__dict__)
        self._camera_index  = camera_index
        self._preview_thread = None

        self._build_ui()
        self._start_preview()

    # ── Public API ────────────────────────────────────────────────────────────

    def get_pointer_cfg(self) -> PointerConfig:
        return self._pointer_cfg

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(16)

        # ── Preview ───────────────────────────────────────────────────────────
        self._preview_label = QLabel("Starting preview…")
        self._preview_label.setFixedSize(360, 270)
        self._preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview_label.setStyleSheet(
            "background: #131211; border: 1px solid #302D2C;"
            " border-radius: 8px; color: #4a4644;"
        )
        root.addWidget(self._preview_label, alignment=Qt.AlignmentFlag.AlignHCenter)

        # ── Pinch distance meter ───────────────────────────────────────────────
        root.addWidget(self._build_section_title("PINCH DISTANCE"))

        meter_card = self._build_card()
        m_lay = QVBoxLayout(meter_card)
        m_lay.setContentsMargins(14, 12, 14, 12)
        m_lay.setSpacing(8)

        self._pinch_bar = QProgressBar()
        self._pinch_bar.setRange(0, 100)
        self._pinch_bar.setValue(0)
        self._pinch_bar.setFixedHeight(16)
        self._pinch_bar.setTextVisible(False)
        m_lay.addWidget(self._pinch_bar)

        self._gesture_label = QLabel("Bring thumb and index finger together to test")
        self._gesture_label.setStyleSheet(
            "color: #867D79; font-size: 12px; background: transparent;"
        )
        self._gesture_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        m_lay.addWidget(self._gesture_label)

        root.addWidget(meter_card)

        # ── Parameters ────────────────────────────────────────────────────────
        root.addWidget(self._build_section_title("PARAMETERS"))

        param_card = self._build_card()
        s_lay = QVBoxLayout(param_card)
        s_lay.setContentsMargins(14, 12, 14, 12)
        s_lay.setSpacing(14)

        # Pinch threshold
        self._thresh_slider, self._thresh_label = self._build_slider_row(
            s_lay,
            label="Pinch threshold",
            hint="Lower = more sensitive",
            min_val=2, max_val=15,
            value=int(self._pointer_cfg.pinch_threshold * 100),
            display_fn=lambda v: f"{v * 0.01:.2f}",
        )
        self._thresh_slider.valueChanged.connect(self._on_thresh_changed)

        # Hold time
        self._hold_slider, self._hold_label = self._build_slider_row(
            s_lay,
            label="Hold time",
            hint="Longer = more deliberate drag",
            min_val=10, max_val=100,
            value=int(self._pointer_cfg.pinch_hold_sec * 100),
            display_fn=lambda v: f"{v * 0.01:.2f} s",
        )
        self._hold_slider.valueChanged.connect(self._on_hold_changed)

        root.addWidget(param_card)

        # ── Buttons ───────────────────────────────────────────────────────────
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()

        close_btn = QPushButton("Cancel")
        close_btn.setFixedWidth(88)
        close_btn.clicked.connect(self.reject)
        btn_row.addWidget(close_btn)

        apply_btn = QPushButton("Apply")
        apply_btn.setObjectName("primary_btn")
        apply_btn.setFixedWidth(88)
        apply_btn.setFixedHeight(36)
        apply_btn.clicked.connect(self.accept)
        btn_row.addWidget(apply_btn)

        root.addLayout(btn_row)

    @staticmethod
    def _build_section_title(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(
            "color: #4a4644; font-size: 10px; font-weight: 700;"
            " letter-spacing: 0.8px; background: transparent;"
        )
        return lbl

    @staticmethod
    def _build_card() -> QFrame:
        card = QFrame()
        card.setStyleSheet(
            "QFrame { background-color: #1D1C1B; border: 1px solid #302D2C;"
            " border-radius: 10px; }"
        )
        return card

    @staticmethod
    def _build_slider_row(
        parent_layout, label: str, hint: str,
        min_val: int, max_val: int, value: int,
        display_fn,
    ):
        """Build a labeled slider row and add it to parent_layout."""
        col = QVBoxLayout()
        col.setSpacing(4)

        header = QHBoxLayout()
        lbl = QLabel(label)
        lbl.setStyleSheet("color: #C4BFBA; font-size: 12px; background: transparent;")

        val_lbl = QLabel(display_fn(value))
        val_lbl.setFixedWidth(52)
        val_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        val_lbl.setStyleSheet(
            "color: #F9941F; font-size: 12px; font-weight: 600; background: transparent;"
        )

        header.addWidget(lbl, 1)
        header.addWidget(val_lbl)
        col.addLayout(header)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(min_val, max_val)
        slider.setValue(value)
        slider.setTickInterval(1)
        col.addWidget(slider)

        hint_lbl = QLabel(hint)
        hint_lbl.setStyleSheet(
            "color: #4a4644; font-size: 11px; background: transparent;"
        )
        col.addWidget(hint_lbl)

        parent_layout.addLayout(col)

        # Update value label when slider moves
        def _update(v):
            val_lbl.setText(display_fn(v))
        slider.valueChanged.connect(_update)

        return slider, val_lbl

    # ── Preview ───────────────────────────────────────────────────────────────

    def _start_preview(self) -> None:
        self._preview_thread = PreviewThread()
        self._preview_thread.set_camera(self._camera_index, 640, 480, mirror=True)
        self._preview_thread.frame_ready.connect(self._on_frame)
        self._preview_thread.start()

    def _on_frame(self, img: QImage) -> None:
        pix = QPixmap.fromImage(img).scaled(
            self._preview_label.width(),
            self._preview_label.height(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._preview_label.setPixmap(pix)

    # ── Slider slots ──────────────────────────────────────────────────────────

    def _on_thresh_changed(self, tick: int) -> None:
        val = tick * 0.01
        self._pointer_cfg.pinch_threshold = val
        # Update gesture feedback label
        thresh_pct = int((val / 0.15) * 100)
        pinching = False  # We don't have live pinch data here; label updates below
        self._gesture_label.setText(
            f"Threshold: {val:.2f}  ·  Pinch within this distance to click"
        )

    def _on_hold_changed(self, tick: int) -> None:
        val = tick * 0.01
        self._pointer_cfg.pinch_hold_sec = val

    # ── Cleanup ───────────────────────────────────────────────────────────────

    def closeEvent(self, event):
        self._stop_preview()
        super().closeEvent(event)

    def reject(self):
        self._stop_preview()
        super().reject()

    def accept(self):
        self._stop_preview()
        super().accept()

    def _stop_preview(self) -> None:
        if self._preview_thread is not None:
            self._preview_thread.stop()
            self._preview_thread.wait(1000)
            self._preview_thread = None
