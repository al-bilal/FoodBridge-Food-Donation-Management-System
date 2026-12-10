"""Registration, sign-in, sign-out, the current session and account settings."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status

from foodbridge.api import schemas
from foodbridge.api.dependencies import (
    SESSION_COOKIE,
    ContainerDep,
    CurrentUser,
    clear_session_cookie,
    presenter_for,
    set_session_cookie,
    verify_csrf,
)
from foodbridge.api.routing import SecureRoute
from foodbridge.domain.exceptions import AuthenticationError

router = APIRouter(
    prefix="/api", tags=["account"], route_class=SecureRoute, dependencies=[Depends(verify_csrf)]
)


@router.post(
    "/auth/register", status_code=status.HTTP_201_CREATED, response_model=schemas.SessionOut
)
def register(
    body: schemas.RegisterIn, response: Response, container: ContainerDep
) -> schemas.SessionOut:
    """Create a donor or charity account and sign it in. Administrators cannot register."""
    result = container.auth.register(**body.model_dump())
    set_session_cookie(response, container, result.token)
    return schemas.SessionOut(user=presenter_for(container, result.user).user(result.user))


@router.post("/auth/login", response_model=schemas.SessionOut)
def login(body: schemas.LoginIn, response: Response, container: ContainerDep) -> schemas.SessionOut:
    result = container.auth.login(body.email, body.password)
    set_session_cookie(response, container, result.token)
    return schemas.SessionOut(user=presenter_for(container, result.user).user(result.user))


@router.post("/auth/logout", response_model=schemas.MessageOut)
def logout(response: Response, container: ContainerDep) -> schemas.MessageOut:
    clear_session_cookie(response, container)
    return schemas.MessageOut(message="You have been signed out.")


@router.get("/auth/session", response_model=schemas.SessionOut)
def session(request: Request, response: Response, container: ContainerDep) -> schemas.SessionOut:
    """The signed-in user, or ``{"user": null}``. An invalid cookie is quietly removed."""
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return schemas.SessionOut(user=None)
    try:
        user = container.auth.resolve_session(token)
    except AuthenticationError:
        clear_session_cookie(response, container)
        return schemas.SessionOut(user=None)
    return schemas.SessionOut(user=presenter_for(container, user).user(user))


@router.patch("/account/profile", response_model=schemas.UserOut)
def update_profile(
    body: schemas.ProfileIn, user: CurrentUser, container: ContainerDep
) -> schemas.UserOut:
    updated = container.auth.update_profile(user.id, **body.model_dump(exclude_unset=True))
    return presenter_for(container, updated).user(updated)


@router.post("/account/password", response_model=schemas.SessionOut)
def change_password(
    body: schemas.PasswordChangeIn, response: Response, user: CurrentUser, container: ContainerDep
) -> schemas.SessionOut:
    """Change the password. Every other session ends; this one receives a fresh cookie."""
    result = container.auth.change_password(user.id, body.current_password, body.new_password)
    set_session_cookie(response, container, result.token)
    return schemas.SessionOut(user=presenter_for(container, result.user).user(result.user))
