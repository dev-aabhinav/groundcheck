"""Small open transformer models run with ONNX Runtime on CPU (ADRs 0010, 0011, 0025).

We use the official ONNX exports published in each model's Hugging Face repo,
pinned to a commit, and run them with `onnxruntime` and the `tokenizers`
library. This avoids PyTorch entirely: a much smaller install and Docker image,
and the same runtime the NLI verifier uses (M4, ADR 0012).

Three kinds of model:
- an *encoder* (bi-encoder) turns one text into one vector; similar meanings
  give vectors pointing the same way;
- a *cross-encoder* reads a (query, passage) pair together and outputs one
  relevance score. More accurate, but it must run once per pair.
- a *pair classifier* (the NLI model) also reads a pair together, but outputs
  one score per class (entailment / contradiction / neutral).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download
from numpy.typing import NDArray
from tokenizers import Encoding, Tokenizer

FloatArray = NDArray[np.float32]


@dataclass(frozen=True)
class ModelSpec:
    repo: str
    revision: str  # a commit hash: the files can never change under us
    licence: str
    max_length: int  # tokens; longer inputs are truncated
    pooling: Literal["cls", "mean", "none"]  # "none": cross-encoder, one logit per pair
    query_prefix: str = ""  # some encoders expect an instruction before queries
    onnx_file: str = "onnx/model.onnx"
    # Pair classifiers only: the class of each output column, in order, as the
    # model's config.json (id2label) defines it.
    labels: tuple[str, ...] = ()


# NLI models (ADR 0012). Trained on SNLI and MultiNLI only, so neither FEVER nor
# RAGTruth was in their training data. "-int8" is the maintainers' dynamically
# quantized export (uint8 weights, AVX2 settings, which run on any x86-64 CPU
# from the last decade); the plain name is the full-precision (fp32) export.
_NLI_REVISIONS = {
    "xsmall": "a150876415327c80daeff35ca6f68f5ed8cf5c24",
    "small": "fa2804872c3b4bd748f38c0185cc85775361e735",
    "base": "6c749ce3425cd33b46d187e45b92bbf96ee12ec7",
}
NLI_LABELS = ("contradiction", "entailment", "neutral")


# Licences checked on the model cards when these were downloaded (2026-12-13).
MODELS: dict[str, ModelSpec] = {
    "bge-small-en-v1.5": ModelSpec(
        "BAAI/bge-small-en-v1.5",
        "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a",
        "MIT",
        max_length=512,
        pooling="cls",
    ),
    "bge-small-en-v1.5+instruction": ModelSpec(
        "BAAI/bge-small-en-v1.5",
        "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a",
        "MIT",
        max_length=512,
        pooling="cls",
        # The prefix the model card recommends for short-query retrieval.
        query_prefix="Represent this sentence for searching relevant passages: ",
    ),
    "all-MiniLM-L6-v2": ModelSpec(
        "sentence-transformers/all-MiniLM-L6-v2",
        "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
        "Apache-2.0",
        max_length=256,
        pooling="mean",
    ),
    "ms-marco-MiniLM-L6-v2": ModelSpec(
        "cross-encoder/ms-marco-MiniLM-L6-v2",
        "233902d25c440f23af6f7d6e94d2946bac0bee0a",
        "Apache-2.0",
        max_length=512,
        pooling="none",
    ),
}


for _size, _revision in _NLI_REVISIONS.items():
    for _suffix, _file in (("", "onnx/model.onnx"), ("-int8", "onnx/model_quint8_avx2.onnx")):
        MODELS[f"nli-deberta-v3-{_size}{_suffix}"] = ModelSpec(
            f"cross-encoder/nli-deberta-v3-{_size}",
            _revision,
            "Apache-2.0",
            max_length=512,
            pooling="none",
            onnx_file=_file,
            labels=NLI_LABELS,
        )


class TextEncoder(Protocol):
    """Anything that embeds texts; tests use a tiny fake instead of a real model."""

    name: str
    spec: ModelSpec

    def encode(self, texts: Sequence[str], *, queries: bool = False) -> FloatArray: ...


class PairScorer(Protocol):
    name: str
    spec: ModelSpec

    def score(self, pairs: Sequence[tuple[str, str]]) -> FloatArray: ...


class PairClassifier(Protocol):
    name: str
    spec: ModelSpec

    def probabilities(self, pairs: Sequence[tuple[str, str]]) -> FloatArray:
        """One row per pair, one column per entry of spec.labels; rows sum to 1."""
        ...


class OnnxModel:
    """Downloads (once, into cache_dir) and runs one pinned model."""

    def __init__(self, name: str, cache_dir: Path, batch_size: int = 32, threads: int = 0) -> None:
        self.name = name
        self.spec = MODELS[name]
        files = {
            f: hf_hub_download(
                self.spec.repo, f, revision=self.spec.revision, cache_dir=str(cache_dir)
            )
            for f in (self.spec.onnx_file, "tokenizer.json")
        }
        self.tokenizer = Tokenizer.from_file(files["tokenizer.json"])
        self.tokenizer.enable_truncation(self.spec.max_length)
        self.tokenizer.enable_padding()  # pad each batch to its longest input
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads  # 0 = let ONNX Runtime decide
        self.session = ort.InferenceSession(
            files[self.spec.onnx_file], options, providers=["CPUExecutionProvider"]
        )
        self.batch_size = batch_size
        # DeBERTa-v3 exports take no token_type_ids; BERT-style ones do. Feed
        # only what the graph declares.
        self.input_names = {i.name for i in self.session.get_inputs()}

    def _run(self, encodings: list[Encoding]) -> tuple[FloatArray, NDArray[np.int64]]:
        ids = np.array([e.ids for e in encodings], dtype=np.int64)
        mask = np.array([e.attention_mask for e in encodings], dtype=np.int64)
        types = np.array([e.type_ids for e in encodings], dtype=np.int64)
        feeds = {"input_ids": ids, "attention_mask": mask, "token_type_ids": types}
        feeds = {name: value for name, value in feeds.items() if name in self.input_names}
        output = self.session.run(None, feeds)[0]
        return np.asarray(output, dtype=np.float32), mask

    def _batches(self, n: int, lengths: Sequence[int]) -> list[list[int]]:
        """Indices grouped into batches of similar length, so little padding is
        computed. Results are put back in input order by the callers."""
        order = sorted(range(n), key=lambda i: lengths[i])
        return [order[i : i + self.batch_size] for i in range(0, n, self.batch_size)]


class Encoder(OnnxModel):
    """Bi-encoder: text -> unit-length vector."""

    def encode(self, texts: Sequence[str], *, queries: bool = False) -> FloatArray:
        if self.spec.pooling == "none":
            raise ValueError(f"{self.name} is a cross-encoder, not an encoder")
        prefix = self.spec.query_prefix if queries else ""
        dim = self.session.get_outputs()[0].shape[-1]
        vectors = np.zeros((len(texts), dim), dtype=np.float32)
        for batch in self._batches(len(texts), [len(t) for t in texts]):
            encodings = self.tokenizer.encode_batch([prefix + texts[i] for i in batch])
            hidden, mask = self._run(encodings)
            if self.spec.pooling == "cls":
                vectors[batch] = hidden[:, 0]  # the [CLS] token's vector
            else:  # mean of the real (non-padding) token vectors
                weights = mask[:, :, None].astype(np.float32)
                # Every input has at least the [CLS] token, so the count is >= 1.
                vectors[batch] = (hidden * weights).sum(axis=1) / weights.sum(axis=1)
        # Unit length, so a dot product is the cosine similarity.
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        return np.asarray(vectors / np.maximum(norms, 1e-12), dtype=np.float32)


class CrossEncoder(OnnxModel):
    """Cross-encoder: (query, passage) -> relevance logit (higher = more relevant)."""

    def score(self, pairs: Sequence[tuple[str, str]]) -> FloatArray:
        if self.spec.pooling != "none":
            raise ValueError(f"{self.name} is an encoder, not a cross-encoder")
        scores = np.zeros(len(pairs), dtype=np.float32)
        for batch in self._batches(len(pairs), [len(q) + len(p) for q, p in pairs]):
            encodings = self.tokenizer.encode_batch([pairs[i] for i in batch])
            logits, _mask = self._run(encodings)
            scores[batch] = logits[:, 0]
        return scores


class NLIModel(OnnxModel):
    """Pair classifier: (premise, hypothesis) -> class probabilities.

    The premise (evidence) comes first and the hypothesis (claim) second, the
    order the model was trained with. If a pair is longer than max_length,
    the tokenizer cuts tokens from the longer text, normally the evidence, so
    the claim is kept whole.
    """

    def probabilities(self, pairs: Sequence[tuple[str, str]]) -> FloatArray:
        if not self.spec.labels:
            raise ValueError(f"{self.name} is not a pair classifier")
        probs = np.zeros((len(pairs), len(self.spec.labels)), dtype=np.float32)
        for batch in self._batches(len(pairs), [len(a) + len(b) for a, b in pairs]):
            logits, _mask = self._run(self.tokenizer.encode_batch([pairs[i] for i in batch]))
            probs[batch] = softmax(logits)
        return probs


def softmax(logits: FloatArray) -> FloatArray:
    """Logits -> probabilities per row. Subtracting the row maximum first keeps
    exp() from overflowing and does not change the result."""
    shifted = np.exp(logits - logits.max(axis=1, keepdims=True))
    return np.asarray(shifted / shifted.sum(axis=1, keepdims=True), dtype=np.float32)
