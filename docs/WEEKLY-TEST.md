# Supplemental weekly schedule test (v7)

User request: change only this contact's future call schedule from daily to weekly.

## Run

From the Motorline folder in the project's Python virtual environment (for Windows Command Prompt: `.venv\Scripts\activate.bat`):

```
python scripts/model.py
python -m scripts.check_weekly
python -m unittest discover -s tests -p test_weekly.py -v
```

The demonstration runs with actual synthesized speech through Vosk, a disposable SQLite database, and simulated local calendar dates. It never uses Gemini credit, contacts the telephone network, or changes the live dashboard database. The [weekly caller sound](../evals/audio/weekly.wav) was synthesized from “Call me weekly” with FFmpeg/libflite (slt voice); it is an additional fixture, not one of the four course evaluation files.

## Verified results

| Simulated day | Weekly contact | Separate daily contact |
| --- | --- | --- |
| 0 (Dec 1) | Called; spoken weekly request changes interval to 7 | Called |
| 1–6 (Dec 2–7) | All skipped | Called each day |
| 7 (Dec 8) | Called; spoken opt-out closes the contact | Called |
| 8 and 14 | Excluded (opt-out) | Called |

The program also attempts manual starts on days 1–6 and asserts all are denied. The [generated JSON](../evidence/v7-weekly/trace.json) contains the actual transcribed turns, typed call intents, schedule-change audit, prompt hash, scheduler timeline and final contact data. The weekly request alone generates no car-preference row.

The nine automated tests in [test_weekly.py](../tests/test_weekly.py) additionally cover:

- Persistent weekly scheduling across restart and unanswered weekly rings.
- Explicit daily reset and preservation of an earlier car preference.
- A schedule request in the final buffered answer or followed by goodbye.
- Opt-out priority, scope and uncertainty restrictions.
- Literal caller evidence for model proposals and provider failure handling.
- SQLite migration and the dashboard API's schedule date and early-call restriction.

## Manual microphone demonstration

1. Start option **1** (offline English practice) or **2** (Gemini with your key).
2. Open **Live call**, make or answer a simulated call, and say **“Call me weekly.”**
3. Listen for the existing spoken acknowledgement (“Got it. I've updated that detail.”) and inspect the caller turn's **Schedule updated: Weekly** audit. End the call.
4. Open **Call list**. The number shows Weekly and its next eligible date, seven local calendar days after the call date. It cannot be started again before then.
5. The separate test above advances the simulated scheduler so you need not wait seven real days.

The current version was verified offline and with controlled Gemini responses. Live Gemini remains a user-run submission check. The four original course evaluations are unchanged.
