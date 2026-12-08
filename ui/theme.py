"""
Wanees look & feel: text size and colours, chosen by the parent.

Every screen styles itself with Qt stylesheets that use the default palette
(ui.styles.COLORS). Instead of rewriting 30 screens, one hook on
QWidget.setStyleSheet / setFont:
  * scales every font size by the parent's text-size choice, and
  * swaps the default colours for the parent's colours.
Widgets remember their original stylesheet, so a change applies live to the
screens that are open, and "Reset to default" brings the original look back.

Settings live in config/app_config.json:
  "ui_font_scale": 1.12            (1.0 = original size)
  "ui_theme": {"primary": "#..", ...}   (missing role = default colour)
"""
import re

DEFAULT_SCALE = 1.12          # a little bigger than the original design
SCALES = [("Normal", 1.0), ("Bigger", DEFAULT_SCALE), ("Large", 1.25), ("Extra large", 1.4)]

# role -> (label for the parent, default colour)
ROLES = {
    "primary":    ("Main colour (buttons, highlights)", "#2E9FD6"),
    "secondary":  ("Second colour (titles, links)",     "#1E7FB0"),
    "accent":     ("Sky colour",                        "#5CC8F2"),
    "soft":       ("Grape accent",         "#B49CFF"),
    "background": ("Background",                        "#FFF4DE"),
    "text":       ("Text",                              "#23263A"),
}
DEFAULTS = {k: v[1] for k, v in ROLES.items()}

PRESETS = {
    "Playground (default)": dict(DEFAULTS),
    "Calm colours": {"primary": "#7FB8D6", "secondary": "#4C7F9C", "accent": "#C9E7F5",
                     "soft": "#DED6F7", "background": "#FBF6EC", "text": "#2E3142"},
    "Ocean blue":   {"primary": "#2F80ED", "secondary": "#1B4F9C", "accent": "#56CCF2",
                     "soft": "#9FA8FF", "background": "#EEF4FC", "text": "#16243A"},
    "Calm green":   {"primary": "#3BA776", "secondary": "#2C6E50", "accent": "#8FD9B6",
                     "soft": "#B7D7A8", "background": "#F0F7F2", "text": "#1C2B22"},
    "Soft lavender": {"primary": "#8E7CC3", "secondary": "#5E4B9C", "accent": "#C7B8F5",
                      "soft": "#E0A8D8", "background": "#F5F2FB", "text": "#2A2340"},
    "Warm sand":    {"primary": "#D08C4A", "secondary": "#8A5A2B", "accent": "#F2C48D",
                     "soft": "#E8A9A0", "background": "#FBF6EF", "text": "#33261A"},
    "Low contrast grey": {"primary": "#7A8A99", "secondary": "#55616D", "accent": "#A9B7C4",
                          "soft": "#B4ACC4", "background": "#F1F2F4", "text": "#2E3338"},
}

_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


# ── colour maths ────────────────────────────────────────────────────
def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _hex(rgb):
    return "#" + "".join(f"{max(0, min(255, round(c))):02X}" for c in rgb)


def _mix(a, b, t):
    """t=0 -> a, t=1 -> b."""
    ra, rb = _rgb(a), _rgb(b)
    return _hex([x + (y - x) * t for x, y in zip(ra, rb)])


# ── settings ────────────────────────────────────────────────────────
def _load_cfg() -> dict:
    try:
        import json
        from pathlib import Path
        p = Path(__file__).resolve().parent.parent / "config" / "app_config.json"
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def clean_theme(theme) -> dict:
    """Only known roles with valid #RRGGBB colours."""
    return {k: v.upper() for k, v in (theme or {}).items()
            if k in ROLES and isinstance(v, str) and _HEX.match(v)}


def saved_settings():
    cfg = _load_cfg()
    try:
        scale = float(cfg.get("ui_font_scale", DEFAULT_SCALE))
    except (TypeError, ValueError):
        scale = DEFAULT_SCALE
    return clean_theme(cfg.get("ui_theme")), max(0.8, min(1.6, scale))


def save_settings(theme: dict, scale: float) -> bool:
    from core.provider_control import set_config_value
    ok = set_config_value("ui_theme", clean_theme(theme))
    return set_config_value("ui_font_scale", round(float(scale), 2)) and ok


