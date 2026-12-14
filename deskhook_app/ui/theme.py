"""화면 모양: 종이색 바탕, 먹색 글자, 강조색 하나(폰브릿지 파랑), 가는 선. 그라데이션·그림자·글로우 없음.

색은 이 파일과 icons.py에만 적는다. 글자 크기 12/13/15/17/20, 굵기 400/600(맑은 고딕은 보통·굵게뿐).
간격 4/8/12/16/24/32, 모서리 4(작은 것)·6(버튼·입력·목록)·10(처음 화면 카드만).
키보드 초점 테두리: Tab으로 온 초점에만 kbd 속성을 붙여 2px 파랑 테두리를 그린다(_KbdFocus).
"""
from __future__ import annotations

PAPER = "#FAF8F2"
SURFACE = "#FFFFFF"
SUNK = "#F3F1EA"
HOVER_FILL = "#EFEDE6"
PRESS_FILL = "#E6E3DA"
ROW_HOVER = "#F3F1EA"
INK = "#1F2421"
INK2 = "#4A4F4B"
MUTED = "#6C716D"
FAINT = "#9A9E99"
LINE = "#E2E0D8"
LINE_STRONG = "#CFCCC2"
LINE_HOVER = "#A9ACA6"
CHECK_LINE = "#8C908B"
ACCENT = "#2A5B8C"
ACCENT_HOVER = "#346BA0"
ACCENT_PRESS = "#224B74"
ACCENT_SOFT = "#E6EEF5"
ACCENT_SOFT_HOVER = "#DAE6F0"
ACCENT_LINE = "#C9DAEA"
DANGER = "#B3261E"
DANGER_SOFT = "#F8E9E7"
DANGER_LINE = "#EBCFCB"
WARN = "#8A5A00"
WARN_SOFT = "#F6EEDC"
WARN_LINE = "#E8D9B5"
PROGRESS_TRACK = "#ECEAE3"
PRIMARY_DISABLED = "#E9E6DD"
SCROLL = "#D6D3CA"
DARK_TILE = "#202221"
NEW = "#E8B24C"           # 아이콘 호박색 — "새 것" 점에만
NEW_EDGE = "#C9922F"
TREE = "#CFCCC2"

FONT_FAMILIES = ("Segoe UI Variable Text", "Segoe UI", "Malgun Gothic", "Yu Gothic UI", "Microsoft YaHei UI")
FONT = ", ".join(f'"{f}"' for f in FONT_FAMILIES) + ", sans-serif"
MONO = '"Cascadia Mono", "Consolas", "D2Coding", "Malgun Gothic", monospace'

# 컨트롤 높이 (초점 테두리가 바뀌어도 자리가 흔들리지 않게 고정)
H_BUTTON = 34
H_FLAT = 32
H_ICON = 28
H_BADGE = 26
H_ROWLINK = 24
H_NAV = 36
ROW_MIN = 48
DROP_H = 88


