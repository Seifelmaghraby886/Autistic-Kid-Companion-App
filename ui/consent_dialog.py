"""Guardian consent — shown once per child before Wanees listens or watches.

Every privacy switch starts OFF (database/db_manager.py DEFAULT_ROBOT_PREFS).
This screen tells the parent, in plain words, what Wanees is (an AI program,
not a person), what each switch does and which services receive data, and
records the parent's choice with the time. The same switches stay editable
later in Robot Settings.
"""
from datetime import datetime

from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QLabel,
                               QScrollArea, QVBoxLayout, QWidget)

import database.db_manager as db

CONSENT_VERSION = 1

DISCLOSURE = (
    "Wanees is a robot with an AI (a computer program) inside. It is not a "
    "person, a therapist or a doctor, and it can make mistakes. It does not "
    "diagnose anything and it does not decide how your child feels: your "
    "child's own words and picture cards always come first.\n\n"
    "If your child says something that sounds like danger or harm, Wanees "
    "answers gently and marks it for you in the parent area."
)

# key, title, explanation
CHOICES = [
    ("microphone_enabled", "Let Wanees listen (microphone)",
     "Speech is turned into text. Egyptian Arabic is transcribed on this "
     "computer (EgypTalk); English/German, and Arabic when the offline model "
     "cannot hear it, go to Microsoft Azure Speech if a key is set up. "
     "Recordings are deleted right after."),
    ("cloud_ai_enabled", "Let Wanees use online AI for richer replies",
     "The text your child says (not audio, not pictures) is sent to "
     "Anthropic Claude, or Groq as a backup, to write Wanees's reply. "
     "Off: Wanees uses its built-in replies only and nothing leaves the robot."),
    ("camera_enabled", "Let Wanees use the camera",
     "Only to notice that someone is there and to see head nods. Nothing is "
     "recorded or sent online."),
    ("remember_conversations", "Remember conversations",
     "Keeps chat history and small notes on this device so Wanees does not "
     "ask the same questions again. Deleted after the number of days set in "
     "Robot Settings."),
]


def needs_consent(child_id) -> bool:
    if child_id is None:
        return False
    prefs = db.get_robot_prefs(child_id)
    return (not prefs.get("guardian_consent")
            or int(prefs.get("consent_version") or 0) < CONSENT_VERSION)


def record_consent(child_id, choices: dict) -> dict:
    """Save the parent's choices and the time they agreed."""
    values = {k: bool(choices.get(k, False)) for k, _, _ in CHOICES}
    return db.update_robot_prefs(
        child_id, guardian_consent=datetime.now().isoformat(timespec="seconds"),
        consent_version=CONSENT_VERSION, **values)


class ConsentDialog(QDialog):
    def __init__(self, child_id, parent=None):
        super().__init__(parent)
        self._child_id = child_id
        child = db.get_child(child_id) or {}
        self.setWindowTitle("Before Wanees starts — for the parent")
        self.setMinimumWidth(560)

        prefs = db.get_robot_prefs(child_id)
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        lay = QVBoxLayout(body)

        title = QLabel(f"Choose what Wanees may do with {child.get('name', 'your child')}")
        title.setStyleSheet("font-size: 18px; font-weight: 700;")
        title.setWordWrap(True)
        lay.addWidget(title)
        about = QLabel(DISCLOSURE)
        about.setWordWrap(True)
        lay.addWidget(about)

        self._boxes = {}
        for key, label, hint in CHOICES:
            box = QCheckBox(label)
            box.setChecked(bool(prefs.get(key, False)))
            box.setStyleSheet("font-size: 15px; font-weight: 600; margin-top: 10px;")
            lay.addWidget(box)
            note = QLabel(hint)
            note.setWordWrap(True)
            note.setStyleSheet("font-size: 12px; color: #555;")
            lay.addWidget(note)
            self._boxes[key] = box

        lay.addWidget(QLabel("You can change every switch later in Robot Settings."))
        scroll.setWidget(body)
        outer.addWidget(scroll)

        buttons = QDialogButtonBox()
        self._agree = buttons.addButton("I am the parent / guardian — save",
                                        QDialogButtonBox.AcceptRole)
        buttons.addButton("Not now (keep everything off)", QDialogButtonBox.RejectRole)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

    def choices(self) -> dict:
        return {k: b.isChecked() for k, b in self._boxes.items()}

    def _save(self):
        chosen = self.choices()
        if not chosen.get("microphone_enabled") or not chosen.get("cloud_ai_enabled"):
            from PySide6.QtWidgets import QMessageBox
            off = [label for key, label, _ in CHOICES
                   if key in ("microphone_enabled", "cloud_ai_enabled")
                   and not chosen.get(key)]
            answer = QMessageBox.question(
                self, "Keep these off?",
                "These stay OFF:\n\n• " + "\n• ".join(off) +
                "\n\nWithout the microphone Wanees cannot hear your child; without "
                "online AI it only uses short built-in replies.\n\nSave anyway?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
        record_consent(self._child_id, chosen)
        self.accept()
