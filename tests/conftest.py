"""Shared Pytest configuration and helpers for the root DEVIL test suite."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import jwt
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from auth import reset_jwk_client_cache  # noqa: E402
from database.supabase import reset_supabase_client_cache  # noqa: E402

TEST_SUPABASE_URL = "https://example.supabase.co"
TEST_JWT_SECRET = "test-super-secret-jwt-key-at-least-32-bytes"


def make_hs256_token(
    *,
    sub: str = "user-123",
    email: str = "founder@example.com",
    exp_offset: int = 3600,
    aud: str = "authenticated",
    iss: str = f"{TEST_SUPABASE_URL}/auth/v1",
) -> str:
    """Create a signed HS256 JWT for mocked authentication tests."""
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


@pytest.fixture(autouse=True)
def _reset_caches():
    """Keep auth and Supabase client caches isolated across tests."""
    reset_jwk_client_cache()
    reset_supabase_client_cache()
    yield
    reset_jwk_client_cache()
    reset_supabase_client_cache()
