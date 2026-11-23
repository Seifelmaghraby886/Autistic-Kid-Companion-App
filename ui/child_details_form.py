"""The parent's questionnaire about the child (questions in core.child_questions).

Used in two places: profile creation, and the parent's "About my child" tab.
Every answer is optional; whatever is filled in goes into Wanees's prompt.
"""
from PySide6.QtWidgets import QLabel, QLineEdit, QPlainTextEdit, QVBoxLayout, QWidget

from core.child_questions import SECTIONS
from ui.styles import COLORS


class ChildDetailsForm(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self._fields = {}
        box_css = f"""
            background: rgba(255,255,255,0.95); color: {COLORS['text']};
            border: 1.5px solid {COLORS['border']}; border-radius: 12px;
            padding: 6px 10px; font-size: 15px;
        """
        for title, items in SECTIONS:
            head = QLabel(title.upper())
            head.setStyleSheet(f"font-size: 13px; font-weight: 800; letter-spacing: 2px;"
                               f" color: {COLORS['teal_deep']}; background: transparent;"
                               " padding-top: 18px;")
            lay.addWidget(head)
            for key, question, example, long_answer in items:
                q = QLabel(question)
                q.setWordWrap(True)
                q.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {COLORS['text']};"
                                " background: transparent; padding-top: 6px;")
                if long_answer:
                    box = QPlainTextEdit()
                    box.setFixedHeight(66)
                    box.setStyleSheet(f"QPlainTextEdit {{ {box_css} }}"
                                      f" QPlainTextEdit:focus {{ border-color: {COLORS['teal']}; }}")
                else:
                    box = QLineEdit()
                    box.setFixedHeight(42)
                    box.setStyleSheet(f"QLineEdit {{ {box_css} }}"
                                      f" QLineEdit:focus {{ border-color: {COLORS['teal']}; }}")
                box.setPlaceholderText(example)
                lay.addWidget(q)
                lay.addWidget(box)
                self._fields[key] = box

    @staticmethod
    def _text(box) -> str:
        return (box.toPlainText() if isinstance(box, QPlainTextEdit) else box.text()).strip()

    def answers(self) -> dict:
        return {k: self._text(box) for k, box in self._fields.items()}

    def set_answers(self, answers: dict):
        answers = answers or {}
        for k, box in self._fields.items():
            value = answers.get(k, "") or ""
            if isinstance(box, QPlainTextEdit):
                box.setPlainText(value)
            else:
                box.setText(" ".join(value.split()))
