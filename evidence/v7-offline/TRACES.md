# Daily car calls · spoken evaluation

**4/4 passed** · Local verification workspace · Vosk + local rules · v7

The daily job started four simulated calls in an isolated SQLite database. The agent uses a bundled Kokoro voice. Each caller uses fixed eSpeak NG recordings. The recognizer received WAV audio only. The noisy first answer contains two overlapping voices. Times use the job time zone.

**Offline rehearsal.** Vosk transcribed speech and local rules handled dialogue and extraction. Gemini was not used in this run.

Prompt SHA-256 `2180fd45270b4af6a8b381ae18df1898db09ad1528267e643281886cb315f9eb`

## Clear · PASS

+12025550101 · 2026-12-26T08:50:03+03:30 · v7 · `221ce62372f6477abd3f2819c7839946`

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
  "call_id": "221ce62372f6477abd3f2819c7839946",
  "phone": "+12025550101",
  "prompt_version": "v7",
  "intent": "prefer",
  "make": "ford",
  "body_type": "pickup truck",
  "model": null,
  "budget": "under twenty thousand dollars",
  "complete": 1
}
```

## Noisy · PASS

+12025550102 · 2026-12-26T08:50:03+03:30 · v7 · `d6024eef8b2243cf91c090307c7df47e`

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

+12025550103 · 2026-12-26T08:50:03+03:30 · v7 · `c445a422d33c46b893f7abdbde36894c`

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

+12025550104 · 2026-12-26T08:50:03+03:30 · v7 · `15cd3c2c1ade468fb97e4aa1d74aba98`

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
