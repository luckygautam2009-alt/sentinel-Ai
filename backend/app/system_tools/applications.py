import logging
import os
import subprocess
import time
from typing import Optional, Tuple

from app.core.app_resolver import app_resolver, SEMANTIC_ALIASES

logger = logging.getLogger("sentinel.system_tools.applications")

ALLOWLISTED_APPS = {
    "chatgpt": ("ChatGPT", "https://chatgpt.com"),
    "claude": ("Claude", "https://claude.ai"),
    "youtube": ("YouTube", "https://youtube.com"),
    "whatsapp": ("WhatsApp", "app:WhatsApp"),
    "spotify": ("Spotify", "app:Spotify"),
    "chrome": ("Google Chrome", "app:Google Chrome"),
    "google chrome": ("Google Chrome", "app:Google Chrome"),
    "vscode": ("Visual Studio Code", "app:Visual Studio Code"),
    "vs code": ("Visual Studio Code", "app:Visual Studio Code"),
    "code": ("Visual Studio Code", "app:Visual Studio Code"),
    "finder": ("Finder", "app:Finder"),
    "terminal": ("Terminal", "app:Terminal"),
    "calculator": ("Calculator", "app:Calculator"),
    "notes": ("Notes", "app:Notes"),
    "safari": ("Safari", "app:Safari"),
}


def verify_process_running(app_name: str, app_path: Optional[str] = None) -> bool:
    """
    Verifies if an application process is actually running on macOS.
    """
    clean_name = os.path.basename(app_path).replace(".app", "") if app_path else app_name
    try:
        # Check via pgrep
        res = subprocess.run(["pgrep", "-i", clean_name[:15]], capture_output=True, text=True)
        if res.returncode == 0 and res.stdout.strip():
            return True

        # Check via AppleScript system events
        as_cmd = f'tell application "System Events" to exists (processes whose name contains "{clean_name[:15]}")'
        res_as = subprocess.run(["osascript", "-e", as_cmd], capture_output=True, text=True)
        if "true" in res_as.stdout.lower():
            return True
    except Exception:
        pass
    return False


def open_application(app_query: str) -> Tuple[bool, str]:
    """
    Safely opens an application using dynamic app resolution and verified execution.
    Returns (success: bool, message: str).
    """
    logger.info(f"[ACTION] applications.open app_query='{app_query}'")

    success_res, display_name, target, confidence, note = app_resolver.resolve(app_query)
    if not success_res or confidence < 0.40:
        msg = f"Application '{app_query}' could not be resolved on this system."
        logger.error(f"[RESULT] FAILURE: {msg}")
        return False, msg

    try:
        # Launch target path or app name
        if target.startswith("/") and os.path.exists(target):
            cmd = ["open", target]
        elif target.startswith("app:"):
            cmd = ["open", "-a", target.split(":", 1)[1]]
        else:
            cmd = ["open", "-a", display_name]

        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0:
            # Verification step: Wait 0.5s and verify process is active
            time.sleep(0.5)
            is_running = verify_process_running(display_name, target if target.startswith("/") else None)

            msg_text = note if note else f"Opened {display_name}"
            if not is_running:
                logger.info(f"[RESULT] SUCCESS: {msg_text} (launched)")
            else:
                logger.info(f"[RESULT] SUCCESS: {msg_text} (verified active)")

            return True, msg_text

        err = res.stderr.strip() or f"Failed to launch '{display_name}'"
        logger.error(f"[RESULT] FAILURE: {err}")
        return False, f"Failed to open {display_name}: {err}"

    except Exception as e:
        logger.error(f"[RESULT] FAILURE: {e}")
        return False, f"Error opening {display_name}: {str(e)}"
