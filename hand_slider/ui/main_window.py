from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtWidgets import QMainWindow, QStackedWidget

from hand_slider.app_state import AppState
from hand_slider.config import AppConfig


class MainWindow(QMainWindow):
    """
    Root window that hosts a QStackedWidget with two pages:
      0 → SetupScreen
      1 → LiveScreen
    """

    def __init__(self, state: AppState, parent=None):
        super().__init__(parent)
        self._state          = state
        self._tracking_thread = None

        self.setWindowTitle("Hand Slider")
        self.setMinimumSize(980, 680)

        # Import here to avoid circular deps at module level
        from hand_slider.ui.setup_screen import SetupScreen
        from hand_slider.ui.live_screen  import LiveScreen

        self._stack = QStackedWidget()
        self.setCentralWidget(self._stack)

        self._setup_screen = SetupScreen(state)
        self._live_screen  = LiveScreen()

        self._stack.addWidget(self._setup_screen)  # index 0
        self._stack.addWidget(self._live_screen)   # index 1

        # Wire signals
        self._setup_screen.start_requested.connect(self.show_live)
        self._live_screen.stop_requested.connect(self.show_setup)

        # Global keyboard shortcuts
        for key in ("Q", "Escape"):
            sc = QShortcut(QKeySequence(key), self)
            sc.activated.connect(self.show_setup)

        self.show_setup()

    # ── Navigation ────────────────────────────────────────────────────────────

    def show_setup(self) -> None:
        self._stop_tracking()
        self._stack.setCurrentIndex(0)

    def show_live(self, cfg: AppConfig) -> None:
        from hand_slider.tracking_thread import TrackingThread

        self._stop_tracking()
        self._tracking_thread = TrackingThread(cfg)
        self._live_screen.start(self._tracking_thread)
        self._stack.setCurrentIndex(1)
        self._tracking_thread.start()

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _stop_tracking(self) -> None:
        if self._tracking_thread is not None:
            self._live_screen.stop()
            self._tracking_thread.stop()
            self._tracking_thread.wait(3000)
            self._tracking_thread = None

    def closeEvent(self, event):
        self._stop_tracking()
        self._setup_screen.cleanup()
        super().closeEvent(event)
