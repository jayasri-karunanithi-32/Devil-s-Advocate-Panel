"""Tests for Supabase JWT claim extraction and validation edge cases."""

from __future__ import annotations

import os
from unittest.mock import patch

import pytest
from fastapi import HTTPException

from auth import verify_supabase_jwt
from tests.conftest import TEST_JWT_SECRET, TEST_SUPABASE_URL, make_hs256_token


def test_verify_supabase_jwt_extracts_authenticated_user() -> None:
    """Positive: valid JWT yields AuthenticatedUser with id, email, and role."""
    token = make_hs256_token(sub="founder-99", email="ceo@startup.io")
    with patch.dict(
        os.environ,
        {
            "SUPABASE_URL": TEST_SUPABASE_URL,
            "SUPABASE_JWT_SECRET": TEST_JWT_SECRET,
        },
    ):
        user = verify_supabase_jwt(token)

    assert user.id == "founder-99"
    assert user.email == "ceo@startup.io"
    assert user.role == "authenticated"


def test_verify_supabase_jwt_rejects_missing_subject_claim() -> None:
    """Negative: JWT without a 'sub' claim is rejected with HTTP 401."""
    token = make_hs256_token(sub="")
    with patch.dict(
        os.environ,
        {
            "SUPABASE_URL": TEST_SUPABASE_URL,
            "SUPABASE_JWT_SECRET": TEST_JWT_SECRET,
        },
    ):
        with pytest.raises(HTTPException) as exc_info:
            verify_supabase_jwt(token)

    assert exc_info.value.status_code == 401
