"""Signed session tokens (JWT, HMAC-SHA256).

After login the server issues a token naming the user, their role and their
*session version*. The browser keeps it in an HttpOnly cookie, so page scripts
cannot read it. On every request the signature, issuer and expiry are checked,
and the session version must still match the user's current one -- changing a
password increases it, which signs out every older session.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, ClassVar

import jwt

from foodbridge.domain.exceptions import AuthenticationError
from foodbridge.domain.users import User


@dataclass(frozen=True, slots=True)
class SessionClaims:
    user_id: str
    role: str
    session_version: int
    expires_at: datetime


class TokenService:
    """Issues and verifies session tokens."""

    ALGORITHM: ClassVar[str] = "HS256"
    ISSUER: ClassVar[str] = "foodbridge"
    MIN_SECRET_LENGTH: ClassVar[int] = 32

    def __init__(self, secret: str, lifetime: timedelta = timedelta(hours=8)) -> None:
        if len(secret) < self.MIN_SECRET_LENGTH:
            raise ValueError(
                f"The signing secret must be at least {self.MIN_SECRET_LENGTH} characters."
            )
        if lifetime <= timedelta(0):
            raise ValueError("Token lifetime must be positive.")
        self._secret = secret
        self._lifetime = lifetime

    @property
    def lifetime(self) -> timedelta:
        return self._lifetime

    def issue(self, user: User, now: datetime | None = None) -> str:
        issued_at = now or datetime.now(UTC)
        payload: dict[str, Any] = {
            "sub": user.id,
            "role": user.role.value,
            "sv": user.session_version,
            "iss": self.ISSUER,
            "iat": issued_at,
            "exp": issued_at + self._lifetime,
        }
        return jwt.encode(payload, self._secret, algorithm=self.ALGORITHM)

    def verify(self, token: str) -> SessionClaims:
        try:
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=[self.ALGORITHM],  # never accept "none" or another algorithm
                issuer=self.ISSUER,
                options={"require": ["sub", "role", "sv", "exp", "iat", "iss"]},
            )
        except jwt.ExpiredSignatureError:
            raise AuthenticationError("Your session has expired. Please sign in again.") from None
        except jwt.InvalidTokenError:
            raise AuthenticationError("Your session is not valid. Please sign in again.") from None
        return SessionClaims(
            user_id=str(payload["sub"]),
            role=str(payload["role"]),
            session_version=int(payload["sv"]),
            expires_at=datetime.fromtimestamp(int(payload["exp"]), tz=UTC),
        )
