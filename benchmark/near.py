"""Paired repeat-only study on camera controls and native Wan outputs."""
from run import SOURCE, cases, download, decode, analyze, HERE
import json
import tempfile
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
import numpy as np

WAN = "https://raw.githubusercontent.com/kennycason/wan2.1-mps/98cc21c61fd65b679c4e6c08e248e4ef9d1e07d3/output/"
NAMES = ["jungle_walk_1.3b_3sec.mp4","jungle_walk_small_01.mp4","output_video_14b.mp4"]


def compare(data, target):
    r = analyze(data)
    return dict(expected=target, exact=r["repeats"], near=r["nearRepeats"])


def totals(rows):
    counts = {}
    for mode in ("exact","combined"):
        tp = fp = fn = 0
        for row in rows:
            expected = set(row["expected"])
            found = set(row["exact"])
            if mode == "combined":
                found.update(row["near"])
            tp += len(expected & found)
            fp += len(found - expected)
            fn += len(expected - found)
        counts[mode] = dict(tp=tp, fp=fp, fn=fn)
    return counts


def measure(tmp):
    camera, generated, sources = [], [], []
    for name in SOURCE["paths"]:
        path = tmp / Path(name).name
        download(name,path)
        for case,data,_,target in cases(decode(path,24)):
            camera.append(dict(name=name,case=case,**compare(data,target)))
    for name in NAMES:
        path = tmp/name
        with urlopen(WAN+name,timeout=40) as src:
            body=src.read(20000001)
        if len(body)>20000000:
            raise ValueError("Source too large")
        path.write_bytes(body)
        frames=decode(path,native=True)
        if len(frames)<16:
            raise ValueError("Source too short")
        original=analyze(frames,hz=None)
        sources.append(dict(url=WAN+name,sha256=sha256(body).hexdigest(),
                            frames=len(frames),exact=original["repeats"],near=original["nearRepeats"]))
        # Only score known modified transitions. Leave natural events unlabeled.
        for amplitude in (0,1,2,5):
            data=frames[8:14].copy()
            data[:]=data[0].copy()
            rng=np.random.default_rng(130)
            noise=rng.integers(-1,2,size=data[1:].shape,dtype=np.int16)
            noise[rng.random(noise.shape)>.08]=0
            data[1:]=np.clip(data[1:].astype(np.int16)+noise*amplitude,0,255)
            generated.append(dict(name=name,noise=amplitude,**compare(data,list(range(1,6)))))
    return dict(camera=totals(camera),wan=totals(generated),sources=sources,
                cameraCases=camera,wanCases=generated)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as td:
        out=measure(Path(td))
    payload=json.dumps(out,separators=(",",":"))
    print("NEAR",out["camera"],out["wan"])
    Path("near-results.json").write_text(payload+"\n")
    for i in range(0,len(payload),2000):
        print("NEAR_PART",payload[i:i+2000])
