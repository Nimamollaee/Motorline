"""One real, billed Gemini audio request using the project's short test WAV.

Run from Motorline: python -m scripts.check_gemini_audio
The program does not create contacts, write to SQLite, send personal
recordings, or fall back to another provider/model.
"""

import getpass
import os
import sys

from app import agent, gateway


def main():
    if not os.getenv("GAPGPT_API_KEY", "").strip():
        if not sys.stdin.isatty():
            sys.exit("Run in an interactive terminal for secure key entry.")
        key = getpass.getpass("GapGPT key (hidden, this session only): ").strip()
        if not key:
            sys.exit("No key entered. No requests were made.")
        os.environ["GAPGPT_API_KEY"] = key
        del key
    audio = (agent.ROOT / "evals/audio/clear-1.wav").read_bytes()
    print(f"Sending one short synthetic WAV to {gateway.ASR} via GapGPT. This uses API credit.", flush=True)
    audit = {}
    try:
        text = gateway.transcribe(audio, audit)
    except Exception as exc:
        status = getattr(getattr(exc, "response", None), "status_code", None)
        print(f"Audio compatibility check FAILED: {type(exc).__name__}" + (f" HTTP {status}" if status else ""))
        print("No alternate model was used. Verify the API key, credit and GapGPT native input_audio support.")
        if status in (400, 404, 415, 422):
            print("The gateway may not support native WAV input for the selected Gemini model. Ask GapGPT support.")
        elif status == 401:
            print("Check the API key.")
        elif status == 402:
            print("Check account credit.")
        return 1
    print("Gemini transcription:", text)
    details = agent.vehicle_fields(text)
    if details.get("make") != "ford" or "pickup" not in details.get("body_type", "").replace("-", "").replace(" ", ""):
        print("Audio received, but the clear fixture's Ford pickup was not recognized correctly. Do not rely on this transcript.")
        return 1
    print(f"PASS — {audit['asr_model']} recognized the clear fixture through {audit['asr_endpoint']}.")
    print("Start option 2 and run the four full evaluations.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
