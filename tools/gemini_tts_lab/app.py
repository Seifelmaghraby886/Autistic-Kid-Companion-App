"""
WANEES — Gemini Egyptian TTS Test Lab (separate from the main app).

    C:\\Users\\Seif\\gemini_tts_lab_env\\Scripts\\python.exe app.py

Tabs
  Generate          model, voice, text, style -> generate / play / stop / save WAV,
                    time to first audio, total time, audio length, estimated cost,
                    and a history of every test (also the batch recordings).
  Listen & score    every recording grouped by voice; play it and give your own
                    1-10 scores (kept apart from the automated measurements).
  Voice library     Google's Extended Voice Library with filters; voice design.
  Connection        key source (never shown), connection check, model availability.
"""
import json
import shutil
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QFileDialog,
                               QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QMessageBox, QPlainTextEdit, QPushButton, QSpinBox, QSplitter,
                               QTableWidget, QTableWidgetItem, QTabWidget, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from dataset import ALL_SENTENCES, STYLES, TARGET_BRIEF
from gemini_tts import (LAB_DIR, MODELS, PREBUILT_VOICES, GeminiTTS, TTSError, estimate_cost,
                        find_api_key, save_sample)

RESULTS = LAB_DIR / "results.jsonl"
HUMAN = LAB_DIR / "human_scores.json"
LIB_CACHE = LAB_DIR / "voice_library_ar-EG.json"
CRITERIA = ["Egyptian pronunciation", "Naturalness", "Female voice suitability", "Warmth",
            "Emotional expression", "Clarity", "Consistency"]
CSS = """
QWidget { font-size: 14px; }
QPushButton { padding: 7px 14px; border-radius: 8px; border: 1px solid #8C8FA6; background: #F6F6FA; }
QPushButton:hover { background: #E9EEF9; }
QPushButton#primary { background: #2E9FD6; color: white; border-color: #2E9FD6; font-weight: 700; }
QLabel#metric { font-size: 16px; font-weight: 700; }
QLabel#err { color: #B3261E; font-weight: 700; }
QPlainTextEdit#arabic { font-family: "Segoe UI", "Tahoma", "Arial"; font-size: 22px; }
QTableWidget, QTreeWidget { font-family: "Segoe UI", "Tahoma", "Arial"; font-size: 15px; }
"""


class Bridge(QObject):
    done = Signal(str, object)


def bg(bridge, tag, fn):
    def run():
        try:
            bridge.done.emit(tag, {"ok": True, "value": fn()})
        except TTSError as e:
            bridge.done.emit(tag, {"ok": False, "kind": e.kind, "error": str(e)})
        except Exception as e:
            bridge.done.emit(tag, {"ok": False, "kind": "other", "error": str(e)})
    threading.Thread(target=run, daemon=True).start()


def load_results():
    out = []
    if RESULTS.exists():
        for line in RESULTS.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def append_result(rec):
    with RESULTS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def library_voices():
    try:
        return json.loads(LIB_CACHE.read_text(encoding="utf-8"))
    except Exception:
        return []


def voice_label(v):
    if v in PREBUILT_VOICES:
        return f"{v} — prebuilt ({PREBUILT_VOICES[v]})"
    meta = next((x for x in library_voices() if x.get("id") == v), None)
    if meta:
        return f"{v} — {meta.get('gender')}, {(meta.get('description') or '')[:70]}"
    return v


class Player(QObject):
    def __init__(self):
        super().__init__()
        self.audio = QAudioOutput()
        self.player = QMediaPlayer()
        self.player.setAudioOutput(self.audio)

    def play(self, path):
        self.player.stop()
        self.player.setSource(QUrl.fromLocalFile(str(path)))
        self.player.play()

    def stop(self):
        self.player.stop()


