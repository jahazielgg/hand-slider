from pathlib import Path

from PySide6.QtCore import Qt, Signal, QThread, QObject
from PySide6.QtGui import QPixmap, QImage
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFileDialog, QListWidget, QComboBox, QCheckBox,
    QInputDialog, QSizePolicy, QFrame, QSpacerItem,
)

from hand_slider.app_state import AppState
from hand_slider.config import AppConfig, CameraConfig
from hand_slider.preview_thread import PreviewThread, enumerate_cameras


class _CameraEnumerator(QObject):
    """Runs camera enumeration in a thread so it doesn't block the UI."""
    finished = Signal(list)

    def run(self):
        cameras = enumerate_cameras()
        self.finished.emit(cameras)


class SetupScreen(QWidget):
    """
    Page 0 of the stacked widget.
    Setup and configuration screen — file, camera, presets, start.
    """

    start_requested = Signal(AppConfig)

    _RES_OPTIONS = {
        "640 × 480":   (640,  480),
        "900 × 720":   (900,  720),
        "1280 × 720":  (1280, 720),
        "1920 × 1080": (1920, 1080),
    }

    def __init__(self, state: AppState, parent=None):
        super().__init__(parent)
        self._state          = state
        self._selected_path  = ""
        self._preview_thread = None
        self._cfg            = AppConfig()

        self._build_ui()
        self._populate_recents()
        self._populate_presets()
        self._start_camera_enum()

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_header())

        body = QHBoxLayout()
        body.setContentsMargins(20, 20, 20, 20)
        body.setSpacing(16)
        body.addLayout(self._build_left_column(), 2)
        body.addLayout(self._build_right_column(), 3)

        root.addLayout(body)

    def _build_header(self) -> QWidget:
        hdr = QWidget()
        hdr.setObjectName("app_header")
        hdr.setFixedHeight(52)

        lay = QHBoxLayout(hdr)
        lay.setContentsMargins(24, 0, 24, 0)
        lay.setSpacing(10)

        icon = QLabel("◆")
        icon.setObjectName("header_icon")
        lay.addWidget(icon)

        title = QLabel("Hand Slider")
        title.setObjectName("header_title")
        lay.addWidget(title)

        sep = QLabel("·")
        sep.setStyleSheet("color: #302D2C; font-size: 14px; background: transparent;")
        lay.addWidget(sep)

        sub = QLabel("Gesture-powered presentation control")
        sub.setObjectName("header_sub")
        lay.addWidget(sub)

        lay.addStretch()

        ver = QLabel("v 1.0")
        ver.setObjectName("version_badge")
        lay.addWidget(ver)

        return hdr

    # ── Left column: Camera + Gesture guide ──────────────────────────────────

    def _build_left_column(self) -> QVBoxLayout:
        col = QVBoxLayout()
        col.setSpacing(14)
        col.addWidget(self._build_camera_group())
        col.addWidget(self._build_gesture_group())
        col.addStretch()
        return col

    def _build_camera_group(self) -> QWidget:
        grp = _CardGroup("Camera")
        lay = grp.inner

        # Preview
        self._preview_label = QLabel("Detecting camera…")
        self._preview_label.setFixedSize(280, 200)
        self._preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview_label.setStyleSheet(
            "background: #131211; border: 1px solid #302D2C;"
            " border-radius: 8px; color: #4a4644; font-size: 12px;"
        )
        lay.addWidget(self._preview_label, alignment=Qt.AlignmentFlag.AlignHCenter)

        lay.addSpacing(4)

        # Device
        row1 = QHBoxLayout()
        d_lbl = _muted_label("Device")
        d_lbl.setFixedWidth(76)
        self._camera_combo = QComboBox()
        self._camera_combo.addItem("Loading…")
        self._camera_combo.currentIndexChanged.connect(self._on_camera_changed)
        row1.addWidget(d_lbl)
        row1.addWidget(self._camera_combo)
        lay.addLayout(row1)

        # Resolution
        row2 = QHBoxLayout()
        r_lbl = _muted_label("Resolution")
        r_lbl.setFixedWidth(76)
        self._res_combo = QComboBox()
        for label in self._RES_OPTIONS:
            self._res_combo.addItem(label)
        self._res_combo.setCurrentText("900 × 720")
        row2.addWidget(r_lbl)
        row2.addWidget(self._res_combo)
        lay.addLayout(row2)

        self._mirror_check = QCheckBox("Mirror preview")
        self._mirror_check.setChecked(True)
        self._mirror_check.stateChanged.connect(self._on_mirror_changed)
        lay.addWidget(self._mirror_check)

        return grp

    def _build_gesture_group(self) -> QWidget:
        grp = _CardGroup("Gesture Guide")
        lay = grp.inner
        lay.setSpacing(8)

        gestures = [
            ("SWIPE →",  "Next slide",       "right hand"),
            ("SWIPE ←",  "Previous slide",   "right hand"),
            ("INDEX ↑",  "Laser pointer",    "left hand"),
            ("PINCH",    "Click / drag",     "left hand"),
        ]

        for key, action, hand in gestures:
            row = QHBoxLayout()
            row.setSpacing(8)

            key_lbl = QLabel(key)
            key_lbl.setFixedWidth(58)
            key_lbl.setStyleSheet(
                "color: #F9941F; font-size: 11px; font-weight: 700;"
                " background: transparent;"
            )

            act_lbl = QLabel(action)
            act_lbl.setStyleSheet("color: #C4BFBA; font-size: 12px; background: transparent;")

            hand_lbl = QLabel(hand)
            hand_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            hand_lbl.setStyleSheet("color: #3a3735; font-size: 11px; background: transparent;")

            row.addWidget(key_lbl)
            row.addWidget(act_lbl, 1)
            row.addWidget(hand_lbl)
            lay.addLayout(row)

        return grp

    # ── Right column: Session (file + recent + preset + start) ───────────────

    def _build_right_column(self) -> QVBoxLayout:
        col = QVBoxLayout()
        col.setSpacing(0)
        grp = self._build_session_group()
        grp.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        col.addWidget(grp, 1)
        return col

    def _build_session_group(self) -> QWidget:
        grp = _CardGroup("Session")
        lay = grp.inner
        lay.setSpacing(10)

        # ── Presentation ──────────────────────────────────────────────────────
        lay.addWidget(_section_title("PRESENTATION"))

        file_card = QFrame()
        file_card.setObjectName("file_card")
        card_lay = QVBoxLayout(file_card)
        card_lay.setContentsMargins(12, 10, 12, 10)
        card_lay.setSpacing(4)

        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        self._file_name_label = QLabel("No file selected")
        self._file_name_label.setStyleSheet("color: #4a4644; font-size: 13px; background: transparent;")
        self._file_name_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        top_row.addWidget(self._file_name_label, 1)

        self._choose_btn = QPushButton("Browse…")
        self._choose_btn.setFixedWidth(82)
        self._choose_btn.clicked.connect(self._on_choose_file)
        top_row.addWidget(self._choose_btn)
        card_lay.addLayout(top_row)

        self._path_label = QLabel()
        self._path_label.setWordWrap(True)
        self._path_label.setStyleSheet("color: #3a3735; font-size: 11px; background: transparent;")
        self._path_label.hide()
        card_lay.addWidget(self._path_label)

        lay.addWidget(file_card)

        # ── Recent files ──────────────────────────────────────────────────────
        lay.addWidget(_section_title("RECENT"))

        self._recents_list = QListWidget()
        self._recents_list.setFixedHeight(88)
        self._recents_list.itemClicked.connect(self._on_recent_selected)
        lay.addWidget(self._recents_list)

        # ── Separator ──────────────────────────────────────────────────────────
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFixedHeight(1)
        sep.setStyleSheet("background: #2a2826; border: none;")
        lay.addWidget(sep)

        # ── Preset ────────────────────────────────────────────────────────────
        lay.addWidget(_section_title("PRESET"))

        preset_row = QHBoxLayout()
        preset_row.setSpacing(8)
        self._preset_combo = QComboBox()
        self._preset_combo.addItem("(default)")
        self._preset_combo.currentTextChanged.connect(self._on_preset_selected)
        save_btn = QPushButton("Save…")
        save_btn.setFixedWidth(72)
        save_btn.clicked.connect(self._on_save_preset)
        preset_row.addWidget(self._preset_combo, 1)
        preset_row.addWidget(save_btn)
        lay.addLayout(preset_row)

        lay.addStretch()

        # ── Action buttons ────────────────────────────────────────────────────
        calibrate_btn = QPushButton("Calibrate Pointer…")
        calibrate_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        calibrate_btn.clicked.connect(self._on_calibrate)
        lay.addWidget(calibrate_btn)

        lay.addSpacing(6)

        self._start_btn = QPushButton("▶   Start Session")
        self._start_btn.setObjectName("primary_btn")
        self._start_btn.setFixedHeight(48)
        self._start_btn.setEnabled(False)
        self._start_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._start_btn.clicked.connect(self._on_start)
        lay.addWidget(self._start_btn)

        return grp

    # ── Initialization ────────────────────────────────────────────────────────

    def _populate_recents(self) -> None:
        self._recents_list.clear()
        for p in self._state.get_recents():
            self._recents_list.addItem(Path(p).name)
            self._recents_list.item(self._recents_list.count() - 1).setData(
                Qt.ItemDataRole.UserRole, p
            )

    def _populate_presets(self) -> None:
        self._preset_combo.blockSignals(True)
        current = self._preset_combo.currentText()
        self._preset_combo.clear()
        self._preset_combo.addItem("(default)")
        for name in self._state.get_presets():
            self._preset_combo.addItem(name)
        idx = self._preset_combo.findText(current)
        if idx >= 0:
            self._preset_combo.setCurrentIndex(idx)
        self._preset_combo.blockSignals(False)

    def _start_camera_enum(self) -> None:
        self._enum_thread = QThread()
        self._enum_worker = _CameraEnumerator()
        self._enum_worker.moveToThread(self._enum_thread)
        self._enum_thread.started.connect(self._enum_worker.run)
        self._enum_worker.finished.connect(self._on_cameras_found)
        self._enum_worker.finished.connect(self._enum_thread.quit)
        self._enum_thread.start()

    # ── Slots ─────────────────────────────────────────────────────────────────

    def _on_cameras_found(self, cameras: list) -> None:
        self._camera_combo.blockSignals(True)
        self._camera_combo.clear()
        if cameras:
            for idx in cameras:
                self._camera_combo.addItem(f"Camera {idx}", idx)
        else:
            self._camera_combo.addItem("No cameras found", -1)
        self._camera_combo.blockSignals(False)
        self._restart_preview()

    def _on_choose_file(self) -> None:
        import sys
        if sys.platform == 'darwin':
            file_filter = "Presentations (*.pptx *.ppt *.key *.pdf *.odp);;All Files (*)"
        else:
            file_filter = "Presentations (*.pptx *.ppt *.pdf *.odp);;All Files (*)"
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Presentation", "", file_filter
        )
        if path:
            self._set_path(path)

    def _on_recent_selected(self, item) -> None:
        full_path = item.data(Qt.ItemDataRole.UserRole)
        if full_path:
            self._set_path(full_path)

    def _set_path(self, path: str) -> None:
        self._selected_path = path
        exists = Path(path).exists()
        name = Path(path).name

        if exists:
            self._file_name_label.setText(name)
            self._file_name_label.setStyleSheet(
                "color: #EDEAE5; font-size: 13px; font-weight: 600; background: transparent;"
            )
            self._path_label.setText(path)
            self._path_label.setStyleSheet(
                "color: #3a3735; font-size: 11px; background: transparent;"
            )
            self._path_label.show()
            self._state.add_recent(path)
            self._populate_recents()
        else:
            self._file_name_label.setText(f"{name}  —  file not found")
            self._file_name_label.setStyleSheet(
                "color: #DC2828; font-size: 13px; font-weight: 600; background: transparent;"
            )
            self._path_label.setText(path)
            self._path_label.setStyleSheet("color: #DC2828; font-size: 11px; background: transparent;")
            self._path_label.show()

        self._update_start_button()

    def _on_camera_changed(self, _index: int) -> None:
        self._restart_preview()

    def _on_mirror_changed(self, _state) -> None:
        self._restart_preview()

    def _restart_preview(self) -> None:
        if self._preview_thread is not None:
            self._preview_thread.stop()
            self._preview_thread.wait(1000)

        idx = self._camera_combo.currentData()
        if idx is None or idx < 0:
            return

        res_label = self._res_combo.currentText()
        w, h = self._RES_OPTIONS.get(res_label, (900, 720))
        mirror = self._mirror_check.isChecked()

        self._preview_thread = PreviewThread()
        self._preview_thread.set_camera(idx, w, h, mirror)
        self._preview_thread.frame_ready.connect(self._on_preview_frame)
        self._preview_thread.start()

    def _on_preview_frame(self, img: QImage) -> None:
        pix = QPixmap.fromImage(img).scaled(
            self._preview_label.width(),
            self._preview_label.height(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._preview_label.setPixmap(pix)

    def _on_preset_selected(self, name: str) -> None:
        if name == "(default)":
            self._cfg = AppConfig()
            return
        loaded = self._state.load_preset(name)
        if loaded:
            self._cfg = loaded

    def _on_save_preset(self) -> None:
        name, ok = QInputDialog.getText(self, "Save Preset", "Preset name:")
        if ok and name.strip():
            cfg = self._build_cfg()
            self._state.save_preset(name.strip(), cfg)
            self._populate_presets()

    def _on_calibrate(self) -> None:
        from hand_slider.ui.calibrate_dialog import CalibrateDialog
        idx = self._camera_combo.currentData() or 0
        dlg = CalibrateDialog(self, camera_index=idx, pointer_cfg=self._cfg.pointer)
        if dlg.exec():
            self._cfg.pointer = dlg.get_pointer_cfg()

    def _on_start(self) -> None:
        cfg = self._build_cfg()
        self.start_requested.emit(cfg)

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _build_cfg(self) -> AppConfig:
        cfg = AppConfig()
        cfg.pointer = self._cfg.pointer
        cfg.slide   = self._cfg.slide
        cfg.kalman  = self._cfg.kalman

        idx = self._camera_combo.currentData()
        cfg.camera.index = idx if idx is not None and idx >= 0 else 0
        res_label = self._res_combo.currentText()
        cfg.camera.width, cfg.camera.height = self._RES_OPTIONS.get(res_label, (900, 720))
        cfg.slide.presentation_path = self._selected_path

        return cfg

    def _update_start_button(self) -> None:
        path_ok = bool(self._selected_path) and Path(self._selected_path).exists()
        self._start_btn.setEnabled(path_ok)

    def cleanup(self) -> None:
        if self._preview_thread is not None:
            self._preview_thread.stop()
            self._preview_thread.wait(1000)


# ── Shared helpers ─────────────────────────────────────────────────────────────

class _CardGroup(QWidget):
    """
    Replacement for QGroupBox: a rounded card with a small-caps title label
    and an inner QVBoxLayout for content. Avoids the margin-top reservation
    that QGroupBox enforces for its title bar.
    """

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        # Title label
        title_lbl = QLabel(title.upper())
        title_lbl.setStyleSheet(
            "color: #867D79; font-size: 10px; font-weight: 700;"
            " letter-spacing: 0.8px; background: transparent;"
        )
        root.addWidget(title_lbl)

        # Card surface
        card = QFrame()
        card.setStyleSheet(
            "QFrame { background-color: #1D1C1B; border: 1px solid #302D2C;"
            " border-radius: 12px; }"
        )
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        card_root = QVBoxLayout(card)
        card_root.setContentsMargins(14, 14, 14, 14)
        card_root.setSpacing(10)
        root.addWidget(card, 1)

        # Expose inner layout for callers
        self.inner = card_root


def _section_title(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setStyleSheet(
        "color: #4a4644; font-size: 10px; font-weight: 700;"
        " letter-spacing: 0.8px; background: transparent;"
    )
    return lbl


def _muted_label(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setStyleSheet("color: #867D79; background: transparent;")
    return lbl
