"""
Wanees — quick AAC overlay.

On the home screen the child's cards are the whole bottom row. Inside every
other activity (a game, the calm zone, a story …) this small overlay keeps
the cards that must never be out of reach one tap away:

    ✋ I need a break    🛑 Stop    🆘 Help me    🏠 Home

It sits in the same corner on every screen (predictable), stays collapsed as
one button until tapped, and closes itself again after a choice.
"""

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from aac import vocabulary as vocab

_HOME = {"en": "Home", "ar": "البيت"}
_CARD_KEYS = ("break", "stop", "help_me")


class QuickAAC(QWidget):
    card_chosen = Signal(str)        # "break" | "stop" | "help_me" | "home"

    def __init__(self, parent):
        super().__init__(parent)
        self._lang = "en"
        self._open = False
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._lay = QHBoxLayout(self)
        self._lay.setContentsMargins(10, 10, 10, 10)
        self._lay.setSpacing(10)

        self._toggle = self._make_button("✋", "", "#D96B6B", 76)
        self._toggle.clicked.connect(self.toggle)
        self._lay.addWidget(self._toggle)

        self._buttons = []
        for key in _CARD_KEYS:
            card = vocab.CARDS[key]
            b = self._make_button(card.emoji, "", card.color, 150)
            b.clicked.connect(lambda _=False, k=key: self._choose(k))
            b.setProperty("card", key)
            self._lay.addWidget(b)
            self._buttons.append(b)
        home = self._make_button("🏠", "", "#38B8B0", 150)
        home.clicked.connect(lambda: self._choose("home"))
        home.setProperty("card", "home")
        self._lay.addWidget(home)
        self._buttons.append(home)

        self._auto_close = QTimer(self)
        self._auto_close.setSingleShot(True)
        self._auto_close.timeout.connect(self.collapse)
        self.set_language("en")
        self.collapse()

    def _make_button(self, emoji, text, color, width):
        b = QPushButton(f"{emoji}  {text}".strip())
        b.setCursor(Qt.PointingHandCursor)
        b.setFocusPolicy(Qt.NoFocus)
        b.setFixedHeight(76)
        b.setMinimumWidth(width)
        b.setStyleSheet(f"""
            QPushButton {{
                background: #FFFFFF; color: #243B53; border: 3px solid {color};
                border-radius: 22px; font-size: 20px; font-weight: 700; padding: 0 14px;
            }}
            QPushButton:pressed {{ background: #E6F3F5; }}
        """)
        return b

    def set_language(self, lang):
        self._lang = lang if lang in ("en", "ar") else "en"
        self.setLayoutDirection(Qt.RightToLeft if lang == "ar" else Qt.LeftToRight)
        for b in self._buttons:
            key = b.property("card")
            if key == "home":
                b.setText("🏠  " + _HOME[self._lang])
            else:
                card = vocab.CARDS[key]
                b.setText(f"{card.emoji}  {vocab.text(card.label, self._lang)}")
        self.reposition()

    # ── open / close ─────────────────────────────────────────────────
    def toggle(self):
        self.expand() if not self._open else self.collapse()

    def expand(self):
        self._open = True
        for b in self._buttons:
            b.show()
        self.setStyleSheet("QuickAAC { background: rgba(207,224,232,0.96); border-radius: 30px; }")
        self._auto_close.start(12000)
        self.reposition()
        self.raise_()

    def collapse(self):
        self._open = False
        self._auto_close.stop()
        for b in self._buttons:
            b.hide()
        self.setStyleSheet("QuickAAC { background: transparent; }")
        self.reposition()

    def is_open(self) -> bool:
        return self._open

    def _choose(self, key):
        self.collapse()
        self.card_chosen.emit(key)

    def reposition(self):
        """Bottom corner of the window — the same place on every screen."""
        self.adjustSize()
        parent = self.parentWidget()
        if parent is None:
            return
        x = 14 if self._lang != "ar" else parent.width() - self.width() - 14
        self.move(max(0, x), max(0, parent.height() - self.height() - 14))
