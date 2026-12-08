"""
Wanees — the robot's face.

This widget IS the robot's screen: a bright sky-blue screen with two big,
glossy cartoon eyes (real-looking brown irises, pupils and sparkles), thick
eyebrows, rosy cheeks and a mouth that talks. Little extras show what
Wanees is doing: sound waves while listening, thought bubbles while
thinking, "Z z" when sleepy, a tear when he is sad with the child, ^^ eyes
when he laughs.

Sensory design (autism): no flashing, nothing sudden — every expression
eases over ~0.4 s; idle motion is tiny (slow blink, gentle gaze drift) and
switches off with animation_level "off"; "low" keeps only the blink.

Expressions: neutral, calm, happy, excited, laughing, sad, comfort,
confused, surprised, sleepy, listening, thinking.

Drawing is done in a fixed 1280 x 560 "design space" and scaled to the
widget, so it matches the design canvas exactly.
"""

import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (QBrush, QColor, QFont, QPainter, QPainterPath, QPen,
                           QRadialGradient)
from PySide6.QtWidgets import QSizePolicy, QWidget

# Each expression is a point in a small parameter space; the face eases
# between points, so any expression can turn into any other smoothly.
#   open   upper-lid openness (0 closed .. 1 fully open)
#   smile  lower lid rises into a smiling eye (0 .. 1)
#   brow   eyebrows (-1 worried .. +1 raised high)
#   mouth  curve (-1 frown .. +1 big smile)
#   gape   mouth opening at rest (0 .. 1)
#   gx,gy  gaze (-1 .. 1)
#   big    eye size, iris  iris radius (design px)
_EXPR = {
    "neutral":   dict(open=1.00, smile=0.00, brow=0.10, mouth=0.25, gape=0.0,  gx=0.0,  gy=0.05, big=1.00, iris=70),
    "calm":      dict(open=0.90, smile=0.32, brow=0.12, mouth=0.50, gape=0.0,  gx=0.0,  gy=0.06, big=1.00, iris=69),
    "happy":     dict(open=1.00, smile=0.60, brow=0.25, mouth=0.85, gape=0.0,  gx=0.0,  gy=0.08, big=1.00, iris=70),
    "excited":   dict(open=1.00, smile=0.00, brow=0.55, mouth=1.00, gape=0.50, gx=0.0,  gy=-0.05, big=1.08, iris=72),
    "laughing":  dict(open=1.00, smile=0.00, brow=0.55, mouth=1.00, gape=0.55, gx=0.0,  gy=0.0,  big=1.00, iris=70),
    "sad":       dict(open=0.82, smile=0.00, brow=-0.70, mouth=-0.55, gape=0.0, gx=0.0,  gy=0.30, big=1.00, iris=68),
    "comfort":   dict(open=0.80, smile=0.30, brow=-0.30, mouth=0.40, gape=0.0,  gx=0.0,  gy=0.12, big=1.00, iris=70),
    "confused":  dict(open=1.00, smile=0.00, brow=-0.15, mouth=-0.05, gape=0.0, gx=0.30, gy=-0.10, big=1.00, iris=68),
    "surprised": dict(open=1.00, smile=0.00, brow=0.85, mouth=0.00, gape=0.60, gx=0.0,  gy=0.0,  big=1.12, iris=54),
    "sleepy":    dict(open=0.32, smile=0.00, brow=0.00, mouth=0.10, gape=0.25, gx=0.0,  gy=0.25, big=1.00, iris=66),
    "listening": dict(open=1.00, smile=0.10, brow=0.30, mouth=0.35, gape=0.0,  gx=0.0,  gy=0.0,  big=1.04, iris=70),
    "thinking":  dict(open=1.00, smile=0.00, brow=0.20, mouth=0.10, gape=0.0,  gx=0.45, gy=-0.45, big=1.00, iris=66),
}
# names other layers use -> the face's vocabulary
_ALIASES = {
    "idle": "calm", "joy": "happy", "happiness": "happy", "comforting": "comfort",
    "surprise": "surprised", "questioning": "confused", "tired": "sleepy",
    "laugh": "laughing", "funny": "laughing",
    # Wanees never mirrors a child's distress back at them; he looks caring.
    "sadness": "comfort", "angry": "comfort", "anger": "comfort", "fear": "comfort",
    "scared": "comfort", "disgust": "comfort", "distress": "comfort",
}

INK = QColor("#23263A")
SKY_HI, SKY_MID, SKY_EDGE = QColor("#A8E7FF"), QColor("#5CC8F2"), QColor("#2E9DD6")
IRIS_IN, IRIS_MID, IRIS_OUT, IRIS_RIM = (QColor("#D99A55"), QColor("#9A5E2C"),
                                         QColor("#4A2C17"), QColor("#2A180C"))
