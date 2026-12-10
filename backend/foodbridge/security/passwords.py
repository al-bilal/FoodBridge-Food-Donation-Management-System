"""Password hashing with PBKDF2-HMAC-SHA256 (Python standard library only).

Passwords are never stored. Each one gets a fresh random *salt*, and only the
derived key is kept, in a self-describing string::

    pbkdf2_sha256$<iterations>$<salt (base64)>$<hash (base64)>

Because the iteration count is stored with each hash, the default can be raised
later and old hashes still verify. Comparison uses ``hmac.compare_digest`` so the
time taken does not reveal how many characters matched.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from typing import ClassVar


class PasswordHasher:
    """Salted, iterated password hashing (implements the domain's PasswordHashing protocol)."""

    ALGORITHM: ClassVar[str] = "pbkdf2_sha256"
    DEFAULT_ITERATIONS: ClassVar[int] = 600_000  # OWASP 2023 recommendation for PBKDF2-SHA256
    MIN_ITERATIONS: ClassVar[int] = 1_000
    SALT_BYTES: ClassVar[int] = 16

    def __init__(self, iterations: int = DEFAULT_ITERATIONS) -> None:
        if iterations < self.MIN_ITERATIONS:
            raise ValueError(f"iterations must be at least {self.MIN_ITERATIONS}")
        self._iterations = iterations

    @property
    def iterations(self) -> int:
        return self._iterations

    def hash(self, password: str) -> str:
        salt = secrets.token_bytes(self.SALT_BYTES)
        digest = self._derive(password, salt, self._iterations)
        return "$".join(
            [self.ALGORITHM, str(self._iterations), self._encode(salt), self._encode(digest)]
        )

    def verify(self, password: str, encoded: str) -> bool:
        try:
            algorithm, iterations_text, salt_text, digest_text = encoded.split("$")
            iterations = int(iterations_text)
            salt = base64.b64decode(salt_text, validate=True)
            expected = base64.b64decode(digest_text, validate=True)
        except (ValueError, TypeError):
            return False
        if algorithm != self.ALGORITHM or iterations < self.MIN_ITERATIONS:
            return False
        actual = self._derive(password, salt, iterations)
        return hmac.compare_digest(actual, expected)

    def needs_rehash(self, encoded: str) -> bool:
        """True when a stored hash uses fewer iterations than the current setting."""
        try:
            return int(encoded.split("$")[1]) < self._iterations
        except (IndexError, ValueError):
            return True

    @staticmethod
    def _derive(password: str, salt: bytes, iterations: int) -> bytes:
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)

    @staticmethod
    def _encode(raw: bytes) -> str:
        return base64.b64encode(raw).decode("ascii")
