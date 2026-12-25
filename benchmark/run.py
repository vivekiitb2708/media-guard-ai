"""Rebuild the controlled benchmark from an exact upstream revision."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.request import urlopen

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mediaguard.temporal import PROFILES, decode, analyze

HERE = Path(__file__).resolve().parent
SOURCE = json.loads((HERE / "sources.json").read_text())


def download(name, destination):
    url = f"https://raw.githubusercontent.com/{SOURCE['repository']}/{SOURCE['revision']}/{name}"
    digest = sha256()
    with urlopen(url, timeout=60) as response, destination.open("wb") as out:
        while chunk := response.read(1024*1024):
            digest.update(chunk)
            out.write(chunk)
    expected = json.loads((HERE / "checksums.json").read_text())
    if digest.hexdigest() != expected[name]:
        raise ValueError(f"Unexpected source bytes for {name}")
    return digest.hexdigest()


def cases(base):
    """Yield name, pixels, expected flicker transitions, expected repeats."""
    yield "control", base, [], []
    for amplitude in (8, 16, 32):
        frames = base.copy()
        frames[5:12:2] = np.minimum(255, frames[5:12:2].astype(int)+amplitude)
        yield f"pulse-{amplitude}", frames, list(range(5, 13)), []
    for length in (1, 5):
        frames = base.copy()
        frames[14:14+length] = base[13]
        yield f"hold-{length}", frames, [], list(range(14, 14+length))
    flash = base.copy()
    flash[8] = 255
    yield "flash", flash, [], []
    fade = base.copy()
    fade[12:] = np.minimum(255, fade[12:].astype(int)+40)
    yield "step", fade, [], []
    # Editorial alternation is intentional even when it resembles an artifact.
    edit = base.copy()
    edit[5:12:2] = np.minimum(255, edit[5:12:2].astype(int)+10)
    yield "intentional-edit", edit, [], []
    noisy = base.copy()
    for i in range(14, 19):
        noisy[i] = base[13]
        noisy[i, 0, i] ^= 1
    yield "noisy-hold", noisy, [], list(range(14, 19))


def score(rows, profile, kinds):
    tp = fp = fn = tn = 0
    for row in rows:
        for kind in kinds:
            truth = set(row["expected"][kind])
            found = set(row["observed"][profile][kind])
            tp += len(truth & found)
            fp += len(found - truth)
            fn += len(truth - found)
            tn += 23 - len(truth | found)

    def ratio(a, b):
        return round(a/b, 5) if b else None

    return dict(tp=tp, fp=fp, fn=fn, tn=tn, precision=ratio(tp,tp+fp),
                recall=ratio(tp,tp+fn), f1=ratio(2*tp,2*tp+fp+fn),
                accuracy=ratio(tp+tn,tp+tn+fp+fn))


def build(folder):
    rows, hashes = [], {}
    kinds = ["flicker", "repeats"]
    for name in SOURCE["paths"]:
        path = folder / Path(name).name
        hashes[name] = download(name, path)
        frames = decode(path, 24)
        if len(frames) != 24:
            raise ValueError(f"Short clip {name}")
        for case, data, pulse, hold in cases(frames):
            row = dict(source=name, case=case, expected=dict(flicker=pulse, repeats=hold), observed={})
            for profile in PROFILES:
                report = analyze(data, profile)
                row["observed"][profile] = {key: report[key] for key in kinds}
            rows.append(row)
    board = [dict(profile=p, jump=jump, overall=score(rows,p,kinds),
                  **{k:score(rows,p,[k]) for k in kinds}) for p,jump in PROFILES.items()]
    board.sort(key=lambda r: -r["overall"]["f1"])
    return dict(version="0.7.0", source=SOURCE, sha256=hashes, cases=len(rows),
                ffmpeg=subprocess.check_output(["ffmpeg","-version"], text=True).splitlines()[0],
                numpy=np.__version__, leaderboard=board, rows=rows)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        result = build(Path(tmp))
    output = json.dumps(result, separators=(",",":"))
    Path("results.json").write_text(output+"\n")
    print("BOARD", json.dumps(result["leaderboard"]))
    for i in range(0,len(output),3000):
        print("RESULT_PART",output[i:i+3000])
