# WANEES/ARIA app audit and Raspberry Pi 5 deployment options for its AI components

Scope note: Part A is a read-only audit of the code at `C:/Users/Seif/Desktop/Grad project Computer app` (branch `wanees-os`, Dec 2026). Code facts are cited by file path, not URL. No API keys were read or copied; `.env` was not opened; key fields in `config/app_config.json` were printed redacted. Part B is web research; every external claim has a URL. Numbers from secondary blogs or unclear methods are marked UNVERIFIED.

The project's own measurements (Windows laptop, RTX 3050 4 GB, Python 3.11, supplied by the project owner, not re-run here) are labelled **[project test, Windows laptop]**.

---

## Q1. What does the current app use for each component, and how do the components communicate?

### Takeaway
WANEES is a single-process PySide6 (Qt Widgets) app. A Qt-signal voice loop runs mic → Silero-VAD endpointing → STT chain → intent router → cloud LLM chain (JSON reply) → TTS chain → mic again. All memory is in a local SQLite file (WAL mode). Heavy work runs on Python daemon threads and returns results to the UI through Qt signals. EgypTalk is the only out-of-process component: it is a NeMo subprocess that talks JSON lines over stdin/stdout.

### Cited Findings (codebase)

**Entry and structure**
- `main.py` (1,457 lines) builds the kiosk window (`showFullScreen()` when `kiosk_mode` is true; `WANEES_WINDOWED=1` forces a normal window). It creates the `ConversationEngine` for the child and, only if the parent enabled them, the camera `EmotionMonitor` and `FaceInput`. Navigation goes through a `_navigate` map of screens — `main.py`.
- Mode detection: `core/platform_info.py` reads `/proc/device-tree/model`. It gives "robot" mode on a Raspberry Pi and "dev" mode otherwise, and `WANEES_MODE` overrides it. The hardware layer is `hardware/simulated.py` or `hardware/pi_hardware.py`; the Pi one uses gpiozero + lgpio and keeps motors off until `config/hardware_config.json` has pins and `motion_enabled: true`.
- Launchers: `run_wanees.bat` and `run_wanees.sh`. The `.sh` restarts on abnormal exit (3 s delay, gives up after 5 tries).
- `deploy/setup_pi.sh` installs apt packages: portaudio19-dev, libasound2-dev, espeak-ng, Noto fonts, libxcb-cursor0, v4l-utils, python3-lgpio. It then creates a venv with `--system-site-packages`, installs `deploy/requirements-pi.txt` (no TensorFlow; opencv-python-headless; gpiozero), installs `ai-edge-litert` with `tflite-runtime` as fallback, sets `reduce_motion`, `kiosk_mode`, `auto_start_child` and `whisper_model=small`, and adds an XDG autostart `.desktop` entry.
- `docs/ENGINEERING_REPORT.md` says outright: "Nothing has run on a Raspberry Pi. Everything below was done on Windows."

**AI / LLM ("thinking") — `ai/multi_provider.py`, `ai/claude_client.py`**
- Entry point: `get_wanees_response()`. Order of steps:
  1. Input safety filter.
  2. If the parent switched `cloud_ai_enabled` off, the rule-based offline responder `ai/local_companion.py` answers.
  3. Build the system prompt.
  4. Check the per-child response cache (first turn only).
  5. Walk the provider chain.
  6. Drop repeated sentences against history (one retry with a "no-repeat" note).
  7. Output safety filter.
  8. Egyptian polish (`ai/egyptian_polish.py`) when the language is Arabic.
  9. Strip audio tags for screen text; `reply_spoken` keeps them for TTS.
  10. Store the `remember` fact.
- Chain order depends on the active `ai_provider`. Example for "anthropic": Anthropic → Groq → Cerebras → Gemini → OpenRouter → OpenAI → Ollama. For "groq": Groq → Cerebras → Gemini → OpenRouter → Anthropic → OpenAI → Ollama. Every provider can be switched off in `providers_enabled` (`core/provider_control.py`), and the engines re-read the config on every request.
- Current config (`config/app_config.json`, keys redacted):

  | Setting | Value |
  |---|---|
  | `ai_provider` | `anthropic` |
  | `anthropic_model` | `claude-opus-5-5` |
  | `groq_model` | `openai/gpt-oss-120b` |
  | `gemini_model` | `gemini-2.5-flash` |
  | `cerebras_model` | `gpt-oss-120b` |
  | `openrouter_model` | `meta-llama/llama-3.3-70b-instruct:free` |
  | `openai_model` | `gpt-4o-mini` |
  | `ollama_model` | `llama3.2:3b` (Ollama disabled) |

- Groq rotates through free models `["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"]`. A model that hits a 429 is parked for 60 s. Decommissioned model names are auto-replaced by querying `client.models.list()`. `reasoning_effort` is "low" for gpt-oss. Client timeout is 12 s with `max_retries=0`.
- Circuit breaker: a rate limit parks the provider for 60 s. Auth/payment errors park it for 900 s; other errors for 45 s. If every provider fails, `local_companion.reply()` answers (rule-based intents in Egyptian Arabic and English; "a few microseconds per reply").
- Claude client: Anthropic SDK `client.beta.messages.create` with prompt caching. The system prompt is split at `### RIGHT NOW` into a cached stable block and a volatile block. Other settings: `output_config={"effort": "low"}` for live chat, a server-side fallback beta, timeout 45 s, `max_retries=1`, and a refusal returns `None` so the chain falls through.
- Response contract: `ai/prompt_builder.py` asks for JSON with these fields:
  - `reply`, `face_expression`, `tts_style`, `suggested_activity`
  - `comfort_mode`, `parent_alert`, `memory_update`, `remember`, `reason`
