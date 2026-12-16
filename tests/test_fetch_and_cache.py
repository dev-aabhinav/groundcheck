"""Polite URL fetching (robots.txt, host checks, limits) and the verdict cache."""

from groundcheck import fetch
from groundcheck.fetch import Fetcher, html_to_text
from groundcheck.schemas import Label
from groundcheck.verifiers.base import VerifierResult
from groundcheck.verifiers.cache import CachingVerifier, MemoryCache, cache_key
from tests.fakes import KeywordVerifier

PAGE = b"<html><head><title>Cafe news</title><script>x=1</script></head><body><p>The cafe is in Paris.</p><p>It opened in 1990.</p></body></html>"  # noqa: E501


class FakeWeb:
    def __init__(self, pages: dict[str, tuple[int, str, bytes]]) -> None:
        self.pages = pages
        self.requests: list[str] = []

    def __call__(self, url: str, timeout: float, max_bytes: int) -> tuple[int, str, bytes]:
        self.requests.append(url)
        return self.pages.get(url, (404, "", b""))


def make(pages: dict[str, tuple[int, str, bytes]], **kwargs: object) -> tuple[Fetcher, FakeWeb]:
    web = FakeWeb(pages)
    fetcher = Fetcher(web, host_check=lambda host: True, sleep=lambda s: None, **kwargs)  # type: ignore[arg-type]
    return fetcher, web


def test_html_to_text_keeps_visible_text_and_title() -> None:
    text, title = html_to_text(PAGE.decode())
    assert text == "The cafe is in Paris.\nIt opened in 1990."
    assert title == "Cafe news"


def test_fetch_reads_robots_once_then_the_page() -> None:
    fetcher, web = make({"https://a.example/p": (200, "text/html", PAGE)})
    result = fetcher.fetch("https://a.example/p")
    assert result.ok and result.title == "Cafe news" and "Paris" in result.text
    fetcher.fetch("https://a.example/p")
    assert web.requests == [
        "https://a.example/robots.txt",
        "https://a.example/p",
        "https://a.example/p",
    ]


def test_robots_disallow_and_forbidden_robots_are_respected() -> None:
    robots = b"User-agent: *\nDisallow: /private/\n"
    fetcher, web = make(
        {
            "https://a.example/robots.txt": (200, "text/plain", robots),
            "https://a.example/private/x": (200, "text/html", PAGE),
            "https://b.example/robots.txt": (403, "", b""),
        }
    )
    assert "robots.txt" in (fetcher.fetch("https://a.example/private/x").error or "")
    assert "https://a.example/private/x" not in web.requests  # never fetched
    assert not fetcher.fetch("https://b.example/page").ok  # RFC 9309: 403 robots -> disallow all


def test_rejections_explain_themselves() -> None:
    fetcher, _ = make(
        {
            "https://a.example/pdf": (200, "application/pdf", b"%PDF"),
            "https://a.example/err": (500, "", b""),
            "https://a.example/big": (200, "text/html", b"x" * (fetch.MAX_BYTES + 1)),
            "https://a.example/empty": (200, "text/html", b"<script>only</script>"),
        }
    )
    assert fetcher.fetch("ftp://a.example/f").error == "only http and https URLs can be fetched"
    assert (
        fetcher.fetch("https://a.example/pdf").error == "unsupported content type application/pdf"
    )
    assert fetcher.fetch("https://a.example/err").error == "the site answered with HTTP status 500"
    assert fetcher.fetch("https://a.example/big").error == "the page is larger than 2 MB"
    assert fetcher.fetch("https://a.example/empty").error == "no readable text found on the page"


def test_internal_hosts_are_refused_without_any_request() -> None:
    web = FakeWeb({})
    fetcher = Fetcher(web, sleep=lambda s: None)  # real host check
    for url in ("http://localhost/x", "http://127.0.0.1/x", "http://10.0.0.5/x", "http://[::1]/x"):
        assert fetcher.fetch(url).error == "the host is not a public internet address"
    assert web.requests == []
    assert fetch.is_public_host("169.254.169.254") is False  # cloud metadata address


def test_same_host_requests_are_spaced_out() -> None:
    now = [100.0]
    waits: list[float] = []
    web = FakeWeb({"https://a.example/1": (200, "text/plain", b"one two three four")})
    fetcher = Fetcher(
        web, host_check=lambda h: True, clock=lambda: now[0], sleep=waits.append, min_interval=2.0
    )
    fetcher.fetch("https://a.example/1")  # robots at t=100, page reserved for t=102
    assert waits == [2.0]


def test_cache_key_changes_with_every_input() -> None:
    v = KeywordVerifier()
    base = cache_key(v, "claim", ["a", "b"])
    assert base == cache_key(v, "claim", ["a", "b"])
    assert base != cache_key(v, "claim", ["a|b"])  # no join-collision
    assert base != cache_key(v, "claim.", ["a", "b"])
    v.version = "2"
    assert base != cache_key(v, "claim", ["a", "b"])


def test_caching_verifier_hits_and_survives_a_broken_backend() -> None:
    cache = MemoryCache(max_items=1)
    verifier = CachingVerifier(KeywordVerifier(), cache)
    first = verifier.verify("The cafe is in Paris", ["Paris"])
    assert verifier.verify("The cafe is in Paris", ["Paris"]) == first
    assert (verifier.hits, verifier.misses) == (1, 1)
    verifier.verify("Another claim about Lyon", ["x"])  # evicts the first (max 1 item)
    verifier.verify("The cafe is in Paris", ["Paris"])
    assert verifier.misses == 3

    class Broken:
        def get(self, key: str) -> bytes | None:
            raise ConnectionError("redis down")

        def set(self, key: str, value: bytes, ttl_seconds: int) -> None:
            raise ConnectionError("redis down")

    robust = CachingVerifier(KeywordVerifier(), Broken())
    assert robust.verify("The cafe is in Paris", ["Paris"]).label is Label.SUPPORTED
    assert robust.errors == 2


def test_degraded_results_are_not_cached() -> None:
    class Degraded(KeywordVerifier):
        def verify(self, claim: str, evidence: object) -> VerifierResult:  # type: ignore[override]
            return VerifierResult(label=Label.NOT_ENOUGH_INFO, confidence=0.5, fallback_reason="x")

    cache = MemoryCache()
    CachingVerifier(Degraded(), cache).verify("c", ["e"])
    assert cache.get(cache_key(Degraded(), "c", ["e"])) is None
