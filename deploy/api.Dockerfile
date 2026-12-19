# Container image for the GroundCheck API.
# Two stages: "build" installs dependencies with uv; "runtime" copies only the
# finished virtual environment, so the final image has no build tools in it.

FROM python:3.12-slim AS build
# Install uv from PyPI, pinned to the minor version used to write uv.lock.
RUN pip install --no-cache-dir "uv>=0.11,<0.12"
WORKDIR /app
# Compile .py to .pyc at build time (faster start) and copy files instead of
# hard-linking, because the cache and the venv sit on different layers.
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

# Dependencies first, project code second: Docker caches each layer, so a code
# change re-runs only the cheap second step, not the dependency download.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY README.md ./
COPY groundcheck ./groundcheck
COPY api ./api
RUN uv sync --frozen --no-dev
# Bake the default models into the image (api/prefetch_models.py): no download
# at container start, and the build fails if a model file is broken.
ENV GROUNDCHECK_MODEL_DIR=/app/models
RUN /app/.venv/bin/python -m api.prefetch_models

FROM python:3.12-slim AS runtime
WORKDIR /app
# Run as an unprivileged user: if the app is ever compromised, it is not root.
RUN useradd --create-home --uid 1000 app
COPY --from=build --chown=app:app /app /app
USER app
# HF_HUB_OFFLINE: models come only from the baked-in cache, never the network.
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 \
    GROUNDCHECK_MODEL_DIR=/app/models HF_HUB_OFFLINE=1
EXPOSE 8000
# The healthcheck uses Python itself, because slim images have no curl.
HEALTHCHECK --interval=30s --timeout=3s --start-period=30s \
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://localhost:%s/health' % os.environ.get('PORT', '8000'))"
# Hosting platforms tell the app which port to listen on in $PORT; 8000 locally.
# "sh -c" expands ${PORT}; exec makes uvicorn PID 1, so it gets stop signals directly.
CMD ["sh", "-c", "exec uvicorn api.main:app --host 0.0.0.0 --port \"${PORT:-8000}\""]