- `ai/response_parser.py` repairs malformed JSON, falls back to a regex that pulls out just `reply`, caps `reply` at 600 characters and `remember` at 140.
- Prompt rules: Egyptian colloquial only, never MSA. Short sentences, set by `communication_level`. At most 2 short sentences plus one question. Up to 15 child facts and a 400-character memory summary are injected.
- Safety (`ai/safety_filter.py`): keyword lists in English and Egyptian Arabic, plus normalisation. Dangerous triggers return a safety response. Output mentioning diagnosis, disorder, treatment or medication is replaced. Parent-alert triggers set `parent_alert` and `comfort_mode`.
- `generate_text()` (stories, coach, parent summary) and `generate_vision()` (cloud VLM emotion, `vision/vlm_emotion.py`) use the same providers. The VLM path is privacy-gated by the parent setting `cloud_vision_enabled` (default off), and the child's name is never sent.

**Speech-to-text — `speech/stt_engine.py`, `speech/egyptalk.py`, `speech/egyptalk_worker.py`**
- Capture uses PyAudio: 16 kHz mono int16, a ~0.45 s noise-floor calibration before listening, then per-chunk RMS.
- VAD is Silero, loaded from `faster_whisper.vad.get_vad_model()`, over a rolling 0.5 s window (`VAD_WINDOW_BYTES = 8192*2`). Speech means probability ≥ 0.5 to start, ≥ 0.35 to continue, and RMS ≥ 60. If the model fails to load, an RMS threshold takes over.
- Auto-stop needs all of: speech heard, silence ≥ `silence_seconds=1.7`, a minimum speech span, and ≥ 0.2 s of accumulated speech. Hard cap: `max_record_seconds=20`.
- Pre-processing (`prepare_audio`): DC removal, an ~80 Hz first-order high-pass, silence trim with a 0.35 s margin, and level normalisation.
- STT order comes from `stt_order(lang)`:
  - Arabic default: **ElevenLabs Scribe → EgypTalk → Whisper → Google**.
  - Other languages: Google → Whisper → ElevenLabs.
  - The Test Lab can override it via the `stt_order` config. The first engine that returns words wins.
- ElevenLabs Scribe: HTTP POST to the ElevenLabs STT API with `model_id` `scribe_v1` (`scribe_v2` selectable), `language_code`, and child-specific key terms (`keyterms_for(child_id)`), with a 30 s timeout.
- EgypTalk-ASR-v2 (NAMAA-Space, CC-BY-4.0, NeMo FastConformer hybrid):
  - Runs in a **separate Python environment with NeMo + newer PyTorch**, as a persistent subprocess. Protocol is JSON lines over stdin/stdout (`{"path":...}` → `{"text":..., "sec":...}`).
  - Loaded with `ASRModel.restore_from(..., map_location="cpu")` and transcribed under `torch.inference_mode()`.
  - Default paths are hard-coded Windows paths (`C:\Users\...\wanees_asr_test\Scripts\python.exe`, `...\asr-egyptian-nemo-v2.0.nemo`) and can be overridden with `egyptalk_python` / `egyptalk_model`. It is preloaded in the background, and each request has a 30 s timeout.
- Whisper: faster-whisper `WhisperModel(size, device="cpu", compute_type="int8")`, cached once.
  - Size: "medium" for Arabic and "small" otherwise on PC. **On ARM it switches automatically to "small" for Arabic and "base" otherwise.**
  - Settings: `beam_size=5`, `vad_filter=True` (threshold 0.35, min silence 900 ms), and a dialect prompt.
  - A hallucination filter drops phrases like "thanks for watching".
- Google: `SpeechRecognition.recognize_google`, online and free.

**Text-to-speech — `speech/tts_engine.py`, `speech/phrase_cache.py`**
- Order:
  1. A pre-recorded "acted" ElevenLabs take, if cached.
  2. The phrase cache (MP3 on disk, keyed by SHA-1 of voice|rate|text; only phrases ≤ 220 characters; LRU-trimmed at 150 MB).
  3. **ElevenLabs** live, model `eleven_turbo_v2_5` (`LIVE_MODEL`), or `eleven_v3` for acted lines when `live_acting` is on. The voice ID comes from config. On quota or key errors ElevenLabs rests for 30 min.
  4. **edge-tts**: `ar-EG-ShakirNeural` (male default) or `ar-EG-SalmaNeural`. Speed is the rate setting and mood maps to rate/pitch.
  5. **pyttsx3** offline. It uses SAPI5 on Windows; on Linux it uses espeak-ng, which `setup_pi.sh` installs.
- Playback is MP3 through the pygame mixer. The `phrase_cache.py` docstring says: "No open, Raspberry-Pi-sized TTS model speaks natural Egyptian Arabic yet". `scripts/prewarm_speech_cache.py` pre-generates the fixed vocabulary (AAC replies, greetings, game prompts) so these work offline in the same voice.

**Voice loop and state — `core/conversation.py`, `core/auto_listening_engine.py`, `core/robot_state.py`**
- `AutoListeningEngine` states: IDLE → GREETING → LISTENING → HEARD → THINKING → SPEAKING → (OPENING a tool | LISTENING), plus PAUSED, COMFORT and ERROR.
- `ConversationEngine` owns STT, intent routing (`core/intent_router.route`), the AI call and TTS. The UI only subscribes to its signals (`state_changed`, `user_said`, `wanees_replied`, `navigate_requested`, `comfort_triggered`, ...).
- AI and TTS run on `threading.Thread` daemons. A TTS watchdog QTimer resumes listening if speech hangs. History is the last 12 messages.
- **The design is half-duplex:** "never open the mic while Wanees speaks". `RobotStateMachine.can_listen()` is false while SPEAKING. There is no barge-in and no acoustic echo cancellation in code.
- `RobotStateMachine` has activity states (IDLE, INTERACTING, PLAYING, COMFORT_MODE, QUIET_MODE) plus voice phases (LISTENING, THINKING, SPEAKING) and a transition table.
- `core/companion.py`: reminders before appointments, follow-ups within 6 h, morning and evening check-ins. Answers are stored.
- `core/daily_summary.py`: collects the day's data and asks Claude (effort medium/high) for a parent summary. Without cloud it writes a factual summary.
- `core/devlog.py`: 20,000-entry ring buffer teeing stdout/stderr, thread exceptions, Qt warnings and `logging`, shown in the developer console.

