"""Fetch the text of a URL a user pasted, politely (ADR 0031).

Newsroom analogy: the runner who fetches an archive copy of a page. They
announce who they are, read the site's house rules (robots.txt) first, take
one page at a time, give up on slow or huge pages, and never go back to the
same site more than once every few seconds.

Only URLs the user gives us are fetched; nothing is crawled or followed.
Errors never raise to the caller: a page we could not fetch comes back with
an explanation, and the check continues with the other sources.
"""

from __future__ import annotations

import ipaddress
import re
import socket
import threading
import time
import urllib.error
import urllib.request
import urllib.robotparser
from collections.abc import Callable
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from groundcheck import __version__

# Generic, honest client name with no personal details (see the privacy rule
# in the project brief). Sites can match it in robots.txt.
USER_AGENT = f"GroundCheckBot/{__version__} (grounding checker; fetches only user-supplied URLs)"
TIMEOUT_SECONDS = 10.0
MAX_BYTES = 2_000_000  # stop reading after 2 MB: answers cite articles, not archives
MIN_SECONDS_BETWEEN_SAME_HOST = 2.0
MAX_TEXT_CHARS = 50_000  # the pipeline would truncate anyway; keep memory bounded

# (status, content-type, body) for a URL; injectable so tests never touch the network.
Opener = Callable[[str, float, int], tuple[int, str, bytes]]


@dataclass(frozen=True, slots=True)
class FetchResult:
    url: str
    ok: bool
    text: str = ""
    title: str | None = None
    error: str | None = None  # human-readable, shown in the report


class _TextExtractor(HTMLParser):
    """Visible text and <title> from HTML, with the standard library only.

    Skips script, style and other non-content tags; adds line breaks at block
    tags so sentences from different paragraphs are not glued together.
    """

    _SKIP = {"script", "style", "noscript", "template", "svg", "head", "nav", "footer", "form"}
    _BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section",
              "article", "header", "blockquote", "pre", "dd", "dt"}  # fmt: skip

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title_parts: list[str] = []
        self._skip_depth = 0
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "title":
            self._in_title = True
        elif tag in self._SKIP:
            self._skip_depth += 1
        elif tag in self._BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        elif tag in self._SKIP and self._skip_depth:
            self._skip_depth -= 1
        elif tag in self._BLOCK:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)
        elif not self._skip_depth:
            self.parts.append(data)


def html_to_text(html: str) -> tuple[str, str | None]:
    """(visible text, title). Whitespace collapsed within lines, blank lines dropped."""
    parser = _TextExtractor()
    parser.feed(html)
    parser.close()
    lines = (
        re.sub(r"[ \t\r\f\v]+", " ", line).strip() for line in "".join(parser.parts).split("\n")
    )
    text = "\n".join(line for line in lines if line)
    title = re.sub(r"\s+", " ", "".join(parser.title_parts)).strip() or None
    return text, title


class _SafeRedirects(urllib.request.HTTPRedirectHandler):
    """Follow redirects only to http(s) URLs on public hosts.

    Without this a public URL could redirect to an internal address and
    bypass the host check below.
    """

    max_redirections = 5

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        target = urlsplit(newurl)
        if target.scheme not in ("http", "https") or not is_public_host(target.hostname or ""):
            raise urllib.error.URLError("redirect to a non-public or non-http address")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_SafeRedirects)


def _urllib_open(url: str, timeout: float, max_bytes: int) -> tuple[int, str, bytes]:
    headers = {"User-Agent": USER_AGENT, "Accept": "text/html,text/plain"}
    try:
        with _OPENER.open(
            urllib.request.Request(url, headers=headers), timeout=timeout
        ) as response:
            body = response.read(max_bytes + 1)
            return response.status, response.headers.get_content_type(), body
    except urllib.error.HTTPError as error:
        return error.code, "", b""


def is_public_host(host: str) -> bool:
    """False for localhost, private, link-local and other internal addresses.

    A server that fetches arbitrary URLs could otherwise be told to read its
    own internal services (SSRF). Every address the name resolves to must be
    public. DNS can change between this check and the fetch (rebinding); the
    hosting network's egress rules are the second line of defence.
    """
    try:
        infos = socket.getaddrinfo(host, None)
    except (socket.gaierror, UnicodeError):
        return False
    for info in infos:
        address = ipaddress.ip_address(info[4][0])
        if not address.is_global:
            return False
    return True


class Fetcher:
    """Fetches pages with robots.txt checks and a per-host minimum interval."""

    def __init__(
        self,
        opener: Opener = _urllib_open,
        *,
        host_check: Callable[[str], bool] = is_public_host,
        min_interval: float = MIN_SECONDS_BETWEEN_SAME_HOST,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.opener = opener
        self.host_check = host_check
        self.min_interval = min_interval
        self.clock = clock
        self.sleep = sleep
        self._last_request: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self._lock = threading.Lock()

    def _wait_turn(self, host: str) -> None:
        # Reserve the next slot for this host under the lock, then sleep
        # outside it, so two threads never hit one host at the same moment.
        with self._lock:
            now = self.clock()
            slot = max(now, self._last_request.get(host, -1e9) + self.min_interval)
            self._last_request[host] = slot
        if slot > now:
            self.sleep(slot - now)

    def _allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        root = f"{parts.scheme}://{parts.netloc}"
        if root not in self._robots:
            self._wait_turn(parts.hostname or "")
            status, _, body = self.opener(urljoin(root, "/robots.txt"), TIMEOUT_SECONDS, 500_000)
            parser: urllib.robotparser.RobotFileParser | None = None
            if status == 200:
                parser = urllib.robotparser.RobotFileParser()
                parser.parse(body.decode("utf-8", errors="replace").splitlines())
            elif status in (401, 403):
                # The robots.txt convention (RFC 9309) treats an unreadable
                # robots.txt as "disallow everything".
                parser = urllib.robotparser.RobotFileParser()
                parser.parse(["User-agent: *", "Disallow: /"])
            self._robots[root] = parser  # None: no robots.txt, everything allowed
        rules = self._robots[root]
        return rules is None or rules.can_fetch(USER_AGENT, url)

    def fetch(self, url: str) -> FetchResult:
        parts = urlsplit(url.strip())
        if parts.scheme not in ("http", "https") or not parts.hostname:
            return FetchResult(url, False, error="only http and https URLs can be fetched")
        if not self.host_check(parts.hostname):
            return FetchResult(url, False, error="the host is not a public internet address")
        try:
            if not self._allowed(url):
                return FetchResult(
                    url, False, error="the site's robots.txt does not allow fetching this page"
                )
            self._wait_turn(parts.hostname)
            status, content_type, body = self.opener(url, TIMEOUT_SECONDS, MAX_BYTES)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
            return FetchResult(
                url, False, error=f"could not fetch the page ({type(error).__name__})"
            )
        if status != 200:
            return FetchResult(url, False, error=f"the site answered with HTTP status {status}")
        if len(body) > MAX_BYTES:
            return FetchResult(url, False, error="the page is larger than 2 MB")
        if content_type not in ("text/html", "text/plain", "application/xhtml+xml"):
            return FetchResult(
                url, False, error=f"unsupported content type {content_type or 'unknown'}"
            )
        decoded = body.decode("utf-8", errors="replace")
        text, title = (decoded, None) if content_type == "text/plain" else html_to_text(decoded)
        if not text.strip():
            return FetchResult(url, False, error="no readable text found on the page")
        return FetchResult(url, True, text=text[:MAX_TEXT_CHARS], title=title)
