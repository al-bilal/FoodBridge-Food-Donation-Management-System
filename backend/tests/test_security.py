"""Password hashing, signed session tokens and sign-in throttling."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt
import pytest

from foodbridge.domain import AuthenticationError
from foodbridge.domain.exceptions import TooManyAttemptsError
from foodbridge.security import LoginThrottle, PasswordHasher, TokenService
from tests.conftest import Factory

SECRET = "a-very-long-and-random-signing-secret-0123456789"


class TestPasswordHasher:
    def test_hash_is_salted_and_verifiable(self, hasher: PasswordHasher) -> None:
        first, second = hasher.hash("Secret123"), hasher.hash("Secret123")
        assert first != second  # a fresh random salt every time
        assert first.startswith("pbkdf2_sha256$1000$")
        assert hasher.verify("Secret123", first)
        assert not hasher.verify("secret123", first)

    @pytest.mark.parametrize(
        "encoded",
        ["", "plain-text", "md5$1000$abc$def", "pbkdf2_sha256$ten$abc$def", "pbkdf2_sha256$10$a$b"],
    )
    def test_malformed_hashes_never_verify(self, hasher: PasswordHasher, encoded: str) -> None:
        assert not hasher.verify("anything", encoded)

    def test_needs_rehash_when_iterations_increase(self) -> None:
        old = PasswordHasher(iterations=1_000).hash("Secret123")
        assert PasswordHasher(iterations=2_000).needs_rehash(old)
        assert not PasswordHasher(iterations=1_000).needs_rehash(old)

    def test_iterations_have_a_floor(self) -> None:
        with pytest.raises(ValueError, match="at least"):
            PasswordHasher(iterations=10)

    def test_default_cost_follows_current_guidance(self) -> None:
        assert PasswordHasher.DEFAULT_ITERATIONS >= 600_000


class TestTokens:
    def test_issue_and_verify(self, make: Factory) -> None:
        donor = make.donor()
        tokens = TokenService(SECRET, timedelta(hours=2))
        claims = tokens.verify(tokens.issue(donor))
        assert (claims.user_id, claims.role, claims.session_version) == (donor.id, "donor", 1)
        assert claims.expires_at > datetime.now(UTC)

    def test_expired_tokens_are_refused(self, make: Factory) -> None:
        tokens = TokenService(SECRET, timedelta(hours=1))
        token = tokens.issue(make.donor(), now=datetime.now(UTC) - timedelta(hours=2))
        with pytest.raises(AuthenticationError, match="expired"):
            tokens.verify(token)

    def test_tokens_signed_with_another_secret_are_refused(self, make: Factory) -> None:
        token = TokenService("another-secret-that-is-also-long-enough!!").issue(make.donor())
        with pytest.raises(AuthenticationError, match="not valid"):
            TokenService(SECRET).verify(token)

    def test_tampered_tokens_are_refused(self, make: Factory) -> None:
        tokens = TokenService(SECRET)
        token = tokens.issue(make.donor())
        header, payload, signature = token.split(".")
        forged = jwt.encode(
            {"sub": "ADM-1", "role": "administrator"}, "attacker-guess-" * 3, algorithm="HS256"
        )
        with pytest.raises(AuthenticationError):
            tokens.verify(f"{header}.{forged.split('.')[1]}.{signature}")

    def test_unsigned_tokens_are_refused(self, make: Factory) -> None:
        donor = make.donor()
        unsigned = jwt.encode(
            {"sub": donor.id, "role": "administrator", "sv": 1, "iss": "foodbridge",
             "iat": datetime.now(UTC), "exp": datetime.now(UTC) + timedelta(hours=1)},
            key=None,
            algorithm="none",
        )  # fmt: skip
        with pytest.raises(AuthenticationError):
            TokenService(SECRET).verify(unsigned)

    def test_short_secrets_are_rejected(self) -> None:
        with pytest.raises(ValueError, match="32"):
            TokenService("short")


class TestLoginThrottle:
    def test_locks_after_repeated_failures_and_unlocks_later(self) -> None:
        now = [1_000.0]
        throttle = LoginThrottle(max_failures=3, window_seconds=60, clock=lambda: now[0])
        for _ in range(3):
            throttle.check("user@example.com")
            throttle.record_failure("user@example.com")
        with pytest.raises(TooManyAttemptsError) as error:
            throttle.check("user@example.com")
        assert 1 <= error.value.retry_after_seconds <= 60
        throttle.check("other@example.com")  # other accounts are unaffected
        now[0] += 61
        throttle.check("user@example.com")

    def test_success_resets_the_counter(self) -> None:
        throttle = LoginThrottle(max_failures=2, window_seconds=60, clock=lambda: 0.0)
        throttle.record_failure("a@example.com")
        throttle.reset("a@example.com")
        throttle.record_failure("a@example.com")
        throttle.check("a@example.com")

    def test_memory_use_is_bounded(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(LoginThrottle, "MAX_TRACKED_KEYS", 10)
        throttle = LoginThrottle(clock=lambda: 0.0)
        for index in range(25):
            throttle.record_failure(f"user{index}@example.com")
        assert len(throttle._failures) <= 10

    def test_invalid_configuration(self) -> None:
        with pytest.raises(ValueError, match="positive"):
            LoginThrottle(max_failures=0)
