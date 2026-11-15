# Wanees — Research Report

What was reviewed before and during the Wanees OS rebuild, what each source
says, and exactly where its idea landed in the code.

**How to read this honestly**

- Every source below was looked up during this work (November 2026). For most
  of them I read the abstract, the project's own documentation or a
  bibliographic record — **not the full text**. Where a number comes from a
  secondary summary it is marked *(secondary)*. Check the original before
  quoting a figure in the thesis.
- Two things I looked for and did **not** find are listed at the end.
- Nothing here is a performance claim about Wanees. Wanees's own measured
  numbers are in `ENGINEERING_REPORT.md`.

---

## 1. Social robots for autistic children

### 1.1 Scassellati et al. — long-term in-home robot
- **Title:** Improving social skills in children with ASD using a long-term, in-home social robot
- **Authors / year:** Scassellati, Boccanfuso, Huang, Mademtzi, Qin, Salomons, Ventola, Shic — *Science Robotics* 3(21), 2018. DOI 10.1126/scirobotics.aat7544
- **Objective:** Can an autonomous robot deliver a month of daily social-skills practice at home?
- **Design:** 12 children aged 6–12; 30 minutes a day; child + caregiver + robot ("triadic"); games on emotional storytelling, perspective taking and sequencing.
- **Findings *(secondary)*:** improved joint attention after a month; caregivers reported less prompting.
- **Limitations:** small sample, one month, no control group.
- **Adopted in Wanees:**
  - Short, structured, repeatable game sessions → `games/engine.py` (4–6 rounds per game).
  - A sequencing game → `RoutineOrder` in `games/engine.py`.
  - The caregiver stays in the loop → parent hub + interaction log (`ui/parent_hub.py`, `db.log_interaction`).
- **Source:** <https://scazlab.yale.edu/news/groundbreaking-study-long-term-robotic-intervention-children-asd-published-science-robotics>

### 1.2 Clabaugh et al. — personalisation over a month
- **Title:** Long-Term Personalization of an In-Home Socially Assistive Robot for Children With Autism Spectrum Disorders
- **Authors / year:** Clabaugh, Mahajan, et al. (USC Interaction Lab) — *Frontiers in Robotics and AI*, 2019. DOI 10.3389/frobt.2019.00110
- **Objective:** Adapt challenge level and feedback to each child automatically.
- **Design:** 17 children aged 3–7, month-long home deployments, space-themed maths games; a hierarchical learner adjusts difficulty and feedback.
- **Findings:** every child improved on the targeted skills; families found the system useful.
- **Limitations:** maths content only; needs a month of data per child to adapt well.
- **Adopted in Wanees:** per-child, per-game difficulty that moves **gradually** —
  up after ≥ 80 % first-try answers, down below 40 % (`games.engine.next_level`,
  stored by `games.record_result`). Wanees uses a simple rule, not their
  reinforcement learner; that is a deliberate simplification.
- **Source:** <https://pmc.ncbi.nlm.nih.gov/articles/PMC7805891>

### 1.3 KASPAR — "minimally expressive" face
- **Title:** KASPAR — a minimally expressive humanoid robot for human–robot interaction research
- **Authors / year:** Dautenhahn, Nehaniv, Walters, Robins, Kose-Bagci, Mirza, Blow (Univ. of Hertfordshire) — *Applied Bionics and Biomechanics* 6(3-4), 2009. DOI 10.1080/11762320903123567
- **Key idea:** a deliberately *simple* face with few, clear expressions is easier for autistic children to read than a realistic one.
- **Limitations:** a research platform; expressiveness is hand-designed.
- **Adopted in Wanees:** the new face (`ui/robot_face.py`) has eyes, brows and a
  mouth only, 11 clearly different expressions, no decoration. The older
  "holographic" head with particles and neural-network lines was retired from
  every screen for this reason.
- **Source:** <https://uhra.herts.ac.uk/id/eprint/361/>

