# Changelog

## Unreleased

- Publish successful 420-clip prompt-disjoint Video-Bench experiment: 73.16% held-out pairwise agreement vs 50.65% existing scanner (+22.51 points), with exact artifact, prompt-cluster uncertainty and limitations. Production QA unchanged.
- Add public browser-testing and reproduction invitations; bound decoder setup and record cancelled pre-evaluation attempt.

- Freeze a separate experimental motion/appearance ranking protocol with a prompt-disjoint Video-Bench split and manual workflow. The original negative pilot remains unchanged.

- Add manual authorized Video-Bench pilot workflow, archive checks and citation DOI for v0.8.0.
- Publish the fixed 70-clip human-rated pilot and its negative result: 192 detector ties, 0.50 pairwise agreement (constant baseline). Retain the immutable v0.8.0 archive and do not claim broad temporal quality accuracy.

## 0.8.0

- Add MIT license for original software, third-party attribution, security policy and contribution templates.
- Measure all four pinned CogVideoX-2B original gallery outputs, keeping source hashes and raw observations.
- Add native-cadence temporal decoding and optional API parameter; retain 12 Hz default for compatibility. Native indices are ordinal and hz is null.
- Add a pinned Video-Bench human-rating adapter and pairwise baseline. Human-alignment results are pending authorized video dataset access.
- Add native cadence, annotation validation and ranking regression tests; expand CI to Python 3.10 and 3.12 and add reproducible external screening workflow.
- Document engineering ownership exercises and independent reproduction requirements.

## 0.7.0

- Camera-source injected-defect benchmark and local temporal API.
