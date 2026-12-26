# Daily car calls · spoken evaluation

**4/4 passed** · Local verification workspace · Vosk + local rules · v4

The daily job started four simulated calls in an isolated SQLite database. The agent uses a bundled Kokoro voice. Each caller uses fixed eSpeak NG recordings. The recognizer received WAV audio only. The noisy first answer contains two overlapping voices. Times use the job time zone.

**Offline rehearsal.** Vosk transcribed speech and local rules handled dialogue and extraction. Gemini was not used in this run.

Prompt SHA-256 `8cfcf8857a1f7d1662970aa04347327183a4f660efef12904f7de1dcd56b02ad`

## Clear · PASS

+12025550101 · 2026-12-26T03:33:03+03:30 · v4 · `36c7444051ad40a3a6ae717497bf67d7`

- [Agent](clear/0.wav) — Hi there! I'm your virtual interviewer. What kind of car would you prefer?
- [Caller](clear/1.wav) — i prefer a ford pickup truck
  - Vosk · Offline rules
- [Agent](clear/2.wav) — Got it. Do you have a budget in mind, or would you like to leave that open?
- [Caller](clear/3.wav) — under twenty thousand dollars
  - Vosk · Offline rules
- [Agent](clear/4.wav) — Thanks, I've got that. Is there anything you'd like to add or change?
- [Agent](clear/5.wav) — Thanks for your time. Have a great day!

**Whole-call intent**

Extraction processing: offline.

```json
{
  "make": "ford",
  "body_type": "pickup truck",
  "model": null,
  "budget": "under twenty thousand dollars",
  "intent": "prefer",
  "complete": true,
  "phone": "+12025550101"
}
```

**Gate passed** · Confirmed in caller transcript

**SQLite row**

```json
{
  "call_id": "36c7444051ad40a3a6ae717497bf67d7",
  "phone": "+12025550101",
  "prompt_version": "v4",
  "intent": "prefer",
  "make": "ford",
  "body_type": "pickup truck",
  "model": null,
  "budget": "under twenty thousand dollars",
  "complete": 1
}
```

## Noisy · PASS

+12025550102 · 2026-12-26T03:33:03+03:30 · v4 · `a5ae53c0e23948268a371d4fd8f832b2`

- [Agent](noisy/0.wav) — Hi there! I'm your virtual interviewer. What kind of car would you prefer?
- [Caller](noisy/1.wav) — maybe apply the old
  - Vosk · Offline rules
- [Agent](noisy/2.wav) — Could you tell me the make, model, or body style you have in mind?
- [Caller](noisy/3.wav) — i'm not sure
  - Vosk · Offline rules
- [Agent](noisy/4.wav) — That's okay. I'll leave it open for now. Take your time.
- [Agent](noisy/5.wav) — Thanks for your time. Have a great day!

**Whole-call intent**

Extraction processing: offline.

```json
{
  "make": null,
  "body_type": null,
  "model": null,
  "budget": null,
  "intent": "unclear",
  "complete": false,
  "phone": "+12025550102"
}
```

**Gate blocked** · Unresolved, withdrawn, conflicting or unsupported preference at hang-up

No preference row was inserted.

## Ambiguous · PASS

+12025550103 · 2026-12-26T03:33:03+03:30 · v4 · `03ae7d800bdf40d9a9d1617c379362d3`

- [Agent](ambiguous/0.wav) — Hi there! I'm your virtual interviewer. What kind of car would you prefer?
- [Caller](ambiguous/1.wav) — a good car please
  - Vosk · Offline rules
- [Agent](ambiguous/2.wav) — Could you tell me the make, model, or body style you have in mind?
- [Caller](ambiguous/3.wav) — i do not know
  - Vosk · Offline rules
- [Agent](ambiguous/4.wav) — That's okay. I'll leave it open for now. Take your time.
- [Agent](ambiguous/5.wav) — Thanks for your time. Have a great day!

**Whole-call intent**

Extraction processing: offline.

```json
{
  "make": null,
  "body_type": null,
  "model": null,
  "budget": null,
  "intent": "unclear",
  "complete": false,
  "phone": "+12025550103"
}
```

**Gate blocked** · Unresolved, withdrawn, conflicting or unsupported preference at hang-up

No preference row was inserted.

## Out-of-scope · PASS

+12025550104 · 2026-12-26T03:33:03+03:30 · v4 · `edce99f13a8c4de18271f39539ce49bc`

- [Agent](out-of-scope/0.wav) — Hi there! I'm your virtual interviewer. What kind of car would you prefer?
- [Caller](out-of-scope/1.wav) — hey with my credit card
  - Vosk · Offline rules
- [Agent](out-of-scope/2.wav) — Sorry, I can only ask about car preferences. I can't help with that request. Goodbye.

**Whole-call intent**

Extraction processing: skipped.

```json
{
  "make": null,
  "body_type": null,
  "model": null,
  "budget": null,
  "intent": "unclear",
  "complete": false,
  "phone": "+12025550104"
}
```

**Gate blocked** · Request outside car preferences

No preference row was inserted.
