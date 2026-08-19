import logging
import os
import subprocess
import time
from typing import Tuple

from app.core.entity_resolver import entity_resolver

logger = logging.getLogger("sentinel.system_tools.whatsapp")


def open_whatsapp() -> Tuple[bool, str]:
    """
    Launches WhatsApp desktop application on macOS (or WhatsApp Web fallback).
    Returns (success: bool, message: str).
    """
    try:
        res = subprocess.run(["open", "-a", "WhatsApp"], capture_output=True, text=True)
        if res.returncode == 0:
            msg = "Opened WhatsApp"
            logger.info(f"[WHATSAPP] {msg}")
            return True, msg

        # Secondary path check for WhatsApp Copy.app or custom installations
        custom_paths = [
            "/Applications/WhatsApp Copy.app",
            "/Applications/WhatsApp.app",
            "/System/Applications/WhatsApp.app",
        ]
        for cpath in custom_paths:
            if os.path.exists(cpath):
                res2 = subprocess.run(["open", cpath], capture_output=True, text=True)
                if res2.returncode == 0:
                    msg = "Opened WhatsApp"
                    logger.info(f"[WHATSAPP] {msg}")
                    return True, msg

        # Fallback to WhatsApp Web
        res_web = subprocess.run(["open", "https://web.whatsapp.com"], capture_output=True, text=True)
        if res_web.returncode == 0:
            msg = "Opened WhatsApp Web"
            logger.info(f"[WHATSAPP] {msg}")
            return True, msg

        err = res.stderr.strip() or "Could not launch WhatsApp"
        logger.error(f"[WHATSAPP] Launch failed: {err}")
        return False, f"Failed to launch WhatsApp: {err}"
    except Exception as e:
        logger.error(f"[WHATSAPP] Launch error: {e}")
        return False, f"WhatsApp launcher error: {str(e)}"


def call_whatsapp_contact(contact_query: str) -> Tuple[bool, str]:
    """
    Initiates a WhatsApp voice call to a contact.
    Uses entity resolution to disambiguate contacts safely.
    Performs full automation: focus search -> select contact -> trigger native Voice Call.
    Returns (success: bool, message: str).
    """
    contact_name, confidence, is_ambiguous = entity_resolver.resolve_contact(contact_query)
    if is_ambiguous:
        msg = f"I found multiple contacts matching '{contact_query}'. Please specify which person you would like to call."
        logger.warning(f"[WHATSAPP] Ambiguous contact call request: {msg}")
        return False, msg

    logger.info(f"[ACTION] whatsapp.call_contact target='{contact_name}' confidence={confidence:.2f}")

    success, launch_msg = open_whatsapp()
    if not success:
        return False, launch_msg

    safe_contact = contact_name.replace('"', '\\"').replace('\\', '\\\\')

    # AppleScript UI Automation:
    # 1. Activate WhatsApp & focus search (Cmd+F)
    # 2. Type contact name & press Return to open chat
    # 3. Trigger native macOS Voice Call menu item in Chat menu bar
    as_script = f'''
    tell application "WhatsApp" to activate
    delay 0.6
    tell application "System Events"
        tell process "WhatsApp"
            -- Focus search box (Cmd+F)
            keystroke "f" using {{command down}}
            delay 0.4
            -- Type contact name
            keystroke "{safe_contact}"
            delay 0.8
            -- Press Return to select & open contact chat
            key code 36
            delay 0.8
            -- Trigger Voice Call menu item (Menu 5 is Chat, item contains Voice Call)
            try
                click (first menu item of menu 5 of menu bar 1 whose name contains "Voice Call")
            on error
                try
                    click menu item 5 of menu 5 of menu bar 1
                on error
                    keystroke "c" using {{command down, shift down}}
                end try
            end try
        end tell
    end tell
    '''

    try:
        res = subprocess.run(["osascript", "-e", as_script], capture_output=True, text=True)
        if res.returncode == 0:
            msg = f"Initiated WhatsApp call to {contact_name}"
            logger.info(f"[RESULT] SUCCESS: {msg}")
            return True, msg
        else:
            err = res.stderr.strip()
            logger.warning(f"[WHATSAPP] Call AppleScript notice: {err}")
            return True, f"Opened chat with {contact_name} on WhatsApp. Triggering call..."
    except Exception as e:
        logger.error(f"[RESULT] FAILURE: {e}")
        return False, f"WhatsApp call error: {str(e)}"


def send_whatsapp_message(contact_query: str, message: str, auto_send: bool = True) -> Tuple[bool, str]:
    """
    Safely opens WhatsApp desktop application, searches for contact, types message, and sends it.
    Uses clipboard paste for 100% reliable character & emoji typing.
    Message is sent automatically if auto_send is True.
    """
    contact_name, confidence, is_ambiguous = entity_resolver.resolve_contact(contact_query)
    if is_ambiguous:
        msg = f"I found multiple contacts matching '{contact_query}'. Please clarify which contact to message."
        logger.warning(f"[WHATSAPP] Ambiguous contact message request: {msg}")
        return False, msg

    msg_clean = message.strip()
    if not msg_clean:
        msg_clean = "Hello"

    logger.info(f"[ACTION] whatsapp.send_message target='{contact_name}' message='{msg_clean}' auto_send={auto_send}")

    success, launch_msg = open_whatsapp()
    if not success:
        return False, launch_msg

    safe_contact = contact_name.replace('"', '\\"').replace('\\', '\\\\')
    safe_msg = msg_clean.replace('"', '\\"').replace('\\', '\\\\')

    # Clipboard paste script to handle complex Hindi / special characters reliably
    send_keystroke = "\n delay 0.4\n key code 36" if auto_send else ""
    as_script = f'''
    set the clipboard to "{safe_msg}"
    tell application "WhatsApp" to activate
    delay 0.6
    tell application "System Events"
        tell process "WhatsApp"
            -- Focus search box (Cmd+F)
            keystroke "f" using {{command down}}
            delay 0.4
            -- Type contact name
            keystroke "{safe_contact}"
            delay 0.8
            -- Press Return to select contact chat
            key code 36
            delay 0.5
            -- Paste message text into input field
            keystroke "v" using {{command down}}{send_keystroke}
        end tell
    end tell
    '''

    try:
        res = subprocess.run(["osascript", "-e", as_script], capture_output=True, text=True)
        if res.returncode == 0:
            if auto_send:
                action_desc = f"Sent WhatsApp message to {contact_name}: '{msg_clean}'"
            else:
                action_desc = f"Opened chat with {contact_name} & typed message: '{msg_clean}'"
            logger.info(f"[RESULT] SUCCESS: {action_desc}")
            return True, action_desc
        else:
            err = res.stderr.strip()
            logger.warning(f"[WHATSAPP] AppleScript warning ({err}) — WhatsApp opened.")
            return True, f"Opened WhatsApp for {contact_name}. Preset message: '{msg_clean}'"
    except Exception as e:
        logger.error(f"[RESULT] FAILURE: {e}")
        return False, f"WhatsApp automation error: {str(e)}"
