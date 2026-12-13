"""Small open transformer models run with ONNX Runtime on CPU (ADRs 0010, 0011, 0025).

We use the official ONNX exports published in each model's Hugging Face repo,
pinned to a commit, and run them with `onnxruntime` and the `tokenizers`
library. This avoids PyTorch entirely: a much smaller install and Docker image,
and the same runtime the NLI verifier will use in M4.

Two kinds of model:
- an *encoder* (bi-encoder) turns one text into one vector; similar meanings
  give vectors pointing the same way;
- a *cross-encoder* reads a (query, passage) pair together and outputs one
  relevance score. More accurate, but it must run once per pair.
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


class TextEncoder(Protocol):
    """Anything that embeds texts; tests use a tiny fake instead of a real model."""

    name: str
    spec: ModelSpec

    def encode(self, texts: Sequence[str], *, queries: bool = False) -> FloatArray: ...


class PairScorer(Protocol):
    name: str
    spec: ModelSpec

    def score(self, pairs: Sequence[tuple[str, str]]) -> FloatArray: ...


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

    def _run(self, encodings: list[Encoding]) -> tuple[FloatArray, NDArray[np.int64]]:
        ids = np.array([e.ids for e in encodings], dtype=np.int64)
        mask = np.array([e.attention_mask for e in encodings], dtype=np.int64)
        types = np.array([e.type_ids for e in encodings], dtype=np.int64)
        feeds = {"input_ids": ids, "attention_mask": mask, "token_type_ids": types}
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