### 1.4 QTrobot (LuxAI)
- **What it is:** a commercial robot for autism education with a screen face.
- **Architecture (from LuxAI's documentation):** two computers — a Raspberry Pi
  drives the face, speakers, microphones and motors; a NUC/Jetson runs the
  heavy AI. Each capability is a separate service behind a hub.
- **Limitations for us:** two computers and a commercial price; Wanees has one Pi 5.
- **Adopted in Wanees:**
  - The face **is** the screen → home screen is the face (`ui/shell.py`).
  - Capabilities behind interfaces, not called directly from UI → `hardware/`
    (HAL), `audio/audio_manager.py`, `core/robot_state.py`, `core/interaction.py`.
  - Heavy AI off the Pi → cloud LLM when available, local fallback otherwise.
- **Source:** <https://docs.luxai.com/docs/v3/tutorials/software_overview>

### 1.5 Moxie (Embodied)
- **Source reviewed:** "Social and Emotional Skills Training with Embodied Moxie", arXiv 2004.12962 (2020).
- **Findings:** a preliminary study (N = 12, six weeks) reporting gains; the
  authors themselves call it preliminary and the company funded it.
- **Adopted in Wanees:** the general pattern only — a friendly face, short
  daily activities, a parent view. No claim is borrowed from it.
- **Source:** <https://arxiv.org/abs/2004.12962>

### 1.6 Pennisi et al. — systematic review
- **Title:** Autism and social robotics: A systematic review — *Autism Research* 9, 2016. DOI 10.1002/aur.1527
- **Findings *(abstract)*:** robots can elicit social behaviour and reduce
  repetitive behaviour during sessions; evidence is still thin and it is not
  shown that gains last outside the session.
- **Adopted in Wanees:** humility. Wanees is described as a companion and a
  communication aid, never as therapy or treatment. The output safety filter
  blocks diagnosis/treatment language (`ai/safety_filter.py`).

---

## 2. Emotion from faces — why Wanees treats it as uncertain

### 2.1 Barrett et al.
- **Title:** Emotional Expressions Reconsidered: Challenges to Inferring Emotion From Human Facial Movements
- **Authors / year:** Barrett, Adolphs, Marsella, Martinez, Pollak — *Psychological Science in the Public Interest* 20(1), 2019. DOI 10.1177/1529100619832930
- **Finding:** you cannot reliably read a person's emotion from their facial
  movements; the link varies by person, culture and situation.
- **Source:** <https://www.psychologicalscience.org/publications/emotional-expressions-reconsidered-challenges-to-inferring-emotion-from-human-facial-movements.html>

### 2.2 Rudovic et al.
- **Title:** Personalized machine learning for robot perception of affect and engagement in autism therapy — *Science Robotics* 3(19), 2018. DOI 10.1126/scirobotics.aao6760
- **Finding:** even a personalised, multimodal model (video + audio + physiology,
  35 children) agreed with human experts only about 60 % of the time.
- **Source:** <https://www.media.mit.edu/publications/personalized-machine-learning-for-robot-perception-of-affect-and-engagement-in-autism-therapy/>

### What this changed in Wanees
Wanees's own emotion model scores **48 % on held-out test images** (six
classes; measured in this work). Taken together with the two papers:

| Decision | Where |
|---|---|
| Emotion observation is **off** until a parent switches it on | `DEFAULT_ROBOT_PREFS["emotion_observation"]` in `database/db_manager.py` |
| The child's own card ("I am sad") always outranks the camera | `core/interaction.py` logs AAC feelings with confidence 1.0, source `aac` |
| The camera can only lead to an *offer* the child may refuse | `WaneesShell.show_comfort_offer` → yes / no cards |
| Wanees never mirrors a negative face back at a child | `_ALIASES` in `ui/robot_face.py` maps anger/fear/sadness → `comfort` |
| The screen says "might look…", "I am only guessing" | `ui/photo_emotion_test.py`, `ui/live_camera.py` |
| No model → "not available", never a made-up result | `UNAVAILABLE` in `vision/emotion_predictor.py` |

---

## 3. AAC (augmentative and alternative communication)

### 3.1 Ganz et al.
- **Title:** A meta-analysis of single case research studies on aided augmentative and alternative communication systems with individuals with autism spectrum disorders — *J. Autism Dev. Disord.*, 2012
- **Findings *(secondary)*:** 24 single-case studies; aided AAC had large
  effects, largest for communication; speech-generating devices and PECS were
  both highly effective. The authors warn the study count is small.
