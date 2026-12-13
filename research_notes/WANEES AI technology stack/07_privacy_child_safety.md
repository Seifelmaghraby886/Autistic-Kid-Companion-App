# Privacy, data protection and child safety for WANEES/ARIA

Scope: a home companion robot for autistic children (built in Egypt, possibly sold later). It sends child speech (STT), conversation text (LLM) and text to TTS to cloud APIs, keeps per-child memory in local SQLite, and uses an on-device camera for face presence and expression signals.
Research date: 2026-12-12. **This is not legal advice.** Items marked LAWYER need confirmation by counsel. Items marked UNVERIFIED could not be confirmed from a primary source in this session.

---

## 1. Provider terms relevant to children's data

### Takeaway
Two candidate services bar under-18 users outright. Google's Gemini API Additional Terms exclude API clients "directed towards or likely to be accessed by" under-18s, and ElevenLabs' Terms of Use say under-18s "may not use our Services". That makes both a contractual problem for a children's robot, whatever the tier. Anthropic explicitly allows organisations to serve minors if they add safeguards. OpenAI, Groq, Azure Speech and Google Cloud STT have the cleanest defaults (no training on API data, short or no retention, ZDR or no-logging options). The Gemini free tier is the worst fit: prompts may be used to improve products and read by human reviewers.

### Cited Findings

