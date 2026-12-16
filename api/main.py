"""FastAPI application: POST /check and friends (M6).

Run locally with:  uv run uvicorn api.main:app --reload

Newsroom analogy: the front desk. It counts visitors at the door (rate
limit), fetches archive copies of pasted links, lets only a few drafts onto
the desk at once (the models are CPU-bound), keeps the petty-cash ledger
(daily LLM budget), files the finished memo (saved checks) and hands back a
reference number for sharing.

Endpoints are plain `def` (not `async def`): the work is CPU-bound model
inference and blocking I/O, so FastAPI runs each request in its thread pool
instead of blocking the event loop.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from api.backends import Backends, connect
from api.schemas import CheckRequest, CheckResponse, Ready, SavedCheck, SourceIn
from groundcheck import __version__
from groundcheck.claims.base import ClaimExtractor
from groundcheck.claims.rule_based import RuleBasedExtractor
from groundcheck.config import Settings, get_settings
from groundcheck.fetch import Fetcher
from groundcheck.llm.base import LLMClient
from groundcheck.llm.budget import BudgetedClient
from groundcheck.pipeline import Checker, SourceInput
from groundcheck.schemas import Source
from groundcheck.verifiers.base import Verifier

log = logging.getLogger("groundcheck.api")
RATE_WINDOW_SECONDS = 60


@dataclass
class Services:
    """Everything a request needs, built once per process (or by a test)."""

    settings: Settings
    backends: Backends
    # Free verifier shared by all requests (models loaded once).
    verifier_factory: Callable[[], Verifier]
    fetcher: Fetcher
    # Builds a paid client; only called when settings.llm_enabled.
    llm_factory: Callable[[Settings], LLMClient] | None = None
    _verifier: Verifier | None = field(default=None, init=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False)
    _slots: threading.BoundedSemaphore | None = field(default=None, init=False)

    @property
    def verifier(self) -> Verifier:
        # Loaded lazily and once: the first request (or the warm-up at start)
        # pays the model load; later requests reuse it.
        if self._verifier is None:
            with self._lock:
                if self._verifier is None:
                    self._verifier = self.verifier_factory()
        return self._verifier

    @property
    def slots(self) -> threading.BoundedSemaphore:
        if self._slots is None:
            self._slots = threading.BoundedSemaphore(self.settings.max_concurrent_checks)
        return self._slots


def default_services(settings: Settings) -> Services:
    from groundcheck.verifiers.factory import make_llm_client, make_verifier

    return Services(
        settings=settings,
        backends=connect(settings),
        verifier_factory=lambda: make_verifier("nli", settings),
        fetcher=Fetcher(),
        llm_factory=make_llm_client,
    )


def create_app(services: Services | None = None) -> FastAPI:
    holder: dict[str, Services] = {}

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> Any:
        holder["s"] = services or default_services(get_settings())
        yield

    app = FastAPI(
        title="GroundCheck API",
        version=__version__,
        description=(
            "Checks whether the claims in an AI answer are supported by its sources. "
            "It does not decide what is true."
        ),
        lifespan=lifespan,
    )
    settings = services.settings if services else get_settings()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    def svc() -> Services:
        return holder["s"]

    class Health(BaseModel):
        status: str
        version: str
        demo_mode: bool

    @app.get("/health", response_model=Health)
    def health() -> Health:
        """Liveness: the process is up. Touches no database or model on purpose."""
        return Health(status="ok", version=__version__, demo_mode=get_settings().demo_mode)

    @app.get("/ready", response_model=Ready)
    def ready() -> Ready:
        """Readiness: loads the verifier if needed and reports what is in use."""
        s = svc()
        status = s.backends.status
        degraded = any(v.startswith("memory") for v in status.values())
        return Ready(
            status="degraded" if degraded else "ok",
            redis=status["redis"],
            postgres=status["postgres"],
            verifier=f"{s.verifier.name} v{s.verifier.version}",
            llm_enabled=s.settings.llm_enabled,
            demo_mode=s.settings.demo_mode,
            spent_today_usd=round(_safe_spent(s), 4),
            daily_budget_usd=s.settings.daily_budget_usd,
        )

    @app.post("/check", response_model=CheckResponse)
    def check(body: CheckRequest, request: Request, response: Response) -> CheckResponse:
        s = svc()
        _rate_limit(s, _client_key(request, s.settings), response)
        inputs = _load_sources(s.fetcher, body.sources)
        if not s.slots.acquire(timeout=s.settings.queue_timeout_seconds):
            raise HTTPException(503, "busy: too many checks running, try again shortly",
                                headers={"Retry-After": "10"})  # fmt: skip
        try:
            checker, budget = _build_checker(s)
            try:
                report = checker.check(body.answer, inputs)
            finally:
                if budget is not None:  # record spend even if the check failed
                    _safe_add_spend(s, budget.spent)
        finally:
            s.slots.release()
        check_id = None
        try:
            check_id = s.backends.store.save(body.answer, report.model_dump(mode="json"))
        except Exception:  # noqa: BLE001 - a failed save must not lose the result
            log.exception("could not save check")
        # One line per check, with numbers only: no user text in the logs.
        log.info(
            "check id=%s claims=%d sources=%d seconds=%.2f cache=%d/%d cost=%.5f",
            check_id, report.summary.n_claims, len(inputs), report.meta.seconds,
            report.meta.cache_hits, report.meta.cache_hits + report.meta.cache_misses,
            report.meta.cost_usd,
        )  # fmt: skip
        return CheckResponse(id=check_id, report=report)

    @app.get("/checks/{check_id}", response_model=SavedCheck)
    def get_check(check_id: str) -> SavedCheck:
        if not (len(check_id) == 32 and all(c in "0123456789abcdef" for c in check_id)):
            raise HTTPException(404, "no such check")
        saved = svc().backends.store.get(check_id)
        if saved is None:
            raise HTTPException(404, "no such check (it may have expired)")
        return SavedCheck(**saved)

    return app


def _client_key(request: Request, settings: Settings) -> str:
    if settings.trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            # The left-most address is the original client, as reported by
            # our own proxy (which is why the header must only be trusted
            # behind one).
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _rate_limit(s: Services, key: str, response: Response) -> None:
    limit = s.settings.rate_limit_per_minute
    try:
        allowed, retry = s.backends.rate_limiter.hit(key, limit, RATE_WINDOW_SECONDS)
    except Exception:  # noqa: BLE001 - a broken counter must not block every user
        log.exception("rate limiter failed; allowing the request")
        return
    if not allowed:
        raise HTTPException(429, f"rate limit: {limit} checks per minute",
                            headers={"Retry-After": str(retry)})  # fmt: skip
    response.headers["X-RateLimit-Limit"] = str(limit)


def _load_sources(fetcher: Fetcher, sources: list[SourceIn]) -> list[SourceInput]:
    """Source i gets id str(i), counting from 1, to match "[i]" in the answer."""

    def load(item: tuple[int, SourceIn]) -> SourceInput:
        i, src = item
        url = str(src.url) if src.url else None
        if src.text and src.text.strip():
            return SourceInput(Source(id=str(i), text=src.text, url=url, title=src.title))
        assert url is not None  # guaranteed by SourceIn's validator
        fetched = fetcher.fetch(url)
        return SourceInput(
            Source(id=str(i), text=fetched.text, url=url, title=src.title or fetched.title),
            fetch_error=fetched.error,
        )

    # Pages are fetched in parallel; the fetcher spaces out requests to one host.
    with ThreadPoolExecutor(max_workers=len(sources)) as pool:
        return list(pool.map(load, enumerate(sources, start=1)))


def _build_checker(s: Services) -> tuple[Checker, BudgetedClient | None]:
    """Free pipeline by default; LLM extractor + cascade only when paid calls
    are allowed and today's budget is not used up."""
    budget = None
    extractor: ClaimExtractor = RuleBasedExtractor()
    verifier = s.verifier
    remaining = s.settings.daily_budget_usd - _safe_spent(s)
    if s.settings.llm_enabled and s.llm_factory is not None and remaining > 0:
        from groundcheck.claims.llm_extractor import LLMClaimExtractor
        from groundcheck.verifiers.cascade import CascadeVerifier
        from groundcheck.verifiers.factory import ESCALATE_BELOW
        from groundcheck.verifiers.llm_judge import LLMJudgeVerifier

        # One budgeted client per request, capped at what is left today.
        # Concurrent requests can together overshoot by up to one request's
        # spend each; acceptable for a small daily cap (ADR 0032).
        budget = BudgetedClient(s.llm_factory(s.settings), remaining)
        extractor = LLMClaimExtractor(budget)
        selector = getattr(verifier, "selector", None)
        if selector is not None:
            judge = LLMJudgeVerifier(budget, selector)
            verifier = CascadeVerifier(verifier, judge, ESCALATE_BELOW)
    return Checker(extractor, verifier, cache=_CacheWithTTL(s.backends, s.settings)), budget


class _CacheWithTTL:
    """Applies the configured TTL whatever the caller asks for."""

    def __init__(self, backends: Backends, settings: Settings) -> None:
        self.inner = backends.cache
        self.ttl = settings.cache_ttl_seconds

    def get(self, key: str) -> bytes | None:
        return self.inner.get(key)

    def set(self, key: str, value: bytes, ttl_seconds: int) -> None:
        self.inner.set(key, value, self.ttl)


def _safe_spent(s: Services) -> float:
    try:
        return s.backends.spend.spent_today()
    except Exception:  # noqa: BLE001
        # If the ledger cannot be read, assume the budget is used up: fail closed on money.
        return s.settings.daily_budget_usd


def _safe_add_spend(s: Services, amount: float) -> None:
    try:
        s.backends.spend.add(amount)
    except Exception:  # noqa: BLE001
        log.exception("could not record spend of $%.5f", amount)


app = create_app()
