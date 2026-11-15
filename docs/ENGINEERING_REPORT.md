# Wanees OS — Engineering Report

November 2026 · branch `wanees-os` · baseline tag `pre-wanees-baseline`

Wanees (ونيس, "companion") is the operating system of a physical companion
robot for autistic children. This report says exactly what was found, what
was changed, what was tested and how, and what is still not done.

**Read this first**

1. **Cloud AI works with the keys replaced on 2026-11-15** (re-tested live the
   same day): Groq and Gemini answer in Egyptian Arabic and English and recall
   earlier turns. **Cerebras still returns 402 payment required** and the
   **ElevenLabs value is a key ID, not an API key** (the service rejects it),
   so neither is in use; Wanees does not need them. Groq had retired the
   configured model (`llama-3.3-70b-versatile`); it now uses
   `openai/gpt-oss-120b` and picks a live model by itself if that is retired.
2. **The four old keys are still in the repository's git history** (one commit)
   and the repo has a GitHub remote. The old Groq and Gemini keys were already
   rejected by their services; make sure the old Cerebras and ElevenLabs keys
   are revoked too. Removing them from
   history is a separate, deliberate step that was **not** done here.
3. **Nothing has run on a Raspberry Pi.** Everything below was done on Windows.
4. **No physical movement has ever been commanded.** Only the simulator.

---

## A. Original application audit

The project was called **ARIA OS**: a PySide6 desktop app, 140 Python files,
SQLite, with a working boot → profile → home flow.

**Architecture as found**

| Layer | Files | State |
|---|---|---|
| Entry / window | `main.py` | Working. Navigation by a name → screen map |
| Voice loop | `core/conversation.py`, `core/auto_listening_engine.py`, `core/intent_router.py` | Working: STT → router → AI → TTS → listen |
| AI | `ai/multi_provider.py` (7 providers, fallback chain), prompt builder, MSA→Egyptian filter | Code working; keys dead |
| Speech | `speech/stt_engine.py` (faster-whisper, Google), `speech/tts_engine.py` (ElevenLabs → edge-tts → pyttsx3) | STT working; edge-tts silently failing (HTTP 403) |
| Vision | face detector, emotion CNN (Keras), face ID, cloud vision | Working |
| Screens | 27 screens in `ui/` | All construct |
| Data | `database/db_manager.py`, 10 tables | Working |
| Pi | `deploy/setup_pi.sh`, autostart entry | Present, untested |

The project's own QA scripts passed before any change: 69/69 imports,
27/27 screens construct, 27/27 engine checks.

**Problems found**

| # | Problem | Kind |
|---|---|---|
| 1 | Home was a dashboard: small face, six app tiles, status text, setup buttons | Design |
| 2 | AAC was one buried screen of 12 fixed buttons; no customisation, not connected to anything else | Missing integration |
| 3 | No central state: screens spoke, played sound and navigated independently | Architecture |
| 4 | No audio manager. `sound_garden.stop_sound()` also killed speech; music kept playing after leaving a screen | Bug |
| 5 | **Games had no sound at all**, no instructions, no finish screen, no restart | Missing |
| 6 | Games: a double tap scored twice and skipped rounds (shape, animal, counting, opposites) | Bug |
| 7 | Emotion game asked "how does the robot feel?" for *upset* and *scared*, which the face could not show (it showed *calm*) | Bug |
| 8 | Colour-sort game never ended; routine game did not reset after a wrong order | Bug |
| 9 | Game text was English even for Arabic children | Bug |
| 10 | Calm Zone "activities" only wrote a log line; help buttons only changed a label | Prototype shown as feature |
| 11 | Visual schedule was hard-coded, lost its ticks on leaving, not customisable | Prototype |
| 12 | Emotion predictor returned a made-up "neutral 50 %" when the model was missing or failed | Fabricated output |
| 13 | Cloud vision sent a camera frame **and the child's name** to the AI provider with no parent switch | Privacy |
| 14 | Greeting cache replayed one child's AI reply to any child, ignoring context | Bug |
| 15 | Safety filter matched English only | Safety gap |
| 16 | "I'm sad and don't want to talk" **opened** the Talk screen (no negation handling) | Bug (found by STT test) |
| 17 | Offline = one repeated sentence | Weak fallback |
| 18 | A dead provider cost ~25 s on every reply | Performance |
| 19 | Errors opening a screen raised a blocking Windows dialog (freezes kiosk) | Robustness |
| 20 | No hardware layer, no platform detection, no robot state | Missing |
| 21 | Live camera opened with the wrong backend path on Windows/Pi | Bug |
| 22 | Music volume slider restarted and re-rendered the sound on every tick | Bug |
| 23 | Deleting a child would have been blocked by any new per-child table | Latent bug (fixed as tables were added) |

