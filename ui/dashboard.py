"""
Wanees — the activities screen ("All tools").

A child-friendly picture menu: a soft sky-and-hills header where Wanees
greets the child by name, then the activities in four colour-coded groups of
big tiles. One colour per group, the same everywhere, nothing that moves on
its own — calm and predictable for autistic children.
"""
from datetime import datetime

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea,
                               QVBoxLayout, QWidget)

import database.db_manager as db
from ui.kid_art import icon_pixmap
from ui.kid_ui import Bubble, KidTile, Mascot, StarCounter, back_button
from ui.robot_face import CompactRobotFace
from ui.styles import COLORS, MAIN_STYLE, TILE

# (group, colour, [(key, emoji, {en, ar}, {en, ar} subtitle)])
GROUPS = [
    ({"en": "Talk and learn", "ar": "نتكلم ونتعلم"}, "sky", [
        ("talk", "💬", {"en": "Talk with Wanees", "ar": "اتكلم مع ونيس"}, {"en": "Chat together", "ar": "ندردش سوا"}),
        ("comms", "🔤", {"en": "Quick buttons", "ar": "زراير سريعة"}, {"en": "Tap to talk", "ar": "دوس واتكلم"}),
        ("aac", "🗨️", {"en": "Make sentences", "ar": "نعمل جمل"}, {"en": "Picture words", "ar": "كلمات بالصور"}),
        ("social", "🤝", {"en": "Friends practice", "ar": "نتمرن مع الصحاب"}, {"en": "What to say", "ar": "نقول إيه"}),
        ("story", "📖", {"en": "Social stories", "ar": "حواديت"}, {"en": "New places", "ar": "أماكن جديدة"}),
        ("tutorials", "📺", {"en": "How to do it", "ar": "نعملها إزاي"}, {"en": "Daily skills", "ar": "حاجات كل يوم"}),
        ("photo", "🖼️", {"en": "Photo faces", "ar": "وشوش في الصور"}, {"en": "Find the feeling", "ar": "نعرف الإحساس"}),
        ("camera", "📷", {"en": "Camera faces", "ar": "وشوش بالكاميرا"}, {"en": "Make a face", "ar": "اعمل وش"}),
    ]),
    ({"en": "Calm down", "ar": "نهدى شوية"}, "mint", [
        ("calm", "🌿", {"en": "Calm zone", "ar": "مكان الهدوء"}, {"en": "Slow breathing", "ar": "نتنفس براحة"}),
        ("sensory", "✨", {"en": "Soft lights", "ar": "أنوار هادية"}, {"en": "Gentle colours", "ar": "ألوان هادية"}),
        ("music", "🎵", {"en": "Quiet sounds", "ar": "أصوات هادية"}, {"en": "Rain, sea", "ar": "مطر، بحر"}),
        ("thermometer", "🌡", {"en": "Feelings meter", "ar": "مقياس الإحساس"}, {"en": "How big?", "ar": "قد إيه؟"}),
        ("coach", "🧠", {"en": "Feel better", "ar": "نحس أحسن"}, {"en": "Ideas that help", "ar": "أفكار بتساعد"}),
        ("bedtime", "🌙", {"en": "Bedtime story", "ar": "حدوتة النوم"}, {"en": "Sleepy and calm", "ar": "نام براحة"}),
    ]),
    ({"en": "My day", "ar": "يومي"}, "sun", [
        ("schedule", "📅", {"en": "My day plan", "ar": "جدول يومي"}, {"en": "What comes next", "ar": "إيه اللي بعده"}),
        ("timer", "⏱", {"en": "Timer", "ar": "المؤقت"}, {"en": "See time pass", "ar": "نشوف الوقت"}),
        ("transition", "🔄", {"en": "Change activity", "ar": "نغير النشاط"}, {"en": "Get ready", "ar": "نستعد"}),
        ("journal", "📔", {"en": "Feelings diary", "ar": "مذكرات الإحساس"}, {"en": "How was today", "ar": "النهارده كان إزاي"}),
    ]),
    ({"en": "Play and stars", "ar": "نلعب ونكسب نجوم"}, "lilac", [
        ("games", "🎮", {"en": "Games", "ar": "ألعاب"}, {"en": "Play and learn", "ar": "نلعب ونتعلم"}),
        ("rewards", "⭐", {"en": "Star jar", "ar": "برطمان النجوم"}, {"en": "My stars", "ar": "نجومي"}),
    ]),
]
# grown-up tools are not on the child's menu; they stay in the Grown-ups area
NAV_KEYS = [k for _, _, items in GROUPS for k, *_ in items]

_T = {
    "hi": {"en": "Hi, {name}!", "ar": "أهلاً يا {name}!"},
    "ask": {"en": "What shall we do today?", "ar": "تحب نعمل إيه النهارده؟"},
    "back": {"en": "Wanees", "ar": "ونيس"},
}


GROUP_ICON = {"sky": "chat", "mint": "leaf", "sun": "sun", "lilac": "star"}


