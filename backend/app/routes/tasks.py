import base64
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException

from app.core.config import settings
from app.core.decision_engine import decision_engine, RoutingSignals
from app.core.network_monitor import network_monitor
from app.core.intent_engine import intent_engine
from app.llm.cloud_client import cloud_client, CloudClientError
from app.models.schemas import (
    Task,
    TaskCreate,
    TaskList,
    TaskStatus,
    RouteTarget,
    ConnectionState,
    Priority,
    SyncResult,
)
from app.queue.task_queue import task_queue
from app.queue.sync_manager import sync_manager

logger = logging.getLogger("sentinel.tasks")
router = APIRouter()

FAKE_BATTERY_PCT = 100


def _log_prompt_diagnostics(prompt_str: str):
    """Logs structured prompt and attachment context diagnostics before LLM requests."""
    logger.info(f"[PROMPT] prompt_length={len(prompt_str)}")
    att_len = 0
    att_preview = "NONE"

    if "DOCUMENT CONTENT:" in prompt_str:
        parts = prompt_str.split("DOCUMENT CONTENT:", 1)[1]
        if "USER QUESTION:" in parts:
            content = parts.split("USER QUESTION:", 1)[0].strip()
        elif "USER REQUEST:" in parts:
            content = parts.split("USER REQUEST:", 1)[0].strip()
        else:
            content = parts.strip()
        att_len = len(content)
        att_preview = content[:300]
    elif "[Attached Document:" in prompt_str:
        att_len = len(prompt_str)
        att_preview = prompt_str[:300]
    elif "IMAGE OCR TEXT:" in prompt_str:
        parts = prompt_str.split("IMAGE OCR TEXT:", 1)[1]
        content = parts.split("USER REQUEST:", 1)[0].strip() if "USER REQUEST:" in parts else parts.strip()
        att_len = len(content)
        att_preview = content[:300]

    logger.info(f"[PROMPT] attachment_content_length={att_len}")
    logger.info(f"[PROMPT] first_300_chars_of_attachment_context='{att_preview}'")


