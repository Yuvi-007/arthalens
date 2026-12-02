"""HS256 bearer tokens. The tenant is taken only from a verified token, never from a request
body, so a caller cannot widen what row-level security and the Qdrant filter let them see."""

import uuid
from dataclasses import dataclass

import jwt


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
            token, secret, algorithms=["HS256"], options={"require": ["exp", "sub"]}
        )
    except jwt.PyJWTError as error:
        raise AuthError(f"invalid token: {type(error).__name__}") from error
    raw_tenant = claims.get("tenant_id")
    try:
        tenant = uuid.UUID(str(raw_tenant)) if raw_tenant else None
    except ValueError as error:
        raise AuthError("invalid tenant_id claim") from error
    return Principal(str(claims["sub"]), tenant)
