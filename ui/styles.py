"""
Wanees design system — "sticker playground".

Bright, friendly colours, thick dark outlines and chunky shadows, like
cartoon stickers; one rounded font; Wanees the robot as the mascot. Still
made for autistic children: nothing moves on its own, every colour keeps one
meaning everywhere, and a calm colour set is one switch away (ui.theme).
"""

INK = "#23263A"

COLORS = {
    # Paper and surfaces
    "bg":           "#FFF4DE",     # warm cream page
    "bg_dark":      "#23263A",
    "bg_deeper":    "#1A1C2B",
    "bg_navy":      "#30344C",
    "card":         "#FFFFFF",
    "card_dark":    "rgba(35,38,58,0.92)",
    # Primary (sky) and secondary (deep sky)
    "teal":         "#2E9FD6",
    "teal_deep":    "#1E7FB0",
    "teal_glow":    "#9BDDF7",
    # Playful accents
    "neon_cyan":    "#5CC8F2",     # sky
    "neon_purple":  "#B49CFF",     # grape
    "neon_pink":    "#FF8FB8",     # bubblegum
    "neon_lime":    "#7EE0A1",     # mint
    "sun":          "#FFD23F",
    "coral":        "#FF8A7A",
    "leaf":         "#7EE0A1",
    "sky":          "#5CC8F2",
    "lilac":        "#B49CFF",
    "orange":       "#FFA45C",
    # Soft tones
    "lavender":     "#E6DEFF",
    "lavender_mid": "#9B82F0",
    "cream":        "#FFF4DE",
    "peach":        "#FFD9D2",
    # Text
    "text":         INK,
    "text_light":   "#5A5E78",
    "text_white":   "#FFFFFF",
    "text_dim":     "#8C8FA6",
    # Status
    "success":      "#4CC47A",
    "warning":      "#FFB020",
    "danger":       "#FF6B6B",
    # Borders
    "border":       INK,
    "border_focus": "#2E9FD6",
    "border_neon":  "rgba(92,200,242,0.6)",
    # Effects
    "shadow":       INK,
    "overlay":      "rgba(35,38,58,0.55)",
    "holo_1":       "#5CC8F2",
    "holo_2":       "#B49CFF",
    "holo_3":       "#9BDDF7",
}

# Child tiles: name -> (light face, strong colour)
TILE = {
    "sky":   ("#C9EDFC", "#5CC8F2"),
    "sun":   ("#FFF0B8", "#FFD23F"),
    "mint":  ("#D3F4DE", "#7EE0A1"),
    "coral": ("#FFD9D2", "#FF8A7A"),
    "lilac": ("#E6DEFF", "#B49CFF"),
    "sea":   ("#D9F1EC", "#5FD0BE"),
    "pink":  ("#FBD5E6", "#FF8FB8"),
    "sand":  ("#FFE2C4", "#FFA45C"),
}
TILE_ORDER = ["sky", "sun", "mint", "coral", "lilac", "sea", "pink", "sand"]
# text colour that reads on each light face
TILE_TEXT = {"sky": "#2E6E8E", "sun": "#8A6410", "mint": "#2F7A4C", "coral": "#A8483A",
             "lilac": "#5B44B5", "sea": "#24756A", "pink": "#A33E68", "sand": "#94551E"}

FONT_FAMILIES = ["Baloo Bhaijaan 2", "Nunito", "Segoe UI", "Noto Sans Arabic", "Arial"]
FONT_CSS = ", ".join(f"'{f}'" for f in FONT_FAMILIES) + ", sans-serif"


def load_fonts():
    """Register the rounded fonts shipped in assets/fonts (if any)."""
    try:
        from pathlib import Path
        from PySide6.QtGui import QFontDatabase
        folder = Path(__file__).resolve().parent.parent / "assets" / "fonts"
        for f in list(folder.glob("*.ttf")) + list(folder.glob("*.otf")):
            QFontDatabase.addApplicationFont(str(f))
    except Exception:
        pass