**Vision — `vision/`**
- Camera: `vision/camera.py` uses OpenCV `VideoCapture` with DirectShow on Windows and **V4L2 on Linux**, then the default backend. `config/device_config.json` sets 640x480.
- Face detection: OpenCV Haar cascade `haarcascade_frontalface_default.xml` with histogram equalisation (`vision/face_detector.py`).
- Face identification: an LBPH or descriptor-matching recogniser with enrolment images in `models/faces/<child_id>/` (`vision/face_id.py`).
- **Emotion model** (`ml_training/train_emotion_model.py`, `ml_training/training_report.json`, `models/`):
  - Architecture: **MobileNetV2** (ImageNet weights, frozen base at first) + GAP → BN → Dropout 0.4 → Dense 256 → BN → Dropout 0.3 → Dense 128 → Dropout 0.2 → Dense 6 softmax.
  - Input 96×96×3 RGB.
  - Labels: anger, fear, joy, neutral, sadness, surprise.
  - Data: three zips merged by `ml_training/prepare_datasets.py`: "Autism emotion recogition dataset.zip", "Facial Emotion Recognition Dataset for Children wi[th autism].zip" and "archive.zip". Split is 1,532 train / 326 validation / 337 test images (file count of `combined_dataset/`).
  - **Recorded test accuracy is 44.2%** (best val 45.7%, 29 epochs), per `training_report.json`.
  - Files: `emotion_model.h5` 13.8 MB; `emotion_model.tflite` 2.9 MB, converted with `tf.lite.Optimize.DEFAULT` (dynamic-range quantisation).
  - Runtime: the predictor uses `ai_edge_litert` or `tflite_runtime` with `num_threads=2` when available, otherwise Keras. Readings are smoothed over 5 s and need confidence ≥ 0.6 (`app_config.json`).
  - Ambient emotion observation is off by default (`ambient_emotion_enabled=False`, plus the parent pref `emotion_observation`).

**Database — `database/db_manager.py`, `database/wanees.db`**
- SQLite with `timeout=15` and `PRAGMA journal_mode=WAL`. Tables: parents, children, child_preferences, device_settings, voice_settings, sessions, emotion_logs, chat_logs, ai_memory, settings, robot_prefs, aac_custom_cards, aac_hidden_cards, schedule_items, interaction_log, child_facts, child_details, reminders, checkins, daily_summaries.
- Memory tables (columns):

  | Table | Columns |
  |---|---|
  | `chat_logs` | chat_id, child_id, timestamp, user_message, wanees_reply, detected_emotion, suggested_activity, comfort_mode |
  | `child_facts` | fact_id, child_id, fact, source, created_at, last_seen |
  | `ai_memory` | child_id, memory_summary, favorite_interaction, last_topic, last_comfort_strategy, updated_at |
  | `child_details` | child_id, key, value (parent questionnaire) |
  | `reminders` | reminder_id, child_id, title, emoji, due_at, remind_before_min, ask_after_min, repeat, reminded_at, followed_up_at, outcome, created_at |
  | `checkins` | checkin_id, child_id, day, kind, question, answer, asked_at, answered_at |
  | `daily_summaries` | child_id, day, text, source, created_at |

- Current row counts: chat_logs 180, sessions 199, emotion_logs 92, child_facts 2, checkins 3, daily_summaries 1.

**UI — `ui/`**
- Plain Qt Widgets with custom `QPainter` drawing and `QPropertyAnimation`/`QTimer`. No QML, no OpenGL, no QtWebEngine. `ui/video_player.py` is the only QtMultimedia user.
- Screens:
  - `ui/shell.py`: home screen, the robot face plus one row of picture cards.
  - `ui/robot_face.py`: animated cartoon face, ~0.4 s easing, no flashing.
  - `ui/games.py`: a four-step game routine.
  - `ui/calm_zone.py`, `ui/visual_schedule.py`.
  - `ui/parent_care.py`: questionnaire, reminders, daily summary, ElevenLabs voice picker, colours.
  - `ui/test_lab.py`: side-by-side STT/LLM/TTS testing and setting the STT order.
  - `ui/dev_console.py`.

### Inferences
- The communication model is simple, robust and Pi-agnostic: Qt signals plus daemon threads, one SQLite file, HTTP to cloud APIs. On a Pi it should move over unchanged apart from the specific engines below.
- Even on the PC the default "brain" is a frontier cloud model (Claude Opus 5.5), so LLM quality does not depend on the Pi at all. The Pi decision only affects offline and fallback behaviour and latency.

### Gaps
- No timing logs from a real Pi exist. The project's own report says nothing has been run on one.

---

## Q2. What already works well, and what is Windows-specific vs Pi-ready?

### Takeaway
Pi-ready already: the voice-loop architecture, provider chain and circuit breakers, Silero VAD endpointing, the phrase cache, SQLite memory, platform detection, V4L2 camera opening, the TFLite emotion path and the Pi setup script. Windows-specific or Pi-risky: EgypTalk (NeMo + PyTorch subprocess with hard-coded Windows paths), Whisper "small" on Arabic (slow on a Pi), the PySide6 PyPI wheel on Bookworm (glibc), pygame/PyAudio audio routing under PipeWire, and Camera Module 3 through OpenCV V4L2.

