"""Data types used by the evaluation harness."""

from pydantic import BaseModel, ConfigDict, Field

from groundcheck.schemas import Label


class EvalExample(BaseModel):
    """One labelled test item: a claim, its evidence, and the human label."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    dataset: str
    claim: str = Field(min_length=1)
    # Evidence texts the verifier may read. FEVER: one string per evidence
    # sentence. RAGTruth: the whole retrieved context as one string (retrieval
    # over it is part of the pipeline from M3 on).
    evidence: tuple[str, ...]
    label: Label
    # Examples with the same group are not independent (e.g. sentences of the
    # same RAGTruth response). The bootstrap resamples whole groups.
    group: str
    # Sub-population used for breakdowns, e.g. the RAGTruth task type.
    subset: str | None = None


class Prediction(BaseModel):
    """A verifier's output for one example, as written to predictions.jsonl."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    gold: Label
    pred: Label
    confidence: float = Field(ge=0.0, le=1.0)
    latency_ms: float = Field(ge=0.0)
    cost_usd: float = Field(default=0.0, ge=0.0)
    group: str
    subset: str | None = None
