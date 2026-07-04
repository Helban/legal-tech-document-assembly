"""Tests for the REST surface: validation in, a real .docx out."""

from __future__ import annotations

import io

from docx import Document
from fastapi.testclient import TestClient

from app.main import DOCX_MEDIA_TYPE, app

client = TestClient(app)

_VALID_ANSWERS = {
    "disclosing_party": "Studio Legale Rossi S.r.l.",
    "receiving_party": "Bianchi Consulting Ltd",
    "effective_date": "2026-07-04",
    "purpose": "evaluating a potential commercial collaboration",
    "term_months": 24,
    "governing_city": "Milan",
    "is_mutual": True,
    "include_penalty": True,
    "penalty_amount_eur": "2500.00",
    "include_non_solicitation": True,
}


def test_health_reports_ok() -> None:
    health_response = client.get("/api/health")
    assert health_response.status_code == 200
    assert health_response.json() == {"status": "ok"}


def test_generate_returns_a_readable_docx() -> None:
    nda_response = client.post("/api/documents/nda", json=_VALID_ANSWERS)

    assert nda_response.status_code == 200
    assert nda_response.headers["content-type"] == DOCX_MEDIA_TYPE
    assert "nda-bianchi-consulting-ltd.docx" in nda_response.headers["content-disposition"]

    # The bytes are a genuine Word file that reopens and carries the merged text.
    reopened = Document(io.BytesIO(nda_response.content))
    full_text = "\n".join(paragraph.text for paragraph in reopened.paragraphs)
    assert "EUR 2,500.00" in full_text


def test_invalid_penalty_combination_is_rejected_with_422() -> None:
    broken_answers = {**_VALID_ANSWERS, "include_penalty": True, "penalty_amount_eur": None}
    rejected = client.post("/api/documents/nda", json=broken_answers)
    assert rejected.status_code == 422
