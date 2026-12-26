# Gemini-only cloud pipeline (v3.5)

## Check the connection before running evaluations

1. Extract the complete project into a fresh folder. Stop the previous version first.
2. Remove an old ASR_MODEL environment override if you set it to Whisper. For the current PowerShell session: `Remove-Item Env:ASR_MODEL -ErrorAction SilentlyContinue`. Remove a persistent override from Windows Environment Variables if one exists.
3. Open Test-Local.cmd, choose **3**, and enter the GapGPT API key when prompted (input is hidden). This sends one short synthetic Ford pickup utterance and consumes API credit. No personal recording or database is used.
4. Look for PASS and a Gemini model and native audio endpoint. If the check succeeds, reopen Test-Local.cmd, choose **2**, and run the four evaluations.
5. Check the actual transcript, Gemini transcription audit, turn decisions and final database results. The preflight tests one fixture, not all cases.

With the project's Python environment already active, the same compatibility check is:

```sh
python -m scripts.check_gemini_audio
```

## Model configuration

The default GEMINI_MODEL is gemini-2.5-flash. ASR_MODEL defaults to GEMINI_MODEL. Both must identify Gemini models. The existing GapGPT API base URL remains https://api.gapgpt.ir/v1. The audio request uses the OpenAI-compatible chat completions format with a base64 WAV input_audio content part, as described in the [Google Gemini compatibility documentation](https://ai.google.dev/gemini-api/docs/openai). Dialogue and final extraction continue using the existing Responses endpoint. Audio playback uses the two bundled voices; Coral cloud TTS is not enabled. Offline option 1 still uses Vosk and local rules.

## Limitations and errors

The request format, validation, fail-closed behavior and evaluation audit were verified with controlled provider mocks. Actual GapGPT forwarding of native Gemini WAV input has not been confirmed with a live account. Google documentation alone does not guarantee GapGPT support.

- HTTP 401: verify your key.
- HTTP 402: check account credit.
- HTTP 400, 404, 415 or 422: confirm the selected Gemini model and ask GapGPT support whether it accepts the native audio input content type on chat completions.
- A wrong transcript or invalid JSON: do not treat it as a valid evaluation. Review the error and the actual recording.
- Connection errors: verify that the gateway is reachable.

There is no silent Whisper or alternate-provider fallback. Failed transcription stops unverified preference writes. If the gateway does not support native audio and your submission deadline is near, the older v3.4 remains available as a separate version, with its documented Whisper recognition and Gemini dialogue/extraction. Do not label its ASR as Gemini.
