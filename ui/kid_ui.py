"""
Child-facing building blocks in the "sticker playground" style.

KidTile     — a chunky sticker card: thick dark outline, a deep shadow edge,
              the picture (one of Wanees's own icons) in a white circle, the
              word below. It sinks when pressed.
back_button — the same big back sticker on every child screen, always in
              the same corner (predictable for autistic children).
Bubble      — Wanees's words in a white speech bubble.
Mascot      — Wanees the robot (waving, laughing, or just his head).
StarCounter — the child's stars ("12 نجمة").
"""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from ui.kid_art import icon_for, icon_pixmap, mascot_pixmap, star_pixmap
from ui.styles import COLORS, INK, TILE, TILE_TEXT, tile_colors

STICKER = f"border: 4px solid {INK}; border-bottom: 11px solid {INK};"
STICKER_PRESSED = f"border: 4px solid {INK}; border-bottom: 5px solid {INK};"


def mix(a: str, b: str, t: float) -> str:
    """Blend colour a toward b by t (0..1)."""
    ca, cb = QColor(a), QColor(b)
    r = ca.red() + (cb.red() - ca.red()) * t
    g = ca.green() + (cb.green() - ca.green()) * t
    bl = ca.blue() + (cb.blue() - ca.blue()) * t
    return QColor(int(r), int(g), int(bl)).name().upper()


def _nearest_tile(hex_color):
    c = QColor(hex_color)
    best, dist = "sky", 1e9
    for name, (_light, strong) in TILE.items():
        s = QColor(strong)
        d = (c.hueF() - s.hueF()) ** 2 * 4 + (c.saturationF() - s.saturationF()) ** 2 \
            + (c.lightnessF() - s.lightnessF()) ** 2
        if c.saturationF() < 0.15:                # greys -> sand
            d = 0 if name == "sand" else 1
        if d < dist:
            best, dist = name, d
    return best


def tile_palette(color, strong=False):
    """(face, text-accent, pressed) for a tile.

    `color` may be a TILE name, an index, or any hex colour (mapped to the
    nearest playground colour so every card stays in the family)."""
    if isinstance(color, int):
        name = list(TILE)[color % len(TILE)]
    elif isinstance(color, str) and color in TILE:
        name = color
    else:
        name = _nearest_tile(color or "#5CC8F2")
    light, deep = TILE[name]
    face = deep if strong else light
    return face, TILE_TEXT[name], mix(face, INK, 0.12)


class KidTile(QPushButton):
    """Big sticker card. Emits chosen(key)."""

    chosen = Signal(str)

    def __init__(self, key, emoji, label, color, subtitle="", size="large",
                 strong=False, parent=None):
        super().__init__(parent)
        self.key = key
        self._color = color
        self._size = size
        self._strong = strong
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        big = size == "large"
        self.setMinimumSize(132 if big else 120, 140 if big else 150)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 12, 10, 16)
        lay.setSpacing(6)
        self._circle = QLabel()
        self._circle.setAlignment(Qt.AlignCenter)
        d = {"large": 88, "small": 80, "huge": 116}.get(size, 88)
        self._circle.setFixedSize(d, d)
        self._label = QLabel(label)
        self._label.setAlignment(Qt.AlignCenter)
        self._label.setWordWrap(True)
        self._sub = QLabel(subtitle)
        self._sub.setAlignment(Qt.AlignCenter)
        self._sub.setWordWrap(True)
        self._sub.setVisible(bool(subtitle))
        lay.addStretch(1)
        lay.addWidget(self._circle, 0, Qt.AlignHCenter)
        lay.addWidget(self._label)
        lay.addWidget(self._sub)
        lay.addStretch(1)
        for w in (self._circle, self._label, self._sub):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.set_emoji(emoji)
        self.set_highlight(False)
        self.clicked.connect(lambda: self.chosen.emit(self.key))

    def label_text(self) -> str:
        return self._label.text()

    def set_label(self, text):
        self._label.setText(text)

    def set_emoji(self, emoji):
        """Show Wanees's own icon for this emoji when there is one."""
        name = icon_for(emoji)
        d = self._circle.width()
        if name:
            self._circle.setPixmap(icon_pixmap(name, int(d * 0.6)))
            self._circle.setText("")
        else:
            self._circle.clear()
            self._circle.setText(emoji)

    def set_highlight(self, on: bool):
        """A sun-yellow glow ring while the scan menu reads this tile aloud."""
        face, accent, pressed = tile_palette(self._color, self._strong)
        if on:
            face = COLORS["sun"]
        self.setStyleSheet(f"""
            QPushButton {{ background: {face}; {STICKER} border-radius: 30px; }}
            QPushButton:pressed {{ background: {pressed}; {STICKER_PRESSED}
                                   padding-top: 6px; }}
        """)
        d = self._circle.width()
        self._circle.setStyleSheet(
            f"background: white; border: 4px solid {INK}; border-radius: {d // 2}px;"
            f" font-size: {int(d * 0.5)}px;")
        big = self._size in ("large", "huge")
        self._label.setStyleSheet(
            f"font-size: {28 if self._size == 'huge' else 26 if big else 24}px; font-weight: 800;"
            f" color: {INK}; background: transparent; border: none;")
        self._sub.setStyleSheet(
            f"font-size: 17px; font-weight: 700; color: {INK if self._strong else accent};"
            " background: transparent; border: none;")