@router.post("/tasks", response_model=Task)
async def create_task(task_in: TaskCreate):
    """
    Submits a new task with full desktop assistant & multimodal intelligence.
    1. Checks for deterministic safe system action intents (Spotify, Volume, Brightness, WhatsApp, Apps, Screenshot).
    2. Executes system actions 100% locally and offline via RouteTarget.SYSTEM.
    3. Routes AI requests (Text, Image, PDF) directly to Google Gemini Cloud AI via RouteTarget.CLOUD.
    """
    task = Task(
        prompt=task_in.prompt,
        priority=task_in.priority,
        image_data=task_in.image_data,
        image_media_type=task_in.image_media_type,
    )
    task_queue.enqueue(task)

    # -------------------------------------------------------------
    # 0. Deterministic System Action Intent Gate (100% Local / Offline)
    # -------------------------------------------------------------
    # IMPORTANT: System actions run locally without calling any cloud or local LLM.
    # If a document/image attachment is present, bypass system actions so Gemini Cloud AI handles document analysis.
    has_attachment = bool(
        task_in.image_data or
        "DOCUMENT CONTENT:" in task_in.prompt or
        "[Attached Document:" in task_in.prompt or
        "IMAGE OCR TEXT:" in task_in.prompt
    )

    if not has_attachment:
        is_action, action_msg, action_meta = intent_engine.parse_and_execute(task_in.prompt)
        if is_action:
            success = action_meta.get("success", False) if action_meta else False
            intent_name = str(action_meta.get("intent", "unknown")) if action_meta else "unknown"
            intent_params = {k: v for k, v in (action_meta or {}).items()
                             if k not in ("intent", "success")}
            logger.info(f"[ROUTING] system_action=true llm_called=false intent={intent_name}")
            logger.info(f"[INTENT] detected_intent={intent_name} confidence=1.00 parameters={intent_params}")
            logger.info(f"[SYSTEM ACTION] tool={intent_name.lower()} result={'SUCCESS' if success else 'FAILURE'}")
            task_queue.update_status(
                task.id,
                TaskStatus.COMPLETED if success else TaskStatus.FAILED,
                result=action_msg if success else None,
                error=None if success else action_msg,
                route=RouteTarget.SYSTEM,
            )
            return task_queue.get_task(task.id)


    # -------------------------------------------------------------
    # 1. Check network state and demo override
    # -------------------------------------------------------------
    connection_state, latency_ms = await network_monitor.check_connection()
    forced_state = network_monitor.get_override()
    is_forced_offline = (forced_state == ConnectionState.OFFLINE)

    cloud_reachable = (connection_state != ConnectionState.OFFLINE) and not is_forced_offline

    # Structured [ROUTING DEBUG] log
    latency_str = f"{latency_ms:.0f}ms" if (latency_ms is not None and cloud_reachable) else "null"
    task_type_tag = "image" if bool(task_in.image_data and task_in.image_media_type) else "text"
    force_mode_tag = forced_state.value.upper() if forced_state else "none"
    logger.info(
        f"[ROUTING DEBUG]\n"
        f"  connection_state={connection_state.value}\n"
        f"  latency_ms={latency_str}\n"
        f"  cloud_reachable={cloud_reachable}\n"
        f"  task_priority={task.priority.value}\n"
        f"  task_type={task_type_tag}\n"
        f"  force_mode={force_mode_tag}\n"
        f"  route_chosen=CLOUD (Gemini AI)"
    )

    # -------------------------------------------------------------
    # 2. Offline Handling for AI Requests
    # -------------------------------------------------------------
    if not cloud_reachable:
        error_msg = "Gemini AI requires an active internet connection. Offline task queued to sync when connection is restored."
        logger.warning(f"[ROUTING] {task.id}: Offline mode active for AI request. Queueing task.")
        task_queue.update_status(
            task.id,
            TaskStatus.QUEUED_OFFLINE,
            error=error_msg,
            route=RouteTarget.CLOUD,
            route_note="offline_queued",
        )
        return task_queue.get_task(task.id)

    # -------------------------------------------------------------
    # 3. Gemini Cloud AI Generation (Text, Image, PDF)
    # -------------------------------------------------------------
    task_queue.update_status(task.id, TaskStatus.PROCESSING)
    _log_prompt_diagnostics(task.prompt)

    try:
        result_text = await cloud_client.generate(
            prompt=task.prompt,
            image_data=task_in.image_data,
            image_media_type=task_in.image_media_type,
        )
        logger.info("[GEMINI] Request completed successfully")
        task_queue.update_status(
            task.id,
            TaskStatus.COMPLETED,
            result=result_text,
            route=RouteTarget.CLOUD,
        )
        return task_queue.get_task(task.id)
    except CloudClientError as e:
        err_msg = str(e)
        logger.error(f"[GEMINI] Request failed: {err_msg}")
        task_queue.update_status(
            task.id,
            TaskStatus.FAILED,
            error=err_msg,
            route=RouteTarget.CLOUD,
        )
        return task_queue.get_task(task.id)


@router.get("/tasks", response_model=TaskList)
def list_tasks(status: Optional[TaskStatus] = None):
    """Lists tasks, optionally filtered by status (?status=completed etc.)"""
    tasks = task_queue.list_tasks(status=status)
    return TaskList(tasks=tasks, count=len(tasks))


@router.delete("/tasks/logs")
@router.delete("/tasks")
def clear_tasks_logs():
    """Clears all execution log entries from the database."""
    deleted_count = task_queue.clear_tasks()
    logger.info(f"[LOGS] Cleared {deleted_count} tasks from execution log.")
    return {"cleared": True, "count": deleted_count}


@router.get("/tasks/{task_id}", response_model=Task)
def get_task(task_id: str):
    task = task_queue.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.post("/sync", response_model=SyncResult)
async def force_sync():
    """
    Manually triggers a sync attempt — drains the offline queue when back online.
    """
    return await sync_manager.sync()