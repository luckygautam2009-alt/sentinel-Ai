import pytest
from unittest.mock import patch, MagicMock

from app.core.command_normalizer import command_normalizer
from app.core.intent_engine import intent_engine, IntentType
from app.core.app_resolver import app_resolver
from app.core.website_resolver import website_resolver
from app.core.music_resolver import music_resolver
from app.core.entity_resolver import entity_resolver


def test_command_normalizer_hinglish_verbs():
    """Verify command normalizer transforms Hinglish/Hindi variant verbs into canonical tokens."""
    _, canonical1 = command_normalizer.normalize("whatsapp kholo")
    assert "open" in canonical1 or "whatsapp" in canonical1

    _, canonical2 = command_normalizer.normalize("Arijit Singh ka Kesariya chalao")
    assert "play" in canonical2

    _, canonical3 = command_normalizer.normalize("brightness kam karo")
    assert "decrease" in canonical3 or "kam" in canonical3

    _, canonical4 = command_normalizer.normalize("agla gaana")
    assert "next" in canonical4


def test_app_resolver_copy_and_semantic_aliases():
    """Verify app resolver resolves renamed/copy apps and semantic aliases."""
    # Test semantic alias 'text editor' -> TextEdit
    ok, disp, target, conf, note = app_resolver.resolve("text editor")
    assert ok is True
    assert disp == "TextEdit" or "TextEdit" in target

    # Test 'code' -> Visual Studio Code
    ok, disp, target, conf, note = app_resolver.resolve("code")
    assert ok is True
    assert "Visual Studio Code" in disp or "Visual Studio Code" in target


def test_website_resolver_browser_preference():
    """Verify website resolver extracts explicit browser preference and canonical URLs."""
    is_web, disp, target_url, browser, conf = website_resolver.resolve("Chrome me YouTube kholo")
    assert is_web is True
    assert "youtube.com" in target_url
    assert browser == "Google Chrome"

    is_web, disp, target_url, browser, conf = website_resolver.resolve("open chatgpt.com")
    assert is_web is True
    assert "chatgpt.com" in target_url


def test_music_resolver_hinglish_artist():
    """Verify music query extractor extracts song & artist from Hinglish utterances."""
    song, artist, query, conf = music_resolver.resolve("Arijit Singh ka Kesariya chalao")
    assert song.lower() == "kesariya"
    assert artist.lower() == "arijit singh"
    assert "kesariya" in query.lower()


def test_intent_engine_apps_matrix():
    """Test Intent Engine classification for App test matrix utterances."""
    with patch("app.core.intent_engine.open_application", return_value=(True, "Opened Application")) as mock_open:
        # open whatsapp
        is_act, msg, meta = intent_engine.parse_and_execute("open whatsapp")
        assert is_act is True
        assert meta["intent"] == IntentType.OPEN_APP

        # whatsapp kholo
        is_act, msg, meta = intent_engine.parse_and_execute("whatsapp kholo")
        assert is_act is True
        assert meta["intent"] == IntentType.OPEN_APP

        # open chrome
        is_act, msg, meta = intent_engine.parse_and_execute("open chrome")
        assert is_act is True
        assert meta["intent"] == IntentType.OPEN_APP

        # code kholo
        is_act, msg, meta = intent_engine.parse_and_execute("code kholo")
        assert is_act is True
        assert meta["intent"] == IntentType.OPEN_APP

        # open notepad
        is_act, msg, meta = intent_engine.parse_and_execute("open notepad")
        assert is_act is True
        assert meta["intent"] == IntentType.OPEN_APP


def test_intent_engine_websites_matrix():
    """Test Intent Engine classification for Website test matrix utterances."""
    with patch("app.core.intent_engine.open_website", return_value=(True, "Opened Website")) as mock_web:
        is_act, msg, meta = intent_engine.parse_and_execute("open youtube")
        assert is_act is True
        assert meta["intent"] == IntentType.OPEN_WEBSITE

        is_act, msg, meta = intent_engine.parse_and_execute("youtube kholo")
        assert is_act is True
        assert meta["intent"] == IntentType.OPEN_WEBSITE

        is_act, msg, meta = intent_engine.parse_and_execute("open github")
        assert is_act is True
        assert meta["intent"] == IntentType.OPEN_WEBSITE

        is_act, msg, meta = intent_engine.parse_and_execute("Chrome me YouTube kholo")
        assert is_act is True
        assert meta["intent"] == IntentType.OPEN_WEBSITE
        assert meta["browser"] == "Google Chrome"


