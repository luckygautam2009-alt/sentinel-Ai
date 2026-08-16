from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_parse_text_file():
    """Posting a .txt file returns extracted text."""
    files = {"file": ("test.txt", b"Hello Sentinel AI document text", "text/plain")}
    response = client.post("/tasks/parse-doc", files=files)
    assert response.status_code == 200
    data = response.json()
    assert data["filename"] == "test.txt"
    assert data["text"] == "Hello Sentinel AI document text"
    assert data["char_count"] == 31


def test_parse_unsupported_format():
    """Posting an unsupported format returns 400."""
    files = {"file": ("test.docx", b"binary content", "application/octet-stream")}
    response = client.post("/tasks/parse-doc", files=files)
    assert response.status_code == 400
    assert "Unsupported file format" in response.json()["detail"]
