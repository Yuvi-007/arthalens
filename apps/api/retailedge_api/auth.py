"""HS256 bearer tokens. The tenant is taken only from a verified token, never from a request
body, so a caller cannot widen what row-level security and the Qdrant filter let them see.
Tokens must name this API as issuer and audience, carry iat, and live at most MAX_LIFETIME."""

import time
import uuid
from dataclasses import dataclass

import jwt

ISSUER = "retailedge"
AUDIENCE = "retailedge-api"
MAX_LIFETIME = 12 * 3600  # seconds; finding L6


class AuthError(Exception):
    pass


@dataclass(frozen=True)
class Principal:
    subject: str
    tenant_id: uuid.UUID | None


def verify_token(token: str, secret: str) -> Principal:
    if len(secret) < 32:
        raise AuthError("JWT secret is missing or shorter than 32 characters")
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={"require": ["exp", "iat", "iss", "aud", "sub"]},
        )
    except jwt.PyJWTError as error:
        raise AuthError(f"invalid token: {type(error).__name__}") from error
    if int(claims["exp"]) - int(claims["iat"]) > MAX_LIFETIME:
        raise AuthError("invalid token: lifetime too long")
    raw_tenant = claims.get("tenant_id")
    try:
        tenant = uuid.UUID(str(raw_tenant)) if raw_tenant else None
    except ValueError as error:
        raise AuthError("invalid tenant_id claim") from error
    return Principal(str(claims["sub"]), tenant)


def mint_token(
    subject: str, secret: str, tenant_id: uuid.UUID | None = None, ttl: int = 3600
) -> str:
    """Issue a token this API accepts (local development and tests; production uses the IdP)."""
    now = int(time.time())
    claims: dict[str, object] = {
        "sub": subject,
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + min(ttl, MAX_LIFETIME),
    }
    if tenant_id:
        claims["tenant_id"] = str(tenant_id)
    return jwt.encode(claims, secret, algorithm="HS256")
