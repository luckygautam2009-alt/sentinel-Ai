from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.network_monitor import network_monitor
from app.models.schemas import StatusResponse, RouteTarget, ConnectionState
from app.queue.task_queue import task_queue

router = APIRouter()

_last_sync_at = None


def record_sync_time():
    global _last_sync_at
    _last_sync_at = datetime.now(timezone.utc)


@router.get("/status", response_model=StatusResponse)
async def get_status():
    connection_state, latency_ms = await network_monitor.check_connection()

    if connection_state == ConnectionState.OFFLINE:
        preference = RouteTarget.SYSTEM
    else:
        preference = RouteTarget.CLOUD

    return StatusResponse(
        connection_state=connection_state,
        latency_ms=latency_ms,
        current_route_preference=preference,
        queue_depth=task_queue.queue_depth(),
        last_sync_at=_last_sync_at,
    )


class DemoOverrideRequest(BaseModel):
    state: Optional[ConnectionState] = None


@router.post("/demo/network-override")
def set_network_override(body: DemoOverrideRequest):
    """
    Demo-mode only: force the network monitor to report a specific
    connection state, instead of relying on the real network.
    Pass state=null to clear the override and resume real probing.
    """
    network_monitor.set_override(body.state)
    return {
        "override_active": body.state is not None,
        "forced_state": body.state,
    }