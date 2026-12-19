"""
Wanees STT Engine — Voice Activity Detection + auto-stop on silence.
"""

import threading
import time
import os
import tempfile
import wave
import math
import struct
from PySide6.QtCore import QObject, Signal

import database.db_manager as db

try:
    from core.log import log as _stt_log
except Exception:
    def _stt_log(m):
        print(f"[WANEES-OS] {m}", flush=True)


LANG_CODES = {
    "en": "en-US",
    "ar": "ar-EG",
    "de": "de-DE",
}


# ─── Listening helpers (pure, unit-tested) ────────────────────

def speech_threshold(noise_floor: float) -> int:
    """Loudness (RMS) that counts as speech, just above the room's noise.

    Kept low so a soft or far-away child voice still counts: children with
    autism often speak quietly, and a missed start means a dropped sentence.
    """
    return int(max(110, min(550, noise_floor * 1.8 + 50)))


def keep_threshold(threshold: int) -> int:
    """Once the child is talking, quieter sound still counts as talking, so
    soft endings of words and short pauses do not cut the sentence."""
    return int(max(80, threshold * 0.6))


def _split_names(value: str) -> list:
    import re
    parts = re.split(r"[,،;؛\n/()]+|\s+(?:and|و|or|أو)\s+", value or "")
    out = []
    for p in parts:
        # "a cat called Lulu" / "قطة اسمها لولو" -> the name itself
        m = re.search(r"(?:called|named|اسمه|اسمها|اسمهم)\s+(.+)$", p.strip(), flags=re.I)
        if m:
            p = m.group(1)
        p = re.sub(r"^\s*(?:e\.g\.|a|an|the|called|named|اسمه|اسمها)\s+", "", p.strip(),
                   flags=re.I)
        p = re.sub(r"\(?\d+\)?", "", p).strip(" .-")
        if 1 < len(p) <= 40 and len(p.split()) <= 4:
            out.append(p)
    return out


def keyterms_for(child_id) -> list:
    """Names and words the recogniser should listen for: the robot's name,
    the child's name, and the names the parent entered (family, pets,
    teacher, favourite show ...). Each <= 50 characters, at most 50."""
    terms = ["ونيس", "Wanees"]
    if child_id:
        try:
            child = db.get_child(child_id) or {}
            terms += _split_names(child.get("name", ""))
            from core.child_questions import NAME_KEYS
            details = db.get_child_details(child_id) or {}
            for k in NAME_KEYS:
                terms += _split_names(details.get(k, ""))
        except Exception:
            pass
    seen, out = set(), []
    for t in terms:
        t = t.strip()[:50]
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out[:50]


# Phrases Whisper invents on silence/noise (subtitle credits, YouTube outros).
_HALLUCINATIONS = ("ترجمة نانسي قنقر", "اشتركوا في القناة", "اشترك في القناة",
                   "شكرا للمشاهدة", "شكراً للمشاهدة", "سبحان الله وبحمده",
                   "thanks for watching", "thank you for watching", "subscribe")
# EgypTalk invents this on silence; a child may really say it inside a sentence.
_HALLUCINATED_ALONE = ("نهايه الدرس", "نهاية الدرس")


def clean_transcript(text: str) -> str:
    """Remove sound-event labels like (ضحك) / [music] and known
    hallucinations; return "" when nothing real is left."""
    import re
    t = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", text or "")
    low = t.lower()
    for h in _HALLUCINATIONS:
        if h in low:
            low = low.replace(h, " ")
            t = re.sub(re.escape(h), " ", t, flags=re.I)
    t = " ".join(t.split()).strip(" .،,")
    if t in _HALLUCINATED_ALONE:
        return ""
    return t if re.search(r"\w", t) else ""


