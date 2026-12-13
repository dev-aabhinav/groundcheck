"""Download the pinned raw datasets and build the frozen split manifests.

    uv run python eval/prepare_data.py            # download; build missing manifests
    uv run python eval/prepare_data.py --rebuild  # rebuild manifests (changes the benchmark!)

Manifests are committed. Rebuilding them changes which examples are evaluated,
so it should happen only with a recorded reason (see docs/EVALUATION.md).
"""

import argparse

from common import (
    FEVER_SIZES,
    RAGTRUTH_RESPONSES_PER_TASK,
    RAW_DIR,
    SEED,
    SPLITS_DIR,
)

from groundcheck.evaluation.datasets import SPLITS, fever, manifest_path, ragtruth
from groundcheck.evaluation.sources import RAW_FILES, download
from groundcheck.evaluation.splits import write_json, write_jsonl


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true", help="overwrite existing manifests")
    args = parser.parse_args()

    for key, spec in RAW_FILES.items():
        if spec.group != "core":
            continue  # large optional files are fetched by the script that needs them
        print(f"download {key} ... ", end="", flush=True)
        download(key, RAW_DIR)
        print("ok (checksum verified)")

    for split in SPLITS:
        for dataset in ("fever", "ragtruth"):
            path = manifest_path(SPLITS_DIR, dataset, split)
            if path.exists() and not args.rebuild:
                print(f"keep {path.name} (exists)")
                continue
            if dataset == "fever":
                rows, stats = fever.build_manifest(split, FEVER_SIZES[split], SEED, RAW_DIR)
            else:
                rows, stats = ragtruth.build_manifest(
                    split, RAGTRUTH_RESPONSES_PER_TASK[split], SEED, RAW_DIR
                )
            write_jsonl(path, rows)
            write_json(path.with_suffix(".meta.json"), stats)
            print(f"built {path.name}: {len(rows)} examples")


if __name__ == "__main__":
    main()
