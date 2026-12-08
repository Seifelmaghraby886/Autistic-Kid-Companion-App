"""
Wanees — Games (integrated game manager + views).

One screen runs every game through the same four steps, so a child only has
to learn the routine once:

    1. choose a game         large picture cards, the current level as stars
    2. Wanees explains it    his face, one short spoken sentence, a picture
                             of what to do, a big Start card
    3. play                  one question at a time, 2-4 big choices, soft
                             sound + face feedback, no penalty for a miss
    4. finished              stars, praise, then: again / another game / home

The rules live in games/engine.py (unit-tested, no UI). This file only draws
them and routes sound, speech and the face through the robot's central
services. After a finished game the screen goes home by itself if nothing
is tapped, so the robot always ends up back on its face.
"""

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QPushButton, QSizePolicy, QStackedWidget,
                               QVBoxLayout, QWidget)

import database.db_manager as db
import games as game_store
from games.engine import GAMES, MemoryGame, QuizGame, tr
from ui.robot_face import RobotFace

from ui.kid_ui import Bubble, KidTile, Mascot, back_button, tile_palette
from ui.styles import COLORS

INK = COLORS["text"]
BG = COLORS["bg"]
AUTO_HOME_MS = 45000
# each game's picture from Wanees's own icon set
GAME_ICON = {"emotion_match": "smile", "color_sort": "palette", "routine_order": "daycheck",
             "memory": "cards", "shape_match": "shapes", "animals": "cat", "counting": "count",
             "opposite": "opposite"}

_T = {
    "title":    {"en": "Games", "ar": "الألعاب"},
    "pick":     {"en": "Which game do you want?", "ar": "عايز تلعب إيه؟"},
    "cheer":    {"en": "Pick a game, champ!", "ar": "اختار لعبة يا بطل!"},
    "home":     {"en": "Home", "ar": "البيت"},
    "back":     {"en": "Back", "ar": "رجوع"},
    "start":    {"en": "Start", "ar": "يلا نبدأ"},
    "again":    {"en": "Again", "ar": "تاني"},
    "other":    {"en": "Other game", "ar": "لعبة تانية"},
    "try":      {"en": "Try again", "ar": "جرّب تاني"},
    "right":    {"en": "Yes!", "ar": "صح!"},
    "done":     {"en": "You finished the game!", "ar": "خلصت اللعبة!"},
    "praise3":  {"en": "Amazing! You did it!", "ar": "هايل! إنت عملتها!"},
    "praise2":  {"en": "Well done! You finished!", "ar": "برافو! خلصت اللعبة!"},
    "praise1":  {"en": "You finished! Good trying!", "ar": "خلصت! شاطر إنك حاولت!"},
    "pairs":    {"en": "Find the pairs.", "ar": "دوّر على الكروت اللي زي بعض."},
}


def _t(key, lang):
    return tr(_T[key], lang)


def _card_css(color, font=22, radius=28, border=3):
    """A pastel picture-card button; a thicker border marks the right answer."""
    face, edge, pressed = tile_palette(color)
    ring = f"border: {border}px solid {edge};" if border > 3 else "border: none;"
    return f"""
        QPushButton {{
            background: {face}; color: {INK}; {ring}
            border-bottom: 7px solid {edge};
            border-radius: {radius}px; font-size: {font}px; font-weight: 800; padding: 8px;
        }}
        QPushButton:pressed {{ background: {pressed}; border-bottom: 2px solid {edge}; }}
        QPushButton:disabled {{ background: #F1ECE3; color: #B5B0A6; border-bottom-color: #E2DACC; }}
    """


def _big_button(text, color, min_h=110, font=22):
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setFocusPolicy(Qt.NoFocus)
    b.setMinimumHeight(min_h)
    b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    b.setStyleSheet(_card_css(color, font))
    return b


class _Dots(QLabel):
    """Round progress: ● ● ○ ○  — clear, quiet, no numbers to read."""

    def set_progress(self, done, total):
        self.setText("  ".join("●" if i < done else "○" for i in range(total)))
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("font-size: 24px; color: #2E9FD6; background: transparent;")


