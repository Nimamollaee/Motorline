"""Authenticated operator dashboard. Run as one worker with one mounted SQLite volume."""

import asyncio
import base64
import contextlib
import hmac
import json
import logging
import os
import subprocess
import sys
import threading
import wave
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import agent, audio, evaluate, review, store

MODE = os.getenv("MODE", "gemini" if os.getenv("GAPGPT_API_KEY") else "offline")
PASSWORD = os.getenv("DASHBOARD_PASSWORD", "")
HOSTED = os.getenv("HOSTED") == "1"
DIR = Path(__file__).parent / "static"
REPORTS = store.DB.parent / "reports"
running = threading.Lock()
log = logging.getLogger("uvicorn.error")


def daily():
    for cid, scenario in store.tick(MODE):
        if scenario:
            evaluate.simulate(cid, scenario)


async def scheduler():
    while True:
        try:
            await asyncio.to_thread(daily)
        except Exception as exc:
            log.error("Scheduler error: %s", type(exc).__name__)
        await asyncio.sleep(30)


@contextlib.asynccontextmanager
async def lifespan(app):
    if MODE not in ("offline", "gemini"):
        raise RuntimeError("Invalid MODE")
    if MODE == "gemini" and not os.getenv("GAPGPT_API_KEY", "").strip():
        raise RuntimeError("GAPGPT_API_KEY is required for Gemini")
    if HOSTED and len(PASSWORD) < 16:
        raise RuntimeError("Set a strong DASHBOARD_PASSWORD (16+ characters)")
    store.init()
    if os.getenv("DAILY_SIMULATIONS") == "1":
        for n, scenario in enumerate(evaluate.CASES, 1):
            try:
                store.add(f"+1202555010{n}", scenario)
            except store.Denied:
                pass
    task = asyncio.create_task(scheduler())
    yield
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.url.path not in ("/healthz", "/review"):
        if PASSWORD:
            expected = b"Basic " + base64.b64encode(("operator:" + PASSWORD).encode())
            if not hmac.compare_digest(
                request.headers.get("authorization", "").encode(), expected
            ):
                return Response(
                    status_code=401,
                    headers={"WWW-Authenticate": 'Basic realm="Motorline"'},
                )
        elif request.url.hostname not in (
            "127.0.0.1",
            "localhost",
            "::1",
            "testserver",
        ):
            return Response("Authentication required on public hosts", 403)
        if request.method == "POST" and request.headers.get("x-motorline") != "1":
            return Response(status_code=403)
    result = await call_next(request)
    result.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; media-src 'self' blob: data:; frame-ancestors 'none'; base-uri 'none'",
            "Referrer-Policy": "no-referrer",
        }
    )
    return result


@app.exception_handler(store.Denied)
async def denied(request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.get("/healthz")
def health():
    with store.tx() as db:
        db.execute("SELECT 1 FROM contacts LIMIT 1")
    return {"ok": True}


@app.get("/")
def home():
    return FileResponse(DIR / "index.html")


@app.get("/static/{name}")
def assets(name: str):
    if name not in (
        "style.css",
        "client.js",
        "live.js",
        "live.css",
        "capture.js",
        "mark.svg",
    ):
        raise HTTPException(404)
    return FileResponse(DIR / name)


def folder():
    last = REPORTS / f"{agent.VERSION}-{MODE}"
    if (last / "traces.json").exists():
        return last
    bundled = agent.ROOT / "evidence" / f"{agent.VERSION}-offline"
    if (bundled / "traces.json").exists() and (bundled / "review.html").exists():
        return bundled
    return agent.ROOT / "evidence" / "v7-offline"


@app.get("/api/state")
def state():
    path = folder() / "traces.json"
    return dict(
        **store.overview(),
        version=agent.VERSION,
        mode=MODE,
        model=agent.MODEL if MODE == "gemini" else "Vosk + local rules",
        asr_model=agent.ASR if MODE == "gemini" else "Vosk",
        schedule=store.DAILY,
        zone=str(store.TZ),
        running=running.locked(),
        today=str(store.now().date()),
        cases=json.loads(path.read_text(encoding="utf-8")) if path.exists() else [],
    )


class Phone(BaseModel):
    phone: str


@app.post("/api/contacts")
def add(body: Phone):
    store.add(body.phone)
    return {"ok": True}


@app.post("/api/optout")
def optout(body: Phone):
    store.optout(body.phone)
    return {"ok": True}


@app.post("/api/start")
def start(body: Phone):
    return {"id": store.start(body.phone, MODE)}


@app.get("/api/call/{cid}")
def call(cid: str):
    return store.trace(cid)


class Options(BaseModel):
    voice: str = "iris"


@app.get("/api/preview/{voice}")
def preview(voice: str):
    if voice not in ("iris", "miles"):
        raise HTTPException(404)
    return Response(audio.clip(voice, "open"), media_type="audio/wav")


@app.post("/api/call/{cid}/answer")
def answer(cid: str, body: Options):
    return store.accept(cid, body.voice)


@app.post("/api/call/{cid}/discard")
def discard(cid: str):
    return store.respond(cid, end="cancel")


@app.post("/api/call/{cid}/turn")
async def respond(cid: str, request: Request, final: bool = False):
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > audio.MAX_BYTES:
            raise HTTPException(413, "Maximum 120 seconds")
    try:
        return await asyncio.to_thread(store.respond, cid, bytes(data), final)
    except (ValueError, wave.Error, EOFError):
        raise HTTPException(
            400, "Use a 16 kHz mono PCM WAV between 0.1 and 120 seconds"
        ) from None


@app.post("/api/call/{cid}/end")
def end(cid: str):
    return store.respond(cid, end=True)


@app.get("/api/audio/{cid}/{seq}")
def get_audio(cid: str, seq: int):
    with store.tx() as db:
        audio = db.execute(
            "SELECT audio FROM turns WHERE call_id=? AND seq=?", (cid, seq)
        ).fetchone()
    if not audio:
        raise HTTPException(404)
    return Response(audio[0], media_type="audio/wav")


@app.get("/api/sample/{case}/{seq}")
def sample(case: str, seq: int):
    if case not in evaluate.CASES or seq < 0:
        raise HTTPException(404)
    path = folder() / case / f"{seq}.wav"
    if not path.exists():
        raise HTTPException(404)
    return FileResponse(path, media_type="audio/wav")


@app.get("/review")
def public_results():
    return Response(review.html(folder()), media_type="text/html")


@app.get("/api/report")
def download():
    return FileResponse(folder() / "TRACES.md", filename="TRACES.md")


def evaluate_all():
    import shutil
    import tempfile

    try:
        REPORTS.mkdir(exist_ok=True, parents=True)
        dst = REPORTS / f"{agent.VERSION}-{MODE}"
        staging = Path(tempfile.mkdtemp(dir=REPORTS))
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "app.evaluate",
                "--mode",
                MODE,
                "--output",
                str(staging),
            ],
            timeout=1200,
        )
        if result.returncode in (0, 10) and (staging / "traces.json").exists():
            if dst.exists():
                shutil.rmtree(dst)
            staging.rename(dst)
    finally:
        if "staging" in locals() and staging.exists():
            shutil.rmtree(staging)
        running.release()


@app.post("/api/evaluate")
def run_evals():
    if not running.acquire(blocking=False):
        raise store.Denied("Already running")
    threading.Thread(target=evaluate_all, daemon=True).start()
    return {"started": True}
