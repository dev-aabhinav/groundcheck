"""Storage the API depends on, each with an in-memory fallback (ADR 0032).

Newsroom analogy: the card index (cache), the door counter (rate limit), the
petty-cash ledger (daily spend) and the filing cabinet (saved checks). In
production they live in Redis and Postgres so every API worker shares them.
If one of those services is down at start-up, the API still answers, using
a per-process substitute, and /ready says so.

Each backend is a small Protocol, so the API code never knows which one it
has, and tests use the in-memory versions without starting any server.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import threading
import time
import uuid
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from groundcheck.config import Settings
from groundcheck.verifiers.cache import Cache, MemoryCache

log = logging.getLogger("groundcheck.api")


# --- Rate limiting ------------------------------------------------------------


class RateLimiter(Protocol):
    def hit(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        """Count one request; return (allowed, seconds until the window resets)."""
        ...


def _window(now: float, window_seconds: int) -> tuple[int, int]:
    """Fixed-window index and seconds left in it."""
    index = int(now // window_seconds)
    return index, max(1, int((index + 1) * window_seconds - now))


class MemoryRateLimiter:
    """Fixed window per key, in this process only."""

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self.clock = clock
        self._counts: dict[tuple[str, int], int] = {}
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        index, retry = _window(self.clock(), window_seconds)
        with self._lock:
            # Forget old windows so the dict cannot grow forever.
            for old in [k for k in self._counts if k[1] < index]:
                del self._counts[old]
            count = self._counts.get((key, index), 0) + 1
            self._counts[(key, index)] = count
        return count <= limit, retry


class RedisRateLimiter:
    """Fixed window per key in Redis: INCR, and set an expiry on first use.

    A fixed window lets a client send up to 2x the limit across a window
    boundary; a sliding window would prevent that at more cost. For a demo's
    abuse protection, fixed is enough (ADR 0032).
    """

    def __init__(self, client: Any, clock: Callable[[], float] = time.time) -> None:
        self.client = client
        self.clock = clock

    def hit(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        index, retry = _window(self.clock(), window_seconds)
        redis_key = f"rl:{key}:{index}"
        pipe = self.client.pipeline()  # one round trip for both commands
        pipe.incr(redis_key)
        pipe.expire(redis_key, window_seconds + 1)
        count, _ = pipe.execute()
        return int(count) <= limit, retry


# --- Daily spend ----------------------------------------------------------------


class SpendLedger(Protocol):
    def spent_today(self) -> float: ...

    def add(self, amount_usd: float) -> None: ...


def _today() -> str:
    return dt.datetime.now(dt.UTC).strftime("%Y-%m-%d")  # budgets reset at 00:00 UTC


class MemorySpendLedger:
    def __init__(self, today: Callable[[], str] = _today) -> None:
        self.today = today
        self._spent: dict[str, float] = {}
        self._lock = threading.Lock()

    def spent_today(self) -> float:
        return self._spent.get(self.today(), 0.0)

    def add(self, amount_usd: float) -> None:
        with self._lock:
            day = self.today()
            self._spent = {day: self._spent.get(day, 0.0) + amount_usd}


class RedisSpendLedger:
    """INCRBYFLOAT on one key per UTC day, shared by every API worker."""

    def __init__(self, client: Any, today: Callable[[], str] = _today) -> None:
        self.client = client
        self.today = today

    def spent_today(self) -> float:
        value = self.client.get(f"spend:{self.today()}")
        return float(value) if value is not None else 0.0

    def add(self, amount_usd: float) -> None:
        if amount_usd <= 0:
            return
        key = f"spend:{self.today()}"
        pipe = self.client.pipeline()
        pipe.incrbyfloat(key, amount_usd)
        pipe.expire(key, 3 * 24 * 3600)  # keep a few days for the runbook, then forget
        pipe.execute()


class RedisCache:
    """The verdict cache (groundcheck.verifiers.cache.Cache) on Redis."""

    def __init__(self, client: Any) -> None:
        self.client = client

    def get(self, key: str) -> bytes | None:
        value = self.client.get(key)
        return bytes(value) if value is not None else None

    def set(self, key: str, value: bytes, ttl_seconds: int) -> None:
        self.client.set(key, value, ex=ttl_seconds)


# --- Saved checks ----------------------------------------------------------------


class CheckStore(Protocol):
    def save(self, answer: str, report: dict[str, Any]) -> str: ...

    def get(self, check_id: str) -> dict[str, Any] | None: ...

    def delete_older_than(self, days: int) -> int: ...


class MemoryCheckStore:
    """Bounded dict: the newest 1,000 checks, lost on restart."""

    def __init__(self, max_items: int = 1000) -> None:
        self.max_items = max_items
        self._items: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._lock = threading.Lock()

    def save(self, answer: str, report: dict[str, Any]) -> str:
        check_id = uuid.uuid4().hex  # random, so share links cannot be guessed
        record = {
            "id": check_id,
            "created_at": dt.datetime.now(dt.UTC).isoformat(),
            "answer": answer,
            "report": report,
        }
        with self._lock:
            self._items[check_id] = record
            while len(self._items) > self.max_items:
                self._items.popitem(last=False)
        return check_id

    def get(self, check_id: str) -> dict[str, Any] | None:
        return self._items.get(check_id)

    def delete_older_than(self, days: int) -> int:
        cutoff = dt.datetime.now(dt.UTC) - dt.timedelta(days=days)
        with self._lock:
            old = [
                k
                for k, v in self._items.items()
                if dt.datetime.fromisoformat(v["created_at"]) < cutoff
            ]
            for k in old:
                del self._items[k]
        return len(old)


SCHEMA = """
CREATE TABLE IF NOT EXISTS checks (
    id TEXT PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    groundcheck_version TEXT NOT NULL,
    answer TEXT NOT NULL,
    groundedness DOUBLE PRECISION,
    n_claims INTEGER NOT NULL,
    report JSONB NOT NULL
);
CREATE INDEX IF NOT EXISTS checks_created_at ON checks (created_at);
"""


class PostgresCheckStore:
    """Saved checks in Postgres: a few indexed columns plus the report as JSONB.

    The schema is created on start-up with CREATE ... IF NOT EXISTS. That is
    enough for one table that has not changed; a migration tool comes in when
    the schema first needs to change (ADR 0032).
    """

    def __init__(self, pool: Any) -> None:
        self.pool = pool
        with self.pool.connection() as conn:
            conn.execute(SCHEMA)

    def save(self, answer: str, report: dict[str, Any]) -> str:
        from psycopg.types.json import Jsonb

        check_id = uuid.uuid4().hex
        summary = report.get("summary", {})
        with self.pool.connection() as conn:
            conn.execute(
                "INSERT INTO checks"
                " (id, groundcheck_version, answer, groundedness, n_claims, report)"
                " VALUES (%s, %s, %s, %s, %s, %s)",
                (
                    check_id,
                    report.get("meta", {}).get("groundcheck_version", ""),
                    answer,
                    summary.get("groundedness"),
                    summary.get("n_claims", 0),
                    Jsonb(report),
                ),
            )
        return check_id

    def get(self, check_id: str) -> dict[str, Any] | None:
        with self.pool.connection() as conn:
            row = conn.execute(
                "SELECT id, created_at, answer, report FROM checks WHERE id = %s", (check_id,)
            ).fetchone()
        if row is None:
            return None
        report = row[3] if isinstance(row[3], dict) else json.loads(row[3])
        return {"id": row[0], "created_at": row[1].isoformat(), "answer": row[2], "report": report}

    def delete_older_than(self, days: int) -> int:
        with self.pool.connection() as conn:
            cursor = conn.execute(
                "DELETE FROM checks WHERE created_at < now() - make_interval(days => %s)", (days,)
            )
            return int(cursor.rowcount)


# --- Wiring ------------------------------------------------------------------------


@dataclass
class Backends:
    cache: Cache
    rate_limiter: RateLimiter
    spend: SpendLedger
    store: CheckStore
    # What is actually in use, for /ready: "redis", "postgres" or "memory (...)".
    status: dict[str, str]

    @classmethod
    def in_memory(cls, reason: str = "configured") -> Backends:
        mode = f"memory ({reason})"
        return cls(
            cache=MemoryCache(),
            rate_limiter=MemoryRateLimiter(),
            spend=MemorySpendLedger(),
            store=MemoryCheckStore(),
            status={"redis": mode, "postgres": mode},
        )


def connect(settings: Settings) -> Backends:
    """Use Redis and Postgres when reachable; otherwise fall back and say why."""
    backends = Backends.in_memory("not connected")
    try:
        import redis

        client = redis.Redis.from_url(
            settings.redis_url, socket_timeout=2, socket_connect_timeout=2
        )
        client.ping()
        backends.cache = RedisCache(client)
        backends.rate_limiter = RedisRateLimiter(client)
        backends.spend = RedisSpendLedger(client)
        backends.status["redis"] = "redis"
    except Exception as error:  # noqa: BLE001 - any failure means "fall back"
        log.warning("Redis unavailable, using in-memory cache and limits: %s", error)
        backends.status["redis"] = f"memory (redis unavailable: {type(error).__name__})"
    pool = None
    try:
        import psycopg
        from psycopg_pool import ConnectionPool

        # One direct attempt first: it fails fast when nothing listens,
        # where the pool would wait for its full timeout.
        psycopg.connect(settings.database_url, connect_timeout=3).close()
        pool = ConnectionPool(
            settings.database_url, min_size=1, max_size=4, timeout=5, open=True,
            kwargs={"connect_timeout": 3},
        )  # fmt: skip
        store = PostgresCheckStore(pool)
        deleted = store.delete_older_than(settings.check_retention_days)
        if deleted:
            log.info("deleted %d checks older than %d days", deleted, settings.check_retention_days)
        backends.store = store
        backends.status["postgres"] = "postgres"
    except Exception as error:  # noqa: BLE001
        if pool is not None:
            pool.close()  # stop its background reconnect attempts
        log.warning("Postgres unavailable, saving checks in memory: %s", error)
        backends.status["postgres"] = f"memory (postgres unavailable: {type(error).__name__})"
    return backends
