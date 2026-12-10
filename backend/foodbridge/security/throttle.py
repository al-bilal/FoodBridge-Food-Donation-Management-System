"""Best-effort protection against password guessing."""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from collections.abc import Callable
from typing import ClassVar

from foodbridge.domain.exceptions import TooManyAttemptsError


class LoginThrottle:
    """Counts failed sign-ins per email address in a sliding time window.

    After ``max_failures`` failures within ``window_seconds``, further attempts for
    that address are refused until the oldest failure leaves the window.

    The counters live in memory. A host that runs several instances (such as a
    serverless platform) keeps one set of counters per instance, so this slows
    guessing down rather than giving a hard global limit. The slow PBKDF2 hashing
    adds a second, per-attempt cost.
    """

    MAX_TRACKED_KEYS: ClassVar[int] = 10_000

    def __init__(
        self,
        max_failures: int = 8,
        window_seconds: float = 15 * 60,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if max_failures < 1 or window_seconds <= 0:
            raise ValueError("max_failures and window_seconds must be positive.")
        self._max_failures = max_failures
        self._window = window_seconds
        self._clock = clock
        self._failures: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        """Raise :class:`TooManyAttemptsError` if ``key`` is currently locked out."""
        with self._lock:
            attempts = self._recent(key)
            if len(attempts) < self._max_failures:
                return
            retry_after = max(1, math.ceil(attempts[0] + self._window - self._clock()))
        minutes = math.ceil(retry_after / 60)
        raise TooManyAttemptsError(
            f"Too many failed sign-in attempts. Please wait {minutes} "
            f"minute{'s' if minutes != 1 else ''} and try again.",
            retry_after_seconds=retry_after,
        )

    def record_failure(self, key: str) -> None:
        with self._lock:
            if key not in self._failures and len(self._failures) >= self.MAX_TRACKED_KEYS:
                self._forget_stale()
            self._failures.setdefault(key, deque()).append(self._clock())

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def _recent(self, key: str) -> deque[float]:
        attempts = self._failures.get(key, deque())
        cutoff = self._clock() - self._window
        while attempts and attempts[0] <= cutoff:
            attempts.popleft()
        if not attempts:
            self._failures.pop(key, None)
        return attempts

    def _forget_stale(self) -> None:
        for key in list(self._failures):
            self._recent(key)
        if len(self._failures) >= self.MAX_TRACKED_KEYS:
            # Still full of active keys: drop the half whose last failure is oldest.
            by_age = sorted(self._failures, key=lambda k: self._failures[k][-1])
            for key in by_age[: len(by_age) // 2]:
                del self._failures[key]
