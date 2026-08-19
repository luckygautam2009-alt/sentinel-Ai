import logging
import subprocess
from typing import Tuple

logger = logging.getLogger("sentinel.system_tools.volume")


def set_volume(level: int) -> Tuple[bool, str]:
    """
    Sets system output volume level (0-100) on macOS.
    Returns (success: bool, message: str).
    """
    target_level = max(0, min(100, level))
    try:
        cmd = f"osascript -e 'set volume output volume {target_level}'"
        res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        if res.returncode == 0:
            msg = f"System volume set to {target_level}%"
            logger.info(f"[SYSTEM ACTION] {msg}")
            return True, msg
        else:
            err = res.stderr.strip() or "AppleScript error"
            logger.error(f"[SYSTEM ACTION] Failed to set volume: {err}")
            return False, f"Failed to set volume: {err}"
    except Exception as e:
        logger.error(f"[SYSTEM ACTION] Volume exception: {e}")
        return False, f"Volume adjustment error: {str(e)}"


def mute_volume() -> Tuple[bool, str]:
    """Mutes system output volume on macOS."""
    try:
        cmd = "osascript -e 'set volume output muted true'"
        res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        if res.returncode == 0:
            msg = "System audio muted"
            logger.info(f"[SYSTEM ACTION] {msg}")
            return True, msg
        else:
            err = res.stderr.strip() or "AppleScript error"
            return False, f"Failed to mute audio: {err}"
    except Exception as e:
        return False, f"Mute error: {str(e)}"


def unmute_volume() -> Tuple[bool, str]:
    """Unmutes system output volume on macOS."""
    try:
        cmd = "osascript -e 'set volume output muted false'"
        res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        if res.returncode == 0:
            msg = "System audio unmuted"
            logger.info(f"[SYSTEM ACTION] {msg}")
            return True, msg
        else:
            err = res.stderr.strip() or "AppleScript error"
            return False, f"Failed to unmute audio: {err}"
    except Exception as e:
        return False, f"Unmute error: {str(e)}"


def get_volume() -> Tuple[bool, int]:
    """Gets current volume level (0-100)."""
    try:
        cmd = "osascript -e 'output volume of (get volume settings)'"
        res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        if res.returncode == 0 and res.stdout.strip().isdigit():
            val = int(res.stdout.strip())
            return True, val
        return False, 0
    except Exception:
        return False, 0


def increase_volume(step: int = 15) -> Tuple[bool, str]:
    """Increases current volume by step percentage."""
    ok, curr = get_volume()
    target = (curr + step) if ok else 70
    return set_volume(target)


def decrease_volume(step: int = 15) -> Tuple[bool, str]:
    """Decreases current volume by step percentage."""
    ok, curr = get_volume()
    target = (curr - step) if ok else 30
    return set_volume(target)
