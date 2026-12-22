# Local temporal API · 0.7.0

Use a trusted local MP4 with Python 3.10+ and FFmpeg 6+ on PATH. From the repository root, run the following in a virtual environment.

```bash
python -m pip install -e ".[api]"
python -m uvicorn mg_api:app --host 127.0.0.1 --port 8000
```

Open [interactive docs](http://127.0.0.1:8000/docs) or [OpenAPI JSON](http://127.0.0.1:8000/openapi.json). In another terminal, use curl or curl.exe on Windows.

```bash
curl http://127.0.0.1:8000/health
curl -H "Content-Type: video/mp4" --data-binary "@web/ribbon.mp4" "http://127.0.0.1:8000/v1/temporal?profile=standard"
```

GET /health reports configuration. POST /v1/temporal accepts a raw MP4 body up to 20,000,000 bytes. Select sensitive (6), standard (12, default) or conservative (20). FFmpeg decodes up to 180 grayscale samples at 12 Hz. Audio is ignored. The included clip returns 96 samples. Decoder versions can change individual flags.

| Field | Meaning |
| --- | --- |
| profile, jump, hz, samples | Effective settings and number of samples |
| repeats, flicker | Lists of transition end indices. Divide by hz for seconds |
| consistency | Percent of transitions with neither flag. Intentional holds can lower it |
| meanLumaChanges | Signed differences between adjacent grayscale means, rounded to two decimals |

HTTP 413 indicates excess size, 415 incorrect media type, 422 invalid input, 503 missing decoder and 504 decoder timeout. Temporary input is removed when a request finishes. Run only on loopback with trusted files. This service lacks authentication, rate limiting and decoder isolation. The static website does not call this API.

Run `python -m unittest discover -s tests -p test_temporal.py -v` after installing the API extra.
