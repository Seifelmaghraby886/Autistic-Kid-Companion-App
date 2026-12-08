"""Grown-ups → Colours & text: the parent changes Wanees's colours and text size.

Every change is shown at once on all screens and saved; "Reset to default"
brings back the original look. The rules live in ui.theme.
"""
from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QColorDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QPushButton, QVBoxLayout, QWidget)

from ui import theme
from ui.styles import COLORS


def _raw_style(widget, css):
    """Style a colour sample exactly as given (the theme must not repaint it)."""
    from PySide6.QtWidgets import QWidget as _W
    orig = getattr(_W, "_wanees_orig", None)
    (orig[0] if orig else _W.setStyleSheet)(widget, css)


def _section(text):
    lbl = QLabel(text.upper())
    lbl.setStyleSheet(f"font-size: 11px; font-weight: 800; letter-spacing: 2px;"
                      f" color: {COLORS['teal_deep']}; padding-top: 12px;")
    return lbl


class LookSettings(QWidget):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._theme, self._scale = theme.current() if theme._state["installed"] \
            else theme.saved_settings()
        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        intro = QLabel("Choose how Wanees looks. Changes show at once on every screen "
                       "and are saved. Calm, soft colours are usually easiest for children.")
        intro.setWordWrap(True)
        intro.setStyleSheet(f"font-size: 13px; color: {COLORS['text_light']};")
        lay.addWidget(intro)

        # text size
        lay.addWidget(_section("Text size"))
        row = QHBoxLayout()
        self._size_btns = {}
        for label, value in theme.SCALES:
            b = QPushButton(label)
            b.setCheckable(True)
            b.setMinimumHeight(44)
            b.clicked.connect(lambda _=False, v=value: self.set_scale(v))
            row.addWidget(b)
            self._size_btns[value] = b
        row.addStretch()
        lay.addLayout(row)

        # presets
        lay.addWidget(_section("Ready-made colours"))
        grid = QGridLayout()
        grid.setSpacing(10)
        for i, (name, colours) in enumerate(theme.PRESETS.items()):
            grid.addWidget(self._preset_button(name, colours), i // 3, i % 3)
        lay.addLayout(grid)

        # custom colours
        lay.addWidget(_section("Your own colours"))
        cgrid = QGridLayout()
        cgrid.setHorizontalSpacing(14)
        self._swatches = {}
        for i, (role, (label, _default)) in enumerate(theme.ROLES.items()):
            name = QLabel(label)
            name.setStyleSheet(f"font-size: 14px; color: {COLORS['text']};")
            sw = QPushButton()
            sw.setFixedSize(96, 38)
            sw.clicked.connect(lambda _=False, r=role: self.pick(r))
            cgrid.addWidget(name, i // 2, (i % 2) * 2)
            cgrid.addWidget(sw, i // 2, (i % 2) * 2 + 1)
            self._swatches[role] = sw
        lay.addLayout(cgrid)

        # preview
        lay.addWidget(_section("Preview"))
        card = QFrame()
        card.setStyleSheet(f"QFrame {{ background: {COLORS['bg']}; border: 2px solid"
                           f" {COLORS['border']}; border-radius: 16px; }}")
        cl = QVBoxLayout(card)
        t = QLabel("Hello! I'm Wanees.")
        t.setStyleSheet(f"font-size: 30px; font-weight: 800; color: {COLORS['teal_deep']};"
                        " border: none;")
        s = QLabel("This is how text looks on Wanees's screens.")
        s.setStyleSheet(f"font-size: 14px; color: {COLORS['text']}; border: none;")
        b = QPushButton("A button")
        b.setStyleSheet(f"QPushButton {{ background: {COLORS['teal']}; color: white; border: none;"
                        f" border-radius: 12px; padding: 8px 22px; font-size: 14px;"
                        f" font-weight: 700; }}")
        cl.addWidget(t)
        cl.addWidget(s)
        cl.addWidget(b)
        lay.addWidget(card)

        bottom = QHBoxLayout()
        self.status = QLabel("")
        self.status.setStyleSheet(f"color: {COLORS['teal_deep']}; font-weight: 700;")
        reset = QPushButton("↺  Reset to default")
        reset.setMinimumHeight(44)
        reset.setStyleSheet(f"QPushButton {{ background: white; color: {COLORS['text']};"
                            f" border: 2px solid {COLORS['danger']}; border-radius: 12px;"
                            " padding: 6px 20px; font-size: 14px; font-weight: 700; }")
        reset.clicked.connect(self.reset)
        bottom.addWidget(self.status, 1)
        bottom.addWidget(reset)
        lay.addLayout(bottom)
        lay.addStretch()
        self._refresh_controls()

    def _preset_button(self, name, colours):
        b = QPushButton()
        b.setMinimumHeight(64)
        inner = QHBoxLayout(b)
        inner.setContentsMargins(12, 6, 12, 6)
        lbl = QLabel(name)
        _raw_style(lbl, f"font-size: {round(14 * self._scale)}px; font-weight: 700;"
                        f" color: {colours['text']}; background: transparent;")
        inner.addWidget(lbl)
        inner.addStretch()
        for role in ("primary", "secondary", "accent", "soft"):
            dot = QLabel()
            dot.setFixedSize(18, 18)
            _raw_style(dot, f"background: {colours[role]}; border-radius: 9px;")
            inner.addWidget(dot)
        _raw_style(b, f"QPushButton {{ background: {colours['background']};"
                      f" border: 2px solid {colours['primary']}; border-radius: 14px; }}")
        b.clicked.connect(lambda _=False, c=colours: self.set_theme(c))
        return b

    def _refresh_controls(self):
        full = {**theme.DEFAULTS, **self._theme}
        for role, sw in self._swatches.items():
            _raw_style(sw, f"QPushButton {{ background: {full[role]}; border: 2px solid #888;"
                           " border-radius: 10px; }}")
            sw.setToolTip(full[role])
        for value, b in self._size_btns.items():
            on = abs(value - self._scale) < 0.01
            b.setChecked(on)
            b.setStyleSheet(
                f"QPushButton {{ background: {COLORS['teal'] if on else 'white'};"
                f" color: {'white' if on else COLORS['text']};"
                f" border: 2px solid {COLORS['teal']}; border-radius: 12px;"
                " padding: 6px 18px; font-size: 14px; font-weight: 700; }")

    def _commit(self, message):
        theme.apply(self._theme, self._scale)
        ok = theme.save_settings(self._theme, self._scale)
        self._refresh_controls()
        self.status.setText(message if ok else "Could not save — check the config folder.")
        self.changed.emit()

    # ── actions (also used by tests) ────────────────────────────────
    def set_scale(self, value):
        self._scale = float(value)
        self._commit("Text size saved ✓")

    def set_theme(self, colours):
        self._theme = theme.clean_theme(
            {k: v for k, v in colours.items() if v.upper() != theme.DEFAULTS[k].upper()})
        self._commit("Colours saved ✓")

    def set_colour(self, role, hex_colour):
        new = dict(self._theme)
        new[role] = hex_colour
        self.set_theme({**theme.DEFAULTS, **new})

    def pick(self, role):
        start = QColor({**theme.DEFAULTS, **self._theme}[role])
        c = QColorDialog.getColor(start, self, theme.ROLES[role][0])
        if c.isValid():
            self.set_colour(role, c.name().upper())

    def reset(self):
        self._theme, self._scale = {}, theme.DEFAULT_SCALE
        theme.apply({}, self._scale)
        theme.reset_settings()
        self._refresh_controls()
        self.status.setText("Back to the original look ✓")
        self.changed.emit()
