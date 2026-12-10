"""Vercel entry point (see ``[tool.vercel]`` in pyproject.toml).

Vercel imports this file from the project root, so the ``backend`` folder is
added to the import path before the application package is loaded.
"""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from foodbridge.asgi import app  # noqa: E402

__all__ = ["app"]
