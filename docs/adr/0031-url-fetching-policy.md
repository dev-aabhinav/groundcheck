# 0031: Fetch only user-supplied URLs, politely and safely, with the standard library

- **Status:** accepted
- **Date:** 2026-12-16
- **Milestone:** M6

## Context
Users can give a source as a URL. The brief allows fetching a URL the user pastes "with polite limits and robots.txt respected", and forbids scraping that breaks a site's terms. A server that fetches arbitrary URLs is also an SSRF risk: it can be pointed at its own internal services.

## Decision
- Fetch **only URLs in the request**; never follow links or crawl.
- Read **robots.txt** first (cached per site, per process) and obey it for our user agent; an unreadable robots.txt (401/403) means "disallow all", as RFC 9309 says.
- Identify honestly: `GroundCheckBot/<version>` with a short description, no personal details.
- **At most one request per host every 2 seconds** (per process), 10-second timeout, 2 MB cap, `text/html` and `text/plain` only.
- **Public hosts only:** every address the host name resolves to must be a global address (no localhost, private, link-local or metadata addresses); redirects are re-checked the same way.
- HTML to text with the standard library's `html.parser`, skipping script, style, nav, footer and forms.
- Failures never fail the check: the source is reported with its error, and the fixes suggest pasting its text.

## Alternatives considered
| Option | Why rejected |
|---|---|
| httpx / requests + BeautifulSoup / trafilatura | Better extraction, but new dependencies; the standard library is enough for article text, and extraction quality can be improved later behind the same function |
| A headless browser | Heavy, slow, and executes third-party JavaScript on our server |
| Skip robots.txt for single user-requested pages | Many tools do, but the brief asks for robots.txt to be respected |
| Allow private addresses in development | Easy to ship by mistake; tests inject a host check instead |

## Consequences
- Pages that need JavaScript, logins or PDFs are not readable; the report says so.
- The per-host interval is per process, not global across instances (Redis could hold it later).
- DNS rebinding between the check and the connection is not fully prevented; the hosting network's egress rules are the second layer (RUNBOOK).

## How I would explain this in an interview
I fetch only what the user pasted, read robots.txt first, rate-limit per host and cap time and size. Because a fetch endpoint is an SSRF vector, every host and every redirect must resolve to public addresses only.