# ══════════════════════════════════════════════════════════════════════
#  Play views
# ══════════════════════════════════════════════════════════════════════
class QuizView(QWidget):
    """Draws any QuizGame."""

    finished = Signal()
    feedback = Signal(bool)            # True correct / False try again
    speak = Signal(str, str)           # text, face expression

    def __init__(self, game: QuizGame, lang, animation_level="normal", parent=None):
        super().__init__(parent)
        self.game = game
        self._lang = lang
        self._buttons = []
        self._locked = False
        v = QVBoxLayout(self)
        v.setContentsMargins(40, 10, 40, 104)
        v.setSpacing(12)

        self._dots = _Dots()
        v.addWidget(self._dots)

        self._target_stack = QStackedWidget()
        self._target_stack.setMinimumHeight(190)
        self._emoji = QLabel()
        self._emoji.setAlignment(Qt.AlignCenter)
        self._emoji.setWordWrap(True)
        self._emoji.setStyleSheet("font-size: 84px; background: transparent;")
        self._face = RobotFace(animation_level=animation_level)
        self._swatch = QLabel()
        self._swatch.setAlignment(Qt.AlignCenter)
        for w in (self._emoji, self._face, self._swatch):
            self._target_stack.addWidget(w)
        v.addWidget(self._target_stack, 3)

        self._word = QLabel("")
        self._word.setAlignment(Qt.AlignCenter)
        self._word.setStyleSheet(f"font-size: 26px; font-weight: 800; color: {INK}; background: transparent;")
        v.addWidget(self._word)
        self._question = QLabel("")
        self._question.setAlignment(Qt.AlignCenter)
        self._question.setStyleSheet(f"font-size: 28px; font-weight: 700; color: {INK}; background: transparent;")
        v.addWidget(self._question)

        self._row = QHBoxLayout()
        self._row.setSpacing(18)
        v.addLayout(self._row, 2)

        self._fb = QLabel("")
        self._fb.setAlignment(Qt.AlignCenter)
        self._fb.setMinimumHeight(40)
        self._fb.setStyleSheet(f"font-size: 24px; font-weight: 800; color: {INK}; background: transparent;")
        v.addWidget(self._fb)

    def begin(self):
        self._next()

    def _next(self):
        rnd = self.game.next_round()
        if rnd is None:
            self.finished.emit()
            return
        self._locked = False
        self._dots.set_progress(self.game.round_no - 1, self.game.total)
        self._fb.setText("")
        self._question.setText(rnd.question)
        self._word.setText(rnd.target_text)
        if rnd.target_face:
            self._face.set_expression(rnd.target_face)
            self._target_stack.setCurrentWidget(self._face)
        elif rnd.target_color:
            self._swatch.setText("●")
            self._swatch.setStyleSheet(
                f"font-size: 150px; color: {rnd.target_color}; background: transparent;")
            self._target_stack.setCurrentWidget(self._swatch)
        else:
            size = 84 if len(rnd.target_emoji) <= 4 else 60 if len(rnd.target_emoji) <= 6 else 46
            self._emoji.setStyleSheet(f"font-size: {size}px; background: transparent;")
            self._emoji.setText(rnd.target_emoji)
            self._target_stack.setCurrentWidget(self._emoji)

        while self._row.count():
            item = self._row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._buttons = []
        for c in rnd.choices:
            text = f"{c.emoji}\n{c.label}" if c.emoji else c.label
            b = _big_button(text, c.color, min_h=130, font=32 if c.emoji else 46)
            b.clicked.connect(lambda _=False, cid=c.id, btn=b: self._tap(cid, btn))
            self._row.addWidget(b)
            self._buttons.append(b)

        # say the question once per game; a per-round sound (animal) every time
        line = " ".join(x for x in ((rnd.question if self.game.round_no == 1 else ""), rnd.speak) if x)
        if line:
            self.speak.emit(line, "calm")

    def _tap(self, choice_id, button):
        if self._locked:
            return
        result = self.game.answer(choice_id)
        if result is None:
            return
        self.feedback.emit(bool(result))
        if result:
            self._locked = True
            for b in self._buttons:
                b.setEnabled(b is button)
            button.setStyleSheet(_card_css("#4CAF90", 26, border=7))
            self._fb.setText("✅  " + _t("right", self._lang))
            self._dots.set_progress(self.game.round_no, self.game.total)
            QTimer.singleShot(1300, self, self._next)   # dies with the view
        else:
            button.setEnabled(False)               # put the miss aside, calmly
            self._fb.setText("💙  " + _t("try", self._lang))