class _SkyHeader(QWidget):
    """Sticker sky: sun, two outlined clouds and rolling hills — drawn once, still."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(300)

    def paintEvent(self, _e):
        from ui.styles import INK
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#7FD3F7"))
        ink = QPen(QColor(INK), 4)
        p.setPen(ink)
        p.setBrush(QColor("#FFD23F"))
        p.drawEllipse(QPointF(w * 0.30, 64), 34, 34)
        p.setBrush(QColor("#FFFFFF"))
        for cx, cy, s in ((w * 0.13, 150, 0.9), (w * 0.44, 58, 0.75)):
            cloud = QPainterPath()
            for dx, dy, r in ((-42, 10, 26), (-8, -4, 34), (32, 6, 28), (-4, 16, 30)):
                blob = QPainterPath()
                blob.addEllipse(QPointF(cx + dx * s, cy + dy * s), r * s, r * s)
                cloud = cloud.united(blob)
            p.drawPath(cloud)
        for color, base, amp in (("#9BE08F", h - 60, 26), ("#6FCB7A", h - 30, 18)):
            path = QPainterPath(QPointF(-10, h + 10))
            path.lineTo(-10, base)
            steps = 4
            for i in range(steps):
                x0, x1 = w * i / steps, w * (i + 1) / steps
                up = -amp if i % 2 == 0 else amp * 0.6
                path.quadTo(QPointF((x0 + x1) / 2, base + up), QPointF(x1, base))
            path.lineTo(w + 10, h + 10)
            path.closeSubpath()
            p.setBrush(QColor(color))
            p.drawPath(path)
        p.end()


class DashboardScreen(QWidget):
    navigate = Signal(str)
    go_back = Signal()

    NAV_CARDS = [(k, e, t["en"], s["en"], c) for _, c, items in GROUPS for k, e, t, s in items]

    def __init__(self, child_id=None, parent=None):
        super().__init__(parent)
        self._child_id = child_id
        self._child_data = {}
        self._current_emotion = "calm"
        self._session_id = None
        self._tiles = {}
        self.setStyleSheet(MAIN_STYLE + f"DashboardScreen {{ background: {COLORS['bg']}; }}")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._load_child()
        self._build_ui()

    # ── data ─────────────────────────────────────────────────────────
    def _lang(self):
        lang = self._child_data.get("language", "en")
        return lang if lang in ("en", "ar") else "en"

    def _t(self, d):
        return d.get(self._lang(), d["en"])

    def set_child(self, child_id):
        self._child_id = child_id
        self._load_child()
        name = self._child_data.get("name", "")
        self._hello.setText(_T["hi"][self._lang()].format(name=name.split()[0] if name else ""))

    def _load_child(self):
        if not self._child_id:
            return
        data = db.get_child(self._child_id)
        if data:
            self._child_data = data
            db.update_child_last_active(self._child_id)
            self._session_id = db.start_session(self._child_id)

    # ── layout ───────────────────────────────────────────────────────
    def _build_ui(self):
        rtl = self._lang() == "ar"
        if rtl:
            self.setLayoutDirection(Qt.RightToLeft)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = _SkyHeader()
        back = back_button(self._t(_T["back"]), rtl)
        back.clicked.connect(self.go_back.emit)
        stars = StarCounter(self._child_id, self._lang())
        top = QHBoxLayout()
        top.addWidget(back)
        top.addStretch()
        top.addWidget(stars)
        self._face = Mascot("wave", 165)
        name = self._child_data.get("name", "")
        col = QVBoxLayout()
        col.setSpacing(6)
        self._hello = QLabel(_T["hi"][self._lang()].format(name=name.split()[0] if name else ""))
        self._hello.setStyleSheet(f"font-size: 56px; font-weight: 800; color: {COLORS['text']};"
                                  " background: transparent;")
        ask = Bubble(self._t(_T["ask"]), size=28)
        col.addStretch()
        col.addWidget(self._hello)
        col.addWidget(ask, 0, Qt.AlignLeft if not rtl else Qt.AlignRight)
        col.addStretch()
        mid = QHBoxLayout()
        mid.setSpacing(26)
        mid.addWidget(self._face, 0, Qt.AlignBottom)
        mid.addLayout(col)
        mid.addStretch()
        hl = QVBoxLayout(header)
        hl.setContentsMargins(28, 22, 28, 14)
        hl.setSpacing(0)
        hl.addLayout(top)
        hl.addLayout(mid, 1)
        root.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        body = QWidget()
        body.setStyleSheet("background: transparent;")
        bl = QVBoxLayout(body)
        bl.setContentsMargins(40, 22, 40, 50)
        bl.setSpacing(16)
        for title, color, items in GROUPS:
            row = QHBoxLayout()
            row.setSpacing(14)
            badge = QLabel()
            badge.setFixedSize(52, 52)
            badge.setAlignment(Qt.AlignCenter)
            badge.setPixmap(icon_pixmap(GROUP_ICON.get(color, "star"), 28))
            badge.setStyleSheet(f"background: {TILE[color][1]}; border: 4px solid {COLORS['text']};"
                                " border-radius: 26px;")
            head = QLabel(self._t(title))
            head.setStyleSheet(f"font-size: 36px; font-weight: 800; color: {COLORS['text']};"
                               " background: transparent;")
            row.addWidget(badge)
            row.addWidget(head)
            row.addStretch()
            bl.addSpacing(8)
            bl.addLayout(row)
            grid = QGridLayout()
            grid.setSpacing(20)
            cols = 4
            for i, (key, emoji, label, sub) in enumerate(items):
                tile = KidTile(key, emoji, self._t(label), color, subtitle=self._t(sub),
                               size="small")
                tile.setMinimumHeight(188)
                tile.chosen.connect(self.navigate.emit)
                grid.addWidget(tile, i // cols, i % cols)
                self._tiles[key] = tile
            for c in range(cols):
                grid.setColumnStretch(c, 1)
            bl.addLayout(grid)
        bl.addStretch()
        scroll.setWidget(body)
        root.addWidget(scroll, 1)

    # ── live updates ─────────────────────────────────────────────────
    def set_emotion(self, emotion: str):
        self._current_emotion = emotion
        self._face.set_pose("laugh" if emotion in ("happy", "joy", "excited") else "wave", 165)

    def tile_keys(self):
        return list(self._tiles)

    def closeEvent(self, event):
        if self._session_id:
            db.end_session(self._session_id, dominant_emotion=self._current_emotion,
                           summary="Session ended normally")
        super().closeEvent(event)
