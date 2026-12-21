# MediaGuard AI

[![Media checks](https://github.com/vivekiitb2708/media-guard-ai/actions/workflows/tests.yml/badge.svg)](https://github.com/vivekiitb2708/media-guard-ai/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-164562)
![Processing](https://img.shields.io/badge/FFmpeg-local-087460)

**Find black frames, freezes and silence in a batch of media exports.** Run the Python scanner locally, then open its JSON in a browser to see which files need review and where to look.

**[Launch the interactive demo ↗](https://vivekiitb2708.github.io/media-guard-ai/)** · [Sample PDF](docs/sample-review.pdf) · [JSON](web/demo.json) · [Evaluation tasks](docs/evaluation.md) · [Implementation](mediaguard.py)

[![Moving blue and violet ribbons from the eight-second test clip](web/poster.jpg)](https://vivekiitb2708.github.io/media-guard-ai/)

### Try a 30-second review

1. Open **ribbon.mp4** in the [demo](https://vivekiitb2708.github.io/media-guard-ai/).
2. Select **Black frames**, **Silence** or **Frozen video** to jump to the measured interval. Unmute to hear the tone.
3. Select **Pass** to isolate the clean control. Choose **All** to return to the six-file queue.

| Injected fault | Measured interval | What a reviewer should check |
| --- | --- | --- |
| Black screen | 2.00–3.00 s | Was the transition intentional? |
| Muted tone | 4.01–5.50 s | Did the source have the same pause? |
| Held frame | 6.40–8.00 s | Was the last shot supposed to move? |

These measurements come from [the included MP4](web/ribbon.mp4). Five synthetic files trigger review and one passes. The video player is available for the ribbon example. The other cases demonstrate report inspection.

## Audio quality review · 0.2.0

Select **stereo-check.wav** in the [dashboard](https://vivekiitb2708.github.io/media-guard-ai/). The recording has a deliberate flat peak in the left channel at 1 s and a quieter right channel. The reference run measured −11.5 LUFS integrated, +1.1 dBTP true peak and a +12.05 dB left/right difference. Use the [sample PDF](docs/sample-review.pdf) for a compact editor handoff.

- Review each channel for runs of three or more consecutive near-full-scale samples with the same sign.
- Compare stereo RMS levels against a configurable 6 dB default. Intentional panning can exceed it.
- Inspect loudness and true peak against your own delivery specification. These readings alone do not certify compliance.

## Run locally

Install Python 3.10+ and put both FFmpeg and ffprobe on your PATH. The scanner uses the Python standard library. No API key, model download or Python package installation is needed.

```sh
git clone https://github.com/vivekiitb2708/media-guard-ai.git
cd media-guard-ai
ffmpeg -version
ffprobe -version
python mediaguard.py web/ribbon.mp4 -o review.json
```

**Exit code 1 is expected for this sample.** Choose **Open report** in the demo and select `review.json`. The browser reads the report locally. Keep file names private when sharing reports.

On Windows, use `py` if that is your Python launcher. To view reports fully offline, start the following server and open [localhost:8000](http://localhost:8000/).

```sh
python -m http.server 8000 --bind 127.0.0.1 --directory web
```

### Send an editor a PDF

From the source checkout, install the optional PDF dependency and convert a saved report.

```sh
python -m pip install "reportlab>=4,<5"
python delivery.py review.json review.pdf --title "Episode 04 / Export review"
```

[Preview a synthetic review](docs/sample-review.pdf). Each finding includes its location and a suggested manual check. Use Latin-script file names supported by Helvetica. Review file names for confidentiality before sharing. The output must be a new file.

### Batch scan and thresholds

```sh
python samples.py
python mediaguard.py samples/stereo-check.wav --imbalance-db 6 -o stereo.json
python mediaguard.py samples/control.mkv samples/dropouts.mkv samples/hold.mkv samples/muted.mkv -o batch.json
python mediaguard.py samples/dropouts.mkv --silence-s 2 --black-s 2 --freeze-s 2
```

The final command relaxes the duration thresholds and the same input passes. Choose thresholds for the delivery specification. Existing output files are protected. Omit `-o` for JSON on stdout. Optionally run `python -m pip install .` to install the `mediaguard` command.

| Exit | Meaning |
| --- | --- |
| 0 | All files passed the configured checks |
| 1 | At least one file needs review |
| 2 | An input failed, an option was invalid or the output could not be written |

A failed input does not stop the rest of a batch. See [report format and limitations](docs/report.md).

## Design

```mermaid
flowchart TD
  A["Local media"] --> B["ffprobe stream selection"]
  B --> C["FFmpeg video and audio filters"]
  B --> D["Stream timing checks"]
  C --> E["Merge overlapping findings"]
  E --> F["JSON report"]
  D --> F
  F --> G["Browser timeline"]
  F --> H["Pipeline exit status"]
```

The scanner uses deterministic rules. It does not run a trained model, measure lip sync, detect every form of corruption or judge creative intent. The AI evaluation use case is testing generated media workflows against known faults. This is an AI-generated reference implementation for independent study. The measured results are synthetic tests, with no production accuracy claim.

## Verification

```sh
python -m unittest discover -s tests -v
node --check web/app.js
```

[24 tests](tests/) exercise real FFmpeg decoding, timestamp offsets, malformed inputs, threshold changes and the bundled sample. Node is only needed for the JavaScript syntax check. [GitHub Actions](.github/workflows/tests.yml) runs both checks.

To regenerate the optional artwork and demo dataset, run `python samples.py` in a fresh checkout, install `requirements-demo.txt` and run `python make_demo.py`. This overwrites the demo files and requires libx264 and AAC encoding. Codec versions can change the precise timing and bitrate.

## Project files

| Path | Purpose |
| --- | --- |
| [mediaguard.py](mediaguard.py) | Scanner, event parser and batch command |
| [mg_audio.py](mg_audio.py) | Streaming PCM checks and EBU R128 summary parsing |
| [samples.py](samples.py) | Five generated control and fault clips |
| [make_demo.py](make_demo.py) | Procedural ribbon animation and report builder |
| [web/](web/) | Static HTML, CSS, JavaScript and sample media |
| [docs/evaluation.md](docs/evaluation.md) | Reproducible tasks and scoring rules |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to add and test a check |

The public demo is served from the [portfolio mirror](https://github.com/vivekiitb2708/vivekiitb2708.github.io/tree/main/media-guard-ai). Changes to this repository's web folder require a separate mirror update.
