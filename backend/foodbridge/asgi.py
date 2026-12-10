"""ASGI entry point: ``uvicorn foodbridge.asgi:app``.

Settings come from environment variables (and a local ``.env`` file in
development). Invalid configuration stops start-up with a clear message, rather
than running with unsafe defaults.
"""

from foodbridge.api.app import create_app

app = create_app()
