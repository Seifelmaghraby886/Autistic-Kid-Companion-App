"""
Wanees — full picture board ("Picture Talk").

The home screen shows the cards one small row at a time. This screen is the
same per-child board laid out in full for a child (or a therapist working
with one) who wants to see a whole category at once: category tabs across
the top, the category's cards as a large grid below, Wanees's face and reply
at the side.

It uses exactly the same vocabulary, parent customisation and interaction
controller as the home row — a card means the same thing everywhere.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout, QWidget)

import database.db_manager as db
from aac import store
from aac import vocabulary as vocab
from ui.robot_face import RobotFace
from ui.shell import AACCardButton

INK = "#23263A"
_BACK = {"en": "Home", "ar": "البيت"}
_HINT = {"en": "Tap a picture to tell me.", "ar": "دوس على صورة عشان تقولّي."}


class CommunicationBoardScreen(QWidget):
    go_back = Signal()
    navigate = Signal(str)

    def __init__(self, child_id, interaction=None, parent=None):
        super().__init__(parent)
        self._child_id = child_id
        self._child = db.get_child(child_id) or {}
        self._lang = self._child.get("language", "en")
        self._clang = self._lang if self._lang in ("en", "ar") else "en"
        if interaction is None:
            from core.interaction import InteractionController
            interaction = InteractionController(child_id, None, parent=self)
        self.interaction = interaction
        self.interaction.replied.connect(self._on_reply)
        self.interaction.navigate_requested.connect(self.navigate.emit)

        self.setStyleSheet("background: #FFF4DE;")
        if self._lang == "ar":
            self.setLayoutDirection(Qt.RightToLeft)
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 18, 28, 22)
        root.setSpacing(14)

        top = QHBoxLayout()
        top.setSpacing(12)
        back = QPushButton(_BACK[self._clang])
        back.setFixedHeight(64)
        back.setMinimumWidth(160)
        back.setFocusPolicy(Qt.NoFocus)
        back.setStyleSheet(self._tab_css("#38B8B0", False))
        back.clicked.connect(self.go_back.emit)
        top.addWidget(back)
        self._tabs = {}
        for key, emoji, labels, color in [("core", "✋", {"en": "Now", "ar": "دلوقتي"}, "#D96B6B")] \
                + list(vocab.CATEGORIES):
            b = QPushButton(vocab.text(labels, self._clang))
            from PySide6.QtGui import QIcon
            from PySide6.QtCore import QSize
            from ui.kid_art import icon_for, icon_pixmap
            if icon_for(emoji):
                b.setIcon(QIcon(icon_pixmap(icon_for(emoji), 30)))
                b.setIconSize(QSize(30, 30))
            b.setFixedHeight(64)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _=False, k=key: self.show_category(k))
            top.addWidget(b, 1)
            self._tabs[key] = (b, color)
        root.addLayout(top)

        body = QHBoxLayout()
        body.setSpacing(20)
        grid_host = QWidget()
        self._grid = QGridLayout(grid_host)
        self._grid.setSpacing(16)
        self._grid.setContentsMargins(0, 0, 0, 0)
        body.addWidget(grid_host, 3)

        side = QVBoxLayout()
        self._face = RobotFace(animation_level=db.get_robot_prefs(child_id).get(
            "animation_level", "normal"))
        self._face.setMinimumSize(300, 220)
        side.addWidget(self._face, 2)
        self._reply = QLabel(_HINT[self._clang])
        self._reply.setWordWrap(True)
        self._reply.setAlignment(Qt.AlignCenter)
        self._reply.setStyleSheet(f"font-size: 24px; font-weight: 700; color: {INK}; background: transparent;")
        side.addWidget(self._reply, 1)
        body.addLayout(side, 2)
        root.addLayout(body, 1)

        self._cards = []
        self.show_category("core")

    @staticmethod
    def _tab_css(color, active):
        """Sticker tabs: the chosen one is filled with its colour and pressed in."""
        from ui.kid_ui import tile_palette
        light, _accent, _p = tile_palette(color)
        strong, _a, _pp = tile_palette(color, strong=True)
        bottom = 4 if active else 8
        return (f"QPushButton {{ background: {strong if active else 'white'}; color: {INK};"
                f" border: 4px solid {INK}; border-bottom: {bottom}px solid {INK};"
                f" border-radius: 22px; font-size: 21px; font-weight: 800; padding: 0 12px; }}"
                f" QPushButton:pressed {{ background: {light}; }}")

    def show_category(self, category):
        for key, (btn, color) in self._tabs.items():
            btn.setStyleSheet(self._tab_css(color, key == category))
        while self._grid.count():
            item = self._grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        cards = (store.core_cards(self._clang) if category == "core"
                 else store.board(self._child_id, category, self._clang))
        self._cards = []
        cols = 3 if len(cards) <= 6 else 4
        for i, c in enumerate(cards):
            btn = AACCardButton(c["key"], c["emoji"], c["label"], c["color"])
            btn.custom = c.get("custom")
            btn.setMaximumWidth(16777215)
            btn.chosen.connect(self._on_card)
            self._grid.addWidget(btn, i // cols, i % cols)
            self._cards.append(btn)

    def card_keys(self):
        return [b.key for b in self._cards]

    def _on_card(self, key):
        btn = next((b for b in self._cards if b.key == key), None)
        try:
            from audio.audio_manager import get_audio
            get_audio().play_sfx("tap")
        except Exception:
            pass
        self.interaction.select(key, btn.custom if btn is not None else None)

    def _on_reply(self, text, expression):
        self._reply.setText(text)
        self._face.set_expression(expression)
