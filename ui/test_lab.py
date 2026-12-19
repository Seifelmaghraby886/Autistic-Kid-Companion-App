"""
Wanees Test Lab — try every engine yourself and choose what the app uses.

Open: Ctrl+Shift+T, Grown-ups → Test Lab, or the button in the developer
console. Three tabs, one per stage of a conversation:

  Listening  record yourself (or open an audio file), run any speech-to-text
             engines side by side — text, time, error against what you
             really said — and set the order the app tries them in.
  Thinking   pick any AI provider + model and chat with it exactly as Wanees
             would answer the active child (with or without memory of the
             chat); time, face, parent alert are shown.
  Voice      pick any voice engine, model and voice, hear a sentence and see
             how long it took to make.

"Use this in the app" saves the choice to config/app_config.json; the app
reads it on the next sentence (no restart).
"""
import os
import tempfile
import threading
import time
import wave

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFileDialog, QGridLayout,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPlainTextEdit, QPushButton, QTableWidget,
                               QTableWidgetItem, QTabWidget, QTextBrowser, QVBoxLayout, QWidget)

import database.db_manager as db
from ui.styles import MAIN_STYLE

AI_PROVIDERS = {        # provider -> (label, config key of its model, model suggestions)
    "groq":       ("Groq (free, fast)", "groq_model",
                   ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"]),
    "gemini":     ("Google Gemini (free tier)", "gemini_model", ["gemini-2.5-flash", "gemini-2.5-flash-lite"]),
    "anthropic":  ("Anthropic Claude", "anthropic_model", ["claude-opus-5-5", "claude-sonnet-5-5",
                                                           "claude-haiku-5-5"]),
    "cerebras":   ("Cerebras", "cerebras_model", ["gpt-oss-120b"]),
    "openrouter": ("OpenRouter", "openrouter_model", ["meta-llama/llama-3.3-70b-instruct:free"]),
    "openai":     ("OpenAI", "openai_model", ["gpt-4o-mini"]),
    "ollama":     ("Ollama (on this computer)", "ollama_model", ["llama3.2:3b"]),
}
TTS_ENGINES = [         # (key, label)
    ("eleven_turbo_v2_5", "ElevenLabs Turbo v2.5 (fast)"),
    ("eleven_flash_v2_5", "ElevenLabs Flash v2.5 (best Egyptian, recommended)"),
    ("eleven_multilingual_v2", "ElevenLabs Multilingual v2"),
    ("eleven_v3", "ElevenLabs v3 (acts emotions, slow)"),
    ("edge", "Microsoft edge-tts (free)"),
    ("pyttsx3", "Windows voice (offline)"),
]
EDGE_VOICES = ["ar-EG-ShakirNeural", "ar-EG-SalmaNeural", "en-US-AndrewNeural", "en-US-AnaNeural",
               "en-GB-RyanNeural", "de-DE-KillianNeural"]
WHISPER_SIZES = ["tiny", "base", "small", "medium", "large-v3"]
SAMPLE = {"ar": "أهلاً يا بطل! أنا ونيس. النهارده عملت إيه في المدرسة؟",
          "en": "Hi champ! I'm Wanees. What did you do at school today?"}


def _cfg():
    from speech.stt_engine import _cfg as c
    return c()


def _has_key(cfg, provider):
    return provider == "ollama" or bool((cfg.get(f"{provider}_api_key") or "").strip())


def _save(key, value):
    from core.provider_control import set_config_value
    ok = set_config_value(key, value)
    try:
        from core.log import log
        log(f"test lab: set {key} = {value!r}")
    except Exception:
        pass
    return ok


class _Bridge(QObject):
    done = Signal(str, object)      # tag, result (from a worker thread)


def _bg(bridge, tag, fn, *args):
    def run():
        t0 = time.time()
        try:
            res = fn(*args)
            bridge.done.emit(tag, {"ok": True, "value": res, "sec": time.time() - t0})
        except Exception as e:
            bridge.done.emit(tag, {"ok": False, "error": str(e), "sec": time.time() - t0})
    threading.Thread(target=run, name=f"lab-{tag}", daemon=True).start()


def _btn(text, primary=False):
    b = QPushButton(text)
    b.setMinimumHeight(42)
    if not primary:
        b.setStyleSheet("QPushButton { background: white; }")
    return b


def _note(text):
    lbl = QLabel(text)
    lbl.setWordWrap(True)
    lbl.setStyleSheet("font-size: 13px; color: #5A5E78;")
    return lbl


# ═══════════════════════════════ Listening ════════════════════════════════
class ListeningTab(QWidget):
    def __init__(self, child_id, parent=None):
        super().__init__(parent)
        self.child_id = child_id
        child = db.get_child(child_id) or {}
        self._lang = {"ar": "ar-EG", "de": "de-DE"}.get(child.get("language", "ar"), "en-US")
        self._clip = None
        self._rec = None
        self._bridge = _Bridge()
        self._bridge.done.connect(self._on_done)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        src = QHBoxLayout()
        self.rec_btn = _btn("●  Record", primary=True)
        self.rec_btn.clicked.connect(self.toggle_record)
        open_btn = _btn("Open audio file…")
        open_btn.clicked.connect(self.open_file)
        self.play_btn = _btn("▶  Play")
        self.play_btn.clicked.connect(self.play)
        self.clip_lbl = QLabel("No audio yet — record yourself or open a file.")
        src.addWidget(self.rec_btn)
        src.addWidget(open_btn)
        src.addWidget(self.play_btn)
        src.addWidget(self.clip_lbl, 1)
        lay.addLayout(src)

        self.ref = QLineEdit()
        self.ref.setPlaceholderText("Optional: type exactly what was said — then each engine gets an error %")
        lay.addWidget(self.ref)

        eng = QGridLayout()
        self.checks = {}
        rows = [("scribe_v1", "ElevenLabs Scribe v1 (online)"), ("scribe_v2", "ElevenLabs Scribe v2 (online)"),
                ("egyptalk", "EgypTalk-ASR (offline, Egyptian)"), ("whisper", "Whisper (offline)"),
                ("google", "Google (online, free)")]
        for i, (key, label) in enumerate(rows):
            c = QCheckBox(label)
            c.setChecked(key != "scribe_v2")
            self.checks[key] = c
            eng.addWidget(c, i // 3, i % 3)
        self.whisper_size = QComboBox()
        self.whisper_size.addItems(WHISPER_SIZES)
        self.whisper_size.setCurrentText("medium")
        wrow = QHBoxLayout()
        wrow.addWidget(QLabel("Whisper size:"))
        wrow.addWidget(self.whisper_size)
        wrow.addStretch()
        eng.addLayout(wrow, 1, 2)
        lay.addLayout(eng)

        run_row = QHBoxLayout()
        self.run_btn = _btn("Run selected engines", primary=True)
        self.run_btn.clicked.connect(self.run)
        self.egypt_lbl = QLabel("")
        load = _btn("Load EgypTalk now")
        load.clicked.connect(self.load_egyptalk)
        run_row.addWidget(self.run_btn)
        run_row.addWidget(load)
        run_row.addWidget(self.egypt_lbl, 1)
        lay.addLayout(run_row)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Engine", "What it heard", "Time", "Error"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 280)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        lay.addWidget(self.table, 1)

        lay.addWidget(_note("ORDER THE APP USES — drag to reorder, untick to skip. The first engine "
                            "that hears words wins; the next ones are backups (no internet, no credits)."))
        order_row = QHBoxLayout()
        self.order = QListWidget()
        self.order.setDragDropMode(QAbstractItemView.InternalMove)
        self.order.setMaximumHeight(150)
        order_row.addWidget(self.order, 1)
        save = _btn("Use this order in the app", primary=True)
        save.clicked.connect(self.save_order)
        order_row.addWidget(save, 0, Qt.AlignTop)
        lay.addLayout(order_row)
        self._fill_order()
        self._refresh_egypt()

    # ── audio in ─────────────────────────────────────────────────────
    def toggle_record(self):
        if self._rec is None:
            self._rec = {"frames": [], "stop": False}
            threading.Thread(target=self._record_loop, args=(self._rec,), daemon=True).start()
            self.rec_btn.setText("■  Stop")
            self.clip_lbl.setText("Recording… speak now, then press Stop (max 20 s).")
        else:
            self._rec["stop"] = True

    def _record_loop(self, rec):
        try:
            import pyaudio
            pa = pyaudio.PyAudio()
            mic = None
            try:
                mic = (db.get_device_settings(self.child_id) or {}).get("microphone_id")
                mic = mic if mic is not None and mic >= 0 else None
            except Exception:
                pass
            st = pa.open(format=pyaudio.paInt16, channels=1, rate=16000, input=True,
                         input_device_index=mic, frames_per_buffer=1024)
            t0 = time.time()
            while not rec["stop"] and time.time() - t0 < 20:
                rec["frames"].append(st.read(1024, exception_on_overflow=False))
            st.stop_stream()
            st.close()
            pa.terminate()
            path = os.path.join(tempfile.gettempdir(), "wanees_lab_clip.wav")
            with wave.open(path, "wb") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(16000)
                f.writeframes(b"".join(rec["frames"]))
            self._bridge.done.emit("recorded", {"ok": True, "value": path, "sec": time.time() - t0})
        except Exception as e:
            self._bridge.done.emit("recorded", {"ok": False, "error": str(e), "sec": 0})

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Audio file", "",
                                              "Audio (*.wav *.mp3 *.m4a *.ogg *.flac)")
        if not path:
            return
        out = os.path.join(tempfile.gettempdir(), "wanees_lab_file.wav")
        try:
            import subprocess
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-ar", "16000",
                            "-ac", "1", out], check=True, timeout=60)
            self._set_clip(out, os.path.basename(path))
        except Exception as e:
            self.clip_lbl.setText(f"Could not read that file (ffmpeg needed): {e}")

    def _set_clip(self, path, name="recording"):
        self._clip = path
        try:
            with wave.open(path) as f:
                secs = f.getnframes() / f.getframerate()
        except Exception:
            secs = 0
        self.clip_lbl.setText(f"Audio ready: {name}, {secs:.1f} s")

    def play(self):
        if self._clip:
            from speech.tts_engine import _play_with_pygame
            threading.Thread(target=_play_with_pygame, args=(self._clip,), daemon=True).start()

    # ── engines ──────────────────────────────────────────────────────
    def _worker(self):
        from speech.stt_engine import STTWorker
        w = STTWorker.__new__(STTWorker)
        w._lang, w._child_id = self._lang, self.child_id
        return w

    def run(self):
        if not self._clip:
            self.clip_lbl.setText("Record or open audio first.")
            return
        self.table.setRowCount(0)
        from speech.stt_engine import clean_transcript, prepare_audio
        # the app cleans the audio the same way before every engine
        prepared = os.path.join(tempfile.gettempdir(), "wanees_lab_prepared.wav")
        with wave.open(self._clip) as f:
            raw = f.readframes(f.getnframes())
        with wave.open(prepared, "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(16000)
            f.writeframes(prepare_audio(raw))
        w = self._worker()
        for key, check in self.checks.items():
            if not check.isChecked():
                continue
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(check.text()))
            self.table.setItem(row, 1, QTableWidgetItem("…"))
            engine = "elevenlabs" if key.startswith("scribe") else key
            opts = {"force": True, "scribe_model": key if key.startswith("scribe") else None,
                    "whisper_size": self.whisper_size.currentText()}
            _bg(self._bridge, f"stt:{row}",
                lambda e=engine, o=opts: clean_transcript(w.run_engine(e, prepared, o)))

    def load_egyptalk(self):
        from speech import egyptalk
        self.egypt_lbl.setText("EgypTalk: loading (about 45 s the first time)…")
        _bg(self._bridge, "egyptalk", lambda: egyptalk.transcribe(self._clip or _silence(), _cfg()))

    def _refresh_egypt(self):
        try:
            from speech import egyptalk
            self.egypt_lbl.setText("EgypTalk: " + egyptalk.status(_cfg()))
        except Exception as e:
            self.egypt_lbl.setText(f"EgypTalk: {e}")

    def _on_done(self, tag, r):
        if tag == "recorded":
            self._rec = None
            self.rec_btn.setText("●  Record")
            if r["ok"]:
                self._set_clip(r["value"])
            else:
                self.clip_lbl.setText(f"Microphone error: {r['error']}")
            return
        if tag == "egyptalk":
            self._refresh_egypt()
            return
        if tag.startswith("stt:"):
            row = int(tag.split(":")[1])
            text = r["value"] if r["ok"] else f"(error: {r['error']})"
            self.table.setItem(row, 1, QTableWidgetItem(text or "(heard nothing)"))
            self.table.setItem(row, 2, QTableWidgetItem(f"{r['sec']:.2f} s"))
            ref = self.ref.text().strip()
            if ref and r["ok"]:
                from speech.stt_score import cer
                self.table.setItem(row, 3, QTableWidgetItem(f"{cer(ref, text) * 100:.0f}%"))
            self._refresh_egypt()

    # ── order ────────────────────────────────────────────────────────
    def _fill_order(self):
        from speech.stt_engine import STT_ENGINES, stt_order
        self.order.clear()
        current = stt_order(self._lang)
        for key in current + [k for k in STT_ENGINES if k not in current]:
            it = QListWidgetItem(STT_ENGINES[key])
            it.setData(Qt.UserRole, key)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if key in current else Qt.Unchecked)
            self.order.addItem(it)

    def save_order(self):
        order = [self.order.item(i).data(Qt.UserRole) for i in range(self.order.count())
                 if self.order.item(i).checkState() == Qt.Checked]
        if order:
            _save("stt_order", order)
            if "egyptalk" in order:
                from speech import egyptalk
                egyptalk.preload(_cfg())


