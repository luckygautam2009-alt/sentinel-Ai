import logging
from typing import Optional

from app.llm.gemini_client import gemini_client, GeminiClientError

logger = logging.getLogger("sentinel.cloud_client")

# Export CloudClientError as an alias of GeminiClientError for backwards compatibility with tests and callers
CloudClientError = GeminiClientError


class CloudClient:
    """
    Wraps calls to Google Gemini API (the 'cloud' LLM provider).
    Replaces former Anthropic provider.
    """

    async def generate(
        self,
        prompt: str,
        image_data: Optional[str] = None,
        image_media_type: Optional[str] = None,
        pdf_bytes: Optional[bytes] = None,
        pdf_filename: Optional[str] = None,
        timeout: float = 30.0,
    ) -> str:
        """
        Delegates prompt generation to Gemini client.
        """
        return await gemini_client.generate(
            prompt=prompt,
            image_data=image_data,
            image_media_type=image_media_type,
            pdf_bytes=pdf_bytes,
            pdf_filename=pdf_filename,
        )


# Single shared instance
cloud_client = CloudClient()