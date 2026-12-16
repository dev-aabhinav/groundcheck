"""Credibility signals and score: every rule, every reason, the arithmetic."""

from datetime import date

import pytest

from groundcheck.credibility import domains, scorer, signals
from groundcheck.credibility.domains import SiteType, classify, host_of, site_of
from groundcheck.credibility.scorer import Level, agreement, score_source

TODAY = date(2026, 12, 16)


@pytest.mark.parametrize(
    ("url", "host"),
    [
        ("https://www.cdc.gov/flu/index.html", "cdc.gov"),
        ("HTTP://News.BBC.co.uk:8080/x", "news.bbc.co.uk"),
        ("example.org/page", "example.org"),  # pasted without a scheme
        ("http://[::1", ""),  # malformed: no crash, no host
        ("", ""),
    ],
)
def test_host_of(url: str, host: str) -> None:
    assert host_of(url) == host


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://www.cdc.gov/x", SiteType.OFFICIAL),
        ("https://www.justice.gov.uk/courts", SiteType.OFFICIAL),
        ("https://www.who.int/news", SiteType.OFFICIAL),
        ("https://courts.state.ny.us/", SiteType.OFFICIAL),
        ("https://www.imf.org/en", SiteType.OFFICIAL),
        ("https://www.ncbi.nlm.nih.gov/pmc/1", SiteType.OFFICIAL),  # .gov wins over academic
        ("https://journals.plos.org/plosone/x", SiteType.ACADEMIC),
        ("https://www.fau.edu/linguistics", SiteType.ACADEMIC),
        ("https://www.sprint.ac.uk/x", SiteType.ACADEMIC),
        ("https://en.wikipedia.org/wiki/X", SiteType.ENCYCLOPEDIA),
        ("https://plato.stanford.edu/entries/x", SiteType.ENCYCLOPEDIA),  # list before .edu
        ("https://www.academia.edu/123", SiteType.SOCIAL_MEDIA),  # user uploads, not a uni
        ("https://www.nbcnews.com/x", SiteType.NEWS),
        ("https://www.nytimes.com/blogs/x", SiteType.NEWS),  # list before the blog rule
        ("https://chemistry.stackexchange.com/q/1", SiteType.FORUM),
        ("https://www.scribd.com/doc/1", SiteType.SOCIAL_MEDIA),
        ("https://someone.wordpress.com/post", SiteType.BLOG),
        ("https://blog.example.com/post", SiteType.BLOG),
        ("https://www.example.com/blog/post", SiteType.BLOG),
        ("https://example.co.za/2017/08/a-post/", SiteType.BLOG),  # date-archive permalink
        ("https://www.cnbc.com/2022/11/29/story.html", SiteType.NEWS),  # listed news first
        ("https://www.theonion.com/x", SiteType.SATIRE),
        ("https://www.newyorker.com/humor/x", SiteType.SATIRE),  # path entry beats news
        ("https://www.newyorker.com/news/x", SiteType.NEWS),
        ("https://www.example.com/about", SiteType.OTHER),
        ("https://notbbc.co.uk/x", SiteType.OTHER),  # suffix match is label-aligned
    ],
)
def test_classify(url: str, expected: SiteType) -> None:
    result = classify(url)
    assert result.site_type == expected, result.rule
    assert result.rule  # every decision names its rule


def test_satire_list_is_vendored_and_clean() -> None:
    entries = domains.satire_domains()
    assert len(entries) == 108  # OpenSources primary type "satire" at the pinned commit
    assert "theonion.com" in entries and "newyorker.com/humor" in entries
    assert all(e == e.lower().strip() and " " not in e for e in entries)
    assert len(set(entries)) == len(entries)


def test_site_of_groups_subdomains() -> None:
    assert site_of("news.bbc.co.uk") == "bbc.co.uk"
    assert site_of("a.b.example.com") == "example.com"
    assert site_of("example.com") == "example.com"


def test_satire_cues_need_a_self_description() -> None:
    assert signals.satire_cues("Disclaimer: this website is satire. Enjoy!") == [
        "this website is satire"
    ]
    assert signals.satire_cues("All articles are fictional and for entertainment purposes only.")
    # A news story about satire is not itself satire.
    assert signals.satire_cues("The satire show won an award for its parody of politics.") == []


