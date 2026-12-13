"""Choose the claim extractor from settings."""

from groundcheck.claims.base import ClaimExtractor
from groundcheck.claims.llm_extractor import LLMClaimExtractor
from groundcheck.claims.rule_based import RuleBasedExtractor
from groundcheck.config import Settings


def make_extractor(settings: Settings) -> ClaimExtractor:
    """LLM extractor only when an API key is set and demo mode is off;
    otherwise the free rule-based extractor. Never spends money by default."""
    if settings.llm_enabled and settings.llm_api_key is not None:
        # Imported here so the anthropic SDK is only loaded when it is used.
        from groundcheck.llm.anthropic_client import AnthropicClient

        client = AnthropicClient(settings.llm_api_key.get_secret_value(), model=settings.llm_model)
        return LLMClaimExtractor(client)
    return RuleBasedExtractor()
