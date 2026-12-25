"""Pinned, prompt-disjoint Video-Bench exploratory ranking experiment."""
import argparse
from collections import defaultdict
from hashlib import sha1, sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from benchmark.external import digest
from benchmark.human_eval import ANNOTATION_BLOB, ANNOTATION_REVISION, pairwise
from benchmark.temporal_ranker import FEATURES, features, fit_ranker, predict
from benchmark.videobench_pilot import DATASET, REVISION, ARCHIVE, extract_pilot
from mediaguard.temporal import analyze, decode

SALT = "mediaguard-videobench-prompt-split-v1"
N_DEV = 12
N_TEST = 8
N_BOOT = 2000
BOOT_SEED = 20261223
ARCHIVE_SHA256 = "1204cdc55f1215ca13cffedb948052e50398f5d2b96db10349798c318c3fe642"


def split(data):
    by_prompt = defaultdict(list)
    for i, item in enumerate(data):
        by_prompt[item["prompt_en"]].append(i)
    excluded = {row["prompt_en"] for row in data[:10]}
    rest = sorted(set(by_prompt) - excluded,
                  key=lambda p: (sha256((SALT + "\n" + p).encode()).hexdigest(), p))
    dev, test = rest[:N_DEV], rest[N_DEV:N_DEV+N_TEST]
    if len(dev) != N_DEV or len(test) != N_TEST or any(len(by_prompt[p]) != 3 for p in dev + test):
        raise ValueError("Unexpected prompt structure")
    return {
        "excluded_pilot_prompts": sorted(excluded),
        "development_prompts": dev, "heldout_prompts": test,
        "development_items": sorted(i for p in dev for i in by_prompt[p]),
        "heldout_items": sorted(i for p in test for i in by_prompt[p]),
    }


def rating_info(item, model):
    ratings = np.asarray([item["human_anno"][m] for m in sorted(item["videos"])], dtype=float)
    if ratings.ndim != 2 or not np.isfinite(ratings).all() or np.any((ratings < 0) | (ratings > 5)):
        raise ValueError("Invalid rating matrix")
    missing = (ratings == 0).all(axis=0)
    if np.any((ratings == 0).any(axis=0) & ~missing) or missing.all():
        raise ValueError("Invalid partial or fully missing rater slots")
    scores = ratings[sorted(item["videos"]).index(model), ~missing]
    return {"rating": float(scores.mean()), "rating_count": int(len(scores)), "excluded_zero_ratings": int(missing.sum())}


def cluster_ci(rows, metric):
    """Resample whole held-out prompts, preserving dependent model comparisons."""
    by_prompt = defaultdict(list)
    for row in rows:
        by_prompt[row["prompt"]].append(row)
    counts = []
    for p in sorted(by_prompt):
        stats = pairwise(by_prompt[p], metric)
        counts.append([stats["correct"] + .5 * stats["detector_ties"], stats["pairs"]])
    counts = np.asarray(counts)
    rng = np.random.default_rng(BOOT_SEED)
    sampled = counts[rng.integers(0, len(counts), size=(N_BOOT, len(counts)))].sum(axis=1)
    valid = sampled[:, 1] > 0
    if not valid.any():
        raise ValueError("No evaluable bootstrap resamples")
    interval = np.quantile(sampled[valid, 0] / sampled[valid, 1], [.025, .975])
    return {"lower": float(interval[0]), "upper": float(interval[1]), "resamples": int(valid.sum()),
            "unit": "prompt", "seed": BOOT_SEED}


