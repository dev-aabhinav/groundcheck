"""Build the retrieval benchmark (FEVER claims vs a few Wikipedia pages).

    uv run python eval/prepare_retrieval.py            # download dump if needed, build missing
    uv run python eval/prepare_retrieval.py --rebuild  # rebuild manifests (changes the benchmark!)

Downloads the pinned FEVER Wikipedia dump (BEIR copy, 1.9 GB, once), writes the committed
manifests eval/splits/fever_retrieval_{dev,test}.jsonl (+ .meta.json), and the
git-ignored page texts data/derived/fever_retrieval_{split}_pages.jsonl whose
SHA-256 is recorded in the meta file. After this, the 1.9 GB dump can be
deleted; loading only needs the small page files.
"""

import argparse

from common import RAW_DIR, REPO, SEED, SPLITS_DIR

from groundcheck.evaluation.datasets import SPLITS, fever_retrieval
from groundcheck.evaluation.sources import RAW_FILES, download, sha256_of
from groundcheck.evaluation.splits import write_json, write_jsonl

DERIVED_DIR = REPO / "data" / "derived"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()

    todo = [
        s
        for s in SPLITS
        if args.rebuild or not (SPLITS_DIR / f"fever_retrieval_{s}.jsonl").exists()
    ]
    if not todo:
        print("manifests exist; use --rebuild to rebuild")
        return
    for key, spec in RAW_FILES.items():
        if spec.group == "wiki":
            print(f"download {key} ... ", end="", flush=True)
            download(key, RAW_DIR)
            print("ok (checksum verified)")
    for split in todo:
        rows, stats, pages = fever_retrieval.build_manifest(
            split, SPLITS_DIR / f"fever_{split}.jsonl", SEED, RAW_DIR
        )
        pages_file = DERIVED_DIR / f"fever_retrieval_{split}_pages.jsonl"
        write_jsonl(
            pages_file,
            ({"id": p, "title": t, "text": x} for p, (t, x) in sorted(pages.items())),
        )
        stats["pages_file"] = str(pages_file.relative_to(REPO))
        stats["pages_sha256"] = sha256_of(pages_file)
        manifest = SPLITS_DIR / f"fever_retrieval_{split}.jsonl"
        write_jsonl(manifest, rows)
        write_json(manifest.with_suffix(".meta.json"), stats)
        print(f"built {manifest.name}: {stats['queries']} queries, {stats['distinct_pages']} pages")


if __name__ == "__main__":
    main()
