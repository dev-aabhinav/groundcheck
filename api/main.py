"""FastAPI application entry point.

Run locally with:  uv run uvicorn api.main:app --reload
M0 only exposes a health check; POST /check arrives in M6.
"""

from fastapi import FastAPI
from pydantic import BaseModel

from groundcheck import __version__
from groundcheck.config import get_settings

app = FastAPI(
    title="GroundCheck API",
    version=__version__,
    description="Checks whether the claims in an AI answer are supported by its sources.",
)


class Health(BaseModel):
    status: str
    version: str
    demo_mode: bool


@app.get("/health", response_model=Health)
def health() -> Health:
    """Liveness check used by Docker Compose, the hosting platform and CI.

    It deliberately touches no database or model, so it answers even while
    those are down: it says "the process is up", nothing more.
    """
    settings = get_settings()
    return Health(status="ok", version=__version__, demo_mode=settings.demo_mode)
