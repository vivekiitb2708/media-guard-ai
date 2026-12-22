# Contributing

Start with a small failing test in tests/test_guard.py and a synthetic input that reproduces the problem. Keep client media, private reports and secrets out of the repository.

1. Describe the defect, the expected interval and a counterexample that should pass.
2. Implement the change and run `python -m unittest discover -s tests -v`.
3. If report semantics change, update the report documentation, viewer, fixtures and version together. Test the dashboard over HTTP, including an empty filter and an imported report.
4. Document the commands and measured results in the pull request. Credit generated code and explain what you verified personally.

A useful independent exercise is adding a WAV peak detector. Compare a quiet sine wave with an intentionally saturated signal. Explain why a single full-scale sample is insufficient evidence of sustained clipping and test the distinction between channels.

## Independent evaluation and first contributions

- No development setup needed: [try the live browser demo and report one useful or misleading finding](https://github.com/vivekiitb2708/media-guard-ai/issues/6).
- Developer-friendly first issue: [independently reproduce the four-clip native-cadence experiment](https://github.com/vivekiitb2708/media-guard-ai/issues/2).

- Reproduce the [external video screening](docs/external-evaluation.md) on another machine and file an Independent reproduction issue with the commit, decoder version and observed counts.
- Help test low-frame-rate exports, near-duplicates or intentional stills. Start with a failing test, then make a small pull request; see the [engineering review checklist](docs/engineering-review.md).
- If you have authorized access to Video-Bench, run the fixed human-rating protocol and report disagreements as well as agreement. Do not attach gated videos.
- Stars and forks are appreciated **only if the project is genuinely useful**; independent reproduction and substantive feedback are more valuable than popularity alone.
