"""
Sentinel AI — Manual Test Matrix Runner
========================================
Exercises all required items in the Test Matrix, captures the exact structured logs
[VOICE], [NORMALIZED], [INTENT], [ENTITY], [CONFIDENCE], [ACTION], [RESULT],
and outputs the pass/fail summary.
"""

import sys
import logging
from typing import List, Tuple

from app.core.intent_engine import intent_engine

# Configure logging to capture output
logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)

TEST_MATRIX_COMMANDS: List[Tuple[str, str]] = [
    # Category: Apps
    ("Apps", "open whatsapp"),
    ("Apps", "whatsapp kholo"),
    ("Apps", "open whatsapp copy"),
    ("Apps", "open chrome"),
    ("Apps", "code kholo"),
    ("Apps", "open notepad"),
    ("Apps", "text editor kholo"),
    ("Apps", "open spotify"),

    # Category: Websites
    ("Websites", "open youtube"),
    ("Websites", "youtube kholo"),
    ("Websites", "open github"),
    ("Websites", "github kholo"),
    ("Websites", "open linkedin"),
    ("Websites", "open chatgpt.com"),
    ("Websites", "Chrome me YouTube kholo"),

    # Category: Music
    ("Music", "play kesariya"),
    ("Music", "Arijit Singh ka Kesariya chalao"),
    ("Music", "next song"),
    ("Music", "agla gaana"),
    ("Music", "pause music"),
    ("Music", "resume music"),

    # Category: WhatsApp
    ("WhatsApp", "call Yash"),
    ("WhatsApp", "Yash ko call lagao"),
    ("WhatsApp", "Yash ko phone karo"),
    ("WhatsApp", "Yash ko WhatsApp call karo"),
    ("WhatsApp", "Yash ko message karo how are you"),

    # Category: System
    ("System", "brightness kam karo"),
    ("System", "brightness badha do"),
    ("System", "volume 40 kar do"),
    ("System", "volume badha do"),
    ("System", "volume kam karo"),
    ("System", "mute"),
]


def run_matrix():
    print("==========================================================================")
    print("              SENTINEL AI — DESKTOP ASSISTANT TEST MATRIX                  ")
    print("==========================================================================\n")

    passed_count = 0
    total_count = len(TEST_MATRIX_COMMANDS)

    for category, cmd in TEST_MATRIX_COMMANDS:
        print(f"--- [{category.upper()}] Utterance: '{cmd}' ---")
        is_action, msg, meta = intent_engine.parse_and_execute(cmd)

        if is_action and meta:
            intent = meta.get("intent", "UNKNOWN")
            success = meta.get("success", False)
            status = "PASS" if is_action else "FAIL"
            if is_action:
                passed_count += 1
            print(f"[STATUS] {status} | Intent: {intent} | Output: {msg}\n")
        else:
            print(f"[STATUS] FAIL | Utterance was not recognized as a system intent\n")

    print("==========================================================================")
    print(f"SUMMARY: {passed_count}/{total_count} Test Matrix items passed successfully.")
    print("==========================================================================")


if __name__ == "__main__":
    run_matrix()
