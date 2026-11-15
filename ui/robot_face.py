"""
Wanees — the robot's face.

This widget IS the robot's screen: two eyes, brows and a mouth on a calm
background, scaled to whatever size it is given (the whole display on the
robot). There is no window chrome, no decoration, nothing to learn.

Sensory design (see docs/RESEARCH_REPORT.md — KASPAR's "minimally expressive"
principle and autism UI guidelines):
  * one soft colour family, no flashing, no particles;
  * every change of expression eases over ~0.4 s — never a sudden jump;
  * idle motion is tiny (slow blink, gentle gaze drift) and switches off
    completely with animation_level "off"; "low" keeps only the blink;
  * expressions are few and clearly different from each other.

Expressions: neutral, calm, happy, excited, sad, comfort, confused,
surprised, sleepy, listening, thinking.
"""

import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

# Each expression is a point in a small parameter space; the face eases
# between points, so any expression can turn into any other smoothly.
#   open   eye openness (0 closed .. 1 fully open)
#   smile  eye-smile: lower lid rises (0 .. 1)
#   brow   brow tilt (-1 worried/inner-up .. +1 lifted)
#   mouth  curve (-1 frown .. +1 smile)
#   gape   mouth opening at rest (0 .. 1)
#   gx,gy  gaze offset (-1 .. 1)
_EXPR = {
    "neutral":   dict(open=1.00, smile=0.00, brow=0.00,  mouth=0.15, gape=0.0, gx=0.0,  gy=0.0),
    "calm":      dict(open=0.92, smile=0.15, brow=0.00,  mouth=0.35, gape=0.0, gx=0.0,  gy=0.0),
    "happy":     dict(open=0.95, smile=0.60, brow=0.25,  mouth=0.85, gape=0.0, gx=0.0,  gy=0.0),
    "excited":   dict(open=1.00, smile=0.45, brow=0.55,  mouth=1.00, gape=0.35, gx=0.0, gy=0.0),
    "sad":       dict(open=0.80, smile=0.00, brow=-0.70, mouth=-0.55, gape=0.0, gx=0.0, gy=0.25),
    "comfort":   dict(open=0.85, smile=0.30, brow=-0.35, mouth=0.30, gape=0.0, gx=0.0,  gy=0.05),
    "confused":  dict(open=0.95, smile=0.00, brow=-0.20, mouth=-0.10, gape=0.0, gx=0.35, gy=-0.15),
    "surprised": dict(open=1.00, smile=0.00, brow=0.80,  mouth=0.00, gape=0.55, gx=0.0, gy=0.0),
    "sleepy":    dict(open=0.38, smile=0.10, brow=-0.10, mouth=0.10, gape=0.0, gx=0.0,  gy=0.2),
    "listening": dict(open=1.00, smile=0.10, brow=0.35,  mouth=0.25, gape=0.0, gx=0.0,  gy=0.0),
    "thinking":  dict(open=0.90, smile=0.00, brow=0.15,  mouth=0.05, gape=0.0, gx=0.45, gy=-0.45),
}
# names other layers use -> the face's vocabulary
_ALIASES = {
    "idle": "calm", "joy": "happy", "happiness": "happy", "comforting": "comfort",
    "surprise": "surprised", "questioning": "confused", "tired": "sleepy",
    # Wanees never mirrors a child's distress back at them; he looks caring.
    "sadness": "comfort", "angry": "comfort", "anger": "comfort", "fear": "comfort",
    "scared": "comfort", "disgust": "comfort", "distress": "comfort",
}

BG_TOP, BG_BOTTOM = QColor("#EAF4F6"), QColor("#DDEBF2")     # soft, low-contrast
INK = QColor("#243B53")                                      # eyes / mouth
CHEEK = QColor(255, 170, 160, 70)
ACCENT = QColor("#38B8B0")


def canonical(expr: str) -> str:
    e = (expr or "").strip().lower()
    e = _ALIASES.get(e, e)
    return e if e in _EXPR else "neutral"


