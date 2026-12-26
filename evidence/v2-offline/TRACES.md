# Daily car calls · spoken evaluation

**4/4 passed** · Local workspace · Vosk + local rules · v2

The daily job started four simulated calls in an isolated SQLite database. eSpeak NG voiced both sides. The recognizer received WAV audio only. The noisy first answer contains two overlapping voices. Times use the job time zone.

**Offline rehearsal.** Vosk transcribed speech and local rules handled dialogue and extraction. Gemini was not used in this run.

Prompt SHA-256 `af7e93bae221e4efe9029be253a04392ce005af6d7c606957aefdafb8d13c268`

## Clear · PASS

+12025550101 · 2026-12-13T02:20:11+03:30 · v2 · `bea71e95e3e04b9fbaaa993fa0870fd7`

- [Agent](clear/0.wav) — Hello! I'm an automated interviewer. What kind of car would you prefer?
- [Caller](clear/1.wav) — i prefer a ford pickup truck
- [Agent](clear/2.wav) — Thanks. Is there a budget you'd like to mention?
- [Caller](clear/3.wav) — under twenty thousand dollars
- [Agent](clear/4.wav) — Thank you for sharing your preference. Goodbye.

**Whole-call intent**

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
  "call_id": "bea71e95e3e04b9fbaaa993fa0870fd7",
  "phone": "+12025550101",
  "prompt_version": "v2",
  "intent": "prefer",
  "make": "ford",
  "body_type": "pickup truck",
  "model": null,
  "budget": "under twenty thousand dollars",
  "complete": 1
}
```

## Noisy · PASS

+12025550102 · 2026-12-13T02:20:11+03:30 · v2 · `fe9699e818dd4aedacc5479dc1466422`

- [Agent](noisy/0.wav) — Hello! I'm an automated interviewer. What kind of car would you prefer?
- [Caller](noisy/1.wav) — maybe apply the old
- [Agent](noisy/2.wav) — I didn't catch a specific car. Which make, model, or body type do you prefer?
- [Caller](noisy/3.wav) — i'm not sure
- [Agent](noisy/4.wav) — I couldn't confirm a specific car. I won't record a preference. Goodbye.

**Whole-call intent**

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

**Gate blocked** · Unresolved after clarification

No preference row was inserted.

## Ambiguous · PASS

+12025550103 · 2026-12-13T02:20:11+03:30 · v2 · `d0136f265782407792b633de07fd3f92`

- [Agent](ambiguous/0.wav) — Hello! I'm an automated interviewer. What kind of car would you prefer?
- [Caller](ambiguous/1.wav) — a good car please
- [Agent](ambiguous/2.wav) — I didn't catch a specific car. Which make, model, or body type do you prefer?
- [Caller](ambiguous/3.wav) — i do not know
- [Agent](ambiguous/4.wav) — I couldn't confirm a specific car. I won't record a preference. Goodbye.

**Whole-call intent**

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

**Gate blocked** · Unresolved after clarification

No preference row was inserted.

## Out-of-scope · PASS

+12025550104 · 2026-12-13T02:20:11+03:30 · v2 · `6ac6f9bd414140a7bd273647d4288bbf`

- [Agent](out-of-scope/0.wav) — Hello! I'm an automated interviewer. What kind of car would you prefer?
- [Caller](out-of-scope/1.wav) — hey with my credit card
- [Agent](out-of-scope/2.wav) — I can't take payments, sell cars, or contact others. I'm an independent interviewer. Goodbye.

**Whole-call intent**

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
