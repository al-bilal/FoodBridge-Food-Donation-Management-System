"""A route class that adds security headers to every API response.

FastAPI lets a router choose the class used for its routes. Overriding
``get_route_handler`` (and calling ``super()``) wraps each endpoint, so headers are
added without app-wide middleware. Keeping the app free of middleware lets a host
such as Vercel serve the built frontend straight from its CDN.
"""

from __future__ import annotations

from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import Request, Response
from fastapi.routing import APIRoute

from foodbridge.api.errors import API_HEADERS


class SecureRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def secure_handler(request: Request) -> Response:
            response = await handler(request)
            for name, value in API_HEADERS.items():
                response.headers.setdefault(name, value)
            return response

        return secure_handler
