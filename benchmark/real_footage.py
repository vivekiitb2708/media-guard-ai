"""Plant known faults in one real phone clip and record what the scanner reports.

Usage: python benchmark/real_footage.py CLIP.mp4
CLIP is orientation/h1920_w1080_f30_a9-16_r270.mp4 from shotstack/test-media (CC0),
revision b790a2b72325feecd189291c52663ed8123b1839.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mediaguard import scanner as mediaguard  # noqa: E402

# name: (video filter, audio filter, video bitrate options, expected rule)
CASES = {
    "clean": ("null", "anull", ("-crf", "18"), None),
    "black 1 s": ("drawbox=t=fill:c=black:enable='between(t,3,4)'", "anull", ("-crf", "18"), "black"),
    "freeze 1.5 s": ("loop=loop=44:size=1:start=150,setpts=N/30/TB", "anull", ("-crf", "18"), "freeze"),
    "mute 1.5 s": ("null", "volume=0:enable='between(t,8,9.5)':eval=frame", ("-crf", "18"), "silence"),
    "strong blur 4 s": ("gblur=sigma=10:enable='between(t,2,6)'", "anull", ("-crf", "18"), "blur"),
    "heavy noise 4 s": ("noise=alls=60:allf=t:enable='between(t,2,6)'", "anull", ("-crf", "18"), "noise"),
    "mild blur 4 s": ("gblur=sigma=3:enable='between(t,2,6)'", "anull", ("-crf", "18"), "blur"),
    "stutter 0.2 s": ("loop=loop=5:size=1:start=150,setpts=N/30/TB", "anull", ("-crf", "18"), "duplicates"),
    "300 kb/s video": ("null", "anull", ("-b:v", "300k"), "blocking"),
}


def main(source):
    with tempfile.TemporaryDirectory() as folder:
        for name, (video, audio, rate, expected) in CASES.items():
            path = Path(folder) / "case.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", source, "-vf", video, "-af", audio,
                            "-c:v", "libx264", "-preset", "veryfast", *rate, "-r", "30", "-c:a", "aac",
                            str(path)], check=True)
            found = [(x["rule"], x["start"], x["end"]) for x in mediaguard.scan(path)["findings"]]
            hit = not found if expected is None else expected in [x[0] for x in found]
            print(f"{name:<16} {'as expected' if hit else 'MISSED':<12} {found}")


if __name__ == "__main__":
    main(sys.argv[1])
