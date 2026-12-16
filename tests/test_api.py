"""The HTTP API with in-memory backends and fake models: no servers, no downloads."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from api.backends import Backends, MemoryRateLimiter, MemorySpendLedger
from api.main import Services, create_app
from groundcheck.config import Settings
from groundcheck.fetch import Fetcher
from groundcheck.llm.base import LLMError, LLMResponse
from tests.fakes import KeywordVerifier

BODY = {
    "answer": "The cafe is located in Paris. [1] The cafe menu is vegan. [2]",
    "sources": [
        {"text": "The cafe is in Paris.", "url": "https://www.example.com/cafe"},
        {"text": "The cafe is not vegan."},
    ],
}


class FailingLLM:
    """Every call fails but is still billed, like a refused or cut-off answer."""

    model = "fake-model"

    def __init__(self) -> None:
        self.calls = 0

    def complete_json(self, **kwargs: Any) -> LLMResponse:
        self.calls += 1
        raise LLMError("refused", cost_usd=0.01)


def make_services(settings: Settings | None = None, **kwargs: Any) -> Services:
    web: dict[str, tuple[int, str, bytes]] = {
        "https://pages.example/cafe": (200, "text/html", b"<p>The cafe is in Paris.</p>"),
    }
    fetcher = Fetcher(
        lambda url, t, m: web.get(url, (404, "", b"")),
        host_check=lambda h: True,
        sleep=lambda s: None,
    )
    return Services(
        settings=settings or Settings(rate_limit_per_minute=100),
        backends=Backends.in_memory(),
        verifier_factory=KeywordVerifier,
        fetcher=fetcher,
        **kwargs,
    )


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app(make_services())) as c:
        yield c


def test_check_returns_a_report_and_a_share_id(client: TestClient) -> None:
    response = client.post("/check", json=BODY)
    assert response.status_code == 200
    body = response.json()
    summary = body["report"]["summary"]
    assert (summary["n_claims"], summary["n_supported"], summary["n_contradicted"]) == (2, 1, 1)
    assert [f["kind"] for f in body["report"]["fixes"]] == ["contradicted"]
    assert len(body["report"]["disclaimers"]) == 3

    saved = client.get(f"/checks/{body['id']}")
    assert saved.status_code == 200
    assert saved.json()["answer"] == BODY["answer"]
    assert saved.json()["report"] == body["report"]


def test_url_only_sources_are_fetched_and_failures_reported(client: TestClient) -> None:
    body = {
        "answer": "The cafe is located in Paris. [1] The cafe is located in Paris. [2]",
        "sources": [{"url": "https://pages.example/cafe"}, {"url": "https://pages.example/gone"}],
    }
    report = client.post("/check", json=body).json()["report"]
    first, second = report["sources"]
    assert first["fetch_error"] is None and first["supports"] == ["c0", "c1"]
    assert second["fetch_error"] == "the site answered with HTTP status 404"
    assert report["claims"][1]["citation_status"] == "wrong_source"


def test_second_identical_check_is_served_from_the_cache(client: TestClient) -> None:
    first = client.post("/check", json=BODY).json()["report"]["meta"]
    second = client.post("/check", json=BODY).json()["report"]["meta"]
    assert first["cache_hits"] == 0 and first["cache_misses"] == 4  # 2 claims x 2 sources
    assert second["cache_hits"] == 4 and second["cache_misses"] == 0


@pytest.mark.parametrize(
    "body",
    [
        {"answer": "", "sources": [{"text": "x"}]},
        {"answer": "a" * 5001, "sources": [{"text": "x"}]},
        {"answer": "ok", "sources": []},
        {"answer": "ok", "sources": [{"text": "x"}] * 6},
        {"answer": "ok", "sources": [{"title": "neither text nor url"}]},
        {"answer": "ok", "sources": [{"url": "not a url"}]},
        {"answer": "ok", "sources": [{"text": "x"}], "extra": 1},
    ],
)
def test_invalid_requests_are_rejected(client: TestClient, body: dict[str, Any]) -> None:
    assert client.post("/check", json=body).status_code == 422


def test_rate_limit_returns_429_with_retry_after() -> None:
    services = make_services(Settings(rate_limit_per_minute=2))
    services.backends.rate_limiter = MemoryRateLimiter(clock=lambda: 1000.0)
    with TestClient(create_app(services)) as c:
        assert [c.post("/check", json=BODY).status_code for _ in range(3)] == [200, 200, 429]
        limited = c.post("/check", json=BODY)
        assert limited.headers["retry-after"] == "20"  # 1000 s is 40 s into a 60 s window


def test_forwarded_for_is_only_trusted_when_configured() -> None:
    for trust, expected in ((False, [200, 429]), (True, [200, 200])):
        services = make_services(Settings(rate_limit_per_minute=1, trust_proxy_headers=trust))
        with TestClient(create_app(services)) as c:
            codes = [
                c.post("/check", json=BODY, headers={"X-Forwarded-For": ip}).status_code
                for ip in ("1.1.1.1", "2.2.2.2")
            ]
        assert codes == expected


def test_unknown_or_malformed_check_ids_are_404(client: TestClient) -> None:
    assert client.get("/checks/" + "0" * 32).status_code == 404
    assert client.get("/checks/../../etc").status_code == 404


def test_ready_reports_backends_and_mode(client: TestClient) -> None:
    body = client.get("/ready").json()
    assert body["status"] == "degraded"  # in-memory backends
    assert body["redis"].startswith("memory") and body["verifier"] == "keyword v1"
    assert body["llm_enabled"] is False and body["demo_mode"] is True


def test_paid_path_records_spend_and_stops_at_the_daily_cap() -> None:
    llm = FailingLLM()
    settings = Settings(
        llm_api_key=SecretStr("k"),
        demo_mode=False,
        daily_budget_usd=0.015,
        rate_limit_per_minute=100,
    )
    services = make_services(settings, llm_factory=lambda s: llm)
    services.backends.spend = MemorySpendLedger(today=lambda: "2026-12-16")
    with TestClient(create_app(services)) as c:
        first = c.post("/check", json=BODY).json()["report"]["meta"]
        assert first["extractor"] == "rule_based"  # the LLM failed, rules were used
        assert any("fell back" in n for n in first["notes"])
        assert services.backends.spend.spent_today() == pytest.approx(0.01)
        c.post("/check", json=BODY)  # 0.005 left: one more (billed) attempt
        assert llm.calls == 2
        c.post("/check", json=BODY)  # 0.02 spent >= 0.015 cap: no paid call at all
        assert llm.calls == 2


def test_demo_mode_never_builds_a_paid_client() -> None:
    def explode(settings: Settings) -> Any:
        raise AssertionError("paid client built in demo mode")

    settings = Settings(llm_api_key=SecretStr("k"), demo_mode=True, rate_limit_per_minute=100)
    with TestClient(create_app(make_services(settings, llm_factory=explode))) as c:
        assert c.post("/check", json=BODY).status_code == 200


def test_a_failed_save_still_returns_the_report() -> None:
    services = make_services()

    class BrokenStore:
        def save(self, answer: str, report: dict[str, Any]) -> str:
            raise ConnectionError("db down")

        def get(self, check_id: str) -> None:
            return None

        def delete_older_than(self, days: int) -> int:
            return 0

    services.backends.store = BrokenStore()
    with TestClient(create_app(services)) as c:
        response = c.post("/check", json=BODY)
    assert response.status_code == 200 and response.json()["id"] is None


def test_busy_server_answers_503() -> None:
    services = make_services(Settings(max_concurrent_checks=1, queue_timeout_seconds=0.01))
    with TestClient(create_app(services)) as c:
        services.slots.acquire()  # simulate a check already running
        try:
            response = c.post("/check", json=BODY)
        finally:
            services.slots.release()
    assert response.status_code == 503 and response.headers["retry-after"] == "10"
