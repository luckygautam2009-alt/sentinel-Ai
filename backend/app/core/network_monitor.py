import time
from typing import Optional

import httpx

from app.core.config import settings
from app.models.schemas import ConnectionState


class NetworkMonitor:
    """
    Probes the cloud health endpoint and classifies the connection
    into ONLINE / DEGRADED / OFFLINE based on latency thresholds
    from config.py.

    Supports a DEMO-MODE OVERRIDE: instead of relying on physically
    pulling wifi during a live demo (unreliable, hard to reset), we
    can force a specific connection state via an API call.
    """

    def __init__(self):
        self.last_connection_state: ConnectionState = ConnectionState.OFFLINE
        self.last_latency_ms: float = 0.0

        # When set, check_connection() returns this instead of probing
        # the real network. None means "no override, probe for real."
        self._forced_state: Optional[ConnectionState] = None

    def set_override(self, state: Optional[ConnectionState]) -> None:
        """
        Sets (or clears, with None) a forced connection state.
        Only takes effect if settings.DEMO_MODE_ENABLED is True —
        this is a safety guard so demo mode can't accidentally be
        left on in a "real" deployment.
        """
        self._forced_state = state

    def get_override(self) -> Optional[ConnectionState]:
        return self._forced_state

    async def check_connection(self) -> tuple[ConnectionState, float]:
        """
        Returns (ConnectionState, latency_ms). If demo mode is enabled
        AND an override is set, returns the override immediately
        without touching the network. Otherwise does a real probe.
        """
        if settings.DEMO_MODE_ENABLED and self._forced_state is not None:
            state = self._forced_state
            fake_latency = {
                ConnectionState.ONLINE: 120.0,
                ConnectionState.DEGRADED: 600.0,
                ConnectionState.OFFLINE: 0.0,
            }[state]

            self.last_connection_state = state
            self.last_latency_ms = fake_latency
            return state, fake_latency

        start = time.monotonic()

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                await client.get(settings.CLOUD_HEALTH_URL)

            latency_ms = (time.monotonic() - start) * 1000
            state = self._classify_latency(latency_ms)

        except (httpx.ConnectError, httpx.TimeoutException, httpx.ReadTimeout):
            latency_ms = (time.monotonic() - start) * 1000
            state = ConnectionState.OFFLINE

        self.last_connection_state = state
        self.last_latency_ms = latency_ms
        return state, latency_ms

    def _classify_latency(self, latency_ms: float) -> ConnectionState:
        if latency_ms < settings.LATENCY_DEGRADED_THRESHOLD_MS:
            return ConnectionState.ONLINE
        elif latency_ms < settings.LATENCY_UNUSABLE_THRESHOLD_MS:
            return ConnectionState.DEGRADED
        else:
            return ConnectionState.OFFLINE


# Single shared instance — import THIS everywhere
network_monitor = NetworkMonitor()