# Speech-to-Text (ASR) for WANEES/ARIA: Egyptian Arabic (primary), English, German

All web sources were accessed on 2026-12-12. "UNVERIFIED" means I did not confirm the item on a primary source during this session.

## 1. Which services officially support Egyptian Arabic (ar-EG) and which support only MSA or Gulf?

### Takeaway
Google Cloud STT v2, Azure AI Speech and Deepgram Nova-3 all list an explicit ar-EG locale. Speechmatics says it covers Egyptian through one Arabic model. Amazon Transcribe lists only Gulf (ar-AE) and MSA (ar-SA). OpenAI, ElevenLabs and Gemini use a single generic "Arabic" language with no Egyptian locale. EgypTalk-ASR-v2 is the only open model trained specifically on Egyptian speech that I could verify.

### Cited Findings
- **Google Cloud STT v2, ar-EG:** `chirp_3`, `long` and `short` in the `eu` and `us` regions. `chirp` and `chirp_2` only in `asia-southeast1` and `europe-west4`. `long` and `short` in `global`. There are no telephony models. Spoken punctuation and spoken emoji are not supported for any ar-EG row. `chirp_3` for ar-EG lists automatic punctuation, model adaptation and profanity filter, but no word-level confidence. Seventeen Arabic locales get chirp_3 in eu and us. — [Google Cloud supported languages](https://docs.cloud.google.com/speech-to-text/docs/speech-to-text-supported-languages)
- **Google chirp_3 for English and German:** de-DE and en-US are both listed under `chirp_3` in eu, with diarization supported. — [same page](https://docs.cloud.google.com/speech-to-text/docs/speech-to-text-supported-languages)
- **Azure AI Speech:** ar-EG is on the Speech-to-text language list. Fast transcription is marked available, and custom speech supports audio with human-labelled transcripts and plain-text adaptation. I did not see the real-time column for ar-EG, so real-time support is **UNVERIFIED**, though Azure's real-time STT generally covers the listed locales. — [Azure language support](https://learn.microsoft.com/azure/ai-services/speech-service/language-support?tabs=stt)
- **Amazon Transcribe:** lists "Arabic, Gulf" ar-AE (batch and streaming) and "Arabic, Modern Standard" ar-SA (batch and streaming). I found no Egyptian code. — [AWS Transcribe supported languages](https://docs.aws.amazon.com/transcribe/latest/dg/supported-languages.html); [AWS 2024 streaming announcement](https://aws.amazon.com/about-aws/whats-new/2024/10/amazon-transcribe-streaming-transcription-additional-languages)
- **Deepgram Nova-3 Arabic:** launched in January 2026 and lists Egyptian Arabic (ar-EG) among its dialect codes, alongside ar-SD and others. `language=ar` also works. Available as a cloud API or self-hosted. Deepgram claims the lowest WER on Gulf, MSA, Egyptian and Levantine, but this is a vendor benchmark only. — [Deepgram changelog 2026-01-27](https://developers.deepgram.com/changelog/2026/1/27); [Deepgram blog](https://deepgram.com/learn/nova-3-arabic-speech-to-text-production-grade-stt)
- **Speechmatics:** markets one Arabic model covering Gulf, Egyptian, Levantine and Maghrebi, with native Arabic–English code-switching. No Egyptian WER is published. — [Speechmatics Arabic page](https://www.speechmatics.com/speech-to-text/arabic); [Speechmatics Arabic–English bilingual article](https://www.speechmatics.com/company/articles-and-news/arabic-english-bilingual-speech-to-text)
- **AssemblyAI:** an Arabic language page exists, and the page header advertises "Universal-3.5 Pro". Its dialect coverage is **UNVERIFIED** because I did not open the page. — [AssemblyAI Arabic](https://www.assemblyai.com/languages/arabic)
- **EgypTalk-ASR-v2 (NAMAA-Space):** fine-tuned from `nvidia/stt_ar_fastconformer_hybrid_large_pcd_v1.0` on more than 200 hours of manually curated Egyptian audio covering conversation, broadcast, interviews and read speech. The training data is proprietary. Licence is CC-BY-4.0. It needs NeMo and PyTorch and takes 16 kHz mono WAV. **The card gives no WER figure and names no test set.** It is cited as 2025. — [HF model card](https://huggingface.co/NAMAA-Space/EgypTalk-ASR-v2)
- **Other Egyptian open models found:**
  - `omarxadel/hubert-large-arabic-egyptian` reports 25.59% test WER on MGB-3 plus Egyptian conversational data. — [HF card](https://huggingface.co/omarxadel/hubert-large-arabic-egyptian/blob/main/README.md)
  - `othrif/wav2vec2-large-xlsr-egyptian` also exists. — [HF commit](https://huggingface.co/othrif/wav2vec2-large-xlsr-egyptian/commit/589292bd170af135a75cc21ffd1789b71db127a9)
  - Casablanca reports a "whisper-egyptian" model that beat whisper-large-v2 on its own dialect. — [Casablanca paper](https://arxiv.org/abs/2410.04527v1)

### Inferences
- **Locale vs. modelling:** for a cloud API, an "ar-EG" locale is a routing label. It does not prove the model was trained on Egyptian speech, so first-party testing on real speech matters more than the locale list.
- **Amazon Transcribe:** effectively disqualified for Egyptian children.

### Gaps
- **Not verified this session:**
  - Qwen3-ASR or Paraformer Arabic support (Alibaba)
  - Huawei Cloud SIS Arabic
  - the MasriSwitch model
  - sherpa-onnx Arabic models
  - Vosk Arabic model quality
  - Meta MMS Egyptian adapter
  - the base NeMo FastConformer Arabic card (training data, WER)

  All are **UNVERIFIED**.
- **Gemini, OpenAI and ElevenLabs** have no published Egyptian locale or Egyptian-specific WER.

## 2. Independent benchmarks for Egyptian and dialectal Arabic (WER/CER)

### Takeaway
On independent benchmarks, every off-the-shelf open model does poorly on Egyptian dialect: 40–90% WER on SADA-Egyptian, against about 9–25% on MSA-heavy sets. NVIDIA's Arabic Conformer is the best open zero-shot model, and Whisper-large-v3-turbo is clearly worse than v3 for Egyptian.

### Cited Findings
- **Open Universal Arabic ASR Leaderboard.** Wang, Alhmoud, Alqurishi (Elm), arXiv 2412.13788, Dec 2024; also Interspeech 2025.
  - **Method:** zero-shot evaluation on SADA, Common Voice 18, MASC clean, MASC noisy and MGB-2.
  - **Average WER/CER results:**

    | Model | Avg WER | Avg CER |
    |---|---|---|
    | nvidia/conformer-ctc-large-ar + 4-gram LM | 25.71% | 10.02% |
    | whisper-large-v3 | 29.87% | 13.65% |
    | seamless-m4t-v2-large | 32.55% | 14.47% |
    | whisper-large-v3-turbo | 33.30% | 15.68% |
    | whisper-medium | 39.60% | 19.10% |
    | mms-1b-all | 47.86% | 17.66% |
    | whisper-small | 52.18% | 25.15% |

  - **Noise (MASC noisy WER):** NVIDIA 34.29%, Whisper-v3 34.63%, Seamless 33.24%.

  — [arXiv 2412.13788 HTML](https://arxiv.org/html/2412.13788v1); [Interspeech 2025](https://www.isca-archive.org/interspeech_2025/wang25_interspeech.html); [GitHub](https://github.com/Natural-Language-Processing-Elm/open_universal_arabic_asr_leaderboard)
- **Same paper, Egyptian-dialect subset of SADA (WER):**

  | Model | WER |
  |---|---|
  | NVIDIA Conformer + LM | 40.97% |
  | NVIDIA Conformer, greedy | 41.97% |
  | whisper-large-v2 | 48.44% |
  | whisper-medium | 55.79% |
  | whisper-large-v3 | 59.28% |
  | whisper-large-v3-turbo | 63.01% |
  | whisper-small | 69.61% |
  | seamless-m4t-v2 | 72.98% |
  | mms-1b-all | 81.94% |

  - **Limitations:** zero-shot only; MGB-2 is more than 70% MSA; possible Common Voice leakage; QASR excluded; models "declined markedly on Egyptian and Khaliji." — [arXiv 2412.13788](https://arxiv.org/html/2412.13788v1)
- **The leaderboard paper itself** notes that MGB-3 and FLEURS contain only Egyptian dialect, but it does not benchmark them. — [arXiv 2412.13788](https://arxiv.org/html/2412.13788v1)
- **Casablanca.** Talafha et al., EMNLP 2024.
  - **Dataset:** 48 hours, fully supervised, from 717 TV episodes covering 8 dialects including Egyptian. Licence is CC-BY-NC-ND-4.0, so commercial use is not allowed.
  - **Results:** zero-shot Whisper, SeamlessM4T and MMS show high WER and CER on every dialect. I did not extract per-dialect Egyptian numbers.

  — [ACL Anthology](https://aclanthology.org/2024.emnlp-main.1211); [arXiv](https://arxiv.org/abs/2410.04527v1); [HF dataset](https://huggingface.co/datasets/UBC-NLP/Casablanca/blob/main/README.md)
- **NADI 2025 Shared Task 2 (multidialect ASR):** the Munsit system reports 20.89% WER on Egyptian. It is a different test set, so not comparable to SADA. — [arXiv 2508.08912](https://arxiv.org/pdf/2508.08912)
- **Newer survey work (not read in full):** "Arab Voices: Mapping Standard and Dialectal Arabic Speech Technology" (arXiv 2601.13319, 2026) and "Sada-ASR" (arXiv 2611.19512, late 2026). — [2601.13319](https://arxiv.org/pdf/2601.13319); [2611.19512](https://arxiv.org/pdf/2611.19512)

### First-party results (WANEES project; synthetic TTS voices, not real children)
These come from this project's own evaluation, not an external source.

- **Test set:** 20 Egyptian clips, made from 10 sentences each recorded clean and noisy. Metric is CER.

| System | Clean CER | Noisy CER | Speed / notes |
|---|---|---|---|
| ElevenLabs Scribe v1 | 5.6% | 8.6% | 1.3 s/clip (cloud) |
| ElevenLabs Scribe v2 | about 5.6% (similar to v1) | worse in noise (8.6% vs 6.7% on an earlier 5-clip set) | cloud |
| Whisper medium (local) | 9.0% | 12.5% | 7.1 s/clip, laptop CPU |
| EgypTalk-ASR-v2 (local) | 8.9% | 11.0% | 0.24 s/clip, laptop CPU; 437 MB .nemo; CC-BY-4.0; needs NeMo and newer torch |
| Google free Web Speech API | not reported | returned nothing on one noisy clip | unofficial endpoint |

- **Caveat:** synthetic adult TTS voices, a small sample and only 10 unique sentences. Real children with autism will very likely score much worse (see section 3).

### Inferences
- **Fine-tuned open model:** EgypTalk-ASR-v2, a FastConformer fine-tuned on Egypt-specific data, matches Whisper medium accuracy at about 30× the speed. That is consistent with the leaderboard finding that NVIDIA's Arabic Conformer family beats Whisper on Egyptian.
- **Turbo:** avoid whisper-large-v3-turbo for Egyptian. It is worse than v3 on SADA-Egyptian (63% vs 59% WER).

### Gaps
- **MGB-3 Egyptian test WER:** no recent multi-model table found.
- **Cloud services:** no independent Egyptian WER found for Google Chirp 3, Azure ar-EG, Deepgram, Speechmatics, ElevenLabs, GPT-4o-transcribe or Gemini.
- **Casablanca:** Egyptian per-model numbers not extracted.

## 3. Children's speech ASR evidence

### Takeaway
The only Arabic child-speech benchmark I found shows Whisper-large-v3 at 66% WER on children aged 6–13, against under 20% on adults. Child speech is the biggest accuracy risk for WANEES, larger than dialect alone.

### Cited Findings
- **"Arabic Little STT: Arabic Children Speech Recognition Dataset."** Alkadri, Desouki, Al Jallad, arXiv 2510.23319, Oct 2025.
  - **Dataset:** 355 utterances from 288 children aged 6–13, Levantine Arabic, recorded in classrooms.
  - **Method:** 8 Whisper variants evaluated.
  - **Results:** best was large-v3 at 0.66 WER; the same model scores below 0.20 WER on adult Arabic datasets.
  - **Limitations:** a very small, Levantine-only set.

  — [arXiv 2510.23319](https://arxiv.org/abs/2510.23319)

### Inferences
- **Expect large degradation:** Egyptian children with autism (atypical prosody, articulation differences, short utterances) will likely see several times higher error than the synthetic adult test. Mitigations:
  - constrained or keyword-biased recognition (keyterms or model adaptation)
  - short expected-answer matching
  - confidence-based re-prompting
  - collecting a small consented child dataset to fine-tune EgypTalk/FastConformer

### Gaps
- **Egyptian child data:** no Egyptian child-speech ASR dataset or result found.
- **Autism-specific evidence:** no ASR evidence for autistic children's speech in Arabic.
- **General child-speech figures:** English benchmarks (e.g. MyST, CSLU) were not retrieved this session.

## 4. Egyptian Arabic–English code-switching (ArzEn)

### Takeaway
ArzEn, about 12 hours of spontaneous Egyptian Arabic–English speech, is the reference corpus. Published WERs are around 30–34% in-domain and about 64% zero-shot, so code-switching remains hard.

### Cited Findings
- **ArzEn corpus:** Hamed et al., LREC 2020; 12 hours of spontaneous Egyptian Arabic–English conversational speech. — [ACL Anthology](https://aclanthology.org/2020.lrec-1.523)
- **Hybrid and Transformer ASR on ArzEn (2021):** baseline 32.1% WER; best system combination 30.6% WER. — [arXiv 2108.12881](https://arxiv.org/abs/2108.12881v1)
- **Synthetic code-switching data (March 2025):** baselines score 64.5% WER zero-shot and 34.4% non-zero-shot on the ArzEn-ST test. Back-translation augmentation adds about 2.0% absolute WER improvement. — [arXiv 2503.23576](https://arxiv.org/pdf/2503.23576)
- **ArzEn-LLM (2024):** explores Whisper plus LLMs for code-switched Egyptian ASR and translation; WER not extracted. — [arXiv 2406.18120](https://arxiv.org/html/2406.18120v2)
- **Vendor claims:** Speechmatics claims native Arabic–English code-switching (vendor claim). — [Speechmatics](https://www.speechmatics.com/company/articles-and-news/arabic-english-bilingual-speech-to-text)

### Gaps
- **Cloud code-switching results:** no independent ArzEn results for cloud APIs (Scribe, Chirp 3, Gemini, GPT-4o-transcribe).

## 5. Prices, free tiers and data use (official pages, seen 2026-12-12)

### Takeaway
- **Free cloud tiers:** Google Cloud (60 min/month), Azure (5 h/month real-time), ElevenLabs (about 4.5–5 h/month) and the Gemini API (free, but data is used to improve Google products) all have free tiers.
- **Cheapest paid options:** GPT-4o-mini-transcribe ($0.003/min), Google Dynamic Batch (about $0.003/min, batch only) and ElevenLabs Scribe ($0.20/h, about $0.0033/min).

### Cited Findings
- **Google Cloud STT v2:**
  - First 60 minutes per month per account free on standard models.
  - Standard recognition models (Chirp listed as standard) cost $0.016/min for 0–500k minutes.
  - Dynamic Batch costs about $0.003/min, and whether the free tier applies to it is unclear.
  - Per-request rounding to 1 second.
  - The exact chirp_3 rate was not confirmed on the live page (the fetch failed); I read it from search snippets of the official pricing page, so treat it as partially **UNVERIFIED**.

  — [Google STT pricing](https://cloud.google.com/speech-to-text/pricing/)
- **Azure AI Speech:**
  - Free F0 tier: "5 audio hours free per month" for standard real-time (shared with custom real-time). Batch is not available on free.
  - Paid tiers are priced per hour for real-time, batch, fast transcription and LLM speech (LLM speech shares the fast-transcription price and SKU).
  - Dollar amounts did not render on the page I fetched, so paid prices are **UNVERIFIED**.

  — [Azure Speech pricing](https://azure.microsoft.com/en-us/pricing/details/cognitive-services/speech-services/)
- **OpenAI** (per minute; token rates per 1M tokens):

  | Model | Price per minute | Token rates (input / output) |
  |---|---|---|
  | whisper-1 | $0.006 | — |
  | gpt-transcribe (newer) | $0.0045 | — |
  | gpt-4o-transcribe | $0.006 | $2.50 / $10.00 |
  | gpt-4o-mini-transcribe | $0.003 | $1.25 / $5.00 |
  | gpt-4o-transcribe-diarize | $0.006 | — |
  | gpt-live-transcribe and gpt-realtime-whisper (streaming) | $0.017 | — |

  — [OpenAI pricing](https://developers.openai.com/api/docs/pricing)
- **ElevenLabs:**
  - **Rates:** Scribe v3, v2 and v2 Medical batch cost $0.20/hour. Scribe v3 Live and v2 Realtime cost $0.22/hour.
  - **Add-ons:** keyterm prompting $0.05/hour extra; transcript editing $0.066/hour.
  - **Included hours (batch) by tier, inferred from row order:** about 5 Free / 30 Starter / 110 Creator / 495 Pro.
  - **Free-tier conflict:** the FAQ says the free tier is 4.5 h batch and 2.5 h realtime, while the table shows 5 h and 4 h 30 m.
  - **Retention:** zero-retention mode is mentioned explicitly only for Scribe v2 Medical.
  - **Versions:** Scribe v1 is no longer listed, and a newer **Scribe v3** now exists.

  — [ElevenLabs API pricing](https://elevenlabs.io/pricing/api)
- **Gemini API** (audio understanding; prices per 1M input tokens):

  | Model | Price per 1M input tokens |
  |---|---|
  | gemini-3.5-flash-lite | $0.30 |
  | gemini-2.5-flash-lite | $0.30 |
  | gemini-3.1-flash-lite | $0.50 |
  | gemini-3-flash-preview | $1.00 |
  | gemini-3.6-flash and 3.8-flash | $0.75 until 2026-12-31, then $1.50 from 2027-01-01 |

  - **Free tier:** all of these models have a free tier, and **free-tier data is used to improve Google products**. Paid-tier data is not.
  - **Token rate:** the audio tokens-per-second figure was not confirmed (commonly 32 tokens/s, **UNVERIFIED**).

  — [Google AI Studio pricing](https://aistudio.google.com/docs/pricing)
- **Speechmatics:**
  - Pricing is now credit-based.
  - The site states both "from $0.12/hour" and "from $0.24/hour".
  - Third-party figures list Melia 1 at $0.24/h, Standard at $0.45/h and Enhanced at $0.75/h.
  - The sources conflict, so prices are **UNVERIFIED**.

  — [Speechmatics pricing](https://www.speechmatics.com/our-technology/pricing); [Sonix review](https://sonix.ai/resources/speechmatics-review/)
- **Deepgram, AssemblyAI, Amazon Transcribe, Alibaba and Huawei:** current prices not retrieved (**UNVERIFIED**).

### Inferences
- **Cost per child per month:** at about 30 minutes of child speech per day (about 15 h/month):
  - ElevenLabs Scribe: about $3/month
  - gpt-4o-mini-transcribe: about $2.70
  - Google STT v2 standard: about $14.40
  - Azure: covered by the free 5 h only up to about 10 min/day
- **Privacy for children's data:** avoid the Gemini free tier, because Google uses its data to improve products.

### Gaps
- **Paid prices still to confirm:** Azure paid per-hour rates, the exact Google chirp_3 rate, Deepgram Nova-3 Arabic rate, and AssemblyAI.
- **Data logging:** Google's data-logging opt-in discount was not confirmed.

## 6. Raspberry Pi 5 offline feasibility

### Takeaway
On Pi 5 CPU, Whisper tiny runs faster than real time and base runs at about real time; small is too slow for interactive use. There is no Pi 5 benchmark for an Arabic model. EgypTalk-ASR-v2 (FastConformer, 0.24 s/clip on a laptop CPU) is the most promising offline Egyptian candidate if it can be exported to ONNX or sherpa-onnx, but this is untested on the Pi.

### Cited Findings
- **whisper.cpp on Pi 5:** works "up to the small model." Tiny runs faster than real time, base runs at about real time with 4 threads, and small runs below real time (batch use only). The source is secondary and internally inconsistent. — [promptquorum comparison](https://www.promptquorum.com/power-local-llm/local-whisper-stt-comparison); [whisper.cpp discussion #166](https://github.com/ggml-org/whisper.cpp/discussions/166)
- **faster-whisper on Pi 5 8 GB:** Tiny transcribes a 10 s clip in about 2–3 s. Small is "too slow for real-time voice commands." — [fast.io guide](https://fast.io/resources/openclaw-raspberry-pi-speech-recognition-offline-voice-agent/)
- **Reference board, RK3588 (not a Pi 5):** whisper.cpp RTF is 0.10 for tiny, 0.16 for base, 0.47 for small and 1.51 for medium. — [Turing Pi](https://turingpi.com/whisper-cpp-piper-tts-arm64-turing-pi-rk3588/)
- **Accuracy context:** whisper-small averages 52% WER on Arabic and 69.6% on SADA-Egyptian, so tiny and base would be worse still. — [arXiv 2412.13788](https://arxiv.org/html/2412.13788v1)
- **Other benchmark resources:** Moonshine benchmarks and Home Assistant's "GOESB" local STT benchmark exist but were not read. — [Moonshine benchmarks](https://moonshine-voice.readthedocs.io/en/latest/using/benchmarks/); [GOESB](https://community.home-assistant.io/t/goesb-an-open-verified-benchmark-for-local-speech-to-text/1018858)

### Inferences
- **Whisper on the Pi is not viable for Egyptian.** The sizes that run in real time (tiny and base) have unusable Egyptian accuracy.
- **Recommended offline path:** export EgypTalk-ASR-v2 or the NVIDIA FastConformer Arabic model to ONNX, optionally int8, and run it with sherpa-onnx on the Pi 5. Its 0.24 s/clip on a laptop CPU suggests about 1 s/clip on a Pi 5, but this is an unmeasured estimate that needs validation.
- **Vosk:** only feasible if an Arabic model exists, and dialect quality is unknown.

### Gaps
- **Arabic on Pi 5:** no published Pi 5 numbers for FastConformer, sherpa-onnx or Vosk Arabic.
- **whisper.cpp Pi 5 RTF:** no first-party table found.

## 7. English and German

### Takeaway
The same providers cover English and German well: Google chirp_3 (en-US, de-DE), Azure, Deepgram Nova-3, ElevenLabs Scribe and OpenAI. Unlike Egyptian, these languages pose no special dialect risk. Whisper (local) is a viable free fallback.

### Cited Findings
- **Google:** chirp_3 supports en-US and de-DE in the eu region, with diarization. — [Google supported languages](https://docs.cloud.google.com/speech-to-text/docs/speech-to-text-supported-languages)
- **Deepgram:** Nova-3 has expanded coverage across Europe and Asia. — [Deepgram blog](https://deepgram.com/blog/deepgram-expands-nova-3-with-11-new-languages-across-europe-and-asia)

### Gaps
- **English/German WER and child speech:** independent English and German WER comparisons for 2025–2026 and German child-speech results were not retrieved this session.

### Recommendation summary (based on the findings above)
**Egyptian Arabic:**

| Category | Recommendation |
|---|---|
| Best premium | ElevenLabs Scribe (v2 or v3; best first-party CER, $0.20/h, keyterms +$0.05/h). Alternatives to test: Google Chirp 3 ar-EG ($0.016/min, adaptation support) and Deepgram Nova-3 ar-EG (vendor claims only). |
| Best free / open source | EgypTalk-ASR-v2 (CC-BY-4.0, fast, Egypt-specific; no published WER). Runner-up: NVIDIA Conformer/FastConformer Arabic (best open model on the independent leaderboard). |
| Best free-tier API | ElevenLabs free (about 4.5–5 h/month, sources conflict), Azure ar-EG (5 h/month real-time), Google STT (60 min/month). Gemini free tier is excluded because free data is used for product improvement. |
| Avoid | Amazon Transcribe (no ar-EG), whisper-large-v3-turbo for Egyptian, Whisper tiny/base/small on Pi, and the unofficial Google Web Speech endpoint. |

**English and German:** Scribe and Google chirp_3 are premium options; Azure's free tier covers them; Whisper is the local fallback.
