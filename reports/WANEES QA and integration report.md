# WANEES: applying the recommended stack, QA and integration report

Date: 2026-12-19. Branch: `wanees-os` (base `52bb26b`). Machine: Windows 11, Python 3.11.0, CPU only.
Backup: `C:\Users\Seif\Desktop\WANEES_backup_2026-12-19`. Every changed file is listed in `docs/CHANGELOG_QA.md`.

**How to read the statuses**

- **PASS** means a real run on this machine passed.
- **PARTIAL** means the code ran under automated tests, but a human, hardware or a real provider has not checked it.
- **BLOCKED** means credentials or hardware are missing.
- **FAIL** means it was run and did not work.
- **NOT IMPLEMENTED** means the feature does not exist yet.

Mocked tests are labelled *mocked* and never count as a real integration pass.

## 1. Summary

| Area | Result |
|---|---|
| Automated tests | **136 / 136 pass**: 87 core, 21 UI and 28 new compliance tests. Run with `QT_QPA_PLATFORM=offscreen py -3.11 -m unittest discover -s tests -t .` |
| QA scripts | Import sweep 98/98. Core engines 27/27. Screens 29/29 construct. Boot reaches `WaneesShell`, with 0 bytes added to crash.log. Companion flow 17/17. Logs are in `qa_logs/`. |
| Real provider checks | Groq **PASS** (all three chat models listed, 0.43 s). EgypTalk **PASS**: a real offline transcription gave `ازيك يا بطل عامل ايه النهارده`, 0.22 s warm and 75 s for the first model load. Anthropic, Azure and OpenAI are **BLOCKED** because no key is configured. |
| Compliance step of the stack | Done in code (section 3). The real Claude Haiku 5.5 and Azure calls stay BLOCKED until you add keys. |
| Bugs found and fixed | 3 HIGH and 4 MEDIUM (section 6). 2 pre-existing LOW items are documented. |

## 2. Architecture overview

```
PySide6 UI (main.py WaneesMainWindow → ui/shell.py WaneesShell, 29 screens)
   │ consent screen (ui/consent_dialog.py) before engines start
   ▼
core/conversation.py ConversationEngine ── core/auto_listening_engine.py (Silero VAD gate)
   │ text                         ▲ audio
   ▼                              │
ai/multi_provider.py  ◄── ai/prompt_builder.py (persona, rules, child profile, facts)
   │  InputSafetyFilter → provider_chain(): Claude Haiku 5.5 → Groq (gpt-oss-120b…) → OpenAI → Ollama
   │  [restricted, off: Cerebras, Gemini, OpenRouter] → local_companion (offline)
   │  OutputSafetyFilter(reply, child words) → parent_alert → DB interaction_log
   ▼
speech/tts_engine.py: acted take on disk → phrase cache → [ElevenLabs, restricted] → Azure → edge-tts → pyttsx3
speech/stt_engine.py: ar: EgypTalk (offline, NeMo subprocess) → Azure ar-EG → Whisper │ en/de: Azure → Whisper
vision/: camera (DSHOW/V4L2), face presence and nods, emotion model (low reliability, cues only), VLM (off by default)
database/db_manager.py: SQLite WAL with 6 migrations; children, prefs, chat/emotion logs, facts, reminders, summaries
core/provider_control.py: per-provider switches plus the restricted-provider policy
core/secrets.py: keys from .env or environment variables only (config JSON keeps blanks)
```

## 3. Recommended stack: what was applied

| Recommendation (priority 1, compliance) | Status | Evidence |
|---|---|---|
| Remove Gemini, Cerebras and OpenRouter from child paths, and Gemini from the VLM fallback | **PASS** (code) | `RESTRICTED_PROVIDERS` and `enabled_in()`. Test `test_gemini_is_never_called_for_a_child_by_default`. Coach and Insights no longer call Gemini directly. |
| Stop sending child audio to ElevenLabs Scribe; ElevenLabs TTS out of child paths | **PASS** (code) | `test_scribe_is_never_called_by_default`. TTS skips ElevenLabs unless the developer allows it. Acted takes already on disk still play: they are offline audio with no child data (see Risks). |
| Opus 5.5 → Claude Haiku 5.5 | **PARTIAL** | Request shape verified with a mocked SDK (no fallbacks, no sampling parameters, effort low, thinking blocks skipped). The real call is **BLOCKED** because there is no `ANTHROPIC_API_KEY`. |
| Groq with zero data retention | **PARTIAL** | Groq is the second provider and its connection is a real PASS. ZDR is an account setting in the Groq console, which you must switch on. It cannot be verified from code. |
| Privacy defaults OFF behind a consent screen | **PASS** (code), **PARTIAL** (UI) | Tests cover the defaults and consent recording. The dialog is shown only on a real display, after the PIN. It has not been clicked through by a person. |
| Salted PIN | **PASS** | PBKDF2 200k, 64 ms per hash. Legacy hashes are upgraded on login (test). |
| Input-side `parent_alert` | **PASS** | `test_parent_alert_comes_from_what_the_child_said` (EN and AR). The child's words are logged for the parent. |
| AI disclosure | **PASS** | Prompt line (test) and consent-screen text. |
| Azure STT (ar-EG/en-US/de-DE) and TTS (Salma/Ava/Katja) | **PARTIAL** (mocked) / **BLOCKED** (real) | `speech/azure_speech.py`. URL, SSML and locale tests are mocked. The real call is blocked because there is no `AZURE_SPEECH_KEY`/`REGION`. |
| Expression cues, no feeling labels | **PASS** (code) | `live_camera.py` and `vlm_emotion.py` wording, checked by tests. |
| EgypTalk paths configurable for Linux | **PASS** (code) | Env overrides and a `bin/python` default on Linux. **Not run on a Pi.** |
| DB indexes and backup | **PASS** | Migration `_m6` and `backup_database()` (tests). |

