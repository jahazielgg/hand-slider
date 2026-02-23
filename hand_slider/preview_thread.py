import cv2

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from hand_slider.tracking_thread import cv_to_qimage


def enumerate_cameras(max_test: int = 8) -> list[int]:
    """Probe camera indices 0..max_test-1 and return those that open."""
    available = []
    for i in range(max_test):
        cap = cv2.VideoCapture(i)
        if cap.isOpened():
            available.append(i)
            cap.release()
    return available


class PreviewThread(QThread):
    """
    Lightweight camera-only preview thread (no MediaPipe).
    Used in SetupScreen mini-preview and CalibrateDialog.
    """

    frame_ready = Signal(QImage)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stop_flag = False
        self._camera_index  = 0
        self._width         = 900
        self._height        = 720
        self._mirror        = True

    # ── Public API ────────────────────────────────────────────────────────────

    def set_camera(self, index: int, width: int = 900, height: int = 720, mirror: bool = True) -> None:
        self._camera_index = index
        self._width        = width
        self._height       = height
        self._mirror       = mirror

    def stop(self) -> None:
        self._stop_flag = True

    # ── QThread.run ───────────────────────────────────────────────────────────

    def run(self) -> None:
        cap = cv2.VideoCapture(self._camera_index)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH,  self._width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._height)

        if not cap.isOpened():
            return

        try:
            while not self._stop_flag:
                ok, frame = cap.read()
                if not ok:
                    break
                if self._mirror:
                    frame = cv2.flip(frame, 1)
                self.frame_ready.emit(cv_to_qimage(frame))
                self.msleep(33)  # ~30 fps
        finally:
            cap.release()
