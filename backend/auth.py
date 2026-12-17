"""Reusable Supabase JWT verification and FastAPI authentication dependencies."""

from __future__ import annotations

import logging
import os
from functools import lru_cache
from typing import Any, Optional

import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError, PyJWKClient
from pydantic import BaseModel, Field

load_dotenv()

logger = logging.getLogger(__name__)

_BEARER_SCHEME = HTTPBearer(auto_error=False)
_ASYMMETRIC_ALGS = ("ES256", "RS256", "EdDSA")


class AuthenticatedUser(BaseModel):
    """Verified Supabase user identity extracted from a JWT access token."""

    id: str
    email: Optional[str] = None
    role: Optional[str] = None
    claims: dict[str, Any] = Field(default_factory=dict)


def _unauthorized(detail: str) -> HTTPException:
    """Build a standard HTTP 401 Unauthorized exception for Bearer auth."""
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _get_auth_settings() -> tuple[str, str, str]:
    """Return (supabase_url, jwt_secret, jwt_audience) from environment."""
    supabase_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    jwt_secret = os.getenv("SUPABASE_JWT_SECRET", "").strip()
    audience = os.getenv("SUPABASE_JWT_AUDIENCE", "authenticated").strip() or "authenticated"
    return supabase_url, jwt_secret, audience


@lru_cache(maxsize=4)
def _get_jwk_client(jwks_url: str) -> PyJWKClient:
    """Return a cached PyJWKClient for Supabase asymmetric JWT verification."""
    return PyJWKClient(jwks_url, cache_keys=True, lifespan=300)


def reset_jwk_client_cache() -> None:
    """Clear cached JWKS clients (useful in tests or key rotation)."""
    _get_jwk_client.cache_clear()


def _decode_with_secret(
    token: str,
    jwt_secret: str,
    issuer: Optional[str],
    audience: str,
) -> dict[str, Any]:
    """Decode and verify an HS256-signed Supabase JWT."""
    options = {"verify_iss": bool(issuer)}
    return jwt.decode(
        token,
        jwt_secret,
        algorithms=["HS256"],
        audience=audience,
        issuer=issuer,
        options=options,
    )


def _decode_with_jwks(
    token: str,
    supabase_url: str,
    issuer: Optional[str],
    audience: str,
) -> dict[str, Any]:
    """Decode and verify an asymmetric Supabase JWT via JWKS."""
    jwks_url = f"{supabase_url}/auth/v1/.well-known/jwks.json"
    jwk_client = _get_jwk_client(jwks_url)
    signing_key = jwk_client.get_signing_key_from_jwt(token)
    return jwt.decode(
        token,
        signing_key.key,
        algorithms=list(_ASYMMETRIC_ALGS),
        audience=audience,
        issuer=issuer,
        options={"verify_iss": bool(issuer)},
    )


def verify_supabase_jwt(token: str) -> AuthenticatedUser:
    """Verify a Supabase JWT access token and return the authenticated user."""
    if not token or not token.strip():
        raise _unauthorized("Missing authentication token.")

    supabase_url, jwt_secret, audience = _get_auth_settings()
    if not supabase_url and not jwt_secret:
        logger.error("Auth verification misconfigured: SUPABASE_URL and SUPABASE_JWT_SECRET are unset.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication verifier is not configured on the server.",
        )

    issuer = f"{supabase_url}/auth/v1" if supabase_url else None

    try:
        header = jwt.get_unverified_header(token)
        alg = str(header.get("alg", "")).strip()

        if alg == "HS256":
            if not jwt_secret:
                raise _unauthorized("HS256 token received but SUPABASE_JWT_SECRET is not configured.")
            claims = _decode_with_secret(token, jwt_secret, issuer, audience)
        elif alg in _ASYMMETRIC_ALGS:
            if not supabase_url:
                raise _unauthorized("Asymmetric token received but SUPABASE_URL is not configured.")
            claims = _decode_with_jwks(token, supabase_url, issuer, audience)
        else:
            raise _unauthorized("Unsupported token signing algorithm.")
    except HTTPException:
        raise
    except InvalidTokenError as exc:
        logger.warning("JWT validation failed: %s", type(exc).__name__)
        raise _unauthorized("Invalid or expired authentication token.") from exc
    except Exception as exc:
        logger.warning("JWT verification error: %s", type(exc).__name__)
        raise _unauthorized("Unable to verify authentication token.") from exc

    user_id = str(claims.get("sub", "")).strip()
    if not user_id:
        raise _unauthorized("Token is missing user subject claim.")

    return AuthenticatedUser(
        id=user_id,
        email=claims.get("email"),
        role=claims.get("role"),
        claims=claims,
    )


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_BEARER_SCHEME),
) -> AuthenticatedUser:
    """FastAPI dependency that requires a valid Supabase Bearer JWT."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized("Authentication credentials were not provided.")
    return verify_supabase_jwt(credentials.credentials)
