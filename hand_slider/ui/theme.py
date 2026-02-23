"""
Dark amber theme for Hand Slider — translated from Tailwind/CSS design tokens.

Color palette (from CSS custom properties):
  BG          hsl(20 6% 7%)   → #131211
  FG          hsl(30 10% 92%) → #EDEAE5
  CARD        hsl(20 5% 11%)  → #1D1C1B
  CARD_EL     hsl(20 5% 14%)  → #262322
  AMBER       hsl(32 95% 55%) → #F9941F
  AMBER_DK    hsl(28 90% 48%) → #E9730C
  SECONDARY   hsl(20 4% 18%)  → #302D2C
  SEC_FG      hsl(30 8% 75%)  → #C4BFBA
  MUTED       hsl(20 4% 15%)  → #282625
  MUTED_FG    hsl(20 5% 50%)  → #867D79
  BORDER      hsl(20 5% 18%)  → #302D2C
  DESTRUCTIVE hsl(0 72% 51%)  → #DC2828
"""

QSS = """
/* ─── Base ─────────────────────────────────────────────────────────── */
QWidget {
    background-color: #131211;
    color: #EDEAE5;
    font-family: "Inter", "Segoe UI", "SF Pro Text", system-ui, sans-serif;
    font-size: 13px;
    selection-background-color: #F9941F;
    selection-color: #131211;
}

QMainWindow, QDialog {
    background-color: #131211;
}

/* ─── App header bar ────────────────────────────────────────────────── */
QWidget#app_header {
    background-color: #1D1C1B;
    border-bottom: 1px solid #302D2C;
}

QLabel#header_icon {
    color: #F9941F;
    font-size: 15px;
    background: transparent;
}

QLabel#header_title {
    color: #EDEAE5;
    font-size: 16px;
    font-weight: 700;
    letter-spacing: -0.2px;
    background: transparent;
}

QLabel#header_sub {
    color: #4a4644;
    font-size: 12px;
    background: transparent;
}

QLabel#version_badge {
    background-color: #282625;
    color: #4a4644;
    border: 1px solid #302D2C;
    border-radius: 9px;
    padding: 1px 8px;
    font-size: 11px;
}

/* ─── Group boxes  (card surface) ───────────────────────────────────── */
QGroupBox {
    background-color: #1D1C1B;
    border: 1px solid #302D2C;
    border-radius: 12px;
    margin-top: 20px;
    padding: 14px 12px 12px 12px;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 14px;
    top: 4px;
    padding: 0 4px;
    color: #867D79;
    font-weight: 700;
    font-size: 10px;
    letter-spacing: 0.8px;
    background: transparent;
}

/* ─── File card ─────────────────────────────────────────────────────── */
QFrame#file_card {
    background-color: #282625;
    border: 1px solid #302D2C;
    border-radius: 8px;
}

QFrame#file_card:hover {
    border-color: #3a3735;
}

/* ─── Push buttons ──────────────────────────────────────────────────── */
QPushButton {
    background-color: #302D2C;
    color: #C4BFBA;
    border: 1px solid #3a3735;
    border-radius: 8px;
    padding: 6px 14px;
    font-weight: 500;
    min-height: 28px;
}

QPushButton:hover {
    background-color: #3a3735;
    color: #EDEAE5;
    border-color: #4a4644;
}

QPushButton:pressed {
    background-color: #282625;
    color: #EDEAE5;
}

QPushButton:disabled {
    background-color: #1f1e1d;
    color: #4a4644;
    border-color: #282625;
}

/* Primary (amber) button — set objectName("primary_btn") on the widget */
QPushButton#primary_btn {
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:1,
        stop:0 #F9941F, stop:1 #E9730C
    );
    color: #131211;
    border: none;
    border-radius: 10px;
    font-weight: 700;
    font-size: 14px;
    letter-spacing: 0.2px;
}

QPushButton#primary_btn:hover {
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:1,
        stop:0 #faa540, stop:1 #f08420
    );
}

QPushButton#primary_btn:pressed {
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:1,
        stop:0 #E9730C, stop:1 #d66508
    );
}

QPushButton#primary_btn:disabled {
    background-color: #252220;
    color: #4a4644;
    border: 1px solid #302D2C;
}

/* ─── Labels ────────────────────────────────────────────────────────── */
QLabel {
    background: transparent;
    color: #EDEAE5;
}

/* ─── ComboBox ──────────────────────────────────────────────────────── */
QComboBox {
    background-color: #282625;
    border: 1px solid #302D2C;
    border-radius: 8px;
    padding: 5px 10px;
    color: #EDEAE5;
    min-height: 28px;
}

QComboBox:hover {
    border-color: #4a4644;
}

QComboBox:focus {
    border-color: #F9941F;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #1D1C1B;
    border: 1px solid #302D2C;
    border-radius: 8px;
    selection-background-color: #F9941F;
    selection-color: #131211;
    outline: none;
    padding: 4px;
}

/* ─── List widget ───────────────────────────────────────────────────── */
QListWidget {
    background-color: #1D1C1B;
    border: 1px solid #302D2C;
    border-radius: 8px;
    outline: none;
    padding: 4px;
}

QListWidget::item {
    padding: 5px 8px;
    border-radius: 5px;
    color: #C4BFBA;
}

QListWidget::item:hover {
    background-color: #282625;
    color: #EDEAE5;
}

QListWidget::item:selected {
    background-color: rgba(249, 148, 31, 0.18);
    color: #F9941F;
    font-weight: 500;
}

/* ─── Check box ─────────────────────────────────────────────────────── */
QCheckBox {
    color: #C4BFBA;
    spacing: 8px;
}

QCheckBox:hover {
    color: #EDEAE5;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #4a4644;
    border-radius: 4px;
    background-color: #282625;
}

QCheckBox::indicator:hover {
    border-color: #F9941F;
}

QCheckBox::indicator:checked {
    background-color: #F9941F;
    border-color: #F9941F;
}

/* ─── Slider ────────────────────────────────────────────────────────── */
QSlider::groove:horizontal {
    height: 4px;
    background: #302D2C;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #F9941F;
    border: none;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}

QSlider::handle:horizontal:hover {
    background: #faa540;
}

QSlider::sub-page:horizontal {
    background: #F9941F;
    border-radius: 2px;
}

QSlider::groove:vertical {
    width: 4px;
    background: #302D2C;
    border-radius: 2px;
}

QSlider::handle:vertical {
    background: #F9941F;
    border: none;
    width: 14px;
    height: 14px;
    margin: 0 -5px;
    border-radius: 7px;
}

QSlider::sub-page:vertical {
    background: #F9941F;
    border-radius: 2px;
}

/* ─── Scroll area ───────────────────────────────────────────────────── */
QScrollArea {
    border: none;
    background: transparent;
}

QScrollArea > QWidget > QWidget {
    background: transparent;
}

/* ─── Scroll bars ───────────────────────────────────────────────────── */
QScrollBar:vertical {
    background: transparent;
    width: 6px;
    border-radius: 3px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background: #302D2C;
    border-radius: 3px;
    min-height: 24px;
}

QScrollBar::handle:vertical:hover {
    background: #F9941F;
}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollBar:horizontal {
    background: transparent;
    height: 6px;
    border-radius: 3px;
    margin: 0;
}

QScrollBar::handle:horizontal {
    background: #302D2C;
    border-radius: 3px;
    min-width: 24px;
}

QScrollBar::handle:horizontal:hover {
    background: #F9941F;
}

QScrollBar::add-line:horizontal,
QScrollBar::sub-line:horizontal {
    width: 0;
}

/* ─── Dialog buttons ─────────────────────────────────────────────────── */
QDialogButtonBox QPushButton {
    min-width: 80px;
}

/* ─── Tool tip ──────────────────────────────────────────────────────── */
QToolTip {
    background-color: #262322;
    color: #EDEAE5;
    border: 1px solid #302D2C;
    border-radius: 6px;
    padding: 4px 8px;
}

/* ─── Progress bar (calibrate dialog) ───────────────────────────────── */
QProgressBar {
    background-color: #282625;
    border: 1px solid #302D2C;
    border-radius: 6px;
    text-align: center;
    color: #EDEAE5;
    font-size: 12px;
}

QProgressBar::chunk {
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:0,
        stop:0 #F9941F, stop:1 #E9730C
    );
    border-radius: 5px;
}
"""


def apply(app) -> None:
    """Apply the amber dark theme to a QApplication instance."""
    app.setStyleSheet(QSS)
