"""NLI verifier: a model trained for "does this text entail, contradict, or say
nothing about that statement?" (ADR 0012).

Desk analogy: the fact-checker. Given the researcher's clippings (evidence.py),
they read the clippings against the underlined sentence and write one of
three verdicts. They are fast and free, but they only see what is in the
clippings and can be fooled by long or indirect evidence.

Two ways to read the clippings, compared on dev in M4:
- "concat": glue the passages (in their original order) into one premise and
  ask once. Sees facts spread across sentences; one model call per claim.
- "max": ask once per passage and keep the strongest entailment and the
  strongest contradiction. Points at one exact passage; k model calls.
- "hybrid" (M8, ADR 0034): both; k + 1 model inputs. Entailment is
  the larger of the joined score and the best single passage; contradiction
  comes from the joined premise only. Error analysis on dev found claims
  that one passage entails on its own (P = 0.99) but the joined premise does
  not (P = 0.01), while single passages produced many spurious
  contradictions, which is why "max" lost overall.

Scores become a label with two thresholds tuned on dev only:
supported if P(entailment) >= support_threshold, contradicted if
P(contradiction) >= contradict_threshold (the larger wins if both pass),
otherwise not enough info.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np

from groundcheck.retrieval.models import PairClassifier
from groundcheck.schemas import Label
from groundcheck.verifiers.base import VerifierResult
from groundcheck.verifiers.evidence import EvidenceSelector, Selected

Mode = Literal["concat", "max", "hybrid"]
MODES: tuple[Mode, ...] = ("concat", "max", "hybrid")


@dataclass(frozen=True, slots=True)
class NLIScores:
    """Model output for one claim, before thresholds are applied. Kept separate
    so the tuning script can score once and try many thresholds."""

    entailment: float
    contradiction: float
    # Index into `selected` of the passage behind each score (None: no evidence).
    entailment_at: int | None
    contradiction_at: int | None
    selected: tuple[Selected, ...]


class NLIVerifier:
    version = "1"

    def __init__(
        self,
        name: str,
        model: PairClassifier,
        selector: EvidenceSelector,
        *,
        mode: Mode = "concat",
        support_threshold: float = 0.5,
        contradict_threshold: float = 0.5,
    ) -> None:
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        for t in (support_threshold, contradict_threshold):
            if not 0.0 < t <= 1.0:
                raise ValueError("thresholds must be in (0, 1]")
        self.name = name
        self.model = model
        self.selector = selector
        self.mode = mode
        self.support_threshold = support_threshold
        self.contradict_threshold = contradict_threshold
        labels = model.spec.labels
        self._entail = labels.index("entailment")
        self._contra = labels.index("contradiction")

    def params(self) -> dict[str, object]:
        return {
            "model": self.model.name,
            "repo": self.model.spec.repo,
            "revision": self.model.spec.revision,
            "onnx_file": self.model.spec.onnx_file,
            "mode": self.mode,
            "support_threshold": self.support_threshold,
            "contradict_threshold": self.contradict_threshold,
            **self.selector.params(),
        }

    def scores(self, claim: str, evidence: Sequence[str]) -> NLIScores:
        return self.score_selected(claim, self.selector.select(claim, evidence))

    def score_selected(self, claim: str, selected: Sequence[Selected]) -> NLIScores:
        if not selected:
            return NLIScores(0.0, 0.0, None, None, ())
        # One score for the whole premise: point at the passage retrieval
        # ranked first. It is the most relevant passage, not proof by itself.
        top = min(range(len(selected)), key=lambda i: selected[i].rank)
        premise = " ".join(s.text for s in selected)
        if self.mode == "concat":
            row = self.model.probabilities([(premise, claim)])[0]
            return NLIScores(
                float(row[self._entail]), float(row[self._contra]), top, top, tuple(selected)
            )
        if self.mode == "hybrid":
            # Two calls, not one batch: a batch is padded to its longest input,
            # so the short single passages would cost as much as the long
            # joined premise. Same scores either way; times in ADR 0034.
            joined = self.model.probabilities([(premise, claim)])[0]
            single = self.model.probabilities([(s.text, claim) for s in selected])
            best = int(np.argmax(single[:, self._entail]))
            if single[best, self._entail] > joined[self._entail]:
                # One passage says it on its own: quote that passage.
                entailment, entailment_at = float(single[best, self._entail]), best
            else:
                entailment, entailment_at = float(joined[self._entail]), top
            return NLIScores(
                entailment, float(joined[self._contra]), entailment_at, top, tuple(selected)
            )
        probs = self.model.probabilities([(s.text, claim) for s in selected])
        e_at = int(np.argmax(probs[:, self._entail]))
        c_at = int(np.argmax(probs[:, self._contra]))
        return NLIScores(
            float(probs[e_at, self._entail]),
            float(probs[c_at, self._contra]),
            e_at,
            c_at,
            tuple(selected),
        )

    def decide(self, scores: NLIScores) -> VerifierResult:
        return decide(scores, self.support_threshold, self.contradict_threshold, self.name)

    def verify(self, claim: str, evidence: Sequence[str]) -> VerifierResult:
        return self.decide(self.scores(claim, evidence))


def decide(
    scores: NLIScores, support_threshold: float, contradict_threshold: float, name: str
) -> VerifierResult:
    """Thresholds -> label. Pure function, so tuning and tests can call it directly."""
    candidates = []
    if scores.entailment >= support_threshold:
        candidates.append((scores.entailment, Label.SUPPORTED, scores.entailment_at))
    if scores.contradiction >= contradict_threshold:
        candidates.append((scores.contradiction, Label.CONTRADICTED, scores.contradiction_at))
    if not candidates:
        # Confidence that neither direction holds: one minus the stronger signal.
        strongest = max(scores.entailment, scores.contradiction)
        return VerifierResult(
            label=Label.NOT_ENOUGH_INFO, confidence=1.0 - strongest, decided_by=name
        )
    probability, label, at = max(candidates, key=lambda c: c[0])
    passage = scores.selected[at] if at is not None else None
    return VerifierResult(
        label=label,
        confidence=probability,
        evidence_index=passage.evidence_index if passage else None,
        quote=passage.text if passage else None,
        decided_by=name,
    )
