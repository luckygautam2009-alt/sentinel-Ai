from unittest.mock import AsyncMock, patch
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import ConnectionState, TaskStatus, RouteTarget
from app.core.network_monitor import network_monitor
from app.llm.cloud_client import CloudClientError
from app.queue.task_queue import task_queue

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_state():
    """Ensure clean state before each test."""
    network_monitor.set_override(None)
    with task_queue._get_connection() as conn:
        conn.execute("DELETE FROM tasks")
    yield
    network_monitor.set_override(None)


def test_system_action_intent_offline_execution():
    """System commands (volume, brightness, app launch, whatsapp) execute 100% locally and offline."""
    network_monitor.set_override(ConnectionState.OFFLINE)

    with patch("app.core.intent_engine.set_volume", return_value=(True, "System volume set to 40%")):
        response = client.post("/tasks", json={"prompt": "set volume to 40%", "priority": "normal"})
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == TaskStatus.COMPLETED
        assert data["route"] == RouteTarget.SYSTEM
        assert "System volume set to 40%" in data["result"]


def test_real_online_gemini_cloud_success():
    """When real ONLINE, AI queries complete via Gemini Cloud AI with route=CLOUD."""
    network_monitor.set_override(None)

    with patch("app.core.network_monitor.httpx.AsyncClient.get", new_callable=AsyncMock) as mock_ping, \
         patch("app.routes.tasks.cloud_client.generate", new_callable=AsyncMock) as mock_cloud:
        mock_ping.return_value.status_code = 200
        mock_cloud.return_value = "Gemini answer"

        response = client.post("/tasks", json={"prompt": "Explain quantum computing", "priority": "normal"})
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == TaskStatus.COMPLETED
        assert data["route"] == RouteTarget.CLOUD
        assert data["result"] == "Gemini answer"


def test_ai_query_offline_queued():
    """When OFFLINE, AI queries are queued to sync with Gemini when online."""
    network_monitor.set_override(ConnectionState.OFFLINE)

    response = client.post("/tasks", json={"prompt": "Explain relativity", "priority": "normal"})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == TaskStatus.QUEUED_OFFLINE
    assert data["route"] == RouteTarget.CLOUD


def test_clear_logs_endpoint():
    """DELETE /tasks/logs clears all tasks and returns count."""
    network_monitor.set_override(ConnectionState.OFFLINE)
    with patch("app.core.intent_engine.set_volume", return_value=(True, "Muted")):
        client.post("/tasks", json={"prompt": "mute", "priority": "normal"})
        client.post("/tasks", json={"prompt": "unmute", "priority": "normal"})

    assert len(task_queue.list_tasks()) == 2

    del_res = client.delete("/tasks/logs")
    assert del_res.status_code == 200
    del_data = del_res.json()
    assert del_data["cleared"] is True
    assert del_data["count"] == 2

    assert len(task_queue.list_tasks()) == 0


def test_force_sync_drains_queued_offline_tasks():
    """Posting /sync when online drains tasks in QUEUED_OFFLINE state using Gemini."""
    network_monitor.set_override(ConnectionState.OFFLINE)
    res1 = client.post("/tasks", json={"prompt": "Queued item 1", "priority": "high"})
    assert res1.json()["status"] == TaskStatus.QUEUED_OFFLINE

    network_monitor.set_override(ConnectionState.ONLINE)
    with patch("app.queue.sync_manager.cloud_client.generate", new_callable=AsyncMock) as mock_cloud:
        mock_cloud.return_value = "Synced via Gemini"

        sync_res = client.post("/sync")
        assert sync_res.status_code == 200
        sync_data = sync_res.json()

        assert sync_data["synced_count"] == 1
        assert sync_data["failed_count"] == 0
        assert sync_data["remaining_in_queue"] == 0

        task_detail = client.get(f"/tasks/{res1.json()['id']}").json()
        assert task_detail["status"] == TaskStatus.COMPLETED
        assert task_detail["result"] == "Synced via Gemini"
