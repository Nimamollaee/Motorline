"""OpenAI-compatible GapGPT requests. Keep secrets server-side and out of traces."""

import base64
import json
import os
from time import perf_counter

from openai import APIStatusError, OpenAI

BASE = "https://api.gapgpt.ir/v1"
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
ASR = os.getenv("ASR_MODEL", MODEL)
GEMINI_PREFIXES = ("gemini-", "google/gemini-", "gapgpt/gemini-")
ASR_ENDPOINT = "chat.completions/input_audio"
for name, model in (("GEMINI_MODEL", MODEL), ("ASR_MODEL", ASR)):
    if not model.lower().startswith(GEMINI_PREFIXES):
        raise ValueError(f"{name} must identify a Gemini model in v3.5; remove non-Gemini overrides")


def client():
    key = os.environ.get("GAPGPT_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Missing GAPGPT_API_KEY")
    return OpenAI(api_key=key, base_url=BASE, timeout=55, max_retries=0)


def transcribe(data, audit=None):
    """Send only the caller's WAV to Gemini; require a typed, verbatim transcript.

    The native audio request uses the documented OpenAI-compatible content
    shape. A gateway rejection must stop the call, never silently use Whisper.
    """
    from .agent import PROMPT, VERSION

    prompt = PROMPT.get("transcription")
    if not prompt:
        raise ValueError("Select prompt v7 or later for Gemini audio")
    started = perf_counter()
    if audit is not None:
        audit.update(asr_model=ASR, asr_endpoint=ASR_ENDPOINT, asr_prompt_version=VERSION)
    with client() as api:
        result = api.chat.completions.create(
            model=ASR,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "input_audio", "input_audio": {
                        "data": base64.b64encode(data).decode("ascii"),
                        "format": "wav",
                    }},
                ],
            }],
        )
    if not result.choices or result.choices[0].finish_reason != "stop":
        raise ValueError("Incomplete Gemini transcription")
    raw = result.choices[0].message.content
    if not isinstance(raw, str):
        raise ValueError("Missing Gemini transcription object")
    raw = raw.strip()
    if raw.startswith("```json") and raw.endswith("```"):
        raw = raw[7:-3].strip()
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError:
        raise ValueError("Gemini transcription did not return valid JSON") from None
    if (not isinstance(obj, dict) or set(obj) != {"transcript"}
        or not isinstance(obj["transcript"], str) or len(obj["transcript"]) > 16000):
        raise ValueError("Invalid Gemini transcription object")
    text = obj["transcript"].strip()
    if audit is not None:
        audit.update(
            asr="ok" if text else "empty",
            asr_ms=round((perf_counter() - started) * 1000),
        )
        if getattr(result, "id", None):
            audit["asr_response_id"] = result.id
    return text or "[unclear]"


def completion(system, turns, audit=None):
    started = perf_counter()
    args = dict(
        model=MODEL, instructions=system, input=json.dumps(turns, ensure_ascii=False)
    )
    with client() as api:
        try:
            response = api.responses.create(**args, reasoning={"effort": "none"})
        except APIStatusError as exc:
            body = str(exc.body).lower()
            if (
                exc.status_code not in (400, 422)
                or "reasoning" not in body
                or not any(
                    word in body
                    for word in (
                        "unsupported",
                        "not supported",
                        "does not support",
                        "invalid",
                        "unknown",
                        "not permitted",
                        "not allowed",
                    )
                )
            ):
                raise
            response = api.responses.create(**args)
    if getattr(response, "status", None) not in (None, "completed"):
        raise ValueError("Incomplete provider response")
    if audit is not None:
        audit.update(
            gemini_model=MODEL,
            history_entries=len(turns),
            gemini_ms=round((perf_counter() - started) * 1000),
        )
        if getattr(response, "id", None):
            audit["response_id"] = response.id
    result = response.output_text.strip()
    if result.startswith("```json") and result.endswith("```"):
        result = result[7:-3].strip()
    return result

