"""Backends: in-memory versions always; Redis and Postgres when they are running.

The live tests run with GROUNDCHECK_TEST_SERVICES=1 and the URLs in
GROUNDCHECK_REDIS_URL / GROUNDCHECK_DATABASE_URL (CI starts both as service
containers; locally `docker compose up redis postgres`).
"""

import datetime as dt
import os
import uuid

import pytest

from api.backends import (
    MemoryCheckStore,
    MemoryRateLimiter,
    MemorySpendLedger,
    RedisRateLimiter,
    RedisSpendLedger,
    connect,
)
from groundcheck.config import Settings

LIVE = os.environ.get("GROUNDCHECK_TEST_SERVICES") == "1"
live = pytest.mark.skipif(
    not LIVE, reason="needs Redis and Postgres; set GROUNDCHECK_TEST_SERVICES=1"
)


def test_memory_rate_limiter_fixed_window() -> None:
    now = [120.0]
    limiter = MemoryRateLimiter(clock=lambda: now[0])
    assert [limiter.hit("a", 2, 60)[0] for _ in range(3)] == [True, True, False]
    assert limiter.hit("b", 2, 60)[0]  # keys are independent
    now[0] = 180.0  # next window
    assert limiter.hit("a", 2, 60) == (True, 60)


def test_memory_spend_resets_each_day() -> None:
    day = ["2026-12-16"]
    ledger = MemorySpendLedger(today=lambda: day[0])
    ledger.add(0.25)
    ledger.add(0.5)
    assert ledger.spent_today() == 0.75
    day[0] = "2026-12-17"
    assert ledger.spent_today() == 0.0


def test_memory_store_round_trip_and_retention() -> None:
    store = MemoryCheckStore(max_items=2)
    ids = [store.save(f"answer {i}", {"summary": {}}) for i in range(3)]
    assert store.get(ids[0]) is None  # oldest dropped at the size cap
    assert store.get(ids[2])["answer"] == "answer 2"  # type: ignore[index]
    store._items[ids[1]]["created_at"] = (
        dt.datetime.now(dt.UTC) - dt.timedelta(days=40)
    ).isoformat()
    assert store.delete_older_than(30) == 1 and store.get(ids[1]) is None


def test_connect_falls_back_when_services_are_down() -> None:
    settings = Settings(
        redis_url="redis://127.0.0.1:1/0", database_url="postgresql://x:y@127.0.0.1:1/z"
    )
    backends = connect(settings)
    assert backends.status["redis"].startswith("memory (redis unavailable")
    assert backends.status["postgres"].startswith("memory (postgres unavailable")
    check_id = backends.store.save("a", {"summary": {}})
    assert backends.store.get(check_id) is not None


@live
def test_live_redis_and_postgres() -> None:
    settings = Settings()
    backends = connect(settings)
    assert backends.status == {"redis": "redis", "postgres": "postgres"}

    key = f"test-{uuid.uuid4().hex}"
    backends.cache.set(key, b"value", 60)
    assert backends.cache.get(key) == b"value"

    assert isinstance(backends.rate_limiter, RedisRateLimiter)
    limiter = RedisRateLimiter(backends.rate_limiter.client, clock=lambda: 600.0)
    assert [limiter.hit(key, 2, 60)[0] for _ in range(3)] == [True, True, False]

    assert isinstance(backends.spend, RedisSpendLedger)
    ledger = RedisSpendLedger(backends.spend.client, today=lambda: key)
    ledger.add(0.1)
    ledger.add(0.2)
    assert ledger.spent_today() == pytest.approx(0.3)

    report = {"summary": {"groundedness": 0.5, "n_claims": 2}, "meta": {"groundcheck_version": "t"}}
    check_id = backends.store.save("the answer", report)
    saved = backends.store.get(check_id)
    assert saved is not None and saved["answer"] == "the answer" and saved["report"] == report
    assert backends.store.get(uuid.uuid4().hex) is None
    assert backends.store.delete_older_than(30) >= 0
