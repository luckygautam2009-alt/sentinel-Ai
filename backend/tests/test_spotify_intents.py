#!/usr/bin/env python3
"""
Quick smoke test for Spotify intent recognition patterns.
Run from backend/ directory: python test_spotify_intents.py
Does NOT call any real system tools — only tests intent classification.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

# Patch system tools to avoid real execution
import unittest.mock as mock

# Mock all system tool functions before importing intent_engine
with mock.patch.dict('sys.modules', {
    'app.system_tools.volume': mock.MagicMock(set_volume=mock.MagicMock(return_value=(True, "ok")),
                                               mute_volume=mock.MagicMock(return_value=(True, "ok"))),
    'app.system_tools.brightness': mock.MagicMock(set_brightness=mock.MagicMock(return_value=(True, "ok"))),
    'app.system_tools.screenshot': mock.MagicMock(take_screenshot=mock.MagicMock(return_value=(True, "ok"))),
    'app.system_tools.timer': mock.MagicMock(set_timer=mock.MagicMock(return_value=(True, "ok"))),
}):
    pass

# Patch spotify functions directly
mock_play = mock.MagicMock(return_value=(True, "Playing"))
mock_pause = mock.MagicMock(return_value=(True, "Paused"))
mock_next = mock.MagicMock(return_value=(True, "Next"))
mock_prev = mock.MagicMock(return_value=(True, "Previous"))
mock_search = mock.MagicMock(return_value=(True, "Searching"))
mock_control = mock.MagicMock(return_value=(True, "Control"))
mock_open = mock.MagicMock(return_value=(True, "Opened"))

with mock.patch('app.system_tools.spotify.play', mock_play), \
     mock.patch('app.system_tools.spotify.pause', mock_pause), \
     mock.patch('app.system_tools.spotify.next_track', mock_next), \
     mock.patch('app.system_tools.spotify.previous_track', mock_prev), \
     mock.patch('app.system_tools.spotify.search_and_play', mock_search), \
     mock.patch('app.system_tools.spotify.control_spotify', mock_control), \
     mock.patch('app.system_tools.spotify.open_spotify', mock_open), \
     mock.patch('app.system_tools.applications.open_application', mock.MagicMock(return_value=(True, "ok"))), \
     mock.patch('app.system_tools.applications.ALLOWLISTED_APPS', {
         'spotify': ('Spotify', 'app:Spotify'),
         'chrome': ('Google Chrome', 'app:Google Chrome'),
         'chatgpt': ('ChatGPT', 'https://chatgpt.com'),
     }):
    from app.core.intent_engine import IntentEngine, IntentType
    engine = IntentEngine()

    TESTS = [
        # (input, expected_intent, expected_keyword_in_result)
        ("open Spotify and play music",    IntentType.PLAY_MUSIC,     None),
        ("Spotify chalao",                 IntentType.RESUME_MUSIC,   None),
        ("play Believer",                  IntentType.PLAY_MUSIC,     "Believer"),
        ("play Believer by Imagine Dragons", IntentType.PLAY_MUSIC,   "Believer"),
        ("next song",                      IntentType.SKIP_MUSIC,     None),
        ("agla gana",                      IntentType.SKIP_MUSIC,     None),
        ("previous song",                  IntentType.PREVIOUS_MUSIC, None),
        ("pause Spotify",                  IntentType.PAUSE_MUSIC,    None),
        ("resume Spotify",                 IntentType.RESUME_MUSIC,   None),
        ("Spotify kholo aur Believer chalao", IntentType.PLAY_MUSIC,  "Believer"),
        ("Spotify pe music chalao",        IntentType.PLAY_MUSIC,     None),
        ("Believer chalao",                IntentType.PLAY_MUSIC,     "Believer"),
        ("Arijit Singh ka Kesariya chalao", IntentType.PLAY_MUSIC,   "Kesariya"),
        ("gana roko",                      IntentType.PAUSE_MUSIC,    None),
        ("Spotify pe pause karo",          IntentType.PAUSE_MUSIC,    None),
        ("play Believer on Spotify",       IntentType.PLAY_MUSIC,     "Believer"),
        # STT mishearing: "open spot if i and play believer"
        ("open spot if i and play believer", IntentType.PLAY_MUSIC,  "believer"),
        ("Spotify resume karo",            IntentType.RESUME_MUSIC,   None),
        ("pichla gana",                    IntentType.PREVIOUS_MUSIC, None),
        ("gana badlo",                     IntentType.SKIP_MUSIC,     None),
    ]

    PASS = 0
    FAIL = 0
    for phrase, expected_intent, keyword in TESTS:
        mock_search.reset_mock()
        mock_play.reset_mock()
        mock_pause.reset_mock()
        mock_next.reset_mock()
        mock_prev.reset_mock()

        is_action, result, details = engine.parse_and_execute(phrase)
        got_intent = details.get("intent") if details else None

        intent_ok = (got_intent == expected_intent)
        keyword_ok = True
        if keyword and mock_search.called:
            call_args = mock_search.call_args
            query_arg = (call_args.args[0] if call_args.args else
                         call_args.kwargs.get("query", ""))
            keyword_ok = keyword.lower() in query_arg.lower()

        status = "✅ PASS" if (intent_ok and keyword_ok) else "❌ FAIL"
        if intent_ok and keyword_ok:
            PASS += 1
        else:
            FAIL += 1

        print(f"{status}  [{phrase!r}]")
        if not intent_ok:
            print(f"       expected intent={expected_intent!r}, got={got_intent!r}")
        if not keyword_ok:
            print(f"       expected keyword '{keyword}' in search query, search_and_play args={mock_search.call_args}")

    print(f"\n{'='*60}")
    print(f"Results: {PASS} passed, {FAIL} failed out of {len(TESTS)} tests")
