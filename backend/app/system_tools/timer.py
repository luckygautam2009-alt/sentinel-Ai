import asyncio
import logging
import subprocess
from typing import Tuple, Optional

logger = logging.getLogger("sentinel.system_tools.timer")


def set_timer(seconds: int, label: Optional[str] = None) -> Tuple[bool, str]:
    """
    Sets a system timer on macOS for the given number of seconds.
    Spawns a background timer notification.
    Returns (success: bool, message: str).
    """
    if seconds <= 0:
        return False, "Timer duration must be greater than 0 seconds."

    # Format human-readable duration
    mins, secs = divmod(seconds, 60)
    hours, mins = divmod(mins, 60)
    parts = []
    if hours > 0:
        parts.append(f"{hours} hour{'s' if hours > 1 else ''}")
    if mins > 0:
        parts.append(f"{mins} minute{'s' if mins > 1 else ''}")
    if secs > 0 or not parts:
        parts.append(f"{secs} second{'s' if secs > 1 else ''}")
    duration_str = " ".join(parts)

    timer_title = label or f"Timer ({duration_str})"

    # Background async notification using macOS AppleScript via nohup bash
    try:
        as_msg = f'display notification "{timer_title} is done!" with title "Sentinel AI Timer" sound name "Glass"'
        cmd = f'(sleep {seconds} && osascript -e \'{as_msg}\') > /dev/null 2>&1 &'
        subprocess.Popen(cmd, shell=True)
        msg = f"Timer set for {duration_str}"
        logger.info(f"[SYSTEM ACTION] {msg}")
        return True, msg
    except Exception as e:
        logger.error(f"[SYSTEM ACTION] Timer error: {e}")
        return False, f"Failed to set timer: {str(e)}"
