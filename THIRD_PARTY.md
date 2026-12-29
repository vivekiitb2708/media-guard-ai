# Third-party material and attribution

The MIT license covers this project's original code and documentation, to the
extent the contributors hold those rights. It does not relicense outside
datasets, models, software, or media.

- The controlled camera benchmark references [Shotstack test-media](https://github.com/shotstack/test-media/tree/b790a2b72325feecd189291c52663ed8123b1839), CC0-1.0; see the original [license](https://github.com/shotstack/test-media/blob/b790a2b72325feecd189291c52663ed8123b1839/LICENSE). Credit Jeff Shillitto and Scott Ko as described in the [camera report](docs/benchmark.md).
- `web/studio` and `docs/sample-review.pdf` contain reduced, edited frames from the same CC0-1.0 test media. The sound gap and black frames were added for the sample.
- `web/studio/archivo.woff2` is [Archivo](https://github.com/Omnibus-Type/Archivo) under the SIL Open Font License 1.1. See `web/studio/archivo-license.txt`.
- The external screening manifest references the four numbered clips in [CogVideo](https://github.com/zai-org/CogVideo/tree/7a1af7154511e0ce4e4be8d62faa8c5e5a3532d2/resources/videos), credited to the CogVideoX authors (Yang et al., [paper](https://arxiv.org/abs/2408.06072)). These upstream videos are downloaded temporarily, not redistributed here. Consult the upstream terms before reuse.
- The optional human-label evaluation accepts [Video-Bench](https://github.com/Video-Bench/Video-Bench/tree/d40b917c4238011aea27d24f85b1e3bf996715bd) annotations and user-provided authorized copies of the corresponding videos. The videos are gated and are not bundled or relicensed. Credit Han et al., [paper](https://arxiv.org/abs/2504.04907).
- FFmpeg, NumPy, FastAPI, Uvicorn, HTTPX, Playwright and ReportLab retain their own licenses. This project does not distribute them or their binaries.

- The optional holdout workflow installs the bundled FFmpeg executable through [imageio-ffmpeg 0.6.0](https://pypi.org/project/imageio-ffmpeg/0.6.0/). The wrapper and its included FFmpeg binary retain their own respective licenses; binaries are not committed to this repository.
