# Temporal-quality ranking: frozen exploratory protocol

The published 70-clip pilot scored 0.50 pairwise agreement because every exact-repeat/flicker comparison tied. This **separate experiment** tests whether cheap grayscale appearance and motion proxies can rank broader human temporal ratings. It is not a defect classifier, semantic consistency model, optical-flow estimator, or object tracker; results cannot support such claims.

## Dataset and frozen split

Use the same pinned Video-Bench temporal-consistency annotation Git blob and action archive as the [original pilot](external-evaluation.md), enforcing its exact archive SHA-256. There are 234 items (78 exact prompts, three generations per prompt), each with seven model clips. Exclude **all** items of the four first-pilot prompts. Order the remaining 74 distinct prompts by SHA-256 of UTF-8 `mediaguard-videobench-prompt-split-v1\n<prompt>` (tie-break lexically). Assign the first 12 prompts (36 items × 7 = 252 clips) to development, and the next eight prompts (24 items × 7 = 168 clips) to held-out evaluation. Leave the other prompts untouched. Include every generation and model for each selected prompt.

Exact prompt groups are disjoint; similar actions and all seven model families can occur in both splits. This is not a held-out-model or new-dataset evaluation.

## Frozen features and fitting

Decode native cadence, maximum first 15 seconds / 180 ordinal frames, using the existing local decoder. Select at most 24 evenly spaced ordinal frames, then 4×4 average-pool into 45×80 grayscale frames. Use ten measurements:

- Mean and 90th percentile adjacent-frame absolute pixel change.
- Mean, 90th percentile and standard deviation of the best residual under a small global translation (±2 pooled pixels).
- Mean coarse shift magnitude and change of consecutive shift vectors, normalized by ordinal frame gaps.
- Mean absolute changes in luma velocity and edge energy, and mean consecutive normalized histogram total-variation distance.

Brightness, camera direction, scene cuts, inherent action speed, codec, cadence and clip length confound these measurements. The native ordinal displacement is not calibrated physical velocity. None measures persistent object identity; the global translation heuristic can be wrong for parallax and nonrigid motion.

Scale features using development means and standard deviations only. Fit a single deterministic ridge linear scorer with fixed L2 penalty 10, using within-item-centered development features and human mean ratings. No model identity, prompt text or held-out label enters prediction; no hyperparameter search, feature selection or retry conditioned on the held-out outcome. Retain the same zero-as-missing complete-rater-slot assumption as the pilot. Predict all clips with fixed weights, then score held-out labels.

## Evaluation

Primary: held-out within-item pairwise rank agreement, using the original exact-repeat/flicker consistency and constant predictor as baselines. Human ties excluded, detector ties receive half credit. Report all denominators, ties, correct and wrong counts. Report paired improvement over the original scanner and a descriptive percentile interval from 2,000 whole-prompt bootstrap resamples (seed 20261223). The eight held-out prompts are a small number of clusters; these intervals are exploratory, not evidence of statistical significance or industry-wide generalizability.

Report development agreement for transparency (not independent evaluation), all coefficients and scaling values, the exact split, software versions, individual media hashes, feature records, and the raw result JSON. Preserve the original pilot regardless of holdout performance.

## Run

Use authorized Video-Bench access only. Run **Video-Bench prompt-disjoint holdout** in GitHub Actions on main with the existing read-only `HF_TOKEN` repository secret. The token is restricted to the download step; only derived result JSON is uploaded, not original videos.

Local alternative (Python 3.10+, NumPy, FFmpeg 6+, exact archive and annotation from the pilot):

```bash
python benchmark/videobench_holdout.py --archive action.zip --annotations temporal_consistency.json --output holdout-results.json
```

The frozen protocol was published before the first run. That run [was stopped during Ubuntu package installation](https://github.com/vivekiitb2708/media-guard-ai/actions/runs/51176040927), before dataset access, training or evaluation. The retry uses the bundled FFmpeg executable from the pinned [imageio-ffmpeg 0.6.0 wheel](https://pypi.org/project/imageio-ffmpeg/0.6.0/), with a five-minute installation bound and a smoke test on the bundled sample. This changes the decoder distribution, not the split, features, model fitting, or comparisons. The actual FFmpeg version is recorded in the result. Differences relative to earlier FFmpeg builds remain a potential reproducibility limitation. No result is claimed until the run succeeds.
