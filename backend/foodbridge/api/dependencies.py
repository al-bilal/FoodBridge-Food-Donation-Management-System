"""FastAPI dependencies: the service container, the signed-in user, roles and CSRF."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request, Response

from foodbridge.api.presenters import Presenter
from foodbridge.container import ServiceContainer
from foodbridge.domain.enums import Role
from foodbridge.domain.exceptions import AuthenticationError, PermissionDeniedError
from foodbridge.domain.users import Administrator, Charity, Donor, User

SESSION_COOKIE = "foodbridge_session"
CSRF_HEADER = "X-FoodBridge-Client"
CSRF_VALUE = "web"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def get_container(request: Request) -> ServiceContainer:
    container: ServiceContainer = request.app.state.container
    container.bootstrap()  # runs once; later calls return immediately
    return container


ContainerDep = Annotated[ServiceContainer, Depends(get_container)]


def verify_csrf(request: Request) -> None:
    """Block cross-site form posts and scripted requests from other websites.

    State-changing requests must carry a custom header. Browsers only let a page
    add custom headers to same-origin requests (or after a CORS pre-flight, which
    this API never grants), so another site cannot forge one. ``Sec-Fetch-Site``
    adds a second check in modern browsers.
    """
    if request.method in SAFE_METHODS:
        return
    if request.headers.get(CSRF_HEADER) != CSRF_VALUE:
        raise PermissionDeniedError("This request did not come from the FoodBridge app.")
    if request.headers.get("Sec-Fetch-Site", "same-origin") not in {"same-origin", "none"}:
        raise PermissionDeniedError("Cross-site requests are not allowed.")


def set_session_cookie(response: Response, container: ServiceContainer, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(container.tokens.lifetime.total_seconds()),
        httponly=True,
        secure=container.settings.cookie_secure,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response, container: ServiceContainer) -> None:
    response.delete_cookie(
        SESSION_COOKIE,
        httponly=True,
        secure=container.settings.cookie_secure,
        samesite="lax",
        path="/",
    )


def current_user(request: Request, container: ContainerDep) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise AuthenticationError("Please sign in to continue.")
    return container.auth.resolve_session(token)


def optional_user(request: Request, container: ContainerDep) -> User | None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    try:
        return container.auth.resolve_session(token)
    except AuthenticationError:
        return None


CurrentUser = Annotated[User, Depends(current_user)]
OptionalUser = Annotated[User | None, Depends(optional_user)]


def require_role(*roles: Role) -> Callable[[User], User]:
    """Dependency factory: only users with one of ``roles`` may continue."""
    allowed = frozenset(roles)
    names = " or ".join(role.label.lower() for role in roles)

    def dependency(user: CurrentUser) -> User:
        if user.role not in allowed:
            raise PermissionDeniedError(f"This page is only available to {names} accounts.")
        return user

    return dependency


def _donor(user: Annotated[User, Depends(require_role(Role.DONOR))]) -> Donor:
    assert isinstance(user, Donor)
    return user


def _charity(user: Annotated[User, Depends(require_role(Role.CHARITY))]) -> Charity:
    assert isinstance(user, Charity)
    return user


def _admin(user: Annotated[User, Depends(require_role(Role.ADMINISTRATOR))]) -> Administrator:
    assert isinstance(user, Administrator)
    return user


DonorUser = Annotated[Donor, Depends(_donor)]
CharityUser = Annotated[Charity, Depends(_charity)]
AdminUser = Annotated[Administrator, Depends(_admin)]


def presenter_for(container: ServiceContainer, viewer: User | None) -> Presenter:
    """A presenter for this viewer, using the application's current date."""
    return Presenter(viewer, container.clock.today(), container.protected_emails)