---

## B. Backup

| | |
|---|---|
| Location | `C:\Users\Seif\Desktop\WANEES_BACKUP_2026-11-14_234016` |
| Contents | The complete project folder: source, assets, datasets (zips + 2,195 images), audio samples, models, `config/`, `.env`, the database, the `.git` folder, docs, presentation |
| Verification | 2,571 files / 301,465,322 bytes on both sides; SHA-256 of `main.py` and the database match |
| Structure record | `ORIGINAL_STRUCTURE.txt` inside the backup |
| Git | branch `wanees-os`; tag `pre-wanees-baseline` = the project exactly as found, including your uncommitted edits |

**Restore everything:** close the app, rename the project folder, copy the
backup folder back under the original name.
**Restore one file:** `git checkout pre-wanees-baseline -- path/to/file`.
**Database:** the app renamed `database/aria.db` → `database/wanees.db` and
upgraded its schema in place; the untouched original is in the backup.

---

## C. Changes implemented

### C.1 Rename ARIA → Wanees
- 742 text replacements across code, config, docs, scripts.
- Classes (`WaneesMainWindow`, `WaneesShell`, `WaneesFaceWidget`), launchers
  (`run_wanees.bat/.sh`), icons, log (`wanees_os.log`), database file and the
  `aria_reply` column (→ `wanees_reply`, by migration).
- Wake words: `wanees`, `ونيس` and the spellings STT actually produces.
- Arabic: ونيس is a masculine name, so the robot's own lines are masculine
  (جاهز، بيتكلم، فاهمك) and the default voice is the male Egyptian voice.
- The old single-screen prototype folder `aria_os/` → `legacy_prototype/`
  (content untouched, nothing imports it).
- **Not renamed:** binary documents (`docs/ARIA_Tech_and_Features.docx`,
  presentation files, images with the old name drawn in them) and the icon
  artwork itself.

### C.2 New modules

| File | What it is |
|---|---|
| `core/platform_info.py` | `dev` (Windows/PC) vs `robot` (Raspberry Pi) detection; `WANEES_MODE` override |
| `core/robot_state.py` | The state machine: STARTING, IDLE, LISTENING, THINKING, SPEAKING, INTERACTING, PLAYING, COMFORT_MODE, QUIET_MODE, ERROR, SHUTTING_DOWN. Illegal transitions are refused and logged |
| `core/interaction.py` | Central interaction controller: card → interpret → log → state → speak → face → open activity |
| `hardware/` | HAL: `base.py` (interface + safety contract), `simulated.py`, `pi_hardware.py` (gpiozero), `get_hardware()` factory |
| `config/hardware_config.json` | Wiring file — every pin `null`, `motion_enabled: false` |
| `audio/audio_manager.py` | One owner for speech / music / effects: master cap, ducking, independent switches, quiet mode, stop-all, device selection, synthesised soft effects |
| `speech/phrase_cache.py` | Disk cache of spoken phrases (offline Egyptian voice) |
| `aac/` | `vocabulary.py` (30 cards, en + Egyptian Arabic), `interpreter.py` (offline, deterministic), `store.py` (per-child board) |
| `ai/local_companion.py` | Offline rule-based replies in Egyptian Arabic / English |
| `games/` | `engine.py` (all game rules, no UI), level store |
| `ui/robot_face.py` | The face |
| `ui/aac_overlay.py` | Break / Stop / Help / Home on every activity screen |
| `ui/parent_hub.py` | Grown-up area + live system status |
| `ui/robot_settings.py` | Sound, privacy, sensory, AAC cards, schedule, robot body |
| `tests/` | 74 automated tests |
| `scripts/prewarm_speech_cache.py`, `scripts/demo_capture.py` | Offline-voice builder; real-window journey + metrics |

### C.3 Rewritten files

