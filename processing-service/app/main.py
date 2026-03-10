"""
LexGuard – Processing Service
Simulates NLP-based anonymization of legal documents.
"""

import base64
import logging
import os
import re
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator
from prometheus_client import Counter, Histogram
from pydantic import BaseModel

from app.anonymizer import anonymize_text

# ── Logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("lexguard.processing")

# ── Prometheus custom metrics ──────────────────────────────────────────────────
anonymization_errors = Counter(
    "anonymization_errors_total",
    "Total number of anonymization failures",
    ["reason"],
)

anonymization_duration = Histogram(
    "anonymization_duration_seconds",
    "Time spent anonymizing a document",
)

documents_processed = Counter(
    "documents_processed_total",
    "Total documents successfully processed",
)

# ── FastAPI app ────────────────────────────────────────────────────────────────
app = FastAPI(
    title="LexGuard Processing Service",
    description="NLP anonymization micro-service for legal documents",
    version="1.0.0",
)

Instrumentator().instrument(app).expose(app)


# ── Pydantic models ────────────────────────────────────────────────────────────
class ProcessRequest(BaseModel):
    document_id: str
    filename: str
    mime_type: str
    content: str  # base64-encoded file content


class ProcessResponse(BaseModel):
    document_id: str
    status: str
    anonymized_text: Optional[str] = None
    entities_found: int = 0
    processed_at: str


# ── Endpoints ──────────────────────────────────────────────────────────────────
@app.get("/health")
async def health():
    return {"status": "ok", "service": "processing-service", "timestamp": datetime.now(timezone.utc).isoformat()}


@app.post("/process", response_model=ProcessResponse)
async def process_document(request: ProcessRequest):
    logger.info("Processing document %s (%s)", request.document_id, request.filename)

    try:
        raw_bytes = base64.b64decode(request.content)
    except Exception as exc:
        anonymization_errors.labels(reason="decode_error").inc()
        logger.error("Failed to decode document %s: %s", request.document_id, exc)
        raise HTTPException(status_code=400, detail="Invalid base64 content") from exc

    # Extract text
    if request.mime_type == "application/pdf":
        text = _extract_text_from_pdf(raw_bytes)
    else:
        text = raw_bytes.decode("utf-8", errors="replace")

    try:
        with anonymization_duration.time():
            anonymized, entity_count = anonymize_text(text)
        documents_processed.inc()
    except Exception as exc:
        anonymization_errors.labels(reason="nlp_error").inc()
        logger.error("Anonymization failed for %s: %s", request.document_id, exc)
        raise HTTPException(status_code=500, detail="Anonymization failed") from exc

    logger.info(
        "Document %s anonymized – %d entities redacted", request.document_id, entity_count
    )

    return ProcessResponse(
        document_id=request.document_id,
        status="completed",
        anonymized_text=anonymized,
        entities_found=entity_count,
        processed_at=datetime.now(timezone.utc).isoformat(),
    )


def _extract_text_from_pdf(data: bytes) -> str:
    """
    Stub: in production use pdfplumber or PyMuPDF.
    Returns decoded UTF-8 text ignoring non-text bytes.
    """
    text = data.decode("utf-8", errors="ignore")
    # Remove PDF binary artefacts while preserving French accented characters (Latin-1 Supplement)
    text = re.sub(r"[^\x20-\x7E\u00C0-\u017F\n\r\t]", " ", text)
    return text
