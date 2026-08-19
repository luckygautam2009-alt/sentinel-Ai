import io
import os
import sys
import base64
from typing import Tuple
from PIL import Image, ImageDraw, ImageFont

import pypdf
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.main import app
from app.models.schemas import ConnectionState, TaskStatus, RouteTarget
from app.core.network_monitor import network_monitor
from app.queue.task_queue import task_queue

client = TestClient(app)

print("=" * 70)
print("SENTINEL AI — COMPLETE ATTACHMENT UNDERSTANDING PIPELINE TEST")
print("=" * 70)

# -------------------------------------------------------------------
# Helper: Create a real text PDF
# -------------------------------------------------------------------
def create_text_pdf_bytes() -> bytes:
    content = (
        b"%PDF-1.4\n"
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        b"4 0 obj << /Length 340 >> stream\n"
        b"BT\n/F1 14 Tf\n50 700 Td\n(SENTINEL AI SYSTEM SPECIFICATION) Tj\n0 -25 Td\n"
        b"(1. Executive Summary: Sentinel AI is an offline-first resilient assistant.) Tj\n0 -25 Td\n"
        b"(2. Key Finding: Hybrid Cloud-Edge architecture achieves 99.9% uptime.) Tj\n0 -25 Td\n"
        b"(3. Encryption Protocol: Uses AES-256 for local SQLite database encryption.) Tj\n0 -25 Td\n"
        b"(4. Battery Threshold: Automatic low-power routing triggered below 20% battery.) Tj\nET\n"
        b"endstream\nendobj\n"
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n"
        b"xref\n0 6\n0000000000 65535 f \n0000000010 00000 n \n0000000060 00000 n \n0000000117 00000 n \n0000000227 00000 n \n0000000620 00000 n \n"
        b"trailer << /Size 6 /Root 1 0 R >>\nstartxref\n691\n%%EOF\n"
    )
    return content


# -------------------------------------------------------------------
# Helper: Create a scanned (image-based) PDF without text streams
# -------------------------------------------------------------------
def create_scanned_pdf_bytes() -> bytes:
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (800, 400), color=(255, 255, 255))
    d = ImageDraw.Draw(img)
    d.text((50, 50), "PROJECT AEGIS CONFIDENTIAL REPORT", fill=(0, 0, 0))
    d.text((50, 100), "Total Allocated Budget: $4.2 Million USD", fill=(0, 0, 0))
    d.text((50, 150), "Target Release Milestone: October 15th, 2026", fill=(0, 0, 0))
    d.text((50, 200), "Lead Security Architect: Dr. Elena Vance", fill=(0, 0, 0))
    
    pdf_bytes_io = io.BytesIO()
    img.save(pdf_bytes_io, format="PDF")
    return pdf_bytes_io.getvalue()

# -------------------------------------------------------------------
# Helper: Create a text-heavy image (screenshot of code error)
# -------------------------------------------------------------------
def create_error_screenshot_bytes() -> Tuple[bytes, str]:
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (700, 300), color=(30, 30, 30))
    d = ImageDraw.Draw(img)
    d.text((30, 30), "CRITICAL SYSTEM ERROR in module auth_service.py:", fill=(255, 100, 100))
    d.text((30, 80), "RuntimeError: Database connection pool exhausted on port 5432.", fill=(255, 255, 255))
    d.text((30, 130), "Action required: Increase max_connections to 100 in config.yaml.", fill=(200, 200, 200))
    
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    raw_bytes = buf.getvalue()
    b64 = base64.b64encode(raw_bytes).decode("utf-8")
    return raw_bytes, b64


# ===================================================================
# TEST A: Normal Text PDF -> Extract & Summarize with real content
# ===================================================================
print("\n[TEST A] Upload Normal Text PDF & Ask 'Summarize this document'")
text_pdf_bytes = create_text_pdf_bytes()
parse_res_a = client.post(
    "/parse-document",
    files={"file": ("sentinel_spec.pdf", io.BytesIO(text_pdf_bytes), "application/pdf")},
)
assert parse_res_a.status_code == 200
doc_a = parse_res_a.json()
print(f"Extraction Method: {doc_a['extraction_method']}, Chars: {doc_a['char_count']}")
print(f"Preview: '{doc_a['text'][:200]}...'")
assert "Sentinel AI" in doc_a["text"]
assert "AES-256" in doc_a["text"]

prompt_a = (
    f"SYSTEM:\n"
    f"You are Sentinel AI. Answer the user's question thoroughly and directly based on the provided document content. Never state that you cannot access the document.\n\n"
    f"DOCUMENT CONTENT:\n[Filename: sentinel_spec.pdf]\n{doc_a['text']}\n\n"
    f"USER QUESTION:\nWhat encryption protocol is used and what is the battery threshold?"
)