| File | Before | After |
|---|---|---|
| `ui/shell.py` | Dashboard-style home | Full-screen face + one row of ≤ 6 AAC cards; parent area behind press-and-hold + PIN |
| `ui/games.py` | 8 unrelated widgets (old file kept as `legacy_prototype/ui_v1/games_v1.py`) | One game manager: choose → Wanees explains → play → finished; levels; sound; auto-return home |
| `ui/communication_board.py` | 12 fixed buttons (old file kept in `legacy_prototype/ui_v1/`) | Full per-child board on the shared AAC layer |

### C.4 Modified files (behaviour changes)

| File | Change | Why |
|---|---|---|
| `main.py` | Owns state machine, audio manager, HAL, interaction controller; maps screens to robot states; stops a screen's sound on leaving; quick-AAC overlay; parent hub; mic paused on parent screens; failed navigation recovers to the face instead of a blocking dialog; kiosk forced on the Pi | Integration, robustness |
| `core/conversation.py` | `say()` for scripted speech with an after-speech action; parent privacy gates (mic, hands-free); never listens while speaking; quiet mode stops hands-free listening; microphone error back-off (3 tries, then stop); mirrors into the state machine; AAC exchanges enter conversation memory | Integration, privacy |
| `core/intent_router.py` | Wanees wake words; Arabic punctuation; **negation** ("مش عايز…", "I don't want…") never navigates | Bug 16 |
| `speech/tts_engine.py` | Default male Egyptian voice; `ar-EG` voice preferred over ElevenLabs for Arabic; phrase cache; volume from audio manager; ducking; quiet-mode gate with `essential` speech; slow-speech preference; current German voice names | Egyptian requirement, audio |
| `speech/stt_engine.py` | English prompt teaches Whisper the name "Wanees" | Found in STT test |
| `ai/multi_provider.py` | Parent "cloud AI off" switch; per-child, first-turn-only greeting cache; local fallback; circuit breaker; Cerebras model auto-discovery | Bugs 14, 17, 18 |
| `ai/safety_filter.py` | Egyptian Arabic / MSA self-harm and abuse triggers on normalised text | Bug 15 |
| `ai/prompt_builder.py` | Masculine Arabic for the robot's own voice | Rename |
| `vision/emotion_predictor.py` | No fabricated fallback (`UNAVAILABLE`); TFLite path for the Pi | Bug 12, performance |
| `vision/vlm_emotion.py` | Blocked unless the parent enables it; the child's name is never sent | Bug 13 |
| `ui/photo_emotion_test.py`, `ui/live_camera.py`, `core/emotion_monitor.py` | Handle "not available"; uncertain wording; cross-platform camera open | Bugs 12, 21 |
| `ui/calm_zone.py` | Real breathing cue, slow counting, four soundscapes with instant "sound off", story opens the story screen, help buttons go through the interaction controller | Bug 10 |
| `ui/visual_schedule.py` | Per-child routine in the database, ticks persist for the day, "now" highlight, spoken feedback | Bug 11 |
| `ui/music_player.py`, `audio/sound_garden.py` | Seamless loop on the ambient channel; live volume; never kills speech; refuses to start when music is off | Bugs 4, 22 |
| `ui/components.py` | Every screen's small face is now the same Wanees face | Consistency |
| `database/db_manager.py` | Legacy DB adoption; schema migrations (3); five new tables; `WANEES_DB` override; retention purge; child deletion covers new tables | Data layer |
| `deploy/setup_pi.sh`, `run_wanees.sh`, `deploy/requirements-pi.txt` | No TensorFlow on the Pi (TFLite runtime), `lgpio`, Whisper `small`, self-restarting launcher, hardware check | Pi readiness |

### C.5 Dependencies
- **Upgraded:** `edge-tts` 7.2.8 → 7.3.1 (the old version was rejected with HTTP 403).
- **Added to `requirements.txt`:** `psutil` (already installed; used for metrics).
- **Pi only (`deploy/requirements-pi.txt`):** `gpiozero`, `ai-edge-litert`
  (or `tflite-runtime`), `opencv-python-headless`; TensorFlow removed there.
- Nothing else was installed and no model was downloaded.

---

## D. AI architecture

### D.1 Shape

```
            child taps a card ──► aac.interpreter (local, instant, offline)
                                          │
child speaks ─► Whisper ─► intent router ─┤
                               │          ▼
                               │   InteractionController ─► state machine
                               ▼          │                 audio manager
                     safety filter        ▼                 face
                               │    ConversationEngine.say ─► TTS ─► cache ─► speakers
                               ▼
       cloud LLM chain (if parent allows + a key works)
               │ fails / off
               ▼
       ai.local_companion (rules, Egyptian Arabic + English)
```

