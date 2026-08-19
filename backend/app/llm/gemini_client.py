import base64
import logging
import os
from typing import Optional, List

import google.generativeai as genai

from app.core.config import settings

logger = logging.getLogger("sentinel.gemini_client")


class GeminiClientError(Exception):
    """Raised when the Gemini API client fails to process a request."""
    pass


class GeminiClient:
    """
    Wraps calls to Google Gemini API (the 'cloud' LLM).
    Requires GEMINI_API_KEY to be set in environment or backend/.env.
    Supports text generation, multimodal image analysis, and PDF document understanding.
    """

    def __init__(self):
        self._configured_key = None

    def _get_api_key(self) -> str:
        api_key = getattr(settings, "GEMINI_API_KEY", "") or os.environ.get("GEMINI_API_KEY", "")
        if not api_key or api_key == "YOUR_GEMINI_API_KEY_HERE":
            env_paths = [".env", "backend/.env", "../.env"]
            for path in env_paths:
                if os.path.exists(path):
                    try:
                        with open(path, "r", encoding="utf-8") as f:
                            for line in f:
                                line = line.strip()
                                if line.startswith("GEMINI_API_KEY="):
                                    extracted = line.split("=", 1)[1].strip().strip('"').strip("'")
                                    if extracted and extracted != "YOUR_GEMINI_API_KEY_HERE":
                                        api_key = extracted
                                        settings.GEMINI_API_KEY = api_key
                                        break
                    except Exception:
                        pass
                if api_key and api_key != "YOUR_GEMINI_API_KEY_HERE":
                    break

        if not api_key or api_key == "YOUR_GEMINI_API_KEY_HERE":
            raise GeminiClientError(
                "GEMINI_API_KEY is not configured. Please add a valid key to backend/.env."
            )

        return api_key

    def _ensure_configured(self):
        api_key = self._get_api_key()
        if self._configured_key != api_key:
            genai.configure(api_key=api_key)
            self._configured_key = api_key

    def check_available_models() -> List[str]:
        """
        Diagnostic path: lists available Gemini models supporting generateContent.
        Never logs API key values.
        """
        available = []
        try:
            self._ensure_configured()
            for m in genai.list_models():
                if "generateContent" in getattr(m, "supported_generation_methods", []):
                    available.append(m.name)
            logger.info(f"[GEMINI] Diagnostic available models count: {len(available)}")
        except Exception as e:
            logger.warning(f"[GEMINI] Model availability check warning: {e}")
        return available

    async def generate(
        self,
        prompt: str,
        image_data: Optional[str] = None,
        image_media_type: Optional[str] = None,
        pdf_bytes: Optional[bytes] = None,
        pdf_filename: Optional[str] = None,
    ) -> str:
        """
        Generates a response from Gemini using text, image, or PDF data.
        Enforces centralized GEMINI_MODEL configuration and secret-masked diagnostic logging.
        Raises GeminiClientError on failure.
        """
        try:
            api_key = self._get_api_key()
            self._ensure_configured()
            model_name = getattr(settings, "GEMINI_MODEL", "gemini-3.6-flash")

            req_type = "PDF" if pdf_bytes else ("IMAGE" if (image_data and image_media_type) else "TEXT")
            doc_attached = bool(pdf_bytes or "DOCUMENT CONTENT:" in prompt or "[Attached Document:" in prompt)
            img_attached = bool(image_data and image_media_type)

            # Diagnostic logging (secret masked)
            logger.info(f"[GEMINI] Model: {model_name}")
            logger.info(f"[GEMINI] API key configured: {bool(api_key)}")
            logger.info(f"[GEMINI] Request type: {req_type}")
            logger.info(f"[GEMINI] Prompt length: {len(prompt)}")
            logger.info(f"[GEMINI] Document attached: {str(doc_attached).lower()}")
            logger.info(f"[GEMINI] Image attached: {str(img_attached).lower()}")

            content_parts = []

            # 1. PDF Document payload (binary data)
            if pdf_bytes:
                logger.info(f"[DOCUMENT] {pdf_filename or 'document.pdf'}")
                logger.info("[DOCUMENT] MIME type: application/pdf")
                logger.info(f"[DOCUMENT] size: {len(pdf_bytes)} bytes")
                logger.info("[DOCUMENT] upload successful")
                logger.info("[GEMINI] document analysis started")

                content_parts.append({
                    "mime_type": "application/pdf",
                    "data": pdf_bytes,
                })

            # 2. Image payload (binary data)
            elif image_data and image_media_type:
                raw_b64 = image_data
                if "," in raw_b64:
                    raw_b64 = raw_b64.split(",", 1)[1]
                raw_b64 = raw_b64.strip()
                image_bytes = base64.b64decode(raw_b64)

                mt_lower = image_media_type.lower().strip()
                if "jpeg" in mt_lower or "jpg" in mt_lower:
                    norm_mt = "image/jpeg"
                elif "png" in mt_lower:
                    norm_mt = "image/png"
                elif "webp" in mt_lower:
                    norm_mt = "image/webp"
                elif "heic" in mt_lower or "heif" in mt_lower:
                    norm_mt = "image/heic"
                else:
                    norm_mt = image_media_type

                logger.info(f"[IMAGE] MIME type: {norm_mt}")
                logger.info(f"[IMAGE] size: {len(image_bytes)} bytes")
                logger.info("[GEMINI] image analysis started")

                content_parts.append({
                    "mime_type": norm_mt,
                    "data": image_bytes,
                })

            # Log prompt & extracted PDF snippet if embedded in text
            if "DOCUMENT CONTENT:" in prompt:
                snippet = prompt.split("DOCUMENT CONTENT:", 1)[1].strip()[:300]
                logger.info(f"[PDF] Extracted text length: {len(prompt.split('DOCUMENT CONTENT:', 1)[1].strip())}")
                logger.info(f"[PDF] First 300 chars: '{snippet}'")

            logger.info(f"[GEMINI] Final prompt length: {len(prompt)}")
            logger.info(f"[GEMINI] Document content included: {str(doc_attached).lower()}")

            content_parts.append(prompt)

            # Generate content using single centralized GEMINI_MODEL
            model = genai.GenerativeModel(model_name)
            response = model.generate_content(content_parts)

            if pdf_bytes:
                logger.info("[GEMINI] document analysis completed")
            elif image_data:
                logger.info("[GEMINI] image analysis completed")

            if response and response.text:
                logger.info("[GEMINI] Response received: true")
                return response.text.strip()

            logger.info("[GEMINI] Response received: false")
            raise GeminiClientError("Gemini API returned an empty response.")

        except GeminiClientError:
            logger.info("[GEMINI] Response received: false")
            raise
        except Exception as e:
            logger.info("[GEMINI] Response received: false")
            err_str = str(e)
            logger.error(f"[GEMINI] Request failed: {err_str}")

            if "404" in err_str or "not found" in err_str.lower() or "is no longer available" in err_str.lower():
                raise GeminiClientError(f"Gemini model '{model_name}' was not found or is retired. Error: {err_str}")
            elif "API_KEY" in err_str or "API key" in err_str or "403" in err_str or "401" in err_str or "UNAUTHENTICATED" in err_str:
                raise GeminiClientError("Gemini API Key is invalid or missing. Please check your backend/.env configuration.")
            elif "429" in err_str or "Quota" in err_str or "ResourceExhausted" in err_str:
                raise GeminiClientError("Gemini API rate limit or quota exceeded. Please try again in a few moments.")
            elif "connect" in err_str.lower() or "transport" in err_str.lower() or "dns" in err_str.lower():
                raise GeminiClientError("Network error connecting to Gemini API. Please check your internet connection.")
            
            raise GeminiClientError(f"Gemini API error: {err_str}")


# Single shared instance
gemini_client = GeminiClient()
