# Provider terms for a child-facing product (Wanees: home companion robot for autistic children, users under 13 and 13-17, sold/operated by the developer, parent sets it up)

Research date: 2026-12-12. All quotes come from the live pages fetched on that date. NOT LEGAL ADVICE: every verdict below should be checked by a lawyer, especially the Google, ElevenLabs and Microsoft emotion-inference items.

Verdict key: ALLOWED / ALLOWED WITH CONDITIONS / NOT ALLOWED / UNCLEAR / UNVERIFIED.

## Summary table

| Provider / product | Verdict for a product used by under-18s | Key clause |
|---|---|---|
| Gemini API (AI Studio / Developer API), free AND paid | NOT ALLOWED | "directed towards or is likely to be accessed by individuals under the age of 18" (effective 2026-03-23) |
| Google Cloud: Vertex AI Gemini and other "Generative AI Services" | NOT ALLOWED | Service Specific Terms s.20(d), the same under-18 wording, no exceptions (last modified 2026-04-02) |
| Google Cloud TTS incl. Gemini-TTS; Chirp 3 HD; Cloud STT/Chirp | Gemini-TTS: very likely NOT ALLOWED. Classic TTS/STT: UNCLEAR | It depends on whether the service is listed as a "Generative AI Service" at cloud.google.com/terms/services, which could not be loaded |
| ElevenLabs (self-serve ToU / API) | NOT ALLOWED (as written; ask a lawyer) | "If you are under 18 years of age ... you may not use our Services" (2026-10-09) |
| ElevenLabs OEM Terms | UNCLEAR, probably not a route | No age clause, but End Users must be business entities using it for internal operations (2025-02-28) |
| OpenAI API | ALLOWED WITH CONDITIONS | Services Agreement s.3.3(c): no minors "without consent from their parent or guardian", plus Under-18 API Guidance (ZDR for under-13) |
| Anthropic API | ALLOWED WITH CONDITIONS | Guidelines for organizations serving minors (2026-03-16) |
| Microsoft Azure AI Speech / Azure OpenAI | ALLOWED WITH CONDITIONS (no age ban found), but read the emotion-inference ban | Code of Conduct v4.0 (2026-05-01) bans inferring emotion from speech and exploiting age vulnerabilities |
| Groq (GroqCloud) | ALLOWED WITH CONDITIONS | s.6.3: the customer is responsible for apps "directed towards or ... likely to be accessed by" minors (2026-06-22) |
| OpenRouter | ALLOWED WITH CONDITIONS, inherits upstream model terms | Account holder must be 18+. Customer is "solely responsible" for upstream Model Terms (2026-08-31), so Gemini via OpenRouter still carries Google's ban |
| Deepgram | UNCLEAR / LEANS ALLOWED (account holder 18+) | Only an eligibility clause (2026-08-06) |
| Speechmatics | UNCLEAR / LEANS ALLOWED | No age clause found in the main ToS |
| AWS (Polly, Transcribe, Bedrock, Lex) | ALLOWED WITH CONDITIONS (partly verified) | Only Lex has a COPPA flag (s.50.4). Polly/Transcribe sections were not fully read |
| Lahajati.ai | UNCLEAR (silent) | No age clause (2026-04-20, Arabic text) |
| Fanar API | UNVERIFIED | Terms page could not be loaded |

---

## 1. Google: Gemini API, Vertex AI, Cloud TTS/STT

### Takeaway
Google bans under-18-directed or likely-accessed products both in the Gemini API terms and in the Google Cloud Service Specific Terms that cover "Generative AI Services", Vertex AI Gemini included. Moving from AI Studio to Vertex AI does NOT fix the problem. Gemini-TTS is offered through Cloud Text-to-Speech with ar-EG at GA, but it is very likely covered by the same ban. Classic (non-generative) Cloud TTS/STT may fall outside it, but that could not be confirmed.

