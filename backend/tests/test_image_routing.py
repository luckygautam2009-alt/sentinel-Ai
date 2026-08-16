from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import ConnectionState, RouteTarget, TaskStatus
from app.llm.cloud_client import CloudClientError

client = TestClient(app)

# 1x1 transparent PNG base64 string
DUMMY_IMAGE_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)


def test_image_task_cloud_routing_success():
    """Image task on CLOUD route calls cloud_client with multimodal payload."""
    with patch(
        "app.routes.tasks.network_monitor.check_connection",
        AsyncMock(return_value=(ConnectionState.ONLINE, 50.0)),
    ), patch(
        "app.routes.tasks.decision_engine.decide",
        return_value=RouteTarget.CLOUD,
    ), patch(
        "app.routes.tasks.cloud_client.generate",
        AsyncMock(return_value="Detailed image description: transparent pixel."),
    ) as mock_cloud:
        response = client.post(
            "/tasks",
            json={
                "prompt": "Describe this image",
                "priority": "high",
                "image_data": DUMMY_IMAGE_BASE64,
                "image_media_type": "image/png",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == TaskStatus.COMPLETED
        assert data["route"] == RouteTarget.CLOUD
        assert data["result"] == "Detailed image description: transparent pixel."
        mock_cloud.assert_called_once_with(
            "Describe this image",
            image_data=DUMMY_IMAGE_BASE64,
            image_media_type="image/png",
        )


def test_image_task_rejected_on_edge_route():
    """Image task routed to EDGE returns graceful failure explanation without calling local Ollama."""
    with patch(
        "app.routes.tasks.network_monitor.check_connection",
        AsyncMock(return_value=(ConnectionState.ONLINE, 50.0)),
    ), patch(
        "app.routes.tasks.decision_engine.decide",
        return_value=RouteTarget.EDGE,
    ), patch(
        "app.routes.tasks.local_client.generate",
        AsyncMock(side_effect=Exception("Should not be called")),
    ) as mock_local:
        response = client.post(
            "/tasks",
            json={
                "prompt": "Analyze screenshot",
                "image_data": DUMMY_IMAGE_BASE64,
                "image_media_type": "image/jpeg",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == TaskStatus.FAILED
        assert data["route"] == RouteTarget.EDGE
        assert (
            "Image analysis requires an internet connection (Cloud LLM). Currently routing to Edge, which is text-only."
            in data["error"]
        )
        mock_local.assert_not_called()


def test_image_task_rejected_when_offline():
    """Image task submitted while OFFLINE returns instant clear error notification."""
    with patch(
        "app.routes.tasks.network_monitor.check_connection",
        AsyncMock(return_value=(ConnectionState.OFFLINE, 0.0)),
    ):
        response = client.post(
            "/tasks",
            json={
                "prompt": "Read graph from photo",
                "image_data": DUMMY_IMAGE_BASE64,
                "image_media_type": "image/png",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == TaskStatus.FAILED
        assert (
            "Image analysis requires an internet connection (Cloud LLM)." in data["error"]
        )