def back_button(text="Back", rtl=False):
    """The same big back sticker on every child screen."""
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setMinimumHeight(62)
    b.setIcon(QIcon(icon_pixmap("back" if rtl else "back_ltr", 30)))
    b.setIconSize(QSize(30, 30))
    b.setStyleSheet(f"""
        QPushButton {{
            background: white; color: {INK}; {STICKER.replace('11px', '8px')}
            border-radius: 28px; padding: 4px 24px; font-size: 22px; font-weight: 800;
        }}
        QPushButton:pressed {{ background: #FFF6D6; {STICKER_PRESSED.replace('5px', '4px')} }}
    """)
    return b


class KidHeader(QWidget):
    """Back sticker · title. back emits back_clicked."""

    back_clicked = Signal()

    def __init__(self, title, emoji="", back_text="Back", rtl=False, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(18)
        self.back = back_button(back_text, rtl)
        self.back.clicked.connect(self.back_clicked.emit)
        self.title = QLabel(title)
        self.title.setStyleSheet(f"font-size: 44px; font-weight: 800; color: {INK};"
                                 " background: transparent;")
        row.addWidget(self.back)
        row.addWidget(self.title)
        row.addStretch()


class Bubble(QFrame):
    """Wanees's words in a white speech bubble with a sticker outline."""

    def __init__(self, text="", size=36, parent=None):
        super().__init__(parent)
        self.setObjectName("bubble")
        self.setStyleSheet(f"QFrame#bubble {{ background: white; border: 4px solid {INK};"
                           f" border-bottom: 9px solid {INK}; border-radius: 34px; }}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(36, 8, 36, 10)
        self.label = QLabel(text)
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setWordWrap(True)
        self.label.setStyleSheet(f"font-size: {size}px; font-weight: 800; color: {INK};"
                                 " background: transparent; border: none;")
        lay.addWidget(self.label)

    def setText(self, text):
        self.label.setText(text)

    def text(self):
        return self.label.text()


class Mascot(QLabel):
    """Wanees the robot as a picture: pose wave | laugh | head."""

    def __init__(self, pose="wave", width=200, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: transparent; border: none;")
        self.set_pose(pose, width)

    def set_pose(self, pose, width=None):
        width = width or self.width()
        pm = mascot_pixmap(pose, width)
        self.setPixmap(pm)
        self.setFixedSize(int(pm.width() / pm.devicePixelRatio()),
                          int(pm.height() / pm.devicePixelRatio()))


class StarCounter(QFrame):
    """'12 نجمة' sticker pill, read from the star jar."""

    def __init__(self, child_id, lang="ar", parent=None):
        super().__init__(parent)
        self.setObjectName("stars")
        self.setStyleSheet(f"QFrame#stars {{ background: white; border: 4px solid {INK};"
                           f" border-bottom: 8px solid {INK}; border-radius: 30px; }}")
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 4, 20, 6)
        row.setSpacing(8)
        icon = QLabel()
        icon.setPixmap(star_pixmap(36, True))
        icon.setStyleSheet("background: transparent; border: none;")
        self._lang = lang
        self._text = QLabel()
        self._text.setStyleSheet(f"font-size: 26px; font-weight: 800; color: {INK};"
                                 " background: transparent; border: none;")
        row.addWidget(icon)
        row.addWidget(self._text)
        self.set_child(child_id)

    def set_child(self, child_id):
        n = 0
        try:
            import database.db_manager as db
            n = int(db.get_setting(f"tokens_{child_id}", 0) or 0)
        except Exception:
            pass
        word = "نجمة" if self._lang == "ar" else ("star" if n == 1 else "stars")
        self._text.setText(f"{n} {word}")
