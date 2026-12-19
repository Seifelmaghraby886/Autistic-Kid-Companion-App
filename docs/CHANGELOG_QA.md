# Change log — recommended stack + QA phase (2026-12-19)

Backup taken first: `C:\Users\Seif\Desktop\WANEES_backup_2026-12-19` (robocopy /E,
3,520 files, 308.88 MB, 0 failed). Git baseline: `52bb26b`, working tree clean.
Nothing is committed or pushed yet. Each change can be undone with
`git checkout -- <file>`, or by copying the file back from the backup.

## Modified files

| File | Change | Reason |
|---|---|---|
| `ai/claude_client.py` | Default model is now `claude-haiku-5-5`, and `REPORT_MODEL` is `claude-sonnet-5-5`. Haiku requests go through `client.messages.create` with no `fallbacks`/`betas`. Opus/Sonnet keep the server-side fallback beta. | Stack recommendation. Haiku 5.5 has no server-side refusal fallback, so a refusal returns `None` and the next provider in the chain answers. |
| `config/app_config.json` | `anthropic_model` set to `claude-haiku-5-5`. | Same as above. |
| `ui/settings.py` | The Anthropic model list now offers Haiku/Sonnet/Opus 5.5. The retired `claude-3-*` IDs are gone. | Bug (MEDIUM): the settings screen offered retired models. |
| `core/provider_control.py` | Added `RESTRICTED_PROVIDERS` (Gemini, Cerebras, OpenRouter, ElevenLabs TTS/STT, Google web speech) and `restricted_allowed()`. `enabled_in()` returns False for these unless `dev_allow_restricted_providers` is true. Added the `tts_azure` / `stt_azure` switches. | Compliance: provider terms forbid under-18 users, or the provider has no zero-retention option. The code is kept for developer tests, so no feature was deleted. |
| `ai/multi_provider.py` | Added `provider_chain()`. The order is Anthropic, then Groq, OpenAI and Ollama; the restricted providers come last and are normally skipped. The default provider is `anthropic`. `generate_text` uses the same chain. Functions are looked up by name at call time. The child's words are passed to `OutputSafetyFilter.check`. | Compliance, plus input-side parent alerts. |
| `ui/ai_coach.py`, `ui/ai_insights.py` | They called Gemini directly with the child's profile. They now use `generate_text` (the child-safe chain). | Compliance (Gemini was outside every switch). |
| `ui/social_coach.py` | The Gemini fallback now honours `enabled_in(cfg, "ai_gemini")`. | Same. |
| `speech/stt_engine.py` | Added the `azure` engine. New order: Arabic is EgypTalk, then Azure, then Whisper, with ElevenLabs/Google last. English and German are Azure, then Whisper. | Stack recommendation. Child audio no longer goes to ElevenLabs Scribe. |
| `speech/tts_engine.py` | Added an Azure step (cached per phrase) between ElevenLabs (restricted) and edge-tts. | Stack recommendation. |
| `core/secrets.py` | Keys can now come from environment variables (`ANTHROPIC_API_KEY`, `GROQ_API_KEY`, `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION`, …). A key read from an env var is never copied into `.env` or the config. | User rule: "use environment variables… never hardcode / expose keys". |
| `database/db_manager.py` | (1) PIN storage is now salted PBKDF2-SHA256 (200k iterations), compared in constant time. Old SHA-256 hashes still verify and are upgraded on the next correct login. (2) The privacy defaults are now **off**: mic, camera, cloud AI and memory, plus the `guardian_consent` / `consent_version` fields. (3) Migration `_m6_history_indexes` adds indexes on chat/emotion logs by (child, time). (4) Added `backup_database()`, which uses the SQLite online backup API. | HIGH: privacy defaults contradicted their own comment. HIGH: unsalted PIN hash. Performance. Backup. |
| `main.py` | `_show_shell()` first calls `_ask_guardian_consent()`. This asks for the parent PIN, then shows the consent screen once per child. It is skipped on the offscreen test platform. | Compliance: consent before listening or watching. |
| `ai/safety_filter.py` | Latin-script triggers now match whole words only. Added German triggers. Added `InputSafetyFilter.needs_parent_alert()`. `OutputSafetyFilter.check(result, lang, child_text)` now raises `parent_alert` from what the child said. | HIGH: alerts were raised only from the robot's reply. MEDIUM: "skills" matched "kill" and blocked a harmless sentence. |
| `core/conversation.py` | A parent alert now also logs the child's words in `interaction_log`, even when memory is off. | The parent needs to see what was said. |
| `ai/prompt_builder.py` | Added an AI disclosure: Wanees says it is a robot (a computer), not a person. | Compliance / honesty with the child. |
| `ui/live_camera.py` | Labels and spoken lines describe expression cues ("your face looks a little down… how do you feel?"). They no longer claim feelings ("you might be feeling sad"). Neutral is no longer shown as "calm". Certainty is shown as "a guess — low reliability". | Research finding: facial expression is not a reliable feeling signal for autistic children (model test accuracy is 44%). |
| `vision/vlm_emotion.py` | The prompt now asks for visible cues only, says not to claim feelings, and no longer asks for "clinical" wording. The doc no longer advertises Gemini. | Same, plus compliance. |
| `speech/egyptalk.py` | The default NeMo paths are built from `~/wanees_asr_test` with `Scripts/python.exe` on Windows or `bin/python` on Linux. They can be overridden with `WANEES_ASR_HOME` / `WANEES_ASR_PYTHON` / `WANEES_ASR_MODEL`. | Pi readiness: the paths were hard-coded to `C:\Users\Seif\…`. |
| `.gitignore` | Added `database/backups/`. | Backups contain child data. |
| `tests/__init__.py` | `make_child(..., consent=True)` records parent consent by default. Tests can pass `consent=False`. | Privacy is now off by default. Existing tests model a parent who agreed. |
| `tests/test_core.py` | The ElevenLabs voice tests set `dev_allow_restricted_providers: True`. | ElevenLabs is now restricted. The tests still cover its code path when a developer allows it. |

