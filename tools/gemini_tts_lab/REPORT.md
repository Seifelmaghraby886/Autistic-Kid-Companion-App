# Gemini Egyptian Arabic TTS — evaluation report (WANEES / ARIA)

Status: **partly BLOCKED by the API key's free-tier quota** (see §4). Everything below marked
*measured* comes from real API calls in `results.jsonl`; nothing is invented. The choice of
voice is yours — this report does not pick a winner by score.

## 1. Models — verified (official docs, December 2026)

Source: https://ai.google.dev/gemini-api/docs/speech-generation (redirects to
aistudio.google.com/docs/…), the model pages, pricing and rate-limit pages. Availability was
also **verified live with your key** (`models.list` / `models.get`): all five are available.

| Model ID | Status | API | Egyptian Arabic | Voice library / design | Streaming | Price (Standard, per 1M tokens) | Free tier |
|---|---|---|---|---|---|---|---|
| `gemini-3.8-flash-tts` | stable, new (Sep 2026) | Interactions API (`v1beta`) | **Yes** — "Egyptian Arabic" listed; page claims regional accents & dialects | Yes / Yes | Yes | in $0.50, audio out $9.00 (→ $1 / $18 from 2027-01-01) | Yes (**10 requests/day**, measured) |
| `gemini-3.8-flash-lite-tts` | stable, new (Sep 2026) | Interactions API | **Yes** — "Egyptian Arabic" listed (no dialect claim) | Yes / Yes | Yes | in $0.50, out $6.00 (→ $1 / $12) | Yes (small daily limit) |
| `gemini-3.1-flash-tts-preview` | legacy preview — docs say migrate to 3.8 | Interactions API | not stated | No / No | Yes | in $1.00, out $20.00 | Yes |
| `gemini-2.5-flash-preview-tts` | preview | Interactions API | not stated | No / No | Yes | in $0.50, out $10.00 | Yes |
| `gemini-2.5-pro-preview-tts` | preview | Interactions API | not stated | No / No | Yes | in $1.00, out $20.00 | **No** (billing required) |

Common facts (docs): audio is billed at **25 tokens per second**; text in / audio out only;
input limit 8,192 tokens, output 16,384 (~11 min); output 24 kHz mono 16-bit (WAV when not
streaming, raw L16 chunks when streaming); 30 prebuilt voices (docs give a one-word character,
**no gender**); no newer TTS model than the 3.8 pair was found.

**Style control (3.8):** the `text` field is spoken *verbatim*; delivery goes in a
`speech_metadata` annotation (`style`). The lab always does this, so style words are never
spoken. Short events can be inline: `<short pause>`, `<laugh>`, `<sigh>`, `<breath>`.

## 2. Voices

* **Extended Voice Library** (`client.voices.list`, verified live): **92 Egyptian Arabic voices**
  (`ar-EG`, accent "Egyptian Arabic") — **44 female**, 46 male, 2 neutral — each with Google
  metadata: gender, age, persona, context, pitch, description (`voice_library_ar-EG.json`).
  Shortlist chosen from that metadata (female, young adult, warm/friendly, conversational;
  no news, advisor or presenter personas):

  | Voice id | Google's description |
  |---|---|
  | `ar-eg-assistant-12` | 34, Companion & Peer / Digital Assistant (Conversational/Edu), "comforting someone who is stressed" |
  | `ar-eg-assistant-1` | 24, Storyteller (Aunt), "warm and engaging" |
  | `ar-eg-assistant-7` | 24, Storyteller (Aunt), "warm and engaging" |
  | `ar-eg-commercial-10` | 28, Influencer, "engaging and empathic" |
  | `ar-eg-commercial-9` | 28, Influencer, "bright, breezy, and youthful" |
  | `ar-eg-training-5` | 28, Cooking Show Host, "warm and engaging" |
  | `ar-eg-csagent-3` | 24, Sales Associate, "warm and engaging" |
  | `ar-eg-training-9` | 39, Instructional Host, "highly approachable" |

* **Prebuilt voices:** gender is not documented, so it is checked from the audio (median
  pitch; >185 Hz likely female, <150 Hz likely male, between = listen). Measured on the
  Egyptian test sentence: Leda 242 Hz, Autonoe 216, Kore 200, Zephyr 196, Aoede 194, Fenrir
  190 (likely female) · Callirrhoe 180, Orus 166, Charon 162 (unclear) · Puck 139 (likely male).
  Pitch only suggests gender — your ears decide. 20 prebuilt voices are still **BLOCKED**.
