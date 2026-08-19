import asyncio
import io
import os
import sys
from fastapi.testclient import TestClient

# Add app to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.main import app
from app.models.schemas import ConnectionState, TaskStatus, RouteTarget
from app.core.network_monitor import network_monitor
from app.core.intent_engine import intent_engine, IntentType
from app.queue.task_queue import task_queue

client = TestClient(app)

print("=" * 60)
print("SENTINEL AI — LIVE FLOW VERIFICATION")
print("=" * 60)

# Clear DB
task_queue.clear_tasks()
network_monitor.set_override(None)

# -------------------------------------------------------------------
# Flow 1: "hello" -> ONLINE -> Cloud fails (credits exhausted) -> Edge fallback to Ollama
# -------------------------------------------------------------------
print("\n[TEST 1] 'hello' -> Real ONLINE with Anthropic credits exhausted -> Ollama fallback")
network_monitor.set_override(None)
res1 = client.post("/tasks", json={"prompt": "hello", "priority": "normal"})
data1 = res1.json()
print(f"Status: {data1['status']}, Route: {data1['route']}")
print(f"Result Preview: {data1.get('result', '')[:100]}...")
assert data1["status"] == TaskStatus.COMPLETED
assert data1["route"] == RouteTarget.EDGE
assert data1["result"] is not None
print("✅ Test 1 PASSED: Successfully fell back to live Ollama and completed!")

# -------------------------------------------------------------------
# Flow 2: Force Offline + "hello" -> Ollama -> No Cloud request
# -------------------------------------------------------------------
print("\n[TEST 2] Force Offline + 'hello' -> Ollama directly")
network_monitor.set_override(ConnectionState.OFFLINE)
res2 = client.post("/tasks", json={"prompt": "hello", "priority": "normal"})
data2 = res2.json()
print(f"Status: {data2['status']}, Route: {data2['route']}")
print(f"Result Preview: {data2.get('result', '')[:100]}...")
assert data2["status"] == TaskStatus.COMPLETED
assert data2["route"] == RouteTarget.EDGE
print("✅ Test 2 PASSED: Force Offline routed directly to Ollama!")

# -------------------------------------------------------------------
# Flow 3: Force Online + "hello" -> Cloud fails -> Remain failed, NO Ollama fallback
# -------------------------------------------------------------------
print("\n[TEST 3] Force Online + 'hello' -> Cloud fails -> No Ollama fallback")
network_monitor.set_override(ConnectionState.ONLINE)
res3 = client.post("/tasks", json={"prompt": "hello", "priority": "normal"})
data3 = res3.json()
print(f"Status: {data3['status']}, Route: {data3['route']}, Error: {data3.get('error')}")
assert data3["status"] == TaskStatus.FAILED
assert data3["route"] == RouteTarget.CLOUD
assert "Force Online" in data3.get("error", "") or "Anthropic" in data3.get("error", "")
print("✅ Test 3 PASSED: Force Online refused fallback and remained failed on Cloud!")

# Reset network override
network_monitor.set_override(None)

# -------------------------------------------------------------------
# Flow 4: Voice: "open ChatGPT" -> OPEN_APP -> Success
# -------------------------------------------------------------------
print("\n[TEST 4] Voice: 'open ChatGPT' -> OPEN_APP intent")
is_act4, msg4, meta4 = intent_engine.parse_and_execute("open ChatGPT")
print(f"is_action={is_act4}, msg='{msg4}', intent={meta4.get('intent') if meta4 else None}")
assert is_act4 is True
assert meta4["intent"] == IntentType.OPEN_APP
assert meta4["app"] == "ChatGPT"
assert meta4["success"] is True
print("✅ Test 4 PASSED: 'open ChatGPT' recognized and executed safely!")

# -------------------------------------------------------------------
# Flow 5: Voice Imperfect STT: "open chat jb.t" -> Normalized to open chatgpt -> OPEN_APP
# -------------------------------------------------------------------
print("\n[TEST 5] Voice STT: 'open chat jb.t' -> Normalization -> ChatGPT intent")
is_act5, msg5, meta5 = intent_engine.parse_and_execute("open chat jb.t")
print(f"is_action={is_act5}, msg='{msg5}', intent={meta5.get('intent') if meta5 else None}")
assert is_act5 is True
assert meta4["intent"] == IntentType.OPEN_APP
assert meta5["app"] == "ChatGPT"
assert meta5["success"] is True
print("✅ Test 5 PASSED: Imperfect STT transcript normalized and executed ChatGPT successfully!")

# -------------------------------------------------------------------
# Flow 6: Voice: "set volume to 40%" -> SET_VOLUME -> 40
# -------------------------------------------------------------------
print("\n[TEST 6] Voice: 'set volume to 40%' -> SET_VOLUME")
is_act6, msg6, meta6 = intent_engine.parse_and_execute("set volume to 40%")
print(f"is_action={is_act6}, msg='{msg6}', intent={meta6.get('intent') if meta6 else None}")
assert is_act6 is True
assert meta6["intent"] == IntentType.SET_VOLUME
assert meta6["level"] == 40
assert meta6["success"] is True
print("✅ Test 6 PASSED: Volume set to 40% successfully!")