**Not applied in this pass.** Each item needs a download, hardware or your decision:

- **Silero v6.3** as a standalone package. Download needs approval.
- **Smart Turn v3**, about 8 MB. Download needs approval.
- **YuNet face detector**, about 230 KB. Download needs approval.
- **HSEmotion enet_b0**, about 16 MB. Download needs approval.
- **SQLCipher encryption**. Needs a wheel and a key-management decision.
- **FTS5 memory search**.
- **ReSpeaker XVF3800 echo cancellation**. Needs the hardware.
- **A single sounddevice playback queue**. This is an architectural change and is deferred.

All of these are **NOT IMPLEMENTED**.

## 4. Testing checklist A–K

| # | Area | Status | Evidence / notes |
|---|---|---|---|
| A | UI and navigation | PASS (automated) | 29 screens construct. Shell tests cover 6 cards, small and large layouts, and the parent gate long-press. Not reviewed visually by a person in this pass. |
| B | AI conversation and memory | PARTIAL | Chain order, the repeat filter, facts reaching the next prompt, and the local fallback all pass (some mocked). The real Groq conversation was not re-run here, to avoid spending quota. Claude is BLOCKED. |
| C | Speech-to-text | PARTIAL | EgypTalk real PASS. Whisper is offline and was not re-timed. Azure is BLOCKED. Scribe and Google are restricted. |
| D | Text-to-speech, three female voices | PARTIAL / BLOCKED | Azure voices are set up (Salma, Ava, Katja; male voices apply because the config has `robot_voice: male`). The real Azure call is BLOCKED. edge-tts and pyttsx3 fallbacks exist. Voice output was not listened to. |
| E | Camera and expression | PARTIAL | Camera backend chosen per OS. Wording fixed. No real camera session was run here, and the model is still 44% accurate. |
| F | Games | PASS (automated) | All 8 games run from intro to finish. Scoring and levels are tested. |
| G | Calm Zone | PASS (automated) | Activities are real and can be stopped. That test is occasionally flaky but passes when run alone. |
| H | Visual schedule and tutorials | PASS (automated) | Schedule persists and announces. Tutorials screen constructs. |
| I | Parent dashboard | PASS (automated) | Parent hub status, insights and coach now use the child-safe chain, with a fallback when no AI is available. |
| J | Database | PASS | Migrations 1–6 (legacy ARIA upgrade test), WAL, indexes, backup, retention purge, PIN. |
| K | Settings and providers | PASS (automated) | Provider screen never erases a saved key. Robot settings save live. Restricted providers show as off. |

## 5. Integration matrix

| Source → destination | Data | Expected | Actual | Result |
|---|---|---|---|---|
| Mic → VAD → STT (EgypTalk) | 16 kHz WAV | Egyptian text | Correct sentence, 0.22 s | PASS |
| STT → Azure (ar/en/de) | WAV | Text, or "" when there is no key | "" with no key; mocked request is correct | BLOCKED (real) / PASS (mocked) |
| ConversationEngine → multi_provider | Child text and history | Reply dict | Covered by the companion flow (17/17) | PASS |
| multi_provider → Claude Haiku 5.5 | System and messages | Reply or None | Mocked SDK checks pass | BLOCKED (real) |
| multi_provider → Groq | Same | Reply | Connection PASS; chat not re-run | PARTIAL |
| multi_provider → Gemini/Cerebras/OpenRouter | Same | Never called by default | Never called (test) | PASS |
| Cloud AI off → local_companion | Text | Local reply, nothing sent | Claude and Groq not called (test) | PASS |
| Child words → safety filter → parent alert → DB | Text | Alert and logged words | Test passes | PASS |
| Reply → TTS chain → speaker | Text | Audio | Chain tested with stubs; not listened to | PARTIAL |
| Camera → expression → UI wording | Frame | Cue plus a question | Code and wording tests | PARTIAL |
| Camera frame → VLM | JPEG | Only if cloud vision is on | Gate verified in code | PASS (code) |
| Consent screen → robot prefs → engines | Switches | Engines read the prefs | record_consent test; dialog not clicked | PARTIAL |
| Config/.env/env vars → providers | Keys | Keys loaded, never written to JSON or printed | Secrets tests | PASS |

