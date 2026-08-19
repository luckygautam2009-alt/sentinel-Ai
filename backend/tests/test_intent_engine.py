from unittest.mock import patch
from app.core.intent_engine import intent_engine, IntentType


def test_volume_intent_parsing_english():
    """Test 'set volume to 40%' and 'set volume to 40 percent'."""
    with patch("app.core.intent_engine.set_volume", return_value=(True, "System volume set to 40%")) as mock_vol:
        is_action, msg, meta = intent_engine.parse_and_execute("set volume to 40 percent")
        assert is_action is True
        assert "40%" in msg
        assert meta["intent"] == IntentType.SET_VOLUME
        mock_vol.assert_called_once_with(40)


def test_volume_intent_parsing_hinglish():
    """Test Hinglish 'volume 40 percent kar do'."""
    with patch("app.core.intent_engine.set_volume", return_value=(True, "System volume set to 40%")) as mock_vol:
        is_action, msg, meta = intent_engine.parse_and_execute("volume 40 percent kar do")
        assert is_action is True
        assert meta["intent"] == IntentType.SET_VOLUME
        assert meta["level"] == 40
        mock_vol.assert_called_once_with(40)


def test_mute_intent_parsing():
    """Test deterministic mute intent parsing."""
    with patch("app.core.intent_engine.mute_volume", return_value=(True, "System audio muted")) as mock_mute:
        is_action, msg, meta = intent_engine.parse_and_execute("mute audio")
        assert is_action is True
        assert meta["intent"] == IntentType.MUTE
        mock_mute.assert_called_once()


def test_screenshot_intent_parsing():
    """Test deterministic screenshot intent parsing."""
    with patch("app.core.intent_engine.take_screenshot", return_value=(True, "Screenshot saved")) as mock_ss:
        is_action, msg, meta = intent_engine.parse_and_execute("take a screenshot")
        assert is_action is True
        assert meta["intent"] == IntentType.TAKE_SCREENSHOT
        mock_ss.assert_called_once()


def test_screenshot_intent_parsing_hinglish():
    """Test Hinglish 'screenshot lo'."""
    with patch("app.core.intent_engine.take_screenshot", return_value=(True, "Screenshot saved")) as mock_ss:
        is_action, msg, meta = intent_engine.parse_and_execute("screenshot lo")
        assert is_action is True
        assert meta["intent"] == IntentType.TAKE_SCREENSHOT
        mock_ss.assert_called_once()


def test_brightness_lower_intent_english():
    """Test lower brightness intent parsing."""
    with patch("app.core.intent_engine.decrease_brightness", return_value=(True, "Display brightness adjusted towards 30%")) as mock_bright:
        is_action, msg, meta = intent_engine.parse_and_execute("lower brightness")
        assert is_action is True
        assert meta["intent"] == IntentType.DECREASE_BRIGHTNESS
        mock_bright.assert_called_once()


def test_brightness_lower_intent_hinglish():
    """Test Hinglish 'brightness kam karo'."""
    with patch("app.core.intent_engine.decrease_brightness", return_value=(True, "Display brightness adjusted towards 30%")) as mock_bright:
        is_action, msg, meta = intent_engine.parse_and_execute("brightness kam karo")
        assert is_action is True
        assert meta["intent"] == IntentType.DECREASE_BRIGHTNESS
        mock_bright.assert_called_once()


def test_open_chrome_intent_english():
    """Test 'open Chrome'."""
    with patch("app.core.intent_engine.open_application", return_value=(True, "Opened Google Chrome")) as mock_open:
        is_action, msg, meta = intent_engine.parse_and_execute("open Chrome")
        assert is_action is True
        assert meta["intent"] == IntentType.OPEN_APP
        mock_open.assert_called_once()


def test_open_website_youtube():
    """Test 'open youtube' resolves to OPEN_WEBSITE."""
    with patch("app.core.intent_engine.open_website", return_value=(True, "Opened https://youtube.com")) as mock_web:
        is_action, msg, meta = intent_engine.parse_and_execute("open youtube")
        assert is_action is True
        assert meta["intent"] == IntentType.OPEN_WEBSITE
        mock_web.assert_called_once()


def test_whatsapp_call_intent():
    """Test 'call Yash' resolves to CALL_CONTACT."""
    with patch("app.core.intent_engine.call_whatsapp_contact", return_value=(True, "Calling Yash on WhatsApp...")) as mock_call:
        is_action, msg, meta = intent_engine.parse_and_execute("call Yash")
        assert is_action is True
        assert meta["intent"] == IntentType.CALL_CONTACT
        assert meta["contact"].lower() == "yash"
        mock_call.assert_called_once_with("Yash")


def test_general_ai_question_not_system_action():
    """General AI questions like 'Explain recursion' or 'hello' should return is_action=False."""
    is_action, msg, meta = intent_engine.parse_and_execute("hello")
    assert is_action is False
    assert msg is None
    assert meta is None


def test_dictate_to_app_intent_hinglish():
    """Test Hinglish 'notepad khol ke likho aaj mausam accha hai'."""
    with patch("app.core.intent_engine.dictate_to_application", return_value=(True, "Typed into TextEdit: 'aaj mausam accha hai'")) as mock_dict:
        is_action, msg, meta = intent_engine.parse_and_execute("notepad khol ke likho aaj mausam accha hai")
        assert is_action is True
        assert meta["intent"] == IntentType.DICTATE_TO_APP
        assert meta["app"] == "notepad"
        assert meta["text"] == "aaj mausam accha hai"
        mock_dict.assert_called_once_with("notepad", "aaj mausam accha hai")


def test_whatsapp_dictation_hinglish():
    """Test Hinglish 'WhatsApp khol ke Krish ko hello bolo'."""
    with patch("app.core.intent_engine.send_whatsapp_message", return_value=(True, "Sent WhatsApp message to Krish: 'hello'")) as mock_msg:
        is_action, msg, meta = intent_engine.parse_and_execute("WhatsApp khol ke Krish ko hello bolo")
        assert is_action is True
        assert meta["intent"] == IntentType.WHATSAPP_MESSAGE
        assert meta["contact"] == "Krish"
        assert meta["message"] == "hello"
        mock_msg.assert_called_once_with("Krish", "hello", auto_send=True)

