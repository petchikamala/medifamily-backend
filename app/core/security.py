"""Checks the login token that the app sends with each request.

Supabase Auth handles signup, login and passwords. The app gets an access token
(a JWT) from Supabase and sends it as "Authorization: Bearer <token>". Here we
only verify it, using Supabase's public keys.
"""

import uuid
from functools import lru_cache
from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.core.config import get_settings

bearer = HTTPBearer(auto_error=False)


class CurrentUser(BaseModel):
    id: uuid.UUID
    email: str = ""
    name: str = ""
    photo_url: str | None = None


def user_from_claims(claims: dict[str, Any]) -> CurrentUser:
    """Picks the name and photo the same way as the database's signup trigger."""
    email = claims.get("email") or ""
    details = claims.get("user_metadata") or {}
    name = str(details.get("full_name") or "").strip() or str(details.get("name") or "").strip()
    return CurrentUser(
        id=uuid.UUID(claims["sub"]),
        email=email,
        name=name or email.split("@")[0],
        photo_url=details.get("avatar_url") or details.get("picture") or None,
    )


@lru_cache
def get_jwks_client() -> jwt.PyJWKClient:
    # Downloads the public keys once and keeps them for 10 minutes.
    return jwt.PyJWKClient(get_settings().jwks_url, lifespan=600)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> CurrentUser:
    """Use this in a route to require login, like an Express auth middleware."""
    unauthorized = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Missing, invalid or expired login token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized

    token = credentials.credentials
    try:
        key = get_jwks_client().get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["ES256", "RS256"],
            audience="authenticated",
            issuer=get_settings().jwt_issuer,
            options={"require": ["exp", "sub", "aud", "iss"]},
        )
        return user_from_claims(claims)
    except jwt.PyJWKClientConnectionError as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Could not reach Supabase to check the login"
        ) from exc
    except (jwt.PyJWTError, ValueError) as exc:
        raise unauthorized from exc


LoggedInUser = Annotated[CurrentUser, Depends(get_current_user)]
