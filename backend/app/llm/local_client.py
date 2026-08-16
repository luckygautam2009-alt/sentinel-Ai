import asyncio
import httpx

from app.core.config import settings


class LocalClientError(Exception):
    """Raised when the local Ollama client fails to get a response."""
    pass


class LocalClient:
    """
    Wraps calls to the local Ollama server (the 'edge' LLM).
    Ollama must be running in the background (the Ollama.app or
    `ollama serve`) for this to work.
    """

    def __init__(self):
        # Lock ensures concurrent requests queue up sequentially rather than
        # spawning multiple simultaneous generation processes into Ollama RAM.
        self._lock = asyncio.Lock()

    async def generate(self, prompt: str, timeout: float = 30.0) -> str:
        """
        Sends a prompt to the local Ollama model and returns the
        text response. Raises LocalClientError on any failure so
        the caller (routing layer) can decide what to do next
        (e.g. queue offline, mark failed).
        """
        url = f"{settings.OLLAMA_HOST}/api/generate"
        payload = {
            "model": settings.OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,  # we want one full response, not a token stream
            "keep_alive": "2m",  # auto-unload model from RAM after 2m inactivity
        }

        async with self._lock:
            try:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    response = await client.post(url, json=payload)
                    response.raise_for_status()
                    data = response.json()
                    return data["response"]

            except httpx.ConnectError:
                raise LocalClientError(
                    "Could not connect to Ollama. Is it running? "
                    "(Check the Ollama app or run `ollama serve`.)"
                )
            except httpx.TimeoutException:
                raise LocalClientError("Ollama took too long to respond (timeout).")
            except (KeyError, ValueError) as e:
                raise LocalClientError(f"Unexpected response shape from Ollama: {e}")


# Single shared instance — import THIS everywhere
local_client = LocalClient()