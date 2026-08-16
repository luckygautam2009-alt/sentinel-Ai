import anthropic

from app.core.config import settings


from typing import Optional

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
        if self._client is None:
            if not settings.ANTHROPIC_API_KEY:
                raise CloudClientError(
                    "ANTHROPIC_API_KEY is not set. Add it to your .env file."
                )
            self._client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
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
                content = [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": image_media_type,
                            "data": image_data,
                        },
                    },
                    {"type": "text", "text": prompt},
                ]
            else:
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
            raise CloudClientError(f"Anthropic API returned an error: {e.status_code}")
        except anthropic.APITimeoutError:
            raise CloudClientError("Anthropic API took too long to respond (timeout).")


# Single shared instance — import THIS everywhere
cloud_client = CloudClient()