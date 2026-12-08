"""
Wanees's own drawings: line icons and the Wanees mascot, as SVG.

They are drawn in one style (thick dark outline, round ends) so every screen
looks like it belongs to Wanees, instead of mixing emoji from the system.
`icon_pixmap(name, px)` and `mascot_pixmap(pose, w)` render them for Qt.
"""
from functools import lru_cache

INK = "#23263A"

_P = {   # icon name -> SVG body (viewBox 0 0 48 48, stroked with INK)
    "hand": '<path d="M17 25V12a3 3 0 0 1 6 0v10"/><path d="M23 21V9a3 3 0 0 1 6 0v12"/>'
            '<path d="M29 22V12a3 3 0 0 1 6 0v14"/><path d="M17 22a3 3 0 0 0-6 0v6c0 8 6 14 13 14s11-5 11-12v-4"/>',
    "smile": '<circle cx="24" cy="24" r="18"/><path d="M17 28c2 4 5 6 7 6s5-2 7-6"/><path d="M18 19v2"/><path d="M30 19v2"/>',
    "apple": '<path d="M24 15c-4-4-14-3-14 8 0 9 6 18 11 18 2 0 2-1 3-1s1 1 3 1c5 0 11-9 11-18 0-11-10-12-14-8z"/>'
             '<path d="M24 15c0-4 2-7 6-8"/>',
    "gamepad": '<path d="M15 17h18a9 9 0 0 1 9 9v1a7 7 0 0 1-12 5l-2-2h-8l-2 2a7 7 0 0 1-12-5v-1a9 9 0 0 1 9-9z"/>'
               '<path d="M15 22v7"/><path d="M11.5 25.5h7"/><path d="M31 23h.01"/><path d="M35 27h.01"/>',
    "help": '<circle cx="24" cy="24" r="18"/><circle cx="24" cy="24" r="7"/><path d="M11 11l8 8"/>'
            '<path d="M29 29l8 8"/><path d="M37 11l-8 8"/><path d="M19 29l-8 8"/>',
    "mic": '<path d="M19 11a5 5 0 0 1 10 0v12a5 5 0 0 1-10 0z"/><path d="M13 23a11 11 0 0 0 22 0"/>'
           '<path d="M24 34v6"/><path d="M18 40h12"/>',
    "chat": '<path d="M8 12h32v20H20l-8 7v-7H8z"/><path d="M16 22h.01"/><path d="M24 22h.01"/><path d="M32 22h.01"/>',
    "grid": '<rect x="8" y="8" width="13" height="13" rx="4"/><rect x="27" y="8" width="13" height="13" rx="4"/>'
            '<rect x="8" y="27" width="13" height="13" rx="4"/><rect x="27" y="27" width="13" height="13" rx="4"/>',
    "blocks": '<rect x="6" y="26" width="14" height="14" rx="3"/><rect x="20" y="12" width="14" height="14" rx="3"/>'
              '<rect x="28" y="26" width="14" height="14" rx="3"/>',
    "book": '<path d="M24 14c-4-3-10-4-16-3v26c6-1 12 0 16 3 4-3 10-4 16-3V11c-6-1-12 0-16 3z"/><path d="M24 14v26"/>',
    "people": '<circle cx="17" cy="16" r="6"/><circle cx="32" cy="18" r="5"/><path d="M6 40c0-7 5-12 11-12s11 5 11 12"/>'
              '<path d="M28 30c2-2 4-2 5-2 5 0 9 4 9 10"/>',
    "tv": '<rect x="7" y="13" width="34" height="24" rx="5"/><path d="M18 6l6 7 6-7"/><path d="M20 21l9 4-9 4z"/>',
    "photo": '<rect x="7" y="9" width="34" height="30" rx="5"/><circle cx="17" cy="19" r="3.5"/><path d="M7 34l11-10 9 8 5-4 9 8"/>',
    "camera": '<path d="M9 16h7l3-5h10l3 5h7a2 2 0 0 1 2 2v18a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2V18a2 2 0 0 1 2-2z"/>'
              '<circle cx="24" cy="26" r="7"/>',
    "leaf": '<path d="M10 38C10 20 22 10 40 10c0 18-10 28-28 28"/><path d="M10 38l16-16"/>',
    "sparkle": '<path d="M24 6c2 10 8 16 18 18-10 2-16 8-18 18-2-10-8-16-18-18 10-2 16-8 18-18z"/>',
    "note": '<path d="M18 34V10l20-4v24"/><circle cx="13" cy="34" r="5"/><circle cx="33" cy="30" r="5"/>',
    "thermo": '<path d="M20 28V10a4 4 0 0 1 8 0v18a8 8 0 1 1-8 0z"/><path d="M24 22v12"/>',
    "heart": '<path d="M24 40S8 30 8 18a8 8 0 0 1 16-3 8 8 0 0 1 16 3c0 12-16 22-16 22z"/>',
    "moon": '<path d="M34 30A14 14 0 0 1 18 10a14 14 0 1 0 16 20z"/>',
    "calendar": '<rect x="8" y="11" width="32" height="29" rx="5"/><path d="M8 20h32"/><path d="M16 7v8"/><path d="M32 7v8"/>',
    "daycheck": '<rect x="8" y="11" width="32" height="29" rx="5"/><path d="M8 20h32"/><path d="M16 7v8"/>'
                '<path d="M32 7v8"/><path d="M18 30l4 4 8-8"/>',
    "timer": '<circle cx="24" cy="27" r="15"/><path d="M24 27V19"/><path d="M19 6h10"/>',
    "arrows": '<path d="M10 18h26l-6-6"/><path d="M38 30H12l6 6"/>',
    "notebook": '<rect x="11" y="7" width="27" height="34" rx="4"/><path d="M17 16h14"/><path d="M17 23h14"/><path d="M17 30h8"/>',
    "jar": '<path d="M14 10h20"/><path d="M16 10v4c-4 2-6 5-6 10v10a6 6 0 0 0 6 6h16a6 6 0 0 0 6-6V24c0-5-2-8-6-10v-4"/>'
           '<path d="M24 22l2.5 5 5.5.8-4 3.9 1 5.3-5-2.6-5 2.6 1-5.3-4-3.9 5.5-.8z"/>',
    "palette": '<path d="M24 6a18 18 0 1 0 0 36c3 0 4-2 4-4s-2-3-2-5 2-3 4-3h4a8 8 0 0 0 8-8C42 13 34 6 24 6z"/>'
               '<circle cx="15" cy="22" r="2.5"/><circle cx="21" cy="14" r="2.5"/><circle cx="31" cy="15" r="2.5"/>',
    "cards": '<rect x="6" y="12" width="18" height="26" rx="4"/><rect x="24" y="8" width="18" height="26" rx="4"/>'
             '<path d="M33 17v8"/><path d="M29 21h8"/>',
    "shapes": '<circle cx="15" cy="15" r="8"/><rect x="26" y="7" width="15" height="15" rx="3"/><path d="M24 26l10 16H14z"/>',
    "cat": '<path d="M10 10l8 8"/><path d="M38 10l-8 8"/><path d="M10 10v14a14 14 0 0 0 28 0V10"/>'
           '<path d="M19 26h.01"/><path d="M29 26h.01"/><path d="M22 32l2 2 2-2"/>',
    "count": '<path d="M9 16l4-3v22"/><path d="M20 17a5 5 0 0 1 9 2c0 4-9 10-9 16h10"/><path d="M34 14h8l-5 7a6 6 0 1 1-5 9"/>',
    "opposite": '<path d="M8 24h32"/><path d="M16 16l-8 8 8 8"/><path d="M32 16l8 8-8 8"/>',
    "back": '<path d="M18 12l12 12-12 12"/>',
    "back_ltr": '<path d="M30 12L18 24l12 12"/>',
    "sun": '<circle cx="24" cy="24" r="8"/><path d="M24 6v5"/><path d="M24 37v5"/><path d="M6 24h5"/><path d="M37 24h5"/>',
    "check": '<path d="M10 25l9 9 19-20"/>',
    "star": '<path d="M24 7l5 10.5 11.5 1.6-8.3 8 2 11.4L24 33l-10.2 5.5 2-11.4-8.3-8 11.5-1.6z"/>',
    "cross": '<path d="M13 13l22 22"/><path d="M35 13L13 35"/>',
    "stop": '<path d="M17 6h14l11 11v14L31 42H17L6 31V17z"/><path d="M17 24h14"/>',
}

