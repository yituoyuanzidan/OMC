
import os
import re

from core import platform_utils

_FONT = platform_utils.font_family()
_MONO = platform_utils.mono_family()



_QT5 = os.environ.get("OMC_QT5") == "1"
_RE_DOWN_ARROW = re.compile(r"QComboBox::down-arrow \{[^}]*\}")


ACCENTS = (
    ("blue", "蓝", "#4C8DFF"),
    ("green", "绿", "#3ED598"),
    ("violet", "紫", "#A78BFA"),
    ("orange", "橙", "#FF8A47"),
    ("pink", "粉", "#F472B6"),
    ("gold", "金", "#FFC53D"),
)
ACCENT_MAP = dict((k, v) for k, _n, v in ACCENTS)


BUTTON_STYLES = (
    ("round", "圆角"),
    ("square", "方块"),
    ("pill", "胶囊"),
    ("outline", "描边"),
)

QSS_T = """
* {
    color: #E6E8EC;
    outline: none;
}

QWidget { background: transparent; }

#Root { background: #1E2128; }
#Sidebar { background: #14161C; border: none; }
#Brand { font-size: 18px; font-weight: 700; color: #FFFFFF; }
#BrandSub { font-size: 12px; color: #7C828D; }

#Content { background: #1B1F27; }
#PageTitle { font-size: 24px; font-weight: 700; color: #FFFFFF; }
#PageSub { font-size: 13px; color: #9AA0AB; }

#VersionRail {
    background: #1A1D24;
    border: 1px solid rgba(255, 255, 255, 26);
    border-radius: 14px;
}

#Card {
    background: #232730;
    border: 1px solid rgba(255, 255, 255, 26);
    border-radius: 14px;
}
#PlayPanel {
    background: rgba(20, 24, 31, 184);
    border: 1px solid rgba(255, 255, 255, 20);
    border-radius: 14px;
}
#FieldLabel { font-size: 13px; color: #9AA0AB; }

QLineEdit, QComboBox {
    background: #20242C;
    border: 1px solid rgba(255, 255, 255, 34);
    border-radius: 9px;
    padding: 8px 12px;
    selection-background-color: %(accent)s;
}
QLineEdit:focus, QComboBox:focus { border: 1px solid %(accent)s; }
QComboBox::drop-down { border: none; width: 26px; }
QComboBox::down-arrow {
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #9AA0AB;
    margin-right: 10px;
}
QComboBox QAbstractItemView {
    background: #1C2029;
    border: 1px solid rgba(255, 255, 255, 34);
    border-radius: 8px;
    padding: 6px;
    selection-background-color: %(accent_soft)s;
}

QSpinBox, QDoubleSpinBox {
    background: #20242C;
    border: 1px solid rgba(255, 255, 255, 34);
    border-radius: 9px;
    padding: 6px 8px;
}
QSpinBox:focus, QDoubleSpinBox:focus { border: 1px solid %(accent)s; }

QPushButton#NavButton {
    background: transparent;
    border: none;
    border-radius: 10px;
    padding: 11px 14px;
    text-align: left;
    color: #B8BCC4;
}
QPushButton#NavButton:hover { background: rgba(255, 255, 255, 16); }
QPushButton#NavButton:checked {
    background: %(accent_soft)s;
    color: #FFFFFF;
}

QPushButton {
    background: #2B303A;
    border: 1px solid rgba(255, 255, 255, 22);
    border-radius: %(btn_radius)s;
    padding: 9px 16px;
    color: #E6E8EC;
}
QPushButton:hover { background: #343A46; }
QPushButton:pressed { background: #242932; }
QPushButton:disabled { color: #7C828D; background: #20242C; }

/* 下载版本页的分类筛选（正式版/快照版/愚人节/远古版）——
   用主题变量上色，个性化换主题/主色/按键形状时一起变 */
QPushButton#TypeFilter {
    padding: 7px 14px;
    background: transparent;
    border: 1px solid rgba(255, 255, 255, 30);
    color: #B8BCC4;
}
QPushButton#TypeFilter:hover { background: rgba(255, 255, 255, 16); }
QPushButton#TypeFilter:checked {
    background: %(accent_soft)s;
    border: 1px solid %(accent)s;
    color: #FFFFFF;
    font-weight: 600;
}

QPushButton#PrimaryButton {
    background: %(accent)s;
    color: #FFFDFA;
    font-size: 16px;
    font-weight: 700;
    border: none;
    border-radius: %(btn_radius_big)s;
    padding: 14px;
}
QPushButton#PrimaryButton:hover { background: %(accent_hi)s; }
QPushButton#PrimaryButton:pressed { background: %(accent_lo)s; }
QPushButton#PrimaryButton:disabled { background: #242932; color: #7C828D; }

QListWidget, QTableWidget, QTreeWidget {
    background: #1A1D24;
    border: 1px solid rgba(255, 255, 255, 24);
    border-radius: 10px;
    padding: 4px;
}
QListWidget::item { padding: 4px; border-radius: 8px; }
QListWidget::item:hover { background: rgba(255, 255, 255, 18); }
QListWidget::item:selected { background: %(accent_soft)s; color: #FFFFFF; }
QTreeWidget::item:hover { background: rgba(255, 255, 255, 14); }
QTreeWidget::item:selected { background: %(accent_soft)s; color: #FFFFFF; }
QHeaderView::section {
    background: #20242C;
    color: #9AA0AB;
    border: none;
    padding: 5px;
}

QTabWidget::pane {
    background: #1A1D24;
    border: 1px solid rgba(255, 255, 255, 24);
    border-radius: 10px;
}
QTabBar::tab {
    background: #20242C;
    border: 1px solid rgba(255, 255, 255, 20);
    border-radius: 8px;
    padding: 7px 16px;
    margin-right: 6px;
    color: #B8BCC4;
}
QTabBar::tab:selected { background: %(accent)s; color: #FFFFFF; }
QTabBar::tab:hover { background: #2B303A; }

QProgressBar {
    background: #1A1D24;
    border: 1px solid rgba(255, 255, 255, 24);
    border-radius: 8px;
    height: 14px;
    text-align: center;
    font-size: 11px;
    color: #C9CDD4;
}
QProgressBar::chunk { background: %(accent)s; border-radius: 7px; }

QSlider::groove:horizontal {
    height: 6px;
    background: #1A1D24;
    border-radius: 3px;
}
QSlider::sub-page:horizontal { background: %(accent)s; border-radius: 3px; }
QSlider::handle:horizontal {
    background: #FFFFFF;
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 8px;
}

QTextEdit {
    background: #15181E;
    border: 1px solid rgba(255, 255, 255, 24);
    border-radius: 10px;
    padding: 8px;
    font-family: %(mono)s;
    font-size: 12px;
    color: #9AA0AB;
}

QRadioButton { spacing: 8px; color: #C9CDD4; }
QRadioButton::indicator {
    width: 16px; height: 16px;
    border-radius: 8px;
    border: 1px solid rgba(255, 255, 255, 60);
    background: #20242C;
}
QRadioButton::indicator:checked {
    border: 4px solid %(accent)s;
}

QCheckBox { spacing: 8px; color: #C9CDD4; }

QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QAbstractScrollArea::viewport { background: #1A1D24; }

QScrollBar:vertical {
    background: #1A1D24;
    width: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: rgba(255, 255, 255, 46);
    border-radius: 4px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover { background: rgba(255, 255, 255, 72); }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: #1A1D24; }

QScrollBar:horizontal {
    background: #1A1D24;
    height: 10px;
    margin: 2px;
}
QScrollBar::handle:horizontal {
    background: rgba(255, 255, 255, 46);
    border-radius: 4px;
    min-width: 28px;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: #1A1D24; }

#SeedBanner {
    border: 1px solid rgba(255, 255, 255, 30);
    background: #12202E;
}
#SeedLegend {
    background: #1A1D24;
    border: 1px solid rgba(255, 255, 255, 24);
    border-radius: 8px;
    padding: 4px;
}

QToolTip {
    background: #1C2029;
    color: #E6E8EC;
    border: 1px solid rgba(255, 255, 255, 34);
    border-radius: 6px;
    padding: 6px;
}

QMenu {
    background: #1C2029;
    border: 1px solid rgba(255, 255, 255, 34);
    border-radius: 8px;
    padding: 6px;
}
QMenu::item { padding: 7px 18px; border-radius: 6px; }
QMenu::item:selected { background: %(accent_soft)s; }
"""


