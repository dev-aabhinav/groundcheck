"""Runtime settings, read from environment variables (and an optional .env file).

Every setting has the prefix GROUNDCHECK_, e.g. GROUNDCHECK_DEMO_MODE=true.
Secrets such as the LLM API key are only ever read from the environment;
they are never written in code or committed (see .env.example).
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="GROUNDCHECK_",
        env_file=".env",
        extra="ignore",  # other tools' variables in .env must not crash startup
    )

    env: Literal["dev", "test", "prod"] = "dev"

    # SecretStr hides the value in repr() and logs ("**********"), so printing
    # the settings object can never leak the key.
    llm_api_key: SecretStr | None = None
    # Model id for the claim extractor and LLM judge; must have a price in
    # groundcheck/llm/pricing.py. Proposed default: see ADR 0013.
    llm_model: str = "claude-haiku-5-5"

    # Where downloaded model files (pinned ONNX exports, ~300 MB) are cached.
    # Git-ignored; a Docker image can bake them in at build time (M9).
    model_dir: Path = Path("models")

    database_url: str = "postgresql://groundcheck:groundcheck@localhost:5432/groundcheck"
    redis_url: str = "redis://localhost:6379/0"

    # Cost controls. gt=0 rejects zero or negative values at startup, not at
    # the first request.
    daily_budget_usd: float = Field(default=1.0, gt=0)
    rate_limit_per_minute: int = Field(default=10, gt=0)

    # Safe default: with no explicit opt-out, the app never calls a paid API.
    # The free local pipeline (rules + NLI) still runs on user input.
    demo_mode: bool = True

    # API limits (M6). Each check runs CPU-bound models, so only a few run at
    # once; the rest wait up to queue_timeout_seconds, then get HTTP 503.
    max_concurrent_checks: int = Field(default=2, gt=0)
    queue_timeout_seconds: float = Field(default=30.0, gt=0)
    # Behind a reverse proxy the client address is in X-Forwarded-For. Only
    # trust that header when a proxy we control sets it, or anyone could
    # dodge the rate limit by sending a fake one.
    trust_proxy_headers: bool = False
    # Saved checks are deleted after this many days (they contain user text).
    check_retention_days: int = Field(default=30, gt=0)
    cache_ttl_seconds: int = Field(default=7 * 24 * 3600, gt=0)
    # Browser origins allowed to call the API (the web app, M7). JSON list in
    # the environment, e.g. GROUNDCHECK_CORS_ORIGINS='["https://example.org"]'.
    cors_origins: list[str] = ["http://localhost:3000"]

    @property
    def llm_enabled(self) -> bool:
        """LLM features run only with a key and with demo mode off."""
        return self.llm_api_key is not None and not self.demo_mode


@lru_cache
def get_settings() -> Settings:
    """Build Settings once per process and reuse it.

    lru_cache on a no-argument function is a simple singleton. Tests call
    get_settings.cache_clear() after changing environment variables.
    """
    return Settings()
