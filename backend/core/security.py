"""Security utilities: JWT verification, dev tokens, CSV sanitizer, security headers."""
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any, Dict, Iterable, List, Optional

import jwt
from fastapi import HTTPException, status
from jwt import InvalidTokenError, PyJWKClient
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from core.config import Settings, get_settings

CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


@lru_cache(maxsize=4)
def _get_jwk_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url, cache_keys=True)


def create_dev_token(
    *,
    sub: str,
    email: str,
    role: str = "student",
    index_number: Optional[str] = None,
    expires_minutes: Optional[int] = None,
    settings: Optional[Settings] = None,
) -> str:
    """Create a local development JWT. Strictly forbidden outside ENV=development & DEV_AUTH_MODE=true."""
    cfg = settings or get_settings()
    if not cfg.is_dev_auth_enabled:
        raise RuntimeError(
            "Development token creation is disabled unless ENV=development and DEV_AUTH_MODE=true"
        )
    if not cfg.DEV_JWT_SECRET or len(cfg.DEV_JWT_SECRET) < 16:
        raise RuntimeError("DEV_JWT_SECRET must be configured with at least 16 characters")

    now = datetime.now(timezone.utc)
    ttl = expires_minutes if expires_minutes is not None else cfg.DEV_JWT_EXPIRE_MINUTES
    payload: Dict[str, Any] = {
        "sub": sub,
        "email": email.lower().strip(),
        "role": role,
        "app_metadata": {"role": role},
        "iss": "gradelens-dev",
        "aud": "authenticated",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ttl)).timestamp()),
    }
    if index_number:
        payload["user_metadata"] = {"index_number": index_number}

    return jwt.encode(payload, cfg.DEV_JWT_SECRET, algorithm="HS256")


def decode_bearer_token(
    token: str,
    *,
    settings: Optional[Settings] = None,
) -> Dict[str, Any]:
    """Verify and decode a Supabase (JWKS/HS256) or gated dev JWT."""
    cfg = settings or get_settings()
    if not token or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
        )

    try:
        header = jwt.get_unverified_header(token)
        unverified_claims = jwt.decode(
            token,
            options={"verify_signature": False, "verify_exp": False},
        )
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed authentication token",
        ) from exc

    alg = header.get("alg", "HS256")
    issuer = unverified_claims.get("iss", "")

    # 1. Local dev token path (strictly gated)
    if issuer == "gradelens-dev":
        if not cfg.is_dev_auth_enabled or not cfg.DEV_JWT_SECRET:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Development tokens are disabled",
            )
        try:
            return jwt.decode(
                token,
                cfg.DEV_JWT_SECRET,
                algorithms=["HS256"],
                audience="authenticated",
                issuer="gradelens-dev",
            )
        except InvalidTokenError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired development token",
            ) from exc

    # 2. Asymmetric Supabase JWKS path (RS256 / ES256)
    if alg in {"RS256", "RS384", "RS512", "ES256", "ES384", "ES512"}:
        if not cfg.SUPABASE_URL:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="SUPABASE_URL is not configured for JWKS verification",
            )
        jwks_url = f"{cfg.SUPABASE_URL.rstrip('/')}/auth/v1/.well-known/jwks.json"
        try:
            signing_key = _get_jwk_client(jwks_url).get_signing_key_from_jwt(token)
            return jwt.decode(
                token,
                signing_key.key,
                algorithms=[alg],
                audience="authenticated",
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired Supabase JWT",
            ) from exc

    # 3. Symmetric Supabase HS256 path
    if alg == "HS256" and cfg.SUPABASE_JWT_SECRET:
        try:
            return jwt.decode(
                token,
                cfg.SUPABASE_JWT_SECRET,
                algorithms=["HS256"],
                audience="authenticated",
            )
        except InvalidTokenError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired Supabase token",
            ) from exc

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication provider is not configured for this token",
    )


def sanitize_csv_cell(value: Any) -> str:
    """Neutralize CSV/Excel formula injection (=, +, -, @, \\t, \\r prefixes)."""
    if value is None:
        return ""
    text = str(value)
    if not text:
        return ""
    stripped = text.lstrip(" ")
    if text.startswith(CSV_FORMULA_PREFIXES) or stripped.startswith(CSV_FORMULA_PREFIXES):
        return f"'{text}"
    return text


def sanitize_csv_row(values: Iterable[Any]) -> List[str]:
    """Sanitize every cell in a CSV row."""
    return [sanitize_csv_cell(item) for item in values]


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach baseline HTTP security headers to every API response."""

    def __init__(self, app: Any, settings: Optional[Settings] = None) -> None:
        super().__init__(app)
        self._settings = settings or get_settings()

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        response: Response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        response.headers.setdefault("X-XSS-Protection", "0")
        if not self._settings.is_development:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response
