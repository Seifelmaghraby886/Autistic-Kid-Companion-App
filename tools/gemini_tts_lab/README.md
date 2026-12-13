# Gemini Egyptian TTS Test Lab (WANEES / ARIA)

A separate testing environment for Google's Gemini text-to-speech models.
**Nothing here is used by the main ARIA app** — its TTS is untouched.

## Files

| File | What it is |
|---|---|
| `app.py` | The PySide6 desktop app: Generate, Listen & score, Voice library, Connection |
| `gemini_tts.py` | Core: key handling, connection check, model availability, speech (streaming or not), voice library, voice design, cost, error classes |
| `dataset.py` | The standard sentences (the 10 core ones + long/short/question/mixed/numbers/pauses) and styles A–E |
| `batch_test.py` | Generates the standard recordings; resumable; every attempt goes to `results.jsonl` |
| `make_report.py` | Builds `MEASUREMENTS.md` + `comparison.csv` from `results.jsonl` and your scores |
| `integration_example.py` | Integration preparation: streaming playback, fallback chain (not wired into ARIA) |
| `REPORT.md` | Model research, results, cost, recommendation |
| `samples/<model>/<voice>/<sentence>__<style>.wav` | Every generated recording (24 kHz mono 16-bit WAV) |
| `voice_library_ar-EG.json` | The 92 Egyptian Arabic voices from Google's Extended Voice Library, with metadata |
| `human_scores.json` | Your listening scores (created when you score in the app) |

## Setup (once)

The lab has its own Python environment so it cannot disturb ARIA's packages:

```powershell
py -3.11 -m venv --system-site-packages C:\Users\Seif\gemini_tts_lab_env
C:\Users\Seif\gemini_tts_lab_env\Scripts\python.exe -m pip install "google-genai==3.9.0"
```

`google-genai` 2.25+ is required by Google for the Gemini 3.8 TTS features (Interactions API,
`speech_metadata`, voice library, voice design). 3.9.0 is what was tested.

## API key

The key is read, in this order, from:

1. the environment variable `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) — recommended,
2. `tools/gemini_tts_lab/.env` containing a line `GEMINI_API_KEY=...`,
3. the ARIA project's git-ignored `.env`.

Set it for your user account (PowerShell), then open a new terminal:

```powershell
setx GEMINI_API_KEY "paste-your-key-here"
```

The key is never printed, logged or saved by the lab; error messages are masked.
Get or manage keys at https://aistudio.google.com/apikey.

### Free tier vs paid tier — important

On the **free tier** Google allows only **10 requests per day** for `gemini-3.8-flash-tts`
(measured: `429 ... limit: 10 requests per day on Free Tier`). Flash-Lite has its own small
limit. That is enough to try a few voices, **not** enough for the full test plan (~290
recordings) or for a robot. Enable billing on the key's Google Cloud project
(https://ai.dev/rate-limit) to lift it; the whole test plan then costs about **$0.15–0.20**.

## Run

```powershell
cd "C:\Users\Seif\Desktop\Grad project Computer app\tools\gemini_tts_lab"
C:\Users\Seif\gemini_tts_lab_env\Scripts\python.exe app.py              # the app
C:\Users\Seif\gemini_tts_lab_env\Scripts\python.exe batch_test.py --phase all
C:\Users\Seif\gemini_tts_lab_env\Scripts\python.exe make_report.py
```

`batch_test.py` skips recordings that already exist, so after a quota stop just run it again
(e.g. the next day, or after enabling billing). A daily limit marks that model **BLOCKED**
for the run and the other models continue.

## Errors you may see

| Shown as | Meaning | What to do |
|---|---|---|
| `[auth]` | key missing / invalid / no permission | check `GEMINI_API_KEY` |
| `[quota]` | rate limit or daily limit (free tier: 10/day for 3.8 Flash) | wait, or enable billing |
| `[not_found]` | model or voice not available to this key | pick another model |
| `[bad_request]` | request rejected (e.g. a library voice on a model without the voice library) | use a 3.8 model for library voices |
| `[network]` / `[server]` | connection or Google-side problem | retry |
