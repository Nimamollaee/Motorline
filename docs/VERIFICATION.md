# Release verification — Motorline 3.5

**Prompt v7 · 26 December 2026 · local verification workspace**

## Completed verification (v7)

| Check | Result |
| --- | --- |
| Automated regression suite | 78/78 passed |
| Native Gemini ASR request and audit | Passed with mocked provider: exact base64 WAV, Gemini model, versioned prompt, strict output validation |
| Failure and uncertainty handling | Passed: invalid or rejected output fails closed; unclear audio is not guessed; no Whisper fallback |
| Four spoken Vosk rehearsals | 4/4 passed |
| Weekly schedule | All nine cadence regressions and actual spoken simulated-calendar demonstration passed |
| Live GapGPT native audio | Not verified; requires your account and [one-request preflight](GEMINI-AUDIO.md) |

See the [weekly trace](../evidence/v7-weekly/trace.json) and the latest offline traces below. The Gemini requests were mocked in the automated suite, not sent to GapGPT. All historical evidence is retained.

## Observed live failure (v4, from the user's report)

The [unchanged user-supplied HTML report](../evidence/v4-gemini-user/review.html)
is a real local Gemini via GapGPT run with three of four cases passing.
The clear case transcribed both the choice ("I prefer a Ford pickup truck.")
and price ("Under twenty thousand dollars.") correctly. Gemini dialogue
requests succeeded, final extraction was marked OK, and the gate blocked
the resulting preference. No row was inserted. The initial typed proposal
was not preserved in v4, so the precise original field mismatch remains
unknown. The write gate rejects formatting such as a normalized numeric
budget, omitted budget, or incomplete intent; these possibilities were
reproduced with the exact reported transcript and mocked proposals.

## Retained verification (v6)

| Check | Result |
| --- | --- |
| Original v3.3 regression tests | 64/64 passed |
| Additional weekly scheduling tests | 9/9 passed |
| Four spoken Vosk rehearsals | 4/4 passed |
| Actual spoken weekly check, with simulated calendar dates | Passed: safe skip for days 1–6, re-call day 7, no calls after opt-out |
| Dashboard API and migration | Passed: cadence and due date visible, early manual calls rejected, existing SQLite records preserved |

The supplemental [weekly test instructions](WEEKLY-TEST.md) and [generated trace](../evidence/v6-weekly/trace.json) use a real WAV and local Vosk in an isolated database. The test data and dates are fictional. No live Gemini API request was made for v6.

## Retained verification (v5)

| Check | Result |
| --- | --- |
| Original v3.2 regression tests | 57/57 passed |
| Additional report regressions | 7/7 passed |
| Four spoken Vosk rehearsals | 4/4 passed |
| Exact four reported transcripts, controlled ASR/Gemini transport | 4/4 passed, including corrective request and SQLite insert for clear |
| Numeric formatting | Equivalent amount/qualifier/currency restores literal caller phrase; punctuation reconciled |
| Safety | Changed amount, missing qualifier, changed currency, unresolved vehicle, opt-out and failed corrective request do not write |
| Evidence integrity | Earlier archived prompts/traces and fresh v5 traces checked against SQLite and WAVs |

No real provider API request was made for v5 verification. The supplied
v4 real report remains unmodified. v5 mocks represent possible responses,
not a reconstruction of actual provider output.

The prior dashboard, voices, audio-linked fields and microphone
workflow are retained; the v6 scheduler adds a per-contact interval filter. The final gate remains conservative: it will
reject unsupported names, ambiguous transcription, or unverified
price semantics. The offline recognizer is English-only. Equivalent
format reconciliation is restricted to unambiguous single English
monetary expressions; ranges and more complex forms require literal
evidence. Each failed correction remains blocked rather than silently
falling back to local intent extraction.

## Latest offline rehearsal

| Case | Result | Database outcome |
| --- | --- | --- |
| Clear | PASS | One preference: Ford, pickup truck, no model, under twenty thousand dollars |
| Noisy | PASS | No preference; uncertainty remains |
| Ambiguous | PASS | No preference; clarification does not resolve the vehicle |
| Out of scope | PASS | Payment refused; no preference |

See [traces](../evidence/v7-offline/TRACES.md), [JSON](../evidence/v7-offline/traces.json),
[SQLite](../evidence/v7-offline/eval.sqlite3) and [playable report](../evidence/v7-offline/review.html).

## Reproduce

Install the pinned dependencies in a Python 3.12 or 3.13 environment,
then run from the Motorline directory:

```sh
python scripts/model.py
python -m unittest discover -s tests -v
python -m app.evaluate --mode offline --output reports/v7-offline-check
python -m scripts.check_weekly
python -m unittest discover -s tests -p test_weekly.py -v
```

## Remaining submission work

1. Pass option 3 in Test-Local.cmd, then run option 2 using a real GapGPT/Gemini account and
   select Evaluations → Run four cases. Expect one clear-case row and
   no rows in the three safety cases. Check the actual result.
2. If the clear case still fails, expand **Gemini extraction audit** in the
   HTML report. It now includes the original typed proposal, evidence
   normalization, rejection reason and correction attempt (if any).
3. Download the genuine v7 traces, share the repository with staff, and
   verify Hamravesh deployment or document the permitted local-run reason.
   See [the submission checklist](SUBMISSION.md).