_BTN_OUTLINE = """
QPushButton {
    background: transparent;
    border: 1px solid %(accent)s;
    color: %(accent)s;
}
QPushButton:hover { background: %(accent_faint)s; }
QPushButton:pressed { background: %(accent_soft)s; }
QPushButton:disabled { border-color: #3A404B; color: #7C828D; background: transparent; }
"""





_GLASS_MAP = (
    ("#1B1F27", "rgba(24, 28, 34, 0.87)"),
    ("#14161C", "rgba(15, 17, 22, 0.90)"),
    ("#232730", "rgba(30, 34, 42, 0.82)"),
    ("#20242C", "rgba(28, 32, 40, 0.86)"),
    ("#1A1D24", "rgba(20, 23, 29, 0.82)"),
    ("#15181E", "rgba(17, 20, 25, 0.85)"),
    ("#2B303A", "rgba(40, 45, 55, 0.86)"),
    ("#343A46", "rgba(52, 58, 70, 0.90)"),
    ("#242932", "rgba(34, 39, 48, 0.86)"),
    ("#12202E", "rgba(18, 30, 44, 0.85)"),
    ("#3A404B", "rgba(58, 64, 75, 0.78)"),
)


_SKY_MAP = (

    ("#1E2128", "rgba(244, 238, 225, 0.97)"),
    ("#1B1F27", "rgba(212, 227, 245, 0.95)"),

    ("#14161C", "rgba(255, 254, 251, 0.78)"),

    ("#232730", "rgba(255, 254, 250, 0.97)"),
    ("#1C2029", "rgba(255, 253, 248, 0.74)"),

    ("#20242C", "rgba(255, 254, 251, 0.86)"),

    ("#1A1D24", "rgba(254, 252, 247, 0.70)"),

    ("#15181E", "rgba(252, 250, 245, 0.74)"),

    ("#2B303A", "rgba(253, 251, 246, 0.82)"),
    ("#343A46", "rgba(247, 243, 234, 0.90)"),
    ("#242932", "rgba(250, 247, 240, 0.84)"),
    ("#12202E", "rgba(250, 246, 236, 0.92)"),
    ("#3A404B", "rgba(214, 205, 186, 0.90)"),
)