The principle: **a child is always understood locally.** The cloud only makes
open conversation richer.

### D.2 What does what

| Task | Solution | Where it runs | Tested here |
|---|---|---|---|
| AAC understanding | Rule-based interpreter | Robot | Yes — unit tests + real run |
| Navigation / commands by voice | Keyword router with negation | Robot | Yes — incl. real Whisper output |
| Free conversation | Cloud LLM chain (Groq → Cerebras → Gemini → OpenRouter → Anthropic → OpenAI → Ollama) | Cloud | **PASS** (Groq, Gemini live 2026-11-15; Cerebras 402) |
| Offline conversation | `ai/local_companion.py` | Robot | Yes |
| Safety | Input filter (English + Arabic), output filter | Robot | Yes |
| Arabic STT | faster-whisper `medium` on PC, `small` on ARM | Robot | Yes on PC; not on Pi |
| English STT | faster-whisper `small` (`base` on ARM) | Robot | Yes on PC |
| VAD | Silero VAD inside faster-whisper + energy-based auto-stop | Robot | Indirectly (through Whisper) |
| Egyptian Arabic TTS | `ar-EG-ShakirNeural` (edge-tts) + disk cache | Online; cached phrases offline | Yes — synthesis, caching, playback |
| English TTS | `en-US-AndrewNeural` + cache | Online; cached offline | Yes |
| Last-resort TTS | pyttsx3 (SAPI on Windows, espeak-ng on the Pi) | Robot | Not exercised in this work |
| Memory | Last 6 turns in RAM + `chat_logs` + `ai_memory` per child; AAC selections included | Robot | Unit-tested; cloud recall not testable without a key |
| Emotion observation | 6-class CNN, Keras on PC / TFLite on Pi | Robot | Yes — 48 % accuracy |

### D.3 Offline capability (no internet)
Works: boot, face, all AAC cards with their Egyptian voice (after pre-caching),
yes/no offers, quiet mode, all eight games with spoken prompts, Calm Zone and
its sounds, visual schedule, parent settings, local replies to common
sentences, safety filter, STT (Whisper is local).
Degraded: free conversation is rule-based; a sentence that was never cached is
spoken by the robotic system voice.

### D.4 Raspberry Pi 5 feasibility (reasoned, not measured)
- UI, AAC, games, audio manager, HAL: light; expected to be fine.
- Emotion model: use TFLite (5.6 ms/face on this PC).
- Whisper Arabic: the open risk. `medium` needs +1.2 GB and took 7–8 s per
  sentence on this PC's CPU; the Pi will be slower. `small` is configured for
  the Pi but may still be too slow for conversation.
- RAM: the home screen used ~150 MB here; Whisper dominates once loaded.

### D.5 Configuration
1. Keys were replaced on 2026-11-15. Cerebras needs billing enabled and ElevenLabs needs the real API key (not its ID) if you want them.
2. Enter them in **Grown-ups → AI providers** (or `.env`, one `name=value` per
   line: `groq_api_key`, `gemini_api_key`, `cerebras_api_key`, `elevenlabs_api_key`).
   `.env` is git-ignored; keys are never written to `app_config.json`.
3. Pick the first provider with `"ai_provider"` in `config/app_config.json`.
4. Voice: `"robot_voice": "male" | "female"`; `"tts_preferred": "auto" | "edge" | "elevenlabs"`.
5. While online: `py -3.11 scripts\prewarm_speech_cache.py` (re-run after adding a child or changing voice).
6. Whisper size: `"whisper_model": "base" | "small" | "medium"`.

### D.6 Remaining limitations
- Cloud replies were checked on a handful of sentences only, by reading them —
  not by a native-speaker review or with a real child. Seen in that sample:
  one reply addressed a boy in the feminine ("خدي"), replies lean on
  endearments, and a Whisper mishearing ("معاك" → "معارك") made Wanees offer
  a "battle game".
- A full spoken turn is slow: Arabic ≈ 15 s (Whisper 7.5–8.6 s + AI 1.6–2.0 s
  + voice 5.2–5.8 s), English ≈ 11 s (2.2 + 1.5 + 7.4), measured on this PC.
