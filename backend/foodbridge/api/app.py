"""The FastAPI application factory."""

from __future__ import annotations

from typing import NoReturn

from fastapi import APIRouter, FastAPI

from foodbridge import __version__
from foodbridge.api.errors import install_error_handlers
from foodbridge.api.routes import admin, auth, charity, dashboard, donor, public
from foodbridge.api.security_headers import SecurityHeadersMiddleware
from foodbridge.config import Settings
from foodbridge.container import ServiceContainer
from foodbridge.domain.exceptions import NotFoundError

DESCRIPTION = """
FoodBridge connects food donors with charities. Donors list surplus food,
charities request what they need, and administrators approve, reject and
complete requests.

Signing in sets an HTTP-only session cookie. Every request that changes data
must also send the header `X-FoodBridge-Client: web`.
"""

_unknown = APIRouter()


@_unknown.api_route(
    "/api/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    include_in_schema=False,
    response_model=None,
)
def unknown_endpoint(path: str) -> NoReturn:
    """JSON 404 for unknown API paths (instead of falling through to the frontend)."""
    raise NotFoundError(f"There is no API endpoint at /api/{path}.")


def create_app(
    settings: Settings | None = None, *, container: ServiceContainer | None = None
) -> FastAPI:
    """Build the application. Tests pass their own container (in-memory storage, fixed clock)."""
    if container is None:
        container = ServiceContainer(settings if settings is not None else Settings.from_env())
    app = FastAPI(
        title="FoodBridge API",
        version=__version__,
        description=DESCRIPTION,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.container = container
    install_error_handlers(app)
    if not container.settings.on_vercel:  # on Vercel the CDN adds them
        app.add_middleware(SecurityHeadersMiddleware, https_only=container.settings.is_production)
    for module in (public, auth, dashboard, donor, charity, admin):
        app.include_router(module.router)
    app.include_router(_unknown)

    # The built React app (frontend/dist). Unknown page paths get index.html so the
    # client-side router can handle them; missing asset files still return 404.
    dist = container.settings.frontend_dist
    if (dist / "index.html").is_file():
        app.frontend("/", directory=dist, fallback="index.html")
    return app
