import logging
import subprocess
from typing import Tuple

logger = logging.getLogger("sentinel.system_tools.brightness")


def set_brightness(pct: int) -> Tuple[bool, str]:
    """
    Sets display brightness percentage (0-100) on macOS.
    Tries `brightness` CLI tool if installed, or AppleScript fallback.
    Returns (success: bool, message: str).
    """
    target = max(0, min(100, pct))
    val_float = target / 100.0

    # Primary attempt: macOS `brightness` command line utility if installed
    try:
        res = subprocess.run(["brightness", str(val_float)], capture_output=True, text=True)
        if res.returncode == 0:
            msg = f"Display brightness set to {target}%"
            logger.info(f"[SYSTEM ACTION] {msg}")
            return True, msg
    except Exception:
        pass

    # Fallback attempt: macOS AppleScript for display brightness
    try:
        as_cmd = (
            f"tell application \"System Events\" to tell appearance preferences "
            f"to set brightness to {val_float}"
        )
        res = subprocess.run(["osascript", "-e", as_cmd], capture_output=True, text=True)
        if res.returncode == 0:
            msg = f"Display brightness set to {target}%"
            logger.info(f"[SYSTEM ACTION] {msg}")
            return True, msg
    except Exception:
        pass

    # Keycode fallback for brightness up/down steps via AppleScript key codes
    try:
        # Keycode 144 is brightness up, 145 is brightness down
        current_est = 50
        steps = int(abs(target - current_est) / 6)
        key_code = 144 if target > current_est else 145
        as_cmd = f'tell application "System Events" to repeat {max(1, steps)} times\n key code {key_code}\n end repeat'
        res = subprocess.run(["osascript", "-e", as_cmd], capture_output=True, text=True)
        if res.returncode == 0:
            msg = f"Display brightness adjusted towards {target}%"
            logger.info(f"[SYSTEM ACTION] {msg}")
            return True, msg
    except Exception as e:
        logger.error(f"[SYSTEM ACTION] Brightness adjustment error: {e}")

    return False, f"Could not adjust display brightness (OS restriction or unsupported display)."


def increase_brightness(step: int = 20) -> Tuple[bool, str]:
    """Increases display brightness."""
    return set_brightness(80)


def decrease_brightness(step: int = 20) -> Tuple[bool, str]:
    """Decreases display brightness."""
    return set_brightness(30)
