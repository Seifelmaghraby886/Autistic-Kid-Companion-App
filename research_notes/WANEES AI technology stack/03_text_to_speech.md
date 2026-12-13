# Text-to-Speech for WANEES/ARIA: Egyptian Arabic (female), American English (female), German (female)

All web sources were checked on 2026-12-12 (the "date seen" for every price below). Items labelled **FIRST-PARTY** are this project's own measurements, supplied by the project team, and have not been independently checked. **UNVERIFIED** marks claims with no primary source.

## Q1. Which providers have genuine Egyptian-dialect female voices (exact IDs) vs MSA/Gulf voices?

### Takeaway
Four commercial options really do offer Egyptian Arabic: Gemini 3.8 TTS (Egyptian Arabic is a listed language, plus ar-EG voices in the Extended Voice Library), Azure (ar-EG-SalmaNeural, female), the Lahajati API (an "Egyptian" dialect option) and ElevenLabs (only through community or cloned voices). Google Cloud Chirp 3 HD (ar-XA only), Amazon Polly (MSA Zeina and Gulf Hala), Qwen3-TTS (no Arabic) and OpenAI (generic Arabic with English-tuned voices) have no Egyptian voice. Open-source options with Egyptian support are NAMAA-Egyptian-TTS (MIT) and the Habibi EGY model (Apache 2.0).

