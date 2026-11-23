"""A big picture card shown while Wanees speaks a reminder or check-in.

For children who cannot read yet: one large picture, the time as a clock
number, and a few words. Floats over whatever screen is open, never takes
focus, and fades away by itself (or when tapped).
"""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout

from ui.styles import COLORS


class ReminderCard(QFrame):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setStyleSheet(f"""
            QFrame#card {{
                background: rgba(255,255,255,0.97);
                border: 3px solid {COLORS['teal']}; border-radius: 28px;
            }}
        """)
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(36, 24, 36, 24)
        lay.setSpacing(4)
        self.emoji = QLabel()
        self.emoji.setAlignment(Qt.AlignCenter)
        self.emoji.setStyleSheet("font-size: 88px; background: transparent; border: none;")
        self.time = QLabel()
        self.time.setAlignment(Qt.AlignCenter)
        self.time.setStyleSheet(f"font-size: 44px; font-weight: 900; color: {COLORS['teal_deep']};"
                                " background: transparent; border: none;")
        self.title = QLabel()
        self.title.setAlignment(Qt.AlignCenter)
        self.title.setWordWrap(True)
        self.title.setStyleSheet(f"font-size: 24px; font-weight: 700; color: {COLORS['text']};"
                                 " background: transparent; border: none;")
        lay.addWidget(self.emoji)
        lay.addWidget(self.time)
        lay.addWidget(self.title)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)
        self.hide()

    def show_action(self, action, seconds=25):
        self.emoji.setText(action.get("emoji") or "⏰")
        self.time.setText(action.get("time") or "")
        self.time.setVisible(bool(action.get("time")))
        self.title.setText(action.get("title") or "")
        self.setFixedWidth(min(560, max(360, self.parentWidget().width() // 3)))
        self.adjustSize()
        parent = self.parentWidget()
        self.move((parent.width() - self.width()) // 2, max(24, parent.height() // 10))
        self.raise_()
        self.show()
        self._hide_timer.start(seconds * 1000)

    def mousePressEvent(self, event):
        self.hide()