**Google Gemini API / AI Studio** (terms page effective 23 March 2026; ai.google.dev/gemini-api/terms now redirects to aistudio.google.com/docs/terms)
- Age: "You must be 18 years of age or older to use the APIs". The terms also exclude using the API in an API client "directed towards or likely to be accessed by individuals under the age of 18". — [Gemini API Additional Terms](https://aistudio.google.com/docs/terms)
- Unpaid Services: Google uses submitted content and responses "to provide, improve," its products. "human reviewers may read, annotate, and process your API input and output". Also: "Do not submit sensitive, confidential, or personal information to the Unpaid Services." — [Gemini API Additional Terms](https://aistudio.google.com/docs/terms)
- Paid Services: Google says it "doesn't use your prompts" or responses to improve products and processes them under its Data Processing Addendum. It does log prompts and responses "for a limited period of time, solely for detecting and preventing violations" of policy. — [Gemini API Additional Terms](https://aistudio.google.com/docs/terms)
- EEA/Switzerland/UK: the paid-service data terms apply to all use, including unpaid quota. API clients offered to users in those regions must use Paid Services only. — [Gemini API Additional Terms](https://aistudio.google.com/docs/terms)
- The exact retention period for paid-tier abuse logs was not given in the fetched text (UNVERIFIED; commonly cited as 55 days, not confirmed here).

**Google Cloud Speech-to-Text / Text-to-Speech**
- STT logging is off by default and opt-in: Cloud STT "does not log customer audio data or transcripts unless you enable the data logging program". Opting in gives discounted pricing in exchange for Google using the data to improve the service. — [Google Cloud STT data logging](https://cloud.google.com/speech-to-text/docs/data-logging)
- Cloud TTS data handling was not checked in this session (UNVERIFIED).

**Anthropic API**
- No training by default on commercial/API data: "We will not use your chats or coding sessions to train our models, unless you choose to participate" (opt-in Development Partner Program). Explicit feedback or an explicit opt-in are the exceptions. For commercial customers the customer is the controller. — [Anthropic Privacy Center](https://privacy.claude.com/en/articles/7996885-how-do-you-use-personal-data-in-model-training)
- Minors: serving minors through the API is permitted, with conditions (page updated 16 March 2026):
  - organisations "should implement additional safety features", e.g. age verification, content moderation and monitoring/reporting
  - use Anthropic's child-safety system prompt
  - comply with COPPA and similar laws, and state that compliance publicly
  - "must disclose to their users that they are interacting with an AI system rather than a human"
  - Anthropic may audit, and high violation rates can lead to suspension.
  — [Anthropic: Guidelines for organizations serving minors](https://support.claude.com/en/articles/9307344-responsible-use-of-anthropic-s-models-guidelines-for-organizations-serving-minors)
- API retention period (the commonly cited 30 days) and ZDR availability were not re-verified in this session (UNVERIFIED; check anthropic.com/legal/commercial-terms and the privacy center).

**OpenAI API**
- Training: "data sent to the OpenAI API is not used to train or improve OpenAI models" unless you opt in. — [OpenAI: Your data](https://developers.openai.com/api/docs/guides/your-data)
- Abuse-monitoring logs "retained for up to 30 days". Zero Data Retention is "subject to prior approval by OpenAI". — [OpenAI: Your data](https://developers.openai.com/api/docs/guides/your-data)
- Endpoint behaviour:
  - Chat Completions, Responses and Moderations keep no (or only temporary) application state.
  - Conversations, Threads, Files, Vector Stores and Audio voices are stored until you delete them.
  - Transcriptions have no abuse-monitoring retention and are ZDR-eligible. Speech (TTS) has 30-day abuse retention.
  - Chat Completions audio output is kept up to 24 h.
  — [OpenAI: Your data](https://developers.openai.com/api/docs/guides/your-data)
- OpenAI usage-policy text on under-13s / under-18s was not re-fetched in this session (UNVERIFIED; historically the API terms require users to be 13+ with parental permission under 18 — confirm at openai.com/policies).

**Groq**
- Official docs: by default Groq does not retain customer data for inference requests. Inputs/outputs may be logged for up to 30 days only for reliability troubleshooting or suspected abuse. All customers can enable Zero Data Retention in Data Controls. — [Groq: Your Data](https://console.groq.com/docs/your-data)
- No training on customer data per Groq's community statement (secondary). Some third-party posts contradict the ZDR availability, but the official docs take precedence. — [Groq community](https://community.groq.com/t/data-privacy/402)

**OpenRouter**
- OpenRouter itself keeps no prompts unless you opt in to prompt logging. Downstream providers have their own policies, and some "may train on it if marked". Setting `zdr: true` restricts routing to ZDR endpoints, globally or per request. — [OpenRouter privacy & logging](https://openrouter.ai/docs/guides/features/privacy-and-logging); [OpenRouter ZDR](https://openrouter.ai/docs/guides/privacy/zero-data-retention)
- The ZDR list "does not constitute OpenRouter's guarantee of AI Model Provider compliance". ZDR also covers inference only; logs, tools and plugins need separate controls. — [OpenRouter ZDR](https://openrouter.ai/docs/guides/privacy/zero-data-retention)

**ElevenLabs** (Terms of Use updated 9 October 2026)
- Age: "If you are under 18 years of age (or the age of legal majority where you live), you may not use our Services." — [ElevenLabs Terms](https://elevenlabs.io/terms-of-use)
- Training by default: s.4(d) licenses Content "to improve the Services, and to develop new services and products". Opt-out is under the account's "Data use" menu, and it is not retroactive. — [ElevenLabs Terms](https://elevenlabs.io/terms-of-use)
- Zero Retention Mode is Enterprise only and API only, enabled per request with `enable_logging=false`. Most request/response data is then deleted on completion. — [ElevenLabs Zero Retention Mode](https://elevenlabs.io/docs/developers/resources/zero-retention-mode)
- Note: in a robot, the account holder (developer/parent) is the "user", but the speaker is a child. Whether that satisfies the under-18 clause is a contract question (LAWYER / ask ElevenLabs).

**Microsoft Azure AI Speech**
- Real-time STT: audio is processed in server memory and "no data is stored at rest". In-transit data is encrypted. Microsoft does not use customer data to improve Speech models. — [Azure STT data privacy](https://learn.microsoft.com/legal/cognitive-services/speech-service/speech-to-text/data-privacy-security)
- If endpoint logging is disabled and no customizations are used, no customer data is stored. If audio logging is enabled, audio and results are stored. — [Azure Speech encryption at rest](https://learn.microsoft.com/azure/ai-services/speech-service/speech-encryption-of-data-at-rest)
- TTS: [Azure TTS data privacy](https://learn.microsoft.com/en-us/legal/cognitive-services/speech-service/text-to-speech/data-privacy-security) (not read in detail).

**Amazon Transcribe / Polly**
- Content may be used to improve the service by default (opt-out model). You opt out through an AWS Organizations AI-services opt-out policy. On opt-out, the service deletes historical content previously shared. — [Amazon Transcribe opt-out](https://docs.aws.amazon.com/transcribe/latest/dg/opt-out.html); [AWS Organizations AI opt-out policies](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_ai-opt-out.html)
- Polly status was not confirmed (UNVERIFIED).

**DeepSeek**
- DeepSeek's privacy policy has stated that it stores collected information "in secure servers located in the People's Republic of China". — [DeepSeek Privacy Policy](https://cdn.deepseek.com/policies/en-US/deepseek-privacy-policy.html)
- Whether the current (Feb 2026) text still says this for API traffic is UNVERIFIED. Secondary sources say it does.
- Wiz found a public, unauthenticated DeepSeek database with chat logs and API keys in 2025. — [Tom's Hardware](https://www.tomshardware.com/tech-industry/artificial-intelligence/chinese-made-deepseek-ai-model-collects-extensive-user-data-stores-it-on-china-based-servers)

**Cerebras, Alibaba Cloud (Qwen/DashScope)**
- Not researched in this session (tool budget). UNVERIFIED. Check cerebras.ai privacy/terms and Alibaba Cloud Model Studio data-privacy pages before use.

### Inferences
- **Gemini.** The Gemini API terms' under-18 clause appears to cover the whole API client, not just the free tier. On the plain text, a robot for children cannot use Gemini (free or paid) without Google's agreement or a different contract, such as Vertex AI under Google Cloud terms (Vertex terms on minors UNVERIFIED). The free tier is additionally unsuitable because of product-improvement use and human review. LAWYER.
- **ElevenLabs.** The same problem applies, plus default training. If kept at all, ElevenLabs should only synthesise fixed, pre-recorded phrases that contain no child data (the project already does this for fixed phrases). Never send child speech to ElevenLabs STT.
- **Best-fit candidates for child-data paths:**
  - Anthropic (explicit minors policy)
  - OpenAI (no training; Transcriptions with no retention)
  - Azure Speech real-time with logging off
  - Google Cloud STT with data logging off
  - Groq with ZDR on
- **Avoid:** DeepSeek (PRC storage, Egypt PDPL transfer licensing) and OpenRouter unless `zdr` is forced.

### Gaps
- Exact current text of the Anthropic Commercial Terms on retention/ZDR, and OpenAI usage-policy age wording, were not re-fetched.
- Cerebras, Alibaba Cloud and Polly policies were not checked.
- Whether Google offers any route (e.g. Vertex AI) that permits child-directed apps is unconfirmed.

---

## 2. Legal and ethical framework

### Takeaway
In Egypt, PDPL 151/2020 is now enforceable: its Executive Regulations were issued 1 Nov 2025, with roughly a one-year grace period ending around 1 Nov 2026. It treats children's data and health data as sensitive, needs guardian consent, and makes cloud transfers abroad subject to a PDPC licence. That bites directly on sending a child's audio to US APIs. If sold in the EU, the UK or to US children, GDPR (Art. 8, 9, 35), the AI Act (Art. 5(1)(b), Art. 50, emotion-recognition rules), COPPA (amended, in force 22 Apr 2026) and the UK Children's Code apply. Any diagnostic or therapeutic claim risks medical-device status.

### Cited Findings

**Egypt — PDPL Law No. 151 of 2020 and Executive Regulations**
- Executive Regulations were issued by Ministerial Decision No. 816/2025, formally on 1 Nov 2025 but published 25 Dec 2025. — [CMS](https://cms.law/en/are/legal-updates/egypt-s-pdpl-executive-regulations-issued-one-year-compliance-countdown-begins)
- Sources disagree on the decree number (816 vs 81 of 2025). — [search summary incl. Clyde & Co](https://www.clydeco.com/en/insights/2026/01/egypt-regulatory-update-on-data-privacy)
- Compliance: a one-year grace period, so enforcement is expected from about 1 Nov 2026. — [CMS](https://cms.law/en/are/legal-updates/egypt-s-pdpl-executive-regulations-issued-one-year-compliance-countdown-begins); [A&O Shearman](https://www.aoshearman.com/en/insights/ao-shearman-on-data/egypt-personal-data-protection-law-grace-period-ends-and-full-compliance-is-required)
- Children's data falls within sensitive personal data and requires parental/guardian consent, with written-form requirements. — [CMS](https://cms.law/en/are/legal-updates/egypt-s-pdpl-executive-regulations-issued-one-year-compliance-countdown-begins); [Latham & Watkins comparison](https://www.lw.com/en/offices/admin/upload/SiteAttachments/Egypts-Personal-Data-Protection-Regime-vs-the-GDPR-A-Comparison.pdf)
- Age threshold for the guardian-consent rule: secondary sources say under 15 in some places and "legal guardian" in others. UNVERIFIED; check the Arabic gazette text.
- Under the PDPL, sensitive data includes health and biometric data (per the statute's definitions as summarised in law-firm comparisons). Processing needs explicit written consent and a PDPC permit/licence. — [Latham & Watkins](https://www.lw.com/en/offices/admin/upload/SiteAttachments/Egypts-Personal-Data-Protection-Regime-vs-the-GDPR-A-Comparison.pdf); [DLA Piper Egypt](https://www.dlapiperdataprotection.com/guide.pdf?c=EG)
- Exact article wording UNVERIFIED in this session.
- Cross-border transfers, including to cloud environments, require a licensing/authorisation regime. The recipient's protection must be "not lower" than Egypt's. Applications must state destination, storage locations, security, data categories/volumes and retention. — [CMS](https://cms.law/en/are/legal-updates/egypt-s-pdpl-executive-regulations-issued-one-year-compliance-countdown-begins); [Legal500](https://www.legal500.com/guides/hot-topic/strategic-challenges-and-opportunities-in-cross-border-data-transfers-under-egypts-personal-data-protection-regime)
- DPO appointment is mandatory for legal entities. Controller/processor licences are typically valid for 3 years, and PDPC review takes 90 working days. — [CMS](https://cms.law/en/are/legal-updates/egypt-s-pdpl-executive-regulations-issued-one-year-compliance-countdown-begins)
- The law excludes personal data processed by individuals for personal use (secondary summaries). A student prototype tested only by the team's own families may sit in a grey zone. LAWYER.

**EU GDPR** (Regulation 2016/679)
- **Art. 8:** where an information-society service is offered directly to a child, consent is valid only from age 16 (Member States may lower this to 13). Below that age, consent must come from the holder of parental responsibility, and the controller must make reasonable efforts to verify it. — [GDPR on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj)
- **Art. 9:** health data and biometric data processed to uniquely identify a person are special categories. Processing is prohibited unless an exception applies, e.g. explicit consent. An autism diagnosis is health data. — [GDPR on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj)
- **Art. 35:** a DPIA is required for high-risk processing. Large-scale special-category data and vulnerable data subjects (children) are standard DPIA triggers under EDPB guidance. — [GDPR on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj)
- Face *presence* detection without identification is generally not "biometric data for unique identification". Face *recognition* of a specific child would be. (Inference based on the Art. 4(14)/9 wording; LAWYER.)

**EU AI Act** (Regulation 2024/1689)
- **Art. 5(1)(f)** prohibits emotion inference from biometric data in workplaces and education institutions, except for medical or safety reasons. Emotion recognition outside those settings is generally high-risk under Annex III(1)(c), not prohibited. — [FPF analysis](https://fpf.org/blog/red-lines-under-eu-ai-act-unpacking-the-prohibition-of-emotion-recognition-in-the-workplace-and-education-institutions/); [AI Act Service Desk, Art. 5](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-5)
- **Art. 5(1)(b)** (from the Act text) prohibits AI that exploits vulnerabilities due to age or disability in a way that materially distorts behaviour and causes significant harm. This is directly relevant to an autistic-child companion's persuasion and engagement design. — [AI Act Service Desk, Art. 5](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-5)
- **Art. 50(1)** (Act text): providers must ensure AI systems interacting with people inform them that they are interacting with an AI, unless that is obvious. **Art. 50(3)**: deployers of emotion-recognition systems must inform exposed persons. Art. 50 applies from 2 Aug 2026. — [AI Act on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2024/1689/oj)
- Not verified this session: whether the 2025–26 "digital omnibus" proposals moved these dates. UNVERIFIED.
- A home robot is not an "education institution", so 5(1)(f) likely does not apply at home. It may apply if the robot is used in schools or therapy centres. Expression-based emotion inference at home would likely be Annex III high-risk, unless it falls outside "emotion recognition system", for example if it only detects facial expressions without inferring emotions (Commission guidelines distinguish these). LAWYER.

**US COPPA** (16 CFR Part 312, amended)
- Final amended rule published 22 Apr 2025, effective 23 Jun 2025, compliance by 22 Apr 2026 (with listed exceptions). — [Federal Register](https://www.federalregister.gov/documents/2025/04/22/2025-05904/childrens-online-privacy-protection-rule)
- Key changes:
  - separate verifiable parental consent before disclosing children's data to third parties (e.g. targeted ads)
  - retain data only as long as necessary, with no indefinite retention
  - biometric identifiers added to "personal information"
  — [FTC press release](https://www.ftc.gov/news-events/news/press-releases/2025/01/ftc-finalizes-changes-childrens-privacy-rule-limiting-companies-ability-monetize-kids-data)
- A written information security program and a written retention policy are required. — [Hunton](https://www.hunton.com/privacy-and-cybersecurity-law-blog/coppa-rule-amendment-compliance-deadline-approaches); [Davis Polk](https://www.davispolk.com/insights/client-update/ftc-prioritizes-coppa-enforcement-new-compliance-obligations-take-effect)
- Audio-file exception: the 2019 FTC enforcement policy allowed collecting a child's voice without consent only when used solely as a replacement for written words (e.g. a search query) and deleted immediately after. Whether the 2025 rule codified it is UNVERIFIED in this session. Even if it did, ARIA's per-child memory of conversation content would fall outside it. — [Federal Register final rule](https://www.federalregister.gov/documents/2025/04/22/2025-05904/childrens-online-privacy-protection-rule)

**UK Age Appropriate Design Code (Children's Code)**
- The ICO's 15 standards cover services likely to be accessed by under-18s. They include: best interests of the child, DPIA, high privacy by default, data minimisation, geolocation off by default, parental controls transparent to the child, no nudge techniques, and connected toys and devices. — [ICO Children's Code](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/childrens-information/childrens-code-guidance-and-resources/)
- This list is from known Code content; the page was not fetched this session.

**Medical-device boundary**
- Under EU MDR 2017/745 Art. 2(1), software intended by the manufacturer for diagnosis, prevention, monitoring, prediction, prognosis, treatment or alleviation of disease or disability is a medical device. — [MDR on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2017/745/oj)
- The US FDA applies a similar intended-use test. Its Digital Health Policy Navigator distinguishes general wellness products. — [FDA General Wellness guidance](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/general-wellness-policy-low-risk-devices)
- Egypt's EDA regulates medical devices, but SaMD rules were not researched (UNVERIFIED).
- The project's OutputSafetyFilter already replaces replies containing "diagnos/disorder/treatment/medic", which aligns with avoiding medical claims (local code: `ai/safety_filter.py`).

### Inferences
- **Egypt is the binding regime now.** A commercial WANEES that sends Egyptian children's audio/text to US cloud APIs will likely need:
  - a PDPC licence as controller
  - a cross-border transfer licence
  - written guardian consent
  - a DPO
  For the graduation project, document a DPIA-style analysis and use only consenting team families' data.
- **Marketing language matters for medical-device status.** Phrases like "supports social-communication practice" or "companion" are wellness/education. "Therapy", "reduces meltdowns" and "detects autism traits" are medical claims.
- **Expression signals.** Keep facial-expression signals as non-emotional "expression cues" used only locally for the robot's own response pacing. Do not label or store them as the child's "emotions", and never show them to parents as an emotional diagnosis. This reduces AI Act and Art. 9 exposure.

### Gaps
- Primary Arabic text of PDPL Art. 1 (definitions), Art. 12 (sensitive data) and Arts. 14–16 (transfers) was not fetched. The exact child age threshold and the article numbers are UNVERIFIED.
- AI Act omnibus timeline changes are unverified.
- Whether the COPPA audio exception was codified in 2025 is unverified.

---

## 3. Technical safeguards and current practice in the codebase

### Takeaway
The codebase already does several things right: keys are kept out of git, there is a safety filter with Arabic triggers and parent alerts, a memory retention setting, and a block on medical wording. However, the privacy defaults contradict their own comment (mic, camera and cloud AI default ON), the parent PIN is an unsalted SHA-256 hash, and parent alerts are matched against the robot's reply rather than clearly against the child's words. Fix those, then add the design rules below.

### Cited Findings — current practice (read-only review)
- **API keys.** `core/secrets.py` keeps API keys in a git-ignored `.env`. `strip_secrets()` moves any key typed in the UI out of the committed `app_config.json`. `.gitignore` lists `.env` and `.env.*` (local code). `.env` was not opened.
- **Privacy defaults** (`database/db_manager.py` ~L765–770): the comment says "a parent must switch these on; nothing listens/watches before". Yet the defaults are:
  - `microphone_enabled: True`
  - `hands_free_listening: True`
  - `camera_enabled: True`
  - `cloud_ai_enabled: True`
  - `remember_conversations: True`, with `memory_retention_days: 30`
  
  `emotion_observation` and `cloud_vision_enabled` default False. The code contradicts the comment, and it is not privacy-by-default (UK AADC standard "default settings"; GDPR Art. 25).
- **Parent PIN.** `hash_pin()` is `hashlib.sha256(pin.encode()).hexdigest()`, unsalted (`db_manager.py` L90–91). A 4–6 digit PIN space can be brute-forced instantly from the DB file.
- **Safety filter** (`ai/safety_filter.py`):
  - `InputSafetyFilter.is_blocked()` returns only a bool for self-harm/abuse triggers (EN + Egyptian Arabic).
  - `OutputSafetyFilter.check()` sets `parent_alert` by scanning the *reply* text for triggers like "hits me" / "بيضربني".
  - Whether the input path also raises `parent_alert` was not traced through the callers. It appears child disclosures may only alert parents if the LLM echoes them. Needs a check.
- **Secret storage on Windows.** Python `keyring` uses Windows Credential Manager (DPAPI) and is a better store than a plaintext `.env` on a shipped device. — [keyring docs](https://pypi.org/project/keyring/)
- **Encryption at rest.** SQLCipher provides transparent AES-256 encryption of SQLite files. — [Zetetic SQLCipher](https://www.zetetic.net/sqlcipher/)
- **Content filters:**
  - The OpenAI Moderation endpoint has no application state and is free. — [OpenAI: Your data](https://developers.openai.com/api/docs/guides/your-data)
  - Anthropic expects content moderation plus its child-safety prompt. — [Anthropic minors guidelines](https://support.claude.com/en/articles/9307344-responsible-use-of-anthropic-s-models-guidelines-for-organizations-serving-minors)
  - Gemini safety settings and Llama Guard were not re-verified this session (UNVERIFIED for specifics).
- **Audio minimisation options:**
  - Azure real-time STT stores nothing at rest with logging off. — [Azure STT privacy](https://learn.microsoft.com/legal/cognitive-services/speech-service/speech-to-text/data-privacy-security)
  - OpenAI Transcriptions have no abuse-retention. — [OpenAI](https://developers.openai.com/api/docs/guides/your-data)
  - Google Cloud STT does not log unless you opt in. — [Google](https://cloud.google.com/speech-to-text/docs/data-logging)

### Inferences — concrete design rules for WANEES
1. **Off until the parent turns it on.** Default `microphone_enabled`, `hands_free_listening`, `camera_enabled`, `cloud_ai_enabled` and `remember_conversations` to False. Turn them on only after a guardian consent screen. The screen explains which data goes to which named provider and country, keeps a timestamped consent record, and lets the parent withdraw consent.
2. **Camera frames never leave the device.** Do face presence and expression cues locally, keep frames in memory only, and store no images or embeddings. Keep `cloud_vision_enabled` False and remove it for child profiles. Call the output "expression cues", not "emotions". No face recognition of the child unless separately consented.
3. **Audio.** Upload only VAD-gated utterance clips, over TLS, to an STT provider with logging off or ZDR. Never write raw audio to disk, and drop buffers after transcription. Prefer local or on-device STT where quality allows.
4. **Provider allow-list for child data.** Use only providers whose terms permit minors or are silent and give no-training plus short/zero retention: Anthropic (with its minors guidelines), OpenAI (ZDR if approved), Azure Speech, Google Cloud STT, Groq (ZDR on).
   - Do not use the Gemini API or ElevenLabs on child-data paths, because their terms bar under-18s.
   - Use ElevenLabs only for pre-rendered fixed phrases.
   - Never use DeepSeek, any free tier, or OpenRouter without `zdr: true`.
5. **Strip identifiers before the LLM.** Send a pseudonym instead of the child's real name. Send no diagnosis text, address or school, and send only the minimum memory snippets per turn.
6. **Keys.** For the prototype, `.env` plus `keyring` is acceptable. Commercially, robots should call a small backend proxy that holds the provider keys, enforces quotas and the provider allow-list, and strips PII. Each device gets a revocable device token, so no master keys sit on devices.
7. **Encryption at rest.** Use SQLCipher (or an encrypted volume) for the per-child DB, with the key in the OS keyring. Hash the PIN with a salted KDF (scrypt/PBKDF2/argon2) and add lockout after N failures.
8. **Parental controls.** Parents need to be able to:
   - view all stored memories and summaries
   - delete one item, a day, or everything
   - export data (JSON)
   - set retention (keep 30 days or less as the default, auto-purge on schedule)
   - turn the mic and camera off with a hardware or visible indicator
   
   Deleting a child profile must cascade to all tables.
9. **Logging hygiene.** No transcripts, audio or API keys in logs or crash reports. The dev console should redact. Rotate and expire local logs.
10. **Safety and escalation.**
    - Run input-side detection on the child's words, not only on the reply, and raise `parent_alert`.
    - Layer a provider moderation model on top of the keyword lists.
    - Use the Anthropic child-safety system prompt if using Claude.
    - Always disclose "I'm a robot/AI" (Anthropic requirement; AI Act Art. 50).
    - Tell parents plainly that the robot is not a safeguarding service, cannot detect abuse reliably, and that emergencies need human action and local hotlines (Egypt Child Helpline 16000, verify the number).
11. **No medical claims.** No diagnosis, treatment or therapy language in the product, marketing or parent reports. Keep the existing output filter. Present parent summaries as observations, not clinical assessments.
12. **Paperwork.** Write a DPIA, a data map (what goes to which provider and country), a retention schedule and a written information-security policy. These serve PDPL, GDPR Art. 35 and COPPA together. Before any commercial launch, get Egyptian counsel for PDPC licensing and cross-border transfer permits.

### Gaps
- Gemini safety-settings and Llama Guard documentation were not fetched.
- The camera pipeline code (whether frames are ever written or uploaded) and the speech pipeline storage (temporary wav files?) were not inspected in this pass. Grep `speech/` and `vision/` for `.wav` writes and upload calls.
- The Egypt child helpline number is UNVERIFIED.
