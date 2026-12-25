"""Evaluate fixed screening signals against Video-Bench human ratings.

Use local authorized video files; this script does not download gated data.
"""
import argparse
from collections import defaultdict
from hashlib import sha1
from itertools import combinations
import json
from pathlib import Path
from statistics import mean
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mediaguard.temporal import analyze, decode
from benchmark.external import digest

ANNOTATION_REVISION = "d40b917c4238011aea27d24f85b1e3bf996715bd"
ANNOTATION_BLOB = "d6535c6b43a04fdb9ebe4619db9752661d288b46"


def annotations(path, media_root, limit=None):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise ValueError("Expected a nonempty Video-Bench annotations list")
    if limit is not None and limit < 1:
        raise ValueError("Limit must be positive")
    root = media_root.resolve()
    seen = set()
    rows = []
    for index, item in enumerate(data[:limit]):
        videos, ratings = item["videos"], item["human_anno"]
        if not videos or set(videos) != set(ratings):
            raise ValueError(f"Model mismatch at item {index}")
        for scores in ratings.values():
            if not isinstance(scores, list) or not scores or any(
                type(score) not in (int, float) or not 0 <= score <= 5 for score in scores
            ):
                raise ValueError(f"Invalid 0–5 source rating at item {index}")
        counts = {len(scores) for scores in ratings.values()}
        if len(counts) != 1:
            raise ValueError(f"Unequal rater counts at item {index}")
        # Pinned source uses zero only across every model in a rater slot.
        # Treat such slots as missing, not as evidence of bad quality.
        excluded = []
        for slot, values in enumerate(zip(*ratings.values())):
            if all(v == 0 for v in values):
                excluded.append(slot)
            elif any(v == 0 for v in values):
                raise ValueError(f"Ambiguous partial-zero rater slot at item {index}")
        if len(excluded) == counts.pop():
            raise ValueError(f"No nonzero ratings at item {index}")
        for model in sorted(videos):
            rel = videos[model]
            if Path(rel).is_absolute():
                raise ValueError("Absolute video path")
            path = (root / rel).resolve()
            if not path.is_relative_to(root) or path.suffix.lower() != ".mp4":
                raise ValueError("Invalid relative video path")
            if path in seen:
                raise ValueError(f"Duplicate video: {rel}")
            seen.add(path)
            scores = [score for i, score in enumerate(ratings[model]) if i not in excluded]
            if not path.is_file():
                raise FileNotFoundError(f"Missing annotated file: {rel}")
            rows.append({"item": index, "model": model, "video": rel,
                         "rating": mean(scores), "rating_count": len(scores),
                         "excluded_zero_ratings": len(excluded), "path": path})
    return rows


def pairwise(rows, key):
    """Within-item rank agreement; human ties excluded, detector ties half credit."""
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["item"]].append(row)
    correct = wrong = tied = human_ties = 0
    for group in grouped.values():
        for a, b in combinations(group, 2):
            actual = a["rating"] - b["rating"]
            pred = a[key] - b[key]  # larger means better
            if actual == 0:
                human_ties += 1
            elif pred == 0:
                tied += 1
            elif pred * actual > 0:
                correct += 1
            else:
                wrong += 1
    n = correct + wrong + tied
    return {"pairs": n, "correct": correct, "wrong": wrong, "detector_ties": tied,
            "excluded_human_ties": human_ties,
            "agreement": (correct + .5*tied)/n if n else None,
            "constant_baseline": .5 if n else None}


def evaluate(annotation_file, root, limit=None):
    raw = annotation_file.read_bytes()
    blob = sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    if blob != ANNOTATION_BLOB:
        raise ValueError("Annotation file differs from the pinned upstream Git blob")
    rows = annotations(annotation_file, root, limit)
    for row in rows:
        path = row.pop("path")
        frames = decode(path, native=True)
        report = analyze(frames, "standard", hz=None)
        # Freeze and brightness signals are proxies, not semantic similarity.
        row.update(sha256=digest(path), samples=len(frames),
                   consistency=report["consistency"],
                   flicker_quality=1-len(report["flicker"])/(len(frames)-1),
                   repeat_quality=1-len(report["repeats"])/(len(frames)-1))
    return {
        "schema_version": 1,
        "source": "Video-Bench temporal_consistency human ratings",
        "annotation_sha256": digest(annotation_file),
        "upstream_revision": ANNOTATION_REVISION,
        "upstream_blob": ANNOTATION_BLOB,
        "limit": limit, "items": len({r["item"] for r in rows}), "clips": len(rows),
        "excluded_zero_ratings": sum(r["excluded_zero_ratings"] for r in rows),
        "ffmpeg": subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0],
        "numpy": np.__version__,
        "metrics": {k: pairwise(rows, k) for k in
                    ("consistency", "flicker_quality", "repeat_quality")},
        "rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--annotations", required=True, type=Path)
    parser.add_argument("--media-dir", required=True, type=Path)
    parser.add_argument("--limit-items", type=int, help="First N annotation items, all models per item")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = evaluate(args.annotations, args.media_dir, args.limit_items)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write("\n")
    print(json.dumps(result["metrics"], indent=2))


if __name__ == "__main__":
    main()
