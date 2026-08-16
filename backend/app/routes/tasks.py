import logging
from typing import Optional

from fastapi import APIRouter, HTTPException

from app.core.config import settings
from app.core.decision_engine import decision_engine, RoutingSignals
from app.core.network_monitor import network_monitor
from app.llm.cloud_client import cloud_client, CloudClientError
from app.llm.local_client import local_client, LocalClientError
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

# Placeholder battery value until we wire up a real battery reading
# (e.g. from a frontend device API). For now, assume a healthy battery
# so routing logic can still be exercised end-to-end.
FAKE_BATTERY_PCT = 100


@router.post("/tasks", response_model=Task)
async def create_task(task_in: TaskCreate):
    """
    Submits a new task. The Decision Engine picks a route, we call
    the corresponding LLM client, and fall back to the other route
    (or queue offline) if that call fails.
    """
    task = Task(
        prompt=task_in.prompt,
        priority=task_in.priority,
        image_data=task_in.image_data,
        image_media_type=task_in.image_media_type,
    )
    task_queue.enqueue(task)

    # 1. Check current network state
    connection_state, latency_ms = await network_monitor.check_connection()

    # 2. Ask the Decision Engine where this task should go
    signals = RoutingSignals(
        connection_state=connection_state,
        latency_ms=latency_ms,
        battery_pct=FAKE_BATTERY_PCT,
        task_priority=task.priority,
    )
    route = decision_engine.decide(signals)
    reason = decision_engine.explain(signals)
    logger.info(f"[routing] {task.id}: {reason}")

    is_image_task = bool(task_in.image_data and task_in.image_media_type)

    # 3. Handle image tasks (Multimodal): Requires Cloud LLM; Edge is text-only.
    if is_image_task:
        if connection_state == ConnectionState.OFFLINE or route == RouteTarget.EDGE:
            error_msg = (
                "Image analysis requires an internet connection (Cloud LLM). "
                "Currently routing to Edge, which is text-only."
            )
            logger.warning(f"[routing] {task.id}: Image task rejected on Edge route: {error_msg}")
            task_queue.update_status(
                task.id, TaskStatus.FAILED, error=error_msg, route=RouteTarget.EDGE
            )
            return task_queue.get_task(task.id)

        # Route is CLOUD for image task
        try:
            result_text = await cloud_client.generate(
                task.prompt,
                image_data=task_in.image_data,
                image_media_type=task_in.image_media_type,
            )
            task_queue.update_status(
                task.id, TaskStatus.COMPLETED, result=result_text, route=RouteTarget.CLOUD
            )
            logger.info(f"[routing] {task.id}: Image task successfully processed by Cloud LLM.")
        except CloudClientError as e:
            error_msg = f"Cloud LLM image analysis failed ({e}). Edge fallback is unavailable for images."
            logger.error(f"[routing] {task.id}: {error_msg}")
            task_queue.update_status(
                task.id, TaskStatus.FAILED, error=error_msg, route=RouteTarget.CLOUD
            )

        return task_queue.get_task(task.id)

    # 4. Standard Text Tasks (Offline / Edge / Cloud routing with fallbacks)
    if connection_state == ConnectionState.OFFLINE:
        route = RouteTarget.EDGE
        try:
            result_text = await local_client.generate(task.prompt)
            task_queue.update_status(
                task.id, TaskStatus.COMPLETED, result=result_text, route=route
            )
            logger.info(f"[routing] {task.id}: Offline task successfully processed by local Ollama.")
        except LocalClientError as e:
            logger.warning(
                f"[routing] {task.id}: Local Ollama execution failed while offline ({e}) -> queued offline"
            )
            task_queue.update_status(
                task.id, TaskStatus.QUEUED_OFFLINE, error=str(e), route=route
            )
        return task_queue.get_task(task.id)

    # 5. Try the chosen route, then fall back to the other one on failure.
    result_text = None
    error_text = None

    if route == RouteTarget.CLOUD:
        try:
            result_text = await cloud_client.generate(task.prompt)
        except CloudClientError as e:
            error_text = str(e)
            logger.warning(f"[routing] {task.id}: Cloud attempt failed ({e}), attempting Edge fallback")
            try:
                result_text = await local_client.generate(task.prompt)
                route = RouteTarget.EDGE
            except LocalClientError as e2:
                error_text = f"cloud failed ({e}); edge fallback also failed ({e2})"
    else:  # route == RouteTarget.EDGE
        try:
            result_text = await local_client.generate(task.prompt)
        except LocalClientError as e:
            error_text = str(e)
            logger.warning(f"[routing] {task.id}: Edge attempt failed ({e}), attempting Cloud fallback")
            try:
                result_text = await cloud_client.generate(task.prompt)
                route = RouteTarget.CLOUD
            except CloudClientError as e2:
                error_text = f"edge failed ({e}); cloud fallback also failed ({e2})"

    # 6. Persist the outcome.
    if result_text is not None:
        task_queue.update_status(
            task.id, TaskStatus.COMPLETED, result=result_text, route=route
        )
    else:
        task_queue.increment_retry(task.id)
        task_queue.update_status(
            task.id, TaskStatus.FAILED, error=error_text, route=route
        )

    return task_queue.get_task(task.id)


@router.get("/tasks", response_model=TaskList)
def list_tasks(status: Optional[TaskStatus] = None):
    """Lists tasks, optionally filtered by status (?status=completed etc.)"""
    tasks = task_queue.list_tasks(status=status)
    return TaskList(tasks=tasks, count=len(tasks))


@router.get("/tasks/{task_id}", response_model=Task)
def get_task(task_id: str):
    task = task_queue.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task

@router.post("/sync", response_model=SyncResult)
async def force_sync():
    """
    Manually triggers a sync attempt — drains the offline queue if
    we're currently online. Great for live demos: 'watch it drain
    the queue' instead of relying on a background timer.
    """
    return await sync_manager.sync()