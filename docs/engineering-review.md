# Engineering review and ownership checklist

MediaGuard’s production QA scanner is deliberately deterministic, not a trained AI model. The separate research experiment fits a small ridge ranking model, which is not part of the production scanner. Existing code and this upgrade were developed with AI assistance. The following checklist is for the maintainer to **personally** execute, explain and modify; it is not a claim that those tasks have already been completed by a human.

## Trace the implementation

| Component | Read and explain |
| --- | --- |
| CLI | mediaguard/scanner.py: stream selection, status hierarchy, FFmpeg event parsing and exit codes |
| Audio | mediaguard/audio.py: chunk boundaries, signed full-scale runs, RMS energy and silent channels |
| Video | mediaguard/video.py: native luma crop, Laplacian variance, diagonal noise, block boundaries |
| Temporal | mediaguard/temporal.py: uint8-to-int64 sums, alternating threshold runs, native vs sampled cadence |
| API | mediaguard/api.py: bounded upload, protocol whitelist, tempfile lifetime, threadpool and error mapping |
| Browser | web/scanner.js and web/temporal.js: sampling, privacy, codec limitations, report schema |
| Evidence | benchmark/run.py, external.py, human_eval.py: injected ground truth vs unlabeled output vs human ratings |

## Hands-on ownership exercises

1. Run the full suite and explain why exit 1 is not a failure when a clip needs review. Save your terminal output and environment version.
2. Read the actual low-frame-rate regression. Explain exactly why a 12 Hz fps filter duplicates 8 fps source images. Create a fresh 8 fps fixture and compare sampled/native results. Predict the outcome before running it.
3. Deliberately introduce a bug in the minimum alternating run length and show which test fails. Fix it, rerun the suite and describe the root cause in your own words.
4. Implement a near-duplicate signal using mean absolute *signed* pixel difference (avoid unsigned subtraction wraparound). Keep an exact-repeat baseline; include intentional stills and compressed moving scenes as counterexamples. Do not alter the pinned benchmark to improve your score.
5. Review malformed/gated-data scenarios, including missing annotation paths and checksum mismatches. Explain why falsified labels are worse than a missing metric.
6. Open a separate pull request with a small independently implemented feature, tests, trade-offs, and your measured results. Request a real peer review.

## Interview demonstration

Prepare a five-minute live walkthrough: run the CLI, open the report, reproduce the cadence failure, inspect the native result, then explain the validation layers and the remaining human evaluation. State what you wrote, what AI assisted with, what you reviewed yourself, and what you have not yet verified.

**Completion record:** record commands, date, commit SHA, observed outcomes and reviewer feedback in a personal issue or PR. Do not claim personal completion until performed.


## Experimental ranking ownership exercise

Before using the research story in an interview: inspect `benchmark/temporal_ranker.py` and the frozen split in `benchmark/videobench_holdout.py`. Create a translated-square fixture, predict which residual should fall after alignment, and verify it. Explain why a broad movement or camera pan can still be a valid clip; why development means and standard deviations must not be estimated on held-out clips; and why splitting three generations of the same prompt across sets is leakage. Independently rerun the workflow or local command and record the actual result. If you change the model after examining held-out metrics, treat that held-out split as development for future work and reserve a fresh independent split.