_TEXT_SKY = (
    ("#FFFFFF", "#0E2A47"),
    ("#E6E8EC", "#143253"),
    ("#B8BCC4", "#3A5A7C"),
    ("#C9CDD4", "#2B4A6B"),
    ("#9AA0AB", "#51708F"),
    ("#7C828D", "#6A87A4"),
)


def _hex_of(rgb):
    return "#%02X%02X%02X" % tuple(rgb)


def _mix(color, target, ratio):
    c = color.lstrip("#")
    t = target.lstrip("#")
    rgb = [int(c[i:i + 2], 16) for i in (0, 2, 4)]
    tg = [int(t[i:i + 2], 16) for i in (0, 2, 4)]
    return _hex_of([int(rgb[i] + (tg[i] - rgb[i]) * ratio) for i in range(3)])


def _rgba_of(color, alpha):
    c = color.lstrip("#")
    return "rgba(%d, %d, %d, %d)" % (int(c[0:2], 16), int(c[2:4], 16),
                                     int(c[4:6], 16), alpha)


def _glass_out(s):
    for a, b in _GLASS_MAP:
        s = s.replace(a, b)
    return s



_EXTRA_COLORFUL = """
QLabel#PageTitle { color: %(accent_text)s; }
QFrame#Card {
    border: 1px solid %(accent_faint)s;
    border-radius: 14px;
}
QFrame#Card:hover { border: 1px solid %(accent_soft)s; }
QFrame#Content {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                stop:0 rgba(251, 248, 241, 0.66),
                                stop:1 rgba(255, 254, 250, 0.54));
}
QFrame#Sidebar {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 rgba(255, 253, 247, 0.74),
                                stop:1 rgba(253, 250, 243, 0.70));
}
QPushButton#PrimaryButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 %(accent)s, stop:1 %(accent_hi)s);
    color: %(on_accent)s;
    font-weight: 700;
}
QPushButton#NavButton:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 %(accent_soft)s, stop:1 transparent);
    border-left: 3px solid %(accent)s;
    color: %(accent_text)s;
}
QPushButton#TypeFilter[kind="all"]:checked      { background: %(accent)s;                  border-color: %(accent)s; color: %(on_accent)s; }
QPushButton#TypeFilter[kind="release"]:checked  { background: rgba(46, 196, 113, 0.92);    border-color: #2EC471; }
QPushButton#TypeFilter[kind="snapshot"]:checked { background: rgba(76, 141, 255, 0.92);    border-color: #4C8DFF; }
QPushButton#TypeFilter[kind="april"]:checked    { background: rgba(255, 138, 71, 0.94);    border-color: #FF8A47; }
QPushButton#TypeFilter[kind="old"]:checked      { background: rgba(167, 139, 250, 0.94);   border-color: #A78BFA; }

/* 区块标题用主色，卡片顶部加一条色带，页签选中加下划线 */
QLabel#FieldLabel { color: %(accent_text)s; }
QFrame#Card {
    border-top: 2px solid %(accent_soft)s;
    border-left: 4px solid %(accent_faint)s;
}
QTabBar::tab:selected {
    color: %(accent_text)s;
    border-bottom: 2px solid %(accent)s;
}
QProgressBar { border: 1px solid %(accent_faint)s; border-radius: 6px; }
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 %(accent)s, stop:1 %(accent_hi)s);
    border-radius: 5px;
}
QSlider::groove:horizontal { height: 5px; background: %(accent_faint)s; border-radius: 3px; }
QSlider::sub-page:horizontal { background: %(accent)s; border-radius: 3px; }
QSlider::handle:horizontal {
    background: %(accent_hi)s; width: 14px; margin: -5px 0; border-radius: 7px;
}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {
    background: %(accent)s;
    border: 2px solid %(accent_hi)s;
}

/* 再加几处颜色：滚动条、下拉选中、悬浮提示、链接、页签未选中 */
QScrollBar:vertical, QScrollBar:horizontal { background: transparent; }
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {
    background: %(accent_soft)s;
    border-radius: 5px;
    min-height: 28px;
    min-width: 28px;
}
QScrollBar::handle:hover { background: %(accent)s; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QComboBox QAbstractItemView::item:selected {
    background: %(accent_soft)s;
    color: %(accent_text)s;
}
QToolTip {
    color: %(accent_text)s;
    background: %(surface)s;
    border: 1px solid %(accent)s;
    padding: 5px 8px;
}
QPushButton#TypeFilter:hover { border-color: %(accent)s; color: %(accent_text)s; }
QPushButton#TypeFilter[kind="release"] { color: #2EC471; }
QPushButton#TypeFilter[kind="snapshot"] { color: #4C8DFF; }
QPushButton#TypeFilter[kind="april"] { color: #FF8A47; }
QPushButton#TypeFilter[kind="old"] { color: #A78BFA; }
"""


