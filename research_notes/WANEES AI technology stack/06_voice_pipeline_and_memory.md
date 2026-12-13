# Voice pipeline (Mic -> VAD -> STT -> LLM -> TTS -> playback) and conversation memory for WANEES/ARIA

Research date: 2026-12-12. Scope: Raspberry Pi 5 target, Python 3.11 + PySide6 + SQLite, child users, Egyptian Arabic / English / German.
Items marked UNVERIFIED were not confirmed from a primary source in this session.

Current-code baseline (read from the repo, not modified):
- `speech/stt_engine.py`: records until a 1.7 s pause (`silence_seconds=1.7`, `max_record_seconds=20`); energy threshold calibrated from a noise floor (`speech_threshold`, `keep_threshold` = 0.6 x threshold, min 80); Silero VAD is loaded through `faster_whisper.vad.get_vad_model()`; faster-whisper transcription uses `vad_filter=True` with `threshold=0.35, min_silence_duration_ms=900`, `no_speech_threshold=0.6`.
- `speech/tts_engine.py`: edge-tts -> mp3 file -> pygame mixer, played on a daemon `threading.Thread`, guarded by `_tts_lock`; it plays the whole reply as one file. There is no streaming by sentence.
- `core/robot_state.py`: a Qt `QObject` state machine with LISTENING/THINKING/SPEAKING that refuses LISTENING while SPEAKING ("would hear itself"). This is a software half-duplex gate, not echo cancellation.
- `core/conversation.py`: rolling `_history` capped at 12 messages, seeded from the last 6 `chat_logs` rows.
- `ai/multi_provider.py`: `drop_repeats()` removes sentences more than 82% similar (difflib) to the last 8 history entries.
- `database/db_manager.py`: WAL on, `foreign_keys=ON`, `PRAGMA user_version` migrations. Tables include `chat_logs`, `ai_memory` (one summary row per child), `child_facts` (indexed by child_id), `child_details`, `reminders`, `checkins` and `daily_summaries`. There is no FTS5, no encryption and no index on `chat_logs(child_id, timestamp)` (the last point is from reading the schema; an index may be created elsewhere).

---

## Q1. Which VAD and end-of-turn (endpointing) approach should be used?

### Takeaway
Keep Silero VAD and upgrade it to v6.x, ideally v6.3, which its maintainers say almost removes end-of-speech delay. Shorten the silence window and add a small multilingual semantic turn detector, Pipecat Smart Turn v3 (BSD-2, about 8 MB int8, supports Arabic and German). This replaces the fixed 1.7 s pause. TEN VAD is a credible lighter alternative, but its licence carries extra conditions. Picovoice Cobra is the premium option, but its free tier's commercial terms are unclear.

