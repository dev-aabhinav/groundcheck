"""Pick the few passages a verifier reads for one claim.

Desk analogy: the researcher's clippings. Before the fact-checker reads
anything, the researcher cuts the sources into sentences and hands over the
five most relevant ones (M3), so the fact-checker never has to read a whole
archive, and the model never sees more text than it can take in.

Verifiers receive evidence as a list of strings (FEVER: a few sentences;
RAGTruth: one long context). This module turns that list into passages with
retrieval, and remembers which evidence string each passage came from so a
verdict can point back to it.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from groundcheck.retrieval.base import Ranker, retrieve
from groundcheck.retrieval.chunking import chunk_sources
from groundcheck.retrieval.factory import TOP_K
from groundcheck.schemas import Source


@dataclass(frozen=True, slots=True)
class Selected:
    evidence_index: int  # which evidence string this passage came from
    position: int  # order in the evidence (string, then sentence), for re-joining
    rank: int  # 0 = the passage retrieval found most relevant
    text: str


class EvidenceSelector:
    """Chunk evidence into sentence passages and keep the top_k for the claim."""

    def __init__(self, ranker: Ranker, top_k: int = TOP_K) -> None:
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        self.ranker = ranker
        self.top_k = top_k

    def params(self) -> dict[str, object]:
        return {"ranker": self.ranker.name, "top_k": self.top_k}

    def select(self, claim: str, evidence: Sequence[str]) -> list[Selected]:
        """Selected passages in evidence order (rank kept as a field)."""
        sources = [Source(id=str(i), text=text) for i, text in enumerate(evidence)]
        passages = chunk_sources(sources)
        if len(passages) <= self.top_k:
            # Nothing to choose between: skip ranking (and the re-ranker's cost).
            chosen = list(enumerate(passages))
        else:
            hits = retrieve([claim], sources, passages, self.ranker, self.top_k)[0]
            index = {p.id: i for i, p in enumerate(passages)}
            chosen = [(index[h.passage.id], h.passage) for h in hits]
        ranks = {position: rank for rank, (position, _p) in enumerate(chosen)}
        return [
            Selected(int(p.source_id), position, ranks[position], p.text)
            for position, p in sorted(chosen, key=lambda pair: pair[0])
        ]