- **Adopted in Wanees:**
  - AAC is the primary interface, not a feature → the home screen's bottom row.
  - **Speech output** when a card is chosen (speech-generating-device model) →
    `InteractionController.select` → `ConversationEngine.say`.
  - First-person messages ("I want water") → `aac/vocabulary.py`.
- **Source (record):** <https://apps.asha.org/EvidenceMaps/Articles/ArticleSummary/61d9a90c-c4c8-439d-a6a1-74f6ac8b916b>

### 3.2 Design rules applied (standard AAC practice)
These are widely taught AAC principles rather than findings of one paper:

| Principle | Implementation |
|---|---|
| Few choices at a time | never more than six cards on screen — enforced by a test (`test_never_more_than_six_choices_anywhere`) |
| Stable positions (motor planning) | fixed card order; custom cards are appended, never inserted |
| The child can always refuse / stop / ask for help | `protected` cards cannot be hidden (`aac/store.py`); quick-AAC overlay on every activity (`ui/aac_overlay.py`) |
| Personal vocabulary | parent adds cards per child (`ui/robot_settings.py` → AAC cards) |
| Access without touch | scan mode: Wanees reads the cards, the child nods (`core/scan_mode.py`, existing, re-wired to the new row) |

---

## 4. Autism-friendly interface design

- **Sources:** "Designing Accessible Visual Programming Tools for Children with
  Autism Spectrum Condition" (arXiv 1911.07624), which summarises earlier
  guideline work (it cites Pavlov 2014 for simple, predictable structure and
  no automatic redirects); a 2026 Brazilian systematic mapping of accessible
  interfaces for autistic children (RBIE); Groba's guideline set.
  <https://arxiv.org/pdf/1911.07624> · <https://journals-sol.sbc.org.br/index.php/rbie/article/view/7245>
- **Recurring guidance:** simplicity, predictability, sensory control,
  customisation — and that tools rarely combine all of them.
- **Adopted in Wanees:**

| Guideline | Implementation |
|---|---|
| Predictable structure | every game runs the same four steps (`ui/games.py`); the card row returns home after 20 s idle |
| No flashing / sudden change | expressions ease over ~0.4 s (`RobotFace._tick`); ambient sound fades in; no particle effects on the child's screens |
| Sensory control | animation off/low/normal, per-channel volume, music and effects switches, quiet mode (`ui/robot_settings.py`, `audio/audio_manager.py`) |
| Customisation per child | `robot_prefs`, custom AAC cards, own schedule — all per child in the database |
| No automatic redirects | the one exception is documented: a *finished* game returns home after 45 s with no tap |

---

## 5. Speech technology for Egyptian Arabic (the hard requirement)

### 5.1 Candidates and what was found

| Candidate | Egyptian quality | Offline | Pi 5 | Licence / cost | Verdict |
|---|---|---|---|---|---|
| **Microsoft neural voices via `edge-tts`** (`ar-EG-ShakirNeural`, `ar-EG-SalmaNeural`) | True Egyptian-dialect voices. **Tested here**: natural. | No (online) | Yes (just network) | Free, but an *unofficial* endpoint that can change — it broke in the installed version and needed an upgrade | **Chosen** for Arabic, with a disk cache for offline |
| **ElevenLabs multilingual v2** | Arabic with a generic accent, not specifically Egyptian *(my assessment — not tested: the key lacks permission)* | No | Yes | Paid tiers; free tier limited | Kept as an option for non-Arabic; no longer first choice for Arabic |
| **Piper** (`ar_JO-kareem`) | The only Arabic voice found is Jordanian/MSA — **not Egyptian** | Yes | Yes, real-time | MIT engine; voice licences vary | Rejected for Arabic. Reasonable future offline voice for **English** |
| **Egyptian open models** — EGTTS (XTTS-v2 based), VoiceTut-TTS (Apache-2.0), NAMAA-Egyptian-TTS (MIT) | Promising, Egyptian-specific | Yes | **Not established** — these are large GPU-class models | Mixed; XTTS-based ones inherit a non-commercial licence | **Not adopted, not tested.** Worth evaluating on a PC with a GPU as a home-server voice |
| **espeak-ng / pyttsx3** | Robotic, MSA | Yes | Yes | Free | Last-resort fallback only |

