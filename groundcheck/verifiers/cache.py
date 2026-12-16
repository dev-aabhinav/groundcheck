"""A verdict cache around any verifier (ADR 0015).

Desk analogy: the fact-checker's card index. Before re-reading a clipping for
a sentence already checked, look up the card. The card is filed under the
fact-checker's name *and edition*, so a retrained checker never reuses an old
card.

The key is a SHA-256 of (verifier name, version, params, claim, evidence),
so the same pair always maps to the same key and any change in settings or
text maps to a new one. Values are VerifierResult JSON. The storage is a
small protocol: Redis in the API (api/backends.py), a dict in tests.
"""

from __future__ import annotations

import hashlib
import json
import threading
from collections import OrderedDict
from collections.abc import Sequence
from typing import Protocol

from groundcheck.verifiers.base import Verifier, VerifierResult

DEFAULT_TTL_SECONDS = 7 * 24 * 3600  # a week: long enough to help, short enough to age out


class Cache(Protocol):
    def get(self, key: str) -> bytes | None: ...

    def set(self, key: str, value: bytes, ttl_seconds: int) -> None: ...


class MemoryCache:
    """In-process LRU cache, used when no Redis is configured or reachable.

    Not shared between processes and lost on restart; bounded so it cannot
    grow without limit. Expiry is ignored here (entries leave by LRU order),
    which is fine for a fallback.
    """

    def __init__(self, max_items: int = 10_000) -> None:
        self.max_items = max_items
        self._data: OrderedDict[str, bytes] = OrderedDict()
        self._lock = threading.Lock()  # FastAPI runs sync endpoints in a thread pool

    def get(self, key: str) -> bytes | None:
        with self._lock:
            value = self._data.get(key)
            if value is not None:
                self._data.move_to_end(key)  # mark as recently used
            return value

    def set(self, key: str, value: bytes, ttl_seconds: int) -> None:
        with self._lock:
            self._data[key] = value
            self._data.move_to_end(key)
            while len(self._data) > self.max_items:
                self._data.popitem(last=False)  # drop the least recently used


def cache_key(verifier: Verifier, claim: str, evidence: Sequence[str]) -> str:
    # json.dumps with sort_keys gives one canonical byte string for the same
    # inputs; a plain f-string could make ("a|b", "c") and ("a", "b|c") collide.
    payload = json.dumps(
        [verifier.name, verifier.version, verifier.params(), claim, list(evidence)],
        sort_keys=True,
        default=str,
    )
    return "verdict:" + hashlib.sha256(payload.encode()).hexdigest()


class CachingVerifier:
    """Same interface as the wrapped verifier; counts hits and misses.

    A cache failure (e.g. Redis down mid-request) must never fail a check:
    errors are counted and the verifier runs as if there were no cache.
    """

    def __init__(self, inner: Verifier, cache: Cache, ttl_seconds: int = DEFAULT_TTL_SECONDS):
        self.inner = inner
        self.cache = cache
        self.ttl_seconds = ttl_seconds
        self.name = inner.name
        self.version = inner.version
        self.hits = 0
        self.misses = 0
        self.errors = 0

    def params(self) -> dict[str, object]:
        return self.inner.params()

    def verify(self, claim: str, evidence: Sequence[str]) -> VerifierResult:
        key = cache_key(self.inner, claim, evidence)
        try:
            cached = self.cache.get(key)
        except Exception:  # noqa: BLE001 - any backend error means "no cache"
            self.errors += 1
            cached = None
        if cached is not None:
            self.hits += 1
            # A cached result cost nothing this time.
            return VerifierResult.model_validate_json(cached).model_copy(update={"cost_usd": 0.0})
        self.misses += 1
        result = self.inner.verify(claim, evidence)
        if result.fallback_reason is None:  # never cache a degraded answer
            try:
                self.cache.set(key, result.model_dump_json().encode(), self.ttl_seconds)
            except Exception:  # noqa: BLE001
                self.errors += 1
        return result
