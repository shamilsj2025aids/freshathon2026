from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Optional

import httpx
import jwt
from fastapi import Depends, Header, HTTPException, status
from jwt import PyJWKClient

from app.core.config import get_settings


@dataclass(slots=True)
class AuthenticatedUser:
    id: str
    email: Optional[str]
    full_name: Optional[str]
    avatar_url: Optional[str]
    raw_claims: dict[str, Any]


def _unauthorized(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=message,
        headers={"WWW-Authenticate": "Bearer"},
    )


@lru_cache(maxsize=1)
def _get_jwks_client() -> PyJWKClient:
    settings = get_settings()
    return PyJWKClient(f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json")


def _decode_supabase_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    decode_options = {"verify_aud": False}
    last_error: Exception | None = None

    if settings.supabase_url:
        try:
            signing_key = _get_jwks_client().get_signing_key_from_jwt(token).key
            return jwt.decode(
                token,
                signing_key,
                algorithms=["RS256"],
                options=decode_options,
            )
        except Exception as exc:
            last_error = exc

    if settings.supabase_jwt_secret:
        try:
            return jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                options=decode_options,
            )
        except Exception as exc:
            last_error = exc

    if settings.supabase_url and (settings.supabase_anon_key or settings.supabase_service_role_key):
        try:
            api_key = settings.supabase_anon_key or settings.supabase_service_role_key
            with httpx.Client(timeout=10.0) as client:
                response = client.get(
                    f"{settings.supabase_url.rstrip('/')}/auth/v1/user",
                    headers={
                        "apikey": api_key,
                        "Authorization": f"Bearer {token}",
                    },
                )
                if response.status_code == status.HTTP_200_OK:
                    payload = response.json()
                    return {
                        "sub": payload.get("id"),
                        "email": payload.get("email"),
                        "user_metadata": payload.get("user_metadata") or {},
                        "app_metadata": payload.get("app_metadata") or {},
                    }
                if response.status_code in {status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN}:
                    raise _unauthorized("Invalid or expired access token.")
                response.raise_for_status()
        except HTTPException:
            raise
        except Exception as exc:
            last_error = exc

    if last_error is not None:
        raise _unauthorized(f"Invalid access token: {last_error}") from last_error

    raise _unauthorized("Supabase token verification is not configured.")


def _extract_token(authorization: Optional[str]) -> str:
    if not authorization:
        raise _unauthorized("Missing Authorization header.")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise _unauthorized("Invalid Authorization header.")
    return token.strip()


def build_authenticated_user(claims: dict[str, Any]) -> AuthenticatedUser:
    user_id = claims.get("sub")
    if not isinstance(user_id, str) or not user_id:
        raise _unauthorized("Access token did not include a user id.")

    metadata = claims.get("user_metadata") or {}
    if not isinstance(metadata, dict):
        metadata = {}

    return AuthenticatedUser(
        id=user_id,
        email=claims.get("email"),
        full_name=metadata.get("full_name") or metadata.get("name"),
        avatar_url=metadata.get("avatar_url"),
        raw_claims=claims,
    )


def get_current_user(authorization: Optional[str] = Header(default=None)) -> AuthenticatedUser:
    token = _extract_token(authorization)
    claims = _decode_supabase_token(token)
    return build_authenticated_user(claims)


def get_optional_user(
    authorization: Optional[str] = Header(default=None),
) -> Optional[AuthenticatedUser]:
    if not authorization:
        return None
    try:
        token = _extract_token(authorization)
        claims = _decode_supabase_token(token)
        return build_authenticated_user(claims)
    except HTTPException:
        return None
