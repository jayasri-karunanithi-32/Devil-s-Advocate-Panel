"""Unit and API tests for Supabase JWT verification and FastAPI auth protection."""

from __future__ import annotations

import os
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from auth import reset_jwk_client_cache  # noqa: E402
from main import app  # noqa: E402

TEST_SUPABASE_URL = "https://example.supabase.co"
TEST_JWT_SECRET = "test-super-secret-jwt-key-at-least-32-bytes"


def _make_hs256_token(
    *,
    sub: str = "user-123",
    email: str = "founder@example.com",
    exp_offset: int = 3600,
    aud: str = "authenticated",
    iss: str = f"{TEST_SUPABASE_URL}/auth/v1",
) -> str:
    now = int(time.time())
    payload = {
        "sub": sub,
        "email": email,
        "role": "authenticated",
        "aud": aud,
        "iss": iss,
        "iat": now,
        "exp": now + exp_offset,
    }
    return jwt.encode(payload, TEST_JWT_SECRET, algorithm="HS256")


class TestFastAPIAuthProtection(unittest.TestCase):
    """Verify HTTP 401 responses and valid JWT acceptance on FastAPI endpoints."""

    def setUp(self) -> None:
        self.client = TestClient(app)
        reset_jwk_client_cache()

    def test_public_health_and_home_do_not_require_auth(self) -> None:
        home_res = self.client.get("/")
        health_res = self.client.get("/health")
        self.assertEqual(home_res.status_code, 200)
        self.assertEqual(health_res.status_code, 200)
        self.assertEqual(health_res.json(), {"status": "healthy"})

    def test_missing_token_returns_401(self) -> None:
        analyze_res = self.client.post("/analyze", json={"prompt": "Test startup"})
        chat_res = self.client.post("/chat/vc_agent", json={"prompt": "Test startup"})
        self.assertEqual(analyze_res.status_code, 401)
        self.assertEqual(chat_res.status_code, 401)

    def test_invalid_or_expired_token_returns_401(self) -> None:
        with patch.dict(
            os.environ,
            {
                "SUPABASE_URL": TEST_SUPABASE_URL,
                "SUPABASE_JWT_SECRET": TEST_JWT_SECRET,
            },
        ):
            bad_res = self.client.post(
                "/analyze",
                json={"prompt": "Test"},
                headers={"Authorization": "Bearer not-a-jwt"},
            )
            expired_token = _make_hs256_token(exp_offset=-60)
            exp_res = self.client.post(
                "/analyze",
                json={"prompt": "Test"},
                headers={"Authorization": f"Bearer {expired_token}"},
            )
        self.assertEqual(bad_res.status_code, 401)
        self.assertEqual(exp_res.status_code, 401)

    def test_valid_hs256_jwt_allows_protected_endpoints(self) -> None:
        token = _make_hs256_token()
        mock_invoke = AsyncMock(
            return_value={
                "agent_id": "vc_agent",
                "agent_name": "Skeptical VC",
                "answer": "Mocked critique",
            }
        )
        with (
            patch.dict(
                os.environ,
                {
                    "SUPABASE_URL": TEST_SUPABASE_URL,
                    "SUPABASE_JWT_SECRET": TEST_JWT_SECRET,
                },
            ),
            patch("main._invoke_agent", mock_invoke),
        ):
            res = self.client.post(
                "/chat/vc_agent",
                json={"prompt": "AI developer tool"},
                headers={"Authorization": f"Bearer {token}"},
            )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["answer"], "Mocked critique")

    def test_valid_asymmetric_jwks_jwt_allows_analyze(self) -> None:
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        public_key = private_key.public_key()
        now = int(time.time())
        token = jwt.encode(
            {
                "sub": "user-jwks-456",
                "email": "oauth@example.com",
                "role": "authenticated",
                "aud": "authenticated",
                "iss": f"{TEST_SUPABASE_URL}/auth/v1",
                "iat": now,
                "exp": now + 3600,
            },
            private_key,
            algorithm="RS256",
            headers={"kid": "test-kid"},
        )

        mock_jwk_client = MagicMock()
        mock_jwk_client.get_signing_key_from_jwt.return_value = MagicMock(key=public_key)
        mock_invoke = AsyncMock(
            side_effect=[
                {"agent_id": "vc_agent", "agent_name": "Skeptical VC", "answer": "V"},
                {"agent_id": "finance_agent", "agent_name": "Financial Analyst", "answer": "Q"},
                {"agent_id": "market_agent", "agent_name": "Market Realist", "answer": "I"},
            ]
        )

        with (
            patch.dict(
                os.environ,
                {"SUPABASE_URL": TEST_SUPABASE_URL, "SUPABASE_JWT_SECRET": ""},
            ),
            patch("auth._get_jwk_client", return_value=mock_jwk_client),
            patch("main._invoke_agent", mock_invoke),
        ):
            res = self.client.post(
                "/analyze",
                json={"prompt": "AI developer tool"},
                headers={"Authorization": f"Bearer {token}"},
            )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.json()["responses"]), 3)


if __name__ == "__main__":
    unittest.main()
