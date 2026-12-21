"""Tests for PDF evaluation report generation and request validation."""

from __future__ import annotations

import os
from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app
from services.pdf_report import build_report_filename, generate_evaluation_pdf
from tests.conftest import TEST_JWT_SECRET, TEST_SUPABASE_URL, make_hs256_token

client = TestClient(app)


def test_generate_evaluation_pdf_returns_valid_pdf_bytes() -> None:
    """Positive: builds a non-empty PDF document and sanitized filename."""
    payload = {
        "startupName": "SolarMesh AI",
        "industry": "ClimateTech",
        "overallScore": 82,
        "readiness": "Ready for Seed",
        "generatedAt": "2026-12-21T10:00:00Z",
        "dimensions": [{"label": "Market", "score": 85}],
        "agentAssessments": {
            "vc_agent": {"agentId": "vc_agent", "score": 80, "verdictSummary": "Strong moat.", "keyFindings": []}
        },
        "strengths": ["Clear ICP"],
        "weaknesses": ["Long sales cycle"],
        "majorRisks": ["Hardware dependency"],
        "recommendations": ["Sign 2 paid pilots"],
    }

    pdf_bytes = generate_evaluation_pdf(payload)
    filename = build_report_filename(payload["startupName"])

    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 1000
    assert filename == "SolarMesh_AI_final_evaluation.pdf"


def test_report_pdf_endpoint_rejects_invalid_payload_with_422() -> None:
    """Negative: incomplete ReportPdfRequest payload returns HTTP 422 validation error."""
    token = make_hs256_token()
    with (
        patch.dict(os.environ, {"SUPABASE_URL": TEST_SUPABASE_URL, "SUPABASE_JWT_SECRET": TEST_JWT_SECRET}),
        patch("main.get_user_session", return_value={"id": "pitch_1"}),
    ):
        res = client.post(
            "/sessions/pitch_1/report/pdf",
            json={"startupName": "OnlyName"},
            headers={"Authorization": f"Bearer {token}"},
        )

    assert res.status_code == 422
