"""Tests for Final Evaluation PDF report generation and API endpoint."""

from __future__ import annotations

import os
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import jwt
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from auth import reset_jwk_client_cache  # noqa: E402
from main import app  # noqa: E402
from services.pdf_report import build_report_filename, generate_evaluation_pdf  # noqa: E402

TEST_SUPABASE_URL = "https://example.supabase.co"
TEST_JWT_SECRET = "test-super-secret-jwt-key-at-least-32-bytes"


def _make_token(sub: str = "user-123") -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "sub": sub,
            "email": "founder@example.com",
            "role": "authenticated",
            "aud": "authenticated",
            "iss": f"{TEST_SUPABASE_URL}/auth/v1",
            "iat": now,
            "exp": now + 3600,
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )


def _sample_evaluation(*, long_content: bool = False) -> dict:
    long_block = ""
    if long_content:
        long_block = "\n\n".join(
            f"### Deep Dive Section {i}\n"
            f"- **Unit Economics Check {i}:** CAC payback must stay < 12 months & gross margin > 70%.\n"
            f"- *Sensitivity Note {i}:* Test `LTV/CAC` under 20% churn stress.\n"
            f"Detailed analysis paragraph {i}: "
            + ("Revenue durability depends on enterprise retention and disciplined burn. " * 6)
            for i in range(1, 25)
        )

    return {
        "id": "eval_pitch_abc123",
        "sessionId": "pitch_abc123",
        "startupName": "Acme <AI> & Co.",
        "industry": "Enterprise SaaS",
        "overallScore": 78,
        "readiness": "Ready for Seed",
        "generatedAt": "2026-12-21T06:00:00Z",
        "isMocked": False,
        "dimensions": [
            {"label": "Market", "score": 85},
            {"label": "Financials", "score": 75},
            {"label": "VC Thesis", "score": 75},
        ],
        "agentAssessments": {
            "vc_agent": {
                "agentId": "vc_agent",
                "score": 75,
                "verdictSummary": "**Moat Thesis:** Strong workflow lock-in, but defensibility against incumbents needs proof.\n\n"
                + long_block,
                "keyFindings": ["Clear enterprise buyer pain"],
            },
            "finance_agent": {
                "agentId": "finance_agent",
                "score": 75,
                "verdictSummary": "**Unit Economics:** Gross margin target of 78% is plausible if inference costs drop.\n\n"
                + long_block,
                "keyFindings": ["Runway extends 18 months post-seed"],
            },
            "market_agent": {
                "agentId": "market_agent",
                "score": 85,
                "verdictSummary": "**Distribution:** Mid-market outbound motion faces < 60 day sales cycle friction.\n\n"
                + long_block,
                "keyFindings": ["Strong ICP urgency in regulated verticals"],
            },
        },
        "strengths": ["Completed 3 of 4 interrogation rounds", "Clear enterprise ICP"],
        "weaknesses": ["Address open questions raised during the panel session"],
        "majorRisks": ["Ensure all agent concerns are backed by verifiable metrics"],
        "recommendations": ["Review panel transcript and iterate on pitch assumptions"],
    }


def _extract_pdf_text_tokens(pdf_bytes: bytes) -> str:
    """Decode ReportLab ASCII85+FlateDecode PDF streams for text assertions."""
    import base64
    import zlib

    chunks: list[str] = []
    pos = 0
    while True:
        start = pdf_bytes.find(b"stream\n", pos)
        if start == -1:
            start = pdf_bytes.find(b"stream\r\n", pos)
            if start == -1:
                break
            start += 8
        else:
            start += 7
        end = pdf_bytes.find(b"endstream", start)
        if end == -1:
            break
        raw_stream = pdf_bytes[start:end].strip(b"\r\n")
        decoded = raw_stream
        if decoded.endswith(b"~>"):
            try:
                decoded = base64.a85decode(decoded, adobe=True)
            except Exception:
                pass
        try:
            chunks.append(zlib.decompress(decoded).decode("latin-1", errors="ignore"))
        except zlib.error:
            chunks.append(decoded.decode("latin-1", errors="ignore"))
        pos = end + 9
    return "\n".join(chunks)