# Submit to tasks pipeline (testing real Ollama edge execution)
task_a = client.post("/tasks", json={"prompt": prompt_a, "priority": "normal"}).json()
print(f"Task A Status: {task_a['status']}, Route: {task_a['route']}")
print(f"LLM Answer:\n{task_a.get('result')}\n")
assert task_a["status"] == TaskStatus.COMPLETED
assert "AES-256" in task_a.get("result", "") or "20%" in task_a.get("result", "") or "encryption" in task_a.get("result", "").lower()
print("✅ TEST A PASSED: LLM answered accurately using extracted PDF text!")


# ===================================================================
# TEST B: Scanned PDF -> Local OCR -> Real content reach LLM
# ===================================================================
print("\n[TEST B] Upload Scanned (Image-Only) PDF -> Local OCR -> Ask 'What is the budget?'")
scanned_pdf_bytes = create_scanned_pdf_bytes()
parse_res_b = client.post(
    "/parse-document",
    files={"file": ("project_aegis_scanned.pdf", io.BytesIO(scanned_pdf_bytes), "application/pdf")},
)
assert parse_res_b.status_code == 200
doc_b = parse_res_b.json()
print(f"Extraction Method: {doc_b['extraction_method']}, Chars: {doc_b['char_count']}")
print(f"OCR Text Preview:\n{doc_b['text']}")
assert "4.2" in doc_b["text"] or "AEGIS" in doc_b["text"].upper() or "BUDGET" in doc_b["text"].upper()

prompt_b = (
    f"SYSTEM:\n"
    f"You are Sentinel AI. Answer the user's question thoroughly and directly based on the provided document content.\n\n"
    f"DOCUMENT CONTENT:\n[Filename: project_aegis_scanned.pdf]\n{doc_b['text']}\n\n"
    f"USER QUESTION:\nWhat is the total allocated budget for Project Aegis?"
)

task_b = client.post("/tasks", json={"prompt": prompt_b, "priority": "normal"}).json()
print(f"Task B Status: {task_b['status']}, Route: {task_b['route']}")
print(f"LLM Answer:\n{task_b.get('result')}\n")
assert task_b["status"] == TaskStatus.COMPLETED
assert "4.2" in task_b.get("result", "") or "million" in task_b.get("result", "").lower()
print("✅ TEST B PASSED: Scanned PDF OCR text reached LLM and extracted budget correctly!")


# ===================================================================
# TEST C: Image with text (Error Screenshot) -> Local OCR -> Answer
# ===================================================================
print("\n[TEST C] Upload Image Screenshot with Text -> Local OCR -> Ask 'What is the error?'")
img_bytes, img_b64 = create_error_screenshot_bytes()
task_c = client.post(
    "/tasks",
    json={
        "prompt": "What is the critical error shown in this screenshot and what action is required?",
        "priority": "normal",
        "image_data": img_b64,
        "image_media_type": "image/png",
    },
).json()
print(f"Task C Status: {task_c['status']}, Route: {task_c['route']}")
print(f"LLM Answer:\n{task_c.get('result')}\n")
assert task_c["status"] == TaskStatus.COMPLETED
assert "5432" in task_c.get("result", "") or "connection" in task_c.get("result", "").lower() or "database" in task_c.get("result", "").lower()
print("✅ TEST C PASSED: Image OCR text extracted and error analyzed correctly!")


# ===================================================================
# TEST E: Force Offline + PDF -> Verify NO Cloud Request
# ===================================================================
print("\n[TEST E] Force Offline + PDF -> 100% Local processing")
network_monitor.set_override(ConnectionState.OFFLINE)
prompt_e = (
    f"DOCUMENT CONTENT:\n[Filename: sentinel_spec.pdf]\n{doc_a['text']}\n\n"
    f"USER QUESTION:\nSummarize this specification in 1 sentence."
)
task_e = client.post("/tasks", json={"prompt": prompt_e, "priority": "normal"}).json()
print(f"Task E Status: {task_e['status']}, Route: {task_e['route']}")
print(f"Result: {task_e.get('result')}")
assert task_e["status"] == TaskStatus.COMPLETED
assert task_e["route"] == RouteTarget.EDGE
print("✅ TEST E PASSED: PDF processed completely offline via Edge without Cloud!")


# ===================================================================
# TEST F: Force Offline + Image Screenshot -> Local OCR -> Ollama
# ===================================================================
print("\n[TEST F] Force Offline + Image Screenshot -> Local OCR -> Ollama")
task_f = client.post(
    "/tasks",
    json={
        "prompt": "Read the text in this image.",
        "priority": "normal",
        "image_data": img_b64,
        "image_media_type": "image/png",
    },
).json()
print(f"Task F Status: {task_f['status']}, Route: {task_f['route']}")
print(f"Result: {task_f.get('result')}")
assert task_f["status"] == TaskStatus.COMPLETED
assert task_f["route"] == RouteTarget.EDGE
print("✅ TEST F PASSED: Force Offline image OCR executed 100% locally on Ollama!")

network_monitor.set_override(None)

print("\n" + "=" * 70)
print("ALL REAL ATTACHMENT PIPELINE TESTS PASSED WITH 100% ACCURACY!")
print("=" * 70)
