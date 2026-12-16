"""The end-to-end check: verdicts, citation statuses, summary, weakest sources, fixes, cache."""

from groundcheck.citation_check import CitationStatus
from groundcheck.claims.rule_based import RuleBasedExtractor
from groundcheck.pipeline import Checker, SourceInput
from groundcheck.report import FixKind
from groundcheck.schemas import Label, Source
from groundcheck.verifiers.cache import MemoryCache
from tests.fakes import KeywordVerifier

ANSWER = (
    "The cafe is located in Paris. [1] "
    "The cafe serves fresh pizza. [1] "
    "The cafe menu is vegan. [3] "
    "The owner was born in Lyon."
)
PASTED = [
    SourceInput(Source(id="1", text="The cafe is in Paris.")),
    SourceInput(Source(id="2", text="The cafe serves pizza.")),
    SourceInput(Source(id="3", text="The cafe is not vegan.")),
]


def run(answer: str = ANSWER, inputs: list[SourceInput] = PASTED, **kwargs: object):  # type: ignore[no-untyped-def]
    return Checker(RuleBasedExtractor(), KeywordVerifier(), **kwargs).check(answer, inputs)  # type: ignore[arg-type]


def test_claim_verdicts_and_citation_statuses() -> None:
    report = run()
    got = [(c.label, c.citation_status, c.evidence_source_id) for c in report.claims]
    assert got == [
        (Label.SUPPORTED, CitationStatus.CORRECT, "1"),
        (Label.SUPPORTED, CitationStatus.WRONG_SOURCE, "2"),
        (Label.CONTRADICTED, CitationStatus.UNSUPPORTED, "3"),
        (Label.NOT_ENOUGH_INFO, CitationStatus.UNCITED_UNSUPPORTED, None),
    ]
    # The span points back at the sentence in the answer, citation marker included.
    first = report.claims[0]
    assert ANSWER[first.span.start : first.span.end] == "The cafe is located in Paris. [1]"


def test_summary_numbers_by_hand() -> None:
    s = run().summary
    assert (s.n_claims, s.n_supported, s.n_contradicted, s.n_not_enough_info) == (4, 2, 1, 1)
    assert s.groundedness == 0.5
    # 3 citations, only [1] on the Paris claim supports -> 1/3.
    assert s.n_citations == 3 and abs((s.citation_precision or 0) - 1 / 3) < 1e-9
    # Supported claims: Paris (correctly cited), pizza (wrong source) -> 1/2.
    assert s.citation_recall == 0.5


def test_fixes_are_ordered_and_traceable() -> None:
    fixes = run().fixes
    assert [(f.kind, f.claim_id, f.source_id) for f in fixes] == [
        (FixKind.CONTRADICTED, "c2", "3"),
        (FixKind.WRONG_SOURCE, "c1", "1"),
        (FixKind.NO_SUPPORT, "c3", None),
    ]
    assert fixes[1].message == "Cite [2] instead of [1] for “The cafe serves fresh pizza.”."


def test_weakest_sources_name_their_problems() -> None:
    weak = run().weakest_sources
    assert [(w.source_id, w.reasons) for w in weak] == [
        ("1", ("cited for 1 claim(s) it does not support",)),
        ("3", ("cited for 1 claim(s) it does not support",)),
    ]


def test_sources_list_who_cites_and_who_is_supported() -> None:
    sources = {s.id: s for s in run().sources}
    assert sources["1"].cited_by == ("c0", "c1") and sources["1"].supports == ("c0",)
    assert sources["2"].cited_by == () and sources["2"].supports == ("c1",)
    # Pasted text: unknown site type, neutral, no agreement line.
    assert sources["2"].credibility.score == 50
    assert all(r.signal != "agreement" for r in sources["2"].credibility.reasons)


def test_missing_and_unreadable_sources_and_weak_support() -> None:
    inputs = [
        SourceInput(Source(id="1", text="", url="https://www.example.com/a"), "HTTP status 404"),
        SourceInput(Source(id="2", text="The cafe is in Paris.", url="https://www.theonion.com/x")),
    ]
    answer = "The cafe is located in Paris. [1] The cafe opens at noon today. [9]"
    report = run(answer, inputs)
    kinds = [(f.kind, f.claim_id, f.source_id) for f in report.fixes]
    assert (FixKind.MISSING_SOURCE, "c1", "9") in kinds
    assert (FixKind.WRONG_SOURCE, "c0", "1") in kinds  # [2] supports, [1] was unreadable
    assert (FixKind.WEAK_SUPPORT, "c0", "2") in kinds  # only a satire site supports it
    weak = {w.source_id: w.reasons for w in report.weakest_sources}
    assert weak["1"][0] == "could not be read: HTTP status 404"
    assert weak["2"] == ("low credibility (satire, score 10)",)
    assert report.sources[0].fetch_error == "HTTP status 404"


def test_unreadable_cited_source_alone_asks_for_text() -> None:
    inputs = [SourceInput(Source(id="1", text="", url="https://www.example.com/a"), "timeout")]
    report = run("The cafe is located in Paris. [1]", inputs)
    assert [f.kind for f in report.fixes] == [FixKind.UNREADABLE_SOURCE]


def test_agreement_between_independent_sites_reaches_credibility() -> None:
    inputs = [
        SourceInput(Source(id="1", text="The cafe is in Paris.", url="https://www.cdc.gov/a")),
        SourceInput(Source(id="2", text="Paris has the cafe.", url="https://www.who.int/b")),
    ]
    report = run("The cafe is located in Paris. [1]", inputs)
    agreement = [r for r in report.sources[0].credibility.reasons if r.signal == "agreement"]
    assert agreement[0].points == 5  # one other site supports the same claim


def test_cache_hits_on_repeat_and_claim_cap() -> None:
    cache = MemoryCache()
    first = run(cache=cache)
    second = run(cache=cache)
    assert first.meta.cache_misses == 12 and first.meta.cache_hits == 0  # 4 claims x 3 sources
    assert second.meta.cache_hits == 12 and second.meta.cache_misses == 0
    assert second.claims == first.claims
    capped = run(max_claims=2)
    assert len(capped.claims) == 2
    assert capped.meta.notes == ("only the first 2 of 4 claims were checked",)


def test_no_claims_gives_undefined_scores_not_zero() -> None:
    report = run("Hi!", PASTED)
    assert report.summary.groundedness is None
    assert report.summary.citation_precision is None and report.summary.citation_recall is None
    assert len(report.disclaimers) == 3
