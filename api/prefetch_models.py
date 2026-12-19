"""Download the models the default API configuration needs, then run them once.

    uv run python -m api.prefetch_models            # into GROUNDCHECK_MODEL_DIR
    python -m api.prefetch_models                   # in the Docker build stage

Desk analogy: stocking the fact-checker's desk before the office opens, so the
first visitor does not wait while reference books are fetched from far away.

The Docker image runs this at build time, so a container never downloads from
Hugging Face at start-up: starts are faster, the network is not needed, and
the model files in a released image cannot change. Every model is pinned to a
commit and checked against its recorded revision (groundcheck/retrieval/models.py).

It also runs one tiny check through the default verifier with more passages
than top_k, so the re-ranker and the NLI model are both loaded and exercised:
a broken model file fails the build, not the first user request.
"""

from groundcheck.config import get_settings
from groundcheck.verifiers.factory import make_verifier


def main() -> None:
    settings = get_settings()
    verifier = make_verifier("nli", settings)
    # Six sentences > top_k (5): retrieval has to rank, so the re-ranker runs.
    evidence = [
        "The cafe opened in 1990. It is in Paris. Ana owns it. "
        "It serves tea. It closes at six. It has a garden."
    ]
    result = verifier.verify("The cafe opened in 1990.", evidence)
    print(f"models ready in {settings.model_dir}: {verifier.name} -> {result.label.value}")


if __name__ == "__main__":
    main()