STAR = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><path d="M24 5l5.6 11.6 12.8 1.8'
        '-9.3 9 2.3 12.7L24 34.1 12.6 40.1l2.3-12.7-9.3-9 12.8-1.8z" fill="{fill}" stroke="#23263A"'
        ' stroke-width="3.5" stroke-linejoin="round"/></svg>')

# emoji used by the app's data -> one of Wanees's icons
EMOJI_ICON = {
    "✋": "hand", "🖐": "hand", "🖐️": "hand", "😊": "smile", "🍎": "apple", "🎮": "gamepad",
    "🆘": "help", "🎙": "mic", "🎙️": "mic", "💬": "chat", "🔤": "grid", "🗨️": "blocks",
    "📖": "book", "🤝": "people", "📺": "tv", "🖼️": "photo", "📷": "camera", "🌿": "leaf",
    "✨": "sparkle", "🎵": "note", "🌡": "thermo", "🧠": "heart", "🌙": "moon", "📅": "calendar",
    "⏱": "timer", "🔄": "arrows", "📔": "notebook", "⭐": "jar", "🎨": "palette", "🗓️": "daycheck",
    "🔷": "shapes", "🐶": "cat", "🐱": "cat", "🔢": "count", "↔️": "opposite", "✅": "check",
    "❌": "cross", "🛑": "stop", "👋": "hand",
}


def icon_svg(name, color=INK, stroke=3.6):
    body = _P.get(name)
    if body is None:
        return None
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" fill="none" stroke="{color}"'
            f' stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')


