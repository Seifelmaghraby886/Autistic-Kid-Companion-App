"""
Wanees OS — Home  (the robot's face + the child's picture cards)
===============================================================
This is the screen the robot boots into. The whole display is Wanees's face;
along the bottom is one row of large picture cards — the child's voice.

    ┌──────────────────────────────────────────────┐
    │                                          ⋯   │  ← parent: press and hold
    │              ( the face )                    │
    │                                              │
    │        what Wanees just said (big text)      │
    ├──────────────────────────────────────────────┤
    │  ✋ Break │ 😊 I feel │ 🍎 I want │ 🎮 Play │ 🆘 Help │ 🎙 Talk │
    └──────────────────────────────────────────────┘

AAC first: every interaction can be done with the cards alone. Speech is an
extra — Wanees also listens (when a parent allows it) and the 🎙 card is
tap-to-talk. There are never more than six choices on screen, a card is
always in the same place, and "break" is always one tap away.

The screen only *displays*: what a card means is decided by
core.interaction.InteractionController, what is said by ConversationEngine.
"""

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QProgressBar,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

import database.db_manager as db
from aac import store
from aac import vocabulary as vocab
from ui.robot_face import RobotFace
from ui.styles import COLORS

INK = "#243B53"
HOME_RETURN_MS = 20000          # the card row goes back to home after this idle time

_T = {
    "talk":     {"en": "Talk",            "ar": "اتكلم"},
    "back":     {"en": "Back",            "ar": "رجوع"},
    "more":     {"en": "More",            "ar": "كمان"},
    "ready":    {"en": "I'm ready",       "ar": "أنا جاهز"},
    "hello":    {"en": "Hello!",          "ar": "أهلاً!"},
    "you_said": {"en": "You:  ",          "ar": "إنت:  "},
    "quiet":    {"en": "Quiet time. I am here.", "ar": "وقت هدوء. أنا هنا."},
    "grownup":  {"en": "📣  Calling a grown-up",  "ar": "📣  بننادي حد كبير"},
    "mic_off":  {"en": "The microphone is off. Use the cards.",
                 "ar": "الميكروفون مقفول. استخدم الكروت."},
    "no_mic":   {"en": "I can't hear the microphone. Use the cards.",
                 "ar": "مش سامع الميكروفون. استخدم الكروت."},
    "hold":     {"en": "Grown-ups: press and hold", "ar": "للكبار: دوس وخليك دايس"},
    "comfort":  {"en": "I am here with you.\nWould you like a calm moment?",
                 "ar": "أنا معاك.\nتحب ناخد لحظة هدوء؟"},
}


class AACCardButton(QPushButton):
    """One large picture card: an emoji above a short label."""

    chosen = Signal(str)

    def __init__(self, key, emoji, label, color, parent=None):
        super().__init__(parent)
        self.key = key
        self.custom = None
        self._color = color
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(120, 118)
        self.setMaximumWidth(280)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 10, 8, 10)
        lay.setSpacing(4)
        self._emoji = QLabel(emoji)
        self._emoji.setAlignment(Qt.AlignCenter)
        self._label = QLabel(label)
        self._label.setAlignment(Qt.AlignCenter)
        self._label.setWordWrap(True)
        for w in (self._emoji, self._label):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
            lay.addWidget(w)
        self.set_highlight(False)
        self.clicked.connect(lambda: self.chosen.emit(self.key))

    def label_text(self) -> str:
        return self._label.text()

    def set_highlight(self, on: bool):
        """Thick border while the scan menu is reading this card aloud."""
        width = 6 if on else 3
        bg = "#FFF8E1" if on else "#FFFFFF"
        self.setStyleSheet(f"""
            QPushButton {{
                background: {bg}; border: {width}px solid {self._color};
                border-radius: 24px;
            }}
            QPushButton:pressed {{ background: #E6F3F5; }}
        """)
        self._emoji.setStyleSheet("font-size: 46px; background: transparent; border: none;")
        self._label.setStyleSheet(
            f"font-size: 19px; font-weight: 700; color: {INK};"
            f"background: transparent; border: none;")


