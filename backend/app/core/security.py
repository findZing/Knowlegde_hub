"""Cryptographic helpers, JWT handling, token hashing, and color validation."""

import asyncio
import hashlib
import re
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError, ValidationError

_password_hasher = PasswordHasher()

COLOR_PRESETS: set[str] = {
    "neutral",
    "blue",
    "emerald",
    "amber",
    "rose",
    "violet",
    "cyan",
    "orange",
    "teal",
    "indigo",
    "pink",
    "lime",
    "slate",
}
_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def validate_color_value(color: str | None) -> str | None:
    """Validate that a color string is either a known preset or `#RRGGBB` hex.

    Args:
        color: Optional color preset key or `#RRGGBB` hex code.

    Returns:
        str | None: Normalized color string or None.

    Raises:
        ValidationError: If the color string is neither a preset nor `#RRGGBB`.
    """
    if color is None:
        return None
    normalized = color.strip()
    if normalized.lower() in COLOR_PRESETS:
        return normalized.lower()
    if _HEX_COLOR_RE.match(normalized):
        return normalized.upper()
    raise ValidationError(
        f"Invalid color value '{color}'. Must be one of {sorted(COLOR_PRESETS)} or #RRGGBB."
    )


async def hash_password(password: str) -> str:
    """Hash a plain-text password using Argon2id without blocking the event loop.

    Args:
        password: Plain-text password.

    Returns:
        str: Argon2id encoded password hash.
    """
    return await asyncio.to_thread(_password_hasher.hash, password)


async def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plain-text password against an Argon2id hash off the event loop.

    Args:
        password: Candidate plain-text password.
        password_hash: Stored Argon2id hash.

    Returns:
        bool: True if matched, False otherwise.
    """

    def _verify() -> bool:
        try:
            return _password_hasher.verify(password_hash, password)
        except VerifyMismatchError:
            return False

    return await asyncio.to_thread(_verify)


def hash_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest for refresh tokens or MCP Bearer tokens.

    Args:
        raw_token: Secret token string.

    Returns:
        str: 64-character lowercase SHA-256 hex digest.
    """
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_refresh_token() -> str:
    """Generate a high-entropy opaque refresh token."""
    return f"khr_{secrets.token_urlsafe(40)}"


def generate_mcp_token() -> tuple[str, str, str]:
    """Generate a new MCP Bearer token, its display prefix, and its SHA-256 hash.

    Returns:
        tuple[str, str, str]: `(raw_token, token_prefix, token_hash)`.
    """
    raw_token = f"kh_live_{secrets.token_urlsafe(32)}"
    token_prefix = raw_token[:16]
    return raw_token, token_prefix, hash_token(raw_token)


def create_access_token(user_id: UUID, extra_claims: dict[str, Any] | None = None) -> str:
    """Create a signed JWT access token for a user.

    Args:
        user_id: User UUID.
        extra_claims: Optional additional JWT claims.

    Returns:
        str: Encoded JWT access token.
    """
    settings = get_settings()
    now = datetime.now(UTC)
    expire = now + timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "type": "access",
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token.

    Args:
        token: Encoded JWT string.

    Returns:
        dict[str, Any]: Verified claims payload.

    Raises:
        UnauthorizedError: If token is expired, malformed, or wrong type.
    """
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid or expired access token.") from exc

    if payload.get("type") != "access" or not payload.get("sub"):
        raise UnauthorizedError("Invalid access token payload.")
    return payload
