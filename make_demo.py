"""Optional artwork build. Requires NumPy, Pillow and FFmpeg with libx264."""
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from mediaguard import batch
import json


def ribbon(t):
    width, height = 960, 540
    x = np.arange(0, width+1, 3)
    u = x/width
    img = Image.new("RGB", (width, height), "#071526")
    pen = ImageDraw.Draw(img)
    for i in range(96):
        s = i/95
        phase = 2*np.pi*(u*1.25 + .35*s - .22*t)
        y = 280 + 160*(s-.5) + 107*np.sin(phase) + 62*np.cos(phase*1.42+s*4+t)
        color = tuple(int(v) for v in (65 + 170*s, 238 - 145*s, 220 + 34*s))
        pen.line(list(zip(x.tolist(), y.tolist())), fill=color, width=2)
    return img.resize((480, 270), Image.Resampling.LANCZOS)


def main():
    target = Path("web/ribbon.mp4")
    ribbon(0).save("web/poster.jpg", quality=92)
    args = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", "480x270", "-r", "25", "-i", "-", "-f", "lavfi", "-i",
            "sine=frequency=330:sample_rate=48000:duration=8", "-vf",
            "drawbox=color=black:t=fill:enable='gte(t,2)*lt(t,3)'",
            "-af", "volume=0:enable='gte(t,4)*lt(t,5.5)'", "-c:v", "libx264",
            "-pix_fmt", "yuv420p", "-crf", "28", "-c:a", "aac", "-b:a", "48k",
            "-movflags", "+faststart", str(target)]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
        for frame in range(200):
            proc.stdin.write(ribbon(min(frame, 160)/25).tobytes())
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("Video encoding failed")
    report = batch([target, Path("samples/stereo-check.wav"), *sorted(Path("samples").glob("*.mkv"))])
    Path("web/demo.json").write_text(json.dumps(report, indent=2)+"\n")


if __name__ == "__main__":
    main()
