# Speech service prices and Egyptian-Arabic details: closing the gaps (seen 2026-12-12)

All figures below were loaded on 2026-12-12 from official vendor pages or APIs. Prices are USD list prices, and nothing here is estimated unless it is marked as an inference. Where a figure could not be loaded, it is marked UNVERIFIED.

## 1. Azure AI Speech: pay-as-you-go prices, free tier, ar-EG voices and STT

### Takeaway
On the official Azure Retail Prices API, Azure lists real-time STT at $1.00/hour, batch STT at $0.18/hour, fast transcription at $0.36/hour, neural TTS at $15 per 1M characters and Neural HD TTS at $22 per 1M characters. The F0 free tier gives 5 real-time hours and 0.5M neural characters per month. ar-EG has real-time and batch STT, two standard voices (Salma and Shakir) with no speaking styles, and one Dragon HD multilingual voice, `ar-EG-Hoda:DragonLatestNeural`.

### Cited Findings
Prices come from the Azure Retail Prices API. The query used was `serviceName`/`productName` contains "Speech", `armRegionName eq 'eastus'`, consumption meters. The API reports productName "Azure Speech" under serviceName "Foundry Tools". The marketing page showed "$-" placeholders for paid prices, so the API was the only source for them. Source: [prices.azure.com retail API](https://prices.azure.com/api/retail/prices?$filter=contains(productName,'Speech')%20and%20armRegionName%20eq%20'eastus')

| Meter | Price | Effective since |
|---|---|---|
| S1 Speech To Text (real-time) | $1.00 / hour | 2018-11-01 |
| S1 Speech to Text Batch | $0.18 / hour | 2024-05-01 |
| Fast Transcription | $0.36 / hour | 2024-11-01 |
| Fast Transcription Promo | $0.10 / hour | 2026-09-01 |
| S1 Custom Speech To Text (real-time) | $1.20 / hour | |
| S1 Custom Speech to Text Batch | $0.225 / hour | |
| Custom Fast Transcription | $0.45 / hour | |
| S1 Speech to Text Enhanced Feature Audio (add-on) | $0.30 / hour | |
| S1 Neural Text To Speech Characters | $15 per 1M characters | 2024-02-01 |
| Neural HD Text to Speech Characters | $22 per 1M characters | 2026-03-01 |
| S1 Neural Long Audio Characters | $100 per 1M characters | |
| Custom Neural (CNV) Realtime | $24 per 1M characters | |
| CNV Neural HD Synthesis | $48 per 1M characters | |
| Personal Voice | $24 per 1M characters | |
| Embedded Neural TTS | $15 per 1M characters | 2026-11-01 |
| Embedded STT | $1.00 / hour | 2026-11-01 |
| S1 Speech Translation | $2.50 / hour | |

- The legacy meter "S1 Text To Speech Characters" (non-neural) is $4 per 1M characters. [Retail API](https://prices.azure.com/api/retail/prices?$filter=contains(productName,'Speech')%20and%20armRegionName%20eq%20'eastus')
- Commitment tiers are also listed. Examples: STT Azure 2K hours costs $1,600/month with $0.80/hour overage, and Neural TTS Azure 80M characters costs $960/month with $12 per 1M overage. [Retail API](https://prices.azure.com/api/retail/prices?$filter=contains(productName,'Speech')%20and%20armRegionName%20eq%20'eastus')
- Free F0 tier, per month: "Real-time Transcription: 5 audio hours free per month" (shared between standard and custom STT). Batch is not supported on F0. Neural TTS gets 0.5 million characters free per month. No free HD allowance is listed. [Azure Speech pricing page](https://azure.microsoft.com/en-us/pricing/details/speech/)
- Azure voices for ar-EG, from the language-support page (ms.date 2026-11-18):
  - `ar-EG-SalmaNeural` (Female), type Standard, Style/Roles: **None**
  - `ar-EG-ShakirNeural` (Male), type Standard, Style/Roles: **None**
  - `ar-EG-Hoda:DragonLatestNeural` (Female), type **Multilingual**, with footnotes 1 and 2, Style/Roles: None

  [Microsoft Learn: Speech language support (TTS)](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support?tabs=tts)
- ar-EG STT has check marks for real-time transcription, monolingual post-stream refinement, multilingual post-stream refinement, and batch transcription. Custom Speech for ar-EG accepts labeled audio, plain text and structured text. [Microsoft Learn: language support (STT)](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support?tabs=stt)
- For ar-EG custom voice, the page lists HD voice, Neural voice, Cross-lingual voice (source and target), Multi-style voice, and Multilingual voice (primary and secondary). ar-EG is also supported for personal voice, viseme, and pronunciation assessment. [Microsoft Learn: language support](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support?tabs=tts)

### Inferences
- A child companion that talks 1 hour a day for 30 days would use about 30 hours of real-time STT. After the 5 free hours, that is roughly $25 a month. Using batch or fast transcription per utterance would cost $0.18 to $0.36 per hour, but those are not streaming modes.
- The prebuilt ar-EG voices do not support SSML speaking styles. Any expressiveness for ar-EG would have to come from the Dragon HD voice Hoda or from prosody (rate/pitch) control.
- Retail API list prices are usually the same across regions, but only eastus was queried.

### Gaps
- The meaning of footnotes 1 and 2 on the Hoda voice was not extracted, so its exact HD status and regional availability are UNVERIFIED. It is billed under Neural HD at $22 per 1M characters by meter name, but this mapping is an inference.
- Fast transcription support for ar-EG was not checked in its specific table.

## 2. Google Cloud Text-to-Speech: prices and Egyptian voices

### Takeaway
Google's Cloud TTS per-character prices are $4 per 1M for Standard (and WaveNet as shown), $16 per 1M for Neural2 and Polyglot, $30 per 1M for Chirp 3 HD, $60 per 1M for Instant custom voice and $160 per 1M for Studio. Gemini-TTS is billed per token. Gemini-TTS lists **Arabic (Egypt) ar-EG as GA**. The classic Cloud TTS voices (Chirp 3 HD and others) only offer generic Arabic ar-XA (MSA), with no ar-EG voice.

### Cited Findings
Prices are from the [Cloud TTS pricing page](https://cloud.google.com/text-to-speech/pricing):

| Model | Free per month | Price |
|---|---|---|
| Standard | 0 to 4M characters | $4 per 1M characters |
| WaveNet | 0 to 4M characters | $4 per 1M characters (as printed; same SKU 9D01-5995-B545 as Standard) |
| Neural2 | 0 to 1M characters | $16 per 1M characters |
| Polyglot (Preview) | 0 to 1M characters | $16 per 1M characters |
| Chirp 3: HD | 0 to 1M characters | $30 per 1M characters |
| Instant custom voice | none | $60 per 1M characters |
| Studio | 0 to 1M characters | $160 per 1M characters |

Gemini-TTS in Cloud TTS has no free tier. Prices are per token, and 25 audio tokens equal 1 second of audio. [Cloud TTS pricing](https://cloud.google.com/text-to-speech/pricing)

| Model | Input (per 1M text tokens) | Output (per 1M audio tokens) |
|---|---|---|
| Gemini 3.8 Flash TTS (Preview), through 2026-12-31 | $0.50 | $9.00 |
| Gemini 3.8 Flash TTS (Preview), from 2027-01-01 | $1.00 | $18.00 |
| Gemini 3.8 Flash-Lite TTS (Preview), through 2026-12-31 | $0.50 | $6.00 |
| Gemini 3.8 Flash-Lite TTS (Preview), from 2027-01-01 | $1.00 | $12.00 |
| Gemini 2.5 Flash TTS / 2.5 Flash-Lite Preview TTS | $0.50 | $10.00 |
| Gemini 3.1 Flash TTS (Preview) | $1.00 | $20.00 |
| Gemini 2.5 Pro TTS | $1.00 | $20.00 |

- Gemini-TTS supported languages include "Arabic (Egypt) ar-EG GA" (page last updated 2026-12-10). [Gemini-TTS docs](https://docs.cloud.google.com/text-to-speech/docs/gemini-tts)
- Chirp 3 HD lists only "Arabic (Generic) ar-XA" (page last updated 2026-12-11). [Chirp 3 HD docs](https://docs.cloud.google.com/text-to-speech/docs/chirp3-hd)
- The voice list says "ar-XA is Modern Standard Arabic (usually denoted as ar-001)". Its example voice is `ar-XA-Chirp3-HD-Achernar`. No ar-EG voice appeared in the static page text. [Voices and types](https://docs.cloud.google.com/text-to-speech/docs/list-voices-and-types)

### Inferences
- Gemini 3.8 Flash TTS output costs about $9.00 × 25 × 60 / 1e6 ≈ $0.0135 per minute of audio until the end of 2026, and about $0.027 per minute from 2027-01-01. Flash-Lite costs about $0.009 per minute now and about $0.018 per minute from 2027. These are calculated, not printed on the page.
- Gemini-TTS is the only Google TTS path with an official Egyptian Arabic (ar-EG) locale.

### Gaps
- WaveNet at $4 per 1M is unusual, because it has historically been $16. The page prints $4 with the same SKU as Standard. Treat it as "as printed, possibly a page error" and re-check before quoting.
- The interactive voice table may hold voices that the static HTML did not show. The absence of a classic ar-EG voice is based on static page text.

## 3. Google Cloud Speech-to-Text v2 (Chirp 3): price, free tier, ar-EG regions

### Takeaway
Chirp 3 is billed at the V2 "Standard" rate. That is $0.016 per minute for the first 500k minutes per month, then $0.010, $0.008 and $0.004 per minute at higher volumes, or $0.003 per minute with dynamic batch. ar-EG is supported on `chirp_3` in the `us` and `eu` multi-regions. The pricing page shows a free tier of 60 minutes per month only for V1.

### Cited Findings
- V2 Standard recognition (SKU 3099-B70F-0949) costs $0.016 per minute for 0 to 500k minutes per month, $0.01 for 500k to 1M, $0.008 for 1M to 2M, and $0.004 above 2M. Savings plans are listed at $0.0144 (1-year) and $0.0128 (3-year). [STT pricing](https://cloud.google.com/speech-to-text/pricing)
- Dynamic batch (SKU 7700-6778-EF8E) costs $0.003 per minute. The page says Standard models include "chirp (Speech-to-Text V2 only)". [STT pricing](https://cloud.google.com/speech-to-text/pricing)
- V1 includes 0 to 60 minutes free per month, then $0.016 per minute with data logging or $0.024 without. The V2 table shows no free tier. [STT pricing](https://cloud.google.com/speech-to-text/pricing)
- Billing is per second, rounded up to 1 second. [STT pricing](https://cloud.google.com/speech-to-text/pricing)
- ar-EG model availability by location (page last updated 2026-12-11) [Supported languages](https://docs.cloud.google.com/speech-to-text/docs/speech-to-text-supported-languages):
  - `chirp_3`: **us** and **eu**, with automatic punctuation, model adaptation and profanity filter
  - `chirp_2`: asia-southeast1, europe-west4 and us-central1
  - `chirp`: asia-southeast1, europe-west4 and us-central1
  - `long` and `short`: eu, us and global
- Chirp 3 supports StreamingRecognize, Recognize (under 1 minute) and BatchRecognize. It needs a regional endpoint (for example `us-speech.googleapis.com`) and is not available on `global`. Diarization does not work in streaming. [Chirp 3 docs](https://docs.cloud.google.com/speech-to-text/docs/models/chirp-3)

### Inferences
- Streaming ar-EG with Chirp 3 costs about $0.96 per hour, almost the same as Azure real-time at $1.00 per hour.
- The pricing page does not name "chirp_3" separately. That it is billed at the Standard rate is inferred from the note "Standard models include ... chirp".

### Gaps
- The pricing page does not explicitly confirm a V2 free tier or a separate SKU line for chirp_3. Treat both as UNVERIFIED. Google's general new-customer credit was not checked.

## 4. Deepgram Nova-3: Arabic and ar-EG, prices, free credit

### Takeaway
Nova-3 lists `ar-EG` among its Arabic codes. Pay-as-you-go streaming costs $0.0048 per minute (monolingual, promo) or $0.0058 per minute (multilingual). Pre-recorded costs $0.0043 or $0.0052 per minute. New accounts get a $200 credit that does not expire and needs no card.

### Cited Findings
- Pay-as-you-go streaming: Nova-3 Monolingual $0.0048 per minute and Multilingual $0.0058 per minute. These are labelled promo prices. Previous rates were $0.0077 and $0.0092. Growth plan rates are $0.0042 and $0.0050. [Deepgram pricing](https://deepgram.com/pricing)
- Pre-recorded, pay-as-you-go: Monolingual $0.0043 per minute and Multilingual $0.0052 per minute. Growth rates are $0.0036 and $0.0043. [Deepgram pricing](https://deepgram.com/pricing)
- Aura-2 TTS costs $0.030 per 1k characters ($30 per 1M). [Deepgram pricing](https://deepgram.com/pricing)
- The free credit is $200. The page says "No minimums, no expiration, and no credit card required." [Deepgram pricing](https://deepgram.com/pricing)
- Nova-3 Arabic codes are `ar`, `ar-AE`, `ar-SA`, `ar-QA`, `ar-KW`, `ar-SY`, `ar-LB`, `ar-PS`, `ar-JO`, **`ar-EG`**, `ar-SD`, `ar-TD`, `ar-MA`, `ar-DZ`, `ar-TN`, `ar-IQ` and `ar-IR`. Arabic is listed in monolingual mode and also in the multilingual model (`ar`). Nova-3 is described for use "in batch or streaming". [Deepgram models and languages](https://developers.deepgram.com/docs/models-languages-overview)

### Inferences
- Monolingual ar-EG streaming costs about $0.29 per hour at the promo rate, or $0.46 per hour at the previous rate. The $200 credit covers about 690 hours at the promo rate.

### Gaps
- The page does not confirm that Arabic works in each mode (streaming and pre-recorded). The end date of the promo was not stated.

## 5. Speechmatics: Arabic price and free tier

### Takeaway
Speechmatics charges $0.45 per hour for Standard (batch or real-time) and $0.75 per hour for Enhanced batch or $0.80 per hour for Enhanced real-time. New sign-ups get $100 in free credit. The pricing page shows no language-specific price, and Arabic is not named on it.

### Cited Findings
- Batch: Standard $0.45 per hour and Enhanced $0.75 per hour. Real-time: Standard $0.45 per hour and Enhanced $0.80 per hour. [Speechmatics pricing](https://www.speechmatics.com/pricing)
- An opt-in model-training programme "takes 33% off Speech to Text rates". There are also volume discounts of up to 25% (annual), 15% (monthly) and 20% (credit packs). [Speechmatics pricing](https://www.speechmatics.com/pricing)
- The free offer is "$100 in free credits, no card required". The credits last 12 months, and free accounts get 2 concurrent real-time sessions. [Speechmatics pricing](https://www.speechmatics.com/pricing)
- Speechmatics TTS costs $0.011 per 1k characters, with the first 1M characters free. [Speechmatics pricing](https://www.speechmatics.com/pricing)

### Inferences
- Rates are per model and mode, not per language, so Arabic is presumably billed at the same rates. This is an inference.

### Gaps
- Arabic and Egyptian dialect support was not verified on the Speechmatics language page (UNVERIFIED). The current free-tier hours per month, if any exist beyond the credit, are not stated.

## 6. Lahajati.ai and other Egyptian TTS APIs

### Takeaway
Lahajati publishes cheap consumer plans ($0–$29, one-time payments) but **no API pricing**. I found no published price for Natiq.

### Cited Findings
Plans from the [Lahajati pricing page](https://lahajati.ai/en/pricing):

| Plan | Price | Points (base / ×5 promo) | Voice minutes |
|---|---|---|---|
| Free | $0 | 50k points, reset monthly | 50 |
| Beginning | $6 | 500k / 2.5M | 500 / 2,500 |
| Creator | $11 | 1.5M / 7.5M | 1,500 / 7,500 |
| Distinguished | $15 | 2.5M / 12.5M | 2,500 / 12,500 |
| Business | $29 | Unlimited | Unlimited |

- Paid plans are "One-time subscription, no auto-renewal". The ×5 promo was listed as valid until 11/01/2026 (its timers showed zero). Paid plans say "Access to All Dialects". The free plan excludes all dialects and some features. [Lahajati pricing](https://lahajati.ai/en/pricing)
- The page does not state API access, overage price, total voice count, or Egyptian voices by name. [Lahajati pricing](https://lahajati.ai/en/pricing)
- A web search for Natiq's Egyptian TTS API pricing returned no official Natiq page. It surfaced other Arabic TTS vendors without prices: Play.ht has an Egyptian Arabic page with no prices, Soniox has Arabic TTS with no prices shown, and Gradium's Arabic voices are in beta. [Play.ht Egyptian Arabic](https://play.ht/text-to-speech/egyptian-arabic/), [Soniox Arabic TTS](https://soniox.com/text-to-speech/arabic), [Gradium Arabic](https://gradium.ai/voices/languages/arabic)

### Gaps
- Lahajati API pricing, rate limits and the list of Egyptian voices are UNVERIFIED (not published on the pricing page).
- Natiq pricing and existence are UNVERIFIED.

## 7. OpenAI speech models: prices and Arabic

### Takeaway
gpt-4o-mini-transcribe is estimated at $0.003 per minute and gpt-4o-transcribe at $0.006 per minute. gpt-4o-mini-tts costs $0.60 per 1M text tokens in and $12 per 1M audio tokens out. Newer models are listed: gpt-transcribe ($0.0045 per minute), gpt-live-transcribe ($0.017 per minute) and gpt-realtime-whisper ($0.017 per minute).

### Cited Findings
Prices are from the [OpenAI API pricing page](https://developers.openai.com/api/docs/pricing):

| Model | Price |
|---|---|
| gpt-4o-mini-tts | $0.60 per 1M text input tokens, $12.00 per 1M audio output tokens (no per-minute estimate on the page) |
| tts-1 | $15 per 1M characters |
| tts-1-hd | $30 per 1M characters |
| gpt-4o-transcribe | $2.50 in / $10 out per 1M tokens, about $0.006 per minute |
| gpt-4o-transcribe-diarize | about $0.006 per minute |
| gpt-4o-mini-transcribe | $1.25 in / $5 out per 1M tokens, about $0.003 per minute |
| Whisper | $0.006 per minute |
| gpt-transcribe | $0.0045 per minute |
| gpt-live-transcribe | $0.017 per minute |
| gpt-realtime-whisper | $0.017 per minute |
| gpt-realtime-translate | $0.034 per minute |

### Inferences
- OpenAI previously published an estimate of about $0.015 per minute for gpt-4o-mini-tts. That figure was not shown on the page today, so do not cite it.

### Gaps
- Release dates and Arabic support for gpt-transcribe, gpt-live-transcribe and gpt-realtime-whisper were not verified (UNVERIFIED). The language lists in the model docs were not loaded.

## 8. Groq Whisper: prices and free-tier limits

### Takeaway
Groq charges $0.111 per hour for whisper-large-v3 and $0.04 per hour for whisper-large-v3-turbo, with a 10-second minimum per request. The public rate-limits page shows only Developer-plan limits. Groq also hosts an Arabic (Saudi) Orpheus TTS model.

### Cited Findings
- whisper-large-v3 costs $0.111 per hour and whisper-large-v3-turbo costs $0.04 per hour. The minimum charge is 10 seconds per request. The file limit is 25 MB on the free tier and 100 MB on the dev tier. Both models are listed as "Multilingual". [Groq speech-to-text docs](https://console.groq.com/docs/speech-to-text)
- groq.com/pricing showed no model prices in the fetched text. [Groq pricing](https://groq.com/pricing)
- Developer-plan base limits for whisper-large-v3 and whisper-large-v3-turbo are 20 RPM, 2K RPD, 7.2K audio seconds per hour and 28.8K audio seconds per day. The page says to check the console limits page for Free-plan values. [Groq rate limits](https://console.groq.com/docs/rate-limits)
- The TTS model `canopylabs/orpheus-arabic-saudi` has limits of 10 RPM, 100 RPD, 1.2K TPM and 3.6K TPD (Developer plan). [Groq rate limits](https://console.groq.com/docs/rate-limits)

### Inferences
- With the 10-second minimum, short child utterances (2–4 seconds) are billed as 10 seconds. The real cost per spoken hour could therefore be 2.5–5 times the list price. For turbo that would be about $0.10–0.20 per effective hour, which is still very cheap.

### Gaps
- Free-plan Whisper limits (RPM, RPD, ASH, ASD) are UNVERIFIED because they are only visible in the logged-in console. The price of the Orpheus Arabic TTS model is UNVERIFIED. Orpheus Arabic is a Saudi voice, not Egyptian.
