"""Build a verifier by name, so the API and the evaluation scripts build the same thing.

The values below were chosen on the dev splits by eval/tune_nli.py and
eval/tune_word_overlap.py; tests/test_verifier_factory.py checks that they
still match eval/configs/, so code and recorded tuning cannot drift apart.
Default and cascade: ADR 0027.
"""

from dataclasses import dataclass
from pathlib import Path

from groundcheck.config import Settings
from groundcheck.llm.base import LLMClient
from groundcheck.retrieval.factory import DEFAULT_RANKER, make_ranker
from groundcheck.retrieval.models import NLIModel
from groundcheck.verifiers.base import Verifier
from groundcheck.verifiers.cascade import CascadeVerifier
from groundcheck.verifiers.evidence import EvidenceSelector
from groundcheck.verifiers.llm_judge import LLMJudgeVerifier
from groundcheck.verifiers.majority import MajorityVerifier
from groundcheck.verifiers.nli import Mode, NLIVerifier
from groundcheck.verifiers.word_overlap import WordOverlapVerifier


@dataclass(frozen=True)
class NLIConfig:
    model: str  # a key of groundcheck.retrieval.models.MODELS
    mode: Mode
    support_threshold: float
    contradict_threshold: float


WORD_OVERLAP_THRESHOLD = 0.45  # eval/configs/word_overlap.json
# eval/configs/nli.json, from eval/results/2026-12-15_tuning_nli_dev. Every
# variant is the int8 export (it lost at most 0.009 mean macro-F1 vs fp32) read
# in concat mode (better than max for every model on dev).
NLI_CONFIGS: dict[str, NLIConfig] = {
    "nli-xsmall": NLIConfig("nli-deberta-v3-xsmall-int8", "concat", 0.05, 0.95),
    "nli-small": NLIConfig("nli-deberta-v3-small-int8", "concat", 0.05, 0.95),
    "nli-base": NLIConfig("nli-deberta-v3-base-int8", "concat", 0.1, 0.85),
    # M8 (ADR 0034): opt-in. Better on RAGTruth dev than nli-xsmall, but about
    # 3.3x the model time per claim, over the latency limit fixed in advance
    # in eval/tune_evidence.py, so it is not the default. Thresholds from
    # eval/results/2026-12-16_tuning_evidence_dev_rerun ("hybrid" row).
    "nli-xsmall-hybrid": NLIConfig("nli-deberta-v3-xsmall-int8", "hybrid", 0.05, 0.95),
}
# Within 0.01 mean macro-F1 of nli-base on dev and fastest, so chosen by the
# rule fixed before tuning (ADR 0027).
DEFAULT_NLI = "nli-xsmall"
# Largest confidence threshold that escalates at most 25% of dev claims (23.4%).
ESCALATE_BELOW = 0.85
LLM_VERIFIERS = ("llm_judge", "cascade")
VERIFIERS = ("majority", "word_overlap", "nli", *NLI_CONFIGS, *LLM_VERIFIERS)


def make_verifier(name: str, settings: Settings, llm: LLMClient | None = None) -> Verifier:
    """Models download on first use into settings.model_dir.

    llm_judge and cascade need an LLM client; without one passed in, one is
    built only if settings allow paid calls (key set, demo mode off).
    """
    if name == "majority":
        return MajorityVerifier()
    if name == "word_overlap":
        return WordOverlapVerifier(WORD_OVERLAP_THRESHOLD)
    selector = EvidenceSelector(make_ranker(DEFAULT_RANKER, settings.model_dir))
    if name in ("nli", *NLI_CONFIGS):
        return _nli(DEFAULT_NLI if name == "nli" else name, selector, settings.model_dir)
    if name in LLM_VERIFIERS:
        client = llm or make_llm_client(settings)
        judge = LLMJudgeVerifier(client, selector)
        if name == "llm_judge":
            return judge
        return CascadeVerifier(
            _nli(DEFAULT_NLI, selector, settings.model_dir), judge, ESCALATE_BELOW
        )
    raise ValueError(f"unknown verifier {name!r}; choose from {VERIFIERS}")


def make_default_verifier(settings: Settings) -> Verifier:
    """The cascade when paid calls are allowed, otherwise NLI alone: the product
    never spends money by default."""
    return make_verifier("cascade" if settings.llm_enabled else "nli", settings)


def _nli(name: str, selector: EvidenceSelector, model_dir: Path) -> NLIVerifier:
    config = NLI_CONFIGS[name]
    return NLIVerifier(
        name,
        NLIModel(config.model, model_dir),
        selector,
        mode=config.mode,
        support_threshold=config.support_threshold,
        contradict_threshold=config.contradict_threshold,
    )


def make_llm_client(settings: Settings) -> LLMClient:
    if not settings.llm_enabled or settings.llm_api_key is None:
        raise ValueError(
            "the LLM judge needs GROUNDCHECK_LLM_API_KEY and GROUNDCHECK_DEMO_MODE=false"
        )
    # Imported here so the anthropic SDK is only loaded when it is used.
    from groundcheck.llm.anthropic_client import AnthropicClient

    return AnthropicClient(settings.llm_api_key.get_secret_value(), model=settings.llm_model)