- Lasting memory (added 2026-11-15): the AI reports at most one lasting fact per
  reply ("the cat is called Lulu"); up to 40 per child are stored on the robot
  (`child_facts` table) and the 15 most recent go into every prompt. Parents
  read, add and delete them in **Robot & privacy → Privacy**. Nothing is noted
  while "Remember conversations" is off or when a reply raises a parent alert.
  Limits: it depends on the cloud model choosing what to note (the offline
  companion notes nothing); a fact is never corrected automatically if it
  stops being true; facts are not removed by the history retention period —
  only by the parent.
- Voice mood (added 2026-11-15): live replies stay on the free Egyptian voice,
  coloured only by speed and pitch. Fixed phrases can have an acted ElevenLabs
  take (`scripts/build_expressive_voice.py`), which means **two different
  voices** unless the ElevenLabs voice chosen sounds close to the free one —
  a consistency risk for an autistic child that a person must judge by ear.
  "Lively voice" in **Sensory** switches all of it off; slow speech also
  keeps the voice even. ElevenLabs is no longer used for live speech unless
  `"tts_preferred": "elevenlabs"` (it would spend the free allowance in a day).
- Fixed 2026-11-15: a child's stored voice style overrode every caller, so
  Calm Zone / bedtime "very slow" speech was not slow.
- Natural Egyptian voice needs internet for anything not cached; edge-tts is an
  unofficial service and broke once already.
- Synthesis is slow when not cached (≈ 3.5 s per phrase on average here).
- Lip movement is animated, not driven by the real audio signal.
- Speech cannot be interrupted by the child's voice (barge-in): the microphone
  is closed while Wanees speaks. Tapping Talk / Stop interrupts.

---

## E. Research
See `docs/RESEARCH_REPORT.md` — 12 sources, what each contributed and the
file where it was implemented, plus what was searched for and not found.

---

## F. Feature testing report

**How things were tested**
- *Auto* = `py -3.11 -m unittest discover -s tests` — 74 tests, temporary
  database, Qt offscreen, simulated body.
- *Real run* = `scripts/demo_capture.py` — the real window on Windows with real
  speakers; screenshots in `docs/screenshots/`.
- *Live* = a real call to the real service or device on this PC.

