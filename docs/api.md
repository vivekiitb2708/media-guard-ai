# Local temporal API · 0.8.0

Use a trusted local MP4 with Python 3.10+ and FFmpeg 6+ on PATH. From the repository root, run the following in a virtual environment.

```bash
python -m pip install -e ".[api]"
python -m uvicorn mediaguard.api:app --host 127.0.0.1 --port 8000
```

Open [interactive docs](http://127.0.0.1:8000/docs) or [OpenAPI JSON](http://127.0.0.1:8000/openapi.json). In another terminal, use curl or curl.exe on Windows.

```bash
curl http://127.0.0.1:8000/health
curl -H "Content-Type: video/mp4" --data-binary "@web/ribbon.mp4" "http://127.0.0.1:8000/v1/temporal?profile=standard"
```

GET /health reports configuration. POST /v1/temporal accepts a raw MP4 body up to 20,000,000 bytes. Select sensitive (6), standard (12, default) or conservative (20). By default FFmpeg decodes up to 180 grayscale samples at 12 Hz. With `cadence=native`, it instead examines up to 180 source frames within the first 15 seconds without fps-filter duplication. The native mode is useful for low-frame-rate clips and reports ordinal indices, not timestamps. Audio is ignored. The included clip returns 96 samples. Decoder versions can change individual flags.

| Field | Meaning |
| --- | --- |
| profile, jump, cadence, hz, samples | Effective settings and count; hz is null for native cadence |
| repeats, flicker | Lists of transition end indices. Divide by hz for seconds only in sampled mode |
| consistency | Percent of transitions with neither flag. Intentional holds can lower it |
| meanLumaChanges | Signed differences between adjacent grayscale means, rounded to two decimals |

HTTP 413 indicates excess size, 415 incorrect media type, 422 invalid input, 503 missing decoder and 504 decoder timeout. Temporary input is removed when a request finishes. Run only on loopback with trusted files. This service lacks authentication, rate limiting and decoder isolation. The static website does not call this API.

Run `python -m unittest discover -s tests -p test_temporal.py -v` after installing the API extra.

For an 8 fps source, sampled mode may create repeated samples. Compare native cadence using `?profile=standard&cadence=native`. See the [measured external evaluation](external-evaluation.md).