def app_font(point_size=11):
    """The app's font: the first installed family of FONT_FAMILIES."""
    from PySide6.QtGui import QFont, QFontDatabase
    load_fonts()
    have = set(QFontDatabase.families())
    family = next((f for f in FONT_FAMILIES if f in have), "Segoe UI")
    font = QFont(family, point_size)
    font.setStyleStrategy(QFont.PreferAntialias)
    return font


def tile_colors(i_or_name):
    """(light face, strong colour) for a child tile by index or name."""
    if isinstance(i_or_name, int):
        i_or_name = TILE_ORDER[i_or_name % len(TILE_ORDER)]
    return TILE.get(i_or_name, TILE["sky"])


MAIN_STYLE = f"""
QWidget {{
    font-family: {FONT_CSS};
    color: {INK};
    background: transparent;
}}

QMainWindow, QDialog {{
    background: {COLORS['bg']};
}}

QPushButton {{
    background: {COLORS['sun']};
    color: {INK};
    border: 3px solid {INK};
    border-bottom: 7px solid {INK};
    border-radius: 18px;
    padding: 10px 26px;
    font-size: 16px;
    font-weight: 800;
}}

QPushButton:hover {{ background: #FFDC66; }}

QPushButton:pressed {{
    background: #F2C21F;
    border-bottom: 3px solid {INK};
    padding-top: 14px;
}}

QPushButton:disabled {{
    background: #ECE5D6;
    color: #8C8FA6;
    border-color: #B9B4A8;
}}

QLineEdit, QTextEdit, QPlainTextEdit {{
    background: white;
    border: 3px solid {INK};
    border-radius: 16px;
    padding: 9px 16px;
    font-size: 16px;
    color: {INK};
    selection-background-color: {COLORS['teal_glow']};
    selection-color: {INK};
}}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border-color: {COLORS['teal']};
}}

QComboBox {{
    background: white;
    border: 3px solid {INK};
    border-radius: 14px;
    padding: 7px 14px;
    font-size: 15px;
    font-weight: 700;
    color: {INK};
    min-width: 140px;
}}

QComboBox:focus {{ border-color: {COLORS['teal']}; }}
QComboBox::drop-down {{ border: none; width: 30px; }}
QComboBox::down-arrow {{
    image: none;
    border-left: 7px solid transparent;
    border-right: 7px solid transparent;
    border-top: 9px solid {INK};
    margin-right: 10px;
}}

QComboBox QAbstractItemView {{
    background: white;
    border: 3px solid {INK};
    border-radius: 12px;
    selection-background-color: {COLORS['teal_glow']};
    selection-color: {INK};
    padding: 4px;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 16px;
    margin: 4px 2px;
}}

QScrollBar::handle:vertical {{
    background: {COLORS['sky']};
    border: 3px solid {INK};
    border-radius: 7px;
    min-height: 44px;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    height: 0px; background: transparent;
}}

QScrollBar:horizontal {{
    background: transparent;
    height: 16px; margin: 2px 4px;
}}

QScrollBar::handle:horizontal {{
    background: {COLORS['sky']};
    border: 3px solid {INK};
    border-radius: 7px; min-width: 44px;
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    width: 0px; background: transparent;
}}

QSlider::groove:horizontal {{
    background: white;
    border: 3px solid {INK};
    height: 12px; border-radius: 9px;
}}

QSlider::handle:horizontal {{
    background: {COLORS['sun']};
    border: 3px solid {INK};
    width: 26px; height: 26px;
    border-radius: 16px;
    margin-top: -11px; margin-bottom: -11px;
}}

QSlider::sub-page:horizontal {{
    background: {COLORS['sky']};
    border: 3px solid {INK};
    border-radius: 9px;
}}

QProgressBar {{
    background: white;
    border: 3px solid {INK};
    border-radius: 10px;
    height: 18px;
    text-align: center;
    font-size: 13px; font-weight: 800;
    color: {INK};
}}

QProgressBar::chunk {{
    background: {COLORS['sun']};
    border-radius: 6px;
}}

QTabWidget::pane {{
    border: 3px solid {INK};
    border-radius: 22px;
    background: white;
    padding: 6px;
}}

QTabBar::tab {{
    background: white;
    border: 3px solid {INK};
    border-radius: 16px;
    padding: 8px 22px;
    margin: 4px;
    font-size: 15px;
    color: {INK};
    font-weight: 800;
}}

QTabBar::tab:selected {{
    background: {COLORS['sun']};
}}

QTabBar::tab:hover:!selected {{
    background: #FFF6D6;
}}

QCheckBox {{
    font-size: 15px; spacing: 10px;
    color: {INK};
    font-weight: 700;
}}

QCheckBox::indicator {{
    width: 26px; height: 26px;
    border: 3px solid {INK};
    border-radius: 9px;
    background: white;
}}

QCheckBox::indicator:checked {{
    background: {COLORS['leaf']};
}}

QSpinBox, QTimeEdit, QDateEdit {{
    background: white;
    border: 3px solid {INK};
    border-radius: 14px;
    padding: 7px 12px;
    font-size: 15px;
    font-weight: 700;
}}

QSpinBox:focus, QTimeEdit:focus, QDateEdit:focus {{ border-color: {COLORS['teal']}; }}

QListWidget {{
    background: white;
    border: 3px solid {INK};
    border-radius: 18px;
    padding: 6px;
}}

QListWidget::item {{
    border-radius: 12px;
    padding: 11px 14px;
    margin: 2px;
}}

QListWidget::item:selected {{
    background: {COLORS['teal_glow']};
    color: {INK};
}}

QListWidget::item:hover {{ background: #FFF6D6; }}

QGroupBox {{
    border: 3px solid {INK};
    border-radius: 20px;
    margin-top: 20px; padding: 16px;
    font-size: 16px; font-weight: 800;
    color: {INK};
    background: white;
}}

QGroupBox::title {{
    subcontrol-origin: margin;
    left: 16px; padding: 0 8px;
    background: {COLORS['bg']};
}}

QToolTip {{
    background: {INK};
    color: white;
    border: none;
    border-radius: 8px;
    padding: 7px 12px;
    font-size: 14px;
}}

QMenu {{
    background: white;
    color: {INK};
    border: 3px solid {INK};
    border-radius: 14px;
    padding: 6px;
}}

QMenu::item:selected {{
    background: {COLORS['teal_glow']};
    border-radius: 8px;
}}

QHeaderView::section {{
    background: {COLORS['sun']};
    color: {INK};
    font-weight: 800;
    border: none;
    border-bottom: 3px solid {INK};
    padding: 10px;
}}

QTableWidget {{
    background: white;
    border: 3px solid {INK};
    border-radius: 16px;
    gridline-color: #EDE5D3;
    font-size: 15px;
}}
"""


