import pypdf
import io
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import ConnectionState, RouteTarget, TaskStatus

client = TestClient(app)

# 1x1 transparent PNG base64 string
DUMMY_PNG_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)

# 1x1 JPEG base64 string
DUMMY_JPG_BASE64 = (
    "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP////////////////////////////////////////////////"
    "//////////////////////////////////////wgALCAABAAEBAREA/8QAFBABAAAAAAAAAAAAAAAAAAAA"
    "AP/aAAgBAQABPxA="
)


def create_minimal_pdf_bytes(text_content: str) -> bytes:
    stream_data = f"BT /F1 12 Tf 100 700 Td ({text_content}) Tj ET".encode("utf-8")
    objects = [
        b"%PDF-1.4\n",
        b"1 0 obj\n<</Type /Catalog /Pages 2 0 R>>\nendobj\n",
        b"2 0 obj\n<</Type /Pages /Kids [3 0 R] /Count 1>>\nendobj\n",
        b"3 0 obj\n<</Type /Page /Parent 2 0 R /Resources <</Font <</F1 4 0 R>>>> /MediaBox [0 0 612 792] /Contents 5 0 R>>\nendobj\n",
        b"4 0 obj\n<</Type /Font /Subtype /Type1 /BaseFont /Helvetica>>\nendobj\n",
        f"5 0 obj\n<</Length {len(stream_data)}>>\nstream\n".encode("utf-8") + stream_data + b"\nendstream\nendobj\n",
    ]
    return b"".join(objects) + b"\nxref\n0 6\ntrailer\n<</Size 6 /Root 1 0 R>>\nstartxref\n0\n%%EOF"


def test_upload_txt_file():
    """1. Test .txt document parsing via POST /parse-document."""
    files = {"file": ("document.txt", b"This is a text document about cats.", "text/plain")}
    res = client.post("/parse-document", files=files)
    assert res.status_code == 200
    data = res.json()
    assert data["filename"] == "document.txt"
    assert "cats" in data["text"]


def test_upload_md_file():
    """2. Test .md document parsing via POST /parse-document."""
    files = {"file": ("notes.md", b"# Header\nMarkdown content here.", "text/markdown")}
    res = client.post("/parse-document", files=files)
    assert res.status_code == 200
    data = res.json()
    assert data["filename"] == "notes.md"
    assert "Markdown content here" in data["text"]


def test_upload_pdf_file():
    """3. Test .pdf document upload endpoint via POST /parse-document."""
    pdf_bytes = create_minimal_pdf_bytes("PDF content sample text")
    files = {"file": ("sample.pdf", pdf_bytes, "application/pdf")}
    res = client.post("/parse-document", files=files)
    assert res.status_code == 200
    data = res.json()
    assert data["filename"] == "sample.pdf"
    assert "PDF content sample text" in data["text"]


def test_upload_png_image_cloud():
    """4. Test .png image upload via POST /tasks on CLOUD route with media_type normalization."""
    with patch(
        "app.routes.tasks.network_monitor.check_connection",
        AsyncMock(return_value=(ConnectionState.ONLINE, 50.0)),
    ), patch(
        "app.routes.tasks.decision_engine.decide",
        return_value=RouteTarget.CLOUD,
    ), patch(
        "app.routes.tasks.cloud_client.generate",
        AsyncMock(return_value="PNG image analyzed successfully."),
    ) as mock_cloud:
        res = client.post(
            "/tasks",
            json={
                "prompt": "Analyze PNG screenshot",
                "image_data": DUMMY_PNG_BASE64,
                "image_media_type": "image/png",
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == TaskStatus.COMPLETED
        assert data["result"] == "PNG image analyzed successfully."
        mock_cloud.assert_called_once_with(
            prompt="Analyze PNG screenshot",
            image_data=DUMMY_PNG_BASE64,
            image_media_type="image/png",
        )


def test_upload_jpg_image_cloud():
    """5. Test .jpg image upload via POST /tasks on CLOUD route with media_type normalization."""
    with patch(
        "app.routes.tasks.network_monitor.check_connection",
        AsyncMock(return_value=(ConnectionState.ONLINE, 50.0)),
    ), patch(
        "app.routes.tasks.decision_engine.decide",
        return_value=RouteTarget.CLOUD,
    ), patch(
        "app.routes.tasks.cloud_client.generate",
        AsyncMock(return_value="JPG image analyzed successfully."),
    ) as mock_cloud:
        res = client.post(
            "/tasks",
            json={
                "prompt": "Analyze JPG photo",
                "image_data": DUMMY_JPG_BASE64,
                "image_media_type": "image/jpeg",
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == TaskStatus.COMPLETED
        assert data["result"] == "JPG image analyzed successfully."
        mock_cloud.assert_called_once_with(
            prompt="Analyze JPG photo",
            image_data=DUMMY_JPG_BASE64,
            image_media_type="image/jpeg",
        )


def test_no_mock_responses_regression_guard():
    """6. Regression guard: ensure no mock/templated strings exist in returned task results."""
    with patch(
        "app.routes.tasks.network_monitor.check_connection",
        AsyncMock(return_value=(ConnectionState.ONLINE, 50.0)),
    ), patch(
        "app.routes.tasks.decision_engine.decide",
        return_value=RouteTarget.CLOUD,
    ), patch(
        "app.routes.tasks.cloud_client.generate",
        AsyncMock(return_value="Real LLM output summary."),
    ):
        res = client.post("/tasks", json={"prompt": "Summarize this text"})
        assert res.status_code == 200
        data = res.json()
        result_text = data.get("result") or ""
        assert "Processed request" not in result_text
        assert "execution completed successfully" not in result_text
        assert "Sentinel AI Cloud LLM" not in result_text
