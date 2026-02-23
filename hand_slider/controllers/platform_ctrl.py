import sys
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Tuple


class PlatformController(ABC):
    """
    Abstract interface for all OS-level actions.
    Swap in a MockPlatformController for headless testing or UI previews.
    """

    @abstractmethod
    def get_screen_size(self) -> Tuple[int, int]: ...

    @abstractmethod
    def get_cursor_pos(self) -> Tuple[int, int]: ...

    @abstractmethod
    def set_cursor_pos(self, x: int, y: int) -> None: ...

    @abstractmethod
    def mouse_down(self) -> None: ...

    @abstractmethod
    def mouse_up(self) -> None: ...

    @abstractmethod
    def slide_next(self) -> None: ...

    @abstractmethod
    def slide_prev(self) -> None: ...


# ── Windows ───────────────────────────────────────────────────────────────────

class WindowsPlatformController(PlatformController):
    """Implements platform actions using win32api + PowerPoint COM."""

    def __init__(self, presentation_path: str = ""):
        import win32com.client, win32api, win32con, ctypes
        import os
        self._win32api = win32api
        self._win32con = win32con
        self._ctypes   = ctypes
        self._app  = win32com.client.Dispatch("PowerPoint.Application")
        self._pres = None

        if presentation_path and os.path.exists(presentation_path):
            abs_path = os.path.abspath(presentation_path)
            self._pres = self._app.Presentations.Open(abs_path)
            self._pres.SlideShowSettings.Run()
        elif presentation_path:
            print(f"Warning: file not found: {presentation_path}")
            print("Start your presentation manually in PowerPoint.")

    def get_screen_size(self) -> Tuple[int, int]:
        return (
            self._ctypes.windll.user32.GetSystemMetrics(0),
            self._ctypes.windll.user32.GetSystemMetrics(1),
        )

    def get_cursor_pos(self) -> Tuple[int, int]:
        return self._win32api.GetCursorPos()

    def set_cursor_pos(self, x: int, y: int) -> None:
        self._win32api.SetCursorPos((x, y))

    def mouse_down(self) -> None:
        self._win32api.mouse_event(self._win32con.MOUSEEVENTF_LEFTDOWN, 0, 0)

    def mouse_up(self) -> None:
        self._win32api.mouse_event(self._win32con.MOUSEEVENTF_LEFTUP, 0, 0)

    def slide_next(self) -> None:
        if self._pres:
            self._pres.SlideShowWindow.View.Next()

    def slide_prev(self) -> None:
        if self._pres:
            self._pres.SlideShowWindow.View.Previous()


# ── macOS base (cursor + mouse only) ─────────────────────────────────────────

class _MacBaseController(PlatformController):
    """
    Shared cursor / mouse logic for all macOS controllers.
    Subclasses add the slide-app integration.
    """

    def __init__(self):
        import pyautogui
        self._pyautogui = pyautogui
        pyautogui.FAILSAFE = False
        pyautogui.PAUSE    = 0

    def get_screen_size(self) -> Tuple[int, int]:
        size = self._pyautogui.size()
        return (size.width, size.height)

    def get_cursor_pos(self) -> Tuple[int, int]:
        pos = self._pyautogui.position()
        return (pos.x, pos.y)

    def set_cursor_pos(self, x: int, y: int) -> None:
        self._pyautogui.moveTo(x, y)

    def mouse_down(self) -> None:
        self._pyautogui.mouseDown()

    def mouse_up(self) -> None:
        self._pyautogui.mouseUp()

    # Subclasses override these
    def slide_next(self) -> None: pass
    def slide_prev(self) -> None: pass


# ── macOS + Keynote ───────────────────────────────────────────────────────────

class MacKeynoteController(_MacBaseController):
    """
    macOS controller for Keynote (.key) presentations.
    Uses osascript to control Keynote's slideshow.
    """

    def __init__(self, presentation_path: str = ""):
        super().__init__()
        import subprocess, os, time
        self._subprocess = subprocess
        if presentation_path and os.path.exists(presentation_path):
            subprocess.run(['open', '-a', 'Keynote', presentation_path])
            time.sleep(3)
            subprocess.run(['osascript', '-e',
                'tell application "Keynote" to start front document'])
        elif presentation_path:
            print(f"Warning: file not found: {presentation_path}")
            print("Start your presentation manually.")

    def _osa(self, script: str) -> None:
        self._subprocess.run(['osascript', '-e', script], capture_output=True)

    def slide_next(self) -> None:
        self._osa('tell application "Keynote" to show next of front document')

    def slide_prev(self) -> None:
        self._osa('tell application "Keynote" to show previous of front document')


# ── macOS + PowerPoint ────────────────────────────────────────────────────────

class MacPowerPointController(_MacBaseController):
    """
    macOS controller for PowerPoint (.pptx / .ppt) presentations.

    Navigation uses System Events key codes sent directly to the PowerPoint
    process so the Hand Slider window never loses focus.

    Key codes used:
      124 = right arrow  (next slide)
      123 = left arrow   (previous slide)

    NOTE: System Events key injection requires Accessibility permissions.
    Grant them in: System Settings → Privacy & Security → Accessibility.
    """

    # AppleScript template: send a key code to PowerPoint without stealing focus
    _KEY_SCRIPT = (
        'tell application "System Events" to '
        'tell process "Microsoft PowerPoint" to key code {code}'
    )

    def __init__(self, presentation_path: str = ""):
        super().__init__()
        import subprocess, os, time
        self._subprocess = subprocess
        if presentation_path and os.path.exists(presentation_path):
            abs_path = str(Path(presentation_path).resolve())
            # Open the file and wait for PowerPoint to load it
            subprocess.run(['open', '-a', 'Microsoft PowerPoint', abs_path])
            time.sleep(4)
            # Start the slideshow from the first slide
            self._osa(
                'tell application "Microsoft PowerPoint"\n'
                '  activate\n'
                '  run slide show settings of front presentation\n'
                'end tell'
            )
            time.sleep(1)
        elif presentation_path:
            print(f"Warning: file not found: {presentation_path}")
            print("Start your presentation manually in PowerPoint.")

    def _osa(self, script: str) -> None:
        self._subprocess.run(['osascript', '-e', script], capture_output=True)

    def slide_next(self) -> None:
        self._osa(self._KEY_SCRIPT.format(code=124))   # right arrow

    def slide_prev(self) -> None:
        self._osa(self._KEY_SCRIPT.format(code=123))   # left arrow


# ── Factory ───────────────────────────────────────────────────────────────────

#: Extensions that map to PowerPoint on macOS
_PPTX_EXTS = {'.pptx', '.ppt'}

#: Extensions that map to Keynote on macOS
_KEY_EXTS   = {'.key'}


def make_platform_controller(presentation_path: str = "") -> PlatformController:
    """
    Factory: returns the correct PlatformController based on OS *and* file type.

    macOS dispatch:
      .key              → MacKeynoteController
      .pptx / .ppt      → MacPowerPointController
      (no file / other) → MacKeynoteController  (cursor-only; slide calls are no-ops)

    Windows dispatch:
      any extension     → WindowsPlatformController (PowerPoint COM)
    """
    if sys.platform == 'win32':
        return WindowsPlatformController(presentation_path)

    if sys.platform == 'darwin':
        ext = Path(presentation_path).suffix.lower() if presentation_path else ''
        if ext in _PPTX_EXTS:
            return MacPowerPointController(presentation_path)
        else:
            # .key, no file, or unknown extension → Keynote
            return MacKeynoteController(presentation_path)

    raise SystemExit("Unsupported OS. Only Windows and macOS are supported.")