### Cited Findings
- Silero VAD is MIT-licensed, the JIT model is about 2 MB, and a "30+ ms" chunk takes "less than 1ms" on one CPU thread. ONNX "may even run up to 4-5x faster". It supports 8 kHz and 16 kHz and was trained on data from more than 6000 languages — [snakers4/silero-vad](https://github.com/snakers4/silero-vad). One README badge reads "CC BY-NC 4.0" while the text says MIT; the text says "Published under permissive license (MIT)" — [same](https://github.com/snakers4/silero-vad).
- Silero releases (years not shown on the page):
  - v6.0 reports "16% less errors on noisy real-life data" and "11% less errors on multi-domain validation". Its known issues include very high-pitched voices, which matters for children.
  - v6.2 reworked training, with claimed gains on "unusual, child, and cartoon voices" (no metrics).
  - v6.2.3 made torchaudio optional.
  - v6.3 found 160–256 ms pauses inside speech "91% of the time instead of 82%", and the "median delay drops from 64 ms to near zero". It is a drop-in replacement.
  — [Silero releases](https://github.com/snakers4/silero-vad/releases). PyPI lists 6.0.0, 6.1.0 and 6.2.0 — [PyPI 6.2.0](https://pypi.org/project/silero-vad/6.2.0/).
- The project currently gets Silero through `faster_whisper.vad.get_vad_model()`. Inference: that bundles whichever Silero version faster-whisper ships, possibly v5, so the v6 gains above apply only if the standalone `silero-vad` package or its ONNX file is used (UNVERIFIED which version faster-whisper bundles).
- TEN VAD:
  - Licence: "Apache 2.0 with additional conditions". The page does not spell out the conditions.
  - Speed: RTF 0.0086 against Silero's 0.0127 on a Xeon Gold 6348. No Raspberry Pi figures are given.
  - Size and input: the Linux library is 306 KB. It needs 16 kHz input with 10 ms or 16 ms hops, and `pip install ten-vad` has Linux arm64 wheels.
  - Comparison: the project claims Silero "suffers from a delay of several hundred milliseconds" at transitions and that TEN VAD has better precision, shown only as a PR-curve image.
  — [TEN-framework/ten-vad](https://github.com/TEN-framework/ten-vad)
- Pipecat defaults: Silero `start_secs=0.2`, `stop_secs=0.2`, with Smart Turn deciding end-of-turn, or a plain timeout (`user_speech_timeout=0.6`) as the simpler alternative. For noisy audio Pipecat recommends upstream noise removal (RNNoise, Krisp, ai-coustic) "over raising confidence/min_volume". Local VAD is "150-200ms faster than remote VAD services" — [Pipecat speech input](https://docs.pipecat.ai/guides/learn/speech-input).
- Smart Turn v3.x (v3.2 is the latest):
  - Licence: BSD-2-Clause code; the weights are described as open source, with no separate licence named.
  - Size: about 8M parameters, built on Whisper Tiny; the int8 CPU build is 8 MB.
  - Languages: 23, including Arabic and German.
  - Speed: "as little as 10ms on some CPUs, under 100ms on most cloud instances". No Raspberry Pi figure is given.
  - Input: up to 8 s of 16 kHz mono.
  — [pipecat-ai/smart-turn](https://github.com/pipecat-ai/smart-turn)
- LiveKit turn detector:
  - Multimodal `v1-mini` runs locally on CPU, "free to use in any context", and needs about 310–340 MB of RAM per copy. It covers 14 languages, including Arabic and German.
  - The text model (Qwen2.5-0.5B based, 396 MB, ~50–160 ms) is deprecated and does not list Arabic.
  - Licence: the LiveKit Model License, not OSI.
  - Defaults: min/max endpoint delay of 0.3/2.5 s with the multimodal model, otherwise 0.5/3.0 s.
  — [LiveKit turn detector docs](https://docs.livekit.io/agents/build/turns/turn-detector/)
- Picovoice: the pricing page lists Porcupine and Cobra under the $0 plan. Sources conflict on free-tier limits (3 users/month vs 1 MAU) and on commercial use. Picovoice's Jan-2025 blog heading reads "Free Plan for Non-Commercial Projects". Third-party sources put paid tiers at Foundation $6,000/yr and Enterprise $30,000/yr — [Picovoice pricing](https://picovoice.ai/pricing), [Picovoice free-tier blog](https://picovoice.ai/blog/introducing-picovoices-free-tier), [Activepieces 2026 summary](https://www.activepieces.com/blog/picovoice-pricing-2026-free-foundation-enterprise). The pricing page did not render for direct verification, so the exact figures are UNVERIFIED.

### Inferences
- Recommended stack:
  - Best free/OSS: Silero v6.3 standalone through onnxruntime (MIT), plus Smart Turn v3 (BSD-2).
  - Best free-tier: TEN VAD (Apache-2.0 with conditions; read the LICENSE before shipping a product) or the LiveKit `v1-mini` turn detector, though `v1-mini` costs about 330 MB of RAM and has a non-OSI licence.
  - Best premium: Picovoice Cobra (Foundation tier), or Krisp VIVA VAD/turn models through Pipecat (pricing UNVERIFIED).
- Suggested endpointing logic for children, who pause a lot mid-sentence:
  1. Silero reports silence after about 0.25–0.4 s.
  2. Run Smart Turn on the utterance so far.
  3. If it says the turn is complete, end it. If not, keep listening up to a hard cap of about 2.0–2.5 s.
  This replaces a fixed 1.7 s wait on every turn, which mostly costs latency on short, complete answers. The thresholds are engineering suggestions to tune; they are not sourced figures.
- Silero v6's known weakness on "very high-pitched voices" matters for child users. Test on recordings of the actual children.
- Do not use WebRTC VAD as the primary VAD. It is a GMM-based energy/spectral detector; Silero and TEN both claim better precision (see the TEN VAD PR curve). Licence/package details for py-webrtcvad are UNVERIFIED in this session.

### Gaps
- No measured Silero v6, TEN VAD or Smart Turn latency on a Raspberry Pi 5 was found. The project's own 1.6 ms/chunk figure was measured on the dev PC.
- Smart Turn accuracy on Egyptian Arabic or child speech is unknown, and the repo reports no per-language accuracy.
- The exact "additional conditions" in TEN VAD's licence were not read.

---

## Q2. Wake word: is hands-free activation feasible in Arabic?

### Takeaway
openWakeWord can be trained on synthetic TTS clips, runs 15–20 models on one Pi 3 core, and has Apache-2.0 code. However, its pretrained models are CC BY-NC-SA and it officially supports English only. An Arabic name like "ونيس" would need a custom model trained from Arabic TTS clips, which is feasible but unproven. Porcupine is the premium route; its Arabic support is UNVERIFIED.

### Cited Findings
- openWakeWord:
  - Licence: code is Apache-2.0; pretrained models are CC BY-NC-SA 4.0.
  - Speed: "a single core of a Raspberry Pi 3 can run 15-20 openWakeWord models simultaneously in real-time".
  - Language: "Currently, openWakeWord only supports English".
  - Training: models are trained on 100% synthetic TTS speech with a frozen shared feature extractor. The page recommends several thousand positive clips plus negative audio; the included models used about 30,000 hours.
  - Targets: under 5% false rejects and under 0.5 false accepts per hour.
  - Optional Speex noise suppression is available on Linux x86/arm64.
  - The last noted release is v0.6.0 (2024-02-11).
  — [dscripka/openWakeWord](https://github.com/dscripka/openWakeWord)
- Porcupine is included in Picovoice's free plan; for the terms, see the conflicts noted in Q1 — [Picovoice pricing](https://picovoice.ai/pricing).

### Inferences
- For an autism companion robot, a wake word may be unnecessary. Within a session, an always-listening turn loop with a push-to-talk/tap fallback is simpler and avoids false wakes. The wake word matters only for waking the robot from idle.
- Training-data route for Arabic: generate "ونيس"/"يا ونيس" clips with several Arabic TTS voices (edge-tts has Egyptian voices). Because the feature extractor is language-agnostic audio embedding, this is plausible (inference, UNVERIFIED).

### Gaps
- Porcupine's Arabic and German language support was not verified.
- microWakeWord (ESPHome) licence and Pi performance were not verified.
- No published Arabic custom-wake-word accuracy figures were found.

---

## Q3. How do we avoid hearing its own TTS (AEC), handle noise, and choose a microphone?

### Takeaway
The current "refuse LISTENING while SPEAKING" gate prevents self-hearing but makes barge-in impossible. True barge-in needs AEC: software AEC through the PipeWire `module-echo-cancel` (WebRTC AEC), or hardware AEC through a ReSpeaker XVF3800 USB array, which adds AEC, beamforming, DNN noise suppression, dereverb and DoA on-chip. For noise suppression, prefer RNNoise (light) or the XVF3800's on-chip NS over DeepFilterNet, which runs at 48 kHz and has no published Pi figure.

### Cited Findings
- PipeWire `libpipewire-module-echo-cancel` creates virtual "echo-cancel-capture source and echo-cancel-playback sink" nodes. The only supported backend is `aec/libspa-aec-webrtc`, which is also the default. Options include `aec.args`, `monitor.mode` (cancel against the default sink's monitor) and `node.latency` — [PipeWire echo-cancel docs](https://docs.pipewire.org/page_module_echo_cancel.html). The page does not list which `aec.args` exist, for example the noise-suppression flags.
- ReSpeaker XVF3800:
  - Mics: four PDM MEMS microphones.
  - On-chip processing: AEC, multi-beamforming, "dynamic and DNN-based noise suppression", 60 dB AGC range, dereverberation and DoA.
  - Interfaces: USB UAC 2.0 over USB-C, with firmware images for 16 kHz/6-channel and 48 kHz/2-channel, plus I2S mode. It works with Raspberry Pi OS (arecord/aplay steps are given).
  - The page claims "equal or better audio quality" than the XVF3000 (ReSpeaker USB 4-mic). No price is listed.
  — [Seeed XVF3800 wiki](https://wiki.seeedstudio.com/respeaker_xvf3800_introduction/)
- DeepFilterNet:
  - Licence: MIT or Apache-2.0.
  - Audio: 48 kHz full-band only ("only wav files with a sampling rate of 48kHz are supported" for the CLI).
  - Real-time use: a LADSPA plugin with "pipewire filter-chain integration for real-time noise reduction on your mic".
  - The repo shows no RTF or Raspberry Pi figures.
  — [Rikorose/DeepFilterNet](https://github.com/Rikorose/DeepFilterNet)
- Pipecat recommends noise removal upstream of the VAD (RNNoise, Krisp VIVA, ai-coustic) — [Pipecat speech input](https://docs.pipecat.ai/guides/learn/speech-input).

### Inferences
- Options for echo, noise and microphone:
  - Best premium: Krisp VIVA (UNVERIFIED pricing/Pi support).
  - Best hardware option: XVF3800, because the AEC reference is handled on-chip when playback goes through the device's own output. Confirm the playback routing in the Seeed docs (UNVERIFIED).
  - Best free software option: PipeWire echo-cancel (WebRTC AEC) plus RNNoise. RNNoise licence (BSD-3) and CPU cost are UNVERIFIED in this session; see [xiph/rnnoise](https://github.com/xiph/rnnoise).
  - NVIDIA Maxine is not applicable on the Pi (no NVIDIA GPU).
- Software AEC works only if TTS playback goes through the echo-cancel sink. pygame/SDL must output to the PipeWire default sink set to "Echo Cancellation Sink", and the mic must read from "Echo Cancellation Source".
- Even with AEC, keep a "barge-in confirmation" rule: interrupt TTS only if VAD sees speech for at least about 300 ms AND the AEC-processed energy exceeds a threshold. This avoids self-interruption from residual echo (engineering suggestion).
- Device selection on Linux: pin the device by name (for example via `sounddevice.query_devices()` matching "XVF3800" or "Echo Cancellation Source") rather than by index, because USB indices change across boots (inference; standard practice).

### Gaps
- No measured AEC quality (ERLE) for PipeWire WebRTC AEC on a Pi 5 was found.
- DeepFilterNet3 and RNNoise Pi 5 CPU load were not found.
- XVF3800 price was not found on the wiki.

---

## Q4. Streaming STT -> LLM -> TTS, barge-in, and avoiding repeated or overlapping speech, long silences and a frozen UI

### Takeaway
The largest latency win is to stream the LLM reply, split it into sentences and synthesise and play sentence 1 while sentence 2 is generated, instead of one mp3 per reply through pygame. Use a single audio-output queue owned by one worker, with a cancel token for barge-in. Pipecat's architecture (frames, interruptions enabled by default, cancel in-flight work) is the reference model to copy, even if Pipecat itself is not adopted.

### Cited Findings
- Pipecat's interruptions are enabled by default. When a user turn starts, "the bot stops speaking, in-flight work is cancelled, and the pipeline takes the new input" — [Pipecat speech input](https://docs.pipecat.ai/guides/learn/speech-input).
- LiveKit commits the turn anyway if the turn model gives no prediction within about 1 s, which caps long silences. Its default endpoint delays are 0.5–3.0 s — [LiveKit turn detector](https://docs.livekit.io/agents/build/turns/turn-detector/).
- The current code passes the last 8 history entries to `drop_repeats` with a 0.82 similarity cut-off, and history is capped at 12 messages (repo read).

### Inferences (design guidance; engineering practice, not sourced figures)
- **Hearing its own TTS:** Without AEC, keep the half-duplex gate, and also discard any mic audio captured up to about 300 ms after playback ends (speaker/room tail). With AEC, allow barge-in.
- **Repeated responses:** Keep `drop_repeats`. Also de-duplicate at the turn level: ignore a transcript identical to the previous one within a few seconds, and give each turn an ID so a late STT result for an old turn is discarded. Stale-worker disconnection already exists in `auto_listening_engine._stop_stt`.
- **Overlapping speech:** Use exactly one playback owner (a queue plus one thread). `speak()` should enqueue and never start a parallel `threading.Thread` per call. Barge-in then clears the queue, stops the mixer and bumps the generation ID.
- **Long silences:**
  - Stream LLM tokens from providers that support it (Groq, Gemini, Anthropic and OpenAI all stream).
  - Cut at sentence boundaries (`.?!؟` plus newlines). Send the first clause once it reaches about 6–10 words.
  - Prefetch TTS for the next sentence.
  - Play a short filler or earcon, or show the THINKING animation, if the first audio is more than about 1.5 s away.
  - Warm-import heavy SDKs at startup on a background thread; this is consistent with the earlier anthropic 6.5 s import finding.
- **Frozen UI:** All audio I/O, STT, LLM and TTS must run off the Qt GUI thread (QThread or Python threads), communicating only through Qt signals (queued connections). Never call blocking `pygame` or network code from a slot on the GUI thread.
- **Lost context:** Persist every finished turn immediately to `chat_logs`. On barge-in, store the truncated assistant text that was actually spoken, not the full generated reply, so the history matches what the child heard (Pipecat-style; inference).
- **TTS options:**
  - edge-tts can stream chunks (UNVERIFIED here). Playing streamed audio needs a PCM sink such as `sounddevice.OutputStream` rather than pygame's file-based mixer.
  - Piper is an offline option (licence and Arabic/German voices UNVERIFIED this session).

### Gaps
- I did not fetch the Pipecat Interruptions page, Home Assistant Assist/Wyoming docs or Rhasspy docs in this session, so no cited claims on them.
- Streaming STT options (for example Deepgram, Google, or faster-whisper incremental use) were not verified for Egyptian Arabic in this session.

---

## Q5. Speech emotion recognition, intent recognition, Arabic normalisation

### Takeaway
Treat SER from audio as an unreliable, low-weight hint for children. The literature shows poor cross-corpus generalisation, and child SER is data-limited. Prefer LLM-based intent and sentiment from the transcript, plus rule routing for safety-critical intents.

### Cited Findings
- Children's SER is constrained by limited child emotion datasets. Work trains on adult IEMOCAP and transfers to the child AIBO corpus — [Springer 2024](https://link.springer.com/article/10.1007/s44230-024-00088-w).
- EmoBox (Interspeech 2024; Ma, Chen, et al.) benchmarks SER, including emotion2vec, cross-corpus on adult corpora — [arXiv 2406.07162](https://arxiv.org/abs/2406.07162).
- A review notes that most SER methods "do not perform well" in real cross-corpus or cross-language scenarios — [PMC8666588](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8666588/).

### Inferences
- Use rule routing (keyword/regex in all three languages) for stop, help, pain and "I want mama" style intents, which must never wait on a cloud LLM. Let the LLM handle open conversation and also return an emotion label from the text (the current `detected_emotion` field).
- Arabic text normalisation should run before matching, FTS indexing and repeat detection:
  - Strip tashkeel and tatweel.
  - Unify alef forms (أ إ آ -> ا), ى -> ي and ة -> ه for matching only.
  - Map Arabic-Indic digits to Latin digits.
  CAMeL Tools and PyArabic provide these functions; their licences are UNVERIFIED this session ([CAMeL Tools](https://github.com/CAMeL-Lab/camel_tools), [PyArabic](https://github.com/linuxscout/pyarabic)).
- Translation: none is needed in the loop if the LLM answers in the child's language directly. Use translation only for parent-facing summaries in another language (inference).

### Gaps
- No 2025 child-specific, Arabic-language SER benchmark was found.
- CAMeL Tools and PyArabic licences and versions were not verified.

---

## Q6. Memory architecture: short-term window, long-term facts, summaries, parent control

### Takeaway
The current design already matches the established pattern, with minor gaps: a small in-context working memory (12 messages), per-child facts, a rolling summary and daily summaries. This is a lightweight version of MemGPT's tiered "virtual context" (Packer et al., 2023). Adding recency/importance scoring from Generative Agents (Park et al., 2023) for which facts to inject would improve recall without needing embeddings.

### Cited Findings
- **MemGPT: Towards LLMs as Operating Systems** (Packer, Wooders, Lin, Fang, Patil, Stoica, Gonzalez; arXiv 2310.08560, Oct 2023, revised Feb 2024). It introduces "virtual context management", modelled on OS memory tiers: the LLM decides what stays in context, retrieves older material from external storage, and is evaluated on multi-session chat. Its successor project is Letta — [arXiv 2310.08560](https://arxiv.org/abs/2310.08560v2).
- **Generative Agents: Interactive Simulacra of Human Behavior** (Park et al., Stanford/Google; arXiv 2304.03442, 2023). Retrieval scores each memory by three values:
  - recency: exponential decay, factor 0.995 per game-hour;
  - importance: an LLM rating from 1 to 10 at creation;
  - relevance: embedding cosine similarity.
  Each value is min-max normalised and the three are summed with weights — [arXiv 2304.03442](https://arxiv.org/abs/2304.03442).

### Inferences
- Recommended tiers per child, all keyed by `child_id`:
  1. Working memory: the last N turns (12 is fine). Seed it from `chat_logs` filtered by child and session.
  2. Core profile: `child_details`, which is parent-entered, always injected and authoritative.
  3. Facts: `child_facts`, extracted by the LLM, with `importance`, `last_seen`, `confidence` and `source` columns, and a status of `active` or `parent_hidden`. Inject the top K by importance x recency plus keyword (FTS5) match to the current utterance.
  4. Summaries: `ai_memory.memory_summary` (rolling) and `daily_summaries`.
- Parent control: provide view, edit and delete screens for `child_facts`, summaries and chat logs.
  - Deletion should cascade to the FTS index (triggers) and any derived summary: regenerate it or flag it as stale.
  - Log parent edits with `source='parent'`. Parent facts should override AI facts.
- Safety: never let the LLM write facts about diagnoses or medication. Route those to parent-only `child_details` (inference, child-safety practice).

### Gaps
- No peer-reviewed evaluation of memory architectures specifically for autism or child companions was found in this session.

---

## Q7. SQLite optimisation, encryption, backup, separation; is a vector DB needed?

### Takeaway
At one family's scale (a few children, thousands to tens of thousands of messages), plain SQLite with FTS5 (BM25) is sufficient. A vector DB is not necessary. If semantic recall is later wanted, `sqlite-vec` adds vectors inside the same file without a separate server. Encrypt at rest with SQLCipher (AES-256) because the data concerns children.

### Cited Findings
- FTS5:
  - Tokenizers: unicode61 (the default), ascii, porter (English only) and trigram.
  - `remove_diacritics` applies to Latin-script characters only, so Arabic harakat need app-side normalisation. The default token `categories` are `'L* N* Co'`; adding `Mn` keeps combining marks as token characters.
  - Trigram supports substring match but needs at least 3 characters.
  - External-content tables let the index follow `chat_logs`, with triggers to keep them in sync.
  - `bm25()` ranks lower = better; `ORDER BY rank` is faster.
  — [SQLite FTS5](https://www.sqlite.org/fts5.html)
- sqlite-vec:
  - Licence: Apache-2.0/MIT.
  - Status: "pre-v1, so expect breaking changes".
  - Install: `pip install sqlite-vec`.
  - Vector types: float, int8 and binary, stored in `vec0` virtual tables.
  - Platforms: lists Raspberry Pi among them.
  - The repo contains DiskANN/IVF source files, but the README documents only KNN queries.
  — [asg017/sqlite-vec](https://github.com/asg017/sqlite-vec)
- SQLCipher uses "256-bit AES". The Community edition is open source; Commercial costs from $999/yr and claims to be "up to 4x faster" than Community. The page does not give a KDF iteration count — [Zetetic SQLCipher](https://www.zetetic.net/sqlcipher/).

### Inferences
- **WAL is already on.** Add `PRAGMA synchronous=NORMAL` (safe with WAL), a `busy_timeout`, an index on `chat_logs(child_id, timestamp)`, and a periodic `PRAGMA optimize` (SQLite-docs practice; the WAL page was not fetched this session, so these are UNVERIFIED details). Use one writer connection per process, because Qt threads plus SQLite need per-thread connections or a write queue.
- **FTS5 for Arabic plus English plus German:**
  - Store a normalised shadow column (tashkeel stripped, alef unified).
  - Use the `unicode61 remove_diacritics 2` tokenizer for the German and English umlaut and diacritic folding.
  - Optionally add a trigram index for Egyptian-dialect spelling variance.
- **Vector DB decision:**
  - Chroma, LanceDB and Qdrant add a service or extra on-disk format, RAM use and a second store to keep consistent with parent deletions, for no measurable gain at fewer than about 100k rows.
  - Brute-force cosine over a few thousand fact vectors in numpy or sqlite-vec is milliseconds (inference).
  - Embeddings also need a multilingual embedding model on the Pi or a cloud call, which sends child data out.
  - Verdict: not needed now. Revisit only if FTS recall on facts proves poor.
- **Separation between children:** Every query must be parameterised by `child_id`, ideally through a repository layer that requires `child_id`. Consider one DB file per child only if per-child export or deletion is needed. A single file with FK cascade is fine for one family.
- **Backups:** Use the SQLite online backup API (`sqlite3.Connection.backup`) or `VACUUM INTO` to a timestamped encrypted copy (daily), keep N copies, and test restore. Never copy the live `.db` without the `-wal` file.
- **Privacy:** Encrypt the DB (SQLCipher via `sqlcipher3` or `pysqlcipher3`; the binding status for Python 3.11 on ARM64 is UNVERIFIED). Keep the key in a file readable only by the app user, or derive it from the parent PIN. Minimise what is sent to cloud LLMs (facts and summaries, not raw logs), and add a parent "forget everything" button.

### Gaps
- SQLCipher's CPU overhead on a Pi 5 and its KDF defaults were not verified.
- Chroma, LanceDB and Qdrant licences and footprints were not fetched this session, so the comparison above is reasoned rather than cited.
- The SQLite WAL documentation page was not fetched in this session.
