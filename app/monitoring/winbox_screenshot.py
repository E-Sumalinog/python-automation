from datetime import datetime
from pathlib import Path
import ctypes
from PIL import ImageGrab

SCREENSHOT_DIR = Path(__file__).resolve().parents[2] / "logs" / "screenshots"


def focus_winbox_window(title_substring: str = "WinBox") -> bool:
    user32 = ctypes.windll.user32
    found_hwnd = None

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def enum_cb(hwnd, _):
        nonlocal found_hwnd
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                if title_substring.lower() in buf.value.lower():
                    found_hwnd = hwnd
                    return False
        return True

    user32.EnumWindows(enum_cb, 0)
    if found_hwnd:
        user32.ShowWindow(found_hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(found_hwnd)
        return True
    return False


def capture_winbox_screenshot(title_substring: str = "WinBox") -> Path:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    focus_winbox_window(title_substring)
    filename = f"mikrotik_terminal_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
    output_path = SCREENSHOT_DIR / filename
    img = ImageGrab.grab()
    img.save(output_path)
    return output_path