def reset_settings() -> bool:
    return save_settings({}, DEFAULT_SCALE)


# ── the transform ───────────────────────────────────────────────────
def colour_map(theme: dict) -> dict:
    """default colour (upper-case hex) -> chosen colour, including the
    lighter/darker tones the original design derives from each role."""
    t = {**DEFAULTS, **clean_theme(theme)}
    m = {}
    def put(default, new):
        if default.upper() != new.upper():
            m[default.upper()] = new.upper()
    put(DEFAULTS["primary"], t["primary"])
    put("#9BDDF7", _mix(t["primary"], "#FFFFFF", 0.4))          # teal_glow
    put(DEFAULTS["secondary"], t["secondary"])
    put(DEFAULTS["accent"], t["accent"])
    put("#7EE0A1", _mix(t["accent"], "#FFFFFF", 0.4))           # neon_lime
    put(DEFAULTS["soft"], t["soft"])
    put("#9B82F0", _mix(t["soft"], "#000000", 0.12))            # lavender_mid
    put("#E6DEFF", _mix(t["soft"], "#FFFFFF", 0.5))             # lavender
    bg = t["background"]
    put(DEFAULTS["background"], bg)
    if bg != DEFAULTS["background"]:
        # the window gradient stops
        put("#FFF0D6", _mix(bg, "#000000", 0.04))
        put("#FFFAF0", _mix(bg, "#FFFFFF", 0.4))
        put("#F3F8F4", _mix(bg, t["primary"], 0.06))
        put("#FBF1EC", _mix(bg, t["soft"], 0.08))
    put(DEFAULTS["text"], t["text"])
    if t["text"] != DEFAULTS["text"] or bg != DEFAULTS["background"]:
        put("#5A5E78", _mix(t["text"], bg, 0.35))                # text_light
        put("#8C8FA6", _mix(t["text"], bg, 0.55))                # text_dim
    return m


MIN_PX = 13
_SPACING_RE = re.compile(r"letter-spacing\s*:\s*(?:[1-9]\d*(?:\.\d+)?|0\.[6-9]\d*)px", re.I)
_FONT_RE = re.compile(r"(font-size\s*:\s*)(\d+(?:\.\d+)?)(px|pt)", re.I)
_RGBA_RE = re.compile(r"rgba\(\s*46\s*,\s*159\s*,\s*214\s*,", re.I)     # primary
_RGBA2_RE = re.compile(r"rgba\(\s*92\s*,\s*200\s*,\s*242\s*,", re.I)    # accent


def transform(css: str, theme: dict = None, scale: float = 1.0, cmap: dict = None) -> str:
    """Apply text size and colours to one stylesheet string."""
    if not css:
        return css
    # readability: nothing smaller than MIN_PX, no wide letter-spacing
    css = _FONT_RE.sub(lambda m: f"{m.group(1)}"
                                 f"{max(MIN_PX if m.group(3).lower() == 'px' else 10, round(float(m.group(2)) * scale))}"
                                 f"{m.group(3)}", css)
    css = _SPACING_RE.sub("letter-spacing: 0.5px", css)
    cmap = colour_map(theme or {}) if cmap is None else cmap
    if cmap:
        rx = re.compile("|".join(re.escape(k) for k in cmap), re.I)
        css = rx.sub(lambda m: cmap[m.group(0).upper()], css)
        t = {**DEFAULTS, **clean_theme(theme)}
        if t["primary"] != DEFAULTS["primary"]:
            r, g, b = _rgb(t["primary"])
            css = _RGBA_RE.sub(f"rgba({r},{g},{b},", css)
        if t["accent"] != DEFAULTS["accent"]:
            r, g, b = _rgb(t["accent"])
            css = _RGBA2_RE.sub(f"rgba({r},{g},{b},", css)
    return css


_BOX_RE = re.compile(r"(?<![-\w])(border|background)", re.I)


_LONE_RE = re.compile(r"^\s*Q(?:Widget|Frame)\s*\{([^{}]*)\}\s*$", re.S)


