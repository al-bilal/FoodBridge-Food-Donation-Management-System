"""Registration, sign-in, sessions and account settings."""

from __future__ import annotations

from dataclasses import dataclass

from foodbridge.domain.exceptions import (
    AuthenticationError,
    ConfigurationError,
    NotFoundError,
    PermissionDeniedError,
)
from foodbridge.domain.users import Administrator, User
from foodbridge.security.passwords import PasswordHasher
from foodbridge.security.throttle import LoginThrottle
from foodbridge.security.tokens import TokenService
from foodbridge.services.base import Service
from foodbridge.services.unit_of_work import UnitOfWork


@dataclass(frozen=True, slots=True)
class AuthResult:
    user: User
    token: str


class AuthService(Service):
    def __init__(
        self,
        uow: UnitOfWork,
        hasher: PasswordHasher,
        tokens: TokenService,
        *,
        protected_emails: frozenset[str] = frozenset(),
        throttle: LoginThrottle | None = None,
    ) -> None:
        super().__init__(uow)
        self._hasher = hasher
        self._tokens = tokens
        self._protected_emails = protected_emails
        self._throttle = throttle

    def register(
        self,
        *,
        role: str,
        name: str,
        email: str,
        password: str,
        phone: str = "",
        city: str = "",
        address: str = "",
        donor_type: str | None = None,
        registration_number: str | None = None,
    ) -> AuthResult:
        profile: dict[str, str] = {}
        if donor_type is not None:
            profile["donor_type"] = donor_type
        if registration_number is not None:
            profile["registration_number"] = registration_number
        with self._uow.write() as manager:
            user = manager.register_user(
                role,
                name=name,
                email=email,
                password=password,
                hasher=self._hasher,
                phone=phone,
                city=city,
                address=address,
                **profile,
            )
        return AuthResult(user, self._tokens.issue(user))

    def login(self, email: str, password: str) -> AuthResult:
        key = email.strip().lower()
        if self._throttle is not None:
            self._throttle.check(key)
        try:
            with self._uow.read() as manager:
                user = manager.authenticate(email, password, self._hasher)
        except AuthenticationError:
            if self._throttle is not None:
                self._throttle.record_failure(key)
            raise
        if self._throttle is not None:
            self._throttle.reset(key)
        return AuthResult(user, self._tokens.issue(user))

    def resolve_session(self, token: str) -> User:
        """Turn a session token back into the (current) user, or raise AuthenticationError."""
        claims = self._tokens.verify(token)
        with self._uow.read() as manager:
            try:
                user = manager.get_user(claims.user_id)
            except NotFoundError:
                raise AuthenticationError("Your account no longer exists.") from None
        if user.session_version != claims.session_version or user.role.value != claims.role:
            raise AuthenticationError("Your session has ended. Please sign in again.")
        return user

    def is_protected(self, user: User) -> bool:
        """Demo accounts are shared by everyone trying the demo, so they cannot be changed."""
        return user.email in self._protected_emails

    def change_password(self, user_id: str, current_password: str, new_password: str) -> AuthResult:
        with self._uow.write() as manager:
            user = manager.get_user(user_id)
            self._ensure_editable(user)
            user.change_password(current_password, new_password, self._hasher)
        # A new token, because the change invalidated every older session (including this one).
        return AuthResult(user, self._tokens.issue(user))

    def update_profile(
        self,
        user_id: str,
        *,
        name: str | None = None,
        phone: str | None = None,
        city: str | None = None,
        address: str | None = None,
    ) -> User:
        with self._uow.write() as manager:
            user = manager.get_user(user_id)
            self._ensure_editable(user)
            user.update_profile(name=name, phone=phone, city=city, address=address)
        return user

    def create_administrator(self, *, name: str, email: str, password: str) -> Administrator:
        """Secure administrator creation, used by the CLI. Never exposed over HTTP."""
        with self._uow.write() as manager:
            return manager.create_administrator(
                name=name, email=email, password=password, hasher=self._hasher
            )

    def ensure_administrator(self, *, name: str, email: str, password: str) -> Administrator | None:
        """Create the configured administrator unless that email is already registered."""
        with self._uow.write() as manager:
            existing = manager.find_user_by_email(email)
            if existing is not None:
                if not isinstance(existing, Administrator):
                    raise ConfigurationError(
                        "FOODBRIDGE_ADMIN_EMAIL belongs to a non-administrator account."
                    )
                return None
            return manager.create_administrator(
                name=name, email=email, password=password, hasher=self._hasher
            )

    def _ensure_editable(self, user: User) -> None:
        if self.is_protected(user):
            raise PermissionDeniedError(
                "Demo accounts are shared, so their profile and password cannot be changed. "
                "Register your own account to try this feature."
            )
