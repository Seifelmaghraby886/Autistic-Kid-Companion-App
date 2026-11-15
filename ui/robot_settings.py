"""
Wanees — Robot & Privacy settings (parent only, behind the PIN).

One place where a parent controls how the robot behaves for this child:

    Sound      master / speech / music / effects levels, switches, speakers
    Privacy    microphone, hands-free listening, camera, emotion observation,
               cloud AI, cloud image analysis, memory and data retention
    Sensory    animation amount, speaking speed
    AAC cards  hide built-in cards, add the child's own cards
    Schedule   build the child's visual routine
    Robot body hardware status and a (simulated) movement test

Every change is saved immediately and applied live.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QFrame,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMessageBox, QPushButton,
                               QScrollArea, QSlider, QSpinBox, QTabWidget,
                               QVBoxLayout, QWidget)

import database.db_manager as db
from aac import store
from aac import vocabulary as vocab
from ui.styles import COLORS, MAIN_STYLE

_SWITCHES = [
    ("microphone_enabled", "Microphone",
     "Off: Wanees never listens. The picture cards keep working."),
    ("hands_free_listening", "Hands-free listening",
     "On: Wanees listens after he speaks. Off: only when the 🎙 card is tapped."),
    ("camera_enabled", "Camera",
     "Used on the robot itself to notice the child is there and for head nods. Nothing is recorded."),
    ("emotion_observation", "Emotion observation (uncertain)",
     "Lets Wanees guess a mood from the face to offer optional comfort. "
     "A face is not a reliable sign of feelings — the child's own cards always come first."),
    ("cloud_ai_enabled", "Cloud AI conversation",
     "On: what the child says is sent as text to the AI provider for a richer reply. "
     "Off: Wanees answers with his built-in replies only; nothing leaves the robot."),
    ("cloud_vision_enabled", "Cloud image analysis",
     "Allows the 'Smart Analysis' button to send ONE camera picture to the AI provider. Off by default."),
    ("remember_conversations", "Remember conversations",
     "Keeps chat history and notes so Wanees does not repeat questions."),
]


def _hint(text):
    lbl = QLabel(text)
    lbl.setWordWrap(True)
    lbl.setStyleSheet(f"font-size: 12px; color: {COLORS['text_light']};")
    return lbl


class RobotSettingsScreen(QWidget):
    go_back = Signal()
    prefs_changed = Signal()

    def __init__(self, child_id, parent=None):
        super().__init__(parent)
        self.child_id = child_id
        self._child = db.get_child(child_id) or {}
        self._lang = self._child.get("language", "en")
        self._clang = self._lang if self._lang in ("en", "ar") else "en"
        self._prefs = db.get_robot_prefs(child_id)
        self.setStyleSheet(MAIN_STYLE)

        root = QVBoxLayout(self)
        root.setContentsMargins(36, 24, 36, 24)
        root.setSpacing(14)
        head = QHBoxLayout()
        back = QPushButton("←  Back")
        back.setFixedHeight(44)
        back.clicked.connect(self.go_back.emit)
        title = QLabel(f"Robot & privacy  ·  {self._child.get('name', '')}")
        title.setStyleSheet(f"font-size: 24px; font-weight: 800; color: {COLORS['text']};")
        head.addWidget(back)
        head.addSpacing(16)
        head.addWidget(title)
        head.addStretch()
        root.addLayout(head)

        self._tabs = QTabWidget()
        self._tabs.addTab(self._scroll(self._sound_tab()), "🔊  Sound")
        self._tabs.addTab(self._scroll(self._privacy_tab()), "🔒  Privacy")
        self._tabs.addTab(self._scroll(self._sensory_tab()), "🌿  Sensory")
        self._tabs.addTab(self._aac_tab(), "🗣️  AAC cards")
        self._tabs.addTab(self._schedule_tab(), "📅  Schedule")
        self._tabs.addTab(self._scroll(self._body_tab()), "🤖  Robot body")
        root.addWidget(self._tabs, 1)

    # ── plumbing ─────────────────────────────────────────────────────
    @staticmethod
    def _scroll(widget):
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        area.setWidget(widget)
        return area

    def _save(self, **kwargs):
        self._prefs = db.update_robot_prefs(self.child_id, **kwargs)
        self.prefs_changed.emit()

    def get_pref(self, key):
        return self._prefs.get(key)

    # ── Sound ────────────────────────────────────────────────────────
    def _sound_tab(self):
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(14)
        self._sliders = {}
        for key, label in (("master_volume", "Overall volume (the maximum)"),
                           ("speech_volume", "Wanees's voice"),
                           ("music_volume", "Music and calm sounds"),
                           ("sfx_volume", "Game sounds")):
            s = QSlider(Qt.Horizontal)
            s.setRange(0, 100)
            s.setValue(int(self._prefs.get(key, 0.5) * 100))
            s.valueChanged.connect(lambda v, k=key: self._save(**{k: v / 100.0}))
            self._sliders[key] = s
            form.addRow(label, s)
        self._music_on = QCheckBox("Music and calm sounds on")
        self._music_on.setChecked(bool(self._prefs.get("music_enabled", True)))
        self._music_on.toggled.connect(lambda v: self._save(music_enabled=v))
        self._sfx_on = QCheckBox("Game sound effects on")
        self._sfx_on.setChecked(bool(self._prefs.get("sfx_enabled", True)))
        self._sfx_on.toggled.connect(lambda v: self._save(sfx_enabled=v))
        form.addRow(self._music_on)
        form.addRow(self._sfx_on)

        from audio.audio_manager import get_audio
        self._device = QComboBox()
        self._device.addItem("System default", "")
        for name in get_audio().list_output_devices():
            self._device.addItem(name, name)
        self._device.activated.connect(self._change_device)
        form.addRow("Speakers", self._device)

        row = QHBoxLayout()
        for label, fn in (("Test voice", self._test_voice), ("Test game sound", self._test_sfx),
                          ("Stop all sound", lambda: get_audio().stop_all())):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch()
        form.addRow(row)
        form.addRow(_hint("Nothing the robot plays is ever louder than the overall volume. "
                          "While Wanees speaks, music is turned down and game sounds wait."))
        return w

    def _change_device(self, _index):
        from audio.audio_manager import get_audio
        ok = get_audio().set_output_device(self._device.currentData())
        if not ok:
            QMessageBox.warning(self, "Speakers", "That device could not be opened. "
                                                  "Wanees went back to the default speakers.")

    def _test_voice(self):
        from speech.tts_engine import speak
        line = {"ar": "أهلاً، أنا ونيس. صوتي كويس كده؟"}.get(
            self._lang, "Hello, I am Wanees. Is my voice okay like this?")
        speak(line, self.child_id, essential=True)

    def _test_sfx(self):
        from audio.audio_manager import get_audio
        if not get_audio().play_sfx("correct"):
            QMessageBox.information(self, "Game sound", "Game sounds are switched off or the "
                                                        "volume is zero, so nothing played.")

    # ── Privacy ──────────────────────────────────────────────────────
    def _privacy_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(10)
        self._switches = {}
        for key, label, hint in _SWITCHES:
            cb = QCheckBox(label)
            cb.setChecked(bool(self._prefs.get(key, False)))
            cb.setStyleSheet("font-size: 15px; font-weight: 700;")
            cb.toggled.connect(lambda val, k=key: self._save(**{k: val}))
            self._switches[key] = cb
            v.addWidget(cb)
            v.addWidget(_hint(hint))
        v.addSpacing(8)

        keep = QHBoxLayout()
        keep.addWidget(QLabel("Keep history for"))
        self._days = QSpinBox()
        self._days.setRange(1, 365)
        self._days.setValue(int(self._prefs.get("memory_retention_days", 30)))
        self._days.setSuffix(" days")
        self._days.valueChanged.connect(lambda d: self._save(memory_retention_days=d))
        keep.addWidget(self._days)
        purge = QPushButton("Delete older history now")
        purge.clicked.connect(self._purge)
        keep.addWidget(purge)
        keep.addStretch()
        v.addLayout(keep)

        row = QHBoxLayout()
        clear_hist = QPushButton("Delete ALL activity history")
        clear_hist.clicked.connect(self._clear_history)
        clear_mem = QPushButton("Forget what Wanees remembers")
        clear_mem.clicked.connect(self._clear_memory)
        row.addWidget(clear_hist)
        row.addWidget(clear_mem)
        row.addStretch()
        v.addLayout(row)

        # What Wanees remembers — every lasting note is visible and removable.
        title = QLabel("What Wanees remembers about this child")
        title.setStyleSheet("font-size: 15px; font-weight: 700;")
        v.addWidget(title)
        v.addWidget(_hint("Short facts Wanees noticed in conversation (a pet's name, a favourite "
                          "food) or that you typed here. He uses them in later conversations. "
                          "They are kept until you delete them, are stored only on the robot, "
                          "and are sent to the AI provider as part of a conversation only while "
                          "Cloud AI is on. Nothing is noted while \"Remember conversations\" is off."))
        self._facts = QListWidget()
        self._facts.setMinimumHeight(120)
        self._facts.setMaximumHeight(190)
        v.addWidget(self._facts)
        frow = QHBoxLayout()
        self._fact_edit = QLineEdit()
        self._fact_edit.setPlaceholderText("Add something Wanees should know, e.g. \"His sister is called Mariam\"")
        self._fact_edit.setMaxLength(db.MAX_FACT_LENGTH)
        self._fact_edit.returnPressed.connect(self._add_fact)
        add_fact = QPushButton("Add")
        add_fact.clicked.connect(self._add_fact)
        del_fact = QPushButton("Delete selected")
        del_fact.clicked.connect(self._delete_fact)
        frow.addWidget(self._fact_edit, 1)
        frow.addWidget(add_fact)
        frow.addWidget(del_fact)
        v.addLayout(frow)
        self._reload_facts()

        v.addWidget(_hint("Camera frames and microphone audio are processed on the robot and are "
                          "never saved. Speech-to-text and the natural voice use online services "
                          "when available; see the documentation for exactly what is sent."))
        v.addStretch()
        return w

    def _purge(self):
        n = db.purge_old_history(self.child_id, self._days.value())
        QMessageBox.information(self, "History", f"{n} old records deleted.")

    def _clear_history(self):
        if QMessageBox.question(self, "Delete history", "Delete all chat, emotion and "
                                "interaction history for this child? This cannot be undone."
                                ) == QMessageBox.Yes:
            db.clear_child_history(self.child_id)
            db.purge_old_history(self.child_id, 0)

    def _reload_facts(self):
        self._facts.clear()
        for f in db.get_child_facts(self.child_id):
            who = "you" if f.get("source") == "parent" else "Wanees"
            item = QListWidgetItem(f"{f['fact']}    ({who}, {str(f.get('last_seen', ''))[:10]})")
            item.setData(Qt.UserRole, f["fact_id"])
            self._facts.addItem(item)
        if not self._facts.count():
            item = QListWidgetItem("Nothing yet.")
            item.setFlags(Qt.NoItemFlags)
            self._facts.addItem(item)

    def _add_fact(self):
        if db.add_child_fact(self.child_id, self._fact_edit.text(), source="parent"):
            self._fact_edit.clear()
            self._reload_facts()

    def _delete_fact(self):
        item = self._facts.currentItem()
        fact_id = item.data(Qt.UserRole) if item else None
        if fact_id is not None:
            db.delete_child_fact(fact_id)
            self._reload_facts()

    def _clear_memory(self):
        if QMessageBox.question(self, "Forget", "Erase Wanees's long-term notes about this "
                                "child? This cannot be undone.") == QMessageBox.Yes:
            db.update_ai_memory(self.child_id, memory_summary="", last_topic="",
                                favorite_interaction="", last_comfort_strategy="")
            db.clear_child_facts(self.child_id)
            self._reload_facts()

    # ── Sensory ──────────────────────────────────────────────────────
    def _sensory_tab(self):
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(14)
        self._anim = QComboBox()
        for value, label in (("normal", "Normal — gentle blinking and soft transitions"),
                             ("low", "Low — blink only, no background motion"),
                             ("off", "Off — the face changes without any animation")):
            self._anim.addItem(label, value)
        self._anim.setCurrentIndex(max(0, self._anim.findData(self._prefs.get("animation_level"))))
        self._anim.activated.connect(lambda _i: self._save(animation_level=self._anim.currentData()))
        form.addRow("Animation", self._anim)
        self._speed = QComboBox()
        self._speed.addItem("Normal", "normal")
        self._speed.addItem("Slow — Wanees speaks slower", "slow")
        self._speed.setCurrentIndex(max(0, self._speed.findData(self._prefs.get("interaction_speed"))))
        self._speed.activated.connect(lambda _i: self._save(interaction_speed=self._speed.currentData()))
        form.addRow("Speaking speed", self._speed)
        self._lively = QCheckBox("Lively voice — brighter and quicker when Wanees is happy, "
                                 "softer when he comforts")
        self._lively.setChecked(bool(self._prefs.get("expressive_voice", True)))
        self._lively.toggled.connect(lambda val: self._save(expressive_voice=val))
        form.addRow("Voice mood", self._lively)
        form.addRow(_hint("Off: Wanees always speaks in the same even voice. "
                          "Slow speaking speed also keeps the voice even."))
        form.addRow(_hint("There are no flashing effects anywhere in the child's interface. "
                          "Animation changes apply the next time the home screen opens."))
        return w

    # ── AAC cards ────────────────────────────────────────────────────
    def _aac_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(_hint("Untick a card to hide it from this child's board. Cards marked 🔒 let the "
                          "child refuse, stop, ask for help or report discomfort and can never be hidden."))
        self._aac_list = QListWidget()
        v.addWidget(self._aac_list, 1)
        self._aac_list.itemChanged.connect(self._aac_toggled)

        add = QHBoxLayout()
        self._aac_cat = QComboBox()
        for key, emoji, labels, _c in vocab.CATEGORIES:
            self._aac_cat.addItem(f"{emoji} {labels['en']}", key)
        self._aac_emoji = QLineEdit()
        self._aac_emoji.setPlaceholderText("emoji")
        self._aac_emoji.setMaximumWidth(80)
        self._aac_label = QLineEdit()
        self._aac_label.setPlaceholderText("Card text (e.g. teddy bear)")
        self._aac_speech = QLineEdit()
        self._aac_speech.setPlaceholderText("Spoken message (e.g. I want my teddy bear)")
        add_btn = QPushButton("Add card")
        add_btn.clicked.connect(self._aac_add)
        del_btn = QPushButton("Delete selected custom card")
        del_btn.clicked.connect(self._aac_delete)
        for x in (self._aac_cat, self._aac_emoji, self._aac_label, self._aac_speech, add_btn, del_btn):
            add.addWidget(x)
        v.addLayout(add)
        self._aac_reload()
        return w

    def _aac_reload(self):
        self._aac_list.blockSignals(True)
        self._aac_list.clear()
        hidden = db.get_hidden_aac_cards(self.child_id)
        for cat, emoji, labels, _c in vocab.CATEGORIES:
            for card in vocab.cards_in(cat):
                text = f"{emoji} {labels['en']}  ›  {card.emoji} {vocab.text(card.label, self._clang)}"
                item = QListWidgetItem(("🔒 " if card.protected else "") + text)
                item.setData(Qt.UserRole, ("builtin", card.key))
                if card.protected:
                    item.setFlags(item.flags() & ~Qt.ItemIsUserCheckable)
                else:
                    item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                    item.setCheckState(Qt.Unchecked if card.key in hidden else Qt.Checked)
                self._aac_list.addItem(item)
        for row in db.list_custom_aac_cards(self.child_id):
            item = QListWidgetItem(f"⭐ custom  ›  {row['emoji']} {row['label']}"
                                   f"   —  says: {row['speech'] or row['label']}")
            item.setData(Qt.UserRole, ("custom", row["card_id"]))
            self._aac_list.addItem(item)
        self._aac_list.blockSignals(False)

    def _aac_toggled(self, item):
        kind, key = item.data(Qt.UserRole)
        if kind == "builtin":
            store.set_hidden(self.child_id, key, item.checkState() != Qt.Checked)

    def _aac_add(self):
        label = self._aac_label.text().strip()
        if not label:
            return
        db.add_custom_aac_card(self.child_id, self._aac_cat.currentData(), label,
                               self._aac_emoji.text().strip() or "⭐",
                               self._aac_speech.text().strip())
        for field in (self._aac_label, self._aac_speech, self._aac_emoji):
            field.clear()
        self._aac_reload()

    def _aac_delete(self):
        item = self._aac_list.currentItem()
        if item and item.data(Qt.UserRole)[0] == "custom":
            db.delete_custom_aac_card(item.data(Qt.UserRole)[1])
            self._aac_reload()

    # ── Schedule ─────────────────────────────────────────────────────
    def _schedule_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(_hint("The child's visual routine, top to bottom. If it is empty the "
                          "standard daily routine is used until you add your own steps."))
        self._sched_list = QListWidget()
        v.addWidget(self._sched_list, 1)
        row = QHBoxLayout()
        self._sched_emoji = QLineEdit()
        self._sched_emoji.setPlaceholderText("emoji")
        self._sched_emoji.setMaximumWidth(80)
        self._sched_label = QLineEdit()
        self._sched_label.setPlaceholderText("Activity (e.g. Speech therapy)")
        self._sched_note = QLineEdit()
        self._sched_note.setPlaceholderText("Short note (optional)")
        add = QPushButton("Add step")
        add.clicked.connect(self._sched_add)
        up = QPushButton("▲")
        up.clicked.connect(lambda: self._sched_move(-1))
        down = QPushButton("▼")
        down.clicked.connect(lambda: self._sched_move(1))
        delete = QPushButton("Delete")
        delete.clicked.connect(self._sched_delete)
        default = QPushButton("Load standard routine")
        default.clicked.connect(self._sched_default)
        for x in (self._sched_emoji, self._sched_label, self._sched_note, add, up, down, delete, default):
            row.addWidget(x)
        v.addLayout(row)
        self._sched_reload()
        return w

    def _sched_reload(self, select_id=None):
        self._sched_list.clear()
        for it in db.get_schedule(self.child_id):
            item = QListWidgetItem(f"{it['emoji']}  {it['label']}"
                                   + (f"   —  {it['note']}" if it["note"] else "")
                                   + ("   ✅ done today" if it["done"] else ""))
            item.setData(Qt.UserRole, it["item_id"])
            self._sched_list.addItem(item)
            if it["item_id"] == select_id:
                self._sched_list.setCurrentItem(item)

    def _sched_add(self):
        label = self._sched_label.text().strip()
        if label:
            db.add_schedule_item(self.child_id, label, self._sched_emoji.text().strip() or "⭐",
                                 self._sched_note.text().strip())
            for field in (self._sched_label, self._sched_note, self._sched_emoji):
                field.clear()
            self._sched_reload()

    def _sched_current(self):
        item = self._sched_list.currentItem()
        return item.data(Qt.UserRole) if item else None

    def _sched_move(self, delta):
        item_id = self._sched_current()
        if item_id is not None:
            db.move_schedule_item(item_id, delta)
            self._sched_reload(item_id)

    def _sched_delete(self):
        item_id = self._sched_current()
        if item_id is not None:
            db.delete_schedule_item(item_id)
            self._sched_reload()

    def _sched_default(self):
        from ui.visual_schedule import seed_default_schedule
        if not db.get_schedule(self.child_id):
            seed_default_schedule(self.child_id, self._lang)
        self._sched_reload()

    # ── Robot body ───────────────────────────────────────────────────
    def _body_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self._body_status = QLabel()
        self._body_status.setWordWrap(True)
        self._body_status.setTextFormat(Qt.RichText)
        v.addWidget(self._body_status)
        row = QHBoxLayout()
        for label, gesture in (("Wiggle", "wiggle"), ("Nod", "nod_forward"),
                               ("Turn left", "turn_left"), ("Turn right", "turn_right")):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, g=gesture: self._test_gesture(g))
            row.addWidget(b)
        stop = QPushButton("STOP")
        stop.clicked.connect(self._stop_body)
        row.addWidget(stop)
        row.addStretch()
        v.addLayout(row)
        v.addWidget(_hint("On a computer these buttons drive the SIMULATED body only — nothing "
                          "moves. On the robot they move it only after the wiring is entered in "
                          "config/hardware_config.json and motion_enabled is set to true."))
        v.addStretch()
        self._body_refresh()
        return w

    def _body_refresh(self, last=""):
        from hardware import get_hardware
        st = get_hardware().status()
        lines = [f"<b>Backend:</b> {st.backend}",
                 f"<b>Connected:</b> {st.connected}",
                 f"<b>Motors available:</b> {st.motors_available}",
                 f"<b>Motion enabled:</b> {st.motion_enabled}",
                 f"<b>Sensors:</b> {st.sensors}"]
        lines += [f"• {n}" for n in st.notes]
        if last:
            lines.append(f"<b>Last test:</b> {last}")
        self._body_status.setText("<br>".join(lines))

    def _test_gesture(self, name):
        from hardware import get_hardware
        hw = get_hardware()
        if hw.name != "simulated":
            if QMessageBox.question(self, "Move the robot", "This will move the real robot. "
                                    "Is the area around it clear?") != QMessageBox.Yes:
                return
        ok = hw.gesture(name)
        self._body_refresh(f"{name} → {'ran' if ok else 'refused (motion not enabled)'} on {hw.name}")

    def _stop_body(self):
        from hardware import get_hardware
        get_hardware().emergency_stop()
        self._body_refresh("stop sent")
