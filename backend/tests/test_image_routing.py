from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import ConnectionState, RouteTarget, TaskStatus

client = TestClient(app)

# 1x1 transparent PNG base64 string
DUMMY_IMAGE_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)


def test_image_task_gemini_routing_success():
    """Image task on CLOUD route calls cloud_client (Gemini) with multimodal payload."""
    with patch(
        "app.routes.tasks.network_monitor.check_connection",
        AsyncMock(return_value=(ConnectionState.ONLINE, 50.0)),
    ), patch(
        "app.routes.tasks.cloud_client.generate",
        AsyncMock(return_value="Detailed image description from Gemini: transparent pixel."),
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
        assert data["result"] == "Detailed image description from Gemini: transparent pixel."
        mock_cloud.assert_called_once_with(
            prompt="Describe this image",
            image_data=DUMMY_IMAGE_BASE64,
            image_media_type="image/png",
        )


def test_image_task_offline_queueing():
    """Image task submitted while OFFLINE is queued to sync with Gemini when connection is restored."""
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
        assert data["status"] == TaskStatus.QUEUED_OFFLINE
        assert data["route"] == RouteTarget.CLOUD
        assert "Gemini AI requires an active internet connection" in data["error"]
