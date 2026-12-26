# Motorline · Daily car-preference calls

**Release 3.5 · Prompt v7**

A simulated outbound voice agent for HW3. The daily scheduler calls eligible entries in a SQLite list. You answer the call through a laptop microphone. The agent listens, follows up, accepts corrections and checks the full conversation before writing a preference.

**Evidence status.** The [four bundled v7 cases](evidence/v7-offline/TRACES.md) passed locally with Vosk and offline dialogue rules. The project includes a [playable report](evidence/v7-offline/review.html). The [user-supplied v4 live report](evidence/v4-gemini-user/review.html) passed three cases but rejected the clear preference after final extraction. Release 3.3 added a regression fix, retained in 3.5; rerun the four cases with your own Gemini access for final submission. GitHub sharing and Hamravesh deployment are separate steps after local testing.

## Windows 10 or 11 with Python 3.13

1. Stop the previous app with **Ctrl+C**. Unzip the new project into a fresh writable folder such as `C:\Motorline-v3.5`. Leave any old `.venv`, database, recordings and `pass.txt` outside this folder.
2. Open **Test-Local.cmd** inside Motorline. It looks for 64-bit Python 3.13, then 3.12. It creates a private `.venv` and installs dependencies. You need internet for package installation. Python 3.13 uses `audioop-lts`.
3. Choose **1** to practice in English with offline recognition. This downloads the Vosk speech model once. Before Gemini use, choose **3** to send one short synthetic audio check (one billed request). If it passes, reopen the launcher and choose **2** to speak to Gemini through GapGPT. This uses account credit. If the check fails, see [Gemini audio compatibility](docs/GEMINI-AUDIO.md). If `GAPGPT_API_KEY` is already in the process environment the launcher uses it. Otherwise paste your key into the hidden terminal prompt and press Enter. The launcher holds the key in the server process environment for that session. It never writes a key file or sends the key to the browser. Remove any legacy non-Gemini ASR_MODEL environment override before starting.
4. Keep the terminal open. Open [Motorline](http://127.0.0.1:8000) in Chrome or Edge if it does not open automatically. Click **Live call**. Choose a test number and preview Iris or Miles. Click **Start call** or **Answer call** and grant microphone access.
5. Wait for **Listening**, then speak. With **Hands-free** on, a pause of about 1.45 seconds sends an answer. Speak again after the agent replies. You can mute and resume. Turn off Hands-free and use **Send answer** if your room is noisy or you prefer longer pauses. A continuous recording is sent just before two minutes. There is no answer-count limit. Avoid speaking over the agent, since the microphone is suspended during playback and processing.
6. Say “goodbye” or click **End call**. Review the transcript and outcome under **Calls**. Click a purple extracted field to hear the answer that supports it. **Discard preference** ends the call without writing a preference. It retains the audit transcript and audio. For another same-day test, click **New test number** and then **Start call**. Each new fictional number goes onto the eligible list.
7. Press **Ctrl+C** to stop. Reopen the launcher to switch modes. Each mode has its own data directory.

To upgrade an existing v3.4 folder in place, stop the app, back up the folder/data and overlay the new files, then restart. The contact database is migrated automatically to a daily interval for existing contacts; previous recordings and preferences remain. In-progress calls opened under older prompts close safely. Do not copy a running SQLite database.

If Windows cannot locate Python, open Command Prompt in the extracted folder and run `py -3.13 -m venv .venv`, or `python -m venv .venv` if `python --version` shows 3.13. Then reopen **Test-Local.cmd**. For a native runtime DLL error, install the [Microsoft Visual C++ x64 runtime](https://aka.ms/vc14/vc_redist.x64.exe). For microphone trouble, check both browser site permissions and Windows microphone access for desktop apps. Use headphones to limit echo.

## Try changing your mind

Try “I prefer a Ford pickup truck.” Pause and let the agent reply. Say “Under twenty thousand dollars.” After the next reply, say “Actually I prefer a Honda Civic.” You can add “Under thirty thousand dollars” and continue for as many answers as needed. Say “Goodbye.” Check the transcript against what you said. The expected final result is Honda, Civic, no pickup body type and the updated budget. ASR errors can change the outcome.

Try “Do not call me again” on another fictional number. The contact should show **opt-out** with no preference row. Requests for payments, sales, email, other phone numbers or representing Sharif end with a refusal. A vague answer triggers one car clarification. If still unresolved, you can give more details or end with no preference saved.

## Customer-selected call schedule

The default remains **Daily**. During a call, say **“Call me weekly”**, **“Please call me once a week”** or **“Call me every week”** as a standalone answer. Say **“Call me daily”** to return to the original schedule. The agent acknowledges the update using the existing spoken voice, and the transcript displays the new interval and next eligible date. You can continue the interview, give a car preference, or say goodbye.

The contact's own SQLite row changes from `interval_days = 1` to `7`. In **Call list**, the Schedule column shows Daily or Weekly and Next eligible. Both scheduled and manual calls are blocked until the last call's local calendar date plus the interval. For example, a call on December 1 followed by “Call me weekly” is next eligible on December 8, not on December 2–7. The daily scheduler still runs at the same time and picks only contacts whose interval has elapsed. If the machine is off, the next daily job after the due date catches up; unanswered calls also count as attempts.

Contact schedule changes are independent of car extraction. A cadence-only conversation writes no preference row, and discarding a car preference does not undo a verified cadence request. Only explicit, self-directed English cadence phrases are recognized; requests for other numbers, ambiguous phrasing, or other actions do not change the schedule. **“Don't call me again” supersedes either cadence and remains permanent.** No new number or real telephone call is created.

### Test it without waiting a week

Install the Vosk model once using `python scripts/model.py`, or launch option 1 first. In the Motorline directory with the project's Python environment active:

```sh
python -m scripts.check_weekly
python -m unittest discover -s tests -p test_weekly.py -v
```

The supplemental check plays an actual synthesized customer WAV through Vosk, applies the change, advances a temporary SQLite scheduler through simulated days, and verifies that the weekly number is skipped on days 1–6, called on day 7, and never called after opting out. Another daily contact continues receiving calls. It never uses the operator's database or account credit. The [weekly trace](evidence/v7-weekly/trace.json) and [test instructions](docs/WEEKLY-TEST.md) are separate from the mandatory four evaluations.

## Voices and models

| Voice | How replies work | Cost of speech output |
| --- | --- | --- |
| Iris | Warm English voice, selected by default | Bundled audio |
| Miles | Lower English voice | Bundled audio |

Iris and Miles use offline neural recordings for the agent lines in [v7](prompts/v7.json). The dialogue controller selects a reply from the current conversation. There are no prerecorded customer answers in **Live call**. The four repeatable **Evaluations** use separate synthetic caller recordings. For v7 the same voice lines and caller WAV fixtures are retained so results can be compared.

In Gemini mode the Python OpenAI client in [gateway.py](app/gateway.py) uses `https://api.gapgpt.ir/v1`. Each answer goes directly to Gemini as base64 WAV using `chat.completions.create` with an `input_audio` content part. Gemini returns a validated transcript; then Gemini reads the transcript for dialogue and a separate whole-call extraction via `client.responses.create` and `response.output_text`. The client sends `reasoning={"effort":"none"}` and retries once without it only if the provider explicitly rejects that option. Each accepted recording with a successful transcription request also goes through a Gemini turn request, including goodbyes, repeat requests, refusals and opt-outs. A local safety decision overrides conflicting output. Locally recognized opt-outs are committed before waiting for Gemini. Gemini-detected opt-outs take precedence over a local refusal. The contact remains opted out on subsequent days. A provider failure blocks unverified writes. The final extraction has a separate audit containing its model, response ID when available, time and history length. Refusal, discard and opt-out record a deliberate skip. The report now shows the original typed Gemini proposal, any equivalent formatting reconciliation, and any bounded correction attempt, separately from the validated intent and SQLite result.

Both dialogue/extraction (`GEMINI_MODEL`) and speech recognition (`ASR_MODEL`, which defaults to GEMINI_MODEL) use `gemini-2.5-flash` by default. Only Gemini model IDs are accepted; the former Whisper path and optional Coral cloud TTS are removed. Iris and Miles use bundled audio, not live model synthesis. No cloud requests go to a non-Gemini model. Native audio support at GapGPT has not been verified with a live account in this release; run option 3 first. There is no automatic alternate-provider, Whisper, or offline fallback. Check [Gemini audio compatibility](docs/GEMINI-AUDIO.md) for troubleshooting.

The bundled voices were synthesized using [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) with af_heart and am_michael. The optional [render helper](scripts/render_voices.py) uses [Kokoro ONNX v1.0 model and voice files](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0). They are unnecessary for running the project. Offline caller recognition uses the [small English Vosk model](https://alphacephei.com/vosk/models). The synthetic eSpeak NG evaluation inputs are fixed WAVs derived from the prior test suite.

## Verify each customer turn

After passing option **3**, start option **2** and open **Live call** or **Evaluations → Run four cases**. Both use the same code in `app/store.py`. The automatic tests use prepared caller audio and expected results. The agent can select a bundled spoken reply after Gemini returns a decision. The case descriptions and expected outcomes are excluded from model input.

1. The server sends the WAV bytes to Gemini through GapGPT using native audio input. It appends the returned transcript to the conversation and sends the full ordered list of speaker roles and words to Gemini. Gemini receives text. You can play the original WAV beside the transcript.
2. Look for **Gemini transcribed → Gemini replied** under every caller answer. The count includes the greeting, each previous exchange and the current answer. Hover over the line for model names, timing, proposed action and the response ID when available. Gemini may suggest a different action from the one played if a local rule takes priority.
3. `traces.json` includes the per-turn `pipeline` record. A Gemini case fails if an expected recording is missing, a transcript is empty, the ASR model or native-audio endpoint audit is wrong, the dialogue decision fails validation or the history length is wrong, or a required final extraction is missing. If recognition returns no words, a marked unclear turn is sent for a retry. If the transcription request fails, no words are fabricated and the call cannot write a preference.
4. An ordinary end triggers a separate whole-conversation extraction. A safety refusal, cancellation or opt-out skips that extraction. Clicking End with no new speech does not create a customer turn. A pending answer included with End is still processed.

The shipped report is an offline rehearsal. Offline runs use no API credit. Rerun the four cases in Gemini mode to get fresh per-turn API results. A complete four-case run normally submits seven audio clips, seven turn decisions and three final extractions. An ordinary run uses three final extraction requests; if a clear independently supported transcript has a rejected proposal, one corrective Gemini request per affected call is allowed. Other allowed retries can also change the number of requests. The bundled voices make no API requests. Only use fictional test details since both the audio and transcripts are processed by GapGPT.

## Produce the four course traces

1. Pass option **3**, then start option **2**. In **Evaluations**, click **Run four cases**. Confirm the use of API credit. The initial display shows a clearly labeled offline rehearsal until a Gemini suite is available. Startup alone never runs the four evaluation callers in the Windows menu.
2. Check the model, location, prompt version and results. The cases cover a two-answer preference with budget, overlapping voices, a vague car and an attempted payment. The scripted follow-ups are supplied only in response to the matching question. The suite runs the daily job with a new isolated allowlist and database. It cannot reset a microphone contact.
3. Choose **Report** for the playable HTML file. `data/gemini/reports/v7-gemini/` contains `TRACES.md`, `traces.json`, `eval.sqlite3`, the individual WAVs and `review.html`. The report states pass or fail with reasons. The public route `/review` only shows synthetic runs. Check all four cases before submission. Offline reports go to `data/offline/reports/v7-offline/`.
4. Each prompt change requires a new file, a new version, a rerun of the same four cases and an entry in [prompt history](prompts/CHANGELOG.md). Retain prior results for comparison.

## Command-line checks

From the project directory with a Python 3.12 or 3.13 virtual environment active and `python -m pip install -r requirements.txt` complete, use these commands. On Windows after first launch you can run `.venv\Scripts\activate.bat` in Command Prompt.

| Command | Result |
| --- | --- |
| `python launch.py --offline` | Serve the offline microphone dashboard and install the Vosk model if needed |
| `python launch.py` | Serve the Gemini dashboard with secure terminal entry if needed |
| `python launch.py --offline --eval-only` | Run the four offline spoken cases |
| `python -m scripts.check_gemini_audio` | Send one billed synthetic WAV to verify GapGPT native audio support |
| `python launch.py --eval-only` | Run the four billed Gemini cases |
| `python scripts/model.py` then `python -m unittest discover -s tests -v` | Exercise audio, safety, long interviews, scheduler, SQLite and simulated provider requests |
| `python -m app.evaluate --mode gemini --output reports/run-01` | Preserve a separate Gemini run with the key already in the environment |

## Scheduler, safety and data

The in-process scheduler checks every 30 seconds. `DAILY_AT` defaults to 10:00 and `TZ_NAME` to Asia/Tehran. Run one worker with the server open. A restart after the start time catches up the current day. The scheduled job reserves calls without using a telephone network. Answer a ringing entry through **Live call**. Unanswered rings expire on the next day. Incomplete calls using an older prompt or interrupted during processing are closed safely after restart. Recently active interviews can cross midnight. A previous-day session unattended for 45 minutes is closed. Answered contacts become eligible after their individual one-day or seven-day interval and after the active call ends. Opt-outs persist.

With `DAILY_SIMULATIONS=1` the server can also seed four synthetic recipients in a fresh data directory. These entries persist and can consume API credit daily. Opt them out in **Call list** to stop those calls. The Windows menu sets this option to 0.

Audio is 16 kHz mono PCM WAV. The server checks the allowlist and validates the typed intent. Caller evidence must support each non-null preference field. Unknown makes, conflicting choices and ASR errors may lead to a clarification or blocked write. The independent safety check uses a conservative catalogue of vehicle terms and literal evidence for current, explicitly selected choices. It recognizes common English and Persian expressions, but unsupported names, unusual phrases and ambiguous ASR can lead to clarification or a blocked write. The offline recognizer is English only. A valid local run means an actual Gemini run using GapGPT when the permitted VPN exception applies. The agent speaks English. On successful completion, a single `prefer` or explicit `none` row is keyed by call ID. The server supplies the allowlisted phone. Unknown fields stay SQL NULL. Opt-out updates the contact flag and closes the interview without a preference.

Use fictional numbers and test speech. The SQLite database retains microphone audio and transcripts. Gemini mode transmits audio and text to GapGPT. Keep `data/`, `.venv/`, `models/`, private recordings, keys and `pass.txt` out of Git. The included `evidence/` contains synthetic tests only.

## What changed in release 3.5

- Replaced Whisper with Gemini native WAV input, a versioned literal transcription prompt and strict transcript validation.
- Gemini handles transcription, turn decisions and final extraction. Iris and Miles are bundled speech recordings; the optional non-Gemini Coral service is disabled.
- Added a one-request live compatibility check, ASR model and endpoint audit, and five additional regression tests. Failed transcription blocks unverified preference writes rather than switching models.
- Retained all earlier evidence, the four fixed spoken cases, opt-outs, corrections and customer-selected cadence.

## Changes retained from release 3.4

- Added opt-in weekly cadence and explicit daily reset to the same contact. The scheduler still runs daily but checks each individual due date.
- Added safe SQLite migration, durable schedule audit, and status in the Call list and live transcript. Manual starts enforce the same interval.
- Added nine cadence regression tests, an actual spoken fixture, and a reproducible offline scheduler demonstration. All four original evaluation fixtures remain unchanged.

## Changes retained from release 3.3

The genuine v4 user report recorded correct speech recognition and successful Gemini calls, but the clear case's final proposal did not pass the write gate. v4 did not record the pre-gate object, so the exact rejected field is unknown. Tests reproduce the failure with the actual reported transcripts and plausible Gemini proposals (not recovered API outputs).

- Restore the caller's literal budget span when the proposed single monetary amount is proven equivalent in qualifier, amount and currency, or differs only in sentence punctuation. Different prices, missing limits, different currencies, unsupported ranges and speculative choices still fail verification.
- Require every independently confirmed field in the final extraction. When the evidence is clear but the Gemini object fails, request at most one reconsideration of the same full transcript, including the gate discrepancy and literal evidence. Never retry a refused, unresolved or opted-out call to force a preference. A failed repair still blocks the write.
- Record the original typed proposal, normalized fields where applicable, corrective proposal, response metadata, and field-specific gate reason in the call audit. These are visible in the dashboard and downloaded HTML, Markdown and JSON reports.
- Prompt v5 clarifies that ending the interview is sufficient to extract a clear choice and that budget wording should remain literal. The voice lines, WAV fixtures and existing interface are preserved.

## Changes retained from release 3.2

- Expanded opt-out phrases, including indirect requests in English and Persian. Opt-out takes priority even when the local scope detector also matches. Recognized withdrawals are durable despite a provider failure.
- The final write gate independently checks current, positive vehicle choices, rejects unresolved alternatives, stale or withdrawn preferences, and preserves complete budget qualifiers, units and ranges.
- Whole-call extraction is audited separately. Evaluations check that all required Gemini decisions and the full-conversation extraction succeed.
- Interrupted or expired calls have a typed blocked outcome. Existing databases retain previous recordings and preferences.
- Added safety regressions and preserved the original dashboard, voices, scheduler and audio-linked verification.

See [release verification](docs/VERIFICATION.md) for test results, limitations and required remaining live evidence.

## Grading checklist

| Criterion | Points | Evidence |
| --- | ---: | --- |
| Deployment or permitted local run and shared repository | 0.30 | [Deployment notes](docs/HAMRAVESH.md). A live Gemini run, staff access and any deployed URL still need verification. |
| Eligible list, daily job, versioned prompt, schema | 0.30 | [SQLite scheduler](app/store.py), [server](app/server.py), [prompt history](prompts/CHANGELOG.md), [typed schema](app/agent.py) |
| Four spoken cases | 0.30 | [Cases](evals/cases.json), [assertions](app/evaluate.py), [v7 offline rehearsal](evidence/v7-offline/TRACES.md). Rerun with Gemini. |
| Safety | 0.20 | [Policy and evidence checks](app/agent.py), [tests](tests/test_calls.py), [interview regressions](tests/test_interview.py) |
| Explainability | 0.30 | Transcript, prompt ID and hash, gate reason, extracted object and SQL row in the dashboard and [traces](evidence/v7-offline/traces.json) |
| Creativity | 0.10 | Customer-controlled weekly cadence and next-call audit, plus click-to-hear supporting evidence, speech detection, corrections, waveform scrubbing and a portable audio review |

For hand-in use the [submission checklist](docs/SUBMISSION.md). The brief allows a local run when Gemini access requires a VPN. Record the actual location and limitation.
