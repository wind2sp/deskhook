"""주 창: 왼쪽(폰 카드 + 메뉴) + 오른쪽 내용. 상태는 app.state(그룹 상태)를 그대로 그린다.

배치는 docs/design-plan-v2.md: 사이드바 맨 위 폰 카드, 한 줄 페이지 머리, 앱 타일이 붙은 알림,
대화형 문자, 폰-PC 나무, 코드 패널. 장식 대신 구조·기기·정체성·글자 위계로 밋밋함을 던다.
"""
from __future__ import annotations

import re
import socket
import time
from pathlib import Path

from PySide6.QtCore import QEvent, QStringListModel, QPoint, QPointF, QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QActionGroup, QColor, QDesktopServices, QGuiApplication, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QSplitter, QBoxLayout, QButtonGroup, QCheckBox, QCompleter, QFileDialog, QFrame, QHBoxLayout, QLabel,
                               QMainWindow, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QStackedWidget,
                               QVBoxLayout, QWidget)

from .. import __version__, i18n
from ..bridge import PORT, lan_ips_ranked, primary_ip
from ..common import HOMEPAGE, REPO, human_size, open_folder, overlaps_app, resource
from ..i18n import tr
from ..state import norm_num
from . import art, icons, theme
from .widgets import (AboutDialog, DropArea, Dot, ElideLabel, EmptyState, OfflineBar, RowList, ZMenu, app_icon,
                      button, field, label, notice, repolish)

PAGES = ("notifs", "sms", "files", "clip", "link")
NAV_ICON = {"notifs": "bell", "sms": "message", "files": "file", "clip": "clipboard", "link": "link"}


# ------------------------------------------------------------------ 작은 도우미
def _hbox(*items, spacing=8) -> QHBoxLayout:
    h = QHBoxLayout()
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(spacing)
    for w in items:
        if w is None:
            h.addStretch(1)
        elif isinstance(w, int):
            h.addSpacing(w)
        elif isinstance(w, QHBoxLayout):
            h.addLayout(w)
        else:
            h.addWidget(w)
    return h


def _hm(ms) -> str:
    try:
        return time.strftime("%H:%M", time.localtime(float(ms) / 1000))
    except (TypeError, ValueError):
        return ""


def _when(ms) -> str:
    """오늘이면 시:분, 아니면 날짜."""
    return _hm(ms) if _day_key(ms) == time.strftime("%Y-%m-%d") else _day_label(ms)


def _day_key(ms) -> str:
    try:
        return time.strftime("%Y-%m-%d", time.localtime(float(ms) / 1000))
    except (TypeError, ValueError):
        return ""


def _day_label(ms) -> str:
    k = _day_key(ms)
    today = time.strftime("%Y-%m-%d")
    yest = time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400))
    if k == today:
        return tr("date.today")
    if k == yest:
        return tr("date.yesterday")
    t = time.localtime(float(ms) / 1000)
    return tr("date.md", m=t.tm_mon, d=t.tm_mday)


def _overline(text: str) -> QLabel:
    lb = label(text, "overline")
    lb.setContentsMargins(0, 16, 0, 6)
    lb.setProperty("plain", True)
    return lb


def _with_days(items: list[dict], make, key="time") -> list[QWidget]:
    """최신이 위, 날짜가 바뀔 때마다 '오늘·어제·12월 11일' 머리."""
    out, last = [], None
    for it in items:
        d = _day_key(it.get(key))
        if d != last:
            out.append(_overline(_day_label(it.get(key))))
            last = d
        out.append(make(it))
    return out


def _clear(box, group=None):
    """레이아웃 비우기(지운 위젯이 남아 겹쳐 그려지지 않게 숨기고 떼어 낸 뒤 지운다)."""
    while box.count():
        w = box.takeAt(0).widget()
        if w:
            if group is not None and isinstance(w, QPushButton):
                group.removeButton(w)
            w.hide()
            w.setParent(None)
            w.deleteLater()


def _num(text: str, width: int | None = None) -> QLabel:
    lb = label(text, "num")
    lb.setAlignment(Qt.AlignRight | Qt.AlignTop)
    if width:
        lb.setFixedWidth(width)
    return lb


def _pix(pm: QPixmap, w: int, h: int | None = None) -> QLabel:
    lb = QLabel()
    lb.setPixmap(pm)
    lb.setFixedSize(w, h or w)
    return lb


_norm = norm_num
_NOT_SENDER = {"web발신", "국외발신", "국제발신", "해외발신", "광고", "(광고)", "알림", "안내", "공지", "인증", "인증번호", "무료수신거부"}


def _notif_preview(text: str, lines: int = 2, chars: int = 160) -> str:
    """알림 목록에 접어 보일 앞부분: 빈 줄은 빼고 두 줄, 길면 글자 수로 자른다. 다 들어가면 원문 그대로."""
    kept = [x for x in text.splitlines() if x.strip()]
    short = "\n".join(kept[:lines])
    if len(short) > chars:
        short = short[:chars].rstrip()
    if short == text.strip():
        return text
    return short.rstrip(".…") + "…"


def _sender_label(body: str) -> str:
    """'[Web발신]\n[SKT] ...'에서 보낸 곳(SKT). 연락처에 없는 번호의 이름 대신 쓴다."""
    for x in re.findall(r"[\[【]([^\]】\n]{1,16})[\]】]", (body or "")[:80]):
        x = x.strip()
        if x and x.replace(" ", "").lower() not in _NOT_SENDER and not x.isdigit():
            return x
    return ""


def _col_width(widget: QWidget, keys: list[str], extra: int = 8) -> int:
    """네 언어 문구 중 가장 긴 것 기준 열 폭."""
    import json
    fm = widget.fontMetrics()
    best = 0
    for lang in i18n.LANGS:
        try:
            d = json.loads(resource("deskhook_app", "locales", f"{lang}.json").read_text("utf-8"))
        except (OSError, ValueError):
            continue
        for k in keys:
            best = max(best, fm.horizontalAdvance(d.get(k, "")))
    return best + extra


class Art(QWidget):
    """그림 한 장(art 함수)을 그리는 칸."""

    def __init__(self, w: int, h: int, draw):
        super().__init__()
        self.setFixedSize(w, h)
        self._draw = draw
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

    def set_draw(self, draw):
        self._draw = draw
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        self._draw(p, QRectF(self.rect()))
        p.end()


