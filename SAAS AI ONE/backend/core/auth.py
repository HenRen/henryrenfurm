from typing import Annotated, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from pydantic import BaseModel

from core.config import Settings, get_settings

_bearer = HTTPBearer(auto_error=False)


class TokenPayload(BaseModel):
    """Claims extracted from a valid Supabase JWT."""

    sub: str          # Supabase user UUID
    email: str = ""
    role: str = "authenticated"


def _decode_token(token: str, settings: Settings) -> TokenPayload:
    """
    Decode and verify a Supabase-issued JWT.
    Supabase signs tokens with HS256 using the project JWT secret.
    Raises HTTP 401 on any validation failure.
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=["HS256"],
            options={"verify_aud": False},  # Supabase omits `aud` in some tokens
        )
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "Token ongeldig of verlopen", "code": "INVALID_TOKEN"},
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    sub = payload.get("sub")
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "Token bevat geen gebruiker", "code": "MISSING_SUB"},
            headers={"WWW-Authenticate": "Bearer"},
        )

    return TokenPayload(
        sub=sub,
        email=payload.get("email", ""),
        role=payload.get("role", "authenticated"),
    )


def get_current_user(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(_bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> TokenPayload:
    """
    FastAPI dependency — validates the Bearer JWT and returns token claims.
    Inject into any protected endpoint: `user: Annotated[TokenPayload, Depends(get_current_user)]`

    Returns HTTP 401 when:
    - Authorization header is missing
    - Token is expired or has an invalid signature
    - Token has no `sub` claim
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "Authenticatie vereist", "code": "MISSING_TOKEN"},
            headers={"WWW-Authenticate": "Bearer"},
        )

    return _decode_token(credentials.credentials, settings)


# Convenience type alias used throughout the codebase
CurrentUser = Annotated[TokenPayload, Depends(get_current_user)]
