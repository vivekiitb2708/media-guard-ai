# MediaGuard AI

[![Media checks](https://github.com/vivekiitb2708/media-guard-ai/actions/workflows/tests.yml/badge.svg)](https://github.com/vivekiitb2708/media-guard-ai/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/vivekiitb2708/media-guard-ai/blob/main/LICENSE)
[![DOI: v0.8.0](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25542958-blue)](https://doi.org/10.5281/zenodo.25542958)
[![AI output screening](https://github.com/vivekiitb2708/media-guard-ai/actions/workflows/external.yml/badge.svg)](https://github.com/vivekiitb2708/media-guard-ai/actions/workflows/external.yml)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-164562)
![Processing](https://img.shields.io/badge/FFmpeg-local-087460)

**Check a folder of video exports against a client's delivery rules before you send them.** MediaGuard says which files fail, where and why. Everything runs on your own computer, and nothing is uploaded.

```sh
mediaguard check ./exports --spec acme-vertical.yaml
```

```text
FAIL   ACME_quiet_v1_9x16.mp4
       fail: Loudness off target. -36.1 LUFS, expected -15 to -13 LUFS
REVIEW ACME_black_v1_9x16.mp4
       review: Black frames at 3.00 s. 1.04 s, expected shorter than 0.5 s
PASS   ACME_ok0_v1_9x16.mp4
```

## Install

You need Python 3.10 or newer and [FFmpeg](https://ffmpeg.org/download.html) 6 or newer.

```sh
python -m pip install "media-guard-ai[pdf]"
```

Then copy [the example spec](https://github.com/vivekiitb2708/media-guard-ai/blob/main/examples/acme-vertical.yaml), replace the values with your client's brief and run `mediaguard check` on a folder. Add `--pdf report.pdf` for [a report you can send to a client](https://vivekiitb2708.github.io/media-guard-ai/studio/sample-report.pdf), with a picture of each problem, or `-o report.json` to save the data.

With Docker instead, from the folder that holds your exports and spec:

```sh
docker build -t mediaguard https://github.com/vivekiitb2708/media-guard-ai.git
docker run --rm --network none -v "$PWD:/media:ro" mediaguard check exports --spec client.yaml
```

Want it done for you? [See the studio service](https://vivekiitb2708.github.io/media-guard-ai/studios.html).

No install: the [browser quick scan](https://vivekiitb2708.github.io/media-guard-ai/) checks up to 10 short files for black frames, freezes and audio faults. It does not read specs.

## What it checks

| Your client's rules: pass or fail | Likely faults: a person decides |
| --- | --- |
| Container, codecs, resolution, aspect ratio | Black frames, frozen video, repeated frames |
| Frame rate, duration, bitrate, file size | Silence, missing audio, late audio |
| Channels, sample rate, loudness, true peak | Clipping, stereo imbalance |
| File name pattern | Blur, noise, block edges |

Leave a rule out and the report lists it as not checked. Agreed exceptions are recorded with a reason and a name. See [how to write a spec](https://github.com/vivekiitb2708/media-guard-ai/blob/main/docs/spec.md).

## What it does not do

- It does not certify a file for any platform or broadcaster. A pass covers only the rules in your spec.
- It misses mild blur, very short stutters and moderate compression. See the [check on real footage](https://github.com/vivekiitb2708/media-guard-ai/blob/main/docs/real-footage.md).
- It does not check lip sync, captions or creative quality, or detect whether a video is AI-generated.
- It is for files you trust. FFmpeg is not sandboxed. See the [security policy](https://github.com/vivekiitb2708/media-guard-ai/blob/main/SECURITY.md).

## Learn more

- [Delivery specs](https://github.com/vivekiitb2708/media-guard-ai/blob/main/docs/spec.md): every rule, exit codes and waivers
- [Report format](https://github.com/vivekiitb2708/media-guard-ai/blob/main/docs/report.md) and [scanner guide](https://github.com/vivekiitb2708/media-guard-ai/blob/main/docs/scanner.md)
- [Check on real footage](https://github.com/vivekiitb2708/media-guard-ai/blob/main/docs/real-footage.md): what was caught and missed
- [Research and benchmarks](https://github.com/vivekiitb2708/media-guard-ai/blob/main/docs/research.md): includes a published negative result on ranking video quality
- [Sample PDF](https://github.com/vivekiitb2708/media-guard-ai/blob/main/docs/sample-review.pdf) · [Changelog](https://github.com/vivekiitb2708/media-guard-ai/blob/main/CHANGELOG.md) · [Contributing](https://github.com/vivekiitb2708/media-guard-ai/blob/main/CONTRIBUTING.md)

Tried it on real work? [Tell us what it got wrong](https://github.com/vivekiitb2708/media-guard-ai/issues/new/choose). False alarms and missed faults are the most useful reports. Please do not attach client media.

Development uses AI assistance. The [engineering review checklist](https://github.com/vivekiitb2708/media-guard-ai/blob/main/docs/engineering-review.md) explains how changes are verified.

## License

The code is under the [MIT license](https://github.com/vivekiitb2708/media-guard-ai/blob/main/LICENSE). Third-party data and tools keep [their own terms](https://github.com/vivekiitb2708/media-guard-ai/blob/main/THIRD_PARTY.md).
