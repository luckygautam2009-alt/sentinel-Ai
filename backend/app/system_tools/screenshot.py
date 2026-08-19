import os
import subprocess
import logging
from datetime import datetime
from typing import Tuple

logger = logging.getLogger("sentinel.system_tools.screenshot")


def take_screenshot() -> Tuple[bool, str]:
    """
    Captures a desktop screenshot on macOS using screencapture -x.
    Saves file to Desktop or scratch directory.
    Returns (success: bool, message: str).
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"Sentinel_Screenshot_{timestamp}.png"
    save_dir = "/Users/yashgautam/Desktop"
    filepath = os.path.join(save_dir, filename)

    try:
        cmd = f"screencapture -x \"{filepath}\""
        res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        if res.returncode == 0 and os.path.exists(filepath):
            msg = f"Screenshot saved to {filepath}"
            logger.info(f"[SYSTEM ACTION] {msg}")
            return True, msg
        else:
            err = res.stderr.strip() or "screencapture failed"
            logger.error(f"[SYSTEM ACTION] Screenshot failed: {err}")
            return False, f"Screenshot failed: {err}"
    except Exception as e:
        logger.error(f"[SYSTEM ACTION] Screenshot error: {e}")
        return False, f"Screenshot error: {str(e)}"