# ── the mascot ──────────────────────────────────────────────────────
def mascot_svg(pose="wave"):
    """pose: wave (smiling, waving) | laugh (eyes ^^, open mouth) | head (head only)."""
    eyes = ('<ellipse cx="84" cy="100" rx="16" ry="19" fill="#FFFFFF" stroke="#23263A" stroke-width="4"/>'
            '<ellipse cx="136" cy="100" rx="16" ry="19" fill="#FFFFFF" stroke="#23263A" stroke-width="4"/>'
            '<circle cx="86" cy="103" r="9" fill="#2A180C"/><circle cx="138" cy="103" r="9" fill="#2A180C"/>'
            '<circle cx="82" cy="98" r="3.5" fill="#FFFFFF"/><circle cx="134" cy="98" r="3.5" fill="#FFFFFF"/>'
            '<path d="M94 128 Q 110 144 126 128" fill="none" stroke="#23263A" stroke-width="5" stroke-linecap="round"/>')
    if pose == "laugh":
        eyes = ('<path d="M66 106 Q 84 82 102 106" fill="none" stroke="#23263A" stroke-width="7" stroke-linecap="round"/>'
                '<path d="M118 106 Q 136 82 154 106" fill="none" stroke="#23263A" stroke-width="7" stroke-linecap="round"/>'
                '<path d="M88 124 Q 110 128 132 124 Q 128 150 110 150 Q 92 150 88 124 Z" fill="#6E1F3C"'
                ' stroke="#23263A" stroke-width="5"/>')
    head = ('<path d="M110 42 V 18" stroke="#23263A" stroke-width="6" stroke-linecap="round"/>'
            '<circle cx="110" cy="14" r="12" fill="#FFD23F" stroke="#23263A" stroke-width="5"/>'
            '<rect x="8" y="86" width="20" height="42" rx="10" fill="#FF8A7A" stroke="#23263A" stroke-width="5"/>'
            '<rect x="192" y="86" width="20" height="42" rx="10" fill="#FF8A7A" stroke="#23263A" stroke-width="5"/>')
    face = ('<rect x="25" y="40" width="170" height="132" rx="46" fill="#FFFFFF" stroke="#23263A" stroke-width="6"/>'
            '<rect x="42" y="56" width="136" height="100" rx="32" fill="#5CC8F2" stroke="#23263A" stroke-width="5"/>'
            + eyes +
            '<ellipse cx="64" cy="130" rx="9" ry="5" fill="#FF8FB8"/><ellipse cx="156" cy="130" rx="9" ry="5" fill="#FF8FB8"/>')
    if pose == "head":
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 220 180">{head}{face}</svg>'
    body = ('<path d="M62 188 Q 30 172 26 142" fill="none" stroke="#23263A" stroke-width="8" stroke-linecap="round"/>'
            '<circle cx="24" cy="136" r="11" fill="#FFFFFF" stroke="#23263A" stroke-width="5"/>'
            '<path d="M158 192 Q 182 206 186 222" fill="none" stroke="#23263A" stroke-width="8" stroke-linecap="round"/>'
            '<circle cx="186" cy="226" r="11" fill="#FFFFFF" stroke="#23263A" stroke-width="5"/>'
            '<rect x="62" y="168" width="96" height="60" rx="26" fill="#FFD23F" stroke="#23263A" stroke-width="6"/>'
            '<path d="M110 212 l-12-11 a7 7 0 0 1 12-8 a7 7 0 0 1 12 8 z" fill="#FF7C9C" stroke="#23263A" stroke-width="3"/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 220 240">{head}{body}{face}</svg>'


def _render(svg: str, w: int, h: int):
    from PySide6.QtCore import QByteArray, Qt
    from PySide6.QtGui import QPainter, QPixmap
    from PySide6.QtSvg import QSvgRenderer
    from PySide6.QtWidgets import QApplication
    ratio = 1.0
    app = QApplication.instance()
    if app is not None and app.primaryScreen() is not None:
        ratio = app.primaryScreen().devicePixelRatio()
    pm = QPixmap(int(w * ratio), int(h * ratio))
    pm.fill(Qt.transparent)
    r = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    r.render(p)
    p.end()
    pm.setDevicePixelRatio(ratio)
    return pm


@lru_cache(maxsize=256)
def icon_pixmap(name, px=52, color=INK):
    svg = icon_svg(name, color)
    return _render(svg, px, px) if svg else None


@lru_cache(maxsize=16)
def star_pixmap(px=34, filled=True):
    return _render(STAR.replace("{fill}", "#FFD23F" if filled else "#FFFFFF"), px, px)


@lru_cache(maxsize=16)
def mascot_pixmap(pose="wave", w=200):
    h = int(w * (180 / 220 if pose == "head" else 240 / 220))
    return _render(mascot_svg(pose), w, h)


def icon_for(emoji_or_name):
    """Icon name for an emoji or a name, or None (then the emoji is shown)."""
    if emoji_or_name in _P:
        return emoji_or_name
    return EMOJI_ICON.get((emoji_or_name or "").strip())
