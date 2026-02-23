import sys

from PySide6.QtWidgets import QApplication

from hand_slider.app_state import AppState
from hand_slider.ui.main_window import MainWindow
from hand_slider.ui import theme


def run() -> None:
    app = QApplication.instance() or QApplication(sys.argv)
    theme.apply(app)
    state = AppState()
    window = MainWindow(state)
    window.show()
    sys.exit(app.exec())
