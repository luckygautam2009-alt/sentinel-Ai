import logging
from typing import Optional
from fastapi import APIRouter, File, HTTPException, UploadFile

from app.core.stt import transcribe_audio
from app.core.intent_engine import intent_engine

logger = logging.getLogger("sentinel.voice")
router = APIRouter()

SUPPORTED_AUDIO_EXTENSIONS = {"wav", "mp3", "webm", "ogg", "m4a", "flac"}


@router.post("/voice/transcribe")
async def transcribe_voice(file: UploadFile = File(...)):
    """
    Accepts an audio file upload and transcribes it locally using faster-whisper.
    Works 100% offline once the Whisper model is downloaded.
    Returns the transcript text, detected language, normalized text, and
    whether it was executed as a safe system action.
    """
    filename = file.filename or "audio.wav"
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "wav"

    if ext not in SUPPORTED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported audio format '.{ext}'. Supported: {', '.join(SUPPORTED_AUDIO_EXTENSIONS)}",
        )

    try:
        audio_bytes = await file.read()
        if not audio_bytes:
            raise HTTPException(status_code=400, detail="Uploaded audio file is empty.")

        transcript, language = transcribe_audio(audio_bytes, filename=filename)

        if not transcript:
            return {
                "transcript": "",
                "normalized_transcript": "",
                "language": language,
                "is_system_action": False,
                "action_result": None,
                "action_meta": None,
            }

        normalized = intent_engine.normalize(transcript)

        # Run through deterministic intent engine
        is_action, action_msg, action_meta = intent_engine.parse_and_execute(transcript)

        return {
            "transcript": transcript,
            "normalized_transcript": normalized,
            "language": language,
            "is_system_action": is_action,
            "action_result": action_msg,
            "action_meta": {
                "intent": action_meta["intent"].value if action_meta and "intent" in action_meta else None,
                "success": action_meta.get("success", False) if action_meta else None,
                "clarification_needed": action_meta.get("clarification_needed", False) if action_meta else False,
            } if action_meta else None,
        }

    except RuntimeError as re:
        logger.error(f"[VOICE] STT engine error: {re}")
        raise HTTPException(status_code=422, detail=str(re))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[VOICE] Unexpected error: {e}")
        raise HTTPException(status_code=500, detail=f"Voice transcription failed: {str(e)}")