| Feature | Test performed | Result | Remaining problems |
|---|---|---|---|
| Startup to face | Auto boot test + real run | PASS | 7.9 s to home; splash included |
| Robot face (11 expressions) | Auto paint at 3 sizes; eased transitions; no motion when off; real run | PASS | Mouth not audio-synchronised |
| Screen transitions | Real run across 14 screens | PASS | — |
| Screen sizes | Auto: 800×480, 1024×600, 1280×800, 1920×1080 (home) | PARTIALLY TESTED | Only the home screen was size-tested; legacy tool screens assume ≥ 1200×750 |
| Full-screen / kiosk | — | NOT TESTED | Ran windowed only |
| AAC home row | Auto (6 cards, break first, RTL) + real run | PASS | — |
| AAC categories ≤ 6, none lost | Auto | PASS | — |
| AAC "play" / "sad" examples | Auto + real run | PASS | — |
| Yes/No offers, refusal respected | Auto + real run | PASS | — |
| Break → quiet mode → back | Auto + real run | PASS | — |
| Help → parent alert | Auto | PASS | Alert is on-robot only (banner + speech + log); no phone notification |
| Stop → sound and body halt | Auto (simulated body) | PASS | Real motors untested |
| AAC customisation, protected cards | Auto | PASS | Editor UI tested for add only |
| Quick AAC on every activity | Auto + real run | PASS | Sits over a corner of older screens |
| Scan mode with head nods | Existing QA script only | PARTIALLY TESTED | Not tested with the new row and a real camera |
| Parent gate (hold + PIN) | Auto: hold works, tap ignored | PARTIALLY TESTED | PIN dialog not exercised |
| State machine | Auto (5 tests) + real run log | PASS | — |
| Cloud AI connectivity | Live calls, new keys, 2026-11-15 | **PARTIALLY TESTED** | Groq PASS (0.9–2.9 s), Gemini PASS (2.1–8.8 s), Cerebras FAIL 402, ElevenLabs FAIL (key ID given instead of key); OpenRouter/Anthropic/OpenAI/Ollama have no key — not tested |
| Egyptian Arabic AI replies | Live, 6 sentences | **PASS** | Egyptian dialect, short; one feminine form to a boy; not reviewed by a native speaker or child |
| English AI replies | Live, 4 sentences | **PASS** | |
| Conversation context (cloud) | Live, 3-turn recall in ar and en | **PASS** | "فاكر أنا بحب إيه؟" → cats; "favourite thing" → trains |
| Memory across sessions | Live, real ConversationEngine, new engine on same child | **PASS** | Recalled the cat's name from the last 3 stored exchanges; older facts are not kept |
| Full voice loop (speech → Whisper → cloud AI → Egyptian voice) | Live, synthetic speech, 2 ar + 1 en | **PARTIALLY TESTED** | Works; ≈ 15 s ar, ≈ 11 s en; one mishearing changed the reply; no real child, speaker not played |
| Safety filter with cloud on | Live, Arabic self-harm sentence | **PASS** | Answered locally, parent alert raised, nothing sent |
| "Cloud AI off" / "don't remember" switches | Live | **PASS** | Local reply only; 0 chat rows stored |
| Lasting facts across sessions | Live on Groq and Gemini, ar + en, **all chat history deleted** before the second session; 4 automated tests | **PASS** | Recalled pet's name, offered the favourite food, suggested known interests; moods ("sad today") were correctly not stored; Gemini hit its free rate limit once and the chain fell back to Groq |
| Parent view of remembered facts | Automated + real-window screenshot `28_privacy_memory.png` | **PASS** | Add, delete one, forget all |
| Voice mood (free voice) | 5 automated tests; live synthesis with raised/lowered pitch | **PARTIALLY TESTED** | Speed and pitch follow the face expression (excited +12 % / +16 Hz … comfort −5 % / −6 Hz). Files are produced; **nobody has listened to them yet** |
| Acted ElevenLabs takes of fixed phrases | Automated (record once, replay without key, per-voice, parent switch); live: 10 sample files in 2 voices with the v3 model | **PARTIALLY TESTED** | Full set recorded 2026-11-15 in the voice the owner chose by ear (Brian): 82 phrases, 0 failures; all 82 confirmed to be the file the speech path plays, with no new synthesis; not yet heard inside the running app |
| ElevenLabs key | Live | **PASS** (speech only) | Restricted key: cannot list voices or read the remaining allowance |
| Provider screen shows saved keys | Automated | **PASS** | It read the JSON instead of `.env`, showed "needs key", and an empty Save would have erased a key |
| Groq retired-model recovery | Live (404 → model list → new model) | **PASS** | |
| Per-child memory | Auto: AAC enters history; cache per child | **PASS** | |
| Offline fallback | Live (all providers failing) + auto | PASS | Rule-based only |
| Provider circuit breaker | Live: 25 s → 5.9 s first, 0.01 s after | PASS | — |
| Safety filter (Arabic + English) | Auto + live | PASS | Keyword-based |
| Cloud AI parent switch | Auto | PASS | — |
| Microphone initialisation | Live: device opened, level read | PASS | — |
| Speech recognition — English | Live: TTS audio → Whisper `small` | PASS | Synthetic voice, not a child |
| Speech recognition — Egyptian Arabic | Live: 3 sentences → Whisper `medium` | PARTIALLY TESTED | Small errors ("النهارده" misheard); synthetic adult voice; no real child speech |
| TTS — Egyptian Arabic | Live synthesis + playback in real run | PASS | Online unless cached |
| TTS — English | Live | PASS | — |
| Offline speech cache | Live: 173 phrases built; replayed in real run | PASS | Not tested with the network physically off |
| Interrupting speech | Auto (`say` stops previous speech) | PARTIALLY TESTED | No voice barge-in |
| Volume / mute / ducking / quiet | Auto (5 tests) + live playback | PASS | Loudness not measured with a meter |
| Audio device selection | Live: devices listed | PARTIALLY TESTED | Switching not exercised |
| All sound effects and soundscapes | Live: 5 effects + 6 soundscapes played | PASS | Judged by code (peak ≤ 0.30, fades), not by ear |
| Camera initialisation | Live: opened in 0.34 s, 640×480, 24 fps | PASS | — |
| Camera selection / missing camera | Live: index 1 and 99 handled | PASS | — |
| Live emotion screen | Auto: constructs and opens | PARTIALLY TESTED | Not watched with a person in front of it |
| Emotion inference | Live: 234 held-out images | PASS (works) | **48 % accurate** — treat as a hint only |
| Photo import | Live: 3 photos, corrupt file, no-face image | PASS | File dialog itself not driven |
| Games — all 8, intro to finish | Auto + real run (2 games) | PASS | — |
| Games — logic, every level | Auto: 7 games × 3 levels × 15 seeds; memory | PASS | — |
| Games — double tap, wrong answers | Auto | PASS | — |
| Games — sound, speech | Real run | PASS | — |
| Games — restart, return home | Auto | PASS | 45 s auto-return timer checked as armed, not waited out |
| Calm Zone | Auto + real run | PASS | Legacy layout; English labels |
| Visual schedule | Auto (persist, reopen, speech) + real run | PASS | — |
| Parent hub / status | Auto + real run | PASS | — |
| Robot & privacy settings | Auto (save live) + real run (6 tabs) | PASS | Delete-history buttons not clicked |
| Parent dashboard (existing) | Constructs; opened in boot test | PARTIALLY TESTED | Contents not re-verified |
| Child profiles | Auto: create, delete | PASS | Setup wizard not driven |
| Database migrations | Auto + the real database upgraded | PASS | — |
| Logging | Real run log | PASS | — |
| Startup / shutdown | Real run (0.02 s close) | PASS | — |
| Failure recovery | Auto (found and fixed a real hang) | PARTIALLY TESTED | Camera unplug mid-use not tested |
| Other 18 tool screens (story, journal, rewards, timer, …) | Construct; a few opened | PARTIALLY TESTED | Not individually exercised; still partly English |
| Hardware abstraction | Auto: simulator, clamping, Pi backend refuses without pins | PASS | — |
| Physical movement | — | **NOT TESTED** | Simulation only |
| Sensors | — | **NOT TESTED** | Simulated values only |
| Raspberry Pi | — | **NOT TESTED** | No Pi involved |

