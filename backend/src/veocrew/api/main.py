"""ASGI entrypoint: ``uvicorn veocrew.api.main:app``.

Loads ``.env`` before building the app so the default bus/launcher resolve
their configuration. Kept separate from :mod:`veocrew.api.app` so importing
the app factory in tests never touches the real environment.
"""

from __future__ import annotations

from veocrew.api.app import create_app
from veocrew.common.bootstrap import load_environment

load_environment()
app = create_app()
