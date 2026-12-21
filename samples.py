"""Generate local test inputs from FFmpeg sources. No media downloads."""
from pathlib import Path
import math
import struct
import wave
import subprocess


def build(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "stereo-check.wav"
    if not target.exists():
        with wave.open(str(target), "wb") as fp:
            fp.setparams((2, 2, 48000, 0, "NONE", "NONE"))
            block = bytearray()
            for i in range(96000):
                left = round(12000 * math.sin(2*math.pi*1000*i/48000))
                right = round(left/4)
                if 48000 <= i < 48012:
                    left = 32767
                block.extend(struct.pack("<hh", left, right))
            fp.writeframes(block)
    for name in ("control", "dropouts", "hold", "muted"):
        video = "testsrc2=s=480x270:r=25:d=6"
        audio = "sine=frequency=440:sample_rate=48000:duration=6"
        if name == "dropouts":
            video += ",drawbox=color=black:t=fill:enable='gte(t,1)*lt(t,2)'"
            audio += ",volume=0:enable='gte(t,3)*lt(t,4.5)'"
        if name == "hold":
            video += ",trim=duration=4,tpad=stop_mode=clone:stop_duration=2"
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "lavfi", "-i", video]
        if name != "muted":
            cmd += ["-f", "lavfi", "-i", audio, "-c:a", "pcm_s16le"]
        target = folder / (name + ".mkv")
        if not target.exists():
            subprocess.run(cmd + ["-c:v", "ffv1", str(target)], check=True)


if __name__ == "__main__":
    build("samples")
