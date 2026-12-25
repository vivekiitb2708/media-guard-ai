"""Screen published AI-generated exports without inventing ground-truth labels."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mediaguard.temporal import HZ, PROFILES, analyze, decode

MANIFEST = Path(__file__).with_name("external_sources.json")
MAX_BYTES = 20_000_000


def digest(path):
    with path.open("rb") as stream:
        h = sha256()
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def download(manifest, clip, path):
    url = (f"https://raw.githubusercontent.com/{manifest['repository']}/"
           f"{manifest['revision']}/{clip['path']}")
    size = 0
    with urlopen(url, timeout=60) as response, path.open("xb") as stream:
        while chunk := response.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_BYTES:
                raise ValueError("Source exceeds download limit")
            stream.write(chunk)


def probe(path):
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,avg_frame_rate,nb_frames:format=duration",
        "-of", "json", str(path)
    ], text=True, timeout=30)
    data = json.loads(raw)
    return {**data["streams"][0], "duration_s": float(data["format"]["duration"])}


def screening(frames, hz):
    results = {}
    for profile in PROFILES:
        report = analyze(frames, profile, hz=hz)
        results[profile] = {key: report[key] for key in
                            ("samples", "hz", "repeats", "flicker", "consistency")}
    return results


def evaluate(manifest, folder, fetch=False):
    rows = []
    for clip in manifest["clips"]:
        path = folder / Path(clip["path"]).name
        if fetch:
            download(manifest, clip, path)
        if digest(path) != clip["sha256"]:
            raise ValueError(f"Source checksum mismatch: {clip['id']}")
        rows.append({
            "id": clip["id"], "source_path": clip["path"], "sha256": clip["sha256"],
            "metadata": probe(path), "sampled": screening(decode(path), HZ),
            "native": screening(decode(path, native=True), None),
        })
    return {
        "schema_version": 1, "evaluation": "unlabeled model-output screening",
        "source": manifest, "ground_truth": None,
        "ffmpeg": subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0],
        "numpy": np.__version__, "clips": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--media-dir", type=Path, help="Folder containing numbered MP4s")
    source.add_argument("--download", action="store_true", help="Fetch the pinned public examples")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text())
    if args.download:
        with TemporaryDirectory() as tmp:
            result = evaluate(manifest, Path(tmp), fetch=True)
    else:
        result = evaluate(manifest, args.media_dir)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write("\n")
    for row in result["clips"]:
        sampled, native = (row[k]["standard"] for k in ("sampled", "native"))
        print(f"{row['id']}: sampled repeats {len(sampled['repeats'])}/{sampled['samples']-1}; "
              f"native repeats {len(native['repeats'])}/{native['samples']-1}")


if __name__ == "__main__":
    main()