def _qss() -> str:
    from .icons import png_url
    I = png_url  # noqa: E741
    return f"""
* {{ font-family: {FONT}; font-size: 13px; color: {INK}; }}
QMainWindow, QDialog, #page {{ background: {PAPER}; }}
QLabel {{ background: transparent; }}
QLabel#title    {{ font-size: 17px; font-weight: 600; }}
QLabel#display  {{ font-size: 22px; font-weight: 600; }}
QLabel#overline {{ color: {MUTED}; font-size: 11px; font-weight: 600; letter-spacing: 0.4px; }}
QLabel#num      {{ color: {MUTED}; font-size: 12px; font-family: {MONO}; }}
QLabel#brand    {{ color: {INK2}; font-size: 13px; font-weight: 600; }}
QLabel#mono     {{ font-family: {MONO}; font-size: 12px; color: {INK}; }}
QLabel#faintcap {{ color: {FAINT}; font-size: 12px; }}
QLabel#dlgtitle {{ font-size: 17px; font-weight: 600; }}
QLabel#h2       {{ font-size: 15px; font-weight: 600; }}
QLabel#h3       {{ font-size: 13px; font-weight: 600; }}
QLabel#body2    {{ color: {INK2}; }}
QLabel#muted    {{ color: {MUTED}; }}
QLabel#caption  {{ color: {MUTED}; font-size: 12px; }}
QLabel#error    {{ color: {DANGER}; font-size: 12px; }}
QLabel#cardmeta, QLabel#cardstep {{ color: {INK2}; font-size: 12px; }}
QLabel#dropslot {{ font-size: 13px; padding: 4px 12px; }}

QFrame#line  {{ background: {LINE}; max-height: 1px; min-height: 1px; border: none; }}
QFrame#vline {{ background: {LINE}; max-width: 1px; min-width: 1px; border: none; }}
QFrame#topbar    {{ background: {PAPER}; border: none; border-bottom: 1px solid {LINE}; }}
QFrame#bottombar {{ background: {PAPER}; border: none; border-top: 1px solid {LINE}; }}
QFrame#dropcard  {{ background: transparent; border: none; }}

QPushButton {{ background: {SURFACE}; border: 1px solid {LINE_STRONG}; border-radius: 6px; padding: 0 14px; min-width: 56px; }}
QPushButton:hover    {{ border-color: {LINE_HOVER}; }}
QPushButton:pressed  {{ background: {SUNK}; }}
QPushButton:disabled {{ background: {SUNK}; border-color: {LINE}; color: {FAINT}; }}
QPushButton#primary          {{ background: {ACCENT}; border-color: {ACCENT}; color: #FFFFFF; font-weight: 600; }}
QPushButton#primary:hover    {{ background: {ACCENT_HOVER}; border-color: {ACCENT_HOVER}; }}
QPushButton#primary:pressed  {{ background: {ACCENT_PRESS}; border-color: {ACCENT_PRESS}; }}
QPushButton#primary:disabled {{ background: {PRIMARY_DISABLED}; border-color: {PRIMARY_DISABLED}; color: {FAINT}; }}
QPushButton#danger           {{ color: {DANGER}; border-color: {DANGER_LINE}; }}
QPushButton#danger:hover     {{ border-color: {DANGER}; }}
QPushButton#flat             {{ background: transparent; border: 1px solid transparent; color: {INK2}; padding: 0 10px; min-width: 0; }}
QPushButton#flat:hover       {{ background: {HOVER_FILL}; color: {INK}; }}
QPushButton#flat:pressed, QPushButton#flat:checked {{ background: {PRESS_FILL}; color: {INK}; }}
QPushButton#flat:disabled    {{ background: transparent; color: {FAINT}; }}
QPushButton#icon             {{ background: transparent; border: 1px solid transparent; padding: 0; min-width: 0; }}
QPushButton#icon:hover       {{ background: {HOVER_FILL}; }}
QPushButton#icon:pressed     {{ background: {PRESS_FILL}; }}
QPushButton#link             {{ background: transparent; border: 1px solid transparent; padding: 0 4px; min-width: 0; color: {ACCENT}; font-weight: 600; }}
QPushButton#link:hover       {{ text-decoration: underline; }}
QPushButton#link[tone="danger"] {{ color: {DANGER}; }}
QPushButton#link[tone="warn"]   {{ color: {WARN}; }}
QPushButton#badge            {{ background: {ACCENT_SOFT}; border: 1px solid {ACCENT_LINE}; border-radius: 4px; color: {ACCENT};
                                font-size: 12px; font-weight: 600; padding: 0 10px; min-width: 0; }}
QPushButton#badge:hover      {{ background: {ACCENT_SOFT_HOVER}; }}
QPushButton#badge[important="true"] {{ background: {WARN_SOFT}; border-color: {WARN_LINE}; color: {WARN}; }}
QPushButton[kbd="true"]          {{ border: 2px solid {ACCENT}; padding: 0 13px; }}
QPushButton#flat[kbd="true"], QPushButton#link[kbd="true"] {{ border: 2px solid {ACCENT}; border-radius: 6px; padding: 0 9px; }}
QPushButton#icon[kbd="true"]     {{ border: 2px solid {ACCENT}; border-radius: 6px; padding: 0; }}
QPushButton#primary[kbd="true"]  {{ border: 2px solid {INK}; padding: 0 13px; }}

QLineEdit, QComboBox, QSpinBox {{ background: {SURFACE}; border: 1px solid {LINE_STRONG}; border-radius: 6px; padding: 0 10px;
    selection-background-color: {ACCENT_LINE}; selection-color: {INK}; }}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover {{ border-color: {LINE_HOVER}; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border: 2px solid {ACCENT}; padding: 0 9px; }}
QSpinBox QLineEdit, QComboBox QLineEdit {{ border: none; padding: 0 0 0 9px; background: transparent; min-height: 0; }}
QSpinBox::up-button, QSpinBox::down-button {{ subcontrol-origin: border; width: 0px; height: 0px; border: none; }}
QLineEdit[error="true"] {{ border: 2px solid {DANGER}; padding: 0 9px; }}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{ background: {SUNK}; border-color: {LINE}; color: {FAINT}; }}
QComboBox::drop-down {{ width: 28px; border: none; background: transparent; }}
QComboBox::down-arrow {{ image: url({I("chevron-down", MUTED, 12)}); width: 12px; height: 12px; }}
QComboBox::down-arrow:disabled {{ image: url({I("chevron-down", FAINT, 12)}); }}
QComboBox QAbstractItemView {{ background: {SURFACE}; border: 1px solid {LINE_STRONG}; padding: 4px; outline: 0;
    selection-background-color: {ACCENT_SOFT}; selection-color: {INK}; }}
QComboBox QAbstractItemView::item {{ min-height: 28px; padding: 0 8px; border-radius: 4px; }}

QCheckBox, QRadioButton {{ spacing: 8px; background: transparent; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 16px; height: 16px; border: 1px solid {CHECK_LINE}; background: {SURFACE}; }}
QCheckBox::indicator {{ border-radius: 4px; }}
QRadioButton::indicator {{ border-radius: 8px; }}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {INK2}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; image: url({I("check", "#FFFFFF", 16, 2.0)}); }}
QCheckBox::indicator:checked:hover {{ background: {ACCENT_HOVER}; border-color: {ACCENT_HOVER}; }}
QRadioButton::indicator:checked {{ border-color: {ACCENT}; image: url({I("dot", ACCENT, 16)}); }}
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{ background: {SUNK}; border-color: {LINE}; }}
QCheckBox::indicator:checked:disabled {{ background: {LINE_STRONG}; border-color: {LINE_STRONG}; }}
QCheckBox[kbd="true"]::indicator, QRadioButton[kbd="true"]::indicator {{ border: 2px solid {ACCENT}; width: 14px; height: 14px; }}
QCheckBox:disabled, QRadioButton:disabled {{ color: {FAINT}; }}

QTreeView, QListView, QPlainTextEdit, QScrollArea#box {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 6px; outline: 0; }}
QTreeView::item, QListView::item {{ min-height: 28px; padding: 0 4px; border: none; }}
QTreeView::item:hover, QListView::item:hover {{ background: {ROW_HOVER}; }}
QTreeView::item:selected, QListView::item:selected {{ background: {ACCENT_SOFT}; color: {INK}; }}
QTreeView::item:selected:hover, QListView::item:selected:hover {{ background: {ACCENT_SOFT_HOVER}; }}
QListWidget#recent {{ border: 1px solid {LINE}; }}
QListWidget#recent::item {{ padding: 0; border-bottom: 1px solid {LINE}; }}
QListWidget#recent::item:selected {{ background: transparent; }}
QListWidget#recent::item:hover {{ background: {ROW_HOVER}; }}
QTreeView::branch {{ background: transparent; }}
QTreeView::branch:selected {{ background: {ACCENT_SOFT}; }}
QTreeView::branch:has-children:!has-siblings:closed, QTreeView::branch:closed:has-children:has-siblings {{ image: url({I("chevron-right", MUTED, 12)}); }}
QTreeView::branch:open:has-children:!has-siblings, QTreeView::branch:open:has-children:has-siblings {{ image: url({I("chevron-down", MUTED, 12)}); }}
QHeaderView {{ background: {SURFACE}; border: none; border-top-left-radius: 6px; border-top-right-radius: 6px; }}
QHeaderView::section {{ background: {SURFACE}; border: none; border-bottom: 1px solid {LINE}; padding: 0 8px; min-height: 32px;
    color: {MUTED}; font-size: 12px; }}
QHeaderView::section:hover {{ color: {INK}; }}
QHeaderView::down-arrow {{ image: url({I("chevron-down", MUTED, 10)}); width: 10px; }}
QHeaderView::up-arrow   {{ image: url({I("chevron-up", MUTED, 10)}); width: 10px; }}
QPlainTextEdit#preview {{ font-family: {MONO}; font-size: 12px; padding: 8px; }}
QWidget#emptybox {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 6px; }}
QLabel#imagebox {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 6px; }}

QScrollBar:vertical   {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle {{ background: {SCROLL}; border-radius: 3px; min-height: 32px; min-width: 32px; }}
QScrollBar::handle:hover {{ background: {LINE_HOVER}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; border: none; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QSplitter::handle:horizontal {{ width: 16px; background: transparent; }}

QProgressBar {{ background: {PROGRESS_TRACK}; border: none; border-radius: 3px; max-height: 6px; min-height: 6px; color: transparent; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}
QProgressBar[state="cancel"]::chunk {{ background: {FAINT}; }}

QFrame#safety_ok     {{ background: transparent; border: none; }}
QFrame#safety_warn   {{ background: {WARN_SOFT};   border: 1px solid {WARN_LINE};   border-left: 3px solid {WARN}; }}
QFrame#safety_danger {{ background: {DANGER_SOFT}; border: 1px solid {DANGER_LINE}; border-left: 3px solid {DANGER}; }}
QFrame#notice_warn   {{ background: {WARN_SOFT};   border: 1px solid {WARN_LINE};   border-left: 3px solid {WARN}; }}
QFrame#rowline {{ background: {LINE}; max-height: 1px; min-height: 1px; border: none; }}
QWidget#rows {{ background: {SURFACE}; }}

QFrame#sidebar {{ background: {SUNK}; border: none; border-right: 1px solid {LINE}; }}
QPushButton#nav {{ background: transparent; border: 1px solid transparent; border-radius: 6px; padding: 0 12px; min-width: 0;
    text-align: left; color: {INK2}; }}
QPushButton#nav:hover   {{ background: {HOVER_FILL}; color: {INK}; }}
QPushButton#nav:checked {{ background: {SURFACE}; border-color: {LINE}; color: {INK}; font-weight: 600; }}
QPushButton#nav[kbd="true"] {{ border: 2px solid {ACCENT}; padding: 0 11px; }}
QLabel#code {{ font-family: {MONO}; font-size: 36px; font-weight: 600; letter-spacing: 3px; color: {INK}; }}
QLabel#count {{ color: {MUTED}; font-size: 12px; }}
QLabel#ok    {{ color: {ACCENT}; font-size: 12px; font-weight: 600; }}
QLabel#off   {{ color: {MUTED}; font-size: 12px; }}
QScrollArea#rows, QWidget#rowsbody {{ background: {PAPER}; border: none; }}
QWidget#rowitem {{ background: transparent; }}
QWidget#rowitem:hover {{ background: {ROW_HOVER}; }}
QLabel#dot_on  {{ background: {ACCENT}; border-radius: 4px; }}
QLabel#dot_off {{ background: {FAINT}; border-radius: 4px; }}
QLabel#fail    {{ color: {DANGER}; font-size: 12px; }}
QLabel#url     {{ font-family: {MONO}; font-size: 13px; color: {INK}; }}
QLabel#stepnum {{ font-size: 15px; font-weight: 600; color: {MUTED}; }}
QFrame#offline {{ background: {SUNK}; border: none; border-top: 1px solid {LINE}; border-bottom: 1px solid {LINE}; }}
QFrame#drop {{ background: {SURFACE}; border: 1px solid {LINE_STRONG}; border-radius: 6px; }}
QFrame#drop:hover {{ border-color: {LINE_HOVER}; }}
QFrame#drop[over="true"] {{ background: {ACCENT_SOFT}; border-color: {ACCENT}; }}
QFrame#drop:disabled {{ background: {SUNK}; border-color: {LINE}; }}
QPushButton#rowlink {{ background: transparent; border: 1px solid transparent; border-radius: 4px; padding: 0 6px; min-width: 0;
    color: {ACCENT}; font-weight: 600; }}
QPushButton#rowlink:hover {{ text-decoration: underline; }}
QPushButton#rowlink:pressed {{ color: {ACCENT_PRESS}; }}
QPushButton#rowlink:disabled {{ color: {FAINT}; }}
QPushButton#rowlink[tone="danger"] {{ color: {MUTED}; }}
QPushButton#rowlink[tone="danger"]:hover {{ color: {DANGER}; }}
QPushButton#rowlink[kbd="true"] {{ border: 2px solid {ACCENT}; padding: 0 5px; }}
QPushButton#rowlink[tone="danger"][kbd="true"] {{ border-color: {DANGER}; }}
QPushButton#dangerfill {{ background: {DANGER}; border-color: {DANGER}; color: #FFFFFF; font-weight: 600; }}
QPushButton#dangerfill:hover {{ background: #9F2019; border-color: #9F2019; }}
QPushButton#dangerfill:pressed {{ background: #8F1E18; border-color: #8F1E18; }}
QPushButton#dangerfill[kbd="true"] {{ border: 2px solid {INK}; padding: 0 13px; }}
QPushButton#danger:pressed {{ background: {DANGER_SOFT}; }}
QPushButton#danger[kbd="true"] {{ border: 2px solid {DANGER}; padding: 0 13px; }}
QPushButton#phoneblock {{ background: transparent; border: 1px solid transparent; border-radius: 6px; padding: 0 12px;
    min-width: 0; text-align: left; }}
QPushButton#phoneblock:hover {{ background: {HOVER_FILL}; }}
QPushButton#phoneblock:pressed {{ background: {PRESS_FILL}; }}
QPushButton#phoneblock[kbd="true"] {{ border: 2px solid {ACCENT}; padding: 0 11px; }}
QPushButton#navflat {{ background: transparent; border: 1px solid transparent; border-radius: 6px; padding: 0 12px; min-width: 0;
    text-align: left; color: {INK2}; }}
QPushButton#navflat:hover {{ background: {HOVER_FILL}; color: {INK}; }}
QPushButton#navflat:pressed, QPushButton#navflat:checked {{ background: {PRESS_FILL}; color: {INK}; }}
QPushButton#navflat[kbd="true"] {{ border: 2px solid {ACCENT}; padding: 0 11px; }}
QPushButton#nav:pressed {{ background: {PRESS_FILL}; }}
QPushButton#phonecard {{ background: transparent; border: 1px solid transparent; border-radius: 6px; text-align: left; padding: 0; min-width: 0; }}
QPushButton#phonecard:hover {{ background: {HOVER_FILL}; }}
QPushButton#phonecard:pressed {{ background: {PRESS_FILL}; }}
QPushButton#phonecard[current="true"] {{ background: {SURFACE}; border-color: {LINE}; }}
QPushButton#phonecard[kbd="true"] {{ border: 2px solid {ACCENT}; }}
QFrame#panel {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 6px; }}
QFrame#codepanel {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 6px; }}
QFrame#threads {{ background: {PAPER}; border: none; border-right: 1px solid {LINE}; }}
QSplitter#smssplit::handle {{ background: transparent; }}
QSplitter#smssplit::handle:hover, QSplitter#smssplit::handle:pressed {{ background: {LINE_HOVER}; }}
QFrame#threadhead {{ background: {PAPER}; border: none; border-bottom: 1px solid {LINE}; }}
QFrame#composer {{ background: {PAPER}; border: none; border-top: 1px solid {LINE}; }}
QPushButton#thread {{ background: transparent; border: none; border-left: 2px solid transparent; border-radius: 0; text-align: left; padding: 0; min-width: 0; }}
QPushButton#thread:hover {{ background: {ROW_HOVER}; }}
QPushButton#thread:checked {{ background: {SURFACE}; border-left: 2px solid {ACCENT}; }}
QLabel#bubble_in  {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 10px; padding: 8px 12px; color: {INK}; }}
QLabel#bubble_out {{ background: {ACCENT_SOFT}; border: 1px solid {ACCENT_SOFT}; border-radius: 10px; padding: 8px 12px; color: {INK}; }}
QFrame#folderline {{ background: transparent; border: none; border-top: 1px solid {LINE}; }}
QLabel#navcount {{ color: {MUTED}; font-size: 12px; background: transparent; }}
QPlainTextEdit#compose {{ padding: 6px 8px; }}
QPlainTextEdit#compose:focus {{ border: 2px solid {ACCENT}; }}

QMenu {{ background: {SURFACE}; border: 1px solid {LINE_STRONG}; border-radius: 6px; padding: 4px; }}
QMenu::item {{ padding: 7px 32px 7px 32px; border-radius: 4px; background: transparent; }}
QMenu::item:selected {{ background: {ACCENT_SOFT}; color: {INK}; }}
QMenu::item:disabled {{ color: {FAINT}; }}
QMenu::indicator {{ width: 16px; height: 16px; margin-left: 10px; }}
QMenu::indicator:checked {{ image: url({I("check", ACCENT, 16)}); }}
QMenu::indicator:unchecked {{ image: none; }}
QMenu::right-arrow {{ image: url({I("chevron-right", MUTED, 12)}); width: 12px; height: 12px; margin-right: 10px; }}
QMenu::separator {{ height: 1px; background: {LINE}; margin: 4px 8px; }}
QMenu::icon {{ padding-left: 10px; }}

QToolTip {{ background: {INK}; color: #FFFFFF; border: none; border-radius: 4px; padding: 5px 8px; font-size: 12px; }}
"""


