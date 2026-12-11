"""A route class that adds security headers to every API response.

FastAPI lets a router choose the class used for its routes. Overriding
``get_route_handler`` (and calling ``super()``) wraps each endpoint, so headers are
added without app-wide middleware. That matters on Vercel, where the app has no
middleware so the CDN can serve the built frontend. Site-wide headers for other
hosts are in ``foodbridge.api.security_headers``.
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
