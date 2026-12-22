# Camera benchmark · MediaGuard 0.7

[Interactive results](https://vivekiitb2708.github.io/media-guard-ai/benchmark.html) · [Raw observations](../web/benchmark.json) · [Measured run](https://github.com/vivekiitb2708/media-guard-ai/actions/runs/51054211650)

## Decision

Keep standard for a short review queue. Choose sensitive for a second pass when missed flicker matters more than extra review. The two profiles have equal accuracy. Switching to sensitive recovers 40 subtle flicker transitions at the cost of 40 intentional edits flagged. Neither setting catches near-identical holds.

| Profile | TP | FP | FN | TN | Precision | Recall | F1 | Accuracy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sensitive | 150 | 40 | 25 | 2085 | 78.9% | 85.7% | 82.2% | 97.2% |
| Standard | 110 | 0 | 65 | 2125 | 100% | 62.9% | 77.2% | 97.2% |
| Conservative | 70 | 0 | 105 | 2125 | 100% | 40.0% | 57.1% | 95.4% |

## Footage and annotations

[Shotstack test media](https://github.com/shotstack/test-media/tree/b790a2b72325feecd189291c52663ed8123b1839) publishes the source material under [CC0-1.0](https://github.com/shotstack/test-media/blob/b790a2b72325feecd189291c52663ed8123b1839/LICENSE). Credit Jeff Shillitto for four phone orientation clips and Scott Ko for the captioning clip. The [source manifest](../benchmark/sources.json) and [byte checksums](../benchmark/checksums.json) identify each file. The runner downloads the originals temporarily and retains measurements only.

Use 24 samples per source at 12 Hz. FFmpeg auto-rotates and scales to 320 × 180 grayscale. The generator alters decoded arrays without re-encoding. Each index i labels the transition from i−1 to i. Unmodified transitions are presumed negative. No human annotations were collected.

| Cases per source | Operation | Expected positives |
| --- | --- | --- |
| Control | Original | None |
| Three pulses | Add 8, 16 or 32 levels at 5, 7, 9 and 11, clipping at 255 | Flicker 5–12 inclusive |
| Two exact holds | Copy sample 13 over one or five subsequent samples | Repeat 14 or 14–18 |
| Flash and step | White sample 8 or raise brightness by 40 from 12 onward | None |
| Intentional edit | Alternate 10 levels at the pulse positions | None by editorial intent |
| Noisy hold | Copy sample 13 over 14–18 and toggle one low bit at a different pixel per sample | Repeat 14–18 |

## Scoring and limits

Flicker requires three consecutive alternating changes in mean brightness at or above the profile magnitude. Repeats require identical grayscale arrays. Each of 50 cases contributes 23 transitions × two independent labels. Pool counts across all 2,300 labels, then rank by F1 = 2TP / (2TP + FP + FN). An always-negative baseline achieves 92.4% accuracy and zero recall.

All three settings caught 30 exact duplicates and missed 25 noisy holds. Standard missed all 40 eight-level pulse transitions. Sensitive detected those and flagged all 40 intentional transitions. Editorial intent cannot be inferred from brightness alone. Cases share five short sources and are correlated. Noisy holds are a stress test, not a codec simulation. Results apply only to this Python pipeline and controlled task. They cannot establish performance on unseen AI video, browser decoders or naturally occurring failures.

## Reproduction

With FFmpeg 6+ and Python 3.10+ available, from the repository root run the commands below. The measured run used Ubuntu 24.04, Python 3.12, FFmpeg 6.1.1 and NumPy 2.5.5.

```bash
python -m pip install .
python benchmark/run.py
```

Inspect results.json. The camera workflow runs on benchmark changes or manual dispatch, uploads fresh results, and checks the per-case observations against the published snapshot. Investigate decoder or source changes before replacing a snapshot.

For unmodified AI-generated outputs and a separately defined independent human-rating protocol, see [external evaluation](external-evaluation.md). Do not combine the results with the controlled camera leaderboard.
