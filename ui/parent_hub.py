"""
Wanees — parent hub.

The grown-up side of the robot, kept completely apart from the child's
screen: it is reached only by press-and-hold on the face followed by the
parent PIN. From here a parent opens the dashboard, the robot & privacy
settings, the AI provider keys, child profiles, the full tool list, and sees
the live system / hardware status.
"""

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QPushButton, QVBoxLayout, QWidget)

from ui.styles import COLORS, MAIN_STYLE

_TILES = [
    ("care",           "🧒", "About my child",     "Questions Wanees uses in every conversation"),
    ("care_reminders", "⏰", "Reminders",          "Appointments: Wanees reminds before, asks after"),
    ("care_summary",   "📝", "Daily summary",      "End-of-day report and daily check-in times"),
    ("care_voice",     "🔊", "Wanees's voice",     "Choose the voice, hear it, emotional voice on/off"),
    ("care_look",      "🎨", "Colours & text",     "Change colours and text size, or reset to default"),
    ("parent",         "📊", "Parent dashboard",   "Activity history, emotion log, reports"),
    ("robot_settings", "🤖", "Robot & privacy",    "Sound, sensory, microphone, camera, memory, AAC cards, schedule"),
    ("profiles",       "👨‍👩‍👧", "Child profiles",     "Switch or add a child"),
    ("providers",      "🔑", "AI providers",       "Cloud AI and voice services, API keys"),
    ("settings",       "⚙️", "App settings",       "Language, voice, devices"),
    ("dashboard",      "🧰", "All tools",          "Every activity screen"),
    ("test_lab",       "🧪", "Test Lab",           "Try every listening, AI and voice engine (Ctrl+Shift+T)"),
    ("dev",            "🛠", "Developer console",  "Every error and step, live (Ctrl+Shift+D)"),
]


def system_status() -> list:
    """(label, value, ok) rows describing the robot right now."""
    rows = []
    try:
        from core import platform_info
        info = platform_info.summary()
        rows.append(("Mode", f"{info['mode']}  ·  {info['system']} {info['machine']}", True))
        rows.append(("Device", info["pi_model"], True))
    except Exception as e:
        rows.append(("Platform", str(e), False))
    try:
        from hardware import get_hardware
        st = get_hardware().status()
        rows.append(("Robot body", f"{st.backend}  ·  motors "
                     f"{'available' if st.motors_available else 'not available'}  ·  "
                     f"motion {'enabled' if st.motion_enabled else 'disabled'}", st.connected))
        for note in st.notes[:2]:
            rows.append(("", note, True))
    except Exception as e:
        rows.append(("Robot body", str(e), False))
    try:
        from audio.audio_manager import get_audio
        a = get_audio().status()
        rows.append(("Audio", f"{a['device']}  ·  master {int(a['master'] * 100)}%"
                     + ("  ·  quiet mode" if a["quiet_mode"] else ""), a["ready"]))
    except Exception as e:
        rows.append(("Audio", str(e), False))
    try:
        from speech.stt_engine import is_microphone_available
        mic = is_microphone_available()
        rows.append(("Microphone", "detected" if mic else "not detected", mic))
    except Exception as e:
        rows.append(("Microphone", str(e), False))
    try:
        from core.secrets import read_secrets
        keys = [k.replace("_api_key", "") for k, v in read_secrets().items() if v]
        rows.append(("Cloud AI keys", ", ".join(sorted(keys)) or "none — offline replies only",
                     bool(keys)))
    except Exception as e:
        rows.append(("Cloud AI keys", str(e), False))
    try:
        from speech import phrase_cache
        s = phrase_cache.stats()
        rows.append(("Offline voice", f"{s['phrases']} phrases cached "
                     f"({s['bytes'] / 1e6:.1f} MB)", s["phrases"] > 0))
    except Exception as e:
        rows.append(("Offline voice", str(e), False))
    try:
        from core.robot_state import get_state_machine
        rows.append(("Robot state", get_state_machine().state.value, True))
    except Exception:
        pass
    return rows