def prepare_audio(audio_bytes: bytes, rate: int = 16000) -> bytes:
    """Make quiet, far or bassy recordings easier to understand:
    remove DC offset and low rumble, trim long silence at both ends
    (keeping a small margin), then raise the level."""
    try:
        import numpy as np
        x = np.frombuffer(audio_bytes, dtype=np.int16).astype(np.float32)
        if len(x) == 0:
            return audio_bytes
        x -= x.mean()
        # first-order high-pass ~80 Hz: removes hum / table thumps
        a = float(np.exp(-2 * np.pi * 80 / rate))
        try:
            from scipy.signal import lfilter
            x = lfilter([1, -1], [1, -a], x).astype(np.float32)
        except Exception:
            y = np.empty_like(x)
            prev_x = prev_y = 0.0
            for i, v in enumerate(x):
                prev_y = a * (prev_y + v - prev_x)
                prev_x = v
                y[i] = prev_y
            x = y
        # trim silence (20 ms frames), keep 0.35 s margin
        frame = rate // 50
        n = len(x) // frame
        if n > 10:
            rms = np.sqrt((x[:n * frame].reshape(n, frame) ** 2).mean(axis=1))
            floor = np.percentile(rms, 20)
            loud = np.where(rms > max(floor * 2.5, 60))[0]
            if len(loud):
                pad = int(0.35 * 50)
                s = max(0, loud[0] - pad) * frame
                e = min(n, loud[-1] + pad + 1) * frame
                x = x[s:e]
        peak = float(np.max(np.abs(x))) if len(x) else 0.0
        if peak < 60:
            return audio_bytes
        gain = min(26000.0 / peak, 12.0)
        return np.clip(x * gain, -32768, 32767).astype(np.int16).tobytes()
    except Exception as e:
        print(f"[Audio prepare: {e}]")
        return audio_bytes


VAD_WINDOW_BYTES = 8192 * 2       # the voice model looks at the last 0.5 s
_vad = {"model": None, "failed": False}


