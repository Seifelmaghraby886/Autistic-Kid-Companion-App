"""
Wanees page background — calm, still "paper".

Warm cream with two very soft pastel shapes at the edges. Nothing moves:
autistic children can find moving or twinkling backgrounds distracting or
upsetting, so the page is drawn once. (The old animated mesh is gone; the
class name is kept so every screen keeps working.)
"""
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget


def paint_paper(painter, w, h, intensity=0.7):
    """Cream page with a few big, soft pastel dots at the edges (still)."""
    painter.fillRect(0, 0, w, h, QColor("#FFF4DE"))
    painter.setPen(Qt.NoPen)
    for fx, fy, r, col in ((0.97, 0.06, 0.16, "#D8F0FB"), (0.02, 0.96, 0.20, "#DDF5E4"),
                           (0.99, 0.98, 0.12, "#FFE7A3"), (0.03, 0.10, 0.07, "#FBD5E6")):
        c = QColor(col)
        c.setAlphaF(min(1.0, intensity / 0.7))
        painter.setBrush(c)
        rad = r * max(w, h)
        painter.drawEllipse(QPointF(fx * w, fy * h), rad, rad)


class MeshBackground(QWidget):
    """Still page background (kept name for compatibility)."""

    def __init__(self, parent=None, intensity=0.7):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._intensity = intensity

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        paint_paper(p, self.width(), self.height(), self._intensity)
        p.end()
