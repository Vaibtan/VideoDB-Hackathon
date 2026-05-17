"""Process bootstrap: load ``.env`` into the environment.

Kept separate from :mod:`veocrew.common.config` so that ``Settings`` only ever
reads the real process environment (hermetic tests), while real entrypoints
(worker, API) explicitly opt into ``.env`` loading by calling
:func:`load_environment` before reading settings.
"""

from __future__ import annotations

from dotenv import load_dotenv


def load_environment() -> None:
    """Load ``backend/.env`` into ``os.environ`` (no-op if absent).

    Entrypoints run from the ``backend/`` directory (see ``tasks.ps1``), so the
    relative path matches the videodb skill's expected convention.
    """
    load_dotenv(".env")