class HoldButton(QWidget):
    """Parent gate: fires only after a deliberate 1.5 s press-and-hold, so a
    child tapping around the screen never lands in the grown-up area."""

    held = Signal()
    HOLD_MS = 1500

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(64, 64)
        self._progress = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(30)
        self._timer.timeout.connect(self._step)

    def mousePressEvent(self, _e):
        self._progress = 0.0
        self._timer.start()

    def mouseReleaseEvent(self, _e):
        self._timer.stop()
        self._progress = 0.0
        self.update()

    def _step(self):
        self._progress += self._timer.interval() / self.HOLD_MS
        if self._progress >= 1.0:
            self._timer.stop()
            self._progress = 0.0
            self.held.emit()
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(36, 59, 83, 28))
        p.drawEllipse(10, 10, 44, 44)
        p.setBrush(QColor(36, 59, 83, 120))
        for i in range(3):
            p.drawEllipse(21 + i * 9, 30, 5, 5)
        if self._progress > 0:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(COLORS["teal"]), 5, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(8, 8, 48, 48, 90 * 16, int(-360 * 16 * self._progress))


class WaneesShell(QWidget):
    """The robot's home: face + AAC row. Displays the engine; decides nothing."""

    navigate = Signal(str)

    def __init__(self, child_id, engine, interaction=None, parent=None):
        super().__init__(parent)
        self.child_id = child_id
        self.engine = engine
        self._child = db.get_child(child_id) or {}
        self._lang = self._child.get("language", "en")
        self._clang = self._lang if self._lang in ("en", "ar") else "en"   # card text
        self._prefs = db.get_robot_prefs(child_id)
        self._mode = "home"
        self._page = 0
        self._category = None
        self._cards = []
        self._scan = None

        if interaction is None:
            from core.interaction import InteractionController
            interaction = InteractionController(child_id, engine, parent=self)
        self.interaction = interaction

        self.setStyleSheet("background: #DDEBF2;")
        if self._lang == "ar":
            self.setLayoutDirection(Qt.RightToLeft)
        self._home_timer = QTimer(self)        # must exist before the row is built
        self._home_timer.setSingleShot(True)
        self._home_timer.timeout.connect(self.show_home_row)
        self._build_ui()
        self._connect()

        # Start once the screen has settled; a child timer dies with the widget
        # so Wanees never greets on top of another screen.
        self._start_timer = QTimer(self)
        self._start_timer.setSingleShot(True)
        self._start_timer.timeout.connect(self._start_engine)
        self._start_timer.start(600)

    # ── construction ─────────────────────────────────────────────────
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        level = self._prefs.get("animation_level", "normal")
        try:
            from ui.styles import reduce_motion
            if reduce_motion() and level == "normal":
                level = "low"
        except Exception:
            pass
        self._face = RobotFace(animation_level=level)
        root.addWidget(self._face, 1)

        # overlays on the face (children of the face so they move with it)
        self._parent_btn = HoldButton(self._face)
        self._parent_btn.setToolTip(self._tr("hold"))
        self._parent_btn.held.connect(lambda: self.navigate.emit("parent_hub"))

        self._presence = QLabel("", self._face)
        self._presence.setFixedSize(16, 16)
        self._presence.setStyleSheet("background: rgba(36,59,83,0.18); border-radius: 8px;")

        self._banner = QLabel("", self._face)
        self._banner.setAlignment(Qt.AlignCenter)
        self._banner.setStyleSheet(
            f"background: #FFF3D6; color: {INK}; border: 3px solid #F0B040;"
            f"border-radius: 22px; font-size: 24px; font-weight: 800; padding: 12px 28px;")
        self._banner.hide()
        self._banner_timer = QTimer(self)
        self._banner_timer.setSingleShot(True)
        self._banner_timer.timeout.connect(self._banner.hide)

        # caption strip: Wanees's words, and what he heard
        strip = QFrame()
        strip.setStyleSheet("background: #DDEBF2;")
        sl = QVBoxLayout(strip)
        sl.setContentsMargins(40, 0, 40, 8)
        sl.setSpacing(2)
        self._reply = QLabel(self._tr("hello"))
        self._reply.setAlignment(Qt.AlignCenter)
        self._reply.setWordWrap(True)
        self._reply.setMinimumHeight(64)
        self._reply.setStyleSheet(
            f"font-size: 27px; font-weight: 700; color: {INK}; background: transparent;")
        self._heard = QLabel("")
        self._heard.setAlignment(Qt.AlignCenter)
        self._heard.setStyleSheet(
            "font-size: 15px; color: #5A6F8A; background: transparent;")
        self._mic_bar = QProgressBar()
        self._mic_bar.setRange(0, 100)
        self._mic_bar.setTextVisible(False)
        self._mic_bar.setFixedSize(220, 6)
        self._mic_bar.setStyleSheet(
            "QProgressBar { background: rgba(36,59,83,0.10); border: none; border-radius: 3px; }"
            f"QProgressBar::chunk {{ background: {COLORS['teal']}; border-radius: 3px; }}")
        self._mic_bar.setVisible(False)
        sl.addWidget(self._reply)
        sl.addWidget(self._heard)
        sl.addWidget(self._mic_bar, alignment=Qt.AlignHCenter)
        root.addWidget(strip)

        # the AAC row
        self._row_frame = QFrame()
        self._row_frame.setFixedHeight(176)
        self._row_frame.setStyleSheet("background: #CFE0E8;")
        self._row = QHBoxLayout(self._row_frame)
        self._row.setContentsMargins(26, 14, 26, 18)
        self._row.setSpacing(16)
        root.addWidget(self._row_frame)

        self._comfort_card = self._build_comfort_card()
        self._comfort_card.hide()
        self._comfort_timer = QTimer(self)
        self._comfort_timer.setSingleShot(True)
        self._comfort_timer.timeout.connect(self._comfort_dismiss)

        self.show_home_row()

    def _connect(self):
        ia = self.interaction
        ia.navigate_requested.connect(self.navigate.emit)
        ia.said.connect(self._on_child_said)
        ia.followups_changed.connect(self._on_followups)
        ia.offer_changed.connect(self._on_offer)
        ia.parent_needed.connect(self._on_parent_needed)
        ia.quiet_changed.connect(self._on_quiet)
        ia.replied.connect(self._on_card_reply)
        if self.engine is None:
            return
        self.engine.state_changed.connect(self._on_state)
        self.engine.wanees_replied.connect(self._on_reply)
        self.engine.user_said.connect(self._on_user_said)
        self.engine.emotion_updated.connect(self._on_emotion)
        self.engine.partial_volume.connect(self._on_volume)
        self.engine.listening_error.connect(self._on_listen_error)

    def _start_engine(self):
        if self.engine is not None and not self.engine.is_started():
            self.engine.start()
        if self._child.get("communication_level") == "non_verbal":
            QTimer.singleShot(5500, self.start_scan_menu)

    # ── the card row ─────────────────────────────────────────────────
    def _set_row(self, cards):
        """Replace the row. `cards` = list of dicts {key, emoji, label, color}."""
        while self._row.count():
            item = self._row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._cards = []
        self._row.addStretch(1)
        for c in cards:
            btn = AACCardButton(c["key"], c["emoji"], c["label"], c["color"])
            btn.custom = c.get("custom")
            btn.chosen.connect(self._on_card)
            self._row.addWidget(btn, 4)
            self._cards.append(btn)
        self._row.addStretch(1)

    def card_keys(self):
        """Keys currently on the row (used by tests and the scan menu)."""
        return [b.key for b in self._cards]

    def _nav_card(self, key, emoji):
        return {"key": f"_{key}", "emoji": emoji, "label": self._tr(key), "color": "#8A9CB8"}

    def show_home_row(self):
        self._mode, self._category, self._page = "home", None, 0
        self._home_timer.stop()
        quiet = self.interaction._states.is_quiet()
        first = ({"key": "_ready", "emoji": "👋", "label": self._tr("ready"), "color": "#4CAF90"}
                 if quiet else store.card_dict("break", self._clang))
        cards = [first]
        for key, emoji, labels, color in vocab.CATEGORIES:
            cards.append({"key": f"_cat:{key}", "emoji": emoji,
                          "label": vocab.text(labels, self._clang), "color": color})
        cards.append({"key": "_talk", "emoji": "🎙", "label": self._tr("talk"),
                      "color": COLORS["teal_deep"]})
        self._set_row(cards)

    def show_category(self, category, page=0):
        self._mode, self._category = "category", category
        board = store.board(self.child_id, category, self._clang)
        # never more than six things on the row: back + 5 cards, or
        # back + 4 cards + "more" when the category needs a second page
        all_pages = store.pages(board, 5 if len(board) <= 5 else 4)
        self._page = max(0, min(page, len(all_pages) - 1))
        cards = [self._nav_card("back", "⬅️")] + list(all_pages[self._page])
        if self._page + 1 < len(all_pages):
            cards.append(self._nav_card("more", "➡️"))
        self._set_row(cards)
        self._home_timer.start(HOME_RETURN_MS)

    def _on_followups(self, cards):
        if cards:
            self._mode = "followups"
            self._set_row([self._nav_card("back", "⬅️")] + list(cards)[:3])
            self._home_timer.start(HOME_RETURN_MS)
        elif self._mode != "offer":
            self.show_home_row()

    def _on_offer(self, waiting):
        if waiting:
            self._mode = "offer"
            self._set_row([store.card_dict("yes", self._clang),
                           store.card_dict("no", self._clang)])
            self._home_timer.start(HOME_RETURN_MS)
        elif self._mode == "offer":
            self._mode = "home"

    def _on_card(self, key):
        try:
            from audio.audio_manager import get_audio
            get_audio().play_sfx("tap")
        except Exception:
            pass
        btn = next((b for b in self._cards if b.key == key), None)
        self._stop_scan()
        if key == "_back":
            self.interaction.interpreter.clear_offer()
            self.show_home_row()
        elif key == "_more":
            self.show_category(self._category, self._page + 1)
        elif key == "_ready":
            self.interaction.leave_quiet()
        elif key == "_talk":
            if self.engine is not None:
                self.engine.listen_now()
        elif key.startswith("_cat:"):
            self.show_category(key.split(":", 1)[1])
        else:
            self.interaction.select(key, btn.custom if btn is not None else None)

    # ── what the interaction layer reports ───────────────────────────
    def _on_child_said(self, text):
        if text:
            self._heard.setText(self._tr("you_said") + text)

    def _on_card_reply(self, text, expression):
        self._reply.setText(text)
        self._face.set_expression(expression)

    def _on_parent_needed(self, _message):
        self._banner.setText(self._tr("grownup"))
        self._banner.adjustSize()
        self._place_overlays()
        self._banner.show()
        self._banner.raise_()
        self._banner_timer.start(12000)

    def _on_quiet(self, quiet):
        if quiet:
            self._face.set_expression("calm")
        self.show_home_row()

    # ── engine → display ─────────────────────────────────────────────
    def _on_state(self, state):
        self._mic_bar.setVisible(state == "LISTENING")
        if state != "LISTENING":
            self._mic_bar.setValue(0)
        face = self._face
        if state == "LISTENING":
            face.set_speaking(False)
            face.set_expression("listening")
        elif state in ("THINKING", "HEARD"):
            face.set_speaking(False)
            face.set_expression("thinking")
        elif state in ("SPEAKING", "GREETING"):
            face.set_speaking(True)
        elif state == "COMFORT":
            face.set_speaking(False)
            face.set_expression("comfort")
        else:                                   # IDLE / PAUSED / ERROR / OPENING
            face.set_speaking(False)
            if face.expression() in ("listening", "thinking"):
                face.set_expression("calm")

    def _on_reply(self, resp):
        if not isinstance(resp, dict):
            return
        self._reply.setText(resp.get("reply", ""))
        self._face.set_expression(resp.get("face_expression", "calm"))

    def _on_user_said(self, text):
        if text:
            self._heard.setText(self._tr("you_said") + text)

    def _on_volume(self, level):
        self._mic_bar.setValue(int(max(0.0, min(1.0, level)) * 100))

    def _on_listen_error(self, msg):
        self._reply.setText(self._tr("mic_off" if msg == "microphone_off" else "no_mic"))
        self._face.set_expression("confused")

    def _on_emotion(self, emotion):
        """Camera observation — a hint, never a fact. Shown only if a parent
        enabled it, only when idle, and never as a mirrored negative face."""
        if not self._prefs.get("emotion_observation", False):
            return
        if not self._face.is_speaking() and self._face.expression() in ("calm", "neutral"):
            self._face.set_expression(emotion)

    def set_emotion(self, emotion):
        self._on_emotion(emotion)

    # ── camera presence + gestures ───────────────────────────────────
    def set_presence(self, present: bool):
        col = "#00D9A0" if present else "rgba(36,59,83,0.18)"
        self._presence.setStyleSheet(f"background: {col}; border-radius: 8px;")

    def on_gesture(self, gesture: str):
        if self._scan is not None and self._scan.is_active():
            self._scan.on_gesture(gesture)
            return
        if self._comfort_card.isVisible():
            if gesture == "nod":
                self._comfort_accept()
            elif gesture == "shake":
                self._comfort_dismiss()
        elif self._mode == "offer":
            self.interaction.select("yes" if gesture == "nod" else "no")

    # ── scan menu (non-verbal, hands-free: Wanees reads, the child nods) ─
    def start_scan_menu(self):
        if self._scan is None:
            try:
                from core.scan_mode import ScanController
                self._scan = ScanController(self.child_id, parent=self)
                self._scan.option_spoken.connect(self._on_scan_option)
                self._scan.finished.connect(self._on_scan_finished)
            except Exception:
                return
        if self._scan.is_active():
            return
        options = [(b.label_text(), b.key) for b in self._cards]
        if options:
            self._scan.start(options, on_select=self._on_card)

    def _on_scan_option(self, index, _label):
        for i, b in enumerate(self._cards):
            b.set_highlight(i == index)

    def _on_scan_finished(self, value):
        for b in self._cards:
            b.set_highlight(False)
        if value is not None and str(value).startswith("_cat:"):
            QTimer.singleShot(900, self.start_scan_menu)     # read the new row

    def _stop_scan(self):
        if self._scan is not None and self._scan.is_active():
            self._scan.stop()
            for b in self._cards:
                b.set_highlight(False)

    # ── comfort offer (camera noticed possible distress — never forced) ─
    def _build_comfort_card(self):
        card = QFrame(self)
        card.setObjectName("comfortCard")
        card.setFixedSize(560, 300)
        card.setStyleSheet(
            "QFrame#comfortCard { background: #FFFFFF; border: 4px solid #6B9FD4;"
            " border-radius: 30px; }")
        v = QVBoxLayout(card)
        v.setContentsMargins(30, 24, 30, 24)
        v.setSpacing(16)
        self._comfort_msg = QLabel(self._tr("comfort"))
        self._comfort_msg.setWordWrap(True)
        self._comfort_msg.setAlignment(Qt.AlignCenter)
        self._comfort_msg.setStyleSheet(
            f"font-size: 24px; font-weight: 700; color: {INK}; background: transparent; border: none;")
        v.addWidget(self._comfort_msg)
        row = QHBoxLayout()
        row.setSpacing(16)
        yes = AACCardButton("yes", "✅", vocab.text(vocab.CARDS["yes"].label, self._clang), "#4CAF90")
        no = AACCardButton("no", "❌", vocab.text(vocab.CARDS["no"].label, self._clang), "#D96B6B")
        yes.chosen.connect(lambda _k: self._comfort_accept())
        no.chosen.connect(lambda _k: self._comfort_dismiss())
        row.addWidget(yes)
        row.addWidget(no)
        v.addLayout(row)
        return card

    def show_comfort_offer(self, emotion="sad"):
        if self.interaction._states.is_quiet():
            return
        self._face.set_expression("comfort")
        self._place_overlays()
        self._comfort_card.show()
        self._comfort_card.raise_()
        self._comfort_timer.start(22000)

    def _comfort_accept(self):
        self._comfort_timer.stop()
        self._comfort_card.hide()
        self.navigate.emit("calm")

    def _comfort_dismiss(self):
        self._comfort_timer.stop()
        self._comfort_card.hide()
        self._face.set_expression("calm")

    # ── helpers ──────────────────────────────────────────────────────
    def _tr(self, key):
        entry = _T.get(key, {})
        return entry.get(self._clang, entry.get("en", key))

    def _place_overlays(self):
        fw = self._face.width()
        rtl = self._lang == "ar"
        self._parent_btn.move(8 if rtl else fw - 72, 8)
        self._presence.move(fw - 34 if rtl else 18, 22)
        self._banner.move(max(0, (fw - self._banner.width()) // 2), 24)
        cw, ch = self._comfort_card.width(), self._comfort_card.height()
        self._comfort_card.move(max(0, (self.width() - cw) // 2),
                                max(0, (self.height() - ch) // 2 - 40))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_overlays()

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._place_overlays)
