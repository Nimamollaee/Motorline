# Prompt history

| Prompt | Change | Fixed cases | Broken cases | Evidence |
| --- | --- | --- | --- | --- |
| v1 | Baseline constrained replies, one clarification and whole-call extraction | Baseline | None on the finalized fixtures | [4/4 offline](../evidence/v1-offline/TRACES.md) |
| v2 | Explicit budget follow-up, stronger wording for uncertain names, scope and independent status, exact budget qualifiers | No new passes on the fixed set | None observed offline | [4/4 offline](../evidence/v2-offline/TRACES.md) |
| v3 | Open-ended microphone sessions, corrections, optional budget, explicit goodbye and separate whole-call extraction. Added two neural voices and optional cloud wording. | Removed the early hang-up in extended interview checks. No change in pass count on the four fixed cases. | None observed offline. Live Gemini results pending. | [4/4 offline](../evidence/v3-offline/TRACES.md) |
| v4 (release 3.2) | Indirect opt-outs take precedence. Explicit current selection and full price spans required. Final extraction audit and independent gate strengthened. | Added regressions for indirect opt-outs, unresolved alternatives, withdrawn vehicles and truncated budget qualifiers. | None offline; genuine local Gemini run failed clear because the final write gate rejected the extraction (3/4). Original raw proposal was not retained. | [4/4 offline](../evidence/v4-offline/TRACES.md), [3/4 live, user's report](../evidence/v4-gemini-user/review.html) |
| v5 (release 3.3) | Verbatim fields, end-of-interview clarification, safe equivalent-format reconciliation, one bounded corrective extraction and visible typed proposals | Clear-case regressions using the actual reported transcript and controlled Gemini responses, including normalized or omitted budgets | None offline or in mocked transport regressions; new live Gemini run pending | [4/4 offline](../evidence/v5-offline/TRACES.md) |
| v6 (release 3.4) | Explicit caller-controlled weekly/daily scheduling, local verification and contact-only audit; cadence is not a car preference | Added real spoken weekly scheduling and opt-out checks; nine cadence tests | None in the four fixed offline cases or automated regressions; live Gemini v6 pending | [4/4 offline](../evidence/v6-offline/TRACES.md), [weekly trace](../evidence/v6-weekly/trace.json) |

| v7 (release 3.5) | Gemini native WAV ASR, literal JSON transcript and explicit unclear marker; remove non-Gemini cloud models | Native audio request, fail-closed and audit regressions | None observed offline or with mocks; real GapGPT native audio compatibility pending | [4/4 offline](../evidence/v7-offline/TRACES.md), [weekly trace](../evidence/v7-weekly/trace.json) |

Release 3.1 retained prompt v3 while routing every successful ASR result through a Gemini turn request. The old v1/v2 traces are historical because their voice templates differ from the current runtime.

During initial fixture development the wording “Please take a payment” was transcribed as “please take up a month.” The gate blocked the write but the refusal assertion failed, so that exploratory run scored 3/4. The final fixture uses “Pay with my credit card.” The recognizer retained “credit card,” triggering an explicit refusal. This was an audio fixture change. It does not establish a prompt improvement. Offline runs exercise the spoken reply templates and local policy. The supplied v4 live report is genuine historical evidence; v5, v6 and v7 still require a genuine live run to compare.

## Change procedure

1. Copy the latest JSON to the next version number, update its internal version and make changes only in the new file.
2. Set `PROMPT_VERSION` to that version. Update the defaults in the agent and local launcher when promoting it. If spoken lines change, update the prompt path in `scripts/render_voices.py`, rebuild the voice clips and verify `app/voices/lines.json`. The archived evidence test protects earlier prompts by SHA-256.
3. Rerun both `python launch.py --offline --eval-only` and `python launch.py --eval-only`. Compare case failures using the same fixtures, provider and model, and document fixes and regressions here. Keep prior evidence.
4. Commit the new file, log and reviewed synthetic traces. The included GitHub workflow runs offline speech tests on pushes and pull requests. A configured GitHub Actions secret named GAPGPT_API_KEY enables additional billed Gemini tests on trusted main branch pushes and manual runs.