# ═════════════════════════════ Generate ═══════════════════════════════════
class GenerateTab(QWidget):
    def __init__(self, lab):
        super().__init__()
        self.lab = lab
        self.bridge = Bridge()
        self.bridge.done.connect(self.on_done)
        self.last_path = None
        lay = QVBoxLayout(self)

        g = QGridLayout()
        self.model = QComboBox()
        for m, meta in MODELS.items():
            self.model.addItem(f"{meta['label']}  ·  {m}", m)
        self.voice = QComboBox()
        self.voice.setEditable(True)
        self.fill_voices()
        self.model.currentIndexChanged.connect(self.fill_voices)
        self.preset = QComboBox()
        self.preset.addItem("— pick a test sentence —", "")
        for sid, text in ALL_SENTENCES:
            self.preset.addItem(f"{sid}: {text}", text)
        self.preset.currentIndexChanged.connect(
            lambda: self.preset.currentData() and self.text.setPlainText(self.preset.currentData()))
        self.text = QPlainTextEdit(ALL_SENTENCES[0][1])
        self.text.setObjectName("arabic")
        self.text.setLayoutDirection(Qt.RightToLeft)
        self.text.setMaximumHeight(90)
        self.style_preset = QComboBox()
        self.style_preset.addItem("— pick a personality —", "")
        for k, v in STYLES.items():
            self.style_preset.addItem(k, v)
        self.style_preset.currentIndexChanged.connect(
            lambda: self.style_preset.currentData() and self.style.setText(self.style_preset.currentData()))
        self.style = QLineEdit(STYLES["E_normal"])
        self.stream = QCheckBox("stream (measures time to first audio)")
        self.stream.setChecked(True)
        g.addWidget(QLabel("Model"), 0, 0)
        g.addWidget(self.model, 0, 1)
        g.addWidget(QLabel("Voice"), 1, 0)
        g.addWidget(self.voice, 1, 1)
        g.addWidget(QLabel("Sentence"), 2, 0)
        g.addWidget(self.preset, 2, 1)
        g.addWidget(QLabel("Egyptian text\n(spoken exactly)"), 3, 0)
        g.addWidget(self.text, 3, 1)
        g.addWidget(QLabel("Personality / style\n(never spoken)"), 4, 0)
        sr = QHBoxLayout()
        sr.addWidget(self.style_preset)
        sr.addWidget(self.style, 1)
        g.addLayout(sr, 4, 1)
        g.addWidget(self.stream, 5, 1)
        lay.addLayout(g)

        row = QHBoxLayout()
        self.gen = QPushButton("Generate speech")
        self.gen.setObjectName("primary")
        self.gen.clicked.connect(self.generate)
        play = QPushButton("▶ Play")
        play.clicked.connect(lambda: self.last_path and self.lab.player.play(self.last_path))
        stop = QPushButton("■ Stop")
        stop.clicked.connect(self.lab.player.stop)
        save = QPushButton("Download WAV…")
        save.clicked.connect(self.save_as)
        for w in (self.gen, play, stop, save):
            row.addWidget(w)
        row.addStretch()
        lay.addLayout(row)

        m = QHBoxLayout()
        self.metrics = QLabel("—")
        self.metrics.setObjectName("metric")
        self.error = QLabel("")
        self.error.setObjectName("err")
        self.error.setWordWrap(True)
        m.addWidget(self.metrics)
        lay.addLayout(m)
        lay.addWidget(self.error)

        lay.addWidget(QLabel("Test history (double-click to play)"))
        self.hist = QTableWidget(0, 10)
        self.hist.setHorizontalHeaderLabels(["Time", "Model", "Voice", "Sentence", "Style", "Stream",
                                             "1st audio", "Total", "Audio", "Est. cost"])
        self.hist.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.hist.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.hist.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.hist.cellDoubleClicked.connect(self.play_row)
        lay.addWidget(self.hist, 1)
        self._rows = []
        for r in load_results():
            if r.get("ok"):
                self.add_row(r)

    def fill_voices(self):
        model = self.model.currentData()
        keep = self.voice.currentData() or self.voice.currentText()
        self.voice.clear()
        if MODELS[model]["voice_library"]:
            from batch_test import LIBRARY_SHORTLIST
            fem = [v for v in library_voices() if v.get("gender") == "female"]
            fem.sort(key=lambda v: (v["id"] not in LIBRARY_SHORTLIST,
                                    LIBRARY_SHORTLIST.index(v["id"]) if v["id"] in LIBRARY_SHORTLIST else 0))
            for v in fem:
                star = "★ " if v["id"] in LIBRARY_SHORTLIST else ""
                self.voice.addItem(star + voice_label(v["id"]), v["id"])
        for v in PREBUILT_VOICES:
            self.voice.addItem(voice_label(v), v)
        i = self.voice.findData(keep)
        self.voice.setCurrentIndex(max(0, i))

    def generate(self):
        model = self.model.currentData()
        voice = self.voice.currentData() or self.voice.currentText().split(" — ")[0].strip()
        text = self.text.toPlainText().strip()
        style = self.style.text().strip()
        if not text:
            return
        self.gen.setEnabled(False)
        self.error.setText("")
        self.metrics.setText("generating…")
        stream = self.stream.isChecked()

        def work():
            g = self.lab.client()
            r = g.synthesize(model, voice, text, style, stream=stream)
            sid = "custom_" + datetime.now().strftime("%H%M%S")
            path = save_sample(r, sid, "gui")
            return r, path, sid
        bg(self.bridge, "gen", work)

    def on_done(self, tag, res):
        self.gen.setEnabled(True)
        if not res["ok"]:
            hint = {"auth": "Check GEMINI_API_KEY (see Connection tab).",
                    "quota": "Quota / rate limit reached — wait a minute, or check billing in AI Studio.",
                    "not_found": "This model or voice is not available for your key."}.get(res["kind"], "")
            self.error.setText(f"[{res['kind']}] {res['error']}  {hint}")
            self.metrics.setText("failed")
            return
        r, path, sid = res["value"]
        self.last_path = path
        self.metrics.setText(f"first audio {r.ttfa:.2f} s   ·   total {r.total:.2f} s   ·   "
                             f"audio {r.duration:.2f} s   ·   est. cost ${r.est_cost:.5f}")
        rec = {"ts": datetime.now().isoformat(timespec="seconds"), "phase": "gui", "model": r.model,
               "voice": r.voice, "sample_id": sid, "style_id": "gui", "text": r.text, "style": r.style,
               "streamed": r.streamed, "ok": True, "ttfa": round(r.ttfa, 3), "total": round(r.total, 3),
               "duration": round(r.duration, 3), "cost": round(r.est_cost, 6), "usage": r.usage,
               "path": str(Path(path).relative_to(LAB_DIR))}
        append_result(rec)
        self.add_row(rec, top=True)
        self.lab.player.play(path)
        self.lab.score_tab.reload()

    def add_row(self, r, top=False):
        row = 0 if top else self.hist.rowCount()
        self.hist.insertRow(row)
        vals = [r.get("ts", "")[11:], r["model"], r["voice"], r["text"][:60], r.get("style_id", ""),
                "yes" if r.get("streamed") else "no", f"{r.get('ttfa', 0):.2f} s",
                f"{r.get('total', 0):.2f} s", f"{r.get('duration', 0):.2f} s", f"${r.get('cost', 0):.5f}"]
        for c, v in enumerate(vals):
            self.hist.setItem(row, c, QTableWidgetItem(str(v)))
        self._rows.insert(row, r)

    def play_row(self, row, _col):
        p = LAB_DIR / self._rows[row]["path"]
        self.last_path = p
        self.lab.player.play(p)

    def save_as(self):
        if not self.last_path:
            return
        dest, _ = QFileDialog.getSaveFileName(self, "Save WAV", Path(self.last_path).name, "WAV (*.wav)")
        if dest:
            shutil.copyfile(self.last_path, dest)