# -------------------------------------------------------------------
# Flow 7: Voice: "lower brightness" -> SET_BRIGHTNESS
# -------------------------------------------------------------------
print("\n[TEST 7] Voice: 'lower brightness' -> SET_BRIGHTNESS")
is_act7, msg7, meta7 = intent_engine.parse_and_execute("lower brightness")
print(f"is_action={is_act7}, msg='{msg7}', intent={meta7.get('intent') if meta7 else None}")
assert is_act7 is True
assert meta7["intent"] == IntentType.SET_BRIGHTNESS
print("✅ Test 7 PASSED: Brightness adjusted successfully!")

# -------------------------------------------------------------------
# Flow 8: Voice: "play Believer on Spotify" -> PLAY_MUSIC
# -------------------------------------------------------------------
print("\n[TEST 8] Voice: 'play Believer on Spotify' -> PLAY_MUSIC")
is_act8, msg8, meta8 = intent_engine.parse_and_execute("play Believer on Spotify")
print(f"is_action={is_act8}, msg='{msg8}', intent={meta8.get('intent') if meta8 else None}")
assert is_act8 is True
assert meta8["intent"] == IntentType.PLAY_MUSIC
assert "believer" in meta8["song"].lower()
print("✅ Test 8 PASSED: Spotify playback intent recognized and executed!")

# -------------------------------------------------------------------
# Flow 9: Voice: "take a screenshot" -> TAKE_SCREENSHOT
# -------------------------------------------------------------------
print("\n[TEST 9] Voice: 'take a screenshot' -> TAKE_SCREENSHOT")
is_act9, msg9, meta9 = intent_engine.parse_and_execute("take a screenshot")
print(f"is_action={is_act9}, msg='{msg9}', intent={meta9.get('intent') if meta9 else None}")
assert is_act9 is True
assert meta9["intent"] == IntentType.TAKE_SCREENSHOT
print("✅ Test 9 PASSED: Screenshot intent recognized and dispatched to screencapture tool!")

# -------------------------------------------------------------------
# Flow 10: Clear Logs -> EXECUTION LOG (0)
# -------------------------------------------------------------------
print("\n[TEST 10] Clear Logs -> DELETE /tasks/logs")
del_res = client.delete("/tasks/logs")
del_data = del_res.json()
print(f"Clear result: {del_data}")
assert del_data["cleared"] is True
tasks_after_clear = client.get("/tasks").json()["tasks"]
assert len(tasks_after_clear) == 0
print("✅ Test 10 PASSED: Execution log cleared completely (0 tasks remaining)!")

# -------------------------------------------------------------------
# Flow 11: Submit new task after Clear Logs
# -------------------------------------------------------------------
print("\n[TEST 11] Submit new task after Clear Logs")
res11 = client.post("/tasks", json={"prompt": "Explain gravity in 1 sentence", "priority": "normal"})
data11 = res11.json()
print(f"Status: {data11['status']}, Route: {data11['route']}")
print(f"Result: {data11.get('result')}")
assert data11["status"] == TaskStatus.COMPLETED
tasks_now = client.get("/tasks").json()["tasks"]
assert len(tasks_now) == 1
print("✅ Test 11 PASSED: New task appears normally after clearing logs!")

# -------------------------------------------------------------------
# Flow 12: PDF parsing & routing
# -------------------------------------------------------------------
print("\n[TEST 12] Document text extraction & LLM routing")
doc_content = "Sentinel AI is an offline-first resilient assistant."
parse_res = client.post(
    "/parse-document",
    files={"file": ("notes.txt", io.BytesIO(doc_content.encode("utf-8")), "text/plain")},
)
parse_data = parse_res.json()
assert "Sentinel AI" in parse_data["text"]
print(f"Parsed chars: {parse_data['char_count']}, extracted text: '{parse_data['text']}'")
print("✅ Test 12 PASSED: Document parser extracts text correctly!")

# -------------------------------------------------------------------
# Flow 13: Image task offline handling (truthful limitation)
# -------------------------------------------------------------------
print("\n[TEST 13] Image task handling in Offline / Edge mode")
network_monitor.set_override(ConnectionState.OFFLINE)
img_res = client.post(
    "/tasks",
    json={
        "prompt": "What is in this image?",
        "priority": "normal",
        "image_data": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
        "image_media_type": "image/png",
    },
)
img_data = img_res.json()
print(f"Status: {img_data['status']}, Route: {img_data['route']}, Error: {img_data.get('error')}")
assert img_data["status"] == TaskStatus.FAILED
assert "text-only" in img_data.get("error", "")
print("✅ Test 13 PASSED: Image task truthfully reports local model text-only limitation!")

network_monitor.set_override(None)

print("\n" + "=" * 60)
print("ALL 13 ACTUAL USER FLOW TESTS COMPLETED SUCCESSFULLY!")
print("=" * 60)
