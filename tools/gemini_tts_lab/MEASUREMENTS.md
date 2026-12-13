# Gemini TTS — measurements

All numbers below come from 18 real API calls recorded in `results.jsonl` (18 succeeded). Nothing is estimated except cost (from Google's published prices and the token counts the API returned).

## Per model

| Model | Calls | Failed | First audio, streamed (median / p90) | Total, not streamed (median) | Audio (mean) | Real-time factor | Cost per response | Cost per minute of speech |
|---|---|---|---|---|---|---|---|---|
| `gemini-3.8-flash-tts` | 10 | 0 (0%) | — / — | 3.61 s | 2.17 s | 1.70 | $0.00050 | $0.013 |
| `gemini-3.8-flash-lite-tts` | 8 | 0 (0%) | — / — | 3.33 s | 2.27 s | 1.54 | $0.00036 | $0.009 |
| `gemini-3.1-flash-tts-preview` | 0 | — | not tested | | | | | |
| `gemini-2.5-flash-preview-tts` | 0 | — | not tested | | | | | |
| `gemini-2.5-pro-preview-tts` | 0 | — | not tested | | | | | |

Real-time factor = generation time / audio length (below 1 means faster than speech). Cost per minute of speech uses the 2026 Standard price (audio = 25 tokens/s); Google lists the 3.8 prices as doubling from 2027-01-01. The free tier is $0.

## Per voice (automated) and your listening scores (separate)

Automated: pitch, gender check, latency, cost. Human columns stay empty until you score the voice in the app's *Listen & score* tab.

| Voice | Kind | Gender check | Recordings | Total time (median) | Latency score | Cost score | YOU: Egyptian pronunciation | YOU: Naturalness | YOU: Female voice suitability | YOU: Warmth | YOU: Emotional expression | YOU: Clarity | YOU: Consistency |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ar-eg-assistant-1 | library | female (Google metadata) | 1 | 3.40 s | 5 | 10 |  |  |  |  |  |  |  |
| ar-eg-assistant-12 | library | female (Google metadata) | 1 | 4.69 s | 3 | 10 |  |  |  |  |  |  |  |
| ar-eg-assistant-7 | library | female (Google metadata) | 1 | 3.32 s | 5 | 10 |  |  |  |  |  |  |  |
| ar-eg-commercial-10 | library | female (Google metadata) | 1 | 3.35 s | 5 | 10 |  |  |  |  |  |  |  |
| ar-eg-commercial-9 | library | female (Google metadata) | 1 | 3.31 s | 5 | 10 |  |  |  |  |  |  |  |
| ar-eg-csagent-3 | library | female (Google metadata) | 1 | 3.33 s | 5 | 10 |  |  |  |  |  |  |  |
| ar-eg-training-5 | library | female (Google metadata) | 1 | 3.13 s | 6 | 10 |  |  |  |  |  |  |  |
| ar-eg-training-9 | library | female (Google metadata) | 1 | 3.20 s | 6 | 10 |  |  |  |  |  |  |  |
| Aoede | prebuilt | likely female (pitch 194 Hz) | 1 | 3.52 s | 5 | 7 |  |  |  |  |  |  |  |
| Autonoe | prebuilt | likely female (pitch 216 Hz) | 1 | 3.85 s | 4 | 7 |  |  |  |  |  |  |  |
| Callirrhoe | prebuilt | unclear (pitch 180 Hz) — listen | 1 | 3.52 s | 5 | 7 |  |  |  |  |  |  |  |
| Charon | prebuilt | unclear (pitch 162 Hz) — listen | 1 | 2.96 s | 6 | 7 |  |  |  |  |  |  |  |
| Fenrir | prebuilt | likely female (pitch 190 Hz) | 1 | 3.57 s | 5 | 7 |  |  |  |  |  |  |  |
| Kore | prebuilt | likely female (pitch 200 Hz) | 1 | 3.56 s | 5 | 7 |  |  |  |  |  |  |  |
| Leda | prebuilt | likely female (pitch 242 Hz) | 1 | 3.76 s | 4 | 7 |  |  |  |  |  |  |  |
| Orus | prebuilt | unclear (pitch 166 Hz) — listen | 1 | 43.03 s | 1 | 7 |  |  |  |  |  |  |  |
| Puck | prebuilt | likely male (pitch 139 Hz) | 1 | 3.65 s | 5 | 7 |  |  |  |  |  |  |  |
| Zephyr | prebuilt | likely female (pitch 196 Hz) | 1 | 5.09 s | 2 | 7 |  |  |  |  |  |  |  |

Latency score: 10 = audio ready within 1 s, minus 2 per extra second. Cost score: 10 = cheapest model's audio price. Both are automated; they say nothing about how good the voice sounds.

## Operating cost (2026 Standard prices; 2027 prices in brackets)

Assumes an average reply of 4 s of speech and ~40 input tokens.

| Model | Per reply | Per 20-reply conversation | 100 replies a day for 30 days |
|---|---|---|---|
| `gemini-3.8-flash-tts` | $0.00092 ($0.00184) | $0.0184 ($0.0368) | $2.76 ($5.52) |
| `gemini-3.8-flash-lite-tts` | $0.00062 ($0.00124) | $0.0124 ($0.0248) | $1.86 ($3.72) |
| `gemini-3.1-flash-tts-preview` | $0.00204 ($0.00204) | $0.0408 ($0.0408) | $6.12 ($6.12) |
| `gemini-2.5-flash-preview-tts` | $0.00102 ($0.00102) | $0.0204 ($0.0204) | $3.06 ($3.06) |
| `gemini-2.5-pro-preview-tts` | $0.00204 ($0.00204) | $0.0408 ($0.0408) | $6.12 ($6.12) |
