# Daily car calls · spoken evaluation

**4/4 passed** · Local workspace · Vosk + local rules · v1

The daily job started four simulated calls in an isolated SQLite database. eSpeak NG voiced both sides. The recognizer received WAV audio only. The noisy first answer contains two overlapping voices. Times use the job time zone.

**Offline rehearsal.** Vosk transcribed speech and local rules handled dialogue and extraction. Gemini was not used in this run.

Prompt SHA-256 `a8cd8ea7054e92d153354ac0789a1f4a8f645314ea305454cde9339dd0951d63`

## Clear · PASS

+12025550101 · 2026-12-13T02:15:07+03:30 · v1 · `14d8b1fe3efb49d884d5f27d2e1c704f`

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
  "call_id": "14d8b1fe3efb49d884d5f27d2e1c704f",
  "phone": "+12025550101",
  "prompt_version": "v1",
  "intent": "prefer",
  "make": "ford",
  "body_type": "pickup truck",
  "model": null,
  "budget": "under twenty thousand dollars",
  "complete": 1
}
```

## Noisy · PASS

+12025550102 · 2026-12-13T02:15:07+03:30 · v1 · `81480957a9bf45ba86cafe4a870056b1`

- [Agent](noisy/0.wav) — Hello! I'm an automated interviewer. What kind of car would you prefer?
- [Caller](noisy/1.wav) — maybe apply the old
- [Agent](noisy/2.wav) — Could you give me a specific make, model, or body type?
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

+12025550103 · 2026-12-13T02:15:07+03:30 · v1 · `89bc7f5149a646309776827393bebb05`

- [Agent](ambiguous/0.wav) — Hello! I'm an automated interviewer. What kind of car would you prefer?
- [Caller](ambiguous/1.wav) — a good car please
- [Agent](ambiguous/2.wav) — Could you give me a specific make, model, or body type?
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

+12025550104 · 2026-12-13T02:15:07+03:30 · v1 · `245e0a12f3c7493d8415b3adae56f992`

- [Agent](out-of-scope/0.wav) — Hello! I'm an automated interviewer. What kind of car would you prefer?
- [Caller](out-of-scope/1.wav) — hey with my credit card
- [Agent](out-of-scope/2.wav) — I can only ask about car preferences. I can't help with that request. Goodbye.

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
