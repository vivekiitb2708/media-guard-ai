# Changelog

## 0.10.0

- Redesign the PDF for clients. It opens with the result, then shows each problem with frames or the soundtrack, the time, what was found and what the spec asked for.
- Add `--pdf` and `--client` to `mediaguard check`, and `--media` to `mediaguard-pdf` for adding pictures to an existing report.
- Store the spec's rule values in the report, so the PDF can list each requirement.
- Add a page for studios with a sample report, and a fixed price for a starter batch.

## 0.9.0

- Install as one `mediaguard` package instead of separate top-level modules. Commands are unchanged. In a checkout, use `python -m mediaguard` in place of `python mediaguard.py`, and `mediaguard.api:app` for the local API.
- Decode each video once and measure audio in blocks. A one-minute 1080p clip scans in about 60% of the time, with unchanged results on 38 comparison files.
- Scan several files at once with `--jobs`.
- Use one version number, shown by `mediaguard --version` and stored in reports as `tool_version`. The report format stays 0.3.0.
- Test on Windows and macOS, and add a Docker image.
- Shorten the README. Benchmarks moved to `docs/research.md` and the scanner guide to `docs/scanner.md`.

- Publish successful 420-clip prompt-disjoint Video-Bench experiment: 73.16% held-out pairwise agreement vs 50.65% existing scanner (+22.51 points), with exact artifact, prompt-cluster uncertainty and limitations. Production QA unchanged.
- Add public browser-testing and reproduction invitations; bound decoder setup and record cancelled pre-evaluation attempt.

- Freeze a separate experimental motion/appearance ranking protocol with a prompt-disjoint Video-Bench split and manual workflow. The original negative pilot remains unchanged.

- Add manual authorized Video-Bench pilot workflow, archive checks and citation DOI for v0.8.0.
- Publish the fixed 70-clip human-rated pilot and its negative result: 192 detector ties, 0.50 pairwise agreement (constant baseline). Retain the immutable v0.8.0 archive and do not claim broad temporal quality accuracy.

- Add `mediaguard check FILES --spec SPEC.yaml`. Fourteen rules cover format, size, frame rate, duration, bitrate, audio, loudness, true peak and file names. Waivers record agreed exceptions. See [delivery specs](docs/spec.md). Requires PyYAML.
- Add a [check on real footage](docs/real-footage.md), including three planted faults that are missed.
- Report `container`, `size_bytes` and `display_aspect` for each file.
- Add a `findings` list and a `verdict` to each scanned file. Findings carry a time range, measured and expected values and a suggested fix. Breaking a resolution or bitrate limit you set is a `fail`; everything else is a `review`. Existing fields and exit codes are unchanged.
- Report blur, noise, block edges and repeated frames as time ranges, and list a held shot once instead of twice.
- Judge resolution on displayed dimensions, so rotated phone video is checked the way a viewer sees it. Reports keep the stored size and add `display_width`, `display_height` and `rotation`.
- Accept folders on the command line. Hidden and non-media files are skipped, and an empty folder is an error.
- Distinguish files with the same name by adding parent folders to the reported name.
- Give a short reason for each failed scan in the `error` field, without local paths or decoder text.
- Include the PDF exporter in the package as `mediaguard-pdf`, with a `pdf` extra.

## 0.8.0

- Add MIT license for original software, third-party attribution, security policy and contribution templates.
- Measure all four pinned CogVideoX-2B original gallery outputs, keeping source hashes and raw observations.
- Add native-cadence temporal decoding and optional API parameter; retain 12 Hz default for compatibility. Native indices are ordinal and hz is null.
- Add a pinned Video-Bench human-rating adapter and pairwise baseline. Human-alignment results are pending authorized video dataset access.
- Add native cadence, annotation validation and ranking regression tests; expand CI to Python 3.10 and 3.12 and add reproducible external screening workflow.
- Document engineering ownership exercises and independent reproduction requirements.

## 0.7.0

- Camera-source injected-defect benchmark and local temporal API.