---

## G. Performance (measured on this Windows PC only)

| Measurement | Value | How |
|---|---|---|
| Process start → face on screen | 7.9 s | real run, includes splash |
| RAM, home screen | 152 MB | real run (mic and camera off) |
| RAM after visiting 14 screens | 184 MB | real run |
| CPU, idle on the face | 2.2 % of one core | 5 s average |
| Card tap → voice starts (cached) | 160–190 ms | real run |
| Greeting audio after home appears (cached) | 0.37 s | real run |
| TTS synthesis, not cached | 4.7–5.7 s single phrase; ≈ 3.5 s average over 90 | live |
| Whisper `medium` load / Arabic sentence | 28.6 s / 7–8 s, +1.2 GB | live, CPU |
| Whisper `small` load / English sentence | 1.4 s / 1.9 s, +270 MB | live, CPU |
| Emotion model — Keras | 61 ms/face, +443 MB, 24 s load | live |
| Emotion model — TFLite | 5.6 ms/face | live |
| Camera | open 0.34 s, 24 fps capture | live |
| AI reply, all providers dead | 5.9 s first, 0.01 s after | live |
| AI reply, Groq (new key) | 0.9–2.9 s | live |
| AI reply, Gemini (new key) | 2.1–8.8 s | live |
| Full spoken turn, Arabic / English | ≈ 15 s / ≈ 11 s | live, synthetic speech |
| Shutdown | 0.02 s | real run |

Not measured: cloud AI latency (no key), audio output latency in ms, anything
on the Pi, CPU during camera inference.

---

## H. Raspberry Pi 5 readiness

**Ready (written, tested on Windows)**
- Platform detection; kiosk forced on the Pi.
- HAL with a Pi backend that never drives without configured pins.
- Cross-platform camera open (V4L2), TFLite emotion path, Whisper size by CPU.
- Offline speech cache; reduced-motion defaults; self-restarting launcher.
- `deploy/setup_pi.sh`, `deploy/requirements-pi.txt`, autostart entry.

**Tested on Windows only:** everything.

**Needs the real Pi**
- That `setup_pi.sh` runs clean (PySide6, PyAudio, pygame, LiteRT wheels on aarch64).
- Whisper speed for Arabic — decide `small` vs `base` vs cloud STT.
- Audio device names, microphone gain, echo between speaker and mic.
- Camera (USB vs CSI: a CSI camera may need `picamera2`, which is **not** implemented).
- Touchscreen behaviour, kiosk, autostart, thermal behaviour.
- Motors and sensors, after you enter the wiring.

**Hardware assumed:** Pi 5 (8 GB), 64-bit Bookworm, display, USB microphone,
speaker, camera, H-bridge motor driver, optional HC-SR04 and bumper.

