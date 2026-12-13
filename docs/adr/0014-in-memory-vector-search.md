# 0014: In-memory exact vector search with NumPy instead of FAISS

- **Status:** accepted (changes the default in the original plan)
- **Date:** 2026-12-13
- **Milestone:** M0 (implemented in M3)

## Context
The plan defaulted to an in-memory FAISS index per request. Each request has only the passages of its own sources: typically tens to a few hundred vectors of a few hundred dimensions.

## Decision
Use exact search with NumPy: normalise vectors, compute one matrix product of claim vectors against passage vectors, take the top-k per claim. No index library.

Reason for changing the default: at a few hundred vectors, brute-force search is a single small matrix multiply, exact (no approximation error), and needs no extra dependency. FAISS's advantages (approximate search over millions of vectors) do not apply to per-request indexes.

## Alternatives considered
| Option | Why rejected |
|---|---|
| FAISS (in-memory) | Adds a compiled dependency for no speed or accuracy gain at our size; its exact `IndexFlatIP` does the same matrix product. |
| pgvector / Qdrant / Pinecone | Persistent vector databases solve a problem we do not have: our corpus is per request and thrown away afterwards. |

## Consequences
Simpler code and image. If GroundCheck ever searches a large shared corpus (see SYSTEM_DESIGN), an ANN index would be needed then; the retrieval interface keeps that swap local.

## How I would explain this in an interview
I measured the problem size first: a few hundred vectors per request. At that size exact search is one matrix multiplication, so FAISS would only add a dependency. I would switch to an approximate index only if the corpus became shared and large.
