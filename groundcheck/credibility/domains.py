"""Site type from a URL: which kind of publisher a page comes from.

Newsroom analogy: the archive notes on the corkboard ("government records
office", "a blog", "a known satire paper"). They say what *kind* of source a
cutting came from, never whether the cutting is true.

Every rule here is a plain list or suffix match, so each result carries the
exact rule that fired. The lists are deliberately small and documented in
docs/CREDIBILITY.md; a site that matches nothing is "other" (no signal),
not "bad".
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from functools import lru_cache
from importlib import resources
from urllib.parse import urlsplit

_DATE_ARCHIVE = re.compile(r"^/(?:19|20)\d\d/(?:0[1-9]|1[0-2])/")


class SiteType(StrEnum):
    OFFICIAL = "official"  # government and intergovernmental bodies
    ACADEMIC = "academic"  # universities, research publishers, scholarly databases
    ENCYCLOPEDIA = "encyclopedia"
    NEWS = "news"  # established news organisations (curated list)
    FORUM = "forum"  # discussion and Q&A sites
    SOCIAL_MEDIA = "social_media"  # social networks and user-upload platforms
    BLOG = "blog"  # blog platforms, or a page that presents itself as a blog
    SATIRE = "satire"  # known satire or parody sites
    OTHER = "other"  # no rule matched: companies, charities, personal sites, unknown


# --- Suffix rules -----------------------------------------------------------
# Matched against the end of the host name, label by label ("cdc.gov" ends
# with "gov"; "gov.uk" is matched as the two labels "gov.uk").

GOVERNMENT_SUFFIXES = (
    "gov", "mil", "int",  # US federal, US military, treaty organisations
    "gov.uk", "gov.au", "gov.in", "gov.za", "gov.sg", "gov.ie", "gov.br", "gov.cn",
    "gc.ca", "gouv.fr", "gouv.qc.ca", "govt.nz", "go.jp", "go.kr", "gob.mx", "gob.es",
    "bund.de", "admin.ch", "europa.eu", "nic.in",
)  # fmt: skip
# US states use "<name>.<state>.us" (e.g. "dir.ca.gov" is already ".gov"); the
# "state.xx.us" pattern is handled separately in _is_us_state_site.

ACADEMIC_SUFFIXES = (
    "edu",
    "ac.uk", "ac.jp", "ac.in", "ac.nz", "ac.za", "ac.kr", "ac.il", "ac.at",
    "edu.au", "edu.cn", "edu.sg", "edu.br", "edu.in", "edu.mx", "edu.tr",
)  # fmt: skip

# --- Curated domain lists ---------------------------------------------------
# A domain matches itself and all its subdomains ("nature.com" matches
# "www.nature.com"). Inclusion criteria are in docs/CREDIBILITY.md.

INTERGOVERNMENTAL = (
    "un.org", "unesco.org", "unicef.org", "imf.org", "worldbank.org", "oecd.org",
    "wto.org", "ilo.org", "unhcr.org", "undp.org", "fao.org", "iaea.org",
)  # fmt: skip

ACADEMIC_DOMAINS = (
    # Publishers and journals
    "nature.com", "science.org", "sciencedirect.com", "springer.com", "link.springer.com",
    "wiley.com", "tandfonline.com", "sagepub.com", "plos.org", "biomedcentral.com",
    "frontiersin.org", "mdpi.com", "hindawi.com", "bmj.com", "thelancet.com",
    "nejm.org", "jamanetwork.com", "cell.com", "acs.org", "ieee.org", "acm.org",
    "oup.com", "cambridge.org", "oxfordre.com", "academic.oup.com",
    # Preprint servers and scholarly databases
    "arxiv.org", "biorxiv.org", "medrxiv.org", "ssrn.com", "jstor.org",
    "semanticscholar.org", "pubmed.ncbi.nlm.nih.gov", "europepmc.org",
    # Open textbooks
    "openstax.org", "libretexts.org",
)  # fmt: skip

ENCYCLOPEDIAS = (
    "wikipedia.org", "britannica.com", "newworldencyclopedia.org", "scholarpedia.org",
    "encyclopedia.com", "plato.stanford.edu", "iep.utm.edu",
)  # fmt: skip

# Established news organisations: national or international outlets with a
# named editorial staff and a public corrections policy. Small on purpose; a
# news site missing from this list is "other", which costs it nothing.
NEWS_DOMAINS = (
    # International wires and broadcasters
    "reuters.com", "apnews.com", "afp.com", "bbc.co.uk", "bbc.com", "aljazeera.com",
    "dw.com", "france24.com", "euronews.com", "npr.org", "pbs.org",
    # United States
    "nytimes.com", "washingtonpost.com", "wsj.com", "usatoday.com", "latimes.com",
    "chicagotribune.com", "bostonglobe.com", "cnn.com", "nbcnews.com", "cbsnews.com",
    "abcnews.go.com", "cnbc.com", "bloomberg.com", "politico.com", "axios.com",
    "theatlantic.com", "newyorker.com", "time.com", "newsweek.com", "wired.com",
    "arstechnica.com", "scientificamerican.com", "newscientist.com",
    # United Kingdom and Ireland
    "theguardian.com", "ft.com", "economist.com", "thetimes.co.uk", "telegraph.co.uk",
    "independent.co.uk", "mirror.co.uk", "irishtimes.com", "rte.ie",
    # Elsewhere
    "cbc.ca", "theglobeandmail.com", "abc.net.au", "smh.com.au", "thehindu.com",
    "indianexpress.com", "hindustantimes.com", "timesofindia.indiatimes.com",
    "scmp.com", "japantimes.co.jp", "lemonde.fr", "spiegel.de", "elpais.com",
)  # fmt: skip

FORUMS = (
    "stackexchange.com", "stackoverflow.com", "superuser.com", "serverfault.com",
    "askubuntu.com", "mathoverflow.net", "reddit.com", "quora.com",
    "answers.yahoo.com", "physicsforums.com",
)  # fmt: skip

SOCIAL_MEDIA = (
    "twitter.com", "x.com", "facebook.com", "instagram.com", "tiktok.com",
    "youtube.com", "linkedin.com", "pinterest.com", "threads.net", "bsky.app",
    "mastodon.social", "vk.com", "weibo.com",
    # User-upload document sites: anyone can post anything
    "scribd.com", "slideshare.net", "issuu.com", "academia.edu",
)  # fmt: skip

BLOG_PLATFORMS = (
    "wordpress.com", "blogspot.com", "blogger.com", "medium.com", "substack.com",
    "tumblr.com", "wixsite.com", "weebly.com", "livejournal.com", "ghost.io",
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class SiteClass:
    """The site type and the one rule that decided it, in words."""

    site_type: SiteType
    rule: str
    host: str


def host_of(url: str) -> str:
    """Lower-cased host without "www." or a port; "" if the URL has no host.

    A bare "example.com/page" (no scheme) is accepted, because people paste
    URLs like that.
    """
    url = url.strip()
    if "://" not in url:
        url = "http://" + url
    try:
        host = urlsplit(url).hostname or ""
    except ValueError:  # malformed, e.g. "http://[::1"
        return ""
    host = host.rstrip(".")
    return host[4:] if host.startswith("www.") else host


def _path_of(url: str) -> str:
    url = url.strip()
    if "://" not in url:
        url = "http://" + url
    try:
        return urlsplit(url).path.lower()
    except ValueError:
        return ""


def matches_domain(host: str, domain: str) -> bool:
    """True if host is the domain or one of its subdomains (label-aligned).

    "news.bbc.co.uk" matches "bbc.co.uk"; "notbbc.co.uk" does not.
    """
    return host == domain or host.endswith("." + domain)


def _first_match(host: str, domains: tuple[str, ...]) -> str | None:
    return next((d for d in domains if matches_domain(host, d)), None)


def _is_us_state_site(host: str) -> bool:
    # e.g. "courts.state.ny.us": US state and local governments.
    labels = host.split(".")
    return len(labels) >= 3 and labels[-1] == "us" and "state" in labels[:-2]


# Two-label public suffixes we know about. Used only to decide when two hosts
# are the same publisher ("news.bbc.co.uk" and "bbc.co.uk"). A full public
# suffix list would be more exact; this short list covers the common cases.
_TWO_LABEL_SUFFIXES = frozenset(
    {
        "co.uk", "org.uk", "ac.uk", "gov.uk", "ltd.uk", "me.uk",
        "com.au", "net.au", "org.au", "edu.au", "gov.au",
        "co.nz", "org.nz", "govt.nz", "ac.nz",
        "co.in", "org.in", "ac.in", "gov.in", "nic.in",
        "co.za", "org.za", "ac.za", "gov.za",
        "co.jp", "ac.jp", "go.jp", "or.jp",
        "com.br", "gov.br", "edu.br", "com.cn", "edu.cn", "gov.cn",
        "com.mx", "gob.mx", "com.sg", "edu.sg", "gov.sg", "co.kr", "ac.kr", "go.kr",
        "gc.ca", "qc.ca",
    }
)  # fmt: skip


def site_of(host: str) -> str:
    """The registrable domain: "news.bbc.co.uk" -> "bbc.co.uk".

    Two sources on the same site are not independent of each other; the
    agreement signal uses this to count only sources on different sites.
    """
    labels = host.split(".")
    if len(labels) <= 2:
        return host
    if ".".join(labels[-2:]) in _TWO_LABEL_SUFFIXES:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


@lru_cache(maxsize=1)
def satire_domains() -> tuple[str, ...]:
    """The vendored OpenSources satire list (see data/satire_domains.txt)."""
    text = resources.files("groundcheck.credibility").joinpath("data/satire_domains.txt")
    lines = text.read_text(encoding="utf-8").splitlines()
    return tuple(s.strip() for s in lines if s.strip() and not s.startswith("#"))


def _satire_match(host: str, path: str) -> str | None:
    for entry in satire_domains():
        domain, _, prefix = entry.partition("/")
        if matches_domain(host, domain) and (not prefix or path.startswith("/" + prefix)):
            return entry
    return None


def _ends_with_suffix(host: str, suffixes: tuple[str, ...]) -> str | None:
    return next((s for s in suffixes if host == s or host.endswith("." + s)), None)


def classify(url: str) -> SiteClass:
    """Decide the site type of a URL. Rules are tried in a fixed order.

    Order matters: satire is checked first because a satire site can sit on
    any suffix; government before academic because ".gov" research agencies
    (e.g. nih.gov) are government bodies first; curated lists before the blog
    path rule, so "nytimes.com/blogs/..." stays news.
    """
    host = host_of(url)
    if not host:
        return SiteClass(SiteType.OTHER, "no host name in the URL", host)
    path = _path_of(url)

    if hit := _satire_match(host, path):
        return SiteClass(SiteType.SATIRE, f'"{hit}" is on the OpenSources satire list', host)
    if hit := _ends_with_suffix(host, GOVERNMENT_SUFFIXES):
        return SiteClass(SiteType.OFFICIAL, f'government domain suffix ".{hit}"', host)
    if _is_us_state_site(host):
        return SiteClass(SiteType.OFFICIAL, 'US state government domain (".state.xx.us")', host)
    if hit := _first_match(host, INTERGOVERNMENTAL):
        return SiteClass(SiteType.OFFICIAL, f'intergovernmental organisation "{hit}"', host)
    if hit := _first_match(host, ENCYCLOPEDIAS):
        return SiteClass(SiteType.ENCYCLOPEDIA, f'encyclopedia "{hit}"', host)
    # academia.edu is a user-upload site despite its suffix: lists before suffixes.
    if hit := _first_match(host, SOCIAL_MEDIA):
        return SiteClass(SiteType.SOCIAL_MEDIA, f'social or user-upload platform "{hit}"', host)
    if hit := _first_match(host, ACADEMIC_DOMAINS):
        return SiteClass(SiteType.ACADEMIC, f'academic publisher or database "{hit}"', host)
    if hit := _ends_with_suffix(host, ACADEMIC_SUFFIXES):
        return SiteClass(SiteType.ACADEMIC, f'academic domain suffix ".{hit}"', host)
    if hit := _first_match(host, NEWS_DOMAINS):
        return SiteClass(SiteType.NEWS, f'established news organisation "{hit}"', host)
    if hit := _first_match(host, FORUMS):
        return SiteClass(SiteType.FORUM, f'discussion or Q&A site "{hit}"', host)
    if hit := _first_match(host, BLOG_PLATFORMS):
        return SiteClass(SiteType.BLOG, f'blog platform "{hit}"', host)
    if host.split(".")[0] in ("blog", "blogs") or path.split("/")[1:2] in (["blog"], ["blogs"]):
        return SiteClass(
            SiteType.BLOG, 'the URL presents the page as a blog ("blog" in host or path)', host
        )
    if _DATE_ARCHIVE.match(path):
        # Blog software files posts under /2015/10/...; listed news sites that do
        # the same were matched above. Unlisted news sites land here too (a
        # documented weakness of this rule).
        return SiteClass(
            SiteType.BLOG, "date-archive URL (/YYYY/MM/) typical of blog software", host
        )
    return SiteClass(SiteType.OTHER, "no site-type rule matched", host)