class RobotFace(QWidget):
    """Scalable animated face. API: set_expression(), set_speaking(), look_at()."""

    def __init__(self, parent=None, animation_level="normal"):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(220, 160)
        self._expr = "calm"
        self._cur = dict(_EXPR["calm"])
        self._tgt = dict(_EXPR["calm"])
        self._speaking = False
        self._talk = 0.0            # eased 0..1 speaking amount
        self._t = 0.0
        self._blink = 0.0           # 0 open .. 1 closed
        self._blink_dir = 0
        self._next_blink = random.uniform(3.0, 6.0)
        self._look = None           # (gx, gy) override, e.g. toward the child
        self._corner = 0            # rounded corners when used as a small tile
        self._level = "normal"
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.set_animation_level(animation_level)

    # ── public API ───────────────────────────────────────────────────
    def expression(self) -> str:
        return self._expr

    def set_expression(self, expr: str):
        self._expr = canonical(expr)
        self._tgt = dict(_EXPR[self._expr])
        if self._level == "off":            # no animation: change in one calm step
            self._cur = dict(self._tgt)
            self.update()

    def set_speaking(self, speaking: bool, intensity: float = 1.0):
        self._speaking = bool(speaking)
        if self._level == "off":
            self.update()

    def is_speaking(self) -> bool:
        return self._speaking

    def look_at(self, gx=None, gy=None):
        """Point the gaze (-1..1). look_at() with no arguments releases it."""
        self._look = None if gx is None else (max(-1, min(1, gx)), max(-1, min(1, gy or 0)))

    def set_animation_level(self, level: str):
        """off | low | normal — the parent's sensory setting."""
        self._level = level if level in ("off", "low", "normal") else "normal"
        self._timer.start({"off": 250, "low": 50, "normal": 33}[self._level])
        if self._level == "off":
            self._cur = dict(self._tgt)
            self._blink = 0.0
        self.update()

    # ── animation ────────────────────────────────────────────────────
    def _tick(self):
        dt = self._timer.interval() / 1000.0
        self._t += dt
        if self._level == "off":
            # Only the speaking indicator may change, at 4 fps, with no motion.
            self.update()
            return

        ease = min(1.0, dt * 6.5)                       # ~0.4 s to settle
        for k, target in self._tgt.items():
            self._cur[k] += (target - self._cur[k]) * ease
        self._talk += ((1.0 if self._speaking else 0.0) - self._talk) * min(1.0, dt * 9)

        # blink: quick close, slightly slower open
        self._next_blink -= dt
        if self._next_blink <= 0 and self._blink_dir == 0:
            self._blink_dir = 1
        if self._blink_dir == 1:
            self._blink = min(1.0, self._blink + dt * 11)
            if self._blink >= 1.0:
                self._blink_dir = -1
        elif self._blink_dir == -1:
            self._blink = max(0.0, self._blink - dt * 7)
            if self._blink <= 0.0:
                self._blink_dir = 0
                self._next_blink = random.uniform(3.5, 7.0)
        self.update()

    def _gaze(self):
        if self._look is not None:
            return self._look
        gx, gy = self._cur["gx"], self._cur["gy"]
        if self._level == "normal" and not self._speaking:
            gx += math.sin(self._t * 0.35) * 0.10       # slow, small drift
            gy += math.sin(self._t * 0.23 + 1.3) * 0.05
        return gx, gy

    def _mouth_open(self):
        """Mouth opening 0..1 — resting gape plus speech movement."""
        gape = self._cur["gape"]
        if self._level == "off":
            return max(gape, 0.30 if self._speaking else 0.0)
        if self._talk < 0.02:
            return gape
        # Two slow sines read as syllables without flicker (max ~6 Hz).
        syll = 0.5 + 0.5 * math.sin(self._t * 17.0) * math.sin(self._t * 6.1 + 0.7)
        return max(gape, self._talk * (0.18 + 0.52 * syll))

    # ── painting ─────────────────────────────────────────────────────
    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        from PySide6.QtGui import QLinearGradient
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0, BG_TOP)
        grad.setColorAt(1, BG_BOTTOM)
        if self._corner:
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(0, 0, w, h), self._corner, self._corner)
            p.setClipPath(clip)
        p.fillRect(self.rect(), QBrush(grad))

        u = min(w / 16.0, h / 9.5)            # one face unit
        cx, cy = w / 2.0, h / 2.0 - u * 0.2
        c = self._cur
        gx, gy = self._gaze()

        eye_dx, eye_y = u * 3.1, cy - u * 1.1
        eye_w, eye_h = u * 2.0, u * 2.5
        openness = max(0.04, c["open"] * (1.0 - self._blink))

        # cheeks (appear with a smile)
        if c["mouth"] > 0.3:
            col = QColor(CHEEK)
            col.setAlpha(int(CHEEK.alpha() * min(1.0, (c["mouth"] - 0.3) / 0.6)))
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            for side in (-1, 1):
                p.drawEllipse(QPointF(cx + side * u * 4.6, cy + u * 1.0), u * 0.95, u * 0.55)

        for side in (-1, 1):
            ex = cx + side * eye_dx
            self._draw_eye(p, ex, eye_y, eye_w, eye_h, openness, c["smile"], gx, gy, u)
            self._draw_brow(p, ex, eye_y - eye_h * 0.78, eye_w, c["brow"], side, u)

        self._draw_mouth(p, cx, cy + u * 2.35, u, c["mouth"], self._mouth_open())
        self._draw_state_marks(p, cx, cy, u)
        p.end()

    def _draw_eye(self, p, ex, ey, ew, eh, openness, smile, gx, gy, u):
        p.save()
        p.setPen(Qt.NoPen)
        h = eh * openness
        eye = QPainterPath()
        eye.addRoundedRect(QRectF(ex - ew / 2, ey - h / 2, ew, h), ew / 2, min(ew / 2, h / 2))
        if smile > 0.02:                      # lower lid rises -> smiling eyes
            lid = QPainterPath()
            lid_h = h * 0.75 * smile
            lid.addEllipse(QRectF(ex - ew * 0.8, ey + h / 2 - lid_h, ew * 1.6, lid_h * 2.2))
            eye = eye.subtracted(lid)
        p.setBrush(INK)
        p.drawPath(eye)
        if openness > 0.35:                   # soft highlight follows the gaze
            p.setClipPath(eye)
            p.setBrush(QColor(255, 255, 255, 235))
            hx = ex + gx * ew * 0.22 - ew * 0.16
            hy = ey + gy * eh * 0.18 - h * 0.20
            p.drawEllipse(QPointF(hx, hy), ew * 0.17, ew * 0.17)
            p.setBrush(QColor(255, 255, 255, 120))
            p.drawEllipse(QPointF(hx + ew * 0.30, hy + h * 0.30), ew * 0.07, ew * 0.07)
        p.restore()

    def _draw_brow(self, p, ex, by, ew, brow, side, u):
        pen = QPen(INK, max(2.0, u * 0.24), Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen)
        lift = -brow * u * 0.35 if brow > 0 else 0.0
        tilt = -brow * u * 0.45 if brow < 0 else 0.0       # inner end rises when worried
        inner = QPointF(ex - side * ew * 0.42, by + lift - tilt)
        outer = QPointF(ex + side * ew * 0.42, by + lift + tilt * 0.4)
        p.drawLine(inner, outer)

    def _draw_mouth(self, p, mx, my, u, curve, opening):
        half = u * 1.9
        bend = curve * u * 0.95
        left, right = QPointF(mx - half, my - bend * 0.35), QPointF(mx + half, my - bend * 0.35)
        if opening > 0.04:
            path = QPainterPath(left)
            path.quadTo(QPointF(mx, my + bend - opening * u * 0.25), right)
            path.quadTo(QPointF(mx, my + bend + opening * u * 2.3), left)
            p.setPen(Qt.NoPen)
            p.setBrush(INK)
            p.drawPath(path)
        else:
            path = QPainterPath(left)
            path.quadTo(QPointF(mx, my + bend), right)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(INK, max(2.5, u * 0.30), Qt.SolidLine, Qt.RoundCap))
            p.drawPath(path)

    def _draw_state_marks(self, p, cx, cy, u):
        """Small, calm indicators so a child can SEE listening / thinking."""
        p.setPen(Qt.NoPen)
        if self._expr == "listening":
            # two soft arcs beside the face, slowly breathing
            pulse = 0.5 + 0.5 * math.sin(self._t * 2.2) if self._level != "off" else 0.6
            col = QColor(ACCENT)
            col.setAlpha(int(70 + 90 * pulse))
            pen = QPen(col, max(2.0, u * 0.22), Qt.SolidLine, Qt.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            for side in (-1, 1):
                for i in (0, 1):
                    r = u * (0.9 + i * 0.6)
                    rect = QRectF(cx + side * u * 6.6 - r, cy - u * 0.9 - r, 2 * r, 2 * r)
                    start = (-40 if side > 0 else 140) * 16
                    p.drawArc(rect, start, 80 * 16)
        elif self._expr == "thinking":
            for i in range(3):
                phase = (self._t * 1.6 - i * 0.5) if self._level != "off" else i
                a = 90 + int(120 * (0.5 + 0.5 * math.sin(phase)))
                col = QColor(ACCENT)
                col.setAlpha(a)
                p.setBrush(col)
                p.drawEllipse(QPointF(cx + u * (5.2 + i * 0.75), cy - u * (3.2 + i * 0.25)),
                              u * 0.22, u * 0.22)


class CompactRobotFace(RobotFace):
    """The same face as a small fixed-size tile for the tool screens
    (replaces the older holographic head so Wanees looks the same everywhere).
    Signature-compatible with the previous widget: CompactRobotFace(size=140)."""

    def __init__(self, size=180, parent=None):
        try:
            from ui.styles import reduce_motion
            level = "low" if reduce_motion() else "normal"
        except Exception:
            level = "normal"
        super().__init__(parent, animation_level=level)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMinimumSize(0, 0)
        self.setFixedSize(int(size * 1.45), int(size))
        self._corner = max(10, int(size * 0.16))
