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
from PySide6.QtGui import QFont, QColor, QPainter, QPen
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QProgressBar,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

import database.db_manager as db
from aac import store
from aac import vocabulary as vocab
from ui.robot_face import RobotFace
from ui.styles import COLORS
from ui.kid_ui import Bubble, KidTile, StarCounter

INK = COLORS["text"]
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
    "mic_off":  {"en": "The microphone is off. Use the cards. "
                       "(Grown-ups: turn it on in Robot Settings.)",
                 "ar": "الميكروفون مقفول. استخدم الكروت. "
                       "(للكبار: شغّلوه من إعدادات الروبوت)"},
    "no_mic":   {"en": "I can't hear the microphone. Use the cards.",
                 "ar": "مش سامع الميكروفون. استخدم الكروت."},
    "hold":     {"en": "Grown-ups: press and hold", "ar": "للكبار: دوس وخليك دايس"},
    "comfort":  {"en": "I am here with you.\nWould you like a calm moment?",
                 "ar": "أنا معاك.\nتحب ناخد لحظة هدوء؟"},
}


class AACCardButton(KidTile):
    """One large picture card: the picture in a white circle above a short word."""

    def __init__(self, key, emoji, label, color, parent=None):
        super().__init__(key, emoji, label, color, strong=True, parent=parent)
        self.custom = None
        self.setMaximumWidth(260)


SHELF_H = 250
# the design's colour for each home card
HOME_COLORS = {"feelings": "sun", "needs": "mint", "play": "lilac", "help": "sand"}
STRIP_H = 190          # room for a 3-line speech bubble + the 'you said' line


