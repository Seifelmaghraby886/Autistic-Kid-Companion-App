# Wanees OS — ونيس
**The operating system of an AI companion robot for autistic children.**

When the robot starts, its face appears. A child talks to Wanees with large
picture cards (AAC) or by voice; Wanees answers out loud in Egyptian Arabic or
English, shows it on his face, and opens games, a calm zone and a visual
schedule. Parents get a separate, PIN-protected area with full control over
sound, privacy and content.

Developed on Windows; the target is a Raspberry Pi 5 inside the robot.
*(Formerly "ARIA OS".)*

> **Status:** cloud conversation works through Groq and Gemini (re-tested
> 2026-11-15); Cerebras and ElevenLabs are not usable yet; nothing has been
> run on a Pi; no motor has been driven.
> The honest, detailed picture is in **[docs/ENGINEERING_REPORT.md](docs/ENGINEERING_REPORT.md)**.

## Run (Windows)
```bat
run_wanees.bat                 :: Python 3.11, full screen. Esc exits.
set WANEES_WINDOWED=1          :: (optional) run in a window
```
Grown-ups: press and hold the ⋯ on the face for 1.5 s, then enter the PIN.

## Test
```bat
py -3.11 -m unittest discover -s tests       :: 64 tests, temporary database, nothing moves
py -3.11 scripts\demo_capture.py ar          :: real window, screenshots, metrics
```

## Layers

| Layer | Where |
|---|---|
| Robot face | `ui/robot_face.py` |
| Home (face + AAC row) | `ui/shell.py` |
| AAC | `aac/` · `ui/aac_overlay.py` · `ui/communication_board.py` |
| Interaction controller | `core/interaction.py` |
| Robot state machine | `core/robot_state.py` |
| Conversation / voice loop | `core/conversation.py` · `core/intent_router.py` |
| AI | `ai/multi_provider.py` (cloud) · `ai/local_companion.py` (offline) · `ai/safety_filter.py` |
| Speech | `speech/stt_engine.py` · `speech/tts_engine.py` · `speech/phrase_cache.py` |
| Audio | `audio/audio_manager.py` · `audio/sound_garden.py` |
| Games | `games/engine.py` (rules) · `ui/games.py` (screen) |
| Calm zone / schedule | `ui/calm_zone.py` · `ui/visual_schedule.py` |
| Camera / emotion (uncertain, opt-in) | `vision/` · `core/emotion_monitor.py` |
| Hardware abstraction | `hardware/` · `config/hardware_config.json` |
| Parent area | `ui/parent_hub.py` · `ui/robot_settings.py` · `ui/parent_dashboard.py` |
| Database + migrations | `database/db_manager.py` |
| Platform (dev / robot) | `core/platform_info.py` |
| Pi deployment | `deploy/` · `run_wanees.sh` |

UI code never touches motors, the mixer or the AI providers directly — it goes
through the interaction controller, the audio manager and the hardware layer.

## Configure
- **AI keys:** Grown-ups → AI providers, or `.env` (git-ignored).
- **Voice:** `"robot_voice"`, `"tts_preferred"` in `config/app_config.json`.
- **Offline Egyptian voice:** `py -3.11 scripts\prewarm_speech_cache.py` while online.
- **Per child:** Grown-ups → Robot & privacy (sound, microphone, camera,
  cloud AI, memory, AAC cards, schedule).
- **Robot wiring:** `config/hardware_config.json` — every pin is empty and
  motion is off until you fill it in.

## Raspberry Pi 5
```bash
bash deploy/setup_pi.sh
```
See section H of the engineering report for what still has to be verified on
the real device.

## Documents
- `docs/ENGINEERING_REPORT.md` — audit, every change, AI architecture, test table, measurements, limitations
- `docs/RESEARCH_REPORT.md` — sources and where each idea was implemented
- `docs/screenshots/` — the real app, step by step
- `legacy_prototype/` — the earlier prototype and the replaced v1 screens (not used by the app)
