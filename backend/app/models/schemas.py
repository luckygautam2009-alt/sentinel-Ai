import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# ENUMS — these are "fixed lists of allowed values".
# Pydantic will reject anything outside this list automatically.
# ---------------------------------------------------------------------------

class Priority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


class TaskStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    QUEUED_OFFLINE = "queued_offline"


class RouteTarget(str, Enum):
    CLOUD = "cloud"
    EDGE = "edge"
    # Local system action (Spotify, volume, brightness, screenshot, timer, open-app).
    # No LLM — cloud or local — is ever called for these tasks.
    SYSTEM = "system"
    UNRESOLVED = "unresolved"


class ConnectionState(str, Enum):
    ONLINE = "online"
    DEGRADED = "degraded"
    OFFLINE = "offline"


# ---------------------------------------------------------------------------
# TASK MODELS
# ---------------------------------------------------------------------------

class TaskCreate(BaseModel):
    """
    This is what the CLIENT sends us when submitting a new task.
    Only 'prompt' is required — priority is optional and defaults to 'normal'.
    Optional image_data (base64 string) and image_media_type for multimodal requests.
    """
    prompt: str = Field(..., min_length=1, description="The user's request/prompt")
    priority: Priority = Priority.NORMAL
    image_data: Optional[str] = Field(None, description="Base64 encoded image string")
    image_media_type: Optional[str] = Field(None, description="Image MIME type (e.g. image/png, image/jpeg)")


class Task(BaseModel):
    """
    This is the FULL task object — what we store internally and what
    we send back to the client. Matches the locked API contract exactly.
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    prompt: str
    priority: Priority = Priority.NORMAL
    status: TaskStatus = TaskStatus.PENDING
    route: RouteTarget = RouteTarget.UNRESOLVED
    # route_note captures WHY a route was chosen, e.g. "cloud_fallback" when
    # the Decision Engine wanted CLOUD but Cloud failed and we fell back to Edge.
    # This is what drives the UI badge label ("Edge — Cloud Fallback" vs "Edge").
    route_note: Optional[str] = Field(None, description="e.g. 'cloud_fallback', 'primary_edge', 'force_offline'")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    result: Optional[str] = None
    retry_count: int = 0
    error: Optional[str] = None
    image_data: Optional[str] = None
    image_media_type: Optional[str] = None


class TaskList(BaseModel):
    """Wrapper for returning a list of tasks from GET /tasks"""
    tasks: list[Task]
    count: int


# ---------------------------------------------------------------------------
# STATUS MODEL — drives the UI badge (green/amber/gray)
# ---------------------------------------------------------------------------

class StatusResponse(BaseModel):
    connection_state: ConnectionState
    latency_ms: float
    current_route_preference: RouteTarget
    queue_depth: int
    last_sync_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# SYNC RESULT — returned by POST /sync
# ---------------------------------------------------------------------------

class SyncResult(BaseModel):
    synced_count: int
    failed_count: int
    remaining_in_queue: int