def _silence():
    path = os.path.join(tempfile.gettempdir(), "wanees_lab_silence.wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(16000)
        f.writeframes(b"\0\0" * 8000)
    return path


# ═══════════════════════════════ Thinking ═════════════════════════════════
class ThinkingTab(QWidget):
    def __init__(self, child_id, parent=None):
        super().__init__(parent)
        self.child_id = child_id
        self.child = db.get_child(child_id) or {}
        self._history = []
        self._bridge = _Bridge()
        self._bridge.done.connect(self._on_done)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        cfg = _cfg()

        top = QHBoxLayout()
        self.provider = QComboBox()
        for key, (label, _k, _m) in AI_PROVIDERS.items():
            self.provider.addItem(label, key)
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.setMinimumWidth(300)
        self.key_lbl = QLabel("")
        top.addWidget(QLabel("Provider:"))
        top.addWidget(self.provider)
        top.addWidget(QLabel("Model:"))
        top.addWidget(self.model, 1)
        top.addWidget(self.key_lbl)
        lay.addLayout(top)
        self.provider.currentIndexChanged.connect(self._on_provider)
        cur = cfg.get("ai_provider", "groq")
        if not _has_key(cfg, cur):            # open on a provider that can answer
            cur = next((p for p in AI_PROVIDERS if _has_key(cfg, p)), cur)
        self.provider.setCurrentIndex(max(0, self.provider.findData(cur)))
        self._on_provider()

        self.chat = QTextBrowser()
        lay.addWidget(self.chat, 1)
        row = QHBoxLayout()
        self.msg = QLineEdit()
        self.msg.setPlaceholderText("Type what the child says, press Enter…")
        self.msg.returnPressed.connect(self.send)
        send = _btn("Send", primary=True)
        send.clicked.connect(self.send)
        self.memory = QCheckBox("remember this chat")
        self.memory.setChecked(True)
        new = _btn("New chat")
        new.clicked.connect(self.reset)
        row.addWidget(self.msg, 1)
        row.addWidget(send)
        row.addWidget(self.memory)
        row.addWidget(new)
        lay.addLayout(row)
        use = _btn("Use this provider + model in the app", primary=True)
        use.clicked.connect(self.use)
        lay.addWidget(use, 0, Qt.AlignLeft)
        lay.addWidget(_note("Answers come straight from the chosen provider (no fallback), with "
                            "Wanees's full prompt for the active child. Nothing is saved to the "
                            "child's history."))

    def _on_provider(self):
        key = self.provider.currentData()
        _label, model_key, models = AI_PROVIDERS[key]
        cfg = _cfg()
        current = cfg.get(model_key) or models[0]
        self.model.clear()
        self.model.addItems(list(dict.fromkeys([current] + models)))
        self.key_lbl.setText("key set ✓" if _has_key(cfg, key) else "no API key")

    def reset(self):
        self._history = []
        self.chat.clear()

    def send(self):
        text = self.msg.text().strip()
        if not text:
            return
        self.msg.clear()
        self.chat.append(f"<p><b>Child:</b> {text}</p>")
        prov = self.provider.currentData()
        model = self.model.currentText().strip()
        hist = list(self._history) if self.memory.isChecked() else []
        _bg(self._bridge, "ai", self._ask, prov, model, text, hist)
        self._pending = text

    def _ask(self, prov, model, text, hist):
        from ai import multi_provider as mp
        from ai.prompt_builder import build_system_prompt
        cfg = dict(_cfg())
        _l, model_key, _m = AI_PROVIDERS[prov]
        cfg[model_key] = model
        if prov == "groq":
            cfg["groq_fallback_models"] = [model]
        cfg["providers_enabled"] = dict(cfg.get("providers_enabled", {}), **{f"ai_{prov}": True})
        if prov == "ollama":
            cfg["ollama_enabled"] = True
        system = build_system_prompt(self.child, db.get_child_preferences(self.child_id),
                                     db.get_ai_memory(self.child_id), "neutral", "test", "none")
        fn = getattr(mp, f"_call_{prov}")
        res = fn(text, system, cfg, self.child.get("language", "ar"), hist)
        if not res:
            raise RuntimeError("no answer (missing key, provider off, or empty reply)")
        if hist:
            fresh, dropped = mp.drop_repeats(res.get("reply", ""), hist)
            if dropped and fresh:
                res["reply"] = fresh + "   [repeats removed]"
        return res

    def _on_done(self, tag, r):
        if not r["ok"]:
            self.chat.append(f"<p style='color:#C0392B'><b>Error</b> ({r['sec']:.1f} s): {r['error']}</p>")
            return
        res = r["value"]
        reply = res.get("reply", "")
        flags = f"face: {res.get('face_expression')}"
        if res.get("parent_alert"):
            flags += " · <b style='color:#C0392B'>parent alert</b>"
        self.chat.append(f"<p><b>Wanees:</b> {reply}<br><span style='color:#5A5E78'>"
                         f"{r['sec']:.1f} s · {flags}</span></p>")
        self._history += [{"role": "user", "content": self._pending},
                          {"role": "assistant", "content": reply}]

    def use(self):
        prov = self.provider.currentData()
        _l, model_key, _m = AI_PROVIDERS[prov]
        _save("ai_provider", prov)
        _save(model_key, self.model.currentText().strip())
        self.chat.append(f"<p style='color:#2E7D32'>✓ The app now uses {prov} · "
                         f"{self.model.currentText()}</p>")


# ═══════════════════════════════ Voice ════════════════════════════════════
class VoiceTab(QWidget):
    def __init__(self, child_id, parent=None):
        super().__init__(parent)
        self.child = db.get_child(child_id) or {}
        self._bridge = _Bridge()
        self._bridge.done.connect(self._on_done)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        cfg = _cfg()

        row = QHBoxLayout()
        self.engine = QComboBox()
        for key, label in TTS_ENGINES:
            self.engine.addItem(label, key)
        self.voice = QComboBox()
        self.voice.setMinimumWidth(260)
        row.addWidget(QLabel("Engine:"))
        row.addWidget(self.engine)
        row.addWidget(QLabel("Voice:"))
        row.addWidget(self.voice, 1)
        lay.addLayout(row)
        self.engine.currentIndexChanged.connect(self._fill_voices)
        live = cfg.get("elevenlabs_live_model", "eleven_flash_v2_5")
        start = "edge" if cfg.get("tts_preferred") == "edge" else live
        self.engine.setCurrentIndex(max(0, self.engine.findData(start)))
        self._fill_voices()

        self.text = QPlainTextEdit(SAMPLE.get(self.child.get("language", "ar"), SAMPLE["en"]))
        self.text.setMaximumHeight(110)
        lay.addWidget(self.text)
        btns = QHBoxLayout()
        speak = _btn("▶  Make and play", primary=True)
        speak.clicked.connect(self.speak)
        use = _btn("Use this voice in the app", primary=True)
        use.clicked.connect(self.use)
        self.result = QLabel("")
        btns.addWidget(speak)
        btns.addWidget(use)
        btns.addWidget(self.result, 1)
        lay.addLayout(btns)
        lay.addWidget(_note("Time shown = how long the engine took to make the audio (the wait "
                            "before Wanees starts talking). v3 reads [excited] / [sad] tags "
                            "aloud as acting; the other engines do not."))
        lay.addStretch()

    def _fill_voices(self):
        key = self.engine.currentData()
        cfg = _cfg()
        self.voice.clear()
        if key.startswith("eleven"):
            from ui.parent_care import VOICES
            cur = cfg.get("elevenlabs_voice_id")
            for name, vid, gender in VOICES:
                self.voice.addItem(f"{name} ({gender})", vid)
            i = self.voice.findData(cur)
            self.voice.setCurrentIndex(max(0, i))
        elif key == "edge":
            for v in EDGE_VOICES:
                self.voice.addItem(v, v)
        else:
            self.voice.addItem("system voice", "")

    def speak(self):
        text = self.text.toPlainText().strip()
        if text:
            self.result.setText("making…")
            _bg(self._bridge, "tts", self._make, self.engine.currentData(), self.voice.currentData(), text)

    def _make(self, engine, voice, text):
        from speech import tts_engine as t
        cfg = t._load_tts_config()
        t0 = time.time()
        if engine.startswith("eleven"):
            key = (cfg.get("elevenlabs_api_key") or "").strip()
            if not key:
                raise RuntimeError("no ElevenLabs key")
            path = t._generate_elevenlabs_mp3(text, key, dict(cfg, elevenlabs_model=engine,
                                                              elevenlabs_voice_id=voice))
        elif engine == "edge":
            path = t._generate_edge_tts_mp3(text, voice, "-5%")
        else:
            made = time.time() - t0
            t._speak_pyttsx3(text)
            return made
        made = time.time() - t0
        if not path:
            raise RuntimeError("the engine returned no audio")
        t._play_with_pygame(path)
        return made

    def _on_done(self, tag, r):
        if r["ok"]:
            self.result.setText(f"made in {r['value']:.2f} s")
        else:
            self.result.setText(f"error: {r['error']}")

    def use(self):
        engine, voice = self.engine.currentData(), self.voice.currentData()
        if engine.startswith("eleven"):
            _save("tts_preferred", "auto")
            _save("elevenlabs_live_model", engine)
            _save("live_acting", engine == "eleven_v3")
            if voice:
                _save("elevenlabs_voice_id", voice)
        elif engine == "edge":
            _save("tts_preferred", "edge")
        else:
            _save("tts_preferred", "edge")
            from core.provider_control import set_enabled
            set_enabled("tts_edge", False)
        self.result.setText(f"✓ the app now speaks with {self.engine.currentText()}")


# ═══════════════════════════════ window ═══════════════════════════════════
class TestLab(QWidget):
    def __init__(self, child_id, parent=None):
        super().__init__(parent, Qt.Window)
        self.setWindowTitle("Wanees — Test Lab")
        self.resize(1150, 760)
        self.setStyleSheet(MAIN_STYLE + "TestLab { background: #FFF4DE; }")
        self.setAttribute(Qt.WA_StyledBackground, True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        self.summary = QLabel("")
        self.summary.setWordWrap(True)
        self.summary.setStyleSheet("font-size: 14px; font-weight: 700;")
        lay.addWidget(self.summary)
        tabs = QTabWidget()
        tabs.addTab(ListeningTab(child_id), "🎙  Listening")
        tabs.addTab(ThinkingTab(child_id), "🧠  Thinking")
        tabs.addTab(VoiceTab(child_id), "🔊  Voice")
        lay.addWidget(tabs, 1)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh_summary)
        self._timer.start(1500)
        self.refresh_summary()

    def refresh_summary(self):
        try:
            from speech.stt_engine import stt_order
            cfg = _cfg()
            prov = cfg.get("ai_provider", "groq")
            model = cfg.get(AI_PROVIDERS.get(prov, ("", "groq_model", []))[1], "?")
            if not _has_key(cfg, prov):
                real = next((p for p in ("groq", "cerebras", "gemini", "openrouter", "openai")
                             if _has_key(cfg, p)), None)
                model += f" (no key — really answered by {real})" if real else " (no key!)"
            voice = ("edge-tts" if cfg.get("tts_preferred") == "edge"
                     else cfg.get("elevenlabs_live_model", "eleven_flash_v2_5"))
            self.summary.setText(f"The app uses now →  listening: {' → '.join(stt_order('ar'))}   ·   "
                                 f"thinking: {prov} / {model}   ·   voice: {voice}")
        except Exception as e:
            self.summary.setText(str(e))


_window = None


def open_lab(child_id):
    global _window
    if _window is None:
        _window = TestLab(child_id)
    _window.show()
    _window.raise_()
    _window.activateWindow()
    return _window