def get_emotion_color(emotion: str) -> str:
    return {
        "happy":     "#5DBB7A",
        "joy":       "#5DBB7A",
        "calm":      "#2B9C8F",
        "neutral":   "#2B9C8F",
        "sad":       "#6B9FE8",
        "sadness":   "#6B9FE8",
        "scared":    "#A592E6",
        "fear":      "#A592E6",
        "upset":     "#F08A5D",
        "anger":     "#F08A5D",
        "surprised": "#F5B041",
        "surprise":  "#F5B041",
        "thinking":  "#8FD6CC",
        "listening": "#7CC6EE",
        "sleepy":    "#A8B8D0",
    }.get(emotion.lower(), "#2B9C8F")


# ── accessibility ─────────────────────────────────────────────────────
_REDUCE_MOTION = None


def reduce_motion() -> bool:
    """True when the sensory-friendly 'reduce motion' setting is on.

    Some autistic children are hypersensitive to movement; when enabled the
    animated backgrounds render one static frame instead of animating.
    Cached for the process lifetime (config edits need a restart anyway).
    """
    global _REDUCE_MOTION
    if _REDUCE_MOTION is None:
        try:
            import json
            from pathlib import Path
            cfg_path = (Path(__file__).resolve().parent.parent
                        / "config" / "app_config.json")
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            _REDUCE_MOTION = bool(cfg.get("reduce_motion", False))
        except Exception:
            _REDUCE_MOTION = False
    return _REDUCE_MOTION
