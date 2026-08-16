import logging
from app.core.config import settings
from app.core.network_monitor import network_monitor
from app.llm.cloud_client import cloud_client, CloudClientError
from app.llm.local_client import local_client, LocalClientError
from app.models.schemas import TaskStatus, RouteTarget, ConnectionState, SyncResult
from app.queue.task_queue import task_queue

logger = logging.getLogger("sentinel.sync")


class SyncManager:
    """
    Drains the offline queue when connection is restored.
    Design choice (documented, not overbuilt): last-write-wins —
    we simply process each queued_offline task once, in priority
    order, and update its final status. No complex merge logic.
    """

    async def sync(self) -> SyncResult:
        """
        Attempts to process every QUEUED_OFFLINE task, in priority order.
        Returns a summary of what happened. Safe to call even if there's
        nothing to sync (returns zeros).
        """
        connection_state, _ = await network_monitor.check_connection()

        if connection_state == ConnectionState.OFFLINE:
            # Nothing we can do — still offline. Report current queue depth.
            logger.info("[sync] Cannot sync while connection state is OFFLINE")
            return SyncResult(
                synced_count=0,
                failed_count=0,
                remaining_in_queue=task_queue.queue_depth(),
            )

        synced_count = 0
        failed_count = 0

        offline_tasks = task_queue.list_tasks(status=TaskStatus.QUEUED_OFFLINE)
        logger.info(f"[sync] Found {len(offline_tasks)} QUEUED_OFFLINE tasks to sync")

        # Sort by priority just like dequeue_next() does, so critical
        # tasks drain first once we're back online.
        from app.queue.task_queue import PRIORITY_ORDER

        offline_tasks.sort(
            key=lambda t: (PRIORITY_ORDER[t.priority], t.created_at)
        )

        for task in offline_tasks:
            success = await self._process_one(task.id, task.prompt)
            if success:
                synced_count += 1
            else:
                failed_count += 1

        logger.info(
            f"[sync] Completed sync: {synced_count} succeeded, "
            f"{failed_count} failed, {task_queue.queue_depth()} remaining"
        )

        return SyncResult(
            synced_count=synced_count,
            failed_count=failed_count,
            remaining_in_queue=task_queue.queue_depth(),
        )

    async def _process_one(self, task_id: str, prompt: str) -> bool:
        """
        Tries cloud first (since we're online by the time sync() calls
        this), falls back to edge on failure, and retries up to
        MAX_RETRY_COUNT times before giving up and marking FAILED.
        Returns True on success, False on permanent failure.
        """
        task_queue.update_status(task_id, TaskStatus.PROCESSING)
        last_error = "unknown error"

        for attempt in range(settings.MAX_RETRY_COUNT):
            try:
                result = await cloud_client.generate(prompt)
                task_queue.update_status(
                    task_id, TaskStatus.COMPLETED, result=result, route=RouteTarget.CLOUD
                )
                logger.info(f"[sync] Task {task_id} successfully synced via Cloud")
                return True
            except CloudClientError as e:
                logger.warning(f"[sync] Task {task_id} cloud sync failed ({e}), attempting Edge fallback")
                # Try edge as a fallback before counting this as a failed attempt.
                try:
                    result = await local_client.generate(prompt)
                    task_queue.update_status(
                        task_id, TaskStatus.COMPLETED, result=result, route=RouteTarget.EDGE
                    )
                    logger.info(f"[sync] Task {task_id} successfully synced via Edge")
                    return True
                except LocalClientError as e2:
                    task_queue.increment_retry(task_id)
                    last_error = str(e2)
                    logger.warning(f"[sync] Task {task_id} edge fallback also failed ({e2})")

        # Exhausted all retries — mark permanently failed.
        task_queue.update_status(task_id, TaskStatus.FAILED, error=last_error)
        logger.error(f"[sync] Task {task_id} failed after {settings.MAX_RETRY_COUNT} attempts: {last_error}")
        return False


# Single shared instance — import THIS everywhere
sync_manager = SyncManager()