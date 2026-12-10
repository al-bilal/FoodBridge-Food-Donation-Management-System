"""HTTP API layer: FastAPI routes, request/response schemas and presenters.

This layer only translates between HTTP and the service layer. It holds no
business rules.
"""

from foodbridge.api.app import create_app

__all__ = ["create_app"]