class ParentHubScreen(QWidget):
    navigate = Signal(str)
    go_back = Signal()

    def __init__(self, child_id, parent_id, parent=None):
        super().__init__(parent)
        self.setStyleSheet(MAIN_STYLE)
        root = QVBoxLayout(self)
        root.setContentsMargins(40, 28, 40, 28)
        root.setSpacing(18)

        head = QHBoxLayout()
        back = QPushButton("←  Back to Wanees")
        back.setFixedHeight(46)
        back.setStyleSheet(self._btn_css(COLORS["teal"]))
        back.clicked.connect(self.go_back.emit)
        title = QLabel("Grown-ups")
        title.setStyleSheet(f"font-size: 26px; font-weight: 800; color: {COLORS['text']};")
        exit_btn = QPushButton("⏻  Exit Wanees")
        exit_btn.setFixedHeight(46)
        exit_btn.setStyleSheet(self._btn_css(COLORS["danger"]))
        exit_btn.clicked.connect(lambda: self.navigate.emit("exit"))
        head.addWidget(back)
        head.addSpacing(18)
        head.addWidget(title)
        head.addStretch()
        head.addWidget(exit_btn)
        root.addLayout(head)

        body = QHBoxLayout()
        body.setSpacing(24)
        grid = QGridLayout()
        grid.setSpacing(14)
        for i, (key, icon, name, desc) in enumerate(_TILES):
            b = QPushButton(f"{icon}   {name}\n{desc}")
            b.setMinimumSize(300, 92)
            b.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(255,255,255,0.92); color: {COLORS['text']};
                    border: 2px solid {COLORS['border']}; border-radius: 18px;
                    font-size: 15px; font-weight: 600; text-align: left; padding: 12px 20px;
                }}
                QPushButton:hover {{ border-color: {COLORS['teal']}; }}
            """)
            b.clicked.connect(lambda _=False, k=key: self.navigate.emit(k))
            grid.addWidget(b, i // 2, i % 2)
        left = QVBoxLayout()
        left.addLayout(grid)
        left.addStretch()
        body.addLayout(left, 3)

        panel = QFrame()
        panel.setStyleSheet("QFrame { background: rgba(255,255,255,0.92);"
                            f" border: 2px solid {COLORS['border']}; border-radius: 18px; }}")
        self._status_lay = QVBoxLayout(panel)
        self._status_lay.setContentsMargins(22, 18, 22, 18)
        self._status_lay.setSpacing(8)
        body.addWidget(panel, 2)
        root.addLayout(body, 1)

        self._refresh()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh)
        self._timer.start(5000)

    @staticmethod
    def _btn_css(color):
        return (f"QPushButton {{ background: rgba(255,255,255,0.9); color: {COLORS['text']};"
                f" border: 2px solid {color}; border-radius: 14px; padding: 6px 20px;"
                f" font-size: 14px; font-weight: 700; }}")

    def _refresh(self):
        while self._status_lay.count():
            item = self._status_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        head = QLabel("SYSTEM STATUS")
        head.setStyleSheet(f"font-size: 11px; font-weight: 800; letter-spacing: 2px;"
                           f" color: {COLORS['teal_deep']}; border: none;")
        self._status_lay.addWidget(head)
        for label, value, ok in system_status():
            row = QLabel(f"<b>{label}</b>&nbsp;&nbsp;{value}" if label else f"&nbsp;&nbsp;&nbsp;{value}")
            row.setWordWrap(True)
            row.setTextFormat(Qt.RichText)
            color = COLORS["text"] if ok else COLORS["danger"]
            row.setStyleSheet(f"font-size: 13px; color: {color}; border: none;")
            self._status_lay.addWidget(row)
        self._status_lay.addStretch()
