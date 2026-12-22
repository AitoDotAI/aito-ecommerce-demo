"""The 502 a route answers when Aito fails.

An `AitoError` message carries what Aito answered: up to 500 characters of its
response body, which can name tables, fields and query details. A developer
running the app wants that in the response. A public deployment
(`PUBLIC_DEMO=1`) answers a fixed message instead and writes the detail to the
server log, where the operator reads it.
"""

from __future__ import annotations

import logging
import os

from fastapi.responses import JSONResponse

from src.aito_client import AitoError

logger = logging.getLogger(__name__)

PUBLIC_MESSAGE = "The prediction service failed. The details are in the server log."


def _public_demo() -> bool:
    # Read per call, not at import: the routers are imported once, and tests switch the mode.
    return os.environ.get("PUBLIC_DEMO", "").lower() in ("1", "true", "yes")


def aito_error_response(exc: AitoError) -> JSONResponse:
    """502 for an Aito failure: Aito's words for a developer, a fixed message for the public."""
    if not _public_demo():
        return JSONResponse(status_code=502, content={"error": str(exc), "status_code": exc.status_code})
    logger.warning("Answered 502 for an Aito failure (HTTP %s): %s", exc.status_code, exc)
    return JSONResponse(status_code=502, content={"error": PUBLIC_MESSAGE, "status_code": exc.status_code})
