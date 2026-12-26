"""One archival format for the microphone, offline neural voices and cloud TTS."""

import audioop
import functools
import io
import json
import os
import wave
from pathlib import Path

VOICES = Path(__file__).parent / "voices"
MAX_SECONDS = 120
MAX_BYTES = 32000 * MAX_SECONDS + 4096


def wav(pcm):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as f:
        f.setparams((1, 2, 16000, 0, "NONE", ""))
        f.writeframes(pcm)
    return buf.getvalue()


def read(data):
    with wave.open(io.BytesIO(data)) as f:
        if (f.getnchannels(), f.getsampwidth(), f.getframerate()) != (1, 2, 16000):
            raise ValueError("Expected 16 kHz mono PCM")
        pcm = f.readframes(16000 * (MAX_SECONDS + 1))
        if not 3200 <= len(pcm) <= 32000 * MAX_SECONDS or len(pcm) % 2:
            raise ValueError("Invalid recording length")
        return pcm


def cloud_wav(raw):
    """Normalize provider audio to archive format, including WAVs with streaming headers."""
    with wave.open(io.BytesIO(raw)) as f:
        rate = f.getframerate()
        if (
            f.getsampwidth() != 2
            or f.getnchannels() not in (1, 2)
            or not 8000 <= rate <= 96000
        ):
            raise ValueError("Unsupported TTS output")
        pcm = f.readframes(rate * 31)
        if f.getnchannels() == 2:
            pcm = audioop.tomono(pcm, 2, 0.5, 0.5)
    pcm = audioop.ratecv(pcm, 2, 1, rate, 16000, None)[0]
    if len(pcm) > 30 * 32000 or len(pcm) < 5000 or audioop.rms(pcm, 2) < 20:
        raise ValueError("Empty or invalid TTS audio")
    return wav(pcm)


@functools.cache
def lines():
    return json.loads((VOICES / "lines.json").read_text(encoding="utf-8"))


@functools.lru_cache(maxsize=64)
def clip(voice, key):
    if voice not in ("iris", "miles") or key not in lines():
        raise ValueError("Unknown voice or line")
    return (VOICES / voice / (key + ".wav")).read_bytes()


@functools.cache
def offline_model():
    import vosk

    vosk.SetLogLevel(-1)
    return vosk.Model(os.environ.get("VOSK_PATH", "models/vosk-model-small-en-us-0.15"))


def recognize(data):
    import vosk

    rec = vosk.KaldiRecognizer(offline_model(), 16000)
    pcm = read(data)
    segments = []
    for i in range(0, len(pcm), 8000):
        if rec.AcceptWaveform(pcm[i : i + 8000]):
            segments.append(json.loads(rec.Result())["text"])
    segments.append(json.loads(rec.FinalResult())["text"])
    return " ".join(filter(None, segments)).strip() or "[unclear]"