Sources: <https://github.com/rany2/edge-tts> · <https://tts.ai/voices/piper-kareem-arabic/> ·
<https://huggingface.co/Aliabdo/VoiceTut-TTS> · <https://hface.pages.dev/NAMAA-Space/NAMAA-Egyptian-TTS> ·
<https://github.com/joejoe03/Egyptian-Text-To-Speech>

### 5.2 The decision: natural Egyptian voice online, cached for offline
No offline model I could verify speaks natural Egyptian Arabic at Pi size. So:

1. Arabic goes to the dedicated `ar-EG` neural voice.
2. Every short phrase is **cached on disk** (`speech/phrase_cache.py`).
3. The whole fixed vocabulary — AAC replies, offers, greetings, game prompts,
   offline-companion replies — is pre-generated by
   `scripts/prewarm_speech_cache.py` (90 Arabic + 83 English phrases, 3.9 MB).
4. Offline, those phrases play in the same Egyptian voice. Only *new*
   free-form sentences fall back to the robotic system voice.

This is an engineering workaround, and its limit is real: with no internet,
open conversation loses the natural voice.

### 5.3 Speech recognition
- **Whisper** (Radford et al., "Robust Speech Recognition via Large-Scale Weak
  Supervision", 2022 — cited from prior knowledge, not re-read here) through
  `faster-whisper`, already in the project.
- **Measured on this Windows PC (CPU):** Arabic `medium` model ≈ 7–8 s per
  short sentence and +1.2 GB RAM; English `small` ≈ 1.9 s and +270 MB.
  Egyptian test sentences were transcribed with small spelling errors.
- **Pi 5:** I found no trustworthy published benchmark for Arabic on a Pi 5.
  Blog-level sources suggest `tiny` is comfortably real-time and `small` is
  too slow for conversation. The code selects `small` for Arabic on ARM;
  **this must be measured on the real Pi** and may need `base` or cloud STT.
- **Voice activity detection:** Silero VAD (MIT, ~2 MB, < 1 ms per 30 ms chunk
  on one CPU thread) is the right tool and `faster-whisper` already bundles it
  (`vad_filter=True` is used). <https://github.com/snakers4/silero-vad>

### 5.4 Language model
- The existing multi-provider chain (Groq → Cerebras → Gemini → …) was kept:
  large hosted models handle Egyptian colloquial well when prompted, and the
  project already has an Egyptian prompt and an MSA→Egyptian post-filter.
- **Not verified in this work:** at the time of testing every configured key
  failed (invalid, leaked, or out of credit), so no cloud reply was produced.
- A local LLM on the Pi 5 (e.g. a 1–3 B-parameter model through Ollama) was
  considered and **not** adopted: I have no measurement of its Egyptian Arabic
  quality or speed on a Pi, and a weak dialect model talking to a child is
  worse than a small set of hand-written, correct replies. The local fallback
  is therefore rule-based (`ai/local_companion.py`).

---

## 6. Raspberry Pi and edge inference

| Finding | Source | Applied |
|---|---|---|
| Split "body" from "brain"; keep UI off the hardware | QTrobot docs | `hardware/` HAL; UI never touches GPIO |
| Pi 5 GPIO uses the RP1 chip; `gpiozero` + `lgpio` is the supported path | Raspberry Pi OS documentation (general knowledge, not re-verified) | `hardware/pi_hardware.py` uses `gpiozero` only |
| Full TensorFlow is heavy; TFLite is the edge format | measured here: Keras 61 ms/face, +443 MB, 24 s load vs TFLite 5.6 ms/face | `vision/emotion_predictor.py` prefers the 2.9 MB `.tflite` model |

---

## 7. Looked for and not found

- **Milo / Robots4Autism (RoboKind):** I found no peer-reviewed outcome
  evidence in my searches, only pricing. Nothing was adopted from it.
- **A Pi 5 benchmark for Whisper on Egyptian Arabic:** none found.
- **Pavlov (2014) and Valencia (2019) UI guideline papers:** found only as
  citations inside other papers, not the originals.