def scope_bare(widget, css: str) -> str:
    """A stylesheet with no selector ("border: 2px solid red;") applies to
    the widget AND every label inside it, which draws a box around each
    piece of text. Rules with a border or background are kept to the
    widget itself; plain text rules (colour, font) still pass down."""
    if not css or not _BOX_RE.search(css):
        return css
    if "{" in css:
        # a lone "QWidget { ... }" / "QFrame { ... }" rule also reaches every
        # child label; keep it to the widget itself
        m = _LONE_RE.match(css)
        if not m:
            return css
        css = m.group(1)
    try:
        from PySide6.QtCore import Qt
        widget.setAttribute(Qt.WA_StyledBackground, True)   # plain QWidgets paint it too
    except Exception:
        pass
    name = widget.objectName()
    if not name:
        name = f"wn{id(widget):x}"
        widget.setObjectName(name)
    return f"#{name} {{ {css} }}"


# ── installing the hook ─────────────────────────────────────────────
_state = {"theme": {}, "scale": 1.0, "cmap": {}, "installed": False}
_ORIG_CSS = "_wanees_css"
_ORIG_FONT = "_wanees_font_pt"


def current():
    return dict(_state["theme"]), _state["scale"]


def install(app=None):
    """Hook stylesheets and fonts once, at start-up, before any screen."""
    from PySide6.QtWidgets import QWidget
    theme, scale = saved_settings()
    _state.update(theme=theme, scale=scale, cmap=colour_map(theme))
    if not _state["installed"]:
        orig_set = QWidget.setStyleSheet
        orig_get = QWidget.styleSheet
        orig_font = QWidget.setFont

        def set_style(self, css):
            css = css or ""
            self.setProperty(_ORIG_CSS, css)
            orig_set(self, transform(scope_bare(self, css), _state["theme"], _state["scale"],
                                     _state["cmap"]))

        def get_style(self):
            # callers that append to their own stylesheet get the original
            # back, so nothing is scaled twice
            v = self.property(_ORIG_CSS)
            return v if isinstance(v, str) else orig_get(self)

        def set_font(self, font):
            from PySide6.QtGui import QFont
            f = QFont(font)
            pt = f.pointSizeF()
            if pt > 0:
                self.setProperty(_ORIG_FONT, pt)
                f.setPointSizeF(pt * _state["scale"])
            orig_font(self, f)

        QWidget.setStyleSheet = set_style
        QWidget.styleSheet = get_style
        QWidget.setFont = set_font
        QWidget._wanees_orig = (orig_set, orig_font)
        QWidget._wanees_orig_get = orig_get
        _state["installed"] = True
    if app is not None:
        _scale_app_font(app, 1.0)


def uninstall():
    """Remove the hook (used by tests)."""
    from PySide6.QtWidgets import QWidget
    if _state["installed"]:
        QWidget.setStyleSheet, QWidget.setFont = QWidget._wanees_orig
        QWidget.styleSheet = QWidget._wanees_orig_get
        _state.update(installed=False, theme={}, scale=1.0, cmap={})


def _scale_app_font(app, old_scale):
    from PySide6.QtGui import QFont
    f = QFont(app.font())
    pt = f.pointSizeF()
    if pt > 0:
        f.setPointSizeF(pt / old_scale * _state["scale"])
        app.setFont(f)


def apply(theme: dict, scale: float):
    """Change the look now: every open widget is restyled."""
    from PySide6.QtWidgets import QApplication, QWidget
    from PySide6.QtGui import QFont
    old_scale = _state["scale"]
    theme = clean_theme(theme)
    _state.update(theme=theme, scale=scale, cmap=colour_map(theme))
    app = QApplication.instance()
    if app is None or not _state["installed"]:
        return
    orig_set, orig_font = QWidget._wanees_orig
    _scale_app_font(app, old_scale)
    for w in app.allWidgets():
        css = w.property(_ORIG_CSS)
        if isinstance(css, str) and css:
            orig_set(w, transform(scope_bare(w, css), theme, scale, _state["cmap"]))
        pt = w.property(_ORIG_FONT)
        if isinstance(pt, (int, float)) and pt > 0:
            f = QFont(w.font())
            f.setPointSizeF(float(pt) * scale)
            orig_font(w, f)