### Cited Findings

**Project measurements [project test, Windows laptop, RTX 3050 4 GB, Python 3.11; owner-supplied]**

STT, 20 synthetic Egyptian clips made with edge-tts voices, clean and noisy:

| Engine | CER clean | CER noisy | Time per clip | Notes |
|---|---|---|---|---|
| ElevenLabs Scribe v1 | 5.6% | 8.6% | 1.3 s | cloud |
| Whisper medium (faster-whisper, CPU int8) | 9.0% | 12.5% | 7.1 s | |
| EgypTalk-ASR-v2 (NeMo FastConformer hybrid, CPU) | 8.9% | 11.0% | 0.24 s | load ~45 s; model 437 MB |

TTS, ~70-character Egyptian sentence:

| Engine | Time |
|---|---|
| ElevenLabs v3 | 4.3 s |
| ElevenLabs multilingual v2 | 1.8 s |
| ElevenLabs flash v2.5 | 1.2 s |
| ElevenLabs turbo v2.5 | 0.7 s |
| edge-tts | 12.6 s (one run) |
| Gemini Flash TTS | 3.6 s whole-file; ~1.8 s to first streamed audio; free tier 10 requests/day |

LLM:
- Groq gpt-oss-120b (low reasoning): 0.7–2 s per reply, but free-tier per-minute token limits are hit after a few turns.
- Groq qwen/qwen3.8-27b: 1.6 s.
- Gemini fallback: 4–8 s.

VAD: Silero takes 1.6 ms per 64 ms chunk on the laptop CPU.

