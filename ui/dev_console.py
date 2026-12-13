"""
Wanees developer console — every error and every step, live.

Open it with Ctrl+Shift+D, from Grown-ups → Developer console, by starting
the app with --dev, or with "dev_mode": true in config/app_config.json.
It is its own window, so it can sit on a second screen while Wanees runs.

Shows, colour-coded and timestamped:
  ERROR   unhandled errors with full tracebacks (any thread), failed steps
  WARN    fallbacks, refusals, rate limits, Qt warnings
  STEP    Wanees's own pipeline steps: heard / routed / AI provider + time /
          speaking / state changes / screens
  PRINT   everything else printed by the app
Filters, search, pause, clear, copy, save, and a "say as the child" box that
sends typed text into the conversation (test without a microphone).
"""
import html
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QKeySequence, QShortcut, QTextCursor
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from core import devlog

BG, PANEL, FG, DIM = "#16171F", "#1F2130", "#E6E6EE", "#8B8EA3"
KIND_STYLE = {          # label, colour
    "error":   ("ERROR", "#FF6B6B"),
    "warning": ("WARN ", "#FFC857"),
    "event":   ("STEP ", "#5CC8F2"),
    "print":   ("PRINT", "#C9CBD8"),
    "qt":      ("QT   ", "#B49CFF"),
}
FILTERS = [("all", "All"), ("error", "Errors"), ("warning", "Warnings"),
           ("event", "Steps"), ("print", "Prints")]

_window = None


def _mono():
    f = QFont()
    for fam in ("Cascadia Mono", "Consolas", "DejaVu Sans Mono", "Menlo", "monospace"):
        f.setFamily(fam)
        if f.exactMatch():
            break
    f.setStyleHint(QFont.Monospace)
    f.setPointSize(10)
    return f


def _raw(widget, css):
    """Style without the kid theme hook (no scaling or colour swapping)."""
    from PySide6.QtWidgets import QWidget as _W
    orig = getattr(_W, "_wanees_orig", None)
    (orig[0] if orig else _W.setStyleSheet)(widget, css)


