"""Build the examples gallery by running the real pipeline on fixed inputs.

    uv run python eval/build_gallery.py      # writes web/src/data/examples.json

Newsroom analogy: a binder of past drafts with the desk's actual memos
clipped to them. The memos are not written for the binder: each one is what
the desk produced when the draft went round, with the date and the commit.

Two kinds of example:
- **Real AI answers** from RAGTruth (MIT licence), with the passages the model
  was given. Chosen by a fixed rule, not by how well GroundCheck does: in our
  RAGTruth dev split, in manifest order, QA responses only, the first two that
  human annotators marked as containing a hallucination and the first two
  they did not. The human-marked spans are shown next to our verdicts, so
  disagreements are visible.
- **Constructed examples** (eval/gallery/constructed.json): short answers and
  source texts we wrote to show one problem each (a satire source, wrong
  footnotes, a contradiction). Their URLs use the reserved `.example` domain,
  so no real site is imitated.

The reports come from the free default pipeline (rule-based claims, NLI
xsmall), the same code that serves POST /check in demo mode.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path
from typing import Any

from common import RAW_DIR, REPO, SPLITS_DIR, command_line

from groundcheck.claims.rule_based import RuleBasedExtractor
from groundcheck.config import Settings
from groundcheck.evaluation.runner import git_state
from groundcheck.evaluation.sources import raw_path
from groundcheck.evaluation.splits import read_jsonl
from groundcheck.pipeline import Checker, SourceInput
from groundcheck.schemas import Source
from groundcheck.verifiers.factory import make_verifier

OUT = REPO / "web" / "src" / "data" / "examples.json"
CONSTRUCTED = REPO / "eval" / "gallery" / "constructed.json"
PER_GROUP = 2  # with and without human-marked hallucinations
_PASSAGE = re.compile(r"passage \d+:", re.IGNORECASE)


def ragtruth_examples() -> list[dict[str, Any]]:
    wanted: list[str] = []
    for entry in read_jsonl(SPLITS_DIR / "ragtruth_dev.jsonl"):
        if entry["response_id"] not in wanted:
            wanted.append(entry["response_id"])
    responses = {r["id"]: r for r in read_jsonl(raw_path("ragtruth/response.jsonl", RAW_DIR))}
    sources = {
        s["source_id"]: s for s in read_jsonl(raw_path("ragtruth/source_info.jsonl", RAW_DIR))
    }
    picked: dict[bool, list[dict[str, Any]]] = {True: [], False: []}
    for rid in wanted:
        response = responses[rid]
        source = sources[response["source_id"]]
        if source["task_type"] != "QA":
            continue
        flagged = bool(response["labels"])
        if len(picked[flagged]) == PER_GROUP:
            continue
        info = source["source_info"]
        passages = [p.strip() for p in _PASSAGE.split(info["passages"]) if p.strip()]
        answer = response["response"]
        picked[flagged].append(
            {
                "id": f"ragtruth-{rid}",
                "kind": "real",
                "title": f"Real AI answer: “{info['question'].strip().rstrip('?')}?”",
                "why": (
                    "A real answer written by a language model from the passages below "
                    f"(model: {response['model']}). Human annotators "
                    + (
                        "marked part of it as not supported by the passages."
                        if flagged
                        else "found nothing unsupported in it."
                    )
                ),
                "answer": answer,
                "sources": [
                    {"title": f"Passage {i}", "text": p} for i, p in enumerate(passages[:5], 1)
                ],
                "human_labels": [
                    {"start": lab["start"], "end": lab["end"], "type": lab["label_type"]}
                    for lab in response["labels"]
                ],
                "provenance": f"RAGTruth response {rid} (MIT licence), dev split",
            }
        )
        if all(len(v) == PER_GROUP for v in picked.values()):
            break
    return picked[True] + picked[False]


def constructed_examples() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = json.loads(CONSTRUCTED.read_text())
    for item in items:
        item["kind"] = "constructed"
        item["human_labels"] = []
        item["provenance"] = "Constructed for this gallery: answer and source texts written by us"
    return items


def main() -> None:
    git = git_state()
    verifier = make_verifier("nli", Settings())
    checker = Checker(RuleBasedExtractor(), verifier)
    examples = constructed_examples() + ragtruth_examples()
    for item in examples:
        inputs = [
            SourceInput(Source(id=str(i), text=s["text"], url=s.get("url"), title=s.get("title")))
            for i, s in enumerate(item["sources"], 1)
        ]
        report = checker.check(item["answer"], inputs)
        # Timing depends on the machine and would make the file change on every
        # rebuild; the latency benchmark is the place for timing.
        item["report"] = report.model_copy(
            update={"meta": report.meta.model_copy(update={"seconds": 0.0})}
        ).model_dump(mode="json")
    data = {
        "note": (
            "Reports produced by eval/build_gallery.py with the free default pipeline. "
            "Real answers come from RAGTruth (MIT); constructed ones were written for "
            "this gallery."
        ),
        "generated": {
            "date": dt.datetime.now(dt.UTC).strftime("%Y-%m-%d"),
            "commit": git["commit"][:7],
            "dirty": git["dirty"],
            "command": command_line(),
            "verifier": f"{verifier.name} v{verifier.version}",
        },
        "examples": examples,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {Path(OUT).relative_to(REPO)} with {len(examples)} examples")
    for item in examples:
        s = item["report"]["summary"]
        print(
            f"  {item['id']}: {s['n_supported']}/{s['n_claims']} supported, "
            f"{s['n_contradicted']} contradicted, fixes={len(item['report']['fixes'])}"
        )


if __name__ == "__main__":
    main()