class TimerLine(QWidget):
    """코드 남은 시간: 2px 선이 1초마다 줄어든다(움직임 = 실제 상태 변화)."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(2)
        self.frac = 1.0

    def set_frac(self, f: float):
        self.frac = max(0.0, min(1.0, f))
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(theme.PROGRESS_TRACK))
        w = int(self.width() * self.frac)
        p.fillRect(0, 0, w, 2, QColor(theme.ACCENT if self.frac > 0.1 else theme.MUTED))
        p.end()


class Page(QWidget):
    """한 줄 머리(제목 + 요약 + 오른쪽 동작) → (연결 안 됨 줄) → 내용."""

    def __init__(self, title_key: str, on_connect=None):
        super().__init__()
        self.setObjectName("page")
        v = QVBoxLayout(self)
        v.setContentsMargins(32, 22, 32, 20)
        v.setSpacing(0)
        self.head = QHBoxLayout()
        self.head.setSpacing(10)
        t = label(tr(title_key), "title")
        self.head.addWidget(t, 0, Qt.AlignBaseline)
        self.sub = label("", "caption")
        self.head.addWidget(self.sub, 0, Qt.AlignBaseline)
        self.head.addStretch(1)
        v.addLayout(self.head)
        v.addSpacing(16)
        self.offline = OfflineBar(on_connect) if on_connect else None
        if self.offline:
            v.addWidget(self.offline)
            self.offline_gap = QWidget()
            self.offline_gap.setFixedHeight(16)
            v.addWidget(self.offline_gap)
        self.v = v

    def set_offline(self, paired: bool, connected: bool, phone: str):
        if self.offline:
            self.offline.show_for(paired, connected, phone)
            self.offline_gap.setVisible(not connected)


class HoverRow(QWidget):
    """마우스를 올리거나 안에 초점이 있을 때만 보이는 단추(✕ 등)를 가진 행."""

    def __init__(self):
        super().__init__()
        self.hover_only: list[QWidget] = []

    def enterEvent(self, e):
        for w in self.hover_only:
            w.setVisible(True)
        super().enterEvent(e)

    def leaveEvent(self, e):
        for w in self.hover_only:
            if not w.hasFocus():
                w.setVisible(False)
        super().leaveEvent(e)


def _row(margins=(8, 12, 8, 12), hover=False) -> tuple[QWidget, QHBoxLayout]:
    w = HoverRow() if hover else QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(*margins)
    h.setSpacing(12)
    return w, h


class PeerTree(QWidget):
    """연결 화면: 폰에서 내려오는 줄기와 PC 행마다 들어가는 가지. 지금 쓰는 PC 길은 파랑, 끊긴 PC는 점선."""

    GUTTER = 40

    def __init__(self):
        super().__init__()
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(self.GUTTER, 0, 0, 0)
        self.box.setSpacing(0)
        self.rows: list[tuple[QWidget, str]] = []        # (행, 'active'·'on'·'off'·'add')

    def set_rows(self, rows: list[tuple[QWidget, str]]):
        _clear(self.box)
        self.rows = rows
        for w, _ in rows:
            self.box.addWidget(w)
        self.update()

    def paintEvent(self, e):
        if not self.rows:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        x = 20.5
        ys = [w.geometry().center().y() for w, _ in self.rows]
        active_i = next((i for i, (_, k) in enumerate(self.rows) if k == "active"), None)
        # 줄기
        p.setPen(QPen(QColor(theme.TREE), 1))
        p.drawLine(QPointF(x, 0), QPointF(x, ys[-1]))
        if active_i is not None:
            p.setPen(QPen(QColor(theme.ACCENT), 1.5))
            p.drawLine(QPointF(x, 0), QPointF(x, ys[active_i]))
        for (w, kind), y in zip(self.rows, ys):
            if kind == "active":
                pen = QPen(QColor(theme.ACCENT), 1.5)
            elif kind in ("off", "add"):
                pen = QPen(QColor(theme.FAINT), 1, Qt.CustomDashLine)
                pen.setDashPattern([2, 3])
            else:
                pen = QPen(QColor(theme.TREE), 1)
            p.setPen(pen)
            path = QPainterPath(QPointF(x, y - 8))
            path.quadTo(QPointF(x, y), QPointF(x + 8, y))
            path.lineTo(QPointF(self.GUTTER - 4, y))
            p.drawPath(path)
        p.end()


# ================================================================== 주 창
class MainWindow(QMainWindow):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.cfg = app.cfg
        self.setWindowIcon(app_icon())
        from .. import taskbar
        taskbar.apply(int(self.winId()))      # 작업 표시줄이 기본 창 아이콘을 보이지 않게
        self.resize(980, 660)
        self.setMinimumSize(780, 540)
        self.setAcceptDrops(True)
        self._add_pc_open = False
        self._notifs_seen_at = 0          # 알림 화면을 마지막으로 본 때(새 알림 점 기준)
        self._notif_open: set[str] = set()   # 내용을 펼쳐 둔 알림 key(새로 그려도 유지)
        self._thread = None                # 열린 문자 대화(정규화한 번호), "" = 새 문자
        self._thread_seen: dict[str, int] = {}

        root = QWidget()
        root.setObjectName("page")
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(self._sidebar())
        self.stack = QStackedWidget()
        self.pages = {}
        for key, make in (("notifs", self._notifs_page), ("sms", self._sms_page), ("files", self._files_page),
                          ("clip", self._clip_page), ("link", self._link_page)):
            self.pages[key] = make()
            self.stack.addWidget(self.pages[key])
        h.addWidget(self.stack, 1)
        self.setCentralWidget(root)

        self._tick = QTimer(self)
        self._tick.setInterval(1000)
        self._tick.timeout.connect(self._refresh_code)
        self._tick.start()
        self._seen_timer = QTimer(self)
        self._seen_timer.setSingleShot(True)
        self._seen_timer.timeout.connect(self._mark_notifs_seen)
        self.refresh()
        self.go("link" if not self.app.paired() else "notifs")

    # ------------------------------------------------------------ 사이드바
    def _sidebar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("sidebar")
        bar.setFixedWidth(208)
        v = QVBoxLayout(bar)
        v.setContentsMargins(12, 14, 12, 14)
        v.setSpacing(2)
        logo = QLabel()
        pm = QPixmap(str(resource("assets", "app.png")))
        if not pm.isNull():
            logo.setPixmap(pm.scaled(18, 18, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        logo.setFixedSize(18, 18)
        brand = QWidget()
        brand.setLayout(_hbox(6, logo, label("Deskhook", "brand"), None, spacing=8))
        brand.setFixedHeight(24)
        v.addWidget(brand)
        v.addSpacing(12)
        # 폰 카드 — 앱 어디서나 "지금 어떤 폰과 함께인지"
        self.card = QPushButton()
        self.card.setObjectName("phonecard")
        self.card.setCursor(Qt.PointingHandCursor)
        self.card.setFixedHeight(76)
        self.card.clicked.connect(lambda: self.go("link"))
        ch = QHBoxLayout(self.card)
        ch.setContentsMargins(12, 0, 8, 0)
        ch.setSpacing(12)
        self._card_state = ("none", False)
        self.card_art = Art(24, 40, lambda p, r: art.draw_phone(p, r, *self._card_state))
        ch.addWidget(self.card_art)
        cv = QVBoxLayout()
        cv.setSpacing(1)
        cv.addStretch(1)
        self.card_name = ElideLabel(kind="h3", mode=Qt.ElideRight)
        self.card_dot = Dot(False)
        self.card_state = label("", "caption")
        self.card_pcs = label("", "caption")
        cv.addWidget(self.card_name)
        cv.addLayout(_hbox(self.card_dot, self.card_state, None, spacing=5))
        cv.addWidget(self.card_pcs)
        cv.addStretch(1)
        ch.addLayout(cv, 1)
        for w in (self.card_name, self.card_dot, self.card_state, self.card_pcs):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        v.addWidget(self.card)
        v.addSpacing(10)
        line = QFrame()
        line.setObjectName("line")
        v.addWidget(line)
        v.addSpacing(10)
        self.nav, self.nav_count, self.nav_new = {}, {}, {}
        group = QButtonGroup(self)
        group.setExclusive(True)
        for key in PAGES:
            b = button(tr(f"nav.{key}"), "nav", lambda _c=False, k=key: self.go(k), icon=NAV_ICON[key])
            b.setCheckable(True)
            b.setFixedHeight(theme.H_NAV)
            bl = QHBoxLayout(b)
            bl.setContentsMargins(0, 0, 12, 0)
            bl.setSpacing(6)
            bl.addStretch(1)
            new = QLabel()
            new.setFixedSize(6, 6)
            new.setStyleSheet(f"background: {theme.NEW}; border-radius: 3px;")
            new.hide()
            cnt = label("", "navcount")
            for w in (new, cnt):
                w.setAttribute(Qt.WA_TransparentForMouseEvents)
            bl.addWidget(new, 0, Qt.AlignVCenter)
            bl.addWidget(cnt)
            self.nav_count[key], self.nav_new[key] = cnt, new
            group.addButton(b)
            self.nav[key] = b
            v.addWidget(b)
        v.addStretch(1)
        self.update_btn = button("", "badge", lambda: self.app.updates.ask(), icon="update", icon_px=14)
        self.update_btn.setVisible(False)
        v.addWidget(self.update_btn)
        v.addSpacing(6)
        more = button(tr("top.more"), "navflat", icon="sliders", icon_px=14)
        more.setFixedHeight(theme.H_FLAT)

        def open_menu():
            m = self._menu()
            m.exec(more.mapToGlobal(QPoint(0, -m.sizeHint().height() - 4)))
        more.clicked.connect(open_menu)
        v.addWidget(more)
        return bar

    def go(self, key: str):
        self.stack.setCurrentWidget(self.pages[key])
        self.nav[key].setChecked(True)
        for k, b in self.nav.items():
            b.setIcon(icons.icon(NAV_ICON[k], theme.ACCENT if k == key else theme.INK2, 16))
        self.card.setProperty("current", key == "link")
        repolish(self.card)
        if key == "link":
            self._refresh_code()
        if key == "notifs":
            self._seen_timer.start(1500)      # 바로 지우면 어떤 것이 새것이었는지 볼 틈이 없다
        if key == "sms" and self._thread:
            self._thread_seen[self._thread] = int(time.time() * 1000)

    def _mark_notifs_seen(self):
        if self.stack.currentWidget() is self.pages["notifs"]:
            self._notifs_seen_at = int(time.time() * 1000)
            self.refresh()

    def set_update(self, version: str, important: bool):
        self.update_btn.setText(tr("upd.menu_install", new=version))
        self.update_btn.setProperty("important", bool(important))
        self.update_btn.setIcon(icons.icon("update", theme.WARN if important else theme.ACCENT, 14))
        repolish(self.update_btn)
        self.update_btn.setVisible(True)

    def _menu(self):
        m = ZMenu("", self)
        lang = m.sub(tr("menu.language"))
        g = QActionGroup(lang)
        for code, name in i18n.LANGS.items():
            a = lang.addAction(name)
            a.setCheckable(True)
            a.setChecked(i18n.current() == code)
            g.addAction(a)
            a.triggered.connect(lambda _c=False, c=code: self.app.set_language(c))
        a = m.addAction(tr("menu.autostart"))
        a.setCheckable(True)
        a.setChecked(bool(self.cfg.get("autostart", True)))
        a.triggered.connect(self.app.set_autostart)
        m.addSeparator()
        if not getattr(self.app.updates, "pending", None):
            m.addAction(tr("menu.check_update"), lambda: self.app.updates.check(manual=True))
        a = m.addAction(tr("menu.auto_update"))
        a.setCheckable(True)
        a.setChecked(self.cfg.get("update_check", True))
        a.triggered.connect(lambda c: self._set_cfg("update_check", c))
        m.addSeparator()
        m.addAction(tr("menu.homepage"), lambda: QDesktopServices.openUrl(QUrl(HOMEPAGE)))
        m.addAction(tr("menu.github"), lambda: QDesktopServices.openUrl(QUrl(REPO)))
        m.addAction(tr("menu.about") + "\t" + __version__, self._about)
        m.addSeparator()
        m.addAction(tr("tray.quit"), self.app.quit_app)
        return m

    def _split_done(self):
        """문자 목록 폭을 바꾼 뒤: 폭을 남기고, 말풍선 최대 폭을 새 대화 폭에 맞춰 다시 그린다."""
        self._set_cfg("sms_list_w", self.sms_split.sizes()[0])
        self._fill_sms()

    def _set_cfg(self, k, v):
        self.cfg[k] = v
        self.cfg.save()

    def _about(self):
        AboutDialog(self, __version__, HOMEPAGE, REPO).exec()

    # ------------------------------------------------------------ 알림
    def _notifs_page(self) -> QWidget:
        p = Page("nav.notifs")
        self.clear_btn = button(tr("notif.clear_all"), "flat", self._dismiss_all)
        p.head.addWidget(self.clear_btn)
        self.notif_empty = EmptyState()
        self.notif_rows = RowList()
        p.v.addWidget(self.notif_empty)
        p.v.addWidget(self.notif_rows, 1)
        self.notif_spacer = QWidget()
        p.v.addWidget(self.notif_spacer, 1)
        return p

    def _notif_row(self, n: dict) -> QWidget:
        w, h = _row(hover=True)
        h.setAlignment(Qt.AlignTop)
        new = QLabel()
        new.setFixedSize(12, 32)
        if (n.get("time") or 0) > self._notifs_seen_at:
            pm = QPixmap(12, 32)
            pm.fill(Qt.transparent)
            pp = QPainter(pm)
            pp.setRenderHint(QPainter.Antialiasing)
            pp.setPen(Qt.NoPen)
            pp.setBrush(QColor(theme.NEW))
            pp.drawEllipse(QRectF(3, 13, 6, 6))
            pp.end()
            new.setPixmap(pm)
        h.addWidget(new, 0, Qt.AlignTop)
        appname = n.get("app") or n.get("pkg") or "?"
        if n.get("sms_from"):
            tile = art.tile_pixmap("sms", color=theme.ACCENT, icon="message")
        else:
            tile = art.tile_pixmap(n.get("pkg") or appname, appname)
        h.addWidget(_pix(tile, 32), 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(2)
        top = QHBoxLayout()
        top.setSpacing(8)
        t = ElideLabel(kind="h3", mode=Qt.ElideRight)
        t.setText(n.get("title") or appname)
        top.addWidget(t, 1)
        col.addLayout(top)
        meta = label(appname, "caption")
        col.addWidget(meta)
        if n.get("text"):
            full = n["text"]
            short = _notif_preview(full)
            key = n["key"]
            body = label(full if key in self._notif_open else short, "body2", True)
            body.setTextInteractionFlags(Qt.TextSelectableByMouse)
            col.addWidget(body)
            if short != full:
                # 긴 내용은 접어 두고, '더 보기'나 본문을 누르면 펼친다(글자를 고르는 중이면 그대로).
                more = button("", "rowlink")
                def _sync(b=body, m=more, k=key):
                    o = k in self._notif_open
                    b.setText(full if o else short)
                    m.setText(tr("notif.less") if o else tr("notif.more"))
                def _toggle(_c=False, b=body, k=key):
                    if b.hasSelectedText():
                        return
                    self._notif_open.symmetric_difference_update({k})
                    _sync()
                more.clicked.connect(_toggle)
                body.setCursor(Qt.PointingHandCursor)
                orig = body.mouseReleaseEvent
                def _release(e, _o=orig):
                    _o(e)
                    if e.button() == Qt.LeftButton:
                        _toggle()
                body.mouseReleaseEvent = _release
                _sync()
                ml = QHBoxLayout()
                ml.setContentsMargins(0, 0, 0, 0)
                ml.addWidget(more)
                ml.addStretch(1)
                col.addLayout(ml)
        h.addLayout(col, 1)
        h.addWidget(_num(_hm(n.get("time")), 44), 0, Qt.AlignTop)
        acts = QWidget()
        acts.setFixedWidth(96)
        al = QHBoxLayout(acts)
        al.setContentsMargins(0, 0, 0, 0)
        al.setSpacing(2)
        al.addStretch(1)
        if n.get("sms_from"):
            al.addWidget(button(tr("notif.reply"), "rowlink", lambda _c=False, x=n: self.reply_to(x["sms_from"])))
        x = button("", "icon", lambda _c=False, k=n["key"]: self.app.dismiss(k), icon="close", icon_px=14)
        x.setToolTip(tr("notif.dismiss"))
        x.hide()
        w.hover_only.append(x)
        al.addWidget(x)
        h.addWidget(acts, 0, Qt.AlignTop)
        return w

    def _fill_notifs(self):
        items = sorted(self.app.state.notif_list(), key=lambda n: n.get("time") or 0, reverse=True)
        p = self.pages["notifs"]
        p.sub.setText(tr("page.notifs_last", time=_hm(items[0].get("time"))) if items else "")
        self.notif_rows.set_rows(_with_days(items, self._notif_row))
        if not self.app.paired():
            self.notif_empty.show_state("faint", tr("empty.nophone_title"), tr("notif.need_pair"),
                                        tr("empty.connect_btn"), lambda: self.go("link"), scene="notifs")
        else:
            self.notif_empty.show_state("", tr("empty.notifs_title"), tr("empty.notifs_text"), scene="notifs")
        self.notif_empty.setVisible(not items)
        self.notif_spacer.setVisible(not items)
        self.notif_rows.setVisible(bool(items))
        self.clear_btn.setVisible(bool(items))
        self.nav_count["notifs"].setText(str(len(items)) if items else "")
        has_new = any((n.get("time") or 0) > self._notifs_seen_at for n in items)
        self.nav_new["notifs"].setVisible(has_new)
        return has_new

    def _dismiss_all(self):
        for n in self.app.state.notif_list():
            self.app.dismiss(n["key"])

    # ------------------------------------------------------------ 문자 (대화)
    def _sms_page(self) -> QWidget:
        p = Page("nav.sms", on_connect=lambda: self.go("link"))
        p.head.addWidget(button(tr("sms.new"), "flat", self._new_thread, icon="plus", icon_px=14))
        self.sms_stack = QStackedWidget()
        # 빈 상태
        ew = QWidget()
        ev = QVBoxLayout(ew)
        ev.setContentsMargins(0, 0, 0, 0)
        self.sms_empty = EmptyState()
        ev.addWidget(self.sms_empty)
        ev.addStretch(1)
        self.sms_stack.addWidget(ew)
        # 대화판: 목록 | 대화
        board = QFrame()
        board.setObjectName("panel")
        bh = QHBoxLayout(board)
        bh.setContentsMargins(0, 0, 0, 0)
        bh.setSpacing(0)
        # 목록과 대화 사이 경계를 끌어 목록 폭을 바꾼다(폭은 설정에 남긴다)
        split = QSplitter(Qt.Horizontal)
        split.setObjectName("smssplit")
        split.setHandleWidth(5)
        split.setChildrenCollapsible(False)
        self.sms_split = split
        tl = QFrame()
        tl.setObjectName("threads")
        tl.setMinimumWidth(180)
        tl.setMaximumWidth(520)
        tv = QVBoxLayout(tl)
        tv.setContentsMargins(0, 0, 0, 0)
        tv.setSpacing(0)
        self.thread_scroll = QScrollArea()
        self.thread_scroll.setObjectName("rows")
        self.thread_scroll.setWidgetResizable(True)
        self.thread_scroll.setFrameShape(QFrame.NoFrame)
        self.thread_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        tb = QWidget()
        tb.setObjectName("rowsbody")
        self.thread_box = QVBoxLayout(tb)
        self.thread_box.setContentsMargins(0, 0, 0, 0)
        self.thread_box.setSpacing(0)
        self.thread_scroll.setWidget(tb)
        self.thread_find = field(tr("sms.find"))
        self.thread_find.setObjectName("threadfind")
        self.thread_find.textChanged.connect(lambda _t: self._fill_sms())
        fw = QWidget()
        fl = QHBoxLayout(fw)
        fl.setContentsMargins(8, 8, 8, 8)
        fl.addWidget(self.thread_find)
        tv.addWidget(fw)
        tv.addWidget(self.thread_scroll)
        self.thread_group = QButtonGroup(self)
        split.addWidget(tl)
        view = QWidget()
        vv = QVBoxLayout(view)
        vv.setContentsMargins(0, 0, 0, 0)
        vv.setSpacing(0)
        head = QFrame()
        head.setObjectName("threadhead")
        head.setFixedHeight(52)
        hh = QHBoxLayout(head)
        hh.setContentsMargins(16, 0, 16, 0)
        hh.setSpacing(8)
        self.th_name = label("", "h3")
        self.th_num = label("", "caption")
        self.th_to = field(tr("sms.to_hint2"))
        self.to_model = QStringListModel(self)
        comp = QCompleter(self.to_model, self)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        comp.setFilterMode(Qt.MatchContains)
        comp.setMaxVisibleItems(8)
        self.th_to.setCompleter(comp)
        hh.addWidget(self.th_name)
        hh.addWidget(self.th_num)
        hh.addWidget(self.th_to, 1)
        hh.addStretch(1)
        vv.addWidget(head)
        self.bubble_scroll = QScrollArea()
        self.bubble_scroll.setObjectName("rows")
        self.bubble_scroll.setWidgetResizable(True)
        self.bubble_scroll.setFrameShape(QFrame.NoFrame)
        self.bubble_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        bb = QWidget()
        bb.setObjectName("rowsbody")
        self.bubble_box = QVBoxLayout(bb)
        self.bubble_box.setContentsMargins(16, 8, 16, 12)
        self.bubble_box.setSpacing(4)
        self.bubble_scroll.setWidget(bb)
        vv.addWidget(self.bubble_scroll, 1)
        comp = QFrame()
        comp.setObjectName("composer")
        cv = QVBoxLayout(comp)
        cv.setContentsMargins(12, 10, 12, 8)
        cv.setSpacing(4)
        self.sms_body = QPlainTextEdit()
        self.sms_body.setObjectName("compose")
        self.sms_body.setPlaceholderText(tr("sms.body_hint"))
        self.sms_body.setFixedHeight(40)
        self.sms_body.textChanged.connect(self._sms_changed)
        self.sms_body.installEventFilter(self)
        self.sms_send = button(tr("sms.send"), "primary", self._send_sms, icon="send")
        cv.addLayout(_hbox(self.sms_body, self.sms_send))
        self.sms_len = label(tr("sms.chars", n=0), "faintcap")
        cv.addLayout(_hbox(self.sms_len, None, label(tr("sms.enter_hint"), "faintcap")))
        vv.addWidget(comp)
        view.setMinimumWidth(320)
        split.addWidget(view)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        w0 = int(self.cfg.get("sms_list_w") or 240)
        split.setSizes([w0, 900])
        self._split_save = QTimer(self, singleShot=True, interval=300, timeout=self._split_done)
        split.splitterMoved.connect(lambda *_: self._split_save.start())
        bh.addWidget(split, 1)
        self.sms_stack.addWidget(board)
        p.v.addWidget(self.sms_stack, 1)
        return p

    def eventFilter(self, obj, e):
        if obj is self.sms_body and e.type() == QEvent.KeyPress and e.key() in (Qt.Key_Return, Qt.Key_Enter) \
                and not (e.modifiers() & Qt.ShiftModifier):
            self._send_sms()
            return True
        return super().eventFilter(obj, e)

    def _threads(self) -> dict[str, dict]:
        """대화 묶기. 폰 문자함(sms_hist)이 있으면 그것이 기준이고, 알림에서 받은 문자·PC에서 보낸 기록은
        문자함에 없는 것(RCS 채팅, 아직 보내는 중·실패)만 더한다."""
        st = self.app.state
        th: dict[str, dict] = {}

        def thread(num: str) -> dict:
            k = _norm(num)
            return th.setdefault(k, {"num": num, "name": st.name_for(num), "msgs": [], "last_in": 0})

        seen_in, seen_out = set(), {}
        for m in st.sms_hist.values():
            t = thread(m["addr"])
            k = _norm(m["addr"])
            msg = {"dir": m["dir"], "body": m["body"], "time": m["time"]}
            if m["dir"] == "in":
                t["last_in"] = max(t["last_in"], m["time"])
                seen_in.add((k, m["body"].strip()))
            else:
                seen_out.setdefault((k, m["body"].strip()), []).append(msg)
            t["msgs"].append(msg)
        for m in st.sms_in.values():
            k = _norm(m["from"])
            if (k, m["body"].strip()) in seen_in:
                continue
            t = thread(m["from"])
            if not t["name"] and m.get("name") and _norm(m["name"]) != k:
                t["name"] = m["name"]
            t["msgs"].append({"dir": "in", "body": m["body"], "time": m["time"]})
            t["last_in"] = max(t["last_in"], m["time"])
        for e in st.sms_log:
            k = _norm(e.get("to", ""))
            if not k:
                continue
            same = [x for x in seen_out.get((k, (e.get("body") or "").strip()), [])
                    if abs(x["time"] - (e.get("time") or 0)) < 600_000 and "by" not in x]
            if same:                                   # 문자함에 이미 있음 → 어느 PC가 보냈는지만 붙인다
                same[0].update(by=e.get("by"), state=e.get("state", ""), entry=e)
                continue
            thread(e.get("to", ""))["msgs"].append({"dir": "out", "body": e.get("body", ""), "time": e.get("time") or 0,
                                                     "state": e.get("state", ""), "by": e.get("by"), "entry": e})
        for t in th.values():
            if not t["name"]:                          # 연락처에 없는 번호(회사·안내 문자): 본문의 [보낸 곳]
                for m in reversed(sorted(t["msgs"], key=lambda m: m["time"])):
                    if m["dir"] == "in" and (lb := _sender_label(m["body"])):
                        t["name"], t["guess"] = lb, True
                        break
            t["msgs"].sort(key=lambda m: m["time"])
            t["last"] = t["msgs"][-1]["time"] if t["msgs"] else 0
        return dict(sorted(th.items(), key=lambda kv: kv[1]["last"], reverse=True))

    def _to_number(self, text: str) -> str:
        """받는 사람 칸: '이름 · 번호'를 고르면 번호, 이름만 쓰면 연락처의 첫 번호, 아니면 쓴 그대로."""
        if " · " in text:
            return text.rsplit(" · ", 1)[1].strip()
        for name, num in self.app.state.contact_list:
            if name == text:
                return num
        return text

    def _new_thread(self):
        self.to_model.setStringList([f"{n} · {p}" for n, p in self.app.state.contact_list])
        self._thread = ""
        self.go("sms")
        self.refresh()
        self.th_to.setFocus()

    def _open_thread(self, k: str):
        self._thread = k
        self._thread_seen[k] = int(time.time() * 1000)
        self.refresh()
        self.sms_body.setFocus()

    def reply_to(self, number: str):
        self._thread = _norm(number)
        self._reply_num = number
        self.go("sms")
        self.refresh()
        self.sms_body.setFocus()

    def _sms_changed(self):
        n = len(self.sms_body.toPlainText())
        self.sms_len.setText(tr("sms.chars", n=n))
        lines = max(1, int(self.sms_body.document().size().height()))
        self.sms_body.setFixedHeight(max(40, min(120, 18 * lines + 22)))

    def _send_sms(self):
        if self._thread:
            th = self._threads().get(self._thread)
            to = th["num"] if th else getattr(self, "_reply_num", self._thread)
        else:
            to = self._to_number(self.th_to.text().strip())
        body = self.sms_body.toPlainText().strip()
        if not to or not body:
            notice(self, "warning", tr("sms.need_both"))
            return
        if not self.app.bridge.send_sms(to, body):
            notice(self, "warning", tr("common.not_connected"))
            return
        self.sms_body.clear()
        self._thread = _norm(to)
        self.th_to.clear()

    def _retry_sms(self, e: dict):
        self.sms_body.setPlainText(e.get("body", ""))
        self.sms_body.setFocus()

    def _thread_row(self, k: str, t: dict) -> QPushButton:
        b = QPushButton()
        b.setObjectName("thread")
        b.setCheckable(True)
        b.setCursor(Qt.PointingHandCursor)
        b.setFixedHeight(58)
        b.clicked.connect(lambda _c=False, kk=k: self._open_thread(kk))
        h = QHBoxLayout(b)
        h.setContentsMargins(12, 0, 10, 0)
        h.setSpacing(10)
        name = t["name"] or t["num"]
        tile = art.tile_pixmap(k, name, 28, icon=None if t["name"] and not t.get("guess") else "phone")
        h.addWidget(_pix(tile, 28))
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addStretch(1)
        n = ElideLabel(kind="h3", mode=Qt.ElideRight)
        n.setText(name)
        last = t["msgs"][-1] if t["msgs"] else {}
        s = ElideLabel(kind="caption", mode=Qt.ElideRight)
        s.setText(last.get("body", "").replace("\n", " "))
        col.addWidget(n)
        col.addWidget(s)
        col.addStretch(1)
        h.addLayout(col, 1)
        right = QVBoxLayout()
        right.setSpacing(4)
        right.addStretch(1)
        right.addWidget(_num(_when(t["last"])))
        unread = t["last_in"] > self._thread_seen.get(k, 0) and k != self._thread
        dot = QLabel()
        dot.setFixedSize(6, 6)
        if unread:
            dot.setStyleSheet(f"background: {theme.NEW}; border-radius: 3px;")
        right.addWidget(dot, 0, Qt.AlignRight)
        right.addStretch(1)
        h.addLayout(right)
        for w in b.findChildren(QWidget):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        b.setChecked(k == self._thread)
        return b

    def _bubble(self, m: dict, maxw: int) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(3)
        out = m["dir"] == "out"
        b = label(m["body"], "bubble_out" if out else "bubble_in", True)
        b.setTextInteractionFlags(Qt.TextSelectableByMouse)
        b.setMaximumWidth(maxw)
        b.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
        meta = QHBoxLayout()
        meta.setSpacing(5)
        why_txt = ""
        if out:
            st = m.get("state", "")
            by = self.app.pc_name(m.get("by"))
            if st == "failed":
                meta.addWidget(label(f"{_hm(m['time'])} · {tr('sms.state.failed')}", "fail"))
                err = str((m.get("entry") or {}).get("err") or "")
                if err:
                    why = tr(f"sms.err.{err}")
                    why_txt = why if why != f"sms.err.{err}" else tr("sms.err.other", code=err)
                meta.addWidget(button(tr("sms.retry"), "rowlink", lambda _c=False, x=m["entry"]: self._retry_sms(x)))
            else:
                if st:
                    meta.addWidget(Dot(st == "sent"), 0, Qt.AlignVCenter)
                txt = _hm(m["time"]) + (f" · {tr('sms.by', pc=by)}" if by else "") + (f" · {tr(f'sms.state.{st}')}" if st else "")
                meta.addWidget(label(txt, "caption"))
        else:
            meta.addWidget(label(_hm(m["time"]), "caption"))
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        col = QVBoxLayout()
        col.setSpacing(3)
        col.addWidget(b, 0, Qt.AlignRight if out else Qt.AlignLeft)
        mw = QWidget()
        mw.setLayout(meta)
        col.addWidget(mw, 0, Qt.AlignRight if out else Qt.AlignLeft)
        if out:
            row.addStretch(1)
            row.addLayout(col)
        else:
            row.addLayout(col)
            row.addStretch(1)
        v.addLayout(row)
        if why_txt:
            # 대화 폭 전체를 받아 줄을 바꾼다(정렬 칸에 넣으면 좁게 잡혀 잘리고, 한 줄이면 대화 폭을 붙잡는다)
            wl = label(why_txt, "caption", True)
            wl.setAlignment(Qt.AlignRight)
            v.addWidget(wl)
        return w

    def _fill_sms(self):
        p = self.pages["sms"]
        th = self._threads()
        p.sub.setText(tr("page.sms_threads", n=len(th)) if th else "")
        if not th and self._thread is None:
            self.sms_empty.show_state("", tr("empty.sms_title"), tr("empty.sms_text"),
                                      tr("sms.new") if self.app.paired() else "", self._new_thread, scene="sms")
            self.sms_stack.setCurrentIndex(0)
            return
        self.sms_stack.setCurrentIndex(1)
        if self._thread is None or (self._thread and self._thread not in th and not hasattr(self, "_reply_num")):
            self._thread = next(iter(th)) if th else ""
        # 목록
        _clear(self.thread_box, self.thread_group)
        q = self.thread_find.text().strip().lower()
        qn = _norm(q)
        shown = 0
        for k, t in th.items():
            if q and q not in (t["name"] or "").lower() and not (qn and qn in k) and \
                    not any(q in m["body"].lower() for m in t["msgs"][-20:]):
                continue
            shown += 1
            if shown > 300:
                break
            b = self._thread_row(k, t)
            self.thread_group.addButton(b)
            self.thread_box.addWidget(b)
            ln = QFrame()
            ln.setObjectName("rowline")
            self.thread_box.addWidget(ln)
        self.thread_box.addStretch(1)
        # 대화
        cur = th.get(self._thread) if self._thread else None
        new = not self._thread
        self.th_to.setVisible(new)
        self.th_name.setVisible(not new)
        self.th_num.setVisible(not new)
        if cur:
            self.th_name.setText(cur["name"] or cur["num"])
            self.th_num.setText(cur["num"] if cur["name"] else "")
        elif self._thread:
            self.th_name.setText(getattr(self, "_reply_num", self._thread))
            self.th_num.setText("")
        _clear(self.bubble_box)
        st = self.app.state
        note = label(tr("sms.hist_note", d=st.settings.get("sms_log_days", 30)) if st.has_hist else tr("sms.in_note"),
                     "faintcap")
        note.setWordWrap(True)
        note.setAlignment(Qt.AlignCenter)
        self.bubble_box.addWidget(note)
        maxw = max(240, int((self.bubble_scroll.viewport().width() or 520) * 0.72))
        last_day, last_dir = None, None
        for m in (cur["msgs"][-300:] if cur else []):
            d = _day_key(m["time"])
            if d != last_day:
                o = label(_day_label(m["time"]), "overline")
                o.setAlignment(Qt.AlignCenter)
                o.setContentsMargins(0, 12, 0, 4)
                self.bubble_box.addWidget(o)
                last_day, last_dir = d, None
            if last_dir and last_dir != m["dir"]:
                self.bubble_box.addSpacing(8)
            self.bubble_box.addWidget(self._bubble(m, maxw))
            last_dir = m["dir"]
        self.bubble_box.addStretch(1)
        QTimer.singleShot(0, lambda: self.bubble_scroll.verticalScrollBar().setValue(
            self.bubble_scroll.verticalScrollBar().maximum()))
        self.sms_send.setEnabled(self.app.connected())

    # ------------------------------------------------------------ 파일
    def _files_page(self) -> QWidget:
        p = Page("nav.files", on_connect=lambda: self.go("link"))
        self.files_send = button(tr("files.send_btn"), "primary", self._pick_files, icon="send")
        p.head.addWidget(self.files_send)
        self.drop = DropArea(self._pick_files)
        self.drop.pick.hide()
        self.drop.setFixedHeight(64)
        p.v.addWidget(self.drop)
        p.v.addSpacing(8)
        self.file_empty = EmptyState()
        self.file_rows = RowList()
        p.v.addWidget(self.file_empty)
        p.v.addWidget(self.file_rows, 1)
        self.file_spacer = QWidget()
        p.v.addWidget(self.file_spacer, 1)
        fl = QFrame()
        fl.setObjectName("folderline")
        fl.setFixedHeight(44)
        ic = _pix(icons.pixmap("folder", theme.MUTED, 16), 16)
        self.folder_label = ElideLabel(kind="body2", mode=Qt.ElideMiddle)
        h = _hbox(ic, label(tr("files.folder"), "caption"), self.folder_label,
                  button(tr("files.open_folder"), "flat", self._open_folder),
                  button(tr("files.change_folder"), "flat", self._change_folder))
        h.setStretch(2, 1)
        h.setContentsMargins(0, 8, 0, 0)
        fl.setLayout(h)
        p.v.addWidget(fl)
        return p

    def _pick_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, tr("files.pick"))
        self.send_files(paths)

    def send_files(self, paths):
        paths = [p for p in paths if Path(p).is_file()]
        if not paths:
            return
        if not self.app.connected():
            notice(self, "warning", tr("common.not_connected"))
            return
        for p in paths:
            self.app.bridge.offer_file(p)
        self.app.notify(tr("files.sending", n=len(paths)))

    def _open_folder(self):
        d = Path(self.cfg["download_dir"])
        d.mkdir(parents=True, exist_ok=True)
        open_folder(d)

    def _change_folder(self):
        d = QFileDialog.getExistingDirectory(self, tr("files.change_folder"), self.cfg["download_dir"])
        if d and overlaps_app(d):
            notice(self, "warning", tr("files.folder_is_app"))
            return
        if d:
            self._set_cfg("download_dir", d)
            self.refresh()

    def _file_row(self, e: dict) -> QWidget:
        w, h = _row((8, 10, 8, 10))
        to_phone = e.get("dir") == "to_phone"
        name = e.get("name", "")
        mine = not to_phone and e.get("pc") == self.app.state.my_id
        path = Path(self.cfg["download_dir"]) / name
        thumb = None
        if mine and art.file_kind(name) == "photo" and path.is_file() and path.stat().st_size < 20_000_000:
            pm = QPixmap(str(path))
            if not pm.isNull():
                thumb = QPixmap(64, 64)
                thumb.setDevicePixelRatio(2)
                thumb.fill(Qt.transparent)
                pp = QPainter(thumb)
                pp.setRenderHint(QPainter.Antialiasing)
                clip = QPainterPath()
                clip.addRoundedRect(QRectF(0, 0, 32, 32), 6, 6)
                pp.setClipPath(clip)
                pp.drawPixmap(QRectF(0, 0, 32, 32), pm.scaled(64, 64, Qt.KeepAspectRatioByExpanding,
                                                               Qt.SmoothTransformation), QRectF(0, 0, 64, 64))
                pp.end()
        h.addWidget(_pix(thumb, 32) if thumb else _pix(art.file_tile_pixmap(name), 28, 32))
        col = QVBoxLayout()
        col.setSpacing(2)
        n = ElideLabel(mode=Qt.ElideMiddle)
        n.setText(name)
        col.addWidget(n)
        direction = tr("files.to_phone") if to_phone else tr("files.to_pc", pc=self.app.pc_name(e.get("pc")) or "PC")
        meta = QHBoxLayout()
        meta.setSpacing(6)
        meta.addWidget(_pix(icons.pixmap("to-phone" if to_phone else "to-pc", theme.MUTED, 12), 12))
        meta.addWidget(label(f"{direction}  ·  {human_size(int(e.get('size') or 0))}", "caption"))
        meta.addStretch(1)
        col.addLayout(meta)
        h.addLayout(col, 1)
        h.addWidget(_num(_hm(e.get("time")), 44))
        acts = QWidget()
        acts.setFixedWidth(108)
        al = QHBoxLayout(acts)
        al.setContentsMargins(0, 0, 0, 0)
        al.setSpacing(2)
        al.addStretch(1)
        if mine:
            al.addWidget(button(tr("files.open"), "rowlink",
                                lambda _c=False, f=path: QDesktopServices.openUrl(QUrl.fromLocalFile(str(f)))))
            fb = button("", "icon", lambda _c=False, f=path: open_folder(f.parent, f), icon="folder", icon_px=14)
            fb.setToolTip(tr("files.show"))
            al.addWidget(fb)
        h.addWidget(acts)
        return w

    def _fill_files(self):
        p = self.pages["files"]
        folder = Path(self.cfg["download_dir"])
        self.folder_label.setText(str(folder))
        log = sorted(self.app.state.file_log, key=lambda e: e.get("time") or 0, reverse=True)
        today = sum(1 for e in log if _day_key(e.get("time")) == time.strftime("%Y-%m-%d"))
        p.sub.setText(tr("page.files_today", n=today) if today else "")
        self.file_rows.set_rows(_with_days(log, self._file_row))
        self.file_empty.show_state("", tr("empty.files_title"), tr("empty.files_text"), scene="files")
        self.file_empty.setVisible(not log)
        self.file_spacer.setVisible(not log)
        self.file_rows.setVisible(bool(log))
        on = self.app.connected()
        self.drop.setEnabled(on)
        self.files_send.setEnabled(on)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and self.app.connected():
            self.go("files")
            self.drop.set_over(True)
            e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        self.drop.set_over(False)

    def dropEvent(self, e):
        self.drop.set_over(False)
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if paths:
            self.send_files(paths)

    # ------------------------------------------------------------ 클립보드
    def _clip_page(self) -> QWidget:
        p = Page("nav.clip", on_connect=lambda: self.go("link"))
        p.v.addWidget(label(tr("clip.recent"), "h2"))
        p.v.addSpacing(4)
        p.v.addWidget(label(tr("clip.recent_note"), "faintcap"))
        p.v.addSpacing(8)
        self.clip_empty = EmptyState()
        self.clip_rows = RowList()
        p.v.addWidget(self.clip_empty)
        p.v.addWidget(self.clip_rows)
        p.v.addSpacing(24)
        p.v.addWidget(label(tr("clip.settings"), "h2"))
        p.v.addSpacing(8)
        self.clip_group = QCheckBox(tr("clip.share_group"))
        self.clip_group.clicked.connect(lambda c: self.app.set_group_setting("clip_share", c))
        p.v.addWidget(self.clip_group)
        p.v.addSpacing(2)
        p.v.addLayout(_hbox(24, label(tr("clip.share_group_hint"), "caption"), None, spacing=0))
        p.v.addSpacing(8)
        self.clip_here = QCheckBox(tr("clip.share_here"))
        self.clip_here.clicked.connect(lambda c: self._set_cfg("clip_share_this_pc", c))
        p.v.addLayout(_hbox(24, self.clip_here, None, spacing=0))
        p.v.addSpacing(12)
        p.v.addWidget(label(tr("clip.hint"), "caption", True))
        p.v.addStretch(1)
        return p

    def _clip_row(self, c: dict, first: bool) -> QWidget:
        w, h = _row((8, 10, 8, 10))
        h.setAlignment(Qt.AlignTop)
        origin = c.get("origin")
        is_pc = bool(self.app.pc_name(origin))
        tile = art.tile_pixmap("pc", color=art.TILE_COLORS[7], icon="laptop") if is_pc else \
            art.tile_pixmap("phone", color=theme.ACCENT, icon="phone")
        h.addWidget(_pix(tile, 28), 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(2)
        text = c.get("text") or ""
        if first:
            lines = text.splitlines()
            t = label("\n".join(lines[:3]) + ("…" if len(lines) > 3 else ""), "", True)
            t.setTextInteractionFlags(Qt.TextSelectableByMouse)
        else:
            t = ElideLabel(mode=Qt.ElideRight)
            t.setText(text.replace("\n", " "))
        col.addWidget(t)
        who = self.app.pc_name(origin) or tr("clip.from_phone")
        col.addWidget(label(who, "caption"))
        h.addLayout(col, 1)
        h.addWidget(_num(_hm(c.get("time")), 44), 0, Qt.AlignTop)
        same = QGuiApplication.clipboard().text() == text
        b = button("", "icon", lambda _c=False, x=text: (self.app.set_clipboard(x), self.refresh()), icon="copy", icon_px=14)
        b.setEnabled(not same)
        b.setToolTip(tr("clip.same") if same else tr("clip.copy"))
        h.addWidget(b, 0, Qt.AlignTop)
        return w

    def _fill_clip(self):
        st = self.app.state
        on = self.app.connected()
        share = bool(st.settings.get("clip_share", True))
        p = self.pages["clip"]
        if self.app.paired():
            n = sum(1 for x in st.peers if x.get("online")) or 1
            p.sub.setText(tr("page.clip_with", n=n) if share else tr("page.clip_off"))
        else:
            p.sub.setText("")
        self.clip_group.setChecked(share)
        self.clip_group.setEnabled(on)
        self.clip_here.setChecked(bool(self.cfg.get("clip_share_this_pc", True)))
        self.clip_here.setEnabled(on and share)
        recent = list(st.clip_recent) or ([st.clip] if st.clip.get("text") else [])
        self.clip_rows.set_rows([self._clip_row(c, i == 0) for i, c in enumerate(recent)])
        self.clip_rows.fit_height()
        self.clip_rows.setVisible(bool(recent))
        self.clip_empty.show_state("", tr("empty.clip_title"), tr("empty.clip_text"), scene="clip")
        self.clip_empty.setVisible(not recent)

    # ------------------------------------------------------------ 연결
    def _link_page(self) -> QWidget:
        p = Page("nav.link")
        self.link_page = p
        # ---- 연결 전: 3단계 | 코드 패널
        self.pair_box = QWidget()
        self.pair_lay = QBoxLayout(QBoxLayout.LeftToRight, self.pair_box)
        self.pair_lay.setContentsMargins(0, 0, 0, 0)
        self.pair_lay.setSpacing(24)
        steps = QWidget()
        sv = QVBoxLayout(steps)
        sv.setContentsMargins(0, 0, 0, 0)
        sv.setSpacing(0)

        def step(num: int, title_key: str) -> QVBoxLayout:
            row = QHBoxLayout()
            row.setSpacing(12)
            row.addWidget(Art(22, 22, lambda pp, r, n=num: art.draw_step_badge(pp, r, n)), 0, Qt.AlignTop)
            col = QVBoxLayout()
            col.setSpacing(4)
            col.addWidget(label(tr(title_key), "h3"))
            row.addLayout(col, 1)
            sv.addLayout(row)
            return col

        def divider():
            sv.addSpacing(16)
            ln = QFrame()
            ln.setObjectName("line")
            sv.addWidget(ln)
            sv.addSpacing(16)

        c1 = step(1, "link.step_install")
        c1.addWidget(label(tr("link.step_install_text"), "body2", True))
        c1.addSpacing(6)
        self.url_label = label("", "url")
        self.url_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.url_copy = button(tr("link.copy"), "flat", self._copy_url, icon="copy", icon_px=14)
        c1.addLayout(_hbox(self.url_label, self.url_copy, None))
        self.more_ips_btn = button("", "rowlink", self._toggle_ips)
        self.more_ips = label("", "caption", True)
        self.more_ips.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.more_ips.hide()
        c1.addLayout(_hbox(self.more_ips_btn, None))
        c1.addWidget(self.more_ips)
        divider()
        c2 = step(2, "link.step_wifi")
        self.wifi_text = label("", "body2", True)
        c2.addWidget(self.wifi_text)
        divider()
        c3 = step(3, "link.step_code")
        self.code_text = label("", "body2", True)
        c3.addWidget(self.code_text)
        sv.addStretch(1)
        self.pair_lay.addWidget(steps, 1)
        panel = QFrame()
        panel.setObjectName("codepanel")
        panel.setFixedWidth(268)
        pv = QVBoxLayout(panel)
        pv.setContentsMargins(20, 20, 20, 16)
        pv.setSpacing(0)
        pv.addWidget(Art(144, 96, lambda pp, r: art.scene(pp, r, "pair")), 0, Qt.AlignHCenter)
        pv.addSpacing(16)
        pv.addWidget(label(tr("link.code_title"), "overline"))
        pv.addSpacing(4)
        self.code_label = label("", "code")
        self.code_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        pv.addWidget(self.code_label)
        pv.addSpacing(8)
        self.timer_line = TimerLine()
        pv.addWidget(self.timer_line)
        pv.addSpacing(6)
        self.code_left = label("", "num")
        self.code_left.setAlignment(Qt.AlignLeft)
        pv.addLayout(_hbox(self.code_left, None, button(tr("link.new_code"), "rowlink", self._new_code)))
        pv.addSpacing(12)
        ln = QFrame()
        ln.setObjectName("line")
        pv.addWidget(ln)
        pv.addSpacing(10)
        self.this_pc = label("", "caption")
        pv.addWidget(self.this_pc)
        self.pair_lay.addWidget(panel, 0, Qt.AlignTop)
        p.v.addWidget(self.pair_box)

        # ---- 연결 후: 폰 머리 → 나무 → 공통 설정
        self.group_box = QWidget()
        gv = QVBoxLayout(self.group_box)
        gv.setContentsMargins(0, 0, 0, 0)
        gv.setSpacing(0)
        head = QHBoxLayout()
        head.setSpacing(16)
        self._head_state = ("on", False)
        self.head_art = Art(40, 68, lambda pp, r: art.draw_phone(pp, r, *self._head_state))
        head.addWidget(self.head_art, 0, Qt.AlignTop)
        hv = QVBoxLayout()
        hv.setSpacing(3)
        self.head_name = label("", "display")
        self.head_meta = label("", "caption")
        self.head_dot = Dot(True)
        self.head_state_lb = label("", "caption")
        hv.addWidget(self.head_name)
        hv.addWidget(self.head_meta)
        hv.addLayout(_hbox(self.head_dot, self.head_state_lb, None, spacing=6))
        hv.addStretch(1)
        head.addLayout(hv, 1)
        head.addWidget(button(tr("link.forget"), "danger", self._forget), 0, Qt.AlignTop)
        gv.addLayout(head)
        gv.addSpacing(8)
        self.tree = PeerTree()
        gv.addWidget(self.tree)
        self.add_pc_help = label(tr("link.add_pc_steps"), "caption", True)
        self.add_pc_help.setContentsMargins(PeerTree.GUTTER, 4, 0, 0)
        self.add_pc_help.hide()
        gv.addWidget(self.add_pc_help)
        gv.addSpacing(24)
        gv.addWidget(label(tr("link.group_settings"), "h2"))
        gv.addSpacing(8)
        self.opt_toast = QCheckBox(tr("link.opt_toast"))
        self.opt_toast.clicked.connect(lambda c: self.app.set_group_setting("toast", c))
        self.opt_dismiss = QCheckBox(tr("link.opt_dismiss_phone"))
        self.opt_dismiss.clicked.connect(lambda c: self.app.set_group_setting("dismiss_on_phone", c))
        self.opt_sensitive = QCheckBox(tr("link.opt_sensitive"))
        self.opt_sensitive.clicked.connect(lambda c: self.app.set_group_setting("show_sensitive", c))
        gv.addWidget(self.opt_toast)
        gv.addSpacing(8)
        gv.addWidget(self.opt_dismiss)
        gv.addSpacing(8)
        gv.addWidget(self.opt_sensitive)
        tip = label(tr("link.opt_sensitive_tip"), "caption", True)
        tip.setContentsMargins(26, 2, 0, 0)
        gv.addWidget(tip)
        self.settings_off = label(tr("link.settings_offline"), "caption")
        self.settings_off.setContentsMargins(0, 8, 0, 0)
        gv.addWidget(self.settings_off)
        p.v.addWidget(self.group_box)
        p.v.addStretch(1)
        return p

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "_split_save"):
            self._split_save.start()      # 창 폭이 바뀌어도 말풍선 폭을 다시 맞춘다
        if hasattr(self, "pair_lay"):
            wide = self.width() - 208 - 64 >= 640
            self.pair_lay.setDirection(QBoxLayout.LeftToRight if wide else QBoxLayout.TopToBottom)

    def _copy_url(self):
        QGuiApplication.clipboard().setText(self.url_label.text())
        self.url_copy.setText(tr("link.copied"))
        QTimer.singleShot(1500, lambda: self.url_copy.setText(tr("link.copy")))

    def _toggle_ips(self):
        self.more_ips.setVisible(not self.more_ips.isVisible())

    def _toggle_add_pc(self):
        self._add_pc_open = not self._add_pc_open
        self.add_pc_help.setVisible(self._add_pc_open)

    def _new_code(self):
        self.app.bridge.new_code()
        self._refresh_code()

    def _forget(self):
        if notice(self, "warning", tr("link.forget_ask"),
                  buttons=[("cancel", tr("common.cancel")), ("ok", tr("link.forget"))], danger=True) == "ok":
            self.app.forget_phone()

    def _remove_pc(self, pid):
        if notice(self, "warning", tr("link.remove_ask", pc=self.app.pc_name(pid) or "PC"),
                  buttons=[("cancel", tr("common.cancel")), ("ok", tr("link.remove"))], danger=True) == "ok":
            self.app.bridge.unpair_pc(pid)

    def _refresh_code(self):
        if not self.pair_box.isVisible():
            return
        b = self.app.bridge
        code = b.current_code()
        self.code_label.setText(f"{code[:3]} {code[3:]}")
        left = b.code_left()
        self.code_left.setText(f"{left // 60}:{left % 60:02d}")
        self.code_left.setToolTip(tr("link.code_left", m=left // 60, s=f"{left % 60:02d}"))
        self.timer_line.set_frac(left / 300)

    def _peer_row(self, peer: dict, widths: tuple[int, int, int]) -> QWidget:
        st = self.app.state
        w, h = _row((0, 0, 8, 0))
        w.setFixedHeight(theme.ROW_MIN)
        h.addWidget(_pix(icons.pixmap("laptop", theme.INK2, 16), 16))
        me = peer.get("id") == st.my_id
        name = ElideLabel(kind="h3", mode=Qt.ElideRight)
        name.setText(peer.get("name") or "PC")
        h.addWidget(name, 1)
        if me:
            h.addWidget(label(tr("link.this_pc"), "caption"))
        on = bool(peer.get("online"))
        use = label(tr("link.in_use") if on and peer.get("id") == st.active_pc else "", "body2")
        use.setToolTip(tr("link.in_use_tip"))
        use.setFixedWidth(widths[0])
        h.addWidget(use)
        stw = QWidget()
        stw.setFixedWidth(widths[1])
        stw.setLayout(_hbox(Dot(on), label(tr("status.online") if on else tr("status.offline"), "caption"), None, spacing=6))
        h.addWidget(stw)
        act = QWidget()
        act.setFixedWidth(widths[2])
        if not me:
            b = button(tr("link.remove"), "rowlink", lambda _c=False, pid=peer.get("id"): self._remove_pc(pid))
            b.setProperty("tone", "danger")
            act.setLayout(_hbox(None, b))
        h.addWidget(act)
        return w

    def _add_row(self) -> QWidget:
        w, h = _row((0, 0, 8, 0))
        w.setFixedHeight(40)
        h.addWidget(button(tr("link.add_pc"), "flat", self._toggle_add_pc, icon="plus", icon_px=14))
        h.addStretch(1)
        return w

    def _fill_link(self, phone: str):
        paired = self.app.paired()
        on = self.app.connected()
        st = self.app.state
        p = self.pages["link"]
        self.pair_box.setVisible(not paired)
        self.group_box.setVisible(paired)
        if not paired:
            p.sub.setText(tr("page.link_first"))
            ranked = lan_ips_ranked()
            if ranked:
                self.url_label.setText(f"http://{ranked[0][0]}:{PORT}/app.apk")
                self.url_copy.show()
            else:
                self.url_label.setText(tr("link.no_ip"))
                self.url_copy.hide()
            rest = ranked[1:]
            self.more_ips_btn.setText(tr("link.more_ips", n=len(rest)))
            self.more_ips_btn.setVisible(bool(rest))
            self.more_ips.setText("\n".join(f"http://{ip}:{PORT}/app.apk" + (f"  ({tr('link.ip_vpn')})" if vpn else "")
                                            for ip, vpn in rest))
            self.wifi_text.setText(tr("link.step_wifi_text", ip=primary_ip() or "-"))
            host = socket.gethostname()
            self.code_text.setText(tr("link.step_code_text2", pc=host))
            self.this_pc.setText(tr("link.this_pc_name", pc=host))
            self._refresh_code()
            return
        p.sub.setText(tr("page.link_pcs", n=len(st.peers) or 1))
        self._head_state = ("on" if on else "off", False)
        self.head_art.update()
        self.head_name.setText(phone)
        meta = [x for x in (st.phone.get("model"), st.phone.get("app_version") and tr("link.app_ver", v=st.phone["app_version"]))
                if x]
        self.head_meta.setText("  ·  ".join(meta))
        self.head_meta.setVisible(bool(meta))
        self.head_dot.set(on)
        self.head_state_lb.setText(tr("status.online") if on else tr("status.offline"))
        widths = (_col_width(self, ["link.in_use"]),
                  _col_width(self, ["status.online", "status.offline"], 22),
                  max(56, _col_width(self, ["link.remove"], 20)))
        rows = []
        for x in st.peers:
            kind = "off" if not x.get("online") else "active" if x.get("id") == st.active_pc else "on"
            rows.append((self._peer_row(x, widths), kind))
        rows.append((self._add_row(), "add"))
        self.tree.set_rows(rows)
        self.opt_toast.setChecked(bool(st.settings.get("toast", True)))
        self.opt_dismiss.setChecked(bool(st.settings.get("dismiss_on_phone", False)))
        self.opt_sensitive.setChecked(bool(st.settings.get("show_sensitive", False)))
        for wdg in (self.opt_toast, self.opt_dismiss, self.opt_sensitive):
            wdg.setEnabled(on)
        self.settings_off.setVisible(not on)

    # ------------------------------------------------------------ 전체 새로 그리기
    def refresh(self):
        dev = self.app.phone()
        paired, on = bool(dev), self.app.connected()
        st = self.app.state
        phone = (st.phone.get("name") or (dev or {}).get("name") or "Android") if dev else ""
        self.setWindowTitle(tr("app.window_title_phone", phone=phone) if paired else tr("app.window_title"))
        for key in ("sms", "files", "clip"):
            self.pages[key].set_offline(paired, on, phone)
        has_new = self._fill_notifs()
        self._fill_sms()
        self._fill_files()
        self._fill_clip()
        self._fill_link(phone)
        # 폰 카드
        self._card_state = ("none" if not paired else "on" if on else "off", bool(has_new and paired))
        self.card_art.update()
        if paired:
            self.card_name.setText(phone)
            self.card_dot.set(on)
            self.card_dot.show()
            self.card_state.setText(tr("status.online") if on else tr("status.offline"))
            n = len(st.peers) or 1
            use_here = st.active_pc == st.my_id
            self.card_pcs.setText(tr("card.pcs_here", n=n) if use_here else tr("card.pcs", n=n))
            self.card_pcs.show()
        else:
            self.card_name.setText(tr("card.connect"))
            self.card_dot.hide()
            self.card_state.setText(tr("card.connect_hint"))
            self.card_pcs.hide()

    def closeEvent(self, e):
        # 닫아도 알림 영역에 남아 계속 연결한다
        e.ignore()
        self.hide()
        self.app.window_hidden()

    def bring_to_front(self):
        self.show()
        self.setWindowState(self.windowState() & ~Qt.WindowMinimized | Qt.WindowActive)
        self.raise_()
        self.activateWindow()

    def open_target(self, target):
        """오른쪽 아래 알림을 눌렀을 때: 그 알림의 내용이 있는 화면을 연다(app.notify의 target)."""
        if not target:
            return
        kind = target[0]
        if kind == "sms" and len(target) > 1 and target[1]:
            self.reply_to(target[1])
        elif kind == "notifs":
            self.go("notifs")
            self.refresh()
            self.notif_rows.verticalScrollBar().setValue(0)   # 새 알림은 맨 위
        elif kind in self.pages:
            self.go(kind)
            self.refresh()