* **Voice design** is available (3.8 models) in the app's *Voice library* tab, pre-filled
  with the target brief. Not run yet: the library already has Egyptian female voices, and it
  stores a voice in your Google project (it asks first).

## 3. Measured performance (`MEASUREMENTS.md` has the full tables)

18 recordings, 0 failures (one per-minute rate limit was waited out automatically).

| | 3.8 Flash | 3.8 Flash-Lite |
|---|---|---|
| Whole-file generation (median) | 3.61 s | 3.33 s |
| Audio produced per sentence (mean) | 2.17 s | 2.27 s |
| Real-time factor | 1.70 | 1.54 |
| First audio when **streamed** | 1.81 s (single test) | not measured yet |
| Slowest call | 43.0 s (Orus — one outlier) | 4.69 s |
| Cost per short sentence (measured tokens) | $0.0005 | $0.00036 |

All recordings are valid 24 kHz mono 16-bit WAV and load in Qt's player (checked
automatically). For comparison, ARIA's current live voice (ElevenLabs Turbo v2.5) made a
similar sentence in ~0.7 s — so Gemini should be used **streaming** for live replies.

## 4. BLOCKED

Your key is on the **free tier: 10 requests per day for `gemini-3.8-flash-tts`** (Google:
"Please retry in 18h…"). Done today: screening of 10 prebuilt voices (3.8 Flash) and the 8
Egyptian library voices (3.8 Flash-Lite). **Blocked:** the other 20 prebuilt voices; the
10 core sentences per voice; styles A–E; the extra categories; the other three models;
repeated runs (latency consistency, streaming statistics). They run automatically with
`python batch_test.py --phase all` once quota allows — enable billing (about $0.15–0.20 for
the whole plan) or run it over several days.

## 5. Listening (your part)

Open the app → **Listen & score**. Every recording is grouped by voice with its pitch; give
each voice your 1–10 scores for Egyptian pronunciation, naturalness, female suitability,
warmth, emotional expression, clarity and consistency (+ notes). They are saved to
`human_scores.json` and appear as separate **YOU:** columns in `MEASUREMENTS.md` /
`comparison.csv` after `python make_report.py`. Automated scores only cover latency and cost.

## 6. Provisional recommendation (to confirm by listening)

* **Model:** `gemini-3.8-flash-tts` for quality — it is the only one whose docs claim regional
  accents/dialects; `gemini-3.8-flash-lite-tts` if the cost or latency difference matters more
  (both list Egyptian Arabic and both support the Egyptian library voices). Avoid 3.1 (legacy)
  and the 2.5 previews (no Egyptian claim, no voice library, Pro has no free tier).
* **Voice:** start listening with `ar-eg-assistant-12` (the only *Companion & Peer* persona),
  then `ar-eg-assistant-1` / `ar-eg-assistant-7` (24-year-old, warm). Your ears decide.
* **Configuration:** text = the reply exactly as ARIA wrote it; `speech_metadata.style` =
  "warm, friendly and patient young Cairene woman talking to a small child, natural everyday
  Egyptian Arabic", adjusted per face expression (calm, excited, comfort…); streaming on;
  24 kHz output. Keep permanent voice traits in the voice, not in `style` (Google's advice).
* **Operating cost** (4 s replies, Standard price): ~$0.0009 per reply on 3.8 Flash, ~$0.0006
  on Flash-Lite → about **$2.8 / $1.9 per month** at 100 replies a day (twice that from 2027).
  The free tier's 10 requests/day is not usable for the robot.

## 7. Integration preparation (not applied to ARIA)

See `integration_example.py`:

* **Architecture:** Arabic replies → Gemini 3.8 TTS (streaming) → play chunks with pyaudio
  as they arrive; fixed phrases pre-recorded once into ARIA's existing phrase cache (instant,
  offline). English and German keep their current voices.
* **Errors:** auth → turn Gemini off and tell the parent; daily/rate limit → rest Gemini for
  30 min (as ARIA already does for ElevenLabs); no audio within 8 s → fall back before the
  child notices; failure mid-stream → the sentence is not repeated.
* **Fallback chain:** Gemini → ElevenLabs Turbo → edge-tts (ar-EG) → offline Windows voice.