PUPIL = QColor("#140C08")
CHEEK = QColor("#FF8FB8")
MOUTH_IN = QColor("#6E1F3C")
TONGUE = QColor("#FF7C9C")
TEAR = QColor("#CDEFFF")
ACCENT = QColor("#FFFFFF")

W, H = 1280.0, 560.0              # design space
EYES = (455.0, 825.0)
EYE_Y = 255.0
EYE_RX, EYE_RY = 118.0, 132.0


def canonical(expr: str) -> str:
    e = (expr or "").strip().lower()
    e = _ALIASES.get(e, e)
    return e if e in _EXPR else "neutral"


def _pen(width, color=INK):
    return QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)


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
        self.bottom_reserve = 0     # px kept free at the bottom (caption bubble)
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
            self.update()
            return
        ease = min(1.0, dt * 6.5)                       # ~0.4 s to settle
        for k, target in self._tgt.items():
            self._cur[k] += (target - self._cur[k]) * ease
        self._talk += ((1.0 if self._speaking else 0.0) - self._talk) * min(1.0, dt * 9)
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
        syll = 0.5 + 0.5 * math.sin(self._t * 17.0) * math.sin(self._t * 6.1 + 0.7)
        return max(gape, self._talk * (0.18 + 0.48 * syll))

    # ── painting ─────────────────────────────────────────────────────
    def _sky(self):
        g = QRadialGradient(QPointF(640, 230), 780)
        g.setColorAt(0.0, SKY_HI)
        g.setColorAt(0.5, SKY_MID)
        g.setColorAt(1.0, SKY_EDGE)
        return QBrush(g)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        if self._corner:
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(0, 0, w, h), self._corner, self._corner)
            p.setClipPath(clip)
        fh = max(1.0, h - self.bottom_reserve)
        k = min(w / W, fh / H)
        p.translate((w - W * k) / 2.0, (fh - H * k) / 2.0)
        p.scale(k, k)
        sky = self._sky()
        p.fillRect(QRectF(-4000, -4000, 9280, 8560), sky)   # whole widget, in design space

        c = self._cur
        gx, gy = self._gaze()
        openness = max(0.0, c["open"] * (1.0 - self._blink))
        laughing = self._expr == "laughing"
        for i, cx in enumerate(EYES):
            side = -1 if i == 0 else 1
            if laughing:
                path = QPainterPath(QPointF(cx - 92, EYE_Y + 24))
                path.quadTo(QPointF(cx, EYE_Y - 72), QPointF(cx + 92, EYE_Y + 24))
                p.setBrush(Qt.NoBrush)
                p.setPen(_pen(16))
                p.drawPath(path)
            else:
                self._draw_eye(p, cx, side, openness, c, gx, gy, sky)
            self._draw_brow(p, cx, side, c["brow"])

        cheek = QColor(CHEEK)
        cheek.setAlphaF(max(0.0, min(0.9, 0.30 + 0.55 * max(0.0, c["mouth"]))))
        p.setPen(Qt.NoPen)
        p.setBrush(cheek)
        for x in (318, 962):
            p.drawEllipse(QPointF(x, 410), 74, 42)

        self._draw_mouth(p, c["mouth"], self._mouth_open())
        # the screen's glass: a soft gloss + a few twinkles (still), over everything
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 40))
        p.drawEllipse(QPointF(380, 60), 460, 120)
        p.setBrush(QColor(255, 255, 255, 170))
        for x, y, r in ((120, 90, 7), (1170, 470, 9), (1200, 120, 5), (90, 430, 5)):
            p.drawEllipse(QPointF(x, y), r, r)
        self._draw_state_marks(p)
        p.end()

    def _draw_eye(self, p, cx, side, openness, c, gx, gy, sky):
        s = c["big"]
        rx, ry = EYE_RX * s, EYE_RY * s
        cy = EYE_Y
        eye = QPainterPath()
        eye.addEllipse(QPointF(cx, cy), rx, ry)
        g = QRadialGradient(QPointF(cx - rx * 0.1, cy - ry * 0.2), rx * 1.3)
        g.setColorAt(0.0, QColor("#FFFFFF"))
        g.setColorAt(0.8, QColor("#F4F8FC"))
        g.setColorAt(1.0, QColor("#D9E6F2"))
        p.setPen(_pen(9))
        p.setBrush(QBrush(g))
        p.drawPath(eye)
        # iris + pupil + sparkles, clipped to the eye
        p.save()
        p.setClipPath(eye)
        p.setPen(Qt.NoPen)
        ir = c["iris"] * s
        ix, iy = cx + gx * 40 * s, cy + gy * 44 * s + 6
        ig = QRadialGradient(QPointF(ix, iy), ir)
        ig.setColorAt(0.0, IRIS_IN)
        ig.setColorAt(0.45, IRIS_MID)
        ig.setColorAt(0.85, IRIS_OUT)
        ig.setColorAt(1.0, IRIS_RIM)
        p.setBrush(QBrush(ig))
        p.drawEllipse(QPointF(ix, iy), ir, ir)
        p.setPen(QPen(QColor(255, 220, 170, 50), 2.2))
        for n in range(14):
            a = n * math.pi / 7
            p.drawLine(QPointF(ix + math.cos(a) * ir * 0.55, iy + math.sin(a) * ir * 0.55),
                       QPointF(ix + math.cos(a) * ir * 0.86, iy + math.sin(a) * ir * 0.86))
        p.setPen(Qt.NoPen)
        pr = ir * (0.48 + 0.05 * max(0.0, c["mouth"]))
        p.setBrush(PUPIL)
        p.drawEllipse(QPointF(ix, iy), pr, pr)
        p.setBrush(QColor(255, 255, 255, 245))
        p.drawEllipse(QPointF(ix - ir * 0.37, iy - ir * 0.40), 22 * s, 22 * s)
        p.setBrush(QColor(255, 255, 255, 220))
        p.drawEllipse(QPointF(ix + ir * 0.37, iy + ir * 0.37), 9 * s, 9 * s)
        if self._expr == "excited":
            sx, sy, r = ix - ir * 0.42, iy - ir * 0.48, 26 * s
            star = QPainterPath(QPointF(sx, sy - r))
            star.quadTo(QPointF(sx, sy), QPointF(sx + r, sy))
            star.quadTo(QPointF(sx, sy), QPointF(sx, sy + r))
            star.quadTo(QPointF(sx, sy), QPointF(sx - r, sy))
            star.quadTo(QPointF(sx, sy), QPointF(sx, sy - r))
            p.setBrush(QColor("#FFFFFF"))
            p.drawPath(star)
        p.restore()

        # eyelids, filled with the screen colour so they read as lids
        sad = max(0.0, -c["brow"]) if c["brow"] < -0.2 else 0.0
        e = cy - 170 + (1.0 - openness) * 300
        lids = QPainterPath()
        edge_line = None
        if openness < 0.97 or sad > 0:
            ox, inx = cx + side * 150, cx - side * 150
            e_out, e_in = e + sad * 120, e
            mid = (e_out + e_in) / 2 + 38 * (1 - sad)
            lid = QPainterPath(QPointF(inx, cy - 200))
            lid.lineTo(QPointF(ox, cy - 200))
            lid.lineTo(QPointF(ox, e_out))
            lid.quadTo(QPointF(cx, mid), QPointF(inx, e_in))
            lid.closeSubpath()
            lids = lids.united(lid)
            edge_line = QPainterPath(QPointF(ox, e_out))
            edge_line.quadTo(QPointF(cx, mid), QPointF(inx, e_in))
        t = max(0.0, min(1.0, c["smile"] / 0.6))
        smile_line = None
        if t > 0.03:
            ey = cy + 200 - 138 * t
            low = QPainterPath(QPointF(cx - 150, ey))
            low.quadTo(QPointF(cx, ey - 76 * t), QPointF(cx + 150, ey))
            low.lineTo(QPointF(cx + 150, cy + 220))
            low.lineTo(QPointF(cx - 150, cy + 220))
            low.closeSubpath()
            lids = lids.united(low)
            smile_line = QPainterPath(QPointF(cx - 150, ey))
            smile_line.quadTo(QPointF(cx, ey - 76 * t), QPointF(cx + 150, ey))
        if not lids.isEmpty():
            outer = QPainterPath()
            outer.addEllipse(QPointF(cx, cy), rx + 8, ry + 8)
            p.setPen(Qt.NoPen)
            p.setBrush(sky)
            p.drawPath(lids.intersected(outer))
            p.save()
            p.setClipPath(outer)
            p.setBrush(Qt.NoBrush)
            p.setPen(_pen(9))
            if edge_line is not None:
                p.drawPath(edge_line)
            if smile_line is not None:
                p.drawPath(smile_line)
            p.restore()

    def _draw_brow(self, p, cx, side, b):
        by = EYE_Y - 178
        if self._expr == "thinking" and side > 0:
            b = 0.75                                     # one brow up: "hmm"
        if b >= 0:
            y_end = by + 20 - b * 75
            ctrl = y_end - 16 - b * 30
            a, z = QPointF(cx - 80, y_end), QPointF(cx + 80, y_end)
        else:
            m = -b
            a = QPointF(cx + side * 80, by + 20 + m * 14)        # outer end low
            z = QPointF(cx - side * 80, by + 20 - m * 62)        # inner end high
            ctrl = by + 6
        path = QPainterPath(a)
        path.quadTo(QPointF(cx, ctrl), z)
        p.setBrush(Qt.NoBrush)
        p.setPen(_pen(17))
        p.drawPath(path)

    def _draw_mouth(self, p, curve, opening):
        if opening > 0.05 and curve >= 0.5:              # big open smile, tongue, teeth
            bot = 398 + 200 * min(1.0, opening * 1.6)
            path = QPainterPath(QPointF(548, 398))
            path.quadTo(QPointF(640, 392), QPointF(732, 398))
            path.quadTo(QPointF(728, bot - 8), QPointF(640, bot))
            path.quadTo(QPointF(552, bot - 8), QPointF(548, 398))
            p.setPen(_pen(10))
            p.setBrush(MOUTH_IN)
            p.drawPath(path)
            p.save()
            p.setClipPath(path)
            p.setPen(Qt.NoPen)
            p.setBrush(TONGUE)
            p.drawEllipse(QPointF(640, bot - 6), 56, max(10.0, (bot - 398) * 0.45))
            p.setBrush(QColor("#FFFFFF"))
            p.drawRoundedRect(QRectF(584, 396, 112, 22), 8, 8)
            p.restore()
        elif opening > 0.05:                              # round "o" (talking, surprised)
            rx, ry = 18 + 26 * opening, 20 + 34 * opening
            p.setPen(_pen(10))
            p.setBrush(MOUTH_IN)
            p.drawEllipse(QPointF(640, 442), rx, ry)
        else:
            hw = 50 + 32 * max(0.0, curve)
            y_end = 430 - 20 * curve
            ctrl = y_end + 80 * curve
            if self._expr == "thinking":
                path = QPainterPath(QPointF(602, 442))
                path.quadTo(QPointF(652, 448), QPointF(690, 424))
            else:
                path = QPainterPath(QPointF(640 - hw, y_end))
                path.quadTo(QPointF(640, ctrl), QPointF(640 + hw, y_end))
            p.setBrush(Qt.NoBrush)
            p.setPen(_pen(16))
            p.drawPath(path)

    def _draw_state_marks(self, p):
        """Calm extras so a child can SEE what Wanees is doing."""
        e = self._expr
        slow = self._level != "off"
        if e == "listening":
            pulse = (0.5 + 0.5 * math.sin(self._t * 2.2)) if slow else 0.7
            col = QColor(255, 255, 255, int(150 + 100 * pulse))
            p.setBrush(Qt.NoBrush)
            p.setPen(_pen(13, col))
            for sgn, x0 in ((1, 1062), (-1, 218)):
                for dx, top, bot, bulge in ((0, 205, 305, 38), (42, 172, 338, 60)):
                    x = x0 + sgn * dx
                    path = QPainterPath(QPointF(x, top))
                    path.quadTo(QPointF(x + sgn * bulge, (top + bot) / 2), QPointF(x, bot))
                    p.drawPath(path)
        elif e == "thinking":
            p.setPen(_pen(6))
            for i, (x, y, r) in enumerate(((1032, 150, 14), (1078, 108, 20), (1140, 60, 28))):
                a = 1.0 if not slow else 0.6 + 0.4 * (0.5 + 0.5 * math.sin(self._t * 1.6 - i * 0.6))
                p.setBrush(QColor(255, 255, 255, int(255 * a)))
                p.drawEllipse(QPointF(x, y), r, r)
        elif e == "sleepy":
            f = QFont(self.font())
            f.setBold(True)
            for txt, x, y, size, sw in (("Z", 1010, 150, 70, 5), ("z", 1080, 96, 52, 4),
                                        ("z", 1130, 58, 38, 3)):
                f.setPixelSize(size)
                path = QPainterPath()
                path.addText(QPointF(x, y), f, txt)
                p.setPen(_pen(sw))
                p.setBrush(QColor("#FFFFFF"))
                p.drawPath(path)
        elif e == "sad":
            drop = QPainterPath(QPointF(374, 338))
            drop.quadTo(QPointF(352, 376), QPointF(374, 390))
            drop.quadTo(QPointF(396, 376), QPointF(374, 338))
            p.setPen(_pen(6))
            p.setBrush(TEAR)
            p.drawPath(drop)


class CompactRobotFace(RobotFace):
    """The same face as a small fixed-size tile for the tool screens.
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
        self.setFixedSize(int(size * 1.6), int(size * 0.7))
        self._corner = max(10, int(size * 0.16))
