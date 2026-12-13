"""Cut sources into passages: the units retrieval ranks and verifiers read.

A passage is a window of consecutive sentences of one source. Each passage
keeps its exact span in the source text, so the UI can highlight the evidence
in the original page.
"""

from collections.abc import Sequence

from groundcheck.schemas import Passage, Source
from groundcheck.text import split_sentences

DEFAULT_WINDOW = 1  # one sentence per passage: see ADR 0024


def chunk_source(source: Source, window: int = DEFAULT_WINDOW) -> list[Passage]:
    """Non-overlapping windows of `window` sentences.

    Non-overlapping keeps the passage count, and so the cost of embedding and
    re-ranking, proportional to the source length.
    """
    if window < 1:
        raise ValueError("window must be at least 1")
    sentences = split_sentences(source.text)
    passages: list[Passage] = []
    for i in range(0, len(sentences), window):
        group = sentences[i : i + window]
        span = group[0].model_copy(update={"end": group[-1].end})
        passages.append(
            Passage(
                id=f"{source.id}#{len(passages)}",
                source_id=source.id,
                text=span.slice(source.text),
                span=span,
            )
        )
    return passages


def chunk_sources(sources: Sequence[Source], window: int = DEFAULT_WINDOW) -> list[Passage]:
    return [p for source in sources for p in chunk_source(source, window)]


def index_text(passage: Passage, title: str | None) -> str:
    """What retrieval sees: the source title, if any, in front of the passage.

    Many sentences only make sense with their page ("He was born in 1942.");
    the title gives keyword and embedding search the missing subject. The
    passage itself (and its span) is unchanged.
    """
    return f"{title}: {passage.text}" if title else passage.text
