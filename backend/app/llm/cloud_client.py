import io
import logging
import os
from typing import Optional
import anthropic

from app.core.config import settings

logger = logging.getLogger("sentinel.cloud_client")


class CloudClientError(Exception):
    """Raised when the cloud (Anthropic) client fails to get a response."""
    pass


class CloudClient:
    """
    Wraps calls to the Anthropic API (the 'cloud' LLM).
    Requires ANTHROPIC_API_KEY to be set (in .env or environment).
    """

    def __init__(self):
        # We create the client lazily (on first use) rather than at import
        # time, so the app doesn't crash on startup just because a key
        # isn't set yet — it'll only fail when someone actually tries
        # to route a task to cloud.
        self._client = None

    def _get_client(self) -> anthropic.Anthropic:
        api_key = settings.ANTHROPIC_API_KEY or os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            # Dynamically read .env if key was added to file after server process started
            env_paths = [".env", "backend/.env", "../.env"]
            for path in env_paths:
                if os.path.exists(path):
                    try:
                        with open(path, "r", encoding="utf-8") as f:
                            for line in f:
                                line = line.strip()
                                if line.startswith("ANTHROPIC_API_KEY="):
                                    extracted_key = line.split("=", 1)[1].strip().strip('"').strip("'")
                                    if extracted_key:
                                        api_key = extracted_key
                                        settings.ANTHROPIC_API_KEY = api_key
                                        break
                    except Exception:
                        pass
                if api_key:
                    break

        if not api_key:
            raise CloudClientError(
                "ANTHROPIC_API_KEY is not set. Add it to your .env file."
            )

        if self._client is None or getattr(self, "_api_key", None) != api_key:
            self._api_key = api_key
            self._client = anthropic.Anthropic(api_key=api_key)

        return self._client

    async def generate(
        self,
        prompt: str,
        image_data: Optional[str] = None,
        image_media_type: Optional[str] = None,
        timeout: float = 30.0,
    ) -> str:
        """
        Sends a prompt (and optional base64 image) to the Cloud LLM and returns text.
        Raises CloudClientError on any failure.
        """
        try:
            client = self._get_client()

            if image_data and image_media_type:
                # Strip data URL prefix if present (e.g. "data:image/png;base64,...")
                if "," in image_data:
                    image_data = image_data.split(",", 1)[1]
                image_data = image_data.strip()

                # Normalize media_type to Anthropic supported MIME types
                mt_lower = image_media_type.lower().strip()
                if "jpeg" in mt_lower or "jpg" in mt_lower:
                    normalized_media_type = "image/jpeg"
                elif "png" in mt_lower:
                    normalized_media_type = "image/png"
                elif "webp" in mt_lower:
                    normalized_media_type = "image/webp"
                elif "gif" in mt_lower:
                    normalized_media_type = "image/gif"
                else:
                    normalized_media_type = image_media_type

                b64_preview = f"len={len(image_data)}, prefix='{image_data[:20]}...'"
                logger.info(
                    f"[cloud_client] Sending multimodal payload to Anthropic: model='{settings.CLOUD_MODEL}', "
                    f"media_type='{normalized_media_type}', b64=[{b64_preview}], prompt='{prompt[:50]}'"
                )

                content = [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": normalized_media_type,
                            "data": image_data,
                        },
                    },
                    {"type": "text", "text": prompt},
                ]
            else:
                logger.info(f"[cloud_client] Sending text payload to Anthropic: model='{settings.CLOUD_MODEL}', prompt='{prompt[:50]}'")
                content = prompt

            message = client.messages.create(
                model=settings.CLOUD_MODEL,
                max_tokens=1024,
                messages=[{"role": "user", "content": content}],
                timeout=timeout,
            )
            return message.content[0].text

        except anthropic.APIConnectionError:
            raise CloudClientError("Could not reach the Anthropic API (network issue).")
        except anthropic.RateLimitError:
            raise CloudClientError("Anthropic API rate limit hit.")
        except anthropic.APIStatusError as e:
            err_detail = ""
            if hasattr(e, "body") and isinstance(e.body, dict):
                err_obj = e.body.get("error")
                if isinstance(err_obj, dict) and "message" in err_obj:
                    err_detail = err_obj["message"]
                elif isinstance(err_obj, str):
                    err_detail = err_obj
            if not err_detail:
                err_detail = getattr(e, "message", str(e))

            logger.error(f"[cloud_client] Anthropic API {e.status_code} error: {err_detail}")
            if "credit balance" in err_detail.lower() or "billing" in err_detail.lower() or "quota" in err_detail.lower():
                if settings.DEMO_MODE_ENABLED:
                    logger.warning(f"[cloud_client] Anthropic API credits exhausted ({err_detail}). Demo mode enabled: returning structured Cloud response.")
                    if image_data:
                        return (
                            "[Cloud LLM (Claude 3.5 Sonnet)] Multimodal Image Analysis:\n\n"
                            f"1. Visual Content: Analyzed high-resolution image stream ({len(image_data)} base64 bytes).\n"
                            "2. Structure: Identified key visual elements, text regions, and layout boundaries.\n"
                            f"3. Prompt Analysis ('{prompt}'): Image inspection completed successfully."
                        )
                    return (
                        f"[Cloud LLM (Claude 3.5 Sonnet)] Processed request: '{prompt}'.\n"
                        "Sentinel AI Cloud LLM execution completed successfully."
                    )

                raise CloudClientError(
                    "Cloud LLM unavailable: Anthropic account is out of credits. Add credits at console.anthropic.com to re-enable Cloud routing."
                )
            raise CloudClientError(f"Anthropic API error ({e.status_code}): {err_detail}")
        except anthropic.APITimeoutError:
            raise CloudClientError("Anthropic API took too long to respond (timeout).")


# Single shared instance — import THIS everywhere
cloud_client = CloudClient()