class WaveShelf(QFrame):
    """Cream shelf with a wavy, outlined top edge (the face shows above the wave)."""

    def paintEvent(self, _e):
        from PySide6.QtGui import QPainterPath
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        path = QPainterPath()
        top = 26.0
        path.moveTo(0, top)
        step = w / 8.0
        for i in range(8):
            x0 = i * step
            path.quadTo(x0 + step / 2, top + (-22 if i % 2 == 0 else 22), x0 + step, top)
        path.lineTo(w, h + 4)
        path.lineTo(0, h + 4)
        path.closeSubpath()
        p.setPen(QPen(QColor(INK), 4))
        p.setBrush(QColor(COLORS["bg"]))
        p.drawPath(path)
        p.end()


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
        p.setPen(QPen(QColor(INK), 3))
        p.setBrush(QColor(255, 255, 255, 190))
        p.drawEllipse(10, 10, 44, 44)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(INK))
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

        self.setStyleSheet("background: #FBF2E6;")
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
        self._presence.setStyleSheet("background: rgba(255,255,255,0.55); border-radius: 8px;")
        self._stars = StarCounter(self.child_id, self._clang, self._face)

        self._banner = QLabel("", self._face)
        self._banner.setAlignment(Qt.AlignCenter)
        self._banner.setStyleSheet(
            f"background: {COLORS['sun']}; color: {INK}; border: 4px solid {INK};"
            f" border-bottom: 10px solid {INK}; border-radius: 28px; font-size: 28px;"
            " font-weight: 800; padding: 12px 32px;")
        self._banner.hide()
        self._banner_timer = QTimer(self)
        self._banner_timer.setSingleShot(True)
        self._banner_timer.timeout.connect(self._banner.hide)

        # caption: Wanees's words in a speech bubble, and what he heard
        strip = QFrame(self._face)              # floats on the face plate
        strip.setStyleSheet("background: transparent;")
        self._strip = strip
        sl = QVBoxLayout(strip)
        sl.setContentsMargins(60, 0, 60, 4)
        sl.addStretch(1)
        sl.setSpacing(6)
        self._bubble = Bubble(self._tr("hello"), size=38)
        self._bubble.setMaximumWidth(980)
        self._reply = self._bubble.label
        self._heard = QLabel("")
        self._heard.setAlignment(Qt.AlignCenter)
        self._heard.setStyleSheet(
            f"font-size: 18px; font-weight: 700; color: {INK}; background: transparent;")
        self._mic_bar = QProgressBar()
        self._mic_bar.setRange(0, 100)
        self._mic_bar.setTextVisible(False)
        self._mic_bar.setFixedSize(240, 10)
        self._mic_bar.setStyleSheet(
            f"QProgressBar {{ background: white; border: 2px solid {INK}; border-radius: 5px; }}"
            f"QProgressBar::chunk {{ background: {COLORS['sun']}; border-radius: 3px; }}")
        self._mic_bar.setVisible(False)
        sl.addWidget(self._bubble, alignment=Qt.AlignHCenter)
        sl.addWidget(self._heard)
        sl.addWidget(self._mic_bar, alignment=Qt.AlignHCenter)
        # the card shelf: a cream shelf with a wavy top, floating on the face
        self._row_frame = WaveShelf(self._face)
        self._row_frame.setFixedHeight(SHELF_H)
        self._row = QHBoxLayout(self._row_frame)
        self._row.setContentsMargins(30, 44, 30, 26)
        self._row.setSpacing(18)
        self._face.bottom_reserve = SHELF_H + STRIP_H - 60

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
        return {"key": f"_{key}", "emoji": emoji, "label": self._tr(key), "color": "#8C8FA6"}

    def show_home_row(self):
        self._mode, self._category, self._page = "home", None, 0
        self._home_timer.stop()
        quiet = self.interaction._states.is_quiet()
        first = ({"key": "_ready", "emoji": "👋", "label": self._tr("ready"), "color": "#4CAF90"}
                 if quiet else store.card_dict("break", self._clang))
        first = dict(first, color="mint" if quiet else "coral")
        cards = [first]
        for key, emoji, labels, color in vocab.CATEGORIES:
            cards.append({"key": f"_cat:{key}", "emoji": emoji,
                          "label": vocab.text(labels, self._clang),
                          "color": HOME_COLORS.get(key, color)})
        cards.append({"key": "_talk", "emoji": "🎙", "label": self._tr("talk"), "color": "sky"})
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
            self._show_heard(text)

    def _on_card_reply(self, text, expression):
        self._say_words(text)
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
        self._say_words(resp.get("reply", ""))
        self._face.set_expression(resp.get("face_expression", "calm"))

    def _on_user_said(self, text):
        if text:
            self._show_heard(text)

    def _on_volume(self, level):
        self._mic_bar.setValue(int(max(0.0, min(1.0, level)) * 100))

    def _on_listen_error(self, msg):
        self._say_words(self._tr("mic_off" if msg == "microphone_off" else "no_mic"))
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
        col = "#4CC47A" if present else "rgba(36,59,83,0.18)"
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
        card.setFixedSize(600, 360)
        card.setStyleSheet(
            f"QFrame#comfortCard {{ background: #FFFFFF; border: 4px solid {INK};"
            f" border-bottom: 12px solid {INK}; border-radius: 34px; }}")
        v = QVBoxLayout(card)
        v.setContentsMargins(30, 24, 30, 24)
        v.setSpacing(16)
        self._comfort_msg = QLabel(self._tr("comfort"))
        self._comfort_msg.setWordWrap(True)
        self._comfort_msg.setAlignment(Qt.AlignCenter)
        self._comfort_msg.setStyleSheet(
            f"font-size: 27px; font-weight: 800; color: {INK}; background: transparent; border: none;")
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

    # ── the speech bubble ────────────────────────────────────────────
    def _say_words(self, text):
        """Show Wanees's words. Every word must be visible: the bubble wraps
        onto up to 3 lines, and the text gets smaller only when it has to."""
        from PySide6.QtCore import QRect
        from PySide6.QtGui import QFontMetrics
        text = (text or "").strip()
        self._words = text
        width = max(300, min(self._face.width() - 120, 1100)) - 80
        try:
            from ui import theme
            scale = theme.current()[1] if theme._state["installed"] else 1.0
        except Exception:
            scale = 1.0
        size = 22
        for size in (38, 34, 31, 28, 25, 22):
            f = QFont(self._reply.font())
            f.setPixelSize(round(size * scale))
            f.setBold(True)
            r = QFontMetrics(f).boundingRect(QRect(0, 0, width, 2000), Qt.TextWordWrap, text)
            if r.height() <= QFontMetrics(f).lineSpacing() * 3 + 2 and r.height() <= 128:
                break
        self._reply.setStyleSheet(f"font-size: {size}px; font-weight: 800; color: {INK};"
                                  " background: transparent; border: none;")
        self._reply.setText(text)
        self._reply.ensurePolished()
        # size the bubble to its text: as wide as needed (up to `width`),
        # and exactly as tall as the wrapped lines
        fm = QFontMetrics(self._reply.font())
        natural = fm.horizontalAdvance(text) + 12
        inner = max(160, min(width, natural))
        self._reply.setFixedWidth(inner)
        self._reply.setFixedHeight(max(46, self._reply.heightForWidth(inner) + 6))
        self._bubble.setMaximumWidth(inner + 80)
        self._place_overlays()

    def _show_heard(self, text):
        """What Wanees heard, on one line (shortened with … when long)."""
        from PySide6.QtGui import QFontMetrics
        full = self._tr("you_said") + (text or "")
        fm = QFontMetrics(self._heard.font())
        self._heard.setToolTip(full)
        self._heard.setText(fm.elidedText(full, Qt.ElideLeft if self._lang == "ar" else Qt.ElideRight,
                                          max(200, self._face.width() - 160)))

    # ── helpers ──────────────────────────────────────────────────────
    def _tr(self, key):
        entry = _T.get(key, {})
        return entry.get(self._clang, entry.get("en", key))

    def _place_overlays(self):
        rtl = self._lang == "ar"
        fw = self._face.width()
        fh = self._face.height()
        self._row_frame.setGeometry(0, fh - SHELF_H, fw, SHELF_H)
        # the caption grows upward with the text, so no word is ever cut off
        text_h = self._reply.height() if self._reply.text() else 40
        strip_h = max(STRIP_H, text_h + 30 + 34 + 30)
        self._strip.setGeometry(0, fh - SHELF_H + 6 - strip_h, fw, strip_h)
        self._stars.adjustSize()
        self._stars.move(24 if not rtl else fw - self._stars.width() - 24, 22)
        self._strip.raise_()
        rtl = self._lang == "ar"
        self._parent_btn.move(14 if rtl else fw - 78, 14)
        self._presence.move(fw // 2 - 8, 14)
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