def apply(qapp):
    """Fusion 스타일 + 팔레트 + 스타일시트 + 키보드 초점 표시 + 메뉴 움직임 끄기."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QPalette
    from PySide6.QtWidgets import QApplication
    qapp.setStyle("Fusion")                   # Windows 10·11 모두 같은 모양 (windows11 스타일은 QSS와 어긋남)
    pal = qapp.palette()
    for role in (QPalette.Highlight, QPalette.Accent):
        pal.setColor(role, QColor(ACCENT))
    for role, c in ((QPalette.HighlightedText, "#FFFFFF"), (QPalette.Window, PAPER), (QPalette.Base, SURFACE),
                    (QPalette.AlternateBase, ROW_HOVER), (QPalette.Button, SURFACE), (QPalette.Text, INK),
                    (QPalette.WindowText, INK), (QPalette.ButtonText, INK), (QPalette.PlaceholderText, MUTED),
                    (QPalette.Mid, LINE_STRONG), (QPalette.Dark, LINE_STRONG), (QPalette.Light, SURFACE),
                    (QPalette.ToolTipBase, INK), (QPalette.ToolTipText, "#FFFFFF"), (QPalette.Link, ACCENT)):
        pal.setColor(role, QColor(c))
    for role in (QPalette.Text, QPalette.WindowText, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, role, QColor(FAINT))
    qapp.setPalette(pal)
    for eff in (Qt.UI_AnimateMenu, Qt.UI_FadeMenu, Qt.UI_AnimateCombo):
        QApplication.setEffectEnabled(eff, False)
    qapp.setStyleSheet(_qss())
    qapp._deskhook_kbd = _kbd_filter()
    qapp.installEventFilter(qapp._deskhook_kbd)


def _kbd_filter():
    from PySide6.QtCore import QEvent, QObject, Qt
    from PySide6.QtWidgets import QAbstractButton, QComboBox

    class _KbdFocus(QObject):
        """Tab·Shift+Tab·단축키로 초점이 왔을 때만 kbd=true → QSS가 2px 테두리를 그린다(마우스 클릭엔 안 그림)."""
        REASONS = (Qt.TabFocusReason, Qt.BacktabFocusReason, Qt.ShortcutFocusReason)

        def eventFilter(self, obj, ev):
            t = ev.type()
            if t in (QEvent.FocusIn, QEvent.FocusOut) and isinstance(obj, (QAbstractButton, QComboBox)):
                on = t == QEvent.FocusIn and ev.reason() in self.REASONS
                if bool(obj.property("kbd")) != on:
                    obj.setProperty("kbd", on)
                    obj.style().unpolish(obj)
                    obj.style().polish(obj)
                    obj.update()
            return False
    return _KbdFocus()
