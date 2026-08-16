from unittest.mock import AsyncMock, patch
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import ConnectionState, TaskStatus, RouteTarget
from app.core.network_monitor import network_monitor
from app.llm.local_client import LocalClientError
from app.llm.cloud_client import CloudClientError
from app.queue.task_queue import task_queue

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_state():
    """Ensure clean state before each test."""
    network_monitor.set_override(None)
    # Clear out sqlite queue database tasks for reproducible test runs
    with task_queue._get_connection() as conn:
        conn.execute("DELETE FROM tasks")
    yield
    network_monitor.set_override(None)


def test_offline_task_success_with_ollama():
    """When OFFLINE and Ollama is responsive, task completes via EDGE immediately."""
    network_monitor.set_override(ConnectionState.OFFLINE)

    with patch("app.routes.tasks.local_client.generate", new_callable=AsyncMock) as mock_local:
        mock_local.return_value = "Ollama offline response"

        response = client.post(
            "/tasks",
            json={"prompt": "Offline prompt test", "priority": "normal"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == TaskStatus.COMPLETED
        assert data["route"] == RouteTarget.EDGE
        assert data["result"] == "Ollama offline response"
        mock_local.assert_awaited_once_with("Offline prompt test")


def test_offline_task_queued_when_ollama_fails():
    """When OFFLINE and Ollama fails/down, task status becomes QUEUED_OFFLINE."""
    network_monitor.set_override(ConnectionState.OFFLINE)

    with patch("app.routes.tasks.local_client.generate", new_callable=AsyncMock) as mock_local:
        mock_local.side_effect = LocalClientError("Ollama connection refused")

        response = client.post(
            "/tasks",
            json={"prompt": "Offline prompt when down", "priority": "normal"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == TaskStatus.QUEUED_OFFLINE
        assert data["route"] == RouteTarget.EDGE
        assert "Ollama connection refused" in data["error"]


def test_online_cloud_failover_to_edge():
    """When ONLINE but Cloud fails (missing API key/network issue), falls back seamlessly to EDGE."""
    network_monitor.set_override(ConnectionState.ONLINE)

    with patch("app.routes.tasks.cloud_client.generate", new_callable=AsyncMock) as mock_cloud, \
         patch("app.routes.tasks.local_client.generate", new_callable=AsyncMock) as mock_local:

        mock_cloud.side_effect = CloudClientError("ANTHROPIC_API_KEY is not set")
        mock_local.return_value = "Fallback edge answer"

        response = client.post(
            "/tasks",
            json={"prompt": "Online task with cloud error", "priority": "normal"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == TaskStatus.COMPLETED
        assert data["route"] == RouteTarget.EDGE
        assert data["result"] == "Fallback edge answer"


def test_force_sync_drains_queued_offline_tasks():
    """Posting /sync when online drains tasks in QUEUED_OFFLINE state."""
    # 1. Force offline and create a task while Ollama is down to get a QUEUED_OFFLINE task
    network_monitor.set_override(ConnectionState.OFFLINE)
    with patch("app.routes.tasks.local_client.generate", new_callable=AsyncMock) as mock_local:
        mock_local.side_effect = LocalClientError("Ollama offline")
        res1 = client.post("/tasks", json={"prompt": "Queued item 1", "priority": "high"})
        assert res1.json()["status"] == TaskStatus.QUEUED_OFFLINE

    # 2. Force online and call /sync with working LLMs
    network_monitor.set_override(ConnectionState.ONLINE)
    with patch("app.queue.sync_manager.cloud_client.generate", new_callable=AsyncMock) as mock_cloud:
        mock_cloud.return_value = "Synced via cloud"

        sync_res = client.post("/sync")
        assert sync_res.status_code == 200
        sync_data = sync_res.json()

        assert sync_data["synced_count"] == 1
        assert sync_data["failed_count"] == 0
        assert sync_data["remaining_in_queue"] == 0

        # Verify task state in queue is now COMPLETED
        task_detail = client.get(f"/tasks/{res1.json()['id']}").json()
        assert task_detail["status"] == TaskStatus.COMPLETED
        assert task_detail["result"] == "Synced via cloud"