def speech_probability(pcm16: bytes):
    """0..1 chance that the newest audio is a human voice, or None when the
    Silero model (shipped with faster-whisper) can't be loaded."""
    if _vad["failed"]:
        return None
    try:
        import numpy as np
        if _vad["model"] is None:
            from faster_whisper.vad import get_vad_model
            _vad["model"] = get_vad_model()
        x = np.frombuffer(pcm16, dtype=np.int16).astype(np.float32) / 32768.0
        n = (len(x) // 512) * 512
        if n < 1024:
            return 0.0
        x = np.ascontiguousarray(x[-n:], dtype=np.float32)
        out = _vad["model"](x)
        return float(np.max(out[-2:]))
    except Exception as e:
        _vad["failed"] = True
        _stt_log(f"voice model unavailable, using loudness: {e}")
        return None


STT_ENGINES = {          # key -> label shown to the parent/developer
    "azure":      "Azure Speech (online, needs AZURE_SPEECH_KEY)",
    "elevenlabs": "ElevenLabs Scribe (online; restricted: not for under-18s)",
    "egyptalk":   "EgypTalk-ASR (offline, Egyptian, fast)",
    "whisper":    "Whisper (offline, slower)",
    "google":     "Google (online, free)",
}


def stt_order(lang: str) -> list:
    """Engines to try, in order. Set from the Test Lab as "stt_order"."""
    order = _cfg().get("stt_order")
    if isinstance(order, list) and order:
        return [e for e in order if e in STT_ENGINES]
    # Recommended stack: Egyptian -> EgypTalk (offline) then Azure ar-EG;
    # English / German -> Azure then Whisper (offline). The restricted
    # engines (ElevenLabs, Google web speech) stay last and are skipped
    # unless the developer allowed them (core/provider_control.py).
    if (lang or "").startswith("ar"):
        return ["egyptalk", "azure", "whisper", "elevenlabs", "google"]
    return ["azure", "whisper", "google", "elevenlabs"]


def _cfg() -> dict:
    try:
        import json
        from pathlib import Path
        from core.secrets import merge_secrets
        path = Path(__file__).resolve().parent.parent / "config" / "app_config.json"
        return merge_secrets(json.loads(path.read_text(encoding="utf-8")))
    except Exception:
        return {}


# ─── Global Whisper model cache ───────────────────────────────
_whisper_models = {}


def _whisper_model_size(lang: str) -> str:
    """Pick a Whisper size that the current CPU can run in near real time.

    PC: 'medium' for Arabic (best dialect accuracy), 'small' otherwise.
    Raspberry Pi / ARM: 'medium' takes many seconds per sentence on the
    CPU, so 'small' for Arabic and 'base' otherwise. Overridable with
    "whisper_model" in config/app_config.json.
    """
    try:
        import json
        from pathlib import Path
        cfg_path = Path(__file__).resolve().parent.parent / "config" / "app_config.json"
        forced = json.loads(cfg_path.read_text(encoding="utf-8")).get("whisper_model")
        if forced:
            return forced
    except Exception:
        pass
    import platform
    on_arm = platform.machine().lower() in ("aarch64", "arm64", "armv7l")
    if on_arm:
        return "small" if lang == "ar" else "base"
    return "medium" if lang == "ar" else "small"


def _get_whisper_model(lang_code: str, size=None):
    """Load (once) and cache the Whisper model for this language."""
    lang = lang_code.split("-")[0]
    model_size = size or _whisper_model_size(lang)

    if model_size in _whisper_models:
        return _whisper_models[model_size]

    try:
        from faster_whisper import WhisperModel
        print(f"[Loading Whisper {model_size} model — first time only...]")
        model = WhisperModel(model_size, device="cpu", compute_type="int8")
        _whisper_models[model_size] = model
        print(f"[Whisper {model_size} loaded ✓]")
        return model
    except Exception as e:
        print(f"[Whisper load failed: {e}]")
        return None


def preload_whisper(lang="ar"):
    """Optional: preload Whisper at app start so first transcription is fast."""
    try:
        _get_whisper_model(lang)
    except Exception:
        pass


NO_MICROPHONE = "no microphone found"

# PortAudio's global Pa_Initialize/Pa_Terminate (PyAudio() / .terminate())
# corrupt the heap when two capture threads overlap — a stale listener
# shutting down while the next one starts. Serialize them.
_PA_LOCK = threading.Lock()


class STTWorker(QObject):
    """Records with automatic silence detection (VAD)."""

    transcription_ready = Signal(str)
    partial_text        = Signal(str)
    volume_level        = Signal(float)
    listening_started   = Signal()
    auto_stopped        = Signal()  # NEW: fired when VAD detects silence
    error_occurred      = Signal(str)

    def __init__(self, child_id=None, auto_stop_on_silence=True,
                 silence_seconds=1.7, max_record_seconds=20,
                 min_speech_seconds=0.6):
        super().__init__()
        self._child_id = child_id
        self._lang = "en-US"
        self._auto_stop = auto_stop_on_silence
        self._silence_seconds = silence_seconds  # Longer pause-tolerance
        self._max_seconds = max_record_seconds
        self._min_speech_seconds = min_speech_seconds  # Don't stop within first N sec of speech
        if child_id:
            try:
                child = db.get_child(child_id)
                if child:
                    self._lang = LANG_CODES.get(child.get("language", "en"), "en-US")
            except Exception:
                pass
        self._frames = []
        self._sample_rate = 16000
        self._chunk_size = 1024
        self._stream = None
        self._py_audio = None
        self._capture_thread = None
        self._recording = False
        self._silence_threshold = 350

    def start_recording(self):
        if self._recording:
            return
        self._recording = True
        self._frames = []
        self._capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._capture_thread.start()

    def _capture_loop(self):
        try:
            import pyaudio
            with _PA_LOCK:   # PortAudio init/terminate are not thread-safe
                self._py_audio = pyaudio.PyAudio()
                mic_id = None
                if self._child_id:
                    try:
                        settings = db.get_device_settings(self._child_id)
                        if settings:
                            stored = settings.get("microphone_id")
                            if stored is not None and stored >= 0:
                                mic_id = stored
                    except Exception:
                        pass

                # PortAudio segfaults (uncatchable) when asked to open an input
                # stream on a system with no input device — e.g. the Pi with the
                # USB mic unplugged. Check first and fail softly instead.
                if not any(
                    self._py_audio.get_device_info_by_index(i).get("maxInputChannels", 0) > 0
                    for i in range(self._py_audio.get_device_count())
                ):
                    self._py_audio.terminate()
                    self._recording = False
                    self.error_occurred.emit(NO_MICROPHONE)
                    return
                if mic_id is not None and (
                    mic_id >= self._py_audio.get_device_count()
                    or self._py_audio.get_device_info_by_index(mic_id).get("maxInputChannels", 0) <= 0
                ):
                    mic_id = None   # stored mic is gone / not an input — use the default

                try:
                    self._stream = self._py_audio.open(
                        format=pyaudio.paInt16,
                        channels=1,
                        rate=self._sample_rate,
                        input=True,
                        input_device_index=mic_id,
                        frames_per_buffer=self._chunk_size,
                    )
                except Exception:
                    self._stream = self._py_audio.open(
                        format=pyaudio.paInt16, channels=1,
                        rate=self._sample_rate, input=True,
                        frames_per_buffer=self._chunk_size,
                    )

            # Calibrate to the room: sample the noise floor for ~0.45s BEFORE
            # telling the child to speak, then set the speech threshold just
            # above it. Runs before listening_started, so no words are eaten.
            calib_chunks = int(0.45 * self._sample_rate / self._chunk_size)
            noise = []
            for _ in range(max(4, calib_chunks)):
                if not self._recording:
                    break
                try:
                    data = self._stream.read(self._chunk_size, exception_on_overflow=False)
                    noise.append(self._compute_rms(data))
                except Exception:
                    break
            if noise:
                noise.sort()
                noise_floor = noise[len(noise) // 2]            # median
                self._silence_threshold = speech_threshold(noise_floor)
            else:
                self._silence_threshold = 180
            keep = keep_threshold(self._silence_threshold)
            _stt_log(f"STT calibrated: speech threshold = {self._silence_threshold}")

            # NOW emit listening_started — the child can speak from here
            self.listening_started.emit()

            # Main loop with VAD
            chunks_per_second = self._sample_rate / self._chunk_size
            silence_chunks_needed = int(self._silence_seconds * chunks_per_second)
            min_speech_chunks = int(self._min_speech_seconds * chunks_per_second)
            max_chunks = int(self._max_seconds * chunks_per_second)

            silence_chunks = 0
            window = bytearray()
            speech_chunks = 0  # Total chunks where we heard speech
            chunks_recorded = 0
            had_speech = False
            speech_start_chunk = None

            while self._recording and chunks_recorded < max_chunks:
                try:
                    data = self._stream.read(self._chunk_size, exception_on_overflow=False)
                except Exception:
                    break
                self._frames.append(data)
                chunks_recorded += 1

                rms = self._compute_rms(data)
                normalized = min(1.0, rms / 5000.0)
                self.volume_level.emit(normalized)

                # VAD: is this chunk speech? The Silero voice model (it tells
                # a voice from fans, traffic and room noise) decides; loudness
                # is only the fallback when the model is not available.
                window.extend(data)
                del window[:-VAD_WINDOW_BYTES]
                prob = speech_probability(bytes(window))
                if prob is None:
                    talking = rms >= (keep if had_speech else self._silence_threshold)
                else:
                    talking = prob >= (0.35 if had_speech else 0.5) and rms >= 60
                if talking:
                    silence_chunks = 0
                    speech_chunks += 1
                    had_speech = True
                    if speech_start_chunk is None:
                        speech_start_chunk = chunks_recorded
                else:
                    silence_chunks += 1

                # Auto-stop ONLY when:
                # 1. We had real speech (not just noise)
                # 2. Sustained silence for full silence_seconds
                # 3. At least min_speech_seconds since speech started
                # 4. Total speech accumulated > 0.5 seconds (not just one cough)
                if self._auto_stop and had_speech:
                    speech_duration_chunks = chunks_recorded - (speech_start_chunk or 0)
                    accumulated_speech_sec = speech_chunks / chunks_per_second
                    if (silence_chunks >= silence_chunks_needed and
                            speech_duration_chunks >= min_speech_chunks and
                            accumulated_speech_sec >= 0.2):    # a short "آه" counts
                        self._recording = False
                        self.auto_stopped.emit()
                        break

            # Cleanup
            with _PA_LOCK:
                try:
                    self._stream.stop_stream()
                    self._stream.close()
                except Exception:
                    pass
                try:
                    self._py_audio.terminate()
                except Exception:
                    pass

            if self._frames and had_speech:
                self._transcribe()
            else:
                self.transcription_ready.emit("")

        except ImportError:
            self.error_occurred.emit("PyAudio not installed")
        except Exception as e:
            self.error_occurred.emit(str(e))
            self._recording = False

    def _compute_rms(self, data):
        try:
            count = len(data) // 2
            shorts = struct.unpack(f"{count}h", data)
            sum_sq = sum(s * s for s in shorts)
            return math.sqrt(sum_sq / count) if count > 0 else 0
        except Exception:
            return 0

    def _normalize_audio(self, audio_bytes):
        """Boost audio gain to peak around -3dB for better STT accuracy."""
        try:
            import numpy as np
            samples = np.frombuffer(audio_bytes, dtype=np.int16)
            if len(samples) == 0:
                return audio_bytes

            peak = np.max(np.abs(samples))
            if peak < 100:  # Effectively silent — don't normalize
                return audio_bytes

            # Target peak: 80% of int16 range = 26214 (~-2dB headroom)
            target_peak = 26214
            gain = target_peak / peak
            # Cap gain to avoid amplifying noise too much
            gain = min(gain, 8.0)

            normalized = (samples.astype(np.float32) * gain).astype(np.int16)
            return normalized.tobytes()
        except Exception as e:
            print(f"[Audio normalize: {e}]")
            return audio_bytes

    def stop_recording(self):
        if not self._recording:
            return
        self._recording = False

    def _transcribe(self):
        try:
            tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
            tmp.close()

            # Clean up the recording (rumble, silence, level) for better STT
            audio_bytes = b''.join(self._frames)
            normalized = prepare_audio(audio_bytes, self._sample_rate)

            with wave.open(tmp.name, 'wb') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(self._sample_rate)
                wf.writeframes(normalized)

            # The engines are tried in the order the parent/developer chose
            # in the Test Lab ("stt_order"); the first one that hears words
            # wins. Each can also be switched off in the Provider Center.
            order = stt_order(self._lang)
            text, used = "", ""
            for engine in order:
                if text:
                    break
                t0 = time.time()
                text = clean_transcript(self.run_engine(engine, tmp.name))
                if text:
                    used = f"{engine} in {time.time() - t0:.2f}s"
            if text:
                _stt_log(f"STT via {used}: {text!r}")

            try:
                os.unlink(tmp.name)
            except Exception:
                pass
            self.transcription_ready.emit(text or "")
        except Exception as e:
            print(f"[Transcribe error: {e}]")
            self.transcription_ready.emit("")

    def run_engine(self, engine, audio_path, options=None):
        """Transcribe with one named engine ("" if it is off or unavailable).
        options (Test Lab): {"scribe_model": ..., "whisper_size": ...}"""
        options = options or {}
        try:
            from core.provider_control import is_enabled
        except Exception:
            def is_enabled(_k):
                return True
        if engine in ("elevenlabs", "scribe", "scribe_v1", "scribe_v2"):
            if not is_enabled("stt_elevenlabs") and not options.get("force"):
                return ""
            model = options.get("scribe_model") or ({"scribe_v1": "scribe_v1",
                                                     "scribe_v2": "scribe_v2"}.get(engine))
            return self._try_elevenlabs(audio_path, model)
        if engine == "azure":
            if not is_enabled("stt_azure") and not options.get("force"):
                return ""
            return self._try_azure(audio_path)
        if engine == "egyptalk":
            if not is_enabled("stt_egyptalk") and not options.get("force"):
                return ""
            return self._try_egyptalk(audio_path, wait=bool(options.get("force")))
        if engine == "whisper":
            if not is_enabled("stt_whisper") and not options.get("force"):
                return ""
            return self._try_whisper(audio_path, options.get("whisper_size"))
        if engine == "google":
            if not is_enabled("stt_google") and not options.get("force"):
                return ""
            return self._try_google(audio_path)
        return ""

    def _try_egyptalk(self, audio_path, wait=False):
        """EgypTalk-ASR-v2: offline Egyptian Arabic (speech/egyptalk.py)."""
        try:
            from speech import egyptalk
            return egyptalk.transcribe(audio_path, _cfg(), wait=wait)
        except Exception as e:
            _stt_log(f"EgypTalk STT failed: {e}")
            return ""

    def _try_azure(self, audio_path):
        """Azure AI Speech REST (speech/azure_speech.py); "" without a key."""
        try:
            from speech import azure_speech
            return azure_speech.transcribe(audio_path, self._lang, _cfg())
        except Exception as e:
            _stt_log(f"Azure STT failed: {e}")
            return ""

    def _try_google(self, audio_path):
        try:
            import speech_recognition as sr
            r = sr.Recognizer()
            with sr.AudioFile(audio_path) as src:
                audio = r.record(src)
            return r.recognize_google(audio, language=self._lang)
        except Exception as e:
            print(f"[Google STT failed: {e}]")
            return ""

    def _try_elevenlabs(self, audio_path, model=None):
        """ElevenLabs Scribe STT — excellent Egyptian Arabic. Needs an API key."""
        try:
            from pathlib import Path
            cfg = _cfg()
            key = (cfg.get("elevenlabs_api_key") or "").strip()
            if not key:
                return ""
            import requests
            fields = self._scribe_fields(dict(cfg, elevenlabs_stt_model=model) if model else cfg)
            suffix = Path(audio_path).suffix.lower() or ".wav"
            mime = {".wav": "audio/wav", ".mp3": "audio/mpeg"}.get(suffix, "audio/wav")
            resp = None
            for attempt in range(2):          # one retry on a network hiccup
                try:
                    with open(audio_path, "rb") as f:
                        resp = requests.post(
                            "https://api.elevenlabs.io/v1/speech-to-text",
                            headers={"xi-api-key": key},
                            files={"file": (f"audio{suffix}", f, mime)},
                            data=fields, timeout=30,
                        )
                except requests.RequestException as e:
                    _stt_log(f"ElevenLabs STT network error ({e.__class__.__name__})")
                    resp = None
                if resp is not None and resp.status_code == 400 and any(
                        k == "keyterms" for k, _ in fields):
                    # a name the service did not accept: try without hints
                    fields = [(k, v) for k, v in fields if k != "keyterms"]
                    continue
                if resp is not None and resp.status_code not in (429, 500, 502, 503, 504):
                    break
                time.sleep(0.8)
            if resp is None or resp.status_code != 200:
                code = resp.status_code if resp is not None else "no answer"
                _stt_log(f"ElevenLabs STT HTTP {code} — using fallback")
                return ""
            return (resp.json().get("text") or "").strip()
        except Exception as e:
            _stt_log(f"ElevenLabs STT failed: {e}")
            return ""

    def _scribe_fields(self, cfg: dict) -> list:
        """Form fields for Scribe. keyterms must be repeated fields, one per
        name (a JSON list is rejected)."""
        fields = [("model_id", cfg.get("elevenlabs_stt_model") or "scribe_v1"),
                  ("tag_audio_events", "false")]
        lc = {"ar": "ara", "en": "eng", "de": "deu"}.get(self._lang.split("-")[0])
        if lc:
            fields.append(("language_code", lc))
        if cfg.get("stt_name_hints", True):
            fields += [("keyterms", t) for t in keyterms_for(self._child_id)]
        return fields

    def _try_whisper(self, audio_path, size=None):
        """Use cached Whisper model (loaded once) with dialect prompt."""
        try:
            model = _get_whisper_model(self._lang, size)
            if model is None:
                return ""

            # A short natural Egyptian sentence (with the child's names)
            # steers Whisper to the dialect and the right spelling of names;
            # a long word list makes it invent words.
            lang_short = self._lang.split("-")[0]
            names = "، ".join(t for t in keyterms_for(self._child_id)
                              if t not in ("Wanees",))[:180]
            if lang_short == "ar":
                initial_prompt = ("ده كلام طفل مصري بيتكلم مع ونيس بالعامية المصرية. "
                                  "أنا عايز ألعب دلوقتي. النهارده روحت المدرسة. "
                                  "أنا مبسوط، لأ أنا زعلان شوية. ")
                if names:
                    initial_prompt += f"أسماء: {names}."
            elif lang_short == "en":
                initial_prompt = ("A child talking to Wanees. I want to play. "
                                  "I am sad. Stop. Go back. ")
                if names:
                    initial_prompt += f"Names: {names}."
            else:
                initial_prompt = f"Wanees. {names}" if names else None

            segments, info = model.transcribe(
                audio_path,
                language=lang_short,
                beam_size=5,
                best_of=5,
                vad_filter=True,
                # gentle: keep soft speech and the pauses between words
                vad_parameters=dict(threshold=0.35, min_silence_duration_ms=900,
                                    speech_pad_ms=400),
                no_speech_threshold=0.6,
                initial_prompt=initial_prompt,
                temperature=0.0,
                condition_on_previous_text=False,  # each turn is independent
            )
            text = " ".join(s.text for s in segments).strip()
            return text
        except Exception as e:
            print(f"[Whisper failed: {e}]")
            return ""


def get_available_microphones():
    try:
        import pyaudio
        with _PA_LOCK:
            pa = pyaudio.PyAudio()
            mics = []
            for i in range(pa.get_device_count()):
                info = pa.get_device_info_by_index(i)
                if info.get("maxInputChannels", 0) > 0:
                    name = info.get("name", f"Mic {i}")
                    mics.append((i, name))
            pa.terminate()
        return mics
    except Exception as e:
        print(f"[Mic enum error: {e}]")
        return [(0, "Default Microphone")]


def is_microphone_available() -> bool:
    return len(get_available_microphones()) > 0


def get_available_cameras():
    cams = []
    try:
        from vision.camera import open_camera
        for i in range(5):
            cap = open_camera(i)
            if cap.isOpened():
                ret, _ = cap.read()
                if ret:
                    cams.append((i, f"Camera {i}"))
                cap.release()
    except Exception:
        pass
    if not cams:
        cams = [(0, "Default Camera")]
    return cams
