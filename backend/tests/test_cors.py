"""Tests for CORS preflight (OPTIONS) handling on FastAPI endpoints."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from main import app  # noqa: E402

PROD_ORIGIN = "https://devil-s-advocate-panel-jayasri-karunanithi-32.vercel.app"


class TestCORSPreflight(unittest.TestCase):
    """Verify OPTIONS preflight requests succeed for allowed production origins."""

    def setUp(self) -> None:
        self.client = TestClient(app)

    def _assert_preflight_ok(
        self,
        path: str,
        method: str,
        request_headers: str = "authorization,content-type",
    ) -> None:
        res = self.client.options(
            path,
            headers={
                "Origin": PROD_ORIGIN,
                "Access-Control-Request-Method": method,
                "Access-Control-Request-Headers": request_headers,
            },
        )
        self.assertEqual(res.status_code, 200, msg=f"{method} {path}: {res.text}")
        self.assertEqual(res.headers.get("access-control-allow-origin"), PROD_ORIGIN)
        self.assertEqual(res.headers.get("access-control-allow-credentials"), "true")
        allowed_methods = res.headers.get("access-control-allow-methods", "")
        self.assertIn(method, allowed_methods)
        allowed_headers = res.headers.get("access-control-allow-headers", "").lower()
        for header in request_headers.split(","):
            self.assertIn(header.strip().lower(), allowed_headers)

    def test_health_preflight(self) -> None:
        self._assert_preflight_ok("/health", "GET")

    def test_sessions_get_preflight(self) -> None:
        self._assert_preflight_ok("/sessions", "GET")

    def test_sessions_post_preflight(self) -> None:
        self._assert_preflight_ok("/sessions", "POST")

    def test_session_patch_preflight(self) -> None:
        self._assert_preflight_ok("/sessions/test-session-id", "PATCH")

    def test_analyze_post_preflight(self) -> None:
        self._assert_preflight_ok("/analyze", "POST")

    def test_disallowed_origin_rejected(self) -> None:
        res = self.client.options(
            "/health",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )
        self.assertEqual(res.status_code, 400)