**Install**
```bash
git clone <repo> wanees && cd wanees
bash deploy/setup_pi.sh
# add API keys:  nano .env
.venv/bin/python scripts/prewarm_speech_cache.py
# wiring:        nano config/hardware_config.json   (then "motion_enabled": true)
sudo reboot
```

**Known limitations:** no `picamera2`; one drive type (differential H-bridge);
no battery reading; no encoder feedback or navigation — the body can make
small bounded gestures, it cannot plan a path.

---

## I. Instructions

**Run on Windows:** double-click `run_wanees.bat` (uses Python 3.11).
`set WANEES_WINDOWED=1` first for a window instead of full screen. Esc exits.

**Grown-up area:** press and hold the ⋯ button on the face for 1.5 s, enter the PIN.

**Test**
```bat
py -3.11 -m unittest discover -s tests            :: 74 tests, ~16 s
py -3.11 scripts\qa_import_sweep.py
py -3.11 scripts\qa_screen_construction.py
py -3.11 scripts\qa_core_engines.py
py -3.11 scripts\demo_capture.py ar               :: real window + screenshots + metrics
```
Single areas: `py -3.11 -m unittest tests.test_core.GameEngineTests` (or
`AACTests`, `AudioTests`, `StateMachineTests`, `HardwareTests`,
`tests.test_ui.ShellTests`, …).

**AI providers, local models, Egyptian speech:** section D.5.
Whisper models download automatically on first use (already present on this PC).

**Deploy on the Pi / restore the backup:** sections H and B.

---

## J. Change log (chronological)

1. Found the real project (`Grad project Computer app`); full backup; git baseline + tag.
2. Audit; ran the existing QA scripts (all passing).
3. Research pass.
4. Renamed ARIA → Wanees everywhere; adopted and migrated the database.
5. Database: migrations, robot prefs, AAC, schedule, interaction log tables.
6. Platform detection, HAL (simulated + Pi), hardware config with null pins.
7. Robot state machine.
8. Audio manager; TTS and soundscapes routed through it.
9. Phrase cache.
10. AAC vocabulary, interpreter, per-child board.
11. Local companion; cloud switch; per-child cache; Arabic safety triggers; cloud-vision gate.
12. Conversation engine: scripted speech, privacy gates, state sync, mic back-off.
13. Interaction controller.
14. New face; new home screen.
15. Main window integration; parent hub; quick-AAC overlay; robot settings.
16. Visual schedule made persistent.
17. Games rebuilt on a tested engine; new picture board.
18. Test suite written — it immediately caught a crash-on-boot in the new home
    screen and a blocking error dialog; both fixed.
19. Live tests: edge-tts found broken → upgraded; German voice names fixed.
20. Live AI test: all keys dead → circuit breaker, Cerebras model discovery.
21. Offline phrase cache built (173 phrases).
22. Live STT test → negation bug and wake-word spelling fixed.
23. Live camera / model test → fabricated fallback removed; TFLite path added.
24. Calm Zone made functional; music volume fixed.
25. Real-window run → one face on all screens; corner overlap in games fixed;
    microphone paused on parent screens.
26. Pi scripts updated; documentation written.

---

## Not done / incomplete (and why)

| Item | Reason |
|---|---|
| Cerebras and ElevenLabs | Cerebras account returns 402; the ElevenLabs value in `.env` is a key ID, not a key |
| Removing the old keys from git history | Destructive rewrite of a pushed repo — your decision |
| Anything on a Raspberry Pi | No Pi available in this work |
| Real motors and sensors | No wiring information exists in the project; pins deliberately not invented |
| CSI camera (`picamera2`) | Not implemented |
| Natural offline Egyptian TTS model | None verified at Pi size |
| Local LLM | No measured evidence it would be good enough in Egyptian Arabic |
| Voice barge-in | Needs echo cancellation |
| Audio-driven lip sync | Mixer does not expose live levels for the speech channel |
| Remote parent alert | No notification channel exists; alert is on the robot only |
| German card and game text | Falls back to English |
| Gendered Arabic for the child | No gender field in the profile; child-addressed lines use the masculine |
| 18 older tool screens | Still construct and open, but were not redesigned, individually tested or fully translated |
| Old "More" dashboard on the child's home | Moved to the grown-up area (still reachable by voice) |
| Binary documents and icon art | Still say ARIA |
