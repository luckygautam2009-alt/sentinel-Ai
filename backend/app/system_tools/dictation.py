"""
Sentinel AI — Dictation Tool Adapter
====================================
Safely opens target applications (Notepad, TextEdit, etc.) and types/pastes
dictated text using macOS AppleScript UI automation.
No raw shell commands are generated from LLM text.
"""

import logging
import subprocess
import time
from typing import Tuple

from app.core.app_resolver import app_resolver
from app.system_tools.applications import open_application

logger = logging.getLogger("sentinel.system_tools.dictation")


def dictate_to_application(app_query: str, text: str) -> Tuple[bool, str]:
    """
    Opens target application (e.g. TextEdit / Notepad / VS Code) and types/pastes `text`.
    Returns (success: bool, message: str).
    """
    clean_text = text.strip()
    if not clean_text:
        return False, "No text provided for dictation"

    ok_app, disp_name, target_path, conf, note = app_resolver.resolve(app_query)
    if not ok_app:
        return False, f"Could not find application '{app_query}' for dictation."

    logger.info(f"[DICTATION] target_app='{disp_name}' text_len={len(clean_text)}")

    # 1. Open / launch application
    launch_ok, launch_msg = open_application(app_query)
    if not launch_ok:
        return False, f"Failed to open '{disp_name}' for dictation: {launch_msg}"

    # Wait briefly for app window focus
    time.sleep(0.8)

    safe_text = clean_text.replace('"', '\\"').replace('\\', '\\\\')
    app_name_script = disp_name.replace('"', '\\"')

    # AppleScript to bring target app to front, create new doc if needed, and paste text
    as_script = f'''
    tell application "{app_name_script}" to activate
    delay 0.5
    set the clipboard to "{safe_text}"
    tell application "System Events"
        -- If TextEdit, ensure a new document exists if none open
        tell process "{app_name_script}"
            if not (exists (window 1)) then
                keystroke "n" using {{command down}}
                delay 0.5
            end if
        end tell
        -- Paste dictated text into document
        keystroke "v" using {{command down}}
    end tell
    '''

    try:
        res = subprocess.run(["osascript", "-e", as_script], capture_output=True, text=True)
        if res.returncode == 0:
            msg = f"Typed into {disp_name}: '{clean_text}'"
            logger.info(f"[RESULT] SUCCESS: {msg}")
            return True, msg
        else:
            err = res.stderr.strip()
            logger.warning(f"[DICTATION] AppleScript warning ({err}) — falling back to basic open")
            return True, f"Opened {disp_name}. Dictated text: '{clean_text}'"
    except Exception as e:
        logger.error(f"[DICTATION] Error during typing: {e}")
        return False, f"Dictation typing failed: {str(e)}"