## 6. Bugs (severity, status)

| Severity | Bug | Status |
|---|---|---|
| HIGH | Privacy defaults were ON (mic, camera, cloud AI, memory), contradicting their own comment | Fixed and retested |
| HIGH | PIN stored as unsalted SHA-256 | Fixed, with migration on login |
| HIGH | `parent_alert` was raised from the robot's reply, not from what the child said | Fixed |
| MEDIUM | "skills" matched the danger word "kill", so a harmless sentence was blocked | Fixed (word boundaries) |
| MEDIUM | AI Coach and AI Insights sent the child's profile straight to Gemini, bypassing every switch | Fixed |
| MEDIUM | The settings screen offered retired `claude-3-*` models | Fixed |
| MEDIUM | EgypTalk paths were hard-coded to one Windows user | Fixed |
| LOW (pre-existing) | `scripts/qa_screen_construction.py` exits with code 127 after "29/29 construct cleanly". The untouched backup does the same, probably during Qt/pygame teardown. | Documented, not fixed |
| LOW (pre-existing) | The calm-zone audio test is occasionally flaky in the full suite | Documented |

## 7. API inventory and configuration guide

| Provider | Used for | Credential (env var, or `.env`) | Status now |
|---|---|---|---|
| Anthropic | Main LLM, `claude-haiku-5-5` | `ANTHROPIC_API_KEY` (or `anthropic_api_key=` in `.env`) | BLOCKED |
| Groq | LLM fallback | `GROQ_API_KEY` (present in `.env`) | PASS (models list) |
| OpenAI | LLM fallback (optional) | `OPENAI_API_KEY` | BLOCKED |
| Azure AI Speech | STT and TTS | `AZURE_SPEECH_KEY` + `AZURE_SPEECH_REGION` | BLOCKED |
| EgypTalk (local) | Egyptian STT | `WANEES_ASR_HOME` (optional) | PASS |
| Gemini, Cerebras, OpenRouter, ElevenLabs, Google web speech | — | Keys may stay, but they are not used with a child | RESTRICTED |

To set keys for the current PowerShell session:

```powershell
$env:ANTHROPIC_API_KEY = "<your key>"
```

```powershell
$env:AZURE_SPEECH_KEY = "<your key>"; $env:AZURE_SPEECH_REGION = "westeurope"
```

Then run the safe test. It makes list calls only and never prints keys:

```powershell
py -3.11 scripts/api_connection_test.py
```

Developer-only override for the restricted providers is `"dev_allow_restricted_providers": true` in `config/app_config.json`. Never use it with a child.

## 8. Performance (this laptop)

| Measure | Value |
|---|---|
| Import of `main.py` and core modules | 0.80 s |
| Memory after import | 46 MB RSS, 5 OS threads |
| Safety filter | 0.13 ms per call |
| PIN hash | 64 ms |
| EgypTalk | 75 s first load (subprocess, preloaded in the background), 0.22 s per sentence after that |
| Boot to shell (offscreen) | Under 8 s |

## 9. Raspberry Pi 5 readiness

**Not tested on a Pi. Nothing here proves it works on a Pi.**

- **Code scan.** No `winsound`, `win32` or `windll` calls remain in the app code. The camera uses V4L2 on Linux. EgypTalk paths are now portable.
- **pyttsx3.** On Linux it needs `espeak-ng` installed.
- **PySide6.** PyPI wheels need glibc 2.39, so use Raspberry Pi OS Trixie, or apt/piwheels on Bookworm.
- **TensorFlow.** It is in the requirements and is heavy on the Pi. The emotion model should move to ONNX. Not done.
- **NeMo / EgypTalk.** Needs its own venv on the Pi, or a sherpa-onnx export. The 75 s first load will be longer on the Pi. Measurement on the Pi is the next phase (stack plan, phase 2).

## 10. Risks and open decisions

1. **ElevenLabs acted takes.** Takes recorded earlier still play from disk. No child data is involved, but check with ElevenLabs' terms whether playing them to a child is allowed. If not, turn `expressive_takes` off.
2. **Groq zero data retention.** It must be enabled in your Groq console. It cannot be checked from code.
3. **Consent for existing children.** Every existing child sees the consent screen once, after the PIN. Until a parent agrees, Wanees cannot listen.
4. **Real Claude and Azure.** Once you add keys and approve the cost, re-run the connection test and a short live conversation. Haiku 5.5 is $0.10/$0.50 per 1M tokens. Azure F0 includes 5 h of STT and 0.5M TTS characters per month for free.
