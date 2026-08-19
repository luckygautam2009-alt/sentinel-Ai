import os
import sys
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.main import app
from app.core.intent_engine import intent_engine

client = TestClient(app)

print("=" * 70)
print("SENTINEL AI — VOICE PIPELINE END-TO-END VERIFICATION")
print("=" * 70)

test_commands = [
    ("open Chrome", "OPEN_APP", True),
    ("open ChatGPT", "OPEN_APP", True),
    ("play Believer on Spotify", "PLAY_MUSIC", True),
    ("set volume to 40 percent", "SET_VOLUME", True),
    ("lower brightness", "SET_BRIGHTNESS", True),
    ("take a screenshot", "TAKE_SCREENSHOT", True),
    ("hello", "ASK_AI", False),
    ("Spotify chalao", "RESUME_MUSIC", True),
    ("volume 40 percent kar do", "SET_VOLUME", True),
    ("ChatGPT kholo", "OPEN_APP", True),
    ("brightness kam karo", "SET_BRIGHTNESS", True),
]

for cmd, expected_intent, expected_is_action in test_commands:
    is_action, msg, meta = intent_engine.parse_and_execute(cmd)
    intent_name = meta.get("intent") if meta else ("SYSTEM_ACTION" if is_action else "ASK_AI")
    print(f"\n[VOICE INPUT] \"{cmd}\"")
    print(f" -> is_system_action: {is_action}")
    print(f" -> intent: {intent_name}")
    print(f" -> execution message: {msg}")
    
    assert is_action == expected_is_action, f"Expected is_action={expected_is_action} for '{cmd}', got {is_action}"
    if expected_is_action:
        assert meta is not None, f"Expected metadata for '{cmd}'"
        assert meta["intent"] == expected_intent, f"Expected intent {expected_intent}, got {meta['intent']}"
    print(f"✅ PASSED: \"{cmd}\" -> {intent_name}")

print("\n" + "=" * 70)
print("ALL VOICE PIPELINE COMMANDS VERIFIED SUCCESSFULLY!")
print("=" * 70)
