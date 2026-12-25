"""Loopback-only development service for trusted, local MP4 exports."""
from pathlib import Path
from subprocess import CalledProcessError, TimeoutExpired
from tempfile import TemporaryDirectory
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from mediaguard import __version__
from mg_temporal import HZ, analyze, decode, PROFILES

MAX_BYTES = 20_000_000
app = FastAPI(title="MediaGuard temporal review", version=__version__,
              description="Local MP4 screening at 12 Hz or native cadence, up to 15 seconds / 180 frames. Use trusted media only.")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


@app.get("/health")
def health():
    return {"version": app.version, "profiles": PROFILES, "max_bytes": MAX_BYTES}


@app.post("/v1/temporal", openapi_extra={"requestBody": {"required": True, "content": {
    "video/mp4": {"schema": {"type": "string", "format": "binary"}}}}},
    responses={413: {"description": "Over 20 MB"}, 415: {"description": "Expected video/mp4"},
               422: {"description": "Invalid profile or unreadable video"},
               504: {"description": "Decoder timeout"}})
async def temporal(request: Request,
                   profile: Literal["standard","sensitive","conservative"]="standard",
                   cadence: Literal["sampled", "native"]="sampled"):
    """Send raw MP4 bytes. Sampled indices map to seconds; native indices are ordinal."""
    if request.headers.get("content-type","").split(";")[0].strip().lower() != "video/mp4":
        raise HTTPException(415, "Send raw video/mp4 bytes")
    with TemporaryDirectory() as folder:
        path = Path(folder) / "input.mp4"
        size = 0
        with path.open("wb") as out:
            async for chunk in request.stream():
                size += len(chunk)
                if size > MAX_BYTES:
                    raise HTTPException(413, "File exceeds 20 MB")
                out.write(chunk)
        if not size:
            raise HTTPException(422, "Empty video")
        try:
            native = cadence == "native"
            frames = await run_in_threadpool(decode, path, native=native)
            result = await run_in_threadpool(analyze, frames, profile, hz=None if native else HZ)
            result["cadence"] = cadence
            return result
        except TimeoutExpired as exc:
            raise HTTPException(504, "FFmpeg exceeded 30 seconds") from exc
        except FileNotFoundError as exc:
            raise HTTPException(503, "Install FFmpeg") from exc
        except (CalledProcessError, ValueError) as exc:
            raise HTTPException(422, "Expected a readable MP4 with four or more samples") from exc
