# MediaGuard AI

[![Media checks](https://github.com/vivekiitb2708/media-guard-ai/actions/workflows/tests.yml/badge.svg)](https://github.com/vivekiitb2708/media-guard-ai/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![DOI: v0.8.0](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25542958-blue)](https://doi.org/10.5281/zenodo.25542958)
[![AI output screening](https://github.com/vivekiitb2708/media-guard-ai/actions/workflows/external.yml/badge.svg)](https://github.com/vivekiitb2708/media-guard-ai/actions/workflows/external.yml)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-164562)
![Processing](https://img.shields.io/badge/FFmpeg-local-087460)

**Check a batch of media exports before delivery.** Drop short videos or audio into the browser to review black frames, freezes and audio faults. Select a finding to replay it, then download a PDF or JSON report. The full Python scanner adds picture quality, loudness and delivery checks.

### Check exports against a client's spec

```sh
mediaguard check ./exports --spec examples/acme-vertical.yaml
```

```text
FAIL   ACME_quiet_v1_9x16.mp4
       fail: Loudness off target. -36.1 LUFS, expected -15 to -13 LUFS
```

Write the client's rules once, then get a pass, fail or review for every file. Nothing is uploaded. [Install](#full-local-scanner--030) · [Write a spec](docs/spec.md) · [Example](examples/acme-vertical.yaml)

**[Open MediaGuard ↗](https://vivekiitb2708.github.io/media-guard-ai/?v=070)** · [Sample PDF](docs/sample-review.pdf) · [JSON](web/demo.json) · [Evaluation tasks](docs/evaluation.md) · [Implementation](mediaguard.py)

[![Moving blue and violet ribbons from the eight-second test clip](web/poster.jpg)](https://vivekiitb2708.github.io/media-guard-ai/)

**Help validate MediaGuard:** [Try the three-minute browser check and report a finding](https://github.com/vivekiitb2708/media-guard-ai/issues/6) · [Independently reproduce the pinned four-clip experiment](https://github.com/vivekiitb2708/media-guard-ai/issues/2). Honest failures and false-positive reports are welcome.

## External evaluation — real AI-generated MP4s

[Measured report](docs/external-evaluation.md) · [Raw observations](benchmark/external_results.json) · [Reproduce](benchmark/external.py) · [Human-rating protocol](benchmark/human_eval.py)

Four original CogVideoX-2B gallery exports reveal a sampling confound: 12 Hz sampling created 100 repeated transitions across 292 transitions in 8 fps videos; native-cadence analysis found zero exact repeats across 192 transitions. These are observed signals, **not labeled accuracy or proof of perfect quality**. The local temporal API now exposes native cadence. **Independent human-rating pilot:** on 70 Video-Bench clips across seven models, all 192 non-tied human comparisons were detector ties; pairwise agreement was 50% (the constant baseline). All clips received the same narrow temporal score, despite mean human ratings spanning 1.5–5.0. This is a negative result: repeat/flicker screening alone does not rank broad temporal quality in this pilot. [Raw result](benchmark/videobench_pilot_results.json) · [Successful workflow](https://github.com/vivekiitb2708/media-guard-ai/actions/runs/51173596431) · [Method and limitations](docs/external-evaluation.md#track-b--independent-human-ratings).

**Prompt-disjoint experiment:** [motion and appearance ranker](docs/temporal-ranking-experiment.md) fitted on 252 development clips and tested on 168 held-out clips (eight distinct prompts; all prior pilot prompts excluded). Held-out pairwise agreement improved to **73.16%** (338 correct, 124 wrong, 0 detector ties) from **50.65%** for the existing scanner and 50.00% for a constant baseline. The paired improvement was 22.51 percentage points (descriptive whole-prompt bootstrap interval: 17.02–29.11 points). [Exact result JSON](benchmark/videobench_holdout_results.json) · [Successful workflow](https://github.com/vivekiitb2708/media-guard-ai/actions/runs/51179293011). This small exploratory split does not establish event-detection accuracy, unseen-model generalization, or production readiness.

## Camera benchmark · 0.7.0 and local API · 0.8.0

[Explore results](https://vivekiitb2708.github.io/media-guard-ai/benchmark.html) · [Technical report](docs/benchmark.md) · [Run the API](docs/api.md) · [Raw JSON](web/benchmark.json)

Five CC0 camera clips support 50 controlled cases. The standard profile missed 65 of 175 positive transition labels. The sensitive profile missed 25 but raised 40 false alarms. Both had 97.2% accuracy. Compare precision and recall before choosing a threshold. These results measure injected defects on decoded frames. Real AI video event-level accuracy remains unmeasured; see the separate model-output screening above.

## Compare video exports · 0.6.0

[Run a comparison](https://vivekiitb2708.github.io/media-guard-ai/compare.html) · [Read the method and benchmark](docs/temporal.md) · [Inspect the 11 synthetic cases](tests/temporal.js)

Compare two aligned edits locally. Scrub both previews together, jump to repeated samples or brightness flicker, and save a JSON record. The first 15 shared seconds are sampled at 12 Hz. The consistency score describes two temporal signals only.

## Browser quick scan · report format 0.5.0

Open **Scan thresholds & report branding** before scanning to add a studio and client name or adjust minimum event durations. The same settings appear in the PDF and JSON. [Compare free scans and paid audits](https://vivekiitb2708.github.io/media-guard-ai/pricing.html).

Select **Scan sample** to analyze the bundled video, or choose up to 10 files from your device. Your media stays local. No Python installation is required for the quick scan.

- Video up to 100 MB and five minutes per file. Audio analysis up to 50 MB and two minutes.
- Browser playback and audio support depend on the codec. Unavailable checks are marked for review.
- Video is sampled four times per second. Confirm findings manually. For frame-level checks, use the full scanner.
- [Browser guide and limitations](docs/browser.md) · [Chrome integration test](tests/browser_scan.py)

### Try the saved seven-file demo

1. Open **ribbon.mp4** in the [demo](https://vivekiitb2708.github.io/media-guard-ai/).
2. Select **Black frames**, **Silence** or **Frozen video** to jump to the measured interval. Unmute to hear the tone.
3. Select **Pass** to isolate the clean control. Choose **All** to return to the seven-file queue.

| Injected fault | Measured interval | What a reviewer should check |
| --- | --- | --- |
| Black screen | 2.00–3.00 s | Was the transition intentional? |
| Muted tone | 4.01–5.50 s | Did the source have the same pause? |
| Held frame | 6.40–8.00 s | Was the last shot supposed to move? |

These measurements come from [the included MP4](web/ribbon.mp4). Six synthetic files trigger review and one passes. The video player is available for the ribbon example. The other cases demonstrate report inspection.

## Video inspection · 0.3.0

Choose **visual-check.mkv** in the [dashboard](https://vivekiitb2708.github.io/media-guard-ai/?v=070). Switch between the blur, noise and block edge examples to see the same target under each condition.

| Clean | Blur | Noise | Block edges |
| --- | --- | --- | --- |
| ![Control](web/frame-0.png) | ![Blur](web/frame-24.png) | ![Noise](web/frame-48.png) | ![Grid](web/frame-72.png) |
| Frame 0 | Frame 24 | Frame 48 | Frame 72 |

A final hold starts at frame 96 with the first identical successor at 97. The test contains 23 repeats. The [evaluation guide](docs/evaluation.md) explains how to reproduce it. For a real export, check flagged frames against the source. Film grain, soft backgrounds and intentional holds can all produce alerts.

## Audio quality review · 0.2.0

Select **stereo-check.wav** in the [dashboard](https://vivekiitb2708.github.io/media-guard-ai/). The recording has a deliberate flat peak in the left channel at 1 s and a quieter right channel. The reference run measured −11.5 LUFS integrated, +1.1 dBTP true peak and a +12.05 dB left/right difference. Use the [sample PDF](docs/sample-review.pdf) for a compact editor handoff.

- Review each channel for runs of three or more consecutive near-full-scale samples with the same sign.
- Compare stereo RMS levels against a configurable 6 dB default. Intentional panning can exceed it.
- Inspect loudness and true peak against your own delivery specification. These readings alone do not certify compliance.

## Full local scanner · 0.3.0

Use Python 3.10+ with FFmpeg 6+ and ffprobe on your PATH. Install the package to get NumPy and the mediaguard command. No service account or API key is needed.

```sh
git clone https://github.com/vivekiitb2708/media-guard-ai.git
cd media-guard-ai
python -m pip install .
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
python -m pip install ".[pdf]"
mediaguard-pdf review.json review.pdf --title "Episode 04 / Export review"
```

[Preview a synthetic review](docs/sample-review.pdf). Each finding includes its location and a suggested manual check. Use Latin-script file names supported by Helvetica. Review file names for confidentiality before sharing. The output must be a new file.

### Batch scan and thresholds

```sh
python samples.py
python video_fixture.py
python mediaguard.py samples/visual-check.mkv --min-width 1280 --min-height 720 --max-kbps 1500 -o visual.json
python mediaguard.py samples/stereo-check.wav --imbalance-db 6 -o stereo.json
python mediaguard.py samples/control.mkv samples/dropouts.mkv samples/hold.mkv samples/muted.mkv -o batch.json
python mediaguard.py samples/dropouts.mkv --silence-s 2 --black-s 2 --freeze-s 2
python mediaguard.py samples -o folder.json
```

Pass a folder to scan the media inside it, including subfolders. The visual example sets illustrative limits on displayed dimensions and average total bitrate. Defaults leave those limits off. The `dropouts.mkv` command with longer durations relaxes the duration thresholds and the same input passes. Choose thresholds for the delivery specification. Existing output files are protected. Omit `-o` for JSON on stdout.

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
  B --> V["NumPy video checks"]
  V --> F
  C --> E["Merge overlapping findings"]
  E --> F["JSON report"]
  D --> F
  F --> G["Browser timeline"]
  F --> H["Pipeline exit status"]
```

The scanner uses deterministic rules. It does not run a trained model, measure lip sync, detect every form of corruption or judge creative intent. The AI evaluation use case is testing generated media workflows against known faults. Development has used AI assistance; the [engineering review checklist](docs/engineering-review.md) supports independent understanding, debugging and extension. Controlled results measure injected faults; the CogVideoX screening measures unlabeled original outputs, and the Video-Bench pilot compares narrow screening signals with independent human temporal-quality ratings. The pilot is negative, not a production accuracy claim.

## Verification

```sh
python -m unittest discover -s tests -v
node --check web/app.js
node --test tests/quick.test.js
```

[Python regression tests](tests/) exercise real FFmpeg decoding, timestamp offsets, malformed inputs, threshold changes and the bundled sample. The browser suite adds Node tests and a Chrome integration workflow. [GitHub Actions](.github/workflows/tests.yml) runs both suites.

To regenerate the optional artwork and demo dataset, run `python samples.py` in a fresh checkout, install `requirements-demo.txt` and run `python make_demo.py`. This overwrites the demo files and requires libx264 and AAC encoding. Codec versions can change the precise timing and bitrate.

## Project files

| Path | Purpose |
| --- | --- |
| [mediaguard.py](mediaguard.py) | Scanner, event parser and batch command |
| [mg_video.py](mg_video.py) | Native luma measurements and delivery constraints |
| [video_fixture.py](video_fixture.py) | Reproducible 120-frame diagnostic reel |
| [mg_audio.py](mg_audio.py) | Streaming PCM checks and EBU R128 summary parsing |
| [samples.py](samples.py) | Five generated control and fault clips |
| [make_demo.py](make_demo.py) | Procedural ribbon animation and report builder |
| [web/](web/) | Static HTML, CSS, JavaScript and sample media |
| [docs/evaluation.md](docs/evaluation.md) | Reproducible tasks and scoring rules |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to add and test a check |

The public demo is served from the [portfolio mirror](https://github.com/vivekiitb2708/vivekiitb2708.github.io/tree/main/media-guard-ai). Changes to this repository's web folder require a separate mirror update.

## License and participation

Original project code is available under the [MIT license](LICENSE); third-party data and dependencies retain their own terms ([attribution](THIRD_PARTY.md)). [Contribute](CONTRIBUTING.md), [report a bug or reproduce results](https://github.com/vivekiitb2708/media-guard-ai/issues/new/choose), and review the [security policy](SECURITY.md). Independent replication and feedback are welcome.