class MemoryView(QWidget):
    finished = Signal()
    feedback = Signal(bool)
    speak = Signal(str, str)

    def __init__(self, game: MemoryGame, lang, parent=None):
        super().__init__(parent)
        self.game = game
        self._lang = lang
        v = QVBoxLayout(self)
        v.setContentsMargins(60, 10, 60, 104)
        v.setSpacing(14)
        self._dots = _Dots()
        v.addWidget(self._dots)
        q = QLabel(_t("pairs", lang))
        q.setAlignment(Qt.AlignCenter)
        q.setStyleSheet(f"font-size: 26px; font-weight: 700; color: {INK}; background: transparent;")
        v.addWidget(q)
        grid = QGridLayout()
        grid.setSpacing(14)
        cols = 3 if game.pairs == 3 else 4
        self._buttons = []
        for i in range(len(game.cards)):
            b = _big_button("❔", "#D8A0E8", min_h=110, font=44)
            b.clicked.connect(lambda _=False, idx=i: self._tap(idx))
            grid.addWidget(b, i // cols, i % cols)
            self._buttons.append(b)
        v.addLayout(grid, 1)
        self._dots.set_progress(0, game.total)

    def begin(self):
        self.speak.emit(_t("pairs", self._lang), "calm")

    def _tap(self, idx):
        result = self.game.flip(idx)
        if result == "ignored":
            return
        self._buttons[idx].setText(self.game.cards[idx])
        if result == "match":
            self.feedback.emit(True)
            for i, b in enumerate(self._buttons):
                if self.game.matched[i]:
                    b.setStyleSheet(_card_css("#4CAF90", 44, border=6))
            self._dots.set_progress(self.game.score, self.game.total)
            if self.game.finished:
                QTimer.singleShot(1100, self, self.finished.emit)
        elif result == "miss":
            shown = list(self.game.face_up)
            QTimer.singleShot(1200, self, lambda: self._hide(shown))

    def _hide(self, indices):
        for i in indices:
            self._buttons[i].setText("❔")
        self.game.hide_miss()


# ══════════════════════════════════════════════════════════════════════
#  Game manager screen
# ══════════════════════════════════════════════════════════════════════
class GamesScreen(QWidget):
    go_back = Signal()

    def __init__(self, child_id, parent=None):
        super().__init__(parent)
        self._child_id = child_id
        self._child = db.get_child(child_id) or {}
        self._lang = self._child.get("language", "en")
        self._glang = self._lang if self._lang in ("en", "ar") else "en"
        self._prefs = db.get_robot_prefs(child_id)
        self._speaker = None
        self._game_cls = None
        self._game = None
        self._view = None
        self.setStyleSheet(f"background: {BG};")
        if self._lang == "ar":
            self.setLayoutDirection(Qt.RightToLeft)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        bar = QHBoxLayout()
        bar.setContentsMargins(32, 22, 32, 10)
        self._back = back_button("", self._lang == "ar")
        self._back.setMinimumWidth(150)
        self._back.setFocusPolicy(Qt.NoFocus)
        self._back.clicked.connect(self._on_back)
        self._title = QLabel("")
        self._title.setStyleSheet(f"font-size: 50px; font-weight: 800; color: {INK}; background: transparent;")
        self._cheer = QWidget()
        cheer = QHBoxLayout(self._cheer)
        cheer.setContentsMargins(0, 0, 0, 0)
        cheer.setSpacing(12)
        cheer.addWidget(Bubble(_t("cheer", self._glang), size=28), 0, Qt.AlignVCenter)
        cheer.addWidget(Mascot("laugh", 104), 0, Qt.AlignVCenter)
        bar.addWidget(self._back)
        bar.addSpacing(20)
        bar.addWidget(self._title)
        bar.addStretch()
        bar.addWidget(self._cheer)
        root.addLayout(bar)

        self._stack = QStackedWidget()
        root.addWidget(self._stack, 1)
        self._lobby = self._build_lobby()
        self._intro = self._build_intro()
        self._play = QWidget()
        self._play_lay = QVBoxLayout(self._play)
        self._play_lay.setContentsMargins(0, 0, 0, 0)
        self._done = self._build_done()
        for w in (self._lobby, self._intro, self._play, self._done):
            self._stack.addWidget(w)
        self._stack.currentChanged.connect(
            lambda i: self._cheer.setVisible(self._stack.widget(i) is self._lobby))

        self._auto_home = QTimer(self)
        self._auto_home.setSingleShot(True)
        self._auto_home.timeout.connect(self.go_back.emit)
        self._show_lobby(announce=False)
        QTimer.singleShot(700, self, lambda: self._say(_t("pick", self._glang), "happy"))

    # ── services ─────────────────────────────────────────────────────
    def set_speaker(self, fn):
        """fn(text, expression) — the main window routes speech through the
        conversation engine so the microphone never hears Wanees himself."""
        self._speaker = fn

    def _say(self, text, expression="calm"):
        if not text or not self.isVisible():
            return
        try:
            if self._speaker is not None:
                self._speaker(text, expression)
            else:
                from speech.tts_engine import speak, mood_for
                speak(text, self._child_id, mood=mood_for(expression))
        except Exception:
            pass

    @staticmethod
    def _sfx(name):
        try:
            from audio.audio_manager import get_audio
            get_audio().play_sfx(name)
        except Exception:
            pass

    # ── lobby ────────────────────────────────────────────────────────
    def _build_lobby(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(40, 10, 40, 104)
        v.addSpacing(10)       # the cheer bubble in the header asks "pick a game"
        grid = QGridLayout()
        grid.setSpacing(18)
        self._lobby_buttons = {}
        for i, g in enumerate(GAMES):
            b = KidTile(g.key, GAME_ICON.get(g.key, g.emoji), tr(g.title, self._glang), g.color,
                        subtitle="☆☆☆")
            b.setMinimumHeight(190)
            b._sub.setStyleSheet("font-size: 24px; color: #E0A11B; background: transparent; border: none;")
            b.clicked.connect(lambda _=False, cls=g: self._show_intro(cls))
            grid.addWidget(b, i // 4, i % 4)
            self._lobby_buttons[g.key] = (b, g)
        v.addLayout(grid, 1)
        return w

    def _refresh_lobby(self):
        for key, (b, g) in self._lobby_buttons.items():
            level = game_store.get_level(self._child_id, key)
            b._sub.setText(f"{'★' * level}{'☆' * (3 - level)}")

    def _show_lobby(self, announce=True):
        self._auto_home.stop()
        self._clear_play()
        self._refresh_lobby()
        self._title.setText(_t("title", self._glang))
        self._back.setText(_t("home", self._glang))
        self._stack.setCurrentWidget(self._lobby)
        if announce:
            self._say(_t("pick", self._glang), "happy")

    # ── intro: Wanees explains the game ──────────────────────────────
    def _build_intro(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(60, 6, 60, 104)
        v.setSpacing(14)
        self._intro_face = RobotFace(animation_level=self._prefs.get("animation_level", "normal"))
        self._intro_face.setMinimumHeight(200)
        v.addWidget(self._intro_face, 3)
        self._intro_demo = QLabel("")
        self._intro_demo.setAlignment(Qt.AlignCenter)
        self._intro_demo.setStyleSheet("font-size: 54px; background: transparent;")
        v.addWidget(self._intro_demo)
        self._intro_how = QLabel("")
        self._intro_how.setAlignment(Qt.AlignCenter)
        self._intro_how.setWordWrap(True)
        self._intro_how.setStyleSheet(f"font-size: 28px; font-weight: 700; color: {INK}; background: transparent;")
        v.addWidget(self._intro_how)
        self._start_btn = _big_button("", "#4CAF90", min_h=110, font=30)
        self._start_btn.setMaximumWidth(520)
        self._start_btn.clicked.connect(self._start_game)
        v.addWidget(self._start_btn, 0, Qt.AlignHCenter)
        return w

    def _show_intro(self, game_cls):
        self._sfx("tap")
        self._auto_home.stop()
        self._game_cls = game_cls
        how = tr(game_cls.how, self._glang)
        self._title.setText(f"{game_cls.emoji}  {tr(game_cls.title, self._glang)}")
        self._back.setText(_t("back", self._glang))
        self._intro_how.setText(how)
        # a picture of what to do: look at the thing, then tap a choice
        self._intro_demo.setText(f"{game_cls.emoji}   ➜   👆")
        self._start_btn.setText("▶  " + _t("start", self._glang))
        self._intro_face.set_expression("happy")
        self._stack.setCurrentWidget(self._intro)
        self._say(how, "happy")

    # ── play ─────────────────────────────────────────────────────────
    def _clear_play(self):
        if self._view is not None:
            self._play_lay.removeWidget(self._view)
            self._view.setParent(None)
            self._view.deleteLater()
            self._view = None

    def _start_game(self):
        if self._game_cls is None:
            return
        self._clear_play()
        self._sfx("start")
        level = game_store.get_level(self._child_id, self._game_cls.key)
        self._game = self._game_cls(level=level, lang=self._glang)
        if isinstance(self._game, MemoryGame):
            self._view = MemoryView(self._game, self._glang)
        else:
            self._view = QuizView(self._game, self._glang,
                                  self._prefs.get("animation_level", "normal"))
        self._view.finished.connect(self._on_finished)
        self._view.feedback.connect(lambda ok: self._sfx("correct" if ok else "try_again"))
        self._view.speak.connect(self._say)
        self._play_lay.addWidget(self._view)
        self._stack.setCurrentWidget(self._play)
        QTimer.singleShot(500, self._view, self._view.begin)

    # ── finished ─────────────────────────────────────────────────────
    def _build_done(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(60, 6, 60, 104)
        v.setSpacing(12)
        self._done_face = RobotFace(animation_level=self._prefs.get("animation_level", "normal"))
        self._done_face.setMinimumHeight(190)
        v.addWidget(self._done_face, 3)
        self._done_stars = QLabel("")
        self._done_stars.setAlignment(Qt.AlignCenter)
        self._done_stars.setStyleSheet("font-size: 64px; color: #F0B040; background: transparent;")
        v.addWidget(self._done_stars)
        self._done_text = QLabel("")
        self._done_text.setAlignment(Qt.AlignCenter)
        self._done_text.setStyleSheet(f"font-size: 30px; font-weight: 800; color: {INK}; background: transparent;")
        v.addWidget(self._done_text)
        row = QHBoxLayout()
        row.setSpacing(18)
        again = _big_button("🔁\n" + _t("again", self._glang), "#4CAF90", 120)
        again.clicked.connect(self._start_game)
        other = _big_button("🎮\n" + _t("other", self._glang), "#6B9FD4", 120)
        other.clicked.connect(lambda: self._show_lobby())
        home = _big_button("🏠\n" + _t("home", self._glang), "#38B8B0", 120)
        home.clicked.connect(self.go_back.emit)
        for b in (again, other, home):
            row.addWidget(b)
        v.addLayout(row)
        return w

    def _on_finished(self):
        game = self._game
        stars = game.stars()
        game_store.record_result(self._child_id, game.key, game.level, game.score, game.total)
        try:
            from core.child_context import get_context
            get_context().record_activity(f"game:{game.key}", "won", award=stars,
                                          reason=f"{game.key} {game.score}/{game.total}")
        except Exception:
            pass
        praise = _t(f"praise{stars}", self._glang)
        self._done_stars.setText("★" * stars + "☆" * (3 - stars))
        self._done_text.setText(_t("done", self._glang))
        self._done_face.set_expression("excited" if stars == 3 else "happy")
        self._back.setText(_t("home", self._glang))
        self._stack.setCurrentWidget(self._done)
        self._sfx("complete")
        QTimer.singleShot(900, self, lambda: self._say(praise, "excited" if stars == 3 else "happy"))
        self._auto_home.start(AUTO_HOME_MS)       # the robot ends up on its face

    # ── navigation ───────────────────────────────────────────────────
    def _on_back(self):
        current = self._stack.currentWidget()
        if current in (self._lobby, self._done):
            self.go_back.emit()
        else:
            self._show_lobby(announce=False)

    def current_stage(self) -> str:
        return {self._lobby: "lobby", self._intro: "intro",
                self._play: "play", self._done: "done"}[self._stack.currentWidget()]
