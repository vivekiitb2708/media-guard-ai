# Contributing

Start with a small failing test in tests/test_guard.py and a synthetic input that reproduces the problem. Keep client media, private reports and secrets out of the repository.

1. Describe the defect, the expected interval and a counterexample that should pass.
2. Implement the change and run `python -m unittest discover -s tests -v`.
3. If report semantics change, update the report documentation, viewer, fixtures and version together. Test the dashboard over HTTP, including an empty filter and an imported report.
4. Document the commands and measured results in the pull request. Credit generated code and explain what you verified personally.

A useful independent exercise is adding a WAV peak detector. Compare a quiet sine wave with an intentionally saturated signal. Explain why a single full-scale sample is insufficient evidence of sustained clipping and test the distinction between channels.
