"""Grown-ups → the parent's control over Wanees's daily companionship.

Tabs:
  About my child — the detailed questionnaire (used in every conversation)
  Reminders      — appointments and events; Wanees reminds the child before
                   and asks afterwards how it went
  Daily summary  — the end-of-day report, plus check-in times and language
  Voice          — choose Wanees's ElevenLabs voice, hear it, emotional voice on/off
  Colours & text — the parent's colours and text size, reset to default
"""
import threading
from datetime import datetime, timedelta

from PySide6.QtCore import QDate, QTime, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDateEdit, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
                               QListWidget, QListWidgetItem, QTabWidget, QTextBrowser,
                               QTimeEdit, QVBoxLayout, QWidget)

import database.db_manager as db
from ui.child_details_form import ChildDetailsForm
from ui.styles import COLORS, MAIN_STYLE

_EMOJIS = ["⏰ Other", "🩺 Doctor", "🦷 Dentist", "🗣 Therapy", "🏫 School", "🏊 Swimming",
           "⚽ Sports", "🎂 Birthday", "💇 Haircut", "🚗 Trip", "💊 Medicine", "👵 Visit family",
           "🛒 Shopping", "🛁 Bath", "🛏 Bedtime"]
_BEFORE = [(10, "10 minutes before"), (15, "15 minutes before"), (30, "30 minutes before"),
           (45, "45 minutes before"), (60, "1 hour before"), (0, "Don't remind")]
_AFTER = [(60, "Ask 1 hour after"), (30, "Ask 30 minutes after"), (120, "Ask 2 hours after"),
          (0, "Don't ask afterwards")]
_REPEAT = [("none", "Once"), ("daily", "Every day"), ("weekly", "Every week")]
# ElevenLabs standard voices — each checked to speak on a free plan.
VOICES = [
    ("Brian", "nPczCjzI2devNBz1zQrb", "male"), ("George", "JBFqnCBsd6RMkjVDRZzb", "male"),
    ("Charlie", "IKne3meq5aSn9XLyUdCD", "male"), ("Liam", "TX3LPaxmHKxFdv7VOQHJ", "male"),
    ("Will", "bIHbv24MWmeRgasZH58o", "male"), ("Eric", "cjVigY5qzO86Huf0OWal", "male"),
    ("Chris", "iP95p4xoKVk53GoZ742B", "male"), ("Daniel", "onwK4e9ZLuTAKqWW03F9", "male"),
    ("Callum", "N2lVS1w4EtoT3dr4eOWO", "male"), ("Bill", "pqHfZKP75CvOlQylNhV4", "male"),
    ("Roger", "CwhRBWXzGAHq8TQ4Fs17", "male"), ("River", "SAz9YHcvj6GT2YYXdXww", "neutral"),
    ("Sarah", "EXAVITQu4vr4xnSDxMaL", "female"), ("Laura", "FGY2WhTYpPnrIDTdsKH5", "female"),
    ("Alice", "Xb7hH8MSUJpSbSDYk0k2", "female"), ("Matilda", "XrExE9yKIg1WjnnlVkGX", "female"),
    ("Lily", "pFZP5JQG7iQjIQuC4Bku", "female"), ("Jessica", "cgSgspJ2msm6clMCkdW9", "female"),
]
_SAMPLE = {
    "en": "[excited] Hi! I'm Wanees. [gasps] I'm so happy to see you!",
    "ar": "[excited] أهلاً! أنا ونيس. [gasps] أنا مبسوط قوي إني شايفك!",
    "de": "[excited] Hallo! Ich bin Wanees. [gasps] Ich freue mich so, dich zu sehen!",
}
_SUMMARY_LANG = [("auto", "Child's language"), ("en", "English"), ("ar", "Arabic"),
                 ("de", "German")]


def _btn(text, color):
    b = QPushButton(text)
    b.setMinimumHeight(44)
    b.setStyleSheet(f"QPushButton {{ background: {color}; color: white; border: none;"
                    f" border-radius: 12px; padding: 8px 22px; font-size: 14px; font-weight: 700; }}")
    return b