### Cited Findings
- Gemini API Additional Terms: "You must be 18 years of age or older to use the APIs" and you will not use the Services in a service "that is directed towards or is likely to be accessed by individuals under the age of 18." Effective March 23, 2026. The clause makes no paid/unpaid distinction, so it applies to the paid tier too. The page does not mention Vertex AI or education. ai.google.dev/gemini-api/terms now redirects there. — [Gemini API Additional Terms](https://aistudio.google.com/docs/terms)
- Google Cloud Service Specific Terms, Generative AI Services s.20(d) "Age Restrictions": "Customer will not, and will not allow End Users to, use a Generative AI Service as part of a website, Customer Application, or other online service that is directed towards or is likely to be accessed by individuals under the age of 18." No carve-outs. The healthcare carve-out in 20(e) does not apply to age. s.20(f) allows immediate suspension or termination for a suspected violation. s.20(g) treats it as a "Use Restriction". The page was last modified April 2, 2026, and the section was renumbered from 19(d) on Feb 18, 2026. — [GCP Service Specific Terms](https://cloud.google.com/terms/service-terms)
- "Generative AI Services" are defined by reference: "Generative AI Services (as described at https://cloud.google.com/terms/services)". — [GCP Service Specific Terms](https://cloud.google.com/terms/service-terms)
- The Partner/reseller modification keeps the same restriction ("restrictions contained in subsections (d) and (e)"), so buying through a reseller does not remove it. — [GCP Service Specific Terms](https://cloud.google.com/terms/service-terms)
- No COPPA or child-directed clause was found in the General Service Terms, and no Speech-to-Text or Text-to-Speech section in the portion read. — [GCP Service Specific Terms](https://cloud.google.com/terms/service-terms)
- Gemini-TTS "is available through two APIs" (Cloud Text-to-Speech and Vertex AI). Models: gemini-2.5-flash-tts, gemini-2.5-pro-tts, gemini-2.5-flash-lite-preview-tts (Preview), gemini-3.1-flash-tts-preview (Preview). Arabic (Egypt) ar-EG is listed as GA. Newer Gemini 3.8 Flash TTS models "aren't available through the Cloud Text-to-Speech API." — [Cloud TTS Gemini-TTS docs](https://docs.cloud.google.com/text-to-speech/docs/gemini-tts)

### Inferences
- Gemini (LLM) on Vertex AI is NOT a workaround: the Cloud ban is word-for-word the same as the Gemini API ban.
- Gemini-TTS is a Gemini generative model, so it is very likely a "Generative AI Service" and banned for this product, even when called through the Cloud TTS API.
- Classic Cloud TTS voices (WaveNet, Neural2, Standard), Chirp 3 HD, and Cloud STT/Chirp may or may not be listed as Generative AI Services. If they are not, no age ban was found for them. The answer depends on the services-summary listing.
- No Google statement was found that allows child use through Vertex AI or through Workspace for Education for third-party developer products. Workspace for Education governs Google's own Gemini app for schools, not API customers, but this was not verified.

### Gaps
- The list of services at https://cloud.google.com/terms/services did not render (JS-truncated). Whether Cloud TTS (Chirp 3 HD, Gemini-TTS) and Cloud STT (Chirp) are "Generative AI Services" is UNVERIFIED. This is the top item to check manually or with a lawyer, or to ask Google Cloud sales about.
- The Generative AI Prohibited Use Policy (policies.google.com/terms/generative-ai/use-policy) was not fetched.

## 2. ElevenLabs

### Takeaway
The general Terms of Use bar under-18s from using "our Services", and "Services" explicitly includes the APIs. No separate API or business agreement was found that allows a minor audience. The OEM Terms have no age clause, but they only allow bundling for business End Users. NOT ALLOWED as written. A lawyer or ElevenLabs sales should confirm whether the clause binds a developer's end users. An Enterprise agreement might be negotiable.

### Cited Findings
- s.1(a): "If you are under 18 years of age (or the age of legal majority where you live), you may not use our Services". "Services" includes services "accessible via the Website or our application programming interfaces (APIs)". Last Updated 09 October 2026. — [ElevenLabs Terms of Use](https://elevenlabs.io/terms-of-use)
- The ToU lists supplemental OEM Terms (for "incorporating the ElevenLabs Services in your own solution"), Enterprise Pilot Terms, a DPA, and Reseller terms. None is described as relaxing the age rule. — [ElevenLabs Terms of Use](https://elevenlabs.io/terms-of-use)
- OEM Terms (last updated 28 Feb 2025): no age, minor or COPPA clause. "Business Entities" "expressly exclude individual users acting in their personal capacity". An End User licenses the Customer Solution "only for its own internal business operations". — [ElevenLabs OEM Terms](https://elevenlabs.io/oem-terms)

### Inferences
- In a consumer robot sold to families, the child (and parent) are consumers, not "Business Entities", so the OEM route does not appear to fit.
- The ToU wording does not draw a clear line between the account holder and end users. The safe reading is that child listeners "use" the Services, which makes this NOT ALLOWED until ElevenLabs confirms otherwise in writing.

### Gaps
- No public ElevenLabs Enterprise or API terms with child-use language were found. Ask ElevenLabs directly.

## 3. OpenAI API

### Takeaway
ALLOWED WITH CONDITIONS. Business customers may serve minors, but only with parental or guardian consent, legal (COPPA) compliance, and age-appropriate safeguards. Under-13 personal data needs Zero Data Retention.

### Cited Findings
- Services Agreement s.3.3: "Customer will not, and will not permit End Users to:" ... (c) "allow minors to use OpenAI Services without consent from their parent or guardian". Effective January 1, 2026 (updated Dec 1, 2025). "Students" are listed as example End Users. — [OpenAI Services Agreement](https://openai.com/policies/services-agreement/)
- Usage Policies (effective November 20, 2026): "Children and teens deserve special protection." They prohibit uses that "endanger anyone under 18" and "exposing minors to age-inappropriate content". — [OpenAI Usage Policies](https://openai.com/policies/usage-policies/)
- Under-18 API Guidance: organizations serving minors must comply with laws including COPPA ("solely responsible"), use age-appropriate content filters and AI disclosures, set up monitoring and escalation paths, and use age assurance where appropriate. For under-13s (or under the age of digital consent), do not process children's personal data without first implementing zero data retention. OpenAI may audit and revoke access. No date is shown. — [OpenAI Under-18 API Guidance](https://developers.openai.com/api/docs/guides/safety-checks/under-18-api-guidance)

### Inferences
- The parent-setup flow in Wanees can serve as the parental consent mechanism. ZDR approval from OpenAI is a prerequisite for under-13 users.

### Gaps
- How hard ZDR is to obtain for a small or student developer was not researched.

## 4. Anthropic API (verification only)

### Takeaway
Confirmed: ALLOWED WITH CONDITIONS.

### Cited Findings
- The guidelines (March 16, 2026) for organizations whose products let minors interact with the API call for age verification "to ensure only intended users can access the product", content moderation, a child-safety system prompt where Anthropic provides one, COPPA compliance, and "Organizations must disclose to their users that they are interacting with an AI system". Anthropic audits and may suspend accounts. — [Anthropic: Guidelines for organizations serving minors](https://support.claude.com/en/articles/9307344-responsible-use-of-anthropic-s-models-guidelines-for-organizations-serving-minors)

## 5. Microsoft Azure AI Speech / Azure OpenAI

### Takeaway
No under-18 or child-directed ban was found in the AI Code of Conduct. Read on its own, Azure is ALLOWED WITH CONDITIONS. However, the Code bans inferring emotional states from speech or facial expressions and bans exploiting age or disability vulnerabilities. That matters directly to an autism companion that might read a child's emotions.

### Cited Findings
- The Code of Conduct v4.0 (5/1/2026; page updated 2026-12-03) applies to all Microsoft AI Services, including Azure OpenAI and Azure Speech. No minimum-age clause was found. — [Microsoft AI Code of Conduct](https://learn.microsoft.com/en-us/legal/ai-code-of-conduct)
- Usage restriction 7: must not "exploit any of the vulnerabilities of a person due to their age, disability" in a way that materially distorts behaviour and causes significant harm. — [same](https://learn.microsoft.com/en-us/legal/ai-code-of-conduct)
- Usage restriction 12: must not "attempt to infer people's emotional states from their physical, physiological, or behavioral characteristics (e.g., facial expressions, facial movements, or speech patterns)". — [same](https://learn.microsoft.com/en-us/legal/ai-code-of-conduct)
- Requirements include AI disclosure, human oversight, abuse-reporting channels, and "all necessary notices and ... consents as required by applicable law". The Code also prohibits content used for "grooming children". — [same](https://learn.microsoft.com/en-us/legal/ai-code-of-conduct)
- The consumer Microsoft Services Agreement has a "Children and Accounts" section (age of majority to accept terms), but no child-directed or COPPA clause was found in the Azure Product Terms or DPA. — [Microsoft Services Agreement](https://www.microsoft.com/en-gb/servicesagreement); [Product Terms – Online Services](https://microsoft.com/licensing/terms/product/ForOnlineServices/SS)

### Inferences
- Azure works for the LLM, TTS or STT roles, provided Wanees does not use Azure services to infer the child's emotions. The Code does not reach emotion detection done by a separate non-Microsoft model, but that is a question for a lawyer.

### Gaps
- The full Microsoft Product Terms (Azure) were not read end-to-end, so an Azure-specific COPPA statement is UNVERIFIED.

## 6. Groq, OpenRouter, Deepgram, Speechmatics, AWS, Lahajati, Fanar

### Takeaway
None of these ban child-directed apps outright. Most require only that the account holder is 18+ and put legal compliance on the customer. Groq explicitly anticipates minor-facing apps. OpenRouter passes through upstream model terms, so Google models routed there are still banned. Fanar is unverified.

### Cited Findings
- Groq Services Agreement (Last Modified June 22, 2026), s.2: "You must be 18 years of age or older to access or use the Cloud Services." s.6.3: the customer is responsible where its application is "directed towards or is likely to be accessed by individuals under the age of majority", including "any collection of Personal Data from individuals under the age of majority". No COPPA text. — [Groq Services Agreement](https://console.groq.com/docs/legal/services-agreement)
- OpenRouter Terms (Aug 31, 2026), s.2: "You must be at least 18 years of age to use the Service." s.5.5: you are "solely responsible for any violation by yourself, your Authorized Users, and your customers" of applicable Model Terms. s.5.6 covers suitability for "customer-facing use". No COPPA clause. — [OpenRouter Terms](https://openrouter.ai/terms)
- Deepgram (Aug 6, 2026), s.1.1: "You must be at least 18 years old or the minimum age required to consent to use the Services in your location". No other minor clauses. — [Deepgram Terms](https://deepgram.com/terms)
- Speechmatics main ToS: no age, minor or COPPA clause found and no date shown. (Its separate Flow app EULA restricts under-13s, but that covers its own consumer app.) — [Speechmatics ToS](https://www.speechmatics.com/legal/terms-of-service); [Flow EULA](https://www.speechmatics.com/flow/end-user-license-agreement-eula)
- AWS Service Terms (updated Dec 4, 2026): s.50.4 (Amazon Lex) requires flagging apps "directed or targeted, in whole or in part, to children under age 13 and subject to COPPA". s.1.11 says "you are responsible for providing legally adequate privacy notices and obtaining necessary consents". No child clause was found for Bedrock (only CSAM detection, s.50.12.2.1) in the portion read. — [AWS Service Terms](https://aws.amazon.com/service-terms/)
- Lahajati.ai terms (last updated 20 April 2026, Arabic): no clauses on age, minors or parental consent. — [Lahajati Terms](https://lahajati.ai/terms)
- Fanar: api.fanar.qa/terms returned 404, and no official terms were found. A third-party app (Quran Chat) says it uses Fanar "under a separate API access agreement". — [Quran Chat terms (secondary)](https://qc-fe-web.pages.dev/terms)

### Inferences
- When terms are silent (Deepgram, Speechmatics, Lahajati), the provider does not ban the use, but COPPA, GDPR and Egyptian PDPL obligations still fall on the developer. A DPA covering children's voice data should be signed.
- Amazon Lex shows AWS does accept child-directed use when it is flagged. Polly and Transcribe likely carry no age ban, but this is not confirmed.

### Gaps
- AWS Service Terms beyond character 200,000 (parts of the Polly, Transcribe and Nova sections) were not read: UNVERIFIED.
- Fanar API terms: UNVERIFIED. Contact QCRI.
- Groq's website Terms of Use and privacy policy ("not intended for ... under 18", seen only on the third-party conductatlas.com) were not verified at the source.

### Lawyer checklist
1. Is Cloud TTS (Chirp 3 HD, classic voices) or Cloud STT a "Generative AI Service" under GCP s.20(d)?
2. Does the ElevenLabs s.1(a) ban bind a B2B customer's child end users, and is an Enterprise exception available?
3. Does any planned emotion detection breach Microsoft restriction 12 (if Azure is used)?
4. The OpenAI ZDR and parental-consent mechanism, and the Anthropic safeguards, and how they map to COPPA, GDPR-K and Egypt PDPL Law 151/2020.