**Windows-specific / Pi risks found in code**
- `speech/egyptalk.py` defaults to `C:\Users\...\wanees_asr_test\...` paths. It needs a second Python environment with NeMo and a newer PyTorch. `CREATE_NO_WINDOW` is accessed via `getattr`, so that call is safe on Linux.
- `deploy/requirements-pi.txt` pins `PySide6>=6.6.0` from PyPI. Since 6.8.1 the aarch64 PyPI wheels need glibc 2.39, but Raspberry Pi OS Bookworm ships glibc 2.36 — [Qt Forum](https://forum.qt.io/topic/161232/why-does-pyside6-need-glibc-2-39-since-6-8-1-on-aarch64); [PyPI PySide6](https://pypi.org/pypi/PySide6). piwheels lists PySide6 builds for Bullseye, Bookworm and Trixie (up to 6.11.1, 2026-05-13) — [piwheels](https://www.piwheels.org/project/pyside6/). Raspberry Pi OS images based on Debian Trixie exist — [piwheels blog](https://blog.piwheels.org/2025/10/debian-trixie).
- pyttsx3 on Linux falls back to espeak-ng, which `setup_pi.sh` installs. Its quality for Egyptian Arabic is far below edge-tts or ElevenLabs (inference; not measured).
- `vision/camera.py` opens cameras through OpenCV V4L2. That suits a USB webcam. A CSI Camera Module 3 normally goes through libcamera/Picamera2 (UNVERIFIED whether plain `cv2.VideoCapture(0, CAP_V4L2)` gives usable frames from CM3 on a Pi 5; see Gaps).

**Works well and should be kept**
- The provider chain with circuit breakers and retired-model auto-discovery (`ai/multi_provider.py`).
- The JSON reply contract plus the robust parser.
- Prompt caching for Claude.
- Silero VAD endpointing with the 1.7 s pause and noise calibration.
- The phrase cache and pre-warm script, which is the only path to an offline Egyptian voice today.
- The rule-based `local_companion` offline fallback.
- SQLite WAL memory schema; privacy gates (`cloud_ai_enabled`, `cloud_vision_enabled`, `remember_conversations`).
- Half-duplex voice loop with the TTS watchdog.
- Test Lab for engine A/B testing.
- `run_wanees.sh` restart loop.

### Inferences
- EgypTalk is the best local Egyptian STT the project has: near-Whisper-medium accuracy at roughly 30× lower latency on the laptop CPU. It is worth porting to the Pi, but as ONNX (sherpa-onnx or onnxruntime) rather than full NeMo/PyTorch (see Q3).
- The emotion CNN (44% test accuracy on 6 classes) is the weakest component. It is small enough for the Pi CPU (2.9 MB TFLite, 96×96 input), so the problem is accuracy, not deployment.
- Haar-cascade face detection is cheap but dated. YuNet (`cv2.FaceDetectorYN`) or MediaPipe BlazeFace are drop-in CPU alternatives (no Pi 5 fps figures found; see Q3 Gaps).

### Gaps
- Not checked here: whether the pygame mixer plus PyAudio work correctly under PipeWire on Bookworm/Trixie with the chosen USB devices. This needs on-device testing.

---

## Q3. Measured inference speeds on Raspberry Pi 5 for the candidate local components

### Takeaway
On a Pi 5 CPU:
- Small LLMs are usable only at 1B (~10–17 tok/s, UNVERIFIED blog figures). 3B models run at ~4.6–5.5 tok/s (measured by Jeff Geerling), which is too slow for a snappy child conversation.
- Whisper tiny/base run roughly at or above real time; Whisper small is below real time.
- Piper TTS runs faster than real time, but has no Egyptian voice.

No Pi 5 benchmark exists for Egyptian/Arabic ASR. EgypTalk via ONNX is the most promising local Arabic option but is untested on a Pi.

### Cited Findings

**LLMs on the Pi 5 CPU**

| Model | Speed | Source |
|---|---|---|
| Llama 3.2 3B, Pi 5 8 GB | 4.61 tok/s, 13.9 W peak | [geerlingguy/ai-benchmarks](https://raw.githubusercontent.com/geerlingguy/ai-benchmarks/master/README.md) |
| Llama 3.2 3B, Pi 5 16 GB | 4.88 tok/s | same |
| Llama 3.2 3B, Pi 500+ 16 GB | 5.55 tok/s | same |
| DeepSeek R1 14B, Pi 5 16 GB | 1.20 tok/s | same |
| Llama 3.2 1B Q4_K_M | ~17 tok/s in one 2026 test, ~11 tok/s in another (UNVERIFIED) | [SpecPicks](https://specpicks.com/reviews/raspberry-pi-5-local-llm-llama-cpp-tokens-per-second-2026); [Stratosphere research note](https://stratospherelinuxips.readthedocs.io/en/develop/immune/research_rpi_llm_performance.html) |
| Qwen 2.5 3B | ~8 tok/s (llama.cpp) vs ~5 tok/s (Ollama) (UNVERIFIED) | same sources |
| Llama 3.2 3B, other blogs | 3–9 tok/s (UNVERIFIED) | [LocalAIMaster](https://localaimaster.com/blog/llm-raspberry-pi-5) |

- Geerling's page does not state quantisation for its Ollama rows. Its llama-bench example uses Llama-3.2-3B-Instruct Q4_K_M.
- llama.cpp is reported about 10–20% faster than Ollama on a Pi 5 (UNVERIFIED) — [DEV Community](https://dev.to/baretensor/llamacpp-vs-ollama-on-raspberry-pi-the-performance-trade-off-nobody-talks-about-4hg0).
- Peer-reviewed-style source: an arXiv evaluation of LLM inference on single-board computers exists — [arXiv 2511.07425](https://arxiv.org/html/2511.07425v1). Its figures were not extracted here.

**ASR on the Pi 5**
- Whisper tiny with faster-whisper: ~2–3 s for a 10 s clip on a Pi 5 8 GB. Original Python Whisper: ~6 s for 10 s (UNVERIFIED blog) — [fast.io guide](https://fast.io/resources/openclaw-raspberry-pi-speech-recognition-offline-voice-agent/).
- whisper.cpp on a Pi 5 (UNVERIFIED): tiny is faster than real time; base is around real time with `-t 4`; small is below real time and suited to batch use — [PromptQuorum](https://www.promptquorum.com/power-local-llm/local-whisper-stt-comparison-2026). This conflicts with a report that whisper.cpp "noticeably lags" faster-whisper on Raspberry Pi — [GoTranscript](https://gotranscript.com/public/testing-openai-whisper-on-raspberry-pi-5-for-real-time-transcription).
- A SEC'25 slide deck (Pi 4/5) finds faster-whisper faster than original Whisper and recommends tiny.en and base.en for Pis — [SEC25 slides](https://botyue.github.io/docs_25/paper_slides/SEC25_RaspPi_slides.pdf).
- Moonshine's own benchmark lists Moonshine Medium Streaming at ~802 ms latency on a Pi 5. This is a vendor figure and English-centric — [Moonshine benchmarks (search snippet; page later returned HTTP 410)](https://www.mintlify.com/moonshine-ai/moonshine/models/benchmarks).
- sherpa-onnx lists Raspberry Pi as a supported platform — [sherpa-onnx README](https://cdn.jsdelivr.net/gh/k2-fsa/sherpa-onnx@master/README.md).
- sherpa-onnx documents exporting NeMo CTC models to ONNX with an int8 quantisation script — [sherpa-onnx NeMo export](https://k2-fsa.github.io/sherpa/onnx/pretrained_models/offline-ctc/nemo/how-to-export.html).
- Community exports of FastConformer-**Hybrid** checkpoints use only the CTC head, and one notes that dynamic int8 produces ConvInteger nodes ONNX Runtime cannot run, so static QDQ quantisation with calibration data is needed — [OpenVoiceOS FastConformer ONNX](https://huggingface.co/OpenVoiceOS/stt_en_fastconformer_hybrid_large_pc_onnx).
- An Arabic FastConformer CTC ONNX export exists on Hugging Face (community, unvetted) — [HF hamdanfatah19/kotes](https://huggingface.co/hamdanfatah19/kotes).
- An RK3588 table (not a Pi 5) gives whisper tiny 29.79 s, base 48.57 s and small 141.86 s for a long file. Do not use it as Pi 5 data — [Turing Pi](https://turingpi.com/whisper-cpp-piper-tts-arm64-turing-pi-rk3588/).

**TTS on the Pi 5**
- Piper medium voices run in real time on the Pi 5 CPU, under 1 s for a short sentence (tested on Bookworm, April 2026) — [PiDIYLab](https://pidiylab.com/text-to-speech-raspberry-pi-piper/).
- RTF ≈ 0.192 and 0.54 s for a short sentence (UNVERIFIED secondary) — [LocalAIMaster Piper guide](https://localaimaster.com/blog/piper-tts-setup-guide).
- The project's own research found Piper's only Arabic voice (`ar_JO-kareem`) to be Jordanian/MSA, not Egyptian (`docs/RESEARCH_REPORT.md`).

**Vision on the Pi 5**
- No CPU fps benchmark was found that compares MediaPipe BlazeFace, YuNet and Haar on a Pi 5.
- MediaPipe hand pipelines accelerated on the Hailo-8L AI Kit reach 22–25 fps with two hands (three models) — [element14 / AlbertaBeef](https://community.element14.com/technologies/ai-machine-learning/b/blog/posts/accelerating-the-mediapipe-models-on-raspberry-pi-5-ai-kit).
- Google provides a Raspberry Pi example for its MediaPipe face detector — [Google AI Edge](https://developers.google.com/edge/mediapipe/solutions/vision/face_detector/python).
- A TensorFlow vs TFLite benchmark on the Pi 5 exists — [Hackster](https://www.hackster.io/news/benchmarking-tensorflow-and-tensorflow-lite-on-raspberry-pi-5-b9156d58a6a2). No figures were extracted.

### Inferences (from file sizes and the cited speeds; not measured)
- **Local LLM:** a 1B Q4 model (~0.8 GB) answers a 40-token child reply in roughly 3–4 s of decode plus prompt processing of a long system prompt. WANEES's system prompt (persona + facts + rules) is large, so prompt processing on the CPU could dominate. Use 1–1.5B only as an *offline fallback*. Keep Claude/Groq as the main brain.
- **EgypTalk (437 MB .nemo)** exported as ONNX CTC (fp32, likely ~400–450 MB; int8 static ~120 MB) should fit easily in 8 GB, and probably in 4 GB alongside the app. Its 0.24 s/clip on the laptop CPU suggests about 1 s per sentence on a Pi 5 (an inference from typical laptop-to-Pi CPU ratios). This must be benchmarked.
- **Whisper small int8** on Arabic (the current Pi default in code) is likely several seconds per utterance and less accurate than EgypTalk. Whisper base/tiny are fast but weak on Egyptian Arabic. Make EgypTalk-ONNX the offline STT and keep Whisper as the last local fallback or drop it.
- The **emotion TFLite** (2.9 MB, 96×96 MobileNetV2) is a few hundred MFLOPs per face, which is trivial for a Pi 5 CPU at a few Hz. No accelerator is needed.
- **RAM budget (8 GB, estimated):**

  | Component | Estimate |
  |---|---|
  | OS + desktop | ~0.6–1 GB |
  | PySide6 app + OpenCV | ~0.3–0.5 GB |
  | Silero VAD | <50 MB |
  | EgypTalk ONNX | ~0.5–1 GB at runtime |
  | Emotion TFLite | <50 MB |
  | Optional 1B LLM | ~1–1.5 GB |
  | Total | ~3–4 GB |

  On 4 GB: drop the local LLM or use 0.5B. 16 GB adds headroom only (Geerling shows ~equal speed for 8 vs 16 GB: 4.61 vs 4.88 tok/s).

### Gaps
- No Pi 5 benchmark for any Arabic or Egyptian ASR model (Whisper, EgypTalk, FastConformer) was found. The project's own research reached the same conclusion (`docs/RESEARCH_REPORT.md`).
- No authoritative Piper RTF on a Pi 5, and no Pi 5 CPU fps for MediaPipe, YuNet or a MobileNet expression CNN.
- No Pi 5 numbers for Gemma 2B/3 1B were retrieved. The Raspberry Pi blog covers LiteRT + Gemma on Pi but was not fetched — [Raspberry Pi news](https://raspberrypi.com/news/mastering-edge-ai-on-raspberry-pi-with-litert-and-gemma).

---

## Q4. What can the Hailo AI HAT+ / AI HAT+ 2 (Hailo-10H), the AI Kit and Coral accelerate, and at what price?

### Takeaway
The AI HAT+ 2 (Hailo-10H) is real: announced 15 Jan 2026, 40 TOPS INT4, 8 GB on-board RAM. It runs small 1–1.5B LLMs via hailo-ollama, and its vision performance is about equal to the 26-TOPS AI HAT+. Its list price is now $200 (it launched at $130). For WANEES's needs (a 1B LLM gives weak Egyptian Arabic; vision is already light) it is optional. The Hailo-8/8L AI HAT+ ($70/$110) only helps vision. Coral has poor Python 3.11 support.

### Cited Findings
- **AI HAT+ 2 specs:** Hailo-10H, "40 TOPS (INT4)", "8GB of dedicated on-board RAM". Launch models: DeepSeek-R1-Distill 1.5B, Llama 3.2 1B, Qwen2.5-Coder 1.5B, Qwen2.5-Instruct 1.5B, Qwen2 1.5B, with larger models "being readied".
- **AI HAT+ 2 software:** hailo-ollama, Open WebUI, Hailo Dataflow Compiler (LoRA fine-tuning), the hailo-apps repo, and libcamera/rpicam-apps/Picamera2 integration. Vision performance is "broadly equivalent" to the 26-TOPS AI HAT+. Launch price was $130 on 15 Jan 2026 — [Raspberry Pi news](https://www.raspberrypi.com/news/introducing-the-raspberry-pi-ai-hat-plus-2-generative-ai-on-raspberry-pi-5/).
- **AI HAT+ 2 current page:** "Available now for $200". It mentions sample models for "speech to text, translation, or visual scene analysis" (Whisper not named), fits a Pi 5 with the Active Cooler via a 16 mm stacking header, and conforms to the HAT+ spec — [Raspberry Pi product page](https://raspberrypi.com/products/ai-hat-plus-2). A July 2026 product brief also lists $200 (search snippet) — [product brief PDF](https://pip-assets.raspberrypi.com/categories/1319-raspberry-pi-ai-hat-2/documents/RP-009655-MM-6-raspberry-pi-ai-hat-plus-2-product-brief.pdf).
- **AI HAT+ 2 retail:** SparkFun still lists $130 — [SparkFun](https://www.sparkfun.com/raspberry-pi-ai-hat-2.html). Heise links the pricing to high RAM prices — [heise](https://heise.de/-11136612).
- **AI HAT+ 2 LLM speed vs Pi 5 CPU:** no measured tokens/s was retrieved. The Tom's Hardware review and the Hackster review could not be fetched (truncated / 403) — [Tom's Hardware review](https://www.tomshardware.com/uk/raspberry-pi/raspberry-pi-ai-hat-plus-2-review); [Hackster review](https://www.hackster.io/news/gen-ai-on-your-raspberry-pi-a-hands-on-review-of-the-raspberry-pi-ai-hat-2-3c829a8894dd).
- **AI HAT+ (Hailo-8L 13 TOPS / Hailo-8 26 TOPS):** from $70; 13 TOPS $70, 26 TOPS $110 — [Raspberry Pi AI HAT+](https://www.raspberrypi.com/products/ai-hat/); [Tom's Hardware](https://www.tomshardware.com/uk/raspberry-pi/raspberry-pi-release-higher-performance-ai-hat-13-and-26-tops-variants).
- **AI Kit:** the Hailo-8L M.2 AI Kit is no longer in production; buyers are directed to the AI HAT+ — [Raspberry Pi AI Kit](https://raspberrypi.com/products/ai-kit). It was reviewed as "13 TOPS for $70" — [Jeff Geerling](https://jeffgeerling.com/blog/2024/testing-raspberry-pis-ai-kit-13-tops-70).
- **Hailo-8 YOLO figures:** yolov8n 270 FPS and yolov8s 128 FPS are vendor accelerator-only figures, not Pi 5 end-to-end — [Waveshare](https://www.waveshare.com/product/ai/boards-kits/raspberry-pi/hailo-8-acce-a.htm).
- **Coral:** official PyCoral wheels stop at Python 3.9, and tflite-runtime is described as unmaintained. Community builds (feranick) or Docker are the workarounds on Bookworm's Python 3.11 — [DEV Community](https://dev.to/jmolinasoler/google-coral-edge-tpu-on-python-312-ubuntu-2404-what-actually-works-3mmf); [Ultralytics guide](https://docs.ultralytics.com/guides/coral-edge-tpu-on-raspberry-pi). PCIe Coral can work on a Pi 5 with extra hardware — [Jeff Geerling](https://www.jeffgeerling.com/blog/2023/pcie-coral-tpu-finally-works-on-raspberry-pi-5/).

### Inferences
- WANEES's vision load (one face, 6-class CNN at a few Hz, Haar or YuNet detection) does not need an NPU, so a Hailo-8/8L HAT is not justified for the current features.
- The AI HAT+ 2 would give a faster *offline* 1–1.5B LLM. These models are weak at Egyptian colloquial Arabic and child-safe persona control, so their value is limited to an offline fallback that is better than rule-based. Weigh this against $130–200. Whether Hailo can run EgypTalk/FastConformer is unknown.

### Gaps
- Measured Hailo-10H tokens/s and TTFT, and whether its speech-to-text samples are Whisper and support Arabic, were not verified.

---

## Q5. Which WANEES tasks should run locally vs in the cloud on a Pi 5, and what is the minimum offline functionality?

### Takeaway
Run on the Pi:
- Mic capture and Silero VAD endpointing.
- The phrase-cached voice.
- Offline STT (EgypTalk as ONNX).
- Face detection and the emotion CNN.
- SQLite memory.
- The UI, games, AAC and the rule-based offline companion (optionally a 1B LLM fallback).

Keep in the cloud: the main LLM (Claude / Groq chain), ElevenLabs Scribe as first-choice STT, and live ElevenLabs/edge-tts synthesis of new sentences. No open Pi-sized model speaks natural Egyptian Arabic.

### Cited Findings
- Cloud STT is the most accurate and fastest on the laptop: Scribe has 5.6% CER at 1.3 s per clip [project test, Windows laptop].
- Cloud TTS: ElevenLabs Turbo v2.5 takes 0.7 s [project test, Windows laptop]. The only Piper Arabic voice is Jordanian/MSA (`docs/RESEARCH_REPORT.md`).
- A Pi 5 CPU runs 3B LLMs at ~4.6 tok/s — [geerlingguy/ai-benchmarks](https://raw.githubusercontent.com/geerlingguy/ai-benchmarks/master/README.md). The cloud LLM replies in 0.7–2 s [project test].
- Offline already works in code:
  - rule-based `local_companion`;
  - phrase cache plus `prewarm_speech_cache.py` for fixed AAC/game/greeting phrases;
  - espeak-ng via pyttsx3 as the last TTS;
  - Whisper as local STT;
  - local emotion TFLite;
  - all SQLite memory and parent features;
  - a factual daily summary without the cloud (`core/daily_summary.py`).

### Inferences
- **Minimum offline mode (recommended):**
  - Speech: VAD → EgypTalk-ONNX → intent router + `local_companion` → phrase-cache audio. Uncached sentences fall back to espeak-ng; a better option would be pre-generating more phrase variants.
  - Unchanged offline: AAC, games, calm zone, schedule, reminders and check-ins.
- **Online mode:** keep the current chains and change only the Arabic STT order on the Pi to Scribe → EgypTalk-ONNX → (Whisper base/small optional) → Google.
- **Latency:** cloud STT (~1.3 s) + Claude/Groq (0.7–2 s) + Turbo TTS (0.7 s) + the 1.7 s endpointing pause gives ≈ 4.4–5.7 s from end of speech to first audio. Streaming TTS or sentence-level TTS would cut the perceived delay. The pause length is the largest single fixed cost.

### Gaps
- Real Pi network round-trip times and edge-tts latency (12.6 s in one laptop run looks anomalous) need measuring on the device.

---

## Q6. PySide6, audio (PipeWire/ALSA, echo cancellation, mic arrays), camera, stability and thermals on the Pi 5

### Takeaway
- **PySide6:** use Raspberry Pi OS Trixie (or piwheels/apt builds). PyPI aarch64 wheels from 6.8.1 need glibc 2.39, which Bookworm (2.36) lacks. The app uses plain QWidgets/QPainter, which suits the Pi.
- **Echo cancellation:** the current design is half-duplex, so none is needed today. For future barge-in, use a ReSpeaker XVF3800 USB array (on-chip AEC) or PipeWire's WebRTC echo-cancel module (less reliable across separate mic and speaker devices).
- **Thermals:** use the Active Cooler. A bare Pi 5 throttles under sustained load.

### Cited Findings
- **PySide6 glibc:** PySide6 ≥ 6.8.1 aarch64 wheels need glibc 2.39, and Bookworm has 2.36 — [Qt Forum](https://forum.qt.io/topic/161232/why-does-pyside6-need-glibc-2-39-since-6-8-1-on-aarch64). The 6.12.0 aarch64 wheel is tagged manylinux_2_39 — [PyPI](https://pypi.org/pypi/PySide6). piwheels has Bookworm (Python 3.11) and Trixie (Python 3.13) columns for PySide6 — [piwheels](https://www.piwheels.org/project/pyside6/).
- **Qt on labwc/Wayland:** a Qt (PyQt6) app under labwc with `QT_QPA_PLATFORM=wayland` showed runtime-dir and seatd warnings (community gist, 2025, Bookworm) — [gist](https://gist.github.com/probonopd/1c02750baf1bb161aac7e42941b6ed0a). This is a rough pointer only (UNVERIFIED for PySide6).
- **PipeWire echo cancellation:** the echo-cancel module creates virtual echo-cancel source/sink nodes and uses the WebRTC AEC (`aec/libspa-aec-webrtc`) by default — [PipeWire docs](https://docs.pipewire.org/page_module_echo_cancel.html). Users report it unreliable when the mic and speakers are different devices — [PipeWire issue 2165](https://gitlab.freedesktop.org/pipewire/pipewire/-/issues/2165) — and failing at 8 kHz — [PipeWire issue 3766](https://gitlab.freedesktop.org/pipewire/pipewire/-/issues/3766).
- **ReSpeaker XVF3800 USB 4-mic array:**
  - On-chip AEC, AGC, DoA, beamforming, VAD, noise suppression and de-reverberation; lists Raspberry Pi 5 as compatible; use the USB-firmware variant rather than I2S — [Seeed wiki](https://wiki.seeedstudio.com/respeaker_xvf3800_introduction/); [Seeed product](https://www.seeedstudio.com/ReSpeaker-XVF3800-USB-4-Mic-Array-With-Case-p-6490.html).
  - Prices vary: £38–48 at The Pi Hut — [The Pi Hut](https://thepihut.com/products/respeaker-xmos-xvf3800-ai-powered-4-mic-array-for-clear-voice-even-in-noise); $118.99 at Newegg — [Newegg](https://www.newegg.com/p/3C6-00UV-003W4).
- **Thermals:**
  - Pi boards start throttling at 80 °C and throttle further at 85 °C. Without cooling, a Pi 5 under extended load sits just above 85 °C, so it throttles continuously. With the Active Cooler, sustained load peaks at ~72 °C with the case lid off and ~74 °C with it on — [Raspberry Pi blog](https://www.raspberrypi.com/news/heating-and-cooling-raspberry-pi-5/).
  - At the 85 °C hard limit, performance can drop 30–50% — [Raspberry Pi thermal whitepaper](https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-010139-WP-1-Use-case-specific%20thermal%20performance%20of%20Raspberry%20Pi%20SBCs.pdf).
  - Third-party readings vary (55–63 °C with the cooler) — [DEV Community](https://dev.to/mahinshanazeer/raspberry-pi-5-thermal-showdown-active-cooler-vs-passive-cooling-2e2i); [52Pi wiki](https://wiki-md.52pi.com/docs/ER-0056).
  - The AI HAT+ 2 is designed to stack over the Active Cooler — [Raspberry Pi product page](https://raspberrypi.com/products/ai-hat-plus-2).
- **Power under load:** Pi 5 8 GB draws 13.9 W peak running Llama 3.2 3B on CPU — [geerlingguy/ai-benchmarks](https://raw.githubusercontent.com/geerlingguy/ai-benchmarks/master/README.md).

### Inferences
- **Recommended base image:** 64-bit Raspberry Pi OS Trixie. Install PySide6 from apt or piwheels instead of PyPI, and test both the Wayland (labwc) and `xcb` platforms with the kiosk full-screen window.
- **Audio:**
  - PyAudio/PortAudio and the pygame mixer go through the PipeWire ALSA/Pulse shims.
  - Pin devices by name; the app stores a numeric `microphone_id`, and those indices can change across reboots and USB re-enumeration.
  - A USB speakerphone or the XVF3800 (with its own output) keeps AEC in one device if barge-in is added.
- **Stability:**
  - Kept: the restart loop in `run_wanees.sh`; the TTS watchdog; SQLite WAL.
  - To add: a systemd user service with `Restart=on-failure` rather than XDG autostart; log rotation, since `wanees_os.log` and `crash.log` are currently plain files; a read-mostly root file system or overlayfs; and a heatsink plus Active Cooler.
  - A long-running NeMo/PyTorch subprocess on the Pi would be the heaviest memory consumer. An ONNX port avoids it.

### Gaps
- No source was found for Camera Module 3 specifics (sensor, autofocus, HDR) or for using CM3 through OpenCV V4L2 vs Picamera2 on a Pi 5. The Raspberry Pi camera documentation should be checked. The AI HAT+ 2 page confirms integration with the libcamera/rpicam-apps/Picamera2 stack.
- PySide6 performance on the Pi 5 (frame rate of `QPainter` animation at the kiosk resolution) has no published benchmark. It must be measured on the device.
- PipeWire echo-cancel was not validated specifically on a Pi 5.