def _lum(hexcolor):
    c = hexcolor.lstrip("#")
    if len(c) != 6:
        return 0.5
    r, g, b = (int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    def f(u):
        return u / 12.92 if u <= 0.03928 else ((u + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _on_accent(accent):
    return "#2A2100" if _lum(accent) > 0.55 else "#FFFFFF"


def _text_accent(accent, light_bg=True):
    if not light_bg:
        return accent
    c = accent
    for _ in range(10):
        if _lum(c) <= 0.28:
            break
        c = _mix(c, "#000000", 0.18)
    return c


def qss(theme="dark", accent="", btn=""):
    theme_l = (theme or "dark").lower()
    if theme_l == "sakura" and not accent:
        accent = "pink"
    color = ACCENT_MAP.get(accent or "blue", accent or ACCENT_MAP["blue"])
    if not color.startswith("#"):
        color = ACCENT_MAP["blue"]
    btn = btn or "round"
    radius = {"square": "3px", "pill": "18px"}.get(btn, "9px")
    radius_big = {"square": "4px", "pill": "26px"}.get(btn, "12px")

    s = QSS_T % {
        "font": _FONT,
        "mono": _MONO,
        "accent": color,
        "accent_hi": _mix(color, "#FFFFFF", 0.14),
        "accent_lo": _mix(color, "#000000", 0.12),
        "accent_soft": _rgba_of(color, 130),
        "accent_faint": _rgba_of(color, 40),
        "btn_radius": radius,
        "btn_radius_big": radius_big,
    }
    light_bg = theme_l in ("sky", "light", "sakura")
    s += _EXTRA_COLORFUL % {
        "accent": color,
        "accent_text": _text_accent(color, light_bg),
        "accent_hi": _mix(color, "#FFFFFF", 0.20),
        "accent_soft": _rgba_of(color, 150),
        "accent_faint": _rgba_of(color, 60),
        "surface": "#FFFEFA" if light_bg else "#1B1F27",
        "on_accent": _on_accent(color),
    }
    if _QT5:
        s = _RE_DOWN_ARROW.sub("", s)
    if btn == "outline":
        s += _BTN_OUTLINE % {"accent": color,
                             "accent_soft": _rgba_of(color, 130),
                             "accent_faint": _rgba_of(color, 40)}

    if theme_l == "night":

        for a, b in _NIGHT_MAP:
            s = s.replace(a, b)
        return s

    if theme_l == "sakura":

        for a, b in _SAKURA_MAP:
            s = s.replace(a, b)
        s = _light_lines(s)
        for a, b in _TEXT_LIGHT:
            s = s.replace(a, b)
        return s

    if theme_l == "sky":

        for a, b in _SKY_MAP:
            s = s.replace(a, b)
        s = _sky_lines(s)
        for a, b in _TEXT_SKY:
            s = s.replace(a, b)
        return s

    if theme_l != "light":
        return _glass_out(s)

    for a, b in _LIGHT_MAP:
        s = s.replace(a, b)

    s = _light_lines(s)
    for a, b in _TEXT_LIGHT:
        s = s.replace(a, b)
    return s


def _sky_lines(s):
    import re

    def rep(m):
        a = int(m.group(1))
        return "rgba(76, 141, 255, %d)" % max(10, int(round(a * 0.75)))

    return re.sub(r"rgba\(255, 255, 255, (\d+)\)", rep, s)


def _light_lines(s):
    import re
    return re.sub(r"rgba\(255, 255, 255, (\d+)\)",
                  lambda m: "rgba(0, 0, 0, %d)"
                  % int(round(int(m.group(1)) * 0.8)), s)