### Cited Findings
- Gemini TTS models: `gemini-3.8-flash-tts` (130+ languages) and `gemini-3.8-flash-lite-tts` (100+ languages). Both list "Egyptian Arabic" as a supported language, separately from "Standard Arabic". The page gives no ar-EG locale code, and the models detect the input language automatically. — [Gemini speech generation docs](https://aistudio.google.com/docs/speech-generation)
- Gemini has 30 prebuilt voices (e.g. Kore, Puck, Zephyr, Sulafat). The Extended Voice Library "provides hundreds of additional voices across languages, regional accents, character personas", listed via `GET /v1beta/voices` and filterable by language, region, accent, gender and persona. It needs google-genai 2.25.0 or later. — [Gemini speech generation docs](https://aistudio.google.com/docs/speech-generation)
- **FIRST-PARTY:** the Extended Voice Library returned 92 ar-EG voices, 44 of them female. Examples: `ar-eg-assistant-12` (age 34, "Companion & Peer") and `ar-eg-assistant-1` (age 24, warm and engaging). (Project measurement, no external URL.)
- Gemini also offers voice design (a custom voice from a text description, `type="prompted"`, giving a persistent `voice_...` ID), voice replication from reference audio plus consent audio, and voice remixing. Stored voices are capped at 200 per project and expire one year after last use. — [Gemini speech generation docs](https://aistudio.google.com/docs/speech-generation)
- Azure ar-EG voices: **ar-EG-SalmaNeural (female)**, ar-EG-ShakirNeural (male) and **ar-EG-Hoda:DragonLatestNeural** (multilingual, listed as female). None of the ar-EG voices has a style or role. Other Arabic locales (ar-SA, ar-AE, ar-JO and so on) have their own voices. — [Azure language support (TTS)](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support?tabs=tts)
- Google Cloud Chirp 3 HD supports more than 50 locales, including **ar-XA (Arabic, generic)**. **ar-EG is not listed.** Its female voices include Achernar, Aoede, Autonoe, Callirrhoe, Despina, Erinome, Gacrux, Kore, Laomedeia, Leda, Pulcherrima, Sulafat, Vindemiatrix and Zephyr. — [Chirp 3 HD docs](https://docs.cloud.google.com/text-to-speech/docs/chirp3-hd)
- Amazon Polly Arabic voices: **Zeina** (`arb`, female, MSA, Standard engine only) and **Hala** (female) / Zayd (male), both `ar-AE` Gulf, Neural engine. There is no Egyptian voice. — [Polly available voices](https://docs.aws.amazon.com/polly/latest/dg/available-voices.html)
- ElevenLabs supports Arabic (`ar`) in `eleven_v4`, `eleven_v3`, `eleven_multilingual_v2` and `eleven_flash_v2_5`. The only regional variants the docs name are Saudi and UAE, and only for Multilingual v2. The docs mention no Egyptian dialect. — [ElevenLabs models](https://elevenlabs.io/docs/overview/models)
- On the ElevenLabs Free plan, Voice Library voices cannot be used through the API. That means community Egyptian-accent voices need a paid plan. — [ElevenLabs API pricing](https://elevenlabs.io/pricing/api)
- OpenAI `gpt-4o-mini-tts` follows Whisper's language list, which includes Arabic. Its 13 voices (alloy, ash, ballad, coral, echo, fable, nova, onyx, sage, shimmer, verse, marin, cedar) are "optimized for English". The `instructions` parameter can steer accent and tone. — [OpenAI TTS guide](https://developers.openai.com/api/docs/guides/text-to-speech)
- Open-source Qwen3-TTS covers 10 languages with no Arabic, and the hosted Qwen3-TTS-Flash list also has no Arabic. The newer hosted **Qwen-Audio-3.0-TTS** lists Arabic among 16 languages, with no dialect named. — [Alibaba Cloud blog](https://www.alibabacloud.com/blog/qwen-audio-3-0-tts-more-multilingual-easier-to-direct_603379); [Qwen-TTS voice list](https://www.alibabacloud.com/help/en/model-studio/qwen-tts-voice-list); [community fine-tune note that the base codec lacked Arabic](https://huggingface.co/vadimbelsky/qwen3.5-TTS-Emirati)
- The Lahajati API has a dialects endpoint whose options include "Egyptian" and "Saudi Najdi". Request limits depend on the subscription package. — [Lahajati docs](https://lahajati.ai/en/docs)
- Piper has only one Arabic voice: `ar_JO-kareem` (low and medium quality), which sounds male from the name. It has no Egyptian or female Arabic voice. — [Piper VOICES.md](https://github.com/rhasspy/piper/blob/master/VOICES.md)

### Inferences
- For a female Egyptian companion voice with style control, Gemini 3.8 Flash TTS has the broadest choice: 44 ar-EG female library voices, voice design and natural-language style. Azure Salma is the reliable but flat (no styles) commercial fallback.
- ElevenLabs Egyptian quality depends on choosing or cloning a good Egyptian voice. The model does not officially target the Egyptian dialect.

### Gaps
- Exact Gemini ar-EG voice IDs beyond the two first-party examples could not be confirmed from public docs, because the library is reached through the API.
- No Huawei Cloud TTS Arabic information was found (not searched in depth). Natiq, "Shihab", FasihTTS and Trelis Egyptian models: **UNVERIFIED** (no sources retrieved).
- Lahajati voice genders and quality were not checked.

## Q2. Exact pricing and free tiers (official pages, seen 2026-12-12)

### Takeaway
Gemini 3.8 Flash(-Lite) TTS is by far the cheapest premium option per sentence. Its prices are listed to double on 1 Jan 2027, so they would still be cheap afterwards. ElevenLabs costs $40–80 per 1M characters. OpenAI gpt-4o-mini-tts costs $0.60 per 1M input tokens and $12 per 1M audio output tokens. Azure gives 0.5M free neural characters per month, but its page hid the dollar amounts.

### Cited Findings
- Gemini `gemini-3.8-flash-tts` (Standard tier): input $0.50 per 1M tokens, rising to $1.00 from 1 Jan 2027; audio output $9.00 per 1M tokens, rising to $18.00. Batch/Flex is half price. The free tier is "Free of charge". — [Gemini pricing](https://aistudio.google.com/docs/pricing)
- `gemini-3.8-flash-lite-tts`: input $0.50 per 1M tokens (rising to $1.00); output $6.00 per 1M tokens (rising to $12.00). A free tier is available. — [Gemini pricing](https://aistudio.google.com/docs/pricing)
- Older Gemini TTS models: `gemini-3.1-flash-tts-preview` $1 in / $20 out; `gemini-2.5-flash-preview-tts` $0.50 / $10; `gemini-2.5-pro-preview-tts` $1 / $20, with no free tier. Audio uses 25 tokens per second. The listed cost of a 10-second clip on 3.8 Flash Standard is $0.00225, rising to $0.0045. — [Gemini pricing](https://aistudio.google.com/docs/pricing)
- **FIRST-PARTY:** measured cost was about $0.0005 per short sentence on 3.8 Flash. The free tier allowed 10 requests per day for `gemini-3.8-flash-tts`. (This matches 25 tok/s × $9/1M ≈ $0.000225 per second of audio, so roughly 2.2 s of audio costs about $0.0005.)
- ElevenLabs plans (monthly): Free 10k characters (v4/v3/Multilingual v2) or 20k characters (Flash/Turbo-class); Starter $6 (75k/150k); Creator $22 (275k/550k); Pro $99; Scale $299; Business $990. Per 1K characters: Multilingual v2, v3 and v4 $0.08; Flash/Turbo, v4 Turbo and v3 Conversational $0.04. — [ElevenLabs API pricing](https://elevenlabs.io/pricing/api)
- OpenAI: `gpt-4o-mini-tts` $0.60 per 1M text input tokens and $12.00 per 1M audio output tokens; `tts-1` $15 per 1M characters; `tts-1-hd` $30 per 1M characters. — [OpenAI pricing](https://developers.openai.com/api/docs/pricing). `tts-1` and `tts-1-hd` are deprecated and shut down on 6 Jan 2027. — [OpenAI TTS guide](https://developers.openai.com/api/docs/guides/text-to-speech)
- Azure Speech: the free tier (F0) includes 0.5M neural characters per month. Dollar figures were masked ("$-") on the page fetched. Commitment tiers are 80M, 400M and 2,000M characters per month. Custom neural voice is billed for training compute hours plus endpoint hosting per hour. — [Azure Speech pricing](https://azure.microsoft.com/en-us/pricing/details/speech/)

### Inferences
- Example: a 70-character Egyptian sentence costs about $0.0028 on ElevenLabs Flash and about $0.0056 on v3, against about $0.0005 on Gemini 3.8 Flash. Gemini is roughly 5–10× cheaper per utterance at current prices.
- The Gemini free tier (10 requests per day, FIRST-PARTY) is only enough for demos. A paid key is needed for real use, but the cost is minor.

### Gaps
- The Google Cloud TTS pricing page (Chirp 3 HD and Standard per-1M-character rates and free tier) did not render. Rates: **UNVERIFIED**.
- Azure per-1M-character prices were masked on the official page.
- No published per-minute audio token rate was found for OpenAI gpt-4o-mini-tts, so per-minute cost is **UNVERIFIED**.
- Pricing for Lahajati and Qwen-Audio-3.0-TTS was not found.

## Q3. Latency / time-to-first-audio

### Takeaway
Vendor figures (model-only, no network) are about 75–165 ms for the ElevenLabs Flash/Turbo-class models. The project's own measurements from Egypt are much higher: 0.7–4.3 s for ElevenLabs and about 1.8 s to first audio for streamed Gemini. Streaming is needed for conversational use.

### Cited Findings
- ElevenLabs median model latency, excluding network: `eleven_v4_turbo` about 100 ms, `eleven_v3_conversational` about 165 ms, `eleven_flash_v2_5` about 100 ms, `eleven_flash_v2` about 135 ms. `eleven_turbo_v2_5` is deprecated in favour of Flash. — [ElevenLabs models](https://elevenlabs.io/docs/overview/models). The pricing page states Flash/Turbo about 75 ms and v3 Conversational about 280 ms, which conflicts with the models page. — [ElevenLabs API pricing](https://elevenlabs.io/pricing/api)
- Gemini 3.8 TTS supports streaming (`stream: true`) as raw 24 kHz 16-bit PCM. Non-streamed requests return WAV. — [Gemini speech generation docs](https://aistudio.google.com/docs/speech-generation)
- Google Chirp 3 HD supports `StreamingSynthesize` (PCM, ALAW, MULAW, OGG_OPUS), but not SSML. — [Chirp 3 HD docs](https://docs.cloud.google.com/text-to-speech/docs/chirp3-hd)
- OpenAI streams with chunked transfer. Its docs say WAV or PCM gives the fastest response. — [OpenAI TTS guide](https://developers.openai.com/api/docs/guides/text-to-speech)
- **FIRST-PARTY** ElevenLabs time-to-audio for a ~70-character Egyptian sentence: v3 4.3 s, multilingual v2 1.8 s, flash v2.5 1.2 s, turbo v2.5 0.7 s. edge-tts took 12.6 s (single run, probably a network problem).
- **FIRST-PARTY** Gemini 3.8 Flash TTS: whole-file median 3.6 s for about 2.2 s of audio; first audio about 1.8 s when streamed (single test); one 43 s outlier. Gemini 3.8 Flash-Lite: 3.3 s.

### Inferences
- The 43 s outlier and preview-class variance mean a timeout plus fallback is needed (for example Gemini, then ElevenLabs Flash or Azure, then cached phrases).
- Pre-recording fixed phrases such as greetings and praise removes latency where it matters most. The project already does this.

### Gaps
- No independent Egyptian-specific TTFA benchmark was found. Artificial Analysis publishes latency by model but was not fetched.

## Q4. Licences and terms (commercial use)

### Takeaway
MIT (Chatterbox, NAMAA) and Apache-2.0 (Habibi EGY) weights can be used commercially. XTTS-v2 (CPML) and Fish Audio S2 Pro (research licence) cannot be used commercially without a separate licence, and Coqui no longer exists to grant one. edge-tts is a legal grey area, and Microsoft points commercial users to paid Azure.

### Cited Findings
- Chatterbox and Chatterbox Multilingual V3: MIT licence, 0.5B parameters, 23+ languages including Arabic. All outputs carry Resemble's imperceptible PerTh watermark. — [Chatterbox model card](https://huggingface.co/ResembleAI/chatterbox)
- NAMAA-Egyptian-TTS: MIT licence ("research and commercial use with attribution"). — [NAMAA model card](https://huggingface.co/NAMAA-Space/NAMAA-Egyptian-TTS)
- Habibi-TTS: code is MIT. The unified, SAU and UAE weights are CC-BY-NC-SA-4.0. **The EGY, ALG, IRQ, MAR and MSA specialised weights are Apache 2.0.** — [Habibi-TTS GitHub](https://github.com/SWivid/Habibi-TTS)
- XTTS-v2 weights are under the Coqui Public Model License 1.0.0, which "allows only non-commercial use of a machine learning model and its outputs". Coqui shut down around January 2024, and users report no reply from the licensing contact. — [XTTS-v2 licence copy on HF](https://huggingface.co/Borcherding/XTTS-v2_CarliG/blob/418d3f6406d97c9c4d1ff2767be43db54e380643/LICENSE.txt); [AIM on shutdown](https://analyticsindiamag.com/deep-tech/conversational-ai-startup-coqui-shuts-down/); [HF discussion](https://huggingface.co/coqui/XTTS-v2/discussions/65)
- Fish Audio S2 Pro: open weights under a research licence. Commercial use needs a separate licence (business@fish.audio). — [fishaudio/s2-pro](https://huggingface.co/fishaudio/s2-pro); [Vercel model page](https://vercel.com/ai-gateway/models/fish-audio/s2-pro)
- edge-tts: the code is MIT, but a Microsoft Q&A reply says commercial use without a valid Azure subscription "could be a violation of our terms of service". The Edge licence terms forbid using Edge's tokens to call Azure services separately from the software. — [Microsoft Q&A](https://learn.microsoft.com/en-us/answers/questions/2088770/are-opensource-edge-tts-free-for-commercial-use); [Edge terms](https://explore.microsoft.com/en-us/edge/terms); [edge-tts repo](https://github.com/rany2/edge-tts)
- OpenAI requires a "clear disclosure to end users that the TTS voice they are hearing is AI-generated". — [OpenAI TTS guide](https://developers.openai.com/api/docs/guides/text-to-speech)
- Piper repo was archived on 6 Oct 2025 and is read-only. VOICES.md gives no licence information, so per-voice licences must be checked on each model card. — [Piper VOICES.md](https://github.com/rhasspy/piper/blob/master/VOICES.md)

### Inferences
- edge-tts should not be relied on for a product that is shipped or shown publicly. The legitimate path to the same voice (Salma) is Azure's F0 or paid tier.
- For the children's product, the disclosure rule and the Chatterbox watermark are both acceptable, and arguably good practice.

### Gaps
- The free-tier ElevenLabs commercial licence status was not stated on the pricing page.
- The exact text of the Azure Product Terms on free-tier output rights was not checked (only a forum interpretation exists).

## Q5. Can free/open models approach premium quality for Egyptian? Evaluations and papers

### Takeaway
The strongest open candidates are Habibi (F5-TTS based, Apache-2.0 EGY model, which its authors claim is competitive with ElevenLabs v3 alpha) and NAMAA-Egyptian-TTS (Chatterbox-based, MIT). Neither has independent Egyptian MOS results. Both need a GPU for real-time use, and NAMAA itself lists known problems with ق and numbers.

### Cited Findings
- **Habibi: Laying the Open-Source Foundation of Unified-Dialectal Arabic Speech Synthesis**. Authors: Yushen Chen, Junzhe Liu, Yujie Tu, Zhikang Niu, Yuzhe Liang, Chunyu Qiang, Chen Zhang, Kai Yu, Xie Chen. arXiv:2601.13802, January 2026 (v2 March 2026).
  - Method: ASR corpora curated into TTS training data, with a curriculum from MSA to dialects. It needs no diacritization and supports zero-shot cloning.
  - Benchmark: 11,000+ utterances across 7 dialect subsets.
  - Metrics: WER, speaker similarity, UTMOS, and D/S/N-MOS (dialect accuracy, speaker similarity, naturalness).
  - Results: reported "highly competitive" with ElevenLabs Eleven v3 (alpha), and the authors say it beats the leading commercial model on all 6 major dialect test sets. These are the authors' claims, not peer-reviewed.
  - Sources: [arXiv abstract](https://arxiv.org/abs/2601.13802); [Language Log commentary](https://languagelog.ldc.upenn.edu/nll/?p=72894); [GitHub](https://github.com/SWivid/Habibi-TTS)
- NAMAA-Egyptian-TTS: fine-tuned from ResembleAI/chatterbox (Multilingual architecture), 0.5B parameters, F32 safetensors. No training-data size or evaluation metrics are published. Stated limitations: the "ق" sound may be missed, numbers are sometimes mispronounced, and consistency varies with the audio prompt. Examples use CUDA. — [NAMAA model card](https://huggingface.co/NAMAA-Space/NAMAA-Egyptian-TTS). (The user's figure of about 5 GB of weights was not confirmed on the card: **UNVERIFIED**.)
- **Masry: A Text-to-Speech System for the Egyptian Arabic** (Azab et al., SciTePress, 2023): Tacotron2 + HiFi-GAN scored MOS 4.48, against 3.64 for Tacotron1 + Griffin-Lim. This was a single-speaker studio setup. — [Masry PDF](https://www.scitepress.org/Papers/2023/122443/122443.pdf); context in [Ramsa paper](https://arxiv.org/pdf/2603.08125)
- **SawtArabi** (Interspeech 2025): a benchmark corpus covering Egyptian Arabic, MSA, English and Egyptian–English code-switching from a single voice talent, with MOS tests on 25 samples each. — [ISCA archive PDF](https://www.isca-archive.org/interspeech_2025/lodagala25_interspeech.pdf)
- Chatterbox (base model) vendor claim: "consistently preferred" over ElevenLabs in side-by-side tests (vendor and Podonos evaluation). It has an emotion "exaggeration" control (default 0.5; 0.7 or higher for expressive speech). — [Chatterbox model card](https://huggingface.co/ResembleAI/chatterbox)
- Fish Audio S2 Pro is the top open-weights model on the Artificial Analysis arena (Elo about 1121–1123 depending on the snapshot), but it is non-commercial. — [AA open-weights leaderboard](https://artificialanalysis.ai/text-to-speech/leaderboard/selected-voice/open-weights)
- *Arab Voices* (Sullivan, Elmadany, Alcoba Inciarte, Abdul-Mageed, arXiv:2601.13319, 2026) covers dialectal **ASR**, not TTS. It is relevant only as context on uneven dialect data. — [arXiv](https://arxiv.org/abs/2601.13319)

### Inferences
- An open Egyptian model might approach premium quality for short utterances if a good female reference voice is used for cloning. It would need to be self-hosted on a GPU (local PC or cloud), not on a Pi.
- A small first-party MOS test (Gemini ar-EG voice vs ElevenLabs vs Habibi-EGY vs NAMAA vs Azure Salma, with Egyptian listeners) would be the strongest evidence for the thesis.

### Gaps
- No independent listening study comparing commercial Egyptian TTS voices (Gemini, Azure, ElevenLabs) was found.
- Habibi's Egyptian-specific numbers were not shown on the abstract page; the full paper is needed.
- Not checked (**UNVERIFIED**): F5-TTS Arabic fine-tunes other than Habibi, Spark-TTS Arabic, Kokoro Arabic support, MMS-TTS ara quality (an MSA single speaker, used as a baseline in [Ramsa](https://arxiv.org/pdf/2603.08125)).

## Q6. American English female and German female: best options

### Takeaway
All the main providers cover en-US and de-DE female voices well. Gemini (30 prebuilt voices, the same API as Egyptian), Azure (large en-US and de-DE female lists including HD), ElevenLabs, Polly (generative Joanna, Ruth, Danielle; German Vicki) and Chirp 3 HD all qualify. On the open side, Piper has low-to-medium quality en_US and de_DE female voices.

### Cited Findings
- Azure en-US female HD voices include Ava, Aria, Emma, Jenny, Jane, Nova, Phoebe and Serena (DragonHDLatestNeural), plus multilingual neural voices such as AvaMultilingualNeural and EmmaMultilingualNeural. — [Azure language support](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support?tabs=tts)
- Azure de-DE female voices include Seraphina:DragonHDLatestNeural, SeraphinaMultilingualNeural, KatjaNeural, AmalaNeural, ElkeNeural, LouisaNeural, MajaNeural, TanjaNeural and KlarissaNeural (plus MAI-Voice Mia and Harper). — [Azure language support](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support?tabs=tts)
- Polly en-US female generative voices: Danielle, Joanna, Ruth, Salli and Tiffany. de-DE female voices: Vicki (generative and neural), Tina (generative) and Marlene (standard). — [Polly voices](https://docs.aws.amazon.com/polly/latest/dg/available-voices.html)
- Chirp 3 HD supports en-US and de-DE with 14 female voice names (e.g. Aoede, Kore, Leda, Zephyr). — [Chirp 3 HD docs](https://docs.cloud.google.com/text-to-speech/docs/chirp3-hd)
- OpenAI recommends `marin` or `cedar` for best quality. — [OpenAI TTS guide](https://developers.openai.com/api/docs/guides/text-to-speech)
- Piper female voices: en_US amy (low/medium), kristin (medium), kathleen (low), hfc_female (medium); de_DE kerstin (low), ramona (low), eva_k (x_low). Genders are inferred from names. — [Piper VOICES.md](https://github.com/rhasspy/piper/blob/master/VOICES.md)
- Arena rankings in 2026 shift between snapshots: Fun-Realtime-TTS at 1224 and Gemini 3.1 Flash TTS at 1222 in the main arena; another snapshot shows ElevenLabs v3 at 1194; ElevenLabs v4 claimed #1 on Provider Voice (undated). — [AA leaderboard](https://artificialanalysis.ai/text-to-speech/leaderboard); [AA article, 3 Jun 2026](https://artificialanalysis.ai/articles/fun-realtime-tts-new-text-to-speech-model-topping-artificial-analysis-leaderboard); [third-party snapshot 2026-12-02](https://magichour.ai/model-leaderboard/text-to-speech)

### Inferences
- English and German are not the hard part. The choice should follow the Egyptian decision so one API and one style system can be reused.

### Gaps
- No independent German-specific female-voice listening comparison was found.

## Q7. Raspberry Pi 5 feasibility for local TTS

### Takeaway
Piper medium voices are reported to run in real time on a Pi 5 CPU, but there is no good Egyptian or female Arabic Piper voice. 0.5B models (Chatterbox, NAMAA) and F5-based models (Habibi) are aimed at GPUs and are impractical on a Pi for live conversation. Offline Egyptian TTS on the Pi would mean training or fine-tuning a Piper/VITS Egyptian female voice.

### Cited Findings
- Guides state that a Pi 5 synthesises a medium-quality Piper voice in real time on CPU. One cited RTF of about 0.192 has an untraceable source (**UNVERIFIED**). — [promptquorum guide](https://www.promptquorum.com/power-local-llm/best-local-tts-raspberry-pi); [aivideosensei guide](https://aivideosensei.com/guides/piper-tts-offline-voice-guide)
- The formal Picovoice benchmark ran Piper on x86 (Ubuntu), not a Pi. — [Picovoice TTS benchmark](https://picovoice.ai/docs/benchmark/tts/)
- There is a GitHub discussion about Piper malfunctioning on the Pi 5. — [Piper discussion #359](https://www.github.com/rhasspy/piper/discussions/359)
- NAMAA and Chatterbox examples use CUDA and are 0.5B parameters, F32. — [NAMAA card](https://huggingface.co/NAMAA-Space/NAMAA-Egyptian-TTS); [Chatterbox card](https://huggingface.co/ResembleAI/chatterbox)

### Inferences
- The practical architecture is cloud TTS as primary, with a pre-rendered phrase cache stored on the device for offline and low-latency key phrases. Running Habibi or NAMAA on a laptop or desktop GPU is a possible "local" option, but not on the Pi.

### Gaps
- No measured Pi 5 RTF figures exist for Chatterbox, XTTS, F5 or Habibi.

## Q8. Recommendations per language, cost category, and single vs multiple providers

### Takeaway
Use **one multilingual provider, Gemini 3.8 Flash TTS**, as primary for all three languages: genuine Egyptian female library voices, style control, voice design, the lowest cost, and one integration. Use ElevenLabs Flash v2.5 (or v4 Turbo) as the low-latency premium fallback and for pre-recorded fixed phrases. Use Azure Salma (paid or F0, not edge-tts) as a deterministic fallback. Keep Habibi-EGY and NAMAA as the open, self-hostable research option.

### Cited Findings (summary table, built from the sources above)

| Language | Best premium | Best free-tier API | Best genuinely free / open | Notes |
|---|---|---|---|---|
| Egyptian Arabic (female) | Gemini 3.8 Flash TTS, ar-EG library voice (e.g. ar-eg-assistant-1/-12, FIRST-PARTY) — [docs](https://aistudio.google.com/docs/speech-generation); alternative ElevenLabs v3/v4 with an Egyptian community or cloned voice — [models](https://elevenlabs.io/docs/overview/models) | Azure F0: ar-EG-SalmaNeural, 0.5M characters/month — [pricing](https://azure.microsoft.com/en-us/pricing/details/speech/), [voices](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support?tabs=tts); Gemini free tier is about 10 requests/day (FIRST-PARTY) | Habibi EGY (Apache-2.0, self-host GPU) — [repo](https://github.com/SWivid/Habibi-TTS); NAMAA-Egyptian-TTS (MIT, GPU) — [card](https://huggingface.co/NAMAA-Space/NAMAA-Egyptian-TTS) | Avoid Polly, Chirp 3 HD and Qwen3-TTS (no ar-EG). Avoid XTTS and Fish (non-commercial). edge-tts carries ToS risk. |
| American English (female) | Gemini 3.8 Flash TTS / ElevenLabs v4 / Azure Ava or Jenny HD | Azure F0 (0.5M characters); ElevenLabs Free 10–20k characters — [pricing](https://elevenlabs.io/pricing/api) | Piper en_US amy/kristin (CPU, Pi-capable) — [voices](https://github.com/rhasspy/piper/blob/master/VOICES.md); Chatterbox (MIT, GPU) | |
| German (female) | Gemini 3.8 Flash TTS / Azure Seraphina HD / ElevenLabs | Azure F0 | Piper de_DE kerstin/ramona (low quality) | |

Cost categories:
- **Free / open source:** Habibi-EGY (Apache-2.0), NAMAA (MIT), Chatterbox (MIT), Piper. Each has infrastructure costs: GPU for the first three, CPU for Piper.
- **Free API tier with quotas:** Gemini TTS free tier, Azure F0 (0.5M characters/month), ElevenLabs Free (10k/20k characters; no Voice Library via API).
- **Non-commercial "open":** XTTS-v2 (CPML) and Fish S2 Pro (research licence) are not usable for a commercial product.
- **Paid:** Gemini ($9/1M output tokens, rising to $18 in 2027), ElevenLabs ($0.04–0.08 per 1K characters), OpenAI ($12/1M audio tokens), Azure (prices masked).
- **Grey area:** edge-tts (unofficial; Microsoft directs commercial users to Azure).

### Inferences
- One provider simplifies the code, gives a consistent persona voice style across languages (Gemini voice design can create a matching "Wanees" voice) and is cheapest. The risks are preview-class instability (FIRST-PARTY 43 s outlier) and the 2027 price doubling. So the design should be one primary provider plus a different-vendor fallback, not separate providers per language.
- For consistency across long conversations, use a fixed voice ID (library or designed `voice_...`) and a fixed style string. Avoid regenerating personas.

### Gaps
- No head-to-head Egyptian listening data exists between Gemini ar-EG voices and ElevenLabs Egyptian voices. A first-party listening test is recommended.
- Huawei Cloud TTS, Speechify Arabic and Natiq were not evaluated (no sources retrieved).