def run(archive, annotation_file):
    raw = annotation_file.read_bytes()
    if sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() != ANNOTATION_BLOB:
        raise ValueError("Annotation Git blob mismatch")
    archive_digest = digest(archive)
    if archive_digest != ARCHIVE_SHA256:
        raise ValueError("Archive differs from the verified pilot source")
    data = json.loads(raw)
    partition = split(data)
    indices = partition["development_items"] + partition["heldout_items"]
    paths = [p for i in indices for p in data[i]["videos"].values()]
    if len(paths) != (N_DEV + N_TEST) * 3 * 7 or len(set(paths)) != len(paths):
        raise ValueError("Unexpected sample size or duplicate path")
    rows = []
    train_set = set(partition["development_items"])
    with TemporaryDirectory(prefix="videobench-holdout-") as tmp:
        root = Path(tmp)
        extract_pilot(archive, paths, root)
        for i in indices:
            item = data[i]
            if len(item["videos"]) != 7 or set(item["videos"]) != set(item["human_anno"]):
                raise ValueError("Unexpected model set")
            for model, rel in sorted(item["videos"].items()):
                file = root / rel
                frames = decode(file, native=True)
                base = analyze(frames, "standard", hz=None)["consistency"]
                rows.append({"split": "development" if i in train_set else "heldout",
                             "item": i, "prompt": item["prompt_en"], "model": model,
                             "video": rel, "sha256": digest(file), "samples": len(frames),
                             "baseline": base, "constant": 0.,
                             "features": features(frames).tolist()})
    development = [r for r in rows if r["split"] == "development"]
    heldout = [r for r in rows if r["split"] == "heldout"]
    # Fit only on development labels. Do not read held-out ratings until predictions are fixed.
    for row in development:
        row.update(rating_info(data[row["item"]], row["model"]))
    fitted = fit_ranker([r["features"] for r in development],
                        [r["rating"] for r in development], [r["item"] for r in development])
    for row, pred in zip(rows, predict([r["features"] for r in rows], fitted)):
        row["ranker"] = float(pred)
    for row in heldout:
        row.update(rating_info(data[row["item"]], row["model"]))
    metrics = {}
    for group, subset in [("development",development),("heldout",heldout)]:
        metrics[group] = {key: pairwise(subset, key) for key in ("ranker","baseline","constant")}
        if group == "heldout":
            for key in metrics[group]:
                metrics[group][key]["prompt_bootstrap_95pct"] = cluster_ci(subset, key)
    # Compare paired differences on identical prompts in the held-out set.
    by_prompt = defaultdict(list)
    for row in heldout:
        by_prompt[row["prompt"]].append(row)
    diff_counts = []
    for p in sorted(by_prompt):
        a, b = pairwise(by_prompt[p], "ranker"), pairwise(by_prompt[p], "baseline")
        assert a["pairs"] == b["pairs"]
        diff_counts.append([a["correct"]+.5*a["detector_ties"]-b["correct"]-.5*b["detector_ties"], a["pairs"]])
    dc = np.asarray(diff_counts)
    rng = np.random.default_rng(BOOT_SEED)
    sums = dc[rng.integers(0,len(dc),size=(N_BOOT,len(dc)))].sum(axis=1)
    valid = sums[:,1] > 0
    delta_ci = np.quantile(sums[valid,0]/sums[valid,1],[.025,.975])
    return {"schema_version": 1, "protocol": SALT, "annotation_sha256": digest(annotation_file),
            "annotation_revision": ANNOTATION_REVISION, "annotation_blob": ANNOTATION_BLOB,
            "media_source": {"dataset":DATASET,"revision":REVISION,"archive":ARCHIVE,"archive_sha256":archive_digest},
            "partition":partition, "development_clips":len(development), "heldout_clips":len(heldout),
            "model":fitted, "metrics":metrics,
            "heldout_delta_vs_baseline":{"estimate":metrics["heldout"]["ranker"]["agreement"]-metrics["heldout"]["baseline"]["agreement"],
                                          "prompt_bootstrap_95pct":[float(x) for x in delta_ci]},
            "ffmpeg":subprocess.check_output(["ffmpeg","-version"],text=True).splitlines()[0],
            "numpy":np.__version__, "rows":rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    result = run(args.archive, args.annotations)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result,out,separators=(",",":"),allow_nan=False)
        out.write("\n")
    print(json.dumps({k:v for k,v in result.items() if k != "rows"},indent=2,allow_nan=False))


if __name__ == "__main__":
    main()
