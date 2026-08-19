from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """
    Centralized settings for Sentinel AI.
    All thresholds and config values live HERE — nowhere else in the codebase
    should have a hardcoded number like "400" or "20" for these concerns.
    """

    # -------------------------------------------------------------------
    # NETWORK / LATENCY THRESHOLDS
    # Used by network_monitor.py to classify connection state.
    # -------------------------------------------------------------------
    # Below this latency (ms) -> connection is considered ONLINE (healthy)
    LATENCY_DEGRADED_THRESHOLD_MS: float = 400.0

    # Above this latency (ms) -> connection is considered OFFLINE (unusable)
    # Between DEGRADED and UNUSABLE -> connection is considered DEGRADED
    LATENCY_UNUSABLE_THRESHOLD_MS: float = 800.0

    # URL the network monitor pings to check cloud reachability.
    CLOUD_HEALTH_URL: str = "https://www.google.com"


    # How often (seconds) the network monitor re-checks connection state.
    NETWORK_CHECK_INTERVAL_SECONDS: float = 2.0

    # -------------------------------------------------------------------
    # BATTERY THRESHOLD
    # Used by decision_engine.py — below this %, prefer edge for
    # non-critical tasks to save power (Cloud calls use more radio/network).
    # -------------------------------------------------------------------
    LOW_BATTERY_PCT: int = 20

    # -------------------------------------------------------------------
    # CLOUD LLM — GOOGLE GEMINI
    # -------------------------------------------------------------------
    GEMINI_API_KEY: str = ""  # loaded from .env — never hardcode a real key here
    GEMINI_MODEL: str = "gemini-3.1-flash-lite"


    # -------------------------------------------------------------------
    # RETRY / QUEUE
    # -------------------------------------------------------------------
    MAX_RETRY_COUNT: int = 3

    # -------------------------------------------------------------------
    # DEMO MODE
    # When True, a manual override endpoint can force the reported
    # connection state instead of relying on the real network —
    # much safer for live demos than physically pulling wifi.
    # -------------------------------------------------------------------
    DEMO_MODE_ENABLED: bool = True

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


# Single shared instance — import THIS everywhere, don't re-instantiate Settings()
settings = Settings()