# ═════════════════════════════ Listen & score ═════════════════════════════
class ScoreTab(QWidget):
    def __init__(self, lab):
        super().__init__()
        self.lab = lab
        self.scores = self._load()
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Your own listening scores (1-10). Kept apart from the measurements. "
                             "Score a VOICE after listening to several of its recordings."))
        split = QSplitter()
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Voice / recording", "Model", "Style", "Audio", "Pitch"])
        self.tree.itemDoubleClicked.connect(self.play_item)
        self.tree.itemSelectionChanged.connect(self.show_scores)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        split.addWidget(self.tree)
        right = QWidget()
        rl = QVBoxLayout(right)
        self.voice_lbl = QLabel("Select a voice")
        self.voice_lbl.setWordWrap(True)
        rl.addWidget(self.voice_lbl)
        self.spins = {}
        for c in CRITERIA:
            h = QHBoxLayout()
            h.addWidget(QLabel(c), 1)
            s = QSpinBox()
            s.setRange(0, 10)
            s.setSpecialValueText("—")
            s.valueChanged.connect(self.save_scores)
            self.spins[c] = s
            h.addWidget(s)
            rl.addLayout(h)
        self.notes = QPlainTextEdit()
        self.notes.setPlaceholderText("Notes (what you liked / disliked)")
        self.notes.textChanged.connect(self.save_scores)
        rl.addWidget(self.notes)
        b = QHBoxLayout()
        p = QPushButton("▶ Play selected")
        p.clicked.connect(lambda: self.play_item(self.tree.currentItem()))
        s = QPushButton("■ Stop")
        s.clicked.connect(self.lab.player.stop)
        b.addWidget(p)
        b.addWidget(s)
        rl.addLayout(b)
        rl.addStretch()
        split.addWidget(right)
        split.setSizes([800, 360])
        lay.addWidget(split, 1)
        self._current_voice = None
        self.reload()

    def _load(self):
        try:
            return json.loads(HUMAN.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def reload(self):
        self.tree.clear()
        by_voice = {}
        for r in load_results():
            if r.get("ok") and r.get("path"):
                by_voice.setdefault(r["voice"], []).append(r)
        for v in sorted(by_voice, key=lambda x: (not x.startswith("ar-eg"), x)):
            recs = by_voice[v]
            f0s = [r["f0"] for r in recs if r.get("f0")]
            top = QTreeWidgetItem([voice_label(v), "", "", f"{len(recs)} rec.",
                                   f"{sorted(f0s)[len(f0s)//2]:.0f} Hz" if f0s else ""])
            top.setData(0, Qt.UserRole, ("voice", v))
            for r in recs:
                it = QTreeWidgetItem([f"{r['sample_id']}: {r['text'][:50]}", r["model"],
                                      r.get("style_id", ""), f"{r.get('duration', 0):.1f}s",
                                      f"{r['f0']:.0f} Hz" if r.get("f0") else ""])
                it.setData(0, Qt.UserRole, ("rec", r))
                top.addChild(it)
            self.tree.addTopLevelItem(top)

    def play_item(self, item, _col=0):
        if not item:
            return
        kind, data = item.data(0, Qt.UserRole)
        if kind == "voice" and item.childCount():
            kind, data = item.child(0).data(0, Qt.UserRole)
        self.lab.player.play(LAB_DIR / data["path"])

    def show_scores(self):
        item = self.tree.currentItem()
        if not item:
            return
        kind, data = item.data(0, Qt.UserRole)
        v = data if kind == "voice" else data["voice"]
        self._current_voice = None
        s = self.scores.get(v, {})
        for c, spin in self.spins.items():
            spin.setValue(int(s.get(c, 0)))
        self.notes.setPlainText(s.get("notes", ""))
        self.voice_lbl.setText(f"<b>{voice_label(v)}</b>")
        self._current_voice = v

    def save_scores(self):
        v = self._current_voice
        if not v:
            return
        self.scores[v] = {c: s.value() for c, s in self.spins.items() if s.value()}
        self.scores[v]["notes"] = self.notes.toPlainText()
        HUMAN.write_text(json.dumps(self.scores, ensure_ascii=False, indent=1), encoding="utf-8")


# ═════════════════════════════ Voice library ══════════════════════════════
class LibraryTab(QWidget):
    def __init__(self, lab):
        super().__init__()
        self.lab = lab
        self.bridge = Bridge()
        self.bridge.done.connect(self.on_done)
        lay = QVBoxLayout(self)
        f = QHBoxLayout()
        self.lang = QLineEdit("ar-EG")
        self.gender = QComboBox()
        self.gender.addItems(["female", "male", "neutral", "any"])
        self.search = QLineEdit()
        self.search.setPlaceholderText("search words, e.g. warm")
        go = QPushButton("Search the library")
        go.setObjectName("primary")
        go.clicked.connect(self.query)
        for w in (QLabel("Language"), self.lang, QLabel("Gender"), self.gender, self.search, go):
            f.addWidget(w)
        lay.addLayout(f)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Voice id", "Gender", "Pitch", "Context", "Persona",
                                              "Description", "Accent"])
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        lay.addWidget(self.table, 1)
        use = QPushButton("Use the selected voice in Generate")
        use.clicked.connect(self.use)
        lay.addWidget(use, 0, Qt.AlignLeft)
        lay.addWidget(QLabel("<b>Voice design</b> — a custom voice from a description "
                             "(stored in your Google project, max 200)."))
        self.brief = QPlainTextEdit(TARGET_BRIEF)
        self.brief.setMaximumHeight(90)
        lay.addWidget(self.brief)
        d = QHBoxLayout()
        self.dname = QLineEdit("Wanees Cairo Companion")
        design = QPushButton("Design this voice")
        design.clicked.connect(self.design)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        d.addWidget(self.dname)
        d.addWidget(design)
        d.addWidget(self.status, 1)
        lay.addLayout(d)
        self.fill(library_voices())

    def fill(self, voices):
        self.table.setRowCount(0)
        for v in voices:
            r = self.table.rowCount()
            self.table.insertRow(r)
            for c, k in enumerate(("id", "gender", "pitch", "context", "persona", "description", "accent")):
                self.table.setItem(r, c, QTableWidgetItem(str(v.get(k) or "")))

    def query(self):
        kw = {}
        if self.lang.text().strip():
            kw["language_code"] = [self.lang.text().strip()]
        if self.gender.currentText() != "any":
            kw["gender"] = [self.gender.currentText()]
        if self.search.text().strip():
            kw["search"] = self.search.text().strip()
        self.status.setText("searching…")
        bg(self.bridge, "list", lambda: self.lab.client().list_voices(**kw))

    def use(self):
        r = self.table.currentRow()
        if r >= 0:
            vid = self.table.item(r, 0).text()
            gt = self.lab.gen_tab
            gt.model.setCurrentIndex(gt.model.findData("gemini-3.8-flash-tts"))
            if gt.voice.findData(vid) < 0:
                gt.voice.addItem(vid, vid)
            gt.voice.setCurrentIndex(gt.voice.findData(vid))
            self.lab.tabs.setCurrentWidget(gt)

    def design(self):
        if QMessageBox.question(self, "Design a voice",
                                "This creates a stored voice in your Google project. Continue?") \
                != QMessageBox.Yes:
            return
        self.status.setText("designing… (up to a minute)")
        brief, name = self.brief.toPlainText(), self.dname.text()
        bg(self.bridge, "design", lambda: self.lab.client().design_voice(brief, name))

    def on_done(self, tag, res):
        if not res["ok"]:
            self.status.setText(f"[{res['kind']}] {res['error']}")
            return
        if tag == "list":
            self.fill(res["value"])
            self.status.setText(f"{len(res['value'])} voices")
        elif tag == "design":
            vid, wav = res["value"]
            p = LAB_DIR / "samples" / "designed" / f"{vid}.wav"
            p.parent.mkdir(parents=True, exist_ok=True)
            if wav:
                p.write_bytes(wav)
                self.lab.player.play(p)
            self.status.setText(f"designed voice id: {vid} (preview saved, now in the Generate list)")
            gt = self.lab.gen_tab
            gt.voice.addItem(f"{vid} — designed: {self.dname.text()}", vid)