def _section(text):
    lbl = QLabel(text.upper())
    lbl.setStyleSheet(f"font-size: 11px; font-weight: 800; letter-spacing: 2px;"
                      f" color: {COLORS['teal_deep']}; padding-top: 10px;")
    return lbl


def _scroll(widget):
    s = QScrollArea()
    s.setWidgetResizable(True)
    s.setFrameShape(QFrame.NoFrame)
    s.setStyleSheet("QScrollArea { background: transparent; border: none; }")
    s.setWidget(widget)
    return s


class ParentCareScreen(QWidget):
    go_back = Signal()
    _summary_done = Signal(str, str)     # day, text (from the worker thread)
    _voice_status = Signal(str)          # sample playback result (worker thread)

    def __init__(self, child_id, tab="profile", parent=None):
        super().__init__(parent)
        self.child_id = child_id
        self.child = db.get_child(child_id) or {}
        self.setStyleSheet(MAIN_STYLE)
        self._summary_done.connect(self._on_summary_done)
        self._voice_status.connect(lambda t: self.v_status.setText(t))

        root = QVBoxLayout(self)
        root.setContentsMargins(36, 24, 36, 24)
        root.setSpacing(12)
        head = QHBoxLayout()
        back = QPushButton("←  Back")
        back.setMinimumHeight(44)
        back.setStyleSheet(f"QPushButton {{ background: white; color: {COLORS['text']};"
                           f" border: 2px solid {COLORS['teal']}; border-radius: 12px;"
                           " padding: 6px 20px; font-size: 14px; font-weight: 700; }")
        back.clicked.connect(self.go_back.emit)
        name = self.child.get("name", "your child")
        title = QLabel(f"Caring for {name}")
        title.setStyleSheet(f"font-size: 24px; font-weight: 800; color: {COLORS['text']};")
        head.addWidget(back)
        head.addSpacing(16)
        head.addWidget(title)
        head.addStretch()
        root.addLayout(head)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_profile_tab(), f"🧒  About {name}")
        self.tabs.addTab(self._build_reminders_tab(), "⏰  Reminders")
        self.tabs.addTab(self._build_summary_tab(), "📝  Daily summary")
        self.tabs.addTab(self._build_voice_tab(), "🔊  Voice")
        from ui.look_settings import LookSettings
        self.look = LookSettings()
        self.tabs.addTab(_scroll(self.look), "🎨  Colours & text")
        root.addWidget(self.tabs, 1)
        self.tabs.setCurrentIndex({"profile": 0, "reminders": 1, "summary": 2,
                                   "voice": 3, "look": 4}.get(tab, 0))

    # ── About my child ───────────────────────────────────────────────
    def _build_profile_tab(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        intro = QLabel("Wanees uses every answer here in his conversations — names, what calms "
                       f"{self.child.get('name', 'your child')}, what to avoid. All optional; "
                       "change them any time.")
        intro.setWordWrap(True)
        intro.setStyleSheet(f"font-size: 13px; color: {COLORS['text_light']};")
        lay.addWidget(intro)
        self.details_form = ChildDetailsForm()
        self.details_form.set_answers(db.get_child_details(self.child_id))
        lay.addWidget(_scroll(self.details_form), 1)
        row = QHBoxLayout()
        self.details_status = QLabel("")
        self.details_status.setStyleSheet(f"color: {COLORS['teal_deep']}; font-weight: 700;")
        save = _btn("💾  Save", COLORS["teal"])
        save.clicked.connect(self.save_details)
        row.addWidget(self.details_status)
        row.addStretch()
        row.addWidget(save)
        lay.addLayout(row)
        return page

    def save_details(self):
        db.set_child_details(self.child_id, self.details_form.answers())
        self.details_status.setText("Saved ✓ — Wanees will use this from the next sentence.")

    # ── Reminders ────────────────────────────────────────────────────
    def _build_reminders_tab(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.addWidget(_section("Add an appointment or event"))
        form = QGridLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)
        self.r_title = QLineEdit()
        self.r_title.setPlaceholderText("What is it? e.g. the doctor appointment")
        self.r_emoji = QComboBox()
        self.r_emoji.addItems(_EMOJIS)
        self.r_date = QDateEdit(QDate.currentDate())
        self.r_date.setCalendarPopup(True)
        self.r_date.setDisplayFormat("ddd d MMM yyyy")
        self.r_time = QTimeEdit(QTime(18, 0))
        self.r_time.setDisplayFormat("HH:mm")
        self.r_before = QComboBox()
        for v, label in _BEFORE:
            self.r_before.addItem(label, v)
        self.r_before.setCurrentIndex(2)       # 30 minutes
        self.r_after = QComboBox()
        for v, label in _AFTER:
            self.r_after.addItem(label, v)
        self.r_repeat = QComboBox()
        for v, label in _REPEAT:
            self.r_repeat.addItem(label, v)
        form.addWidget(QLabel("What"), 0, 0)
        form.addWidget(self.r_title, 0, 1, 1, 3)
        form.addWidget(QLabel("Picture"), 1, 0)
        form.addWidget(self.r_emoji, 1, 1)
        form.addWidget(QLabel("Repeat"), 1, 2)
        form.addWidget(self.r_repeat, 1, 3)
        form.addWidget(QLabel("Date"), 2, 0)
        form.addWidget(self.r_date, 2, 1)
        form.addWidget(QLabel("Time"), 2, 2)
        form.addWidget(self.r_time, 2, 3)
        form.addWidget(QLabel("Remind"), 3, 0)
        form.addWidget(self.r_before, 3, 1)
        form.addWidget(QLabel("Afterwards"), 3, 2)
        form.addWidget(self.r_after, 3, 3)
        lay.addLayout(form)
        add_row = QHBoxLayout()
        self.r_status = QLabel("")
        self.r_status.setStyleSheet(f"color: {COLORS['teal_deep']}; font-weight: 700;")
        add = _btn("＋  Add reminder", COLORS["teal"])
        add.clicked.connect(self.add_reminder)
        add_row.addWidget(self.r_status)
        add_row.addStretch()
        add_row.addWidget(add)
        lay.addLayout(add_row)

        lay.addWidget(_section("Coming up and recent"))
        holder = QWidget()
        self.r_list = QVBoxLayout(holder)
        self.r_list.setSpacing(6)
        lay.addWidget(_scroll(holder), 1)
        self.refresh_reminders()
        return page

    def add_reminder(self):
        title = self.r_title.text().strip()
        if not title:
            self.r_status.setText("Please write what the appointment is.")
            return
        d, t = self.r_date.date(), self.r_time.time()
        due = datetime(d.year(), d.month(), d.day(), t.hour(), t.minute())
        if due < datetime.now() - timedelta(minutes=5) and self.r_repeat.currentData() == "none":
            self.r_status.setText("That time has already passed.")
            return
        db.add_reminder(self.child_id, title, due,
                        emoji=self.r_emoji.currentText().split(" ")[0],
                        remind_before_min=self.r_before.currentData(),
                        ask_after_min=self.r_after.currentData(),
                        repeat=self.r_repeat.currentData())
        self.r_title.clear()
        self.r_status.setText(f"Added ✓ — {title}, {due.strftime('%a %d %b %H:%M')}")
        self.refresh_reminders()

    def refresh_reminders(self):
        while self.r_list.count():
            item = self.r_list.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        since = (datetime.now() - timedelta(days=7)).isoformat()
        rows = db.list_reminders(self.child_id, since=since)
        if not rows:
            empty = QLabel("No reminders yet.")
            empty.setStyleSheet(f"color: {COLORS['text_light']};")
            self.r_list.addWidget(empty)
        for r in rows:
            self.r_list.addWidget(self._reminder_row(r))
        self.r_list.addStretch()

    def _reminder_row(self, r):
        row = QFrame()
        row.setStyleSheet("QFrame { background: rgba(255,255,255,0.92);"
                          f" border: 1.5px solid {COLORS['border']}; border-radius: 12px; }}")
        h = QHBoxLayout(row)
        due = datetime.fromisoformat(r["due_at"])
        bits = [f"<b>{r['emoji']} {r['title']}</b> — {due.strftime('%a %d %b, %H:%M')}"]
        if r["repeat"] != "none":
            bits.append(dict(_REPEAT)[r["repeat"]].lower())
        if r["remind_before_min"]:
            bits.append(f"remind {r['remind_before_min']} min before"
                        + (" ✓" if r["reminded_at"] else ""))
        if r["ask_after_min"]:
            bits.append("asks afterwards" + (" ✓" if r["followed_up_at"] else ""))
        text = " · ".join(bits)
        if r.get("outcome"):
            text += f"<br>How it went, in {self.child.get('name', 'their')}'s words: <i>{r['outcome']}</i>"
        lbl = QLabel(text)
        lbl.setTextFormat(Qt.RichText)
        lbl.setWordWrap(True)
        lbl.setStyleSheet(f"border: none; font-size: 13px; color: {COLORS['text']};")
        delete = QPushButton("🗑")
        delete.setFixedSize(44, 40)
        delete.setStyleSheet(f"QPushButton {{ border: 1.5px solid {COLORS['danger']};"
                             " border-radius: 10px; background: white; font-size: 16px; }")
        delete.clicked.connect(lambda _=False, rid=r["reminder_id"]: self._delete(rid))
        h.addWidget(lbl, 1)
        h.addWidget(delete)
        return row

    def _delete(self, reminder_id):
        db.delete_reminder(reminder_id)
        self.refresh_reminders()

    # ── Daily summary ────────────────────────────────────────────────
    def _build_summary_tab(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        prefs = db.get_robot_prefs(self.child_id)

        lay.addWidget(_section("Daily conversations Wanees starts himself"))
        grid = QGridLayout()
        self.ck_enabled = QCheckBox("Morning and evening check-ins "
                                    "(\"What will you do today?\" / \"How was your day?\")")
        self.ck_enabled.setChecked(bool(prefs.get("checkins_enabled", True)))
        self.ck_morning = QTimeEdit(QTime.fromString(prefs.get("morning_checkin", "08:00"), "HH:mm"))
        self.ck_evening = QTimeEdit(QTime.fromString(prefs.get("evening_checkin", "17:30"), "HH:mm"))
        self.ck_summary = QTimeEdit(QTime.fromString(prefs.get("daily_summary_time", "20:30"), "HH:mm"))
        for w in (self.ck_morning, self.ck_evening, self.ck_summary):
            w.setDisplayFormat("HH:mm")
        self.ck_lang = QComboBox()
        for v, label in _SUMMARY_LANG:
            self.ck_lang.addItem(label, v)
        langs = [v for v, _ in _SUMMARY_LANG]
        current = prefs.get("summary_language", "auto")
        self.ck_lang.setCurrentIndex(langs.index(current) if current in langs else 0)
        grid.addWidget(self.ck_enabled, 0, 0, 1, 4)
        grid.addWidget(QLabel("Morning from"), 1, 0)
        grid.addWidget(self.ck_morning, 1, 1)
        grid.addWidget(QLabel("Evening from"), 1, 2)
        grid.addWidget(self.ck_evening, 1, 3)
        grid.addWidget(QLabel("Write summary at"), 2, 0)
        grid.addWidget(self.ck_summary, 2, 1)
        grid.addWidget(QLabel("Summary language"), 2, 2)
        grid.addWidget(self.ck_lang, 2, 3)
        lay.addLayout(grid)
        for w in (self.ck_morning, self.ck_evening, self.ck_summary):
            w.timeChanged.connect(self.save_checkin_settings)
        self.ck_enabled.toggled.connect(self.save_checkin_settings)
        self.ck_lang.currentIndexChanged.connect(self.save_checkin_settings)

        lay.addWidget(_section("End-of-day summary"))
        row = QHBoxLayout()
        self.day_pick = QComboBox()
        self.day_pick.currentIndexChanged.connect(self.show_selected_day)
        self.write_btn = _btn("✍  Write today's summary now", COLORS["teal"])
        self.write_btn.clicked.connect(self.write_today)
        self.sum_status = QLabel("")
        self.sum_status.setStyleSheet(f"color: {COLORS['teal_deep']}; font-weight: 700;")
        row.addWidget(QLabel("Day"))
        row.addWidget(self.day_pick, 1)
        row.addWidget(self.write_btn)
        lay.addLayout(row)
        lay.addWidget(self.sum_status)
        self.sum_view = QTextBrowser()
        self.sum_view.setStyleSheet(f"QTextBrowser {{ background: white; border: 1.5px solid"
                                    f" {COLORS['border']}; border-radius: 12px; padding: 12px;"
                                    " font-size: 14px; }")
        lay.addWidget(self.sum_view, 1)
        self.refresh_days()
        return page

    def save_checkin_settings(self, *_):
        db.update_robot_prefs(
            self.child_id,
            checkins_enabled=self.ck_enabled.isChecked(),
            morning_checkin=self.ck_morning.time().toString("HH:mm"),
            evening_checkin=self.ck_evening.time().toString("HH:mm"),
            daily_summary_time=self.ck_summary.time().toString("HH:mm"),
            summary_language=self.ck_lang.currentData(),
        )

    def refresh_days(self, select=None):
        today = datetime.now().date().isoformat()
        days = [s["day"] for s in db.list_daily_summaries(self.child_id)]
        if today not in days:
            days.insert(0, today)
        self.day_pick.blockSignals(True)
        self.day_pick.clear()
        for d in days:
            self.day_pick.addItem("Today" if d == today else d, d)
        self.day_pick.blockSignals(False)
        idx = self.day_pick.findData(select or days[0])
        self.day_pick.setCurrentIndex(max(idx, 0))
        self.show_selected_day()

    def show_selected_day(self, *_):
        day = self.day_pick.currentData()
        s = db.get_daily_summary(self.child_id, day) if day else None
        if s:
            self.sum_view.setPlainText(s["text"])
            how = "written by AI" if s["source"] == "ai" else "written without AI"
            self.sum_status.setText(f"{how} · {s['created_at'][:16].replace('T', ' ')}")
        else:
            self.sum_view.setPlainText("No summary yet for this day. It is written automatically "
                                       "in the evening, or tap \"Write today's summary now\".")
            self.sum_status.setText("")

    def write_today(self):
        day = datetime.now().date().isoformat()
        self.write_btn.setEnabled(False)
        self.sum_status.setText("Writing the summary… this can take up to a minute.")

        def work():
            from core import daily_summary
            try:
                text = daily_summary.write_summary(self.child_id, day, force=True)
            except Exception as e:
                text = f"Could not write the summary: {e}"
            self._summary_done.emit(day, text)
        threading.Thread(target=work, daemon=True).start()

    def _on_summary_done(self, day, _text):
        self.write_btn.setEnabled(True)
        self.refresh_days(select=day)

    # ── Voice ────────────────────────────────────────────────────────
    def _current_voice_id(self):
        from speech.tts_engine import _load_tts_config
        return (_load_tts_config().get("elevenlabs_voice_id") or "").strip()

    def _voice_name(self, vid):
        return next((n for n, v, _ in VOICES if v == vid), vid or "not set")

    def _build_voice_tab(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        prefs = db.get_robot_prefs(self.child_id)

        lay.addWidget(_section("Feelings in the voice"))
        self.v_lively = QCheckBox("😃  Emotional voice — excited when greeting, sad with a sad child, "
                                  "gasps and laughs (ElevenLabs)")
        self.v_lively.setChecked(bool(prefs.get("expressive_voice", True)))
        self.v_lively.toggled.connect(
            lambda on: db.update_robot_prefs(self.child_id, expressive_voice=bool(on)))
        lay.addWidget(self.v_lively)

        lay.addWidget(_section("Wanees's voice"))
        self.v_current = QLabel()
        self.v_current.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {COLORS['text']};")
        lay.addWidget(self.v_current)
        self.v_list = QListWidget()
        self.v_list.setStyleSheet("QListWidget { font-size: 15px; } QListWidget::item { padding: 8px; }")
        current = self._current_voice_id()
        for name, vid, kind in VOICES:
            item = QListWidgetItem(f"{name}   ({kind})")
            item.setData(Qt.UserRole, vid)
            self.v_list.addItem(item)
            if vid == current:
                self.v_list.setCurrentItem(item)
        lay.addWidget(self.v_list, 1)

        row = QHBoxLayout()
        hear = _btn("▶  Hear this voice", COLORS["teal_deep"])
        hear.clicked.connect(self.play_sample)
        use = _btn("✓  Use this voice", COLORS["teal"])
        use.clicked.connect(lambda: self.use_voice(
            self.v_list.currentItem().data(Qt.UserRole) if self.v_list.currentItem() else ""))
        row.addWidget(hear)
        row.addWidget(use)
        row.addStretch()
        lay.addLayout(row)

        lay.addWidget(_section("A voice from your ElevenLabs Voice Library"))
        paste_row = QHBoxLayout()
        self.v_paste = QLineEdit()
        self.v_paste.setPlaceholderText("Paste the Voice ID from elevenlabs.io (Voices → ⋯ → Copy voice ID)")
        use_pasted = _btn("Use", COLORS["teal"])
        use_pasted.clicked.connect(lambda: self.use_voice(self.v_paste.text().strip()))
        paste_row.addWidget(self.v_paste, 1)
        paste_row.addWidget(use_pasted)
        lay.addLayout(paste_row)

        self.v_status = QLabel("Hearing a sample uses about 60 characters of your ElevenLabs allowance.")
        self.v_status.setWordWrap(True)
        self.v_status.setStyleSheet(f"color: {COLORS['teal_deep']}; font-weight: 700;")
        lay.addWidget(self.v_status)
        self._show_current_voice()
        return page

    def _show_current_voice(self):
        self.v_current.setText(f"Now speaking with: {self._voice_name(self._current_voice_id())}")

    def use_voice(self, vid):
        import re
        if not re.fullmatch(r"[A-Za-z0-9]{15,40}", vid or ""):
            self.v_status.setText("That does not look like an ElevenLabs voice ID.")
            return
        from core.provider_control import set_config_value
        set_config_value("elevenlabs_voice_id", vid)
        self._show_current_voice()
        self.v_status.setText(f"Saved ✓ — Wanees now speaks with {self._voice_name(vid)}.")

    def play_sample(self):
        item = self.v_list.currentItem()
        vid = self.v_paste.text().strip() or (item.data(Qt.UserRole) if item else "")
        if not vid:
            self.v_status.setText("Choose a voice first.")
            return
        lang = self.child.get("language", "en")
        text = _SAMPLE.get(lang, _SAMPLE["en"])
        self.v_status.setText(f"Playing {self._voice_name(vid)}…")

        def work():
            from speech import tts_engine as t
            cfg = t._load_tts_config()
            key = (cfg.get("elevenlabs_api_key") or "").strip()
            if not key:
                self._voice_status.emit("No ElevenLabs key — add it in Grown-ups → AI providers.")
                return
            cfg = dict(cfg, elevenlabs_voice_id=vid,
                       elevenlabs_model=cfg.get("elevenlabs_expressive_model", t.EXPRESSIVE_MODEL))
            try:
                mp3 = t._generate_elevenlabs_mp3(text, key, cfg)
                t._play_with_pygame(mp3)
                self._voice_status.emit(f"That was {self._voice_name(vid)}. "
                                        "Tap “Use this voice” to keep it.")
            except Exception as e:
                self._voice_status.emit(f"Could not play the sample: {str(e)[:120]}")
        threading.Thread(target=work, daemon=True).start()