## Created files

| File | Purpose |
|---|---|
| `speech/azure_speech.py` | Azure AI Speech over REST: TTS (ar-EG Salma / en-US Ava / de-DE Katja; male voices when `robot_voice` is male), STT (ar-EG / en-US / de-DE), and `connection_test()`. If the key or region is missing it returns ""/None, so nothing is faked. |
| `ui/consent_dialog.py` | Guardian consent screen. It includes the AI disclosure, explains each switch, names the services that receive data, and records the consent time and version. |
| `tests/test_compliance.py` | 28 tests: privacy defaults, consent, PIN, provider policy, Claude request shape (mocked SDK), safety filter, Azure (mocked HTTP), STT order, secrets, wording, backup and indexes. |
| `scripts/api_connection_test.py` | Real, safe connection test per provider. It makes only list/read calls, never prints keys, and reports BLOCKED when credentials are missing and RESTRICTED for restricted providers. |
| `docs/CHANGELOG_QA.md` | This file. |
| `reports/WANEES QA and integration report.md` | The final QA report. |
| `qa_logs/*.log` | Raw evidence from the QA scripts, the connection test and the performance probe. |

## Deleted files
None.

## Follow-up (same day): ElevenLabs voice back as main, Egyptian reading, mic

| File | Change | Reason |
|---|---|---|
| `core/provider_control.py`, `config/app_config.json` | `allowed_restricted_providers` allows restricted providers one at a time. It is set to `["tts_elevenlabs"]`. Scribe (child audio) stays off. | The user chose ElevenLabs as the main voice. Only Wanees's own sentences go to it. |
| `speech/tts_engine.py` | The live model is now `eleven_flash_v2_5`, sent with `language_code` (ar/en/de). Voice text goes through `speakable_arabic`. | Round-trip test (ElevenLabs then EgypTalk, 8 sentences): Flash with the language code had 0.7% character errors, Multilingual v2 1.3%, Turbo 2.2%. Log: `qa_logs/eleven_egyptian_roundtrip.log`. |
| `speech/arabic_speech_text.py` (new) | Turns digits and times into Egyptian words, uses Egyptian spelling for numbers, removes symbols and fixes final punctuation. | Safety net for how the voice reads. |
| `ai/prompt_builder.py` | New "read aloud" writing rules: Arabic letters only, Egyptian spelling, numbers as words, short punctuated sentences, gender agreement with vowel marks. | Makes the AI write text the voice reads correctly. |
| `ui/consent_dialog.py` | Asks for confirmation before saving with the microphone or online AI off. | The consent screen had been saved with every box unticked, which left the mic off. |
| `ui/shell.py` | The "mic is off" line now says where a grown-up can turn it on. | Clarity. |
| `ui/test_lab.py`, `tests/*` | Flash is the default and recommended model. Added 4 tests (140 in total). | |
| Database (child 15, Mariam YAHIA) | Microphone, online AI, memory and camera turned on. | The user's request. Consent had been saved with everything off. |