def test_author_and_date() -> None:
    page = "Big headline\nBy Jane Q. Smith\nMarch 5, 2024\n\nBody text written by hand."
    assert signals.find_author(page) == "Jane Q. Smith"
    assert signals.find_date(page, today=TODAY) == "March 5, 2024"
    assert signals.find_author("By clicking here you agree to cookies") is None
    assert signals.find_date("Updated 2024-03-05.", today=TODAY) == "2024-03-05"
    assert signals.find_date("5 March 2024", today=TODAY) == "5 March 2024"
    assert signals.find_date("Plans for 2031-01-01", today=TODAY) is None  # future year
    assert signals.find_date("no dates here", today=TODAY) is None


def test_score_adds_up_and_explains_itself() -> None:
    page = "Title\nBy Jane Smith\n2024-03-05\nText."
    result = score_source("https://www.cdc.gov/x", page, agreeing_sites=3, today=TODAY)
    points = {r.signal: r.points for r in result.reasons}
    # 50 neutral + 30 official + 5 author + 5 date + 10 agreement (capped at 2 sites)
    assert points == {"site type": 30, "author": 5, "date": 5, "agreement": 10}
    assert result.score == 100 and result.level == Level.HIGH
    assert result.disclaimer == scorer.DISCLAIMER


def test_satire_site_with_satire_cue_is_clamped_low() -> None:
    result = score_source("https://www.theonion.com/x", "This article is satire.", today=TODAY)
    # 50 - 40 - 30 = -20, clamped to 0
    assert result.score == 0 and result.level == Level.LOW
    assert any(r.signal == "satire cue" for r in result.reasons)


def test_unknown_site_without_signals_is_neutral() -> None:
    result = score_source("https://www.example.com/page", "plain text", today=TODAY)
    assert result.score == 50 and result.level == Level.MEDIUM
    assert [r.detail for r in result.reasons if r.signal != "site type"] == [
        "no author found",
        "no date found",
    ]


def test_pasted_text_and_metadata() -> None:
    result = score_source(None, "", author="A. Writer", published="2020-01-01", today=TODAY)
    assert result.site_type == SiteType.OTHER and result.score == 60


def test_levels() -> None:
    assert scorer.level_for(70) == Level.HIGH
    assert scorer.level_for(69) == Level.MEDIUM
    assert scorer.level_for(40) == Level.MEDIUM
    assert scorer.level_for(39) == Level.LOW


def test_agreement_counts_other_sites_not_pages() -> None:
    sites = {"a": "bbc.co.uk", "b": "bbc.co.uk", "c": "cdc.gov", "d": "who.int"}
    supporting = {"c1": ["a", "b"], "c2": ["a", "c", "d"], "c3": []}
    # a: on c2, two other sites (cdc.gov, who.int); b: only its own site agrees.
    assert agreement(supporting, sites) == {"a": 2, "b": 0, "c": 2, "d": 2}


def test_credibility_metrics_by_hand() -> None:
    from groundcheck.evaluation.credibility import credibility_metrics, type_level

    gold = ["official", "news", "other", "blog"]
    pred = ["official", "other", "other", "forum"]
    met = credibility_metrics(gold, pred)
    assert met["accuracy"]["value"] == 0.5
    assert met["coverage"]["value"] == 0.5  # official and forum named
    assert met["precision_when_asserting"]["value"] == 0.5  # official right, forum wrong
    # F1 per gold type: official 1, news 0, other 2/3, blog 0 -> mean 5/12
    assert abs(met["macro_f1"]["value"] - 5 / 12) < 1e-9
    assert met["confusions"] == {"blog -> forum": 1, "news -> other": 1}
    assert met["per_class"]["forum"] == {"n_gold": 0, "n_pred": 1, "precision": 0.0, "recall": None}
    # levels from the site type alone: official high, news high, other medium, forum low
    assert type_level("news") == "high" and type_level("blog") == "medium"
    assert met["level_accuracy"]["value"] == 0.5  # official, other match; news, blog do not
