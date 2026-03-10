"""Integration tests for the FastAPI processing service."""

import base64
import sys
import os

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.main import app  # noqa: E402

client = TestClient(app)


class TestHealthEndpoint:
    def test_health_returns_200(self):
        res = client.get("/health")
        assert res.status_code == 200
        assert res.json()["status"] == "ok"


class TestProcessEndpoint:
    def _make_payload(self, text: str, mime: str = "text/plain", filename: str = "test.txt"):
        return {
            "document_id": "test-doc-001",
            "filename": filename,
            "mime_type": mime,
            "content": base64.b64encode(text.encode()).decode(),
        }

    def test_process_plain_text(self):
        payload = self._make_payload("Bonjour, je suis Jean Martin, email: jean@example.com")
        res = client.post("/process", json=payload)
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "completed"
        assert body["document_id"] == "test-doc-001"
        assert body["entities_found"] >= 1
        assert "[EMAIL]" in body["anonymized_text"]

    def test_process_invalid_base64_returns_400(self):
        payload = {
            "document_id": "bad-doc",
            "filename": "bad.txt",
            "mime_type": "text/plain",
            "content": "!!!not-valid-base64!!!",
        }
        res = client.post("/process", json=payload)
        assert res.status_code == 400

    def test_process_pdf_mime(self):
        payload = self._make_payload("pdf content here", mime="application/pdf", filename="doc.pdf")
        res = client.post("/process", json=payload)
        assert res.status_code == 200
        assert res.json()["status"] == "completed"