class DevConsole(QWidget):
    def __init__(self, engine_getter=None, parent=None):
        super().__init__(parent, Qt.Window)
        self.setWindowTitle("Wanees — developer console")
        self.resize(1100, 680)
        self._engine_getter = engine_getter
        self._last = 0
        self._paused = False
        self._filter = "all"
        self._needle = ""
        _raw(self, f"""
            QWidget {{ background: {BG}; color: {FG}; font-size: 13px; }}
            QPushButton {{ background: {PANEL}; color: {FG}; border: 1px solid #34374A;
                           border-radius: 6px; padding: 5px 12px; }}
            QPushButton:checked {{ background: #2E9FD6; color: white; border-color: #2E9FD6; }}
            QPushButton:hover {{ border-color: #5CC8F2; }}
            QLineEdit {{ background: {PANEL}; color: {FG}; border: 1px solid #34374A;
                         border-radius: 6px; padding: 5px 8px; }}
            QPlainTextEdit {{ background: #101118; color: {FG}; border: 1px solid #2A2C3B;
                              border-radius: 6px; }}
            QCheckBox {{ color: {DIM}; }}
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        top = QHBoxLayout()
        self._buttons = {}
        for key, label in FILTERS:
            b = QPushButton(label)
            b.setCheckable(True)
            b.setChecked(key == "all")
            b.clicked.connect(lambda _=False, k=key: self.set_filter(k))
            top.addWidget(b)
            self._buttons[key] = b
        self._search = QLineEdit()
        self._search.setPlaceholderText("search…")
        self._search.textChanged.connect(self._on_search)
        top.addWidget(self._search, 1)
        self._pause = QPushButton("Pause")
        self._pause.setCheckable(True)
        self._pause.toggled.connect(self._on_pause)
        top.addWidget(self._pause)
        for label, fn in (("Clear", self.clear), ("Copy", self.copy_all), ("Save…", self.save)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            top.addWidget(b)
        lab = QPushButton("Test Lab")
        lab.clicked.connect(self._open_lab)
        top.addWidget(lab)
        self._on_top = QCheckBox("on top")
        self._on_top.toggled.connect(self._set_on_top)
        top.addWidget(self._on_top)
        root.addLayout(top)

        self._view = QPlainTextEdit()
        self._view.setReadOnly(True)
        self._view.setFont(_mono())
        self._view.setMaximumBlockCount(devlog.MAX_ENTRIES)
        self._view.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        root.addWidget(self._view, 1)

        bottom = QHBoxLayout()
        self._status = QLabel("")
        self._status.setFont(_mono())
        _raw(self._status, f"color: {DIM};")
        bottom.addWidget(self._status, 1)
        bottom.addWidget(QLabel("say as the child:"))
        self._say = QLineEdit()
        self._say.setPlaceholderText("type a sentence and press Enter — Wanees answers it")
        self._say.setMinimumWidth(380)
        self._say.returnPressed.connect(self._send)
        bottom.addWidget(self._say)
        root.addLayout(bottom)

        QShortcut(QKeySequence("Ctrl+F"), self, activated=self._search.setFocus)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.poll)
        self._timer.start(150)
        self._reload()

    # ── data ─────────────────────────────────────────────────────────
    def _visible(self, e):
        if self._filter != "all":
            if self._filter == "warning":
                if e.kind not in ("warning", "qt"):
                    return False
            elif e.kind != self._filter:
                return False
        return not self._needle or self._needle in e.text.lower()

    @staticmethod
    def _html(e):
        label, color = KIND_STYLE.get(e.kind, ("     ", FG))
        stamp = datetime.fromtimestamp(e.t).strftime("%H:%M:%S.") + f"{int(e.t * 1000) % 1000:03d}"
        body = html.escape(e.text).replace("\n", "<br>&nbsp;&nbsp;&nbsp;&nbsp;")
        thread = "" if e.thread == "MainThread" else f" <span style='color:{DIM}'>[{html.escape(e.thread)}]</span>"
        weight = "font-weight:700;" if e.kind == "error" else ""
        return (f"<span style='color:{DIM}'>{stamp}</span> "
                f"<span style='color:{color};{weight}'>{label}</span>{thread} "
                f"<span style='color:{color if e.kind in ('error', 'warning') else FG};{weight}'>{body}</span>")

    def poll(self):
        self._update_status()
        if self._paused:
            return
        new = devlog.since(self._last)
        if not new:
            return
        self._last = new[-1].seq
        bar = self._view.verticalScrollBar()
        at_bottom = bar.value() >= bar.maximum() - 4
        for e in new:
            if self._visible(e):
                self._view.appendHtml(self._html(e))
        if at_bottom:
            self._view.moveCursor(QTextCursor.End)
            bar.setValue(bar.maximum())

    def _reload(self):
        self._view.clear()
        entries = devlog.since(0)
        self._last = entries[-1].seq if entries else 0
        for e in entries:
            if self._visible(e):
                self._view.appendHtml(self._html(e))
        self._view.moveCursor(QTextCursor.End)

    def _update_status(self):
        c = devlog.counts()
        bits = [f"errors {c.get('error', 0)}", f"warnings {c.get('warning', 0) + c.get('qt', 0)}",
                f"steps {c.get('event', 0)}"]
        try:
            from core.robot_state import get_state_machine
            bits.insert(0, f"robot {get_state_machine().state.value}")
        except Exception:
            pass
        eng = self._engine()
        if eng is not None:
            try:
                bits.insert(1, f"voice {eng._auto.state.value}")
            except Exception:
                pass
        self._status.setText("   ·   ".join(bits))

    # ── actions ──────────────────────────────────────────────────────
    def set_filter(self, key):
        self._filter = key
        for k, b in self._buttons.items():
            b.setChecked(k == key)
        self._reload()

    def _on_search(self, text):
        self._needle = text.strip().lower()
        self._reload()

    def _on_pause(self, on):
        self._paused = on
        self._pause.setText("Resume" if on else "Pause")
        if not on:
            self.poll()

    def clear(self):
        devlog.clear()
        self._last = 0
        self._view.clear()

    def copy_all(self):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self._view.toPlainText())

    def save(self):
        default = str(Path.home() / f"wanees_dev_{datetime.now():%Y%m%d_%H%M%S}.log")
        path, _ = QFileDialog.getSaveFileName(self, "Save the log", default, "Log (*.log *.txt)")
        if path:
            lines = []
            for e in devlog.since(0):
                stamp = datetime.fromtimestamp(e.t).strftime("%H:%M:%S")
                lines.append(f"{stamp} {KIND_STYLE.get(e.kind, ('?',))[0]} [{e.thread}] {e.text}")
            Path(path).write_text("\n".join(lines), encoding="utf-8")
            devlog.push("event", f"dev log saved to {path}")

    def _open_lab(self):
        try:
            from ui.test_lab import open_lab
            eng = self._engine()
            import database.db_manager as db
            open_lab(getattr(eng, "child_id", None) or db.get_setting("active_child_id"))
        except Exception as e:
            devlog.push("error", f"Test Lab failed to open: {e}")

    def _set_on_top(self, on):
        self.setWindowFlag(Qt.WindowStaysOnTopHint, on)
        self.show()

    def _engine(self):
        try:
            return self._engine_getter() if self._engine_getter else None
        except Exception:
            return None

    def _send(self):
        text = self._say.text().strip()
        if not text:
            return
        self._say.clear()
        eng = self._engine()
        if eng is None:
            devlog.push("warning", "say-as-child: no conversation engine is running")
            return
        devlog.push("event", f"dev: child says (typed) {text!r}")
        try:
            eng.process_text(text)
        except Exception as e:
            devlog.push("error", f"dev: process_text failed: {e}")


def open_console(engine_getter=None):
    """Show the console (one window for the whole app)."""
    global _window
    if _window is None:
        _window = DevConsole(engine_getter)
    _window.show()
    _window.raise_()
    _window.activateWindow()
    return _window


def is_dev_mode(argv=None) -> bool:
    import os
    import sys
    argv = sys.argv if argv is None else argv
    if "--dev" in argv or os.environ.get("WANEES_DEV") == "1":
        return True
    try:
        import json
        cfg = json.loads((Path(__file__).resolve().parent.parent / "config" /
                          "app_config.json").read_text(encoding="utf-8"))
        return bool(cfg.get("dev_mode", False))
    except Exception:
        return False
