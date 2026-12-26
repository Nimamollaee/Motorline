# HW3 hand-in checklist · Motorline 3.5 / prompt v7

The repository is ready for testing. Never submit the bundled offline rehearsal as an actual Gemini evaluation. Complete the following using your own GapGPT access.

- Share the Git repository with course staff and verify read access. Include its URL and the commit identifier in the submission.
- Include the public HTTPS review URL when deployed. For an eligible local run, explain the actual Gemini or VPN limitation and specify the machine that produced the evidence.
- Record the prompt version and exact model identifiers. State that calls were simulated, with synthesized test speech and a browser microphone for interactive calls.
- First pass the [Gemini audio compatibility check](GEMINI-AUDIO.md). Verify that the per-turn ASR audit identifies a Gemini model and the native audio endpoint.
- Attach the latest Gemini report downloaded from Evaluations. It includes four audio players, complete conversations, timestamps, numbers, prompt version, gate results, typed intents, database results and failure reasons. Check the engine label before submitting.
- For a local Gemini run, include the synthetic trace directory from `data/gemini/reports/v7-gemini/`. Exclude `data/gemini/calls.sqlite3`, `data/offline/calls.sqlite3`, keys and personal recordings. The checked-in Vosk runs are supplemental regression evidence.
- Include the commands used from README.md or the Hamravesh deployment steps. Describe any failed case and why it failed. Do not report a run that did not occur.

## Suggested live demonstration

1. Open a scheduled call and show the daily job timestamp. Attempt to call the same number a second time.
2. Open the clear evaluation. Click the make, then the budget. The supporting turns differ. Expand the saved row and point out the null model.
3. Play the overlapping voices, the ambiguous question and the payment refusal. Verify the three blocked writes.
4. On another simulated number, say “Call me weekly.” Show Weekly and Next eligible in the Call list. Run the separate weekly test to demonstrate days 1–6 are skipped and day 7 rings. Say “Do not call me again” to demonstrate permanent opt-out.

## Creativity statement

Motorline links each extracted car field to its supporting caller audio, allowing reviewers to click a make, body type, model or budget and hear the corresponding original speech. It also displays per-turn ASR and Gemini status and records the end-of-call extraction status. The portable report lets staff replay all four conversations and audit the resulting database decisions without installing the app.

An additional creativity feature is the caller-controlled call interval. The daily job preserves its existing behavior while respecting each contact's chosen weekly/daily cadence and permanent opt-out. The supplemental [weekly scheduler evidence](../evidence/v7-weekly/trace.json) does not replace the required four Gemini traces.
