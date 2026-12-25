# Research and benchmarks

What has been measured, including results that did not work out. None of these experiments is part of the delivery checks.

## External evaluation — real AI-generated MP4s

[Measured report](external-evaluation.md) · [Raw observations](../benchmark/external_results.json) · [Reproduce](../benchmark/external.py) · [Human-rating protocol](../benchmark/human_eval.py)

Four original CogVideoX-2B gallery exports reveal a sampling confound: 12 Hz sampling created 100 repeated transitions across 292 transitions in 8 fps videos; native-cadence analysis found zero exact repeats across 192 transitions. These are observed signals, **not labeled accuracy or proof of perfect quality**. The local temporal API now exposes native cadence. **Independent human-rating pilot:** on 70 Video-Bench clips across seven models, all 192 non-tied human comparisons were detector ties; pairwise agreement was 50% (the constant baseline). All clips received the same narrow temporal score, despite mean human ratings spanning 1.5–5.0. This is a negative result: repeat/flicker screening alone does not rank broad temporal quality in this pilot. [Raw result](../benchmark/videobench_pilot_results.json) · [Successful workflow](https://github.com/vivekiitb2708/media-guard-ai/actions/runs/51173596431) · [Method and limitations](external-evaluation.md#track-b--independent-human-ratings).

**Prompt-disjoint experiment:** [motion and appearance ranker](temporal-ranking-experiment.md) fitted on 252 development clips and tested on 168 held-out clips (eight distinct prompts; all prior pilot prompts excluded). Held-out pairwise agreement improved to **73.16%** (338 correct, 124 wrong, 0 detector ties) from **50.65%** for the existing scanner and 50.00% for a constant baseline. The paired improvement was 22.51 percentage points (descriptive whole-prompt bootstrap interval: 17.02–29.11 points). [Exact result JSON](../benchmark/videobench_holdout_results.json) · [Successful workflow](https://github.com/vivekiitb2708/media-guard-ai/actions/runs/51179293011). This small exploratory split does not establish event-detection accuracy, unseen-model generalization, or production readiness.

## Camera benchmark · 0.7.0 and local API · 0.8.0

[Explore results](https://vivekiitb2708.github.io/media-guard-ai/benchmark.html) · [Technical report](benchmark.md) · [Run the API](api.md) · [Raw JSON](../web/benchmark.json)

Five CC0 camera clips support 50 controlled cases. The standard profile missed 65 of 175 positive transition labels. The sensitive profile missed 25 but raised 40 false alarms. Both had 97.2% accuracy. Compare precision and recall before choosing a threshold. These results measure injected defects on decoded frames. Real AI video event-level accuracy remains unmeasured; see the separate model-output screening above.

## Compare video exports · 0.6.0

[Run a comparison](https://vivekiitb2708.github.io/media-guard-ai/compare.html) · [Read the method and benchmark](temporal.md) · [Inspect the 11 synthetic cases](../tests/temporal.js)

Compare two aligned edits locally. Scrub both previews together, jump to repeated samples or brightness flicker, and save a JSON record. The first 15 shared seconds are sampled at 12 Hz. The consistency score describes two temporal signals only.
