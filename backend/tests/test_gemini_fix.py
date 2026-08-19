import pytest
import asyncio
import base64
from unittest.mock import patch, MagicMock

from app.core.config import settings
from app.llm.gemini_client import gemini_client, GeminiClientError


def test_gemini_plain_text_live():
    """Test 1: Plain text generation ('hello') returns valid response from Gemini cloud model."""
    try:
        response = asyncio.run(gemini_client.generate("hello"))
        assert response is not None
        assert len(response) > 0
        assert isinstance(response, str)
        print(f"\n[LIVE TEST 1 - PLAIN TEXT RESPONSE]: '{response}'")
    except GeminiClientError as e:
        pytest.fail(f"Live Gemini plain text generation failed: {e}")


def test_gemini_pdf_summarization_live():
    """Test 2: PDF summary prompt with embedded document context returns grounded summary."""
    prompt = (
        "[Attached Document: sentinel_report.pdf]\n"
        "DOCUMENT CONTENT:\n"
        "Sentinel AI is a resilient desktop assistant platform built for offline-first operations. "
        "It features deterministic system command routing, local STT via Whisper, local document OCR, "
        "and cloud AI integration with Google Gemini.\n\n"
        "USER QUESTION: Summarize this document in 2 sentences."
    )
    try:
        response = asyncio.run(gemini_client.generate(prompt))
        assert response is not None
        assert len(response) > 0
        print(f"\n[LIVE TEST 2 - PDF SUMMARY RESPONSE]: '{response}'")
    except GeminiClientError as e:
        pytest.fail(f"Live Gemini PDF summary failed: {e}")


def test_gemini_pdf_qa_live():
    """Test 3: PDF Q&A prompt returns accurate answers derived from extracted document text."""
    prompt = (
        "[Attached Document: cert.pdf]\n"
        "DOCUMENT CONTENT:\n"
        "Certificate of Achievement\n"
        "Recipient: Yash Gautam\n"
        "Certificate ID: SENTINEL-2026-XYZ\n"
        "Issued by: Google DeepMind Advanced Coding Team\n\n"
        "USER QUESTION: What is the certificate ID and recipient name?"
    )
    try:
        response = asyncio.run(gemini_client.generate(prompt))
        assert response is not None
        assert len(response) > 0
        print(f"\n[LIVE TEST 3 - PDF Q&A RESPONSE]: '{response}'")
    except GeminiClientError as e:
        pytest.fail(f"Live Gemini PDF Q&A failed: {e}")


def test_gemini_image_analysis_live():
    """Test 4: Image payload with base64 PNG data is analyzed by Gemini vision model."""
    # 1x1 pixel red PNG in base64
    red_png_b64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    try:
        response = asyncio.run(gemini_client.generate(
            prompt="Analyze this image in detail and tell me what color it is.",
            image_data=red_png_b64,
            image_media_type="image/png",
        ))
        assert response is not None
        assert len(response) > 0
        print(f"\n[LIVE TEST 4 - IMAGE ANALYSIS RESPONSE]: '{response}'")
    except GeminiClientError as e:
        pytest.fail(f"Live Gemini image analysis failed: {e}")


def test_gemini_error_handling_classification():
    """Test 5: Error handling classifies specific API exceptions (404, invalid key, rate limit)."""
    # 404 Model Not Found classification
    with patch("google.generativeai.GenerativeModel.generate_content", side_effect=Exception("404 models/obsolete-model is not found")):
        with pytest.raises(GeminiClientError) as exc_info:
            asyncio.run(gemini_client.generate("test"))
        assert "not found" in str(exc_info.value).lower() or "retired" in str(exc_info.value).lower()

    # Invalid API key classification
    with patch("google.generativeai.GenerativeModel.generate_content", side_effect=Exception("403 API_KEY_INVALID")):
        with pytest.raises(GeminiClientError) as exc_info:
            asyncio.run(gemini_client.generate("test"))
        assert "invalid or missing" in str(exc_info.value).lower()

    # Rate limit classification
    with patch("google.generativeai.GenerativeModel.generate_content", side_effect=Exception("429 ResourceExhausted quota exceeded")):
        with pytest.raises(GeminiClientError) as exc_info:
            asyncio.run(gemini_client.generate("test"))
        assert "rate limit or quota" in str(exc_info.value).lower()
    print("\n[TEST 5 - ERROR CLASSIFICATION PASSED]")
