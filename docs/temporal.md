# Comparing video revisions

[Open Compare videos](https://vivekiitb2708.github.io/media-guard-ai/compare.html) and choose **Run sample comparison**. Both sides use the same decoded clip. The after side brightens every other sample from 1 to 2 seconds by 70 RGB units with saturation, then repeats sample 47 at indices 48–59. The underlying clip already contains a blackout and a freeze. Use the jump buttons to inspect changes.

## Evaluation task

Compare two exports of the same edit, aligned at time zero. Record durations, review every new cluster of flags against the source, and explain whether each change was intended. Save comparison JSON and include your browser version in your notes. File names are included. Media stays local. Results are separate from the quick scan PDF and JSON.

1. Decode the first 15 shared seconds at 12 samples/s, rounding the sample count down. Require four samples. Draw both frames at 320 × 180, so non-widescreen sources are stretched.
2. Convert pixels to integer grayscale with floor((54R + 183G + 19B) / 256). A repeat means an exact match to the previous grayscale sample. Distinct source frames may look identical after resizing. Compression noise can hide a hold.
3. Flag all transitions in runs of at least three alternating changes in frame mean brightness with absolute magnitude ≥ 12 on a 0–255 scale. A single scene cut or isolated flash is insufficient.
4. Consistency = 100 × (1 − flagged transitions / total transitions), rounded to one decimal. A flag at index i compares samples i−1 and i, ending at i/12 seconds. Array entry i−1 in meanLumaChanges holds the signed change rounded to two decimals. Detection uses full precision.

Compare flags on matching content. Low motion, title cards, repeated cuts, lighting changes and sampling aliasing can mislead. Specifically, sampling above the source frame rate produces duplicate samples even when the source has no duplicate frames. Use the Python local API native-cadence option for a separate ordinal-frame diagnostic; see [external evaluation](external-evaluation.md). This diagnostic cannot infer AI origin or measure overall visual fidelity, semantic continuity, lip sync or flash safety. For short duplicate frames, use the full Python scanner's grayscale repeat check.

## Reproducible benchmark

Run `node tests/temporal.js` from the repository root. Each case generates 24 grayscale samples at 64 × 36. A moving bar isolates motion from global brightness changes. Assertions check exact transition indices and the resulting percentage. The benchmark tests rule behavior on synthetic arrays. It provides no estimate of accuracy on real AI-generated video.

| Case | Flicker transitions | Repeats | Consistency (%) |
| --- | ---: | ---: | ---: |
| Motion, cut, fade, isolated flash (four separate cases) | 0 | 0 | 100 |
| Flicker | 8 | 0 | 65.2 |
| Alternating 12 levels | 23 | 0 | 0 |
| Alternating 11 levels | 0 | 0 | 100 |
| One duplicate | 0 | 1 | 95.7 |
| Hold | 0 | 6 | 73.9 |
| Mixed | 8 | 6 | 39.1 |
| Intentional still | 0 | 23 | 0 |

The last row illustrates why a low score needs review. The 11-level case illustrates a missed oscillation. Chrome integration tests exercise the encoded sample, the injected example, identical local inputs, mobile layout, cancellation and JSON download.