class TestPdfReportGenerator(unittest.TestCase):
    """Verify ReportLab PDF generation for standard and long multi-page reports."""

    def test_generate_evaluation_pdf_contains_all_sections(self) -> None:
        evaluation = _sample_evaluation(long_content=False)
        pdf_bytes = generate_evaluation_pdf(evaluation)

        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
        self.assertGreater(len(pdf_bytes), 1500)

        stream_text = _extract_pdf_text_tokens(pdf_bytes)
        for expected in (
            "Final Evaluation",
            "Composite Verdict",
            "Investor Panel Assessments",
            "VERDICT",
            "QUANT",
            "INSIGHT",
            "Business Strengths",
            "Identified Weaknesses",
            "Major Risks",
            "Improvement Recommendations",
            "Page 1 of ",
        ):
            self.assertIn(expected, stream_text)

    def test_generate_long_report_produces_multiple_pages(self) -> None:
        evaluation = _sample_evaluation(long_content=True)
        pdf_bytes = generate_evaluation_pdf(evaluation)

        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
        stream_text = _extract_pdf_text_tokens(pdf_bytes)
        # Long report with 3 personas x 24 deep-dive sections should span multiple pages
        self.assertIn("Page 1 of ", stream_text)
        self.assertIn("Page 2 of ", stream_text)
        self.assertIn("Deep Dive Section 24", stream_text)

    def test_build_report_filename_sanitizes_characters(self) -> None:
        self.assertEqual(
            build_report_filename("Acme <AI> & Co."),
            "Acme_AI_Co_final_evaluation.pdf",
        )
        self.assertEqual(build_report_filename("!!!"), "startup_final_evaluation.pdf")


class TestPdfReportEndpoint(unittest.TestCase):
    """Verify auth, ownership check, and PDF response on POST /sessions/{id}/report/pdf."""

    def setUp(self) -> None:
        self.client = TestClient(app)
        reset_jwk_client_cache()

    def test_requires_auth(self) -> None:
        res = self.client.post(
            "/sessions/pitch_abc123/report/pdf",
            json=_sample_evaluation(),
        )
        self.assertEqual(res.status_code, 401)

    def test_returns_404_when_session_not_found(self) -> None:
        token = _make_token()
        with (
            patch.dict(
                os.environ,
                {
                    "SUPABASE_URL": TEST_SUPABASE_URL,
                    "SUPABASE_JWT_SECRET": TEST_JWT_SECRET,
                },
            ),
            patch("main.get_user_session", return_value=None),
        ):
            res = self.client.post(
                "/sessions/missing_id/report/pdf",
                json=_sample_evaluation(),
                headers={"Authorization": f"Bearer {token}"},
            )
        self.assertEqual(res.status_code, 404)

    def test_returns_pdf_attachment_for_valid_session(self) -> None:
        token = _make_token()
        with (
            patch.dict(
                os.environ,
                {
                    "SUPABASE_URL": TEST_SUPABASE_URL,
                    "SUPABASE_JWT_SECRET": TEST_JWT_SECRET,
                },
            ),
            patch("main.get_user_session", return_value={"id": "pitch_abc123"}),
        ):
            res = self.client.post(
                "/sessions/pitch_abc123/report/pdf",
                json=_sample_evaluation(long_content=True),
                headers={"Authorization": f"Bearer {token}"},
            )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.headers.get("content-type"), "application/pdf")
        self.assertIn(
            'attachment; filename="Acme_AI_Co_final_evaluation.pdf"',
            res.headers.get("content-disposition", ""),
        )
        self.assertTrue(res.content.startswith(b"%PDF-"))