# ═════════════════════════════ Connection ═════════════════════════════════
class ConnectionTab(QWidget):
    def __init__(self, lab):
        super().__init__()
        self.lab = lab
        self.bridge = Bridge()
        self.bridge.done.connect(self.on_done)
        lay = QVBoxLayout(self)
        key, src = find_api_key()
        self.key_lbl = QLabel(f"API key: {'found' if key else 'NOT configured'} — source: {src} "
                              "(the key itself is never shown)")
        lay.addWidget(self.key_lbl)
        b = QPushButton("Verify connection and check every model")
        b.setObjectName("primary")
        b.clicked.connect(self.verify)
        lay.addWidget(b, 0, Qt.AlignLeft)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        lay.addWidget(self.out, 1)

    def verify(self):
        self.out.setPlainText("checking…")

        def work():
            g = self.lab.client()
            v = g.verify()
            lines = [f"Connection OK in {v['seconds']} s — {v['models_total']} models visible.",
                     f"TTS models visible: {', '.join(v['tts_models'])}", ""]
            for m, meta in MODELS.items():
                ok, info = g.model_available(m)
                lines.append(f"{'OK  ' if ok else 'NO  '} {m:30} {meta['status']:16} "
                             f"${meta['price_out']}/1M audio tokens   {info if not ok else ''}")
            return "\n".join(lines)
        bg(self.bridge, "verify", work)

    def on_done(self, tag, res):
        self.out.setPlainText(res["value"] if res["ok"] else f"[{res['kind']}] {res['error']}")


# ═════════════════════════════ window ═════════════════════════════════════
class Lab(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("WANEES — Gemini Egyptian TTS Test Lab")
        self.resize(1250, 820)
        self.setStyleSheet(CSS)
        self.player = Player()
        self._client = None
        lay = QVBoxLayout(self)
        self.tabs = QTabWidget()
        self.gen_tab = GenerateTab(self)
        self.score_tab = ScoreTab(self)
        self.tabs.addTab(self.gen_tab, "Generate")
        self.tabs.addTab(self.score_tab, "Listen && score")
        self.tabs.addTab(LibraryTab(self), "Voice library")
        self.tabs.addTab(ConnectionTab(self), "Connection")
        lay.addWidget(self.tabs)

    def client(self) -> GeminiTTS:
        if self._client is None:
            self._client = GeminiTTS()
        return self._client


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = Lab()
    w.show()
    sys.exit(app.exec())