def test_intent_engine_music_matrix():
    """Test Intent Engine classification for Music test matrix utterances."""
    with patch("app.core.intent_engine.search_and_play", return_value=(True, "Playing song")) as mock_play, \
         patch("app.core.intent_engine.next_track", return_value=(True, "Next track")) as mock_next, \
         patch("app.core.intent_engine.pause", return_value=(True, "Paused")) as mock_pause, \
         patch("app.core.intent_engine.play", return_value=(True, "Resumed")) as mock_resume:

        is_act, msg, meta = intent_engine.parse_and_execute("play kesariya")
        assert is_act is True
        assert meta["intent"] == IntentType.PLAY_MUSIC

        is_act, msg, meta = intent_engine.parse_and_execute("agla gaana")
        assert is_act is True
        assert meta["intent"] == IntentType.SKIP_MUSIC

        is_act, msg, meta = intent_engine.parse_and_execute("pause music")
        assert is_act is True
        assert meta["intent"] == IntentType.PAUSE_MUSIC

        is_act, msg, meta = intent_engine.parse_and_execute("resume music")
        assert is_act is True
        assert meta["intent"] == IntentType.RESUME_MUSIC


def test_intent_engine_whatsapp_matrix():
    """Test Intent Engine classification for WhatsApp call & message utterances."""
    with patch("app.core.intent_engine.call_whatsapp_contact", return_value=(True, "Calling Yash")) as mock_call, \
         patch("app.core.intent_engine.send_whatsapp_message", return_value=(True, "Message sent")) as mock_send:

        # call Yash
        is_act, msg, meta = intent_engine.parse_and_execute("call Yash")
        assert is_act is True
        assert meta["intent"] == IntentType.CALL_CONTACT
        assert meta["contact"].lower() == "yash"

        # Yash ko call lagao
        is_act, msg, meta = intent_engine.parse_and_execute("Yash ko call lagao")
        assert is_act is True
        assert meta["intent"] == IntentType.CALL_CONTACT

        # Yash ko phone karo
        is_act, msg, meta = intent_engine.parse_and_execute("Yash ko phone karo")
        assert is_act is True
        assert meta["intent"] == IntentType.CALL_CONTACT

        # Yash ko message karo how are you
        is_act, msg, meta = intent_engine.parse_and_execute("Yash ko message karo how are you")
        assert is_act is True
        assert meta["intent"] == IntentType.WHATSAPP_MESSAGE
        assert "yash" in meta["contact"].lower()
        assert "how are you" in meta["message"].lower()


def test_intent_engine_system_controls_matrix():
    """Test Intent Engine classification for System volume and brightness utterances."""
    with patch("app.core.intent_engine.set_volume", return_value=(True, "Volume 40%")) as mock_vol, \
         patch("app.core.intent_engine.increase_volume", return_value=(True, "Volume increased")) as mock_inc_vol, \
         patch("app.core.intent_engine.decrease_volume", return_value=(True, "Volume decreased")) as mock_dec_vol, \
         patch("app.core.intent_engine.mute_volume", return_value=(True, "Muted")) as mock_mute, \
         patch("app.core.intent_engine.increase_brightness", return_value=(True, "Brightness increased")) as mock_inc_b, \
         patch("app.core.intent_engine.decrease_brightness", return_value=(True, "Brightness decreased")) as mock_dec_b:

        is_act, msg, meta = intent_engine.parse_and_execute("volume 40 kar do")
        assert is_act is True
        assert meta["intent"] == IntentType.SET_VOLUME
        assert meta["level"] == 40

        is_act, msg, meta = intent_engine.parse_and_execute("volume badha do")
        assert is_act is True
        assert meta["intent"] == IntentType.INCREASE_VOLUME

        is_act, msg, meta = intent_engine.parse_and_execute("volume kam karo")
        assert is_act is True
        assert meta["intent"] == IntentType.DECREASE_VOLUME

        is_act, msg, meta = intent_engine.parse_and_execute("mute")
        assert is_act is True
        assert meta["intent"] == IntentType.MUTE

        is_act, msg, meta = intent_engine.parse_and_execute("brightness badha do")
        assert is_act is True
        assert meta["intent"] == IntentType.INCREASE_BRIGHTNESS

        is_act, msg, meta = intent_engine.parse_and_execute("brightness kam karo")
        assert is_act is True
        assert meta["intent"] == IntentType.DECREASE_BRIGHTNESS


def test_compound_commands():
    """Test compound command parsing: 'Spotify kholo aur music chalao'."""
    with patch("app.core.intent_engine.open_application", return_value=(True, "Opened Spotify")) as mock_open, \
         patch("app.core.intent_engine.play", return_value=(True, "Resumed playback")) as mock_play:

        is_act, msg, meta = intent_engine.parse_and_execute("Spotify kholo aur music chalao")
        assert is_act is True
        assert meta["compound"] is True
