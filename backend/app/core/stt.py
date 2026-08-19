import io
import logging
import tempfile
import os
from typing import Optional, Tuple

logger = logging.getLogger("sentinel.stt")

# Global lazy-loaded model instance to avoid repeatedly loading
_whisper_model = None
_WHISPER_MODEL_SIZE = "tiny"  # tiny (~75MB) — lightweight, fast, works fully offline

# Domain vocabulary prompt to boost Hinglish system command recognition accuracy
DOMAIN_INITIAL_PROMPT = (
    "WhatsApp, Spotify, Chrome, Notepad, TextEdit, VS Code, "
    "call Yash, message Krish, volume 40%, brightness 50%, "
    "hinglish, open, kholo, likho, chalao, bolo, suno"
)


def _get_whisper_model():
    """Lazily load the Whisper model on first use. Downloads on first call, cached after."""
    global _whisper_model
    if _whisper_model is not None:
        return _whisper_model
    try:
        from faster_whisper import WhisperModel
        logger.info(f"[STT] Loading faster-whisper model '{_WHISPER_MODEL_SIZE}' locally (first run may download)...")
        _whisper_model = WhisperModel(_WHISPER_MODEL_SIZE, device="cpu", compute_type="int8")
        logger.info("[STT] Faster-Whisper model loaded successfully.")
        return _whisper_model
    except ImportError:
        raise RuntimeError(
            "Local STT requires 'faster-whisper'. "
            "Install with: pip install faster-whisper"
        )


def transcribe_audio(audio_bytes: bytes, filename: str = "audio.wav") -> Tuple[str, str]:
    """
    Transcribes audio bytes locally using faster-whisper (Whisper 'tiny' model).
    Optimized for low-latency CPU inference (beam_size=2 + VAD filter + domain prompt).
    Returns (transcript: str, language: str).
    Raises RuntimeError with a clear message if the model or library is unavailable.
    """
    model = _get_whisper_model()

    # Write audio bytes to a temporary file so faster-whisper can read it
    suffix = f".{filename.rsplit('.', 1)[-1]}" if "." in filename else ".wav"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name

    try:
        logger.info(f"[STT] Transcribing audio ({len(audio_bytes)} bytes) with low-latency beam_size=2 & VAD...")
        segments, info = model.transcribe(
            tmp_path,
            beam_size=2,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=400),
            initial_prompt=DOMAIN_INITIAL_PROMPT,
        )
        transcript = " ".join([seg.text for seg in segments]).strip()
        language = info.language or "en"
        logger.info(f"[STT] Transcription complete: lang={language}, text='{transcript[:100]}'")
        return transcript, language
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
