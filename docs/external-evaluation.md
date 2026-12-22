# External evaluation: real model outputs and independent labels

## Track A — observed screening on actual generated videos

The [CogVideoX-2B release gallery](https://github.com/zai-org/CogVideo/blob/34dd61430eb49d180befbf747f823cf4e54aa6b5/README.md#cogvideox-2b-gallery) contains four corresponding numbered clips in the official [source repository](https://github.com/zai-org/CogVideo/tree/7a1af7154511e0ce4e4be8d62faa8c5e5a3532d2/resources/videos). We evaluated all four unmodified MP4s, each 720 × 480, 6.125 seconds and 49 frames at 8 fps. Exact source revisions and SHA-256 digests are in [external_sources.json](../benchmark/external_sources.json). Original clips are not committed here.

### Observations

| Clip | 12 Hz exact repeats / transitions | Native exact repeats / transitions | Native flicker flags (standard) |
| --- | ---: | ---: | ---: |
| Toy ship | 25 / 73 | 0 / 48 | 0 |
| Forest drive | 25 / 73 | 0 / 48 | 0 |
| Street artist | 25 / 73 | 0 / 48 | 0 |
| City closeup | 25 / 73 | 0 / 48 | 0 |
| Total | 100 / 292 | 0 / 192 | 0 |

The 12 Hz sampler repeats decoded frames to fill time positions in an 8 fps source, giving each clip an apparent consistency of 65.8%. Native-cadence screening returns 100% for these narrow signals. This is evidence of a **sampling confound**, not proof that the videos are perfect. None of these model examples has independent event labels in this track; do not calculate precision, recall, or defect accuracy from these results. Curated outputs from one model are not representative of an industry-wide population.

Native mode avoids the FFmpeg fps filter and inspects at most the first 180 frames within 15 seconds. It reports ordinal transition indices and no fixed Hz; for variable frame rate, obtain timestamps separately. Downscaling and compression still affect exact comparisons. Different sample cadences also change flicker sensitivity; do not compare consistency across cadences as a quality ranking.

[Raw measured results](../benchmark/external_results.json) include exact repeat/flicker transition indices for all three profiles, decoder and NumPy versions, checksums, and metadata.

### Reproduce

Requires Python 3.10+, NumPy and FFmpeg 6+. Downloads only the four pinned upstream clips into temporary storage and validates every SHA-256 before decoding.

```bash
python -m pip install .
python benchmark/external.py --download --output external-run.json
```

Alternatively, place the four original numbered MP4s in a local directory and run:

```bash
python benchmark/external.py --media-dir external-media --output external-run.json
```

The [AI output screening workflow](../.github/workflows/external.yml) uploads a fresh run and tests the cadence regression. Decoder-dependent differences are reported explicitly.

## Track B — independent human ratings

[Video-Bench](https://github.com/Video-Bench/Video-Bench) publishes independently collected human ratings of actual outputs from multiple video generation models. The pinned temporal-consistency file has 234 items and 1,638 distinct clips across seven models, with nonzero ratings from 1 to 5. It also contains 35 zeros across five complete rater slots (every model in the same slot is zero). We explicitly interpret those slots as missing and exclude them from rating means, reporting the exclusion count. A partial-zero slot or an item without any nonzero scores fails validation. This is an analysis assumption, not a verified statement of the upstream labeling policy. Download the [pinned annotation JSON](https://github.com/Video-Bench/Video-Bench/blob/d40b917c4238011aea27d24f85b1e3bf996715bd/data/human_anno/temporal_consistency.json). The separately hosted [video dataset](https://huggingface.co/datasets/Video-Bench/Video-Bench_videos) is gated and requires acceptance of the provider's terms. Do not work around its access controls.

After obtaining authorized copies, extract the relevant files locally (paths such as action/model/clip.mp4 must match the JSON relative to the video directory). The evaluator validates the pinned annotation blob and fails on missing media or malformed labels, rather than dropping difficult cases.

```bash
python benchmark/human_eval.py --annotations temporal_consistency.json --media-dir /path/to/video-root --limit-items 10 --output human-results.json
```

Omit --limit-items for the complete annotation set. The pilot takes the first ten annotation items, includes every model in each, and fixes the standard profile in advance. For each clip it reports the mean human rating, number of ratings, source SHA-256, native sample count, and three scores: consistency, fraction of non-flickering transitions, and fraction of non-repeated transitions.

The primary metric is **within-item pairwise rank agreement**: compare every pair of models for the same annotation item, exclude tied human means, and assign half credit to tied detector scores. A constant predictor scores 0.5; report exact denominator, correct/wrong/tied counts, and human ties. Human temporal consistency is broader than global luminance changes and exact repeats, so agreement is an exploratory proxy rather than event-level detection accuracy. Do not tune on the evaluation set or claim independent replication until someone reruns it.

### Measured pilot result (2026-12-23 IST)

The [successful GitHub Actions run #1](https://github.com/vivekiitb2708/media-guard-ai/actions/runs/51173596431) evaluated the fixed first ten annotation items (70 distinct videos, seven models) at commit `8ef306fe8e35c6a00e1d0df24706f9da73b9be19`. It completed the authorized download, extraction, decoding and result upload. The [raw result snapshot](../benchmark/videobench_pilot_results.json) is the exact JSON from the workflow artifact; no original clips are redistributed.

| Screening signal (higher is better) | Correct | Wrong | Detector ties | Pairwise agreement | Constant baseline |
| --- | ---: | ---: | ---: | ---: | ---: |
| Consistency | 0 | 0 | 192 | 0.50 | 0.50 |
| Non-flicker fraction | 0 | 0 | 192 | 0.50 | 0.50 |
| Non-repeat fraction | 0 | 0 | 192 | 0.50 | 0.50 |

There are 210 possible within-item model pairs; 18 tied human means were excluded, leaving 192 per metric. Every detector score tied: consistency was 100 for all 70, and the two fractions were 1.0 for all 70. Human mean ratings ranged from 1.5 to 5.0 (22 distinct values). Of 280 source ratings, 14 zeros in two complete rater slots were excluded under the pre-specified missing-value assumption, leaving 266 ratings. Native decoding returned 16–180 samples per clip.

**Interpretation:** this is a negative result, not 50% event-level detection accuracy. Half credit for ties makes a predictor with no discriminatory power score 0.50. No predictor distinguished any of the 192 non-tied human comparisons. Exact repeated frames and abrupt global brightness changes are narrow signals; human temporal consistency also involves motion smoothness, plausible dynamics, stable objects and other phenomena not measured here. The native first-15-second / 180-frame cap and downsampling limit coverage. The first ten items include repeated generations of four action prompts, so this sequential pilot is small, clustered and not representative of all Video-Bench or all AI videos. We did not tune thresholds on these results.

**Verification and provenance:** artifact ZIP SHA-256 `04aa1da6f42e36cf9aa512fd513dffc007c6fcc3bf8442ce689bbd8015e28e52`; exact result JSON SHA-256 `984ebfa1a368a6e1d1abe415c0f0996c2e72b344296ec0f9c7a62d9917f03d5d`; archive SHA-256 and individual source clip checksums are inside the JSON. The published result was checked against the pinned annotation digest, all 70 unique paths, each mean and count, and a recomputation of the pairwise statistics. This verifies the produced artifact, not independent replication by an external team. See [THIRD_PARTY.md](../THIRD_PARTY.md) for dataset attribution.

### Authorized pilot run

The [manual GitHub Actions workflow](../.github/workflows/videobench.yml) uses the fixed first 10 annotation items (70 original clips, seven models). All 234 temporal-consistency items reference the action category, so it needs only the approximately 3.02 GB `action.zip` archive at the [pinned dataset revision](https://huggingface.co/datasets/Video-Bench/Video-Bench_videos/tree/9000d1e14055106c8b8383c59e48da3d31648225), not the full dataset. Access is restricted to users who accept the dataset access conditions. The workflow is not triggered by pull requests, and only runs on the main branch.

1. Ask for access to the dataset while signed in to Hugging Face.
2. Create a short-lived fine-grained read-only [Hugging Face access token](https://huggingface.co/settings/tokens) restricted to read contents of the selected `Video-Bench/Video-Bench_videos` dataset. Do not enable write access or unrelated permissions.
3. In the GitHub repository, go to **Settings → Secrets and variables → Actions → New repository secret**, name the secret `HF_TOKEN`, and enter the token directly there. Never put it in chat, source, logs, a commit, or an artifact. Revoke it after completing the pilot if no longer needed. Tokens must be managed by the authorized account owner.
4. Open **Actions → Video-Bench human-rating pilot → Run workflow** on main. The temporary runner downloads the pinned archive and annotations, extracts only the selected MP4s, and runs the native-cadence standard profile. The token is available only in the download step. The uploaded artifact is `human-results.json`, not the archive or clips. Review the public artifact's derived metrics and metadata before promoting it to the repository.

Alternatively, download the two pinned inputs using your own authorized account, then run locally:

```bash
python benchmark/videobench_pilot.py --archive action.zip --annotations temporal_consistency.json --output human-results.json
```

The extractor accepts archive member paths with or without the leading `action/` folder, rejects missing, ambiguous and oversized members, and never executes or deserializes any archive content as Python. The output includes the archive SHA-256 and clip checksums. The pinned archive structure and gated download were verified in the successful pilot run; a failed future run is not a scored result. Do not redistribute original gated media.

## Next milestone

Invite independent replication of both tracks. For a future broader temporal-quality model, define candidate features (e.g., motion-compensated temporal errors or semantic consistency), explicitly split by prompt rather than randomly splitting clips, develop only on the designated training prompts, and evaluate on untouched prompts. Retain the constant baseline and the original pilot result; never tune or repeatedly select a model on the final test set. Separately commission independent event-level defect labels for precision/recall validation of the narrow QA detector.
