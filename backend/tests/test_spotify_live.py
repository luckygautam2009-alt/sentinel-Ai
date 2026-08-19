#!/usr/bin/env python3
"""
Live macOS Spotify adapter test.
Run from backend/ directory: python test_spotify_live.py
Actually calls AppleScript — Spotify must be installed.
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from app.system_tools.spotify import (
    open_spotify, play, pause, next_track, previous_track, search_and_play
)

PASS = 0
FAIL = 0

def check(label, ok, msg):
    global PASS, FAIL
    status = "✅ PASS" if ok else "❌ FAIL"
    if ok:
        PASS += 1
    else:
        FAIL += 1
    print(f"{status}  {label}")
    print(f"         → {msg}")
    print()

print("=" * 60)
print("SENTINEL AI — LIVE SPOTIFY ADAPTER TESTS")
print("=" * 60)
print()

print("TEST 1: open_spotify()")
ok, msg = open_spotify()
check("open_spotify()", ok, msg)

print("TEST 2: play()  (resume/start)")
ok, msg = play()
check("play()", ok, msg)

import time
time.sleep(2)

print("TEST 3: next_track()")
ok, msg = next_track()
check("next_track()", ok, msg)

time.sleep(2)

print("TEST 4: previous_track()")
ok, msg = previous_track()
check("previous_track()", ok, msg)

time.sleep(2)

print("TEST 5: pause()")
ok, msg = pause()
check("pause()", ok, msg)

time.sleep(1)

print("TEST 6: search_and_play('Believer Imagine Dragons')")
ok, msg = search_and_play("Believer Imagine Dragons")
check("search_and_play('Believer Imagine Dragons')", ok, msg)

time.sleep(3)

print("TEST 7: search_and_play('Kesariya Arijit Singh')")
ok, msg = search_and_play("Kesariya Arijit Singh")
check("search_and_play('Kesariya Arijit Singh')", ok, msg)

time.sleep(2)

print("TEST 8: pause() after song play")
ok, msg = pause()
check("pause() after song play", ok, msg)

print("=" * 60)
print(f"Live Test Results: {PASS} passed, {FAIL} failed out of {PASS+FAIL}")
print("=" * 60)
