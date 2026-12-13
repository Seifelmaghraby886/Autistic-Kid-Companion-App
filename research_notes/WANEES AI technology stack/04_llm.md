# LLM conversation engine for WANEES/ARIA (Egyptian Arabic + English + German, kids, JSON, < 2 s)

All official pages below were seen on 2026-12-12 unless stated otherwise. Model IDs and prices change quickly, so re-check them before you commit to a provider. Anything marked UNVERIFIED could not be confirmed from an official or primary source during this research.

## 1. Prices, prompt caching and model IDs (official pages, seen 2026-12-12)

### Takeaway
Claude Haiku 5.5 ($0.10 in / $0.50 out per 1M tokens, cache read $0.01) and OpenAI gpt-5.4-nano / gpt-6-luna are now the cheapest premium-quality APIs. Groq's gpt-oss-120b ($0.33/$0.71) and DeepSeek's `deepseek-flash` are similar in price. Gemini 3.8 Flash costs $0.75/$3.75, and that price doubles on 2027-01-01. At about 2.5k input and about 100 output tokens per turn, every option costs well under $0.01 per turn.

### Cited Findings
**Anthropic (Claude API)**
- Claude Haiku 5.5 (prompts up to 100k tokens): $0.10 in / $0.50 out per MTok. 5-minute cache write $0.125, cache hit $0.01. Claude Haiku 4.5: $1 / $5. Claude Sonnet 5.5: $2 / $10, cache hit $0.10 (0.05x). Claude Sonnet 5: $2 / $10 (the introductory price became the standard price). Claude Opus 5.5: $4 / $20. — [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- Cache multipliers: a 5-minute write costs 1.25x the input price and a 1-hour write costs 2x. A read costs 0.1x on most models (0.05x on Opus/Sonnet 5.5). Caching pays for itself after one read with the 5-minute cache. The Batch API gives 50% off (not useful for real-time chat). — [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- "The Claude API has no free tier or self-serve trial, and new accounts don't include free credits." The minimum credit purchase is $5. — [Anthropic pricing FAQ](https://platform.claude.com/docs/en/about-claude/pricing)
- Claude 4.7+ models use a newer tokenizer that produces about 30% more tokens for the same text. — [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)

**OpenAI (standard tier, per 1M tokens: input / cached input / output)**
- gpt-6-luna $0.10 / $0.01 / $0.50; gpt-6.1-terra $1.00 / $0.05 / $5.00; gpt-6.2-sol $2.00 / $0.10 / $10.00; gpt-5.6-luna $0.20 / $0.02 / $1.20; gpt-5.4-nano $0.20 / $0.02 / $1.25; gpt-5.4-mini $0.75 / $0.075 / $4.50; gpt-4.1-mini $0.40 / $0.10 / $1.60; gpt-4o-mini $0.15 / $0.075 / $0.60. — [OpenAI API pricing](https://developers.openai.com/api/docs/pricing)
- `omni-moderation-latest` is listed as "Free". — [OpenAI API pricing](https://developers.openai.com/api/docs/pricing)
- I found no free API tier on the pricing page. — [OpenAI API pricing](https://developers.openai.com/api/docs/pricing)

**Google Gemini (paid tier; the free-tier column says "Free of charge" where available)**
- `gemini-3.8-flash` (current Flash): $0.75 / $3.75 until 2026-12-31, then $1.50 / $7.50 from 2027-01-01. Cache $0.075 (rising to $0.15), plus a storage fee. Free tier available. — [Gemini pricing](https://aistudio.google.com/docs/pricing)
- `gemini-3.5-flash-lite`: $0.30 / $2.50. `gemini-3.1-flash-lite`: $0.25 / $1.50. `gemini-2.5-flash-lite`: $0.10 / $0.40. All have a free tier. — [Gemini pricing](https://aistudio.google.com/docs/pricing)
- `gemini-4-hydrogen` (Flash class): $1.50 / $7.50, free tier available. Pro-class models have no free tier: `gemini-4-neon` $3 / $15, `gemini-4-carbon` $4 / $20, `gemini-3.1-pro-preview` $2 / $12. `gemini-4-argon` routes to Carbon from 2026-12-15. — [Gemini pricing](https://aistudio.google.com/docs/pricing)

**Groq (paid / Developer prices)**
- `openai/gpt-oss-120b`: $0.33 / $0.71, about 500 tok/s, 131k context. `openai/gpt-oss-20b`: $0.17 / $0.36, about 1000 tok/s. `qwen/qwen3.8-27b` (PREVIEW, "should not be used in production"): $0.80 / $4.00, about 450 tok/s, max 16,384 completion tokens. — [Groq models](https://console.groq.com/docs/models)
- `llama-3.3-70b-versatile` and `llama-3.1-8b-instant` are still listed as "production" but priced "Contact sales". This conflicts with the project's observation that they were not available on the account (they appear to be gated or enterprise-only). `allam-2-7b` does not appear on the models page, so the claim that it is on Groq is NOT supported as of 2026-12-12. — [Groq models](https://console.groq.com/docs/models)
- Groq also lists `meta-llama/llama-prompt-guard-2-22m/86m` ($0.03–0.04) and `openai/gpt-oss-safeguard-20b` ($0.17/$0.36), which can serve as safety classifiers. — [Groq models](https://console.groq.com/docs/models)

**DeepSeek**
- `deepseek-flash` (DeepSeek-V4.1-Flash-1017): cache hit $0.003 / $0.006, cache miss $0.15 / $0.30, output $0.60 / $1.20 (off-peak / peak). `deepseek-v4-pro`: miss $0.66 / $1.32, output $1.98 / $3.96. Off-peak is half price. Peak hours are 01:00–04:00 and 06:00–10:00 UTC on weekdays. — [DeepSeek pricing](https://api-docs.deepseek.com/quick_start/pricing)

### Inferences
- Rough cost per child turn (2,500 input + 100 output tokens, no caching): Haiku 5.5 about $0.0003; gpt-6-luna about $0.0003; gpt-5.4-nano about $0.0006; Groq gpt-oss-120b about $0.0009; deepseek-flash (peak) about $0.0009; Gemini 3.8 Flash about $0.0022 (about $0.0045 from 2027); Groq qwen3.8-27b about $0.0024. With a cached 2.4k system prompt, Haiku 5.5 drops to about $0.0001 per turn. At 200 turns/day that is roughly $0.02–0.50 per child per month. Cost is not the deciding factor. Latency, Egyptian quality, terms of service and safety are.
- Cache the system prompt (child profile + rules) as a stable prefix. Put the per-turn memory after it.

### Gaps
- Mistral Saba / Mistral Small current status and prices: UNVERIFIED (docs.mistral.ai timed out).
- Alibaba Model Studio (DashScope) prices for Qwen3.x: not researched (UNVERIFIED).
- Cerebras per-token paid prices were not fetched.

## 2. Free tiers: exact limits, trial vs real free, and data use

### Takeaway
Only Groq (a quota-based free/Developer tier), Gemini (free quota, but see the minors ban in section 4) and OpenRouter `:free` models are genuinely free APIs. Cerebras is a one-time $5 / 30-day trial, which explains the project's 402. Anthropic and OpenAI have no free API tier. Groq's limit of 8K TPM per model means that with a 2.4k-token prompt only about 3 turns per minute fit, which matches what the project observed.

### Cited Findings
- **Groq** table (labelled "base limits for the Developer plan"): `openai/gpt-oss-120b`, `openai/gpt-oss-20b` and `qwen/qwen3.8-27b` each allow 30 RPM, 1K RPD, 8K TPM and 200K TPD. `gpt-oss-safeguard-20b`: 3 RPM, 2K TPM. whisper-large-v3(-turbo): 20 RPM, 2K RPD. Groq says your actual limits are on /settings/limits. — [Groq rate limits](https://console.groq.com/docs/rate-limits). Note: the page has a "Free Plan" tab whose values the fetch could not read. The project's own observation (about 8k TPM on gpt-oss-120b on the free key) agrees with the 8K TPM figure.
- **Groq data:** "By default, Groq does not retain customer data for inference requests." It may log inputs and outputs for up to 30 days for reliability and abuse monitoring (you can opt out). Zero Data Retention can be enabled in Data Controls. The page does not say whether data is used for training. — [Groq Your Data](https://console.groq.com/docs/your-data)
- **Cerebras:** the "Free Trial is a one-time grant of $5 in credits", which expire 30 days after they are granted. A verified payment method is required. When the credits run out, "API and Playground access stop until you purchase credits." Trial limits: `gpt-oss-120b` 5 RPM / 30K uncached TPM / 1M TPD; `qwen-3.8-27b` 300 RPM / 150K uncached TPM. — [Cerebras rate limits](https://inference-docs.cerebras.ai/support/rate-limits)
- **Gemini:** limits are per project, RPD resets at midnight Pacific time, and active limits are shown in AI Studio. "Specified rate limits are not guaranteed." The docs page no longer lists free RPM/TPM/RPD for the 3.x Flash models. — [Gemini rate limits](https://aistudio.google.com/docs/rate-limits)
- **Gemini data use:** the pricing table row "Used to improve our products" says Yes on the free tier and No on the paid tier for every Flash and Flash-Lite model. — [Gemini pricing](https://aistudio.google.com/docs/pricing). The terms say that on Unpaid Services "human reviewers may read, annotate, and process your API input and output", and that only Paid Services may be used for apps offered in the EEA, Switzerland or the UK. — [Gemini API Additional Terms, effective 2026-03-23](https://aistudio.google.com/docs/terms)
- **OpenRouter `:free`:** 20 RPM, and 50 requests/day if you have bought fewer than 10 credits (1,000/day with 10 or more). The page does not cover logging or training on free models. — [OpenRouter limits](https://openrouter.ai/docs/api-reference/limits)
- **Anthropic:** no free tier or trial. — [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)

### Inferences
- Classification: **free quota API** = Groq Free/Developer, Gemini free tier, OpenRouter `:free`. **Trial** = Cerebras ($5 / 30 days). **Paid only** = Anthropic, OpenAI, DeepSeek, Groq beyond its quota.
- With an 8K TPM limit and about 2.4–2.6k tokens per request, Groq allows at most about 3 requests per minute per model. That is why rapid turns hit 429. Mitigations: (a) shrink the system prompt to about 1.2k tokens, (b) round-robin across gpt-oss-120b, qwen3.8-27b and gpt-oss-20b (separate per-model buckets), (c) upgrade to paid Groq.
- A child-facing product should not send children's speech to free tiers that allow human review or training (Gemini free). Groq with ZDR enabled is the most privacy-friendly free option found.

### Gaps
- Exact Groq "Free plan" tab values, and whether they differ from the Developer table: UNVERIFIED.
- Exact Gemini free RPM/RPD for gemini-3.8-flash and Flash-Lite: not published on the docs page. Check AI Studio's limits view (UNVERIFIED).
- Cerebras and OpenRouter data-retention policies were not fetched.

## 3. Latency and time to first token (TTFT)

### Takeaway
Groq and Cerebras are the fastest hosts for gpt-oss and Qwen. Artificial Analysis snapshots disagree (Groq gpt-oss-120b low: 1.24 s on one snapshot, about 4.9 s on another that uses 10k-token inputs). The project's own 0.7–2 s with a ~2.4k-token prompt is the most relevant number.

### Cited Findings
- Groq provider page: gpt-oss-120b (low) 1.24 s, gpt-oss-20b (low) 1.34 s and Llama 3.3 70B 1.39 s to first answer token. Other language snapshots show Groq at about 4.90 s, Cerebras 1.64 s and SambaNova 3.97 s for gpt-oss-120b (low) after Artificial Analysis moved to a 10k-input-token workload. The metric includes reasoning ("thinking") time. — [Artificial Analysis: Groq](https://artificialanalysis.ai/providers/groq); [AA gpt-oss-120b (low) providers](https://artificialanalysis.ai/de/models/gpt-oss-120b-low/providers) (secondary snapshot via search summary)
- Official throughput: gpt-oss-20b about 1000 tok/s, gpt-oss-120b about 500 tok/s, qwen3.8-27b about 450 tok/s. — [Groq models](https://console.groq.com/docs/models)
- **First-party (project observations, Dec 2026):** Groq gpt-oss-120b with `reasoning_effort=low` answered in 0.7–2 s. Groq qwen/qwen3.8-27b took 1.6 s and gave a good Egyptian reply. gpt-oss-20b sometimes failed JSON mode (`json_validate_failed`). The Gemini fallback took 4–8 s. Llama 3.3-70b and 3.1-8b were unavailable on the account. Cerebras returned 402. Replies repeated until the prompt said "answer the newest message" and a code-level repeat filter was added. (Source: project team's own testing; not externally verifiable.)

### Inferences
- For a 2 s voice budget, the LLM must finish (not just start) in about 1 s, since STT and TTS take the rest. Short outputs (1–3 sentences, about 60–120 tokens) at 450–1000 tok/s add only 0.1–0.3 s after the first token. TTFT dominates. Keep reasoning at "low" or off, and stream the `reply` field to TTS as soon as it parses.
- The 4–8 s Gemini fallback is incompatible with the 2 s target. It should be the last resort only (and see the ToS issue in section 4).

### Gaps
- No verified TTFT figures for Claude Haiku 5.5, gpt-6-luna, gpt-5.4-nano, gemini-3.8-flash or qwen3.8-27b. Check the live Artificial Analysis pages or measure in-app.

## 4. Safety controls and terms for a children's product

### Takeaway
**Critical:** the Gemini API terms forbid use in apps "directed towards or is likely to be accessed by individuals under the age of 18". That rules Gemini out (free and paid AI Studio API) for a children's robot. Anthropic explicitly allows products for minors, with required safeguards. OpenAI's moderation endpoint is free and can serve as a second filter.

### Cited Findings
- Gemini API: "You must be 18 years of age or older to use the APIs." The Services may not be used as part of an app "that is directed towards or is likely to be accessed by individuals under the age of 18." — [Gemini API Additional Terms](https://aistudio.google.com/docs/terms)
- Anthropic: organizations that let minors use API products must add safeguards (age verification, content moderation/filtering, monitoring and reporting), may use an Anthropic-provided child-safety system prompt, must comply with COPPA and similar laws (documented publicly), and must disclose that the user is talking to an AI. Non-compliance "may lead to the suspension or termination of your account." — [Anthropic: guidelines for organizations serving minors](https://support.claude.com/en/articles/9307344-responsible-use-of-anthropic-s-models-guidelines-for-organizations-serving-minors)
- OpenAI `omni-moderation-latest` is free. — [OpenAI pricing](https://developers.openai.com/api/docs/pricing)
- Groq hosts `openai/gpt-oss-safeguard-20b` and Llama Prompt Guard 2 for classifier-style safety checks. — [Groq models](https://console.groq.com/docs/models)

### Inferences
- Recommended layering: the system prompt holds child-safety rules (plus Anthropic's child-safety prompt if you use Claude). Then output JSON-schema validation. Then a fast moderation pass on the child's input and the model's reply (OpenAI omni-moderation, free, or gpt-oss-safeguard-20b). Then a code-level `parent_alert` trigger list (self-harm, abuse disclosure) that does not depend on the LLM.
- Vertex AI (Google Cloud) has separate terms from AI Studio. Whether they allow under-18 products is UNVERIFIED and must be checked before keeping any Gemini fallback.

### Gaps
- OpenAI's policy on API products directed at minors was not fetched (UNVERIFIED).
- Groq's and DeepSeek's terms on minors were not checked. DeepSeek processes data in the PRC (the privacy concern is noted in the brief, but the DeepSeek privacy policy was not fetched: UNVERIFIED).

## 5. Evidence for Egyptian dialect quality (benchmarks)

### Takeaway
Published dialect benchmarks cover only open models up to 13B. Among those, Nile-Chat-12B (61.9%), gemma-3-12b-it (61.5%) and Fanar-1-9B (58.5%) lead on Egyptian MMLU, and all of them trail their own MSA and English scores. No peer-reviewed benchmark covers the frontier APIs (Claude, GPT, Gemini, gpt-oss, Qwen3.8) on conversational Egyptian, so the project's own tests are the best evidence for those.

### Cited Findings
- **AraDiCE: Benchmarks for Dialectal and Cultural Capabilities in LLMs.** QCRI/HBKU, UNB and AUS; arXiv 2409.11404, Dec 2024; COLING 2025. Method: NLLB-3.3B machine translation of MSA into Egyptian and Levantine, about 45K items post-edited by native speakers, evaluated zero-shot with LM-Eval-Harness. Egyptian sets: ArabicMMLU-Egy (14,459), PIQA-Egy (1,838), OBQA, Winogrande, BoolQ, TruthfulQA, Belebele, plus AraDiCE-Culture (180 questions). Results: MADAR Egyptian→English BLEU is Jais 40.2 / AceGPT 39.8 / Llama-3 26.9, but English→Egyptian is only 1–4 BLEU for all models. Fanar 8.7B was the best on ArabicMMLU-Egy and PIQA-Egy. Llama-3 and Mistral were near random on Egyptian culture. TruthfulQA-Egy was near random. Limitations: translated (Western-framed) data, partial post-editing, models up to 13B only, zero-shot only. — [arXiv 2409.11404v3](https://arxiv.org/html/2409.11404v3); [ACL Anthology COLING 2025](https://aclanthology.org/2025.coling-main.283)
- **DialectalArabicMMLU: Benchmarking Dialectal Capabilities in Arabic and Multilingual Language Models.** Altakrori, Habash, Freihat, Samih, Chirkunov, AbuOdeh, Florian, Lynn, Nakov, Aji (IBM Research, NYUAD, MBZUAI); arXiv 2510.27543, Oct 2025. Method: human translation of MMLU-Redux into 5 dialects (3,135 Egyptian questions), 19 open models of 1–13B. Egyptian accuracy (25% = chance): Nile-Chat-12B 61.9, gemma-3-12b-it 61.5, Falcon-H1-7B 59.1, Fanar-1-9B 58.5, ALLaM-7B 56.6, Mistral-7B 33.9, Qwen3-4B 28.7. Nile-Chat-12B scores 63.8 on MSA and 72.8 on English. Naming the dialect in the prompt lowered accuracy by about 2 points. Limitations: multiple-choice knowledge only (not conversation), no proprietary models. — [arXiv 2510.27543](https://arxiv.org/html/2510.27543v1)
- **"Some Dialects Are More Equal Than Others: Non-Prestigious Arabic Dialectal Bias in LLMs"** (arXiv 2609.23955) uses AraDiCE-ArabicMMLU-EGY and reports performance peaking around 66% (via search snippet only, not read in full). — [arXiv 2609.23955](https://arxiv.org/pdf/2609.23955)
- **Jais 2** (Inception, Cerebras, MBZUAI; released 2025-12-09): open-weight 70B and 8B chat models, 600B Arabic tokens, covers MSA plus 17 dialects including Egyptian, 8,192-token context, claimed state of the art on AraGen (developer claim). — [Cerebras blog](https://cerebras.ai/blog/jais2); [HF Jais-2-8B-Chat](https://huggingface.co/inception42/Jais-2-8B-Chat); [MBZUAI news](https://mbzuai.ac.ae/news/inception-cerebras-and-mbzuai-release-jais-2-the-next-generation-of-the-worlds-leading-arabic-open-weight-llm/)
- **Fanar** (QCRI/HBKU, Qatar): Fanar 2.0 technical report (2026) claims gains in dialectal comprehension. An API is at api.fanar.qa (sign-up or on request), and the open weights Fanar-2-27B-Instruct are Apache-2.0. — [Fanar 2.0 report arXiv 2603.16397](https://arxiv.org/pdf/2603.16397); [HF Fanar-2-27B-Instruct](https://huggingface.co/QCRI/Fanar-2-27B-Instruct/blob/main/README.md); [QCRI Fanar platform](https://qcai.qcri.org/research/fanar-genai-platform)

### Inferences
- Benchmarks measure comprehension (multiple-choice QA), not generating natural Egyptian conversation for children. AraDiCE shows that generating into Egyptian is the weakest skill (BLEU 1–4). Plan a small in-house evaluation: about 50 scripted child utterances, with native Egyptian raters scoring dialect naturalness, simplicity, JSON validity and latency, run on each candidate.
- Gemma 3 12B's strong Egyptian MMLU result suggests the Gemma family is a sound base for a local or offline model.

### Gaps
- No Open Arabic LLM Leaderboard / BALSAM / NADI 2025 numbers were gathered (tool budget). No benchmark covers Claude, GPT-6 or Gemini on Egyptian.
- Mistral Saba (Arabic-focused) availability and quality: UNVERIFIED.

## 6. Local offline fallback on Raspberry Pi 5

### Takeaway
On a Pi 5 (8 GB), 1–4B models at Q4 run at about 3.5–12 tok/s (secondary blogs). A 60-token reply then takes about 5–17 s, so a local LLM is only usable as a degraded offline mode, not as a < 2 s path. Use canned Egyptian phrases with a tiny model, or a small Arabic-capable model such as Gemma 3 1B/4B, Qwen3 small or Jais-2-8B (too large for the Pi).

### Cited Findings
- Gemma 3 4B Q4_K_M runs at about 8–11 tok/s on an 8 GB Pi 5 (Ollama), dropping as context grows. A separate benchmark gives Gemma 3 1B about 10 tok/s and 4B about 3.5 tok/s. — [DEV: Gemma 3 on Pi 5](https://dev.to/kunal_d6a8fea2309e1571ee7/gemma-3-on-a-raspberry-pi-5-i-benchmarked-googles-open-model-on-a-80-computer-2026-3c0e); [kunalganglani.com](https://www.kunalganglani.com/blog/gemma-3-raspberry-pi-5-benchmark.md) (secondary, blog-quality; figures conflict)
- Gemma 4 E2B at Q4_0 under llama.cpp on a Pi 5 decodes in the single digits of tok/s, and LiteRT-LM is faster than llama.cpp. — [Raspberry Pi news: LiteRT and Gemma](https://raspberrypi.com/news/mastering-edge-ai-on-raspberry-pi-with-litert-and-gemma)
- Qwen3-30B-A3B reaches about 15 tok/s only on a 4× Pi 5 cluster (distributed-llama), not on a single board. — [LinuxGizmos](https://linuxgizmos.com/raspberry-pi-5-cluster-runs-qwen3-30b-a3b-at-15-tokens-s-on-cpu/)
- An academic evaluation of LLM inference on single-board computers exists (not read in full). — [arXiv 2511.07425](https://arxiv.org/html/2511.07425v1)

### Inferences
- Prefill of a 2.5k-token system prompt on a Pi 5 CPU will itself take many seconds. Use a very short offline prompt (about 300 tokens) and a cached KV/prompt state.
- Best local candidate: Gemma 3 4B (or the Gemma 4 E2B variant via LiteRT), given gemma-3-12b's strong Egyptian score in the family. Validate Egyptian quality at small sizes yourself. Running on the Windows host PC (Ollama) instead of the Pi is far more practical.

### Gaps
- No primary llama-bench numbers for Arabic-capable models (Qwen3-1.7B/4B, Jais-2-8B, Fanar) on a single Pi 5. Run `llama-bench` locally.

## 7. Architecture recommendation and best-in-class picks

### Takeaway
Use **primary + fast fallback + local emergency**, with task-specific helpers. Drop Gemini from the child-facing chain (ToS), drop Cerebras (expired trial), and remove Anthropic from the front of the chain until a key exists. That avoids wasted failing calls on every turn.

### Cited Findings (supporting facts, from the sections above)
- Gemini bans under-18 apps — [Gemini terms](https://aistudio.google.com/docs/terms). Cerebras is a $5 / 30-day trial only — [Cerebras](https://inference-docs.cerebras.ai/support/rate-limits). Groq allows 8K TPM per model — [Groq](https://console.groq.com/docs/rate-limits). Anthropic explicitly supports products for minors — [Anthropic minors](https://support.claude.com/en/articles/9307344-responsible-use-of-anthropic-s-models-guidelines-for-organizations-serving-minors).

### Inferences (recommendations)
- **Best premium:** Claude Haiku 5.5 as the main conversation engine. It is the cheapest premium model found ($0.10/$0.50 plus a cheap cache), has a documented minors policy and a child-safety prompt, and supports tool calling and structured output. Escalate to Claude Sonnet 5.5 ($2/$10) for parent reports and memory summarization. Alternative: OpenAI gpt-6-luna or gpt-5.4-nano with the free moderation endpoint. (Egyptian quality and TTFT of these exact models are UNVERIFIED and must be measured.)
- **Best free-tier API (quota-based):** Groq, with `qwen/qwen3.8-27b` (best Egyptian reply in project tests, 1.6 s; note it is a preview model) and `openai/gpt-oss-120b` (low reasoning, 0.7–2 s) as separate quota buckets. Enable ZDR. Avoid gpt-oss-20b for JSON mode. OpenRouter `:free` (20 RPM / 50 RPD) is only a thin backup.
- **Best self-hosted / open:** for cloud self-hosting or a PC, Qwen3.8-27B or Fanar-2-27B-Instruct (Apache-2.0) or Jais-2-8B. On the Pi 5 itself, Gemma 3 4B / Gemma 4 E2B as an offline mode with scripted fallbacks.
- **Proposed chain:** `groq:qwen3.8-27b → groq:gpt-oss-120b(low) → [claude-haiku-5.5 once a key exists, possibly promoted to primary] → openrouter:free → ollama(local)`. Remove gemini (ToS) and cerebras (402) from the child path. Run safety moderation and memory extraction ("remember") as separate cheap or asynchronous calls so they do not add to the reply latency.
- Keep the "answer the newest message" prompt rule and the code-level repeat filter. Also validate the JSON schema and retry once on the next provider when it fails.

### Gaps
- No head-to-head Egyptian conversation test of Haiku 5.5 vs gpt-6-luna vs qwen3.8-27b. This is the most important missing evidence and should be done in-app (the project already has a test lab, `ui/test_lab.py`).
