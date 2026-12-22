"""Run the pre-registered 70-clip Video-Bench pilot from an authorized action.zip."""
import argparse
from collections import Counter
from hashlib import sha1
import json
from pathlib import Path, PurePosixPath
import shutil
import stat
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from benchmark.external import digest
from benchmark.human_eval import ANNOTATION_BLOB, evaluate

DATASET = "Video-Bench/Video-Bench_videos"
REVISION = "9000d1e14055106c8b8383c59e48da3d31648225"
ARCHIVE = "action.zip"
ITEMS = 10
CLIPS = 70
MAX_CLIP_BYTES = 64 * 1024 * 1024


def pilot_paths(annotation_file):
    raw = annotation_file.read_bytes()
    blob = sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    if blob != ANNOTATION_BLOB:
        raise ValueError("Annotation file differs from the pinned upstream Git blob")
    data = json.loads(raw)
    paths = [path for item in data[:ITEMS] for path in item["videos"].values()]
    if len(paths) != CLIPS or len(set(paths)) != CLIPS:
        raise ValueError("Expected 70 distinct pilot video paths")
    return paths


def extract_pilot(archive, paths, root):
    """Extract only explicitly listed MP4s; never extract arbitrary ZIP paths."""
    with ZipFile(archive) as z:
        counts = Counter(z.namelist())
        selected = []
        for rel in paths:
            p = PurePosixPath(rel)
            if (p.is_absolute() or ".." in p.parts or "\\" in rel or
                    len(p.parts) < 3 or p.parts[0] != "action" or
                    p.suffix.lower() != ".mp4"):
                raise ValueError(f"Invalid pilot path: {rel}")
            # Allow either action/model/file.mp4 or model/file.mp4 in the archive.
            candidates = [rel, str(PurePosixPath(*p.parts[1:]))]
            matches = [name for name in candidates for _ in range(counts[name])]
            if len(matches) != 1:
                raise ValueError(f"Missing or ambiguous archive member: {rel}")
            info = z.getinfo(matches[0])
            mode = info.external_attr >> 16
            if (info.is_dir() or stat.S_ISLNK(mode) or
                    not 0 < info.file_size <= MAX_CLIP_BYTES):
                raise ValueError(f"Invalid archive member: {rel}")
            selected.append((info, root.joinpath(*p.parts)))
        for info, dest in selected:
            dest.parent.mkdir(parents=True, exist_ok=True)
            # Use the validated annotation path, not the archive member's path.
            with z.open(info) as source, dest.open("xb") as target:
                shutil.copyfileobj(source, target)


def run(archive, annotation_file):
    paths = pilot_paths(annotation_file)
    with TemporaryDirectory(prefix="videobench-pilot-") as folder:
        root = Path(folder)
        extract_pilot(archive, paths, root)
        report = evaluate(annotation_file, root, ITEMS)
    if (report["items"], report["clips"]) != (ITEMS, CLIPS):
        raise ValueError("Unexpected pilot size")
    report["media_source"] = {
        "dataset": DATASET, "revision": REVISION, "archive": ARCHIVE,
        "archive_sha256": digest(archive),
        "selection": "first 10 pinned annotation items; every model; no tuning",
    }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    report = run(args.archive, args.annotations)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2, allow_nan=False)
        output.write("\n")
    print(json.dumps(report["metrics"], indent=2))


if __name__ == "__main__":
    main()
