"""여러 화면이 함께 쓰는 것: 버튼·글자 도우미, 백그라운드 작업, 진행 창, 알림 창, 정보 창, 메뉴."""
from __future__ import annotations

import sys
import time
import traceback
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, QThread, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QDialog, QFrame, QHBoxLayout, QLabel,
                               QLineEdit, QMenu, QProgressBar, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout,
                               QWidget)

from ..common import human_size, resource
from ..i18n import tr
from . import icons, theme


def app_icon() -> QIcon:
    ic = QIcon(str(resource("assets", "app.ico")))
    return ic if not ic.isNull() else QIcon(str(resource("assets", "app.png")))


# ------------------------------------------------------------------ 작은 도우미
def hline() -> QFrame:
    f = QFrame()
    f.setObjectName("line")
    return f


def vline() -> QFrame:
    f = QFrame()
    f.setObjectName("vline")
    return f


ICON_TONE = {"primary": theme.SURFACE, "link": theme.ACCENT, "badge": theme.ACCENT, "icon": theme.MUTED}


def button(text: str, kind: str = "", slot=None, icon: str | None = None, icon_px: int = 16,
           icon_color: str | None = None) -> QPushButton:
    """버튼 높이를 고정한다(초점 테두리가 바뀌어도 자리 그대로): 보통·주요 34, 납작 32, 아이콘 28, 배지 26."""
    b = QPushButton(text)
    if kind:
        b.setObjectName(kind)
    b.setCursor(Qt.PointingHandCursor)
    if kind == "icon":
        b.setFixedSize(theme.H_ICON, theme.H_ICON)
    elif kind == "badge":
        b.setFixedHeight(theme.H_BADGE)
    elif kind in ("flat", "link"):
        b.setFixedHeight(theme.H_FLAT)
    elif kind == "rowlink":
        b.setFixedHeight(theme.H_ROWLINK)
    else:
        b.setFixedHeight(theme.H_BUTTON)
    if icon:
        b.setIcon(icons.icon(icon, icon_color or ICON_TONE.get(kind, theme.INK2), icon_px))
        b.setIconSize(QSize(icon_px, icon_px))
    if slot:
        b.clicked.connect(slot)
    return b


def label(text: str, kind: str = "", wrap: bool = False) -> QLabel:
    lb = QLabel(text)
    if kind:
        lb.setObjectName(kind)
    lb.setWordWrap(wrap)
    return lb


def field(placeholder: str = "") -> QLineEdit:
    e = QLineEdit()
    e.setFixedHeight(theme.H_BUTTON)
    if placeholder:
        e.setPlaceholderText(placeholder)
    return e


def status_icon(name: str, color: str, px: int = 16) -> QLabel:
    lb = QLabel()
    lb.setPixmap(icons.pixmap(name, color, px))
    lb.setFixedSize(px, px)
    lb.setAlignment(Qt.AlignCenter)
    return lb


def folder_action(edit: QLineEdit, slot, tip: str):
    """입력칸 오른쪽 안에 폴더 단추 — '바꾸기…' 버튼 대신."""
    a = edit.addAction(icons.icon("folder", theme.INK2, 16), QLineEdit.TrailingPosition)
    a.setToolTip(tip.rstrip("…").rstrip("."))
    a.triggered.connect(slot)
    return a


def eye_action(edit: QLineEdit, others: tuple = ()):
    """암호 보이기·감추기 — 체크 상자 대신 입력칸 안 눈 단추."""
    a = edit.addAction(icons.icon("eye", theme.INK2, 16), QLineEdit.TrailingPosition)
    a.setToolTip(tr("pw.show"))

    def toggle():
        show = edit.echoMode() == QLineEdit.Password
        for e in (edit, *others):
            e.setEchoMode(QLineEdit.Normal if show else QLineEdit.Password)
        a.setIcon(icons.icon("eye-off" if show else "eye", theme.INK2, 16))
        a.setToolTip(tr("pw.hide") if show else tr("pw.show"))
    a.triggered.connect(toggle)
    return a


def long_path(p: str | Path) -> str:
    """KYEONG~1 같은 8.3 짧은 이름을 긴 이름으로 (Windows)."""
    s = str(p)
    if sys.platform != "win32" or "~" not in s:
        return s
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(32768)
        n = ctypes.windll.kernel32.GetLongPathNameW(s, buf, 32768)
        if 0 < n < 32768:
            return buf.value
        pp = Path(s)                         # 아직 없는 파일(저장할 곳): 있는 폴더까지만 풀어서 이름을 붙인다
        if pp.parent != pp and str(pp.parent) != s:
            return str(Path(long_path(pp.parent)) / pp.name)
        return s
    except Exception:
        return s


def repolish(w: QWidget):
    w.style().unpolish(w)
    w.style().polish(w)
    w.update()


class ElideLabel(QLabel):
    """폭에 맞춰 가운데를 줄여 보여 주는 글자 (전체는 툴팁)."""

    def __init__(self, text: str = "", kind: str = "", mode=Qt.ElideMiddle, parent=None):
        super().__init__(parent)
        if kind:
            self.setObjectName(kind)
        self._full = text
        self._mode = mode
        self.setTextFormat(Qt.PlainText)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(40)
        self.setText(text)

    def setText(self, text: str):              # noqa: N802 — Qt 이름
        self._full = text or ""
        self.setToolTip(self._full if self._full else "")
        self._fit()

    def full_text(self) -> str:
        return self._full

    def _fit(self):
        w = max(self.width(), 40)
        super().setText(self.fontMetrics().elidedText(self._full, self._mode, w))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()

    def sizeHint(self):
        sh = super().sizeHint()
        return QSize(min(self.fontMetrics().horizontalAdvance(self._full) + 4, 2000), sh.height())


def error_text(ex: BaseException) -> str:
    if isinstance(ex, PermissionError):
        return tr("err.permission", path=getattr(ex, "filename", "") or "")
    if isinstance(ex, OSError) and getattr(ex, "errno", 0) == 28:
        return tr("err.disk_full")
    return tr("err.generic", msg=str(ex) or type(ex).__name__)


# ------------------------------------------------------------------ 백그라운드 작업
class Job(QThread):
    progress = Signal(object, object, str)       # done, total, name (큰 수라 object)
    done = Signal(object)
    failed = Signal(object)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn
        self.cancelled = False

    def cancel(self):
        self.cancelled = True

    def run(self):
        last = [0.0]

        def prog(done, total, name=""):
            now = time.monotonic()
            if now - last[0] > 0.08 or done >= total:
                last[0] = now
                self.progress.emit(done, total, name)
        try:
            self.done.emit(self.fn(prog, lambda: self.cancelled))
        except BaseException as ex:          # noqa: BLE001 — 화면에 알리고 끝낸다
            if not isinstance(ex, OSError):
                traceback.print_exc()
            self.failed.emit(ex)


def _dialog_base(d: QDialog, title: str, width: int | None = None) -> QVBoxLayout:
    d.setWindowTitle(title)
    d.setWindowIcon(app_icon())
    d.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
    if width:
        d.setFixedWidth(width)
    lay = QVBoxLayout(d)
    lay.setContentsMargins(24, 20, 24, 20)
    lay.setSpacing(0)
    return lay


def _head(icon_name: str | None, color: str, title: str, kind: str = "dlgtitle") -> tuple[QHBoxLayout, QLabel]:
    row = QHBoxLayout()
    row.setSpacing(8)
    t = label(title, kind, True)
    if icon_name:
        ic = status_icon(icon_name, color, 20)
        col = QVBoxLayout()
        col.setContentsMargins(0, 3, 0, 0)
        col.addWidget(ic)
        col.addStretch(1)
        row.addLayout(col)
    row.addWidget(t, 1)
    return row, t


def _indented(w: QWidget, indent: int = 28) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setContentsMargins(indent, 0, 0, 0)
    row.addWidget(w, 1)
    return row


def _buttons(*widgets, left=()) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(8)
    for w in left:
        row.addWidget(w)
    row.addStretch(1)
    for w in widgets:
        row.addWidget(w)
    return row


class ProgressDialog(QDialog):
    """진행 창: 제목·퍼센트 · 지금 파일 · 막대 · 속도와 남은 시간 · 취소."""
    progressed = Signal(int)                     # 0~100 (트레이·작업 표시줄용)

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        lay = _dialog_base(self, title, 460)
        self.base_title = title
        top = QHBoxLayout()
        self.head = label(title, "h2", True)
        self.pct = label("", "h2")
        self.pct.setStyleSheet(f"color:{theme.INK2};")
        self.pct.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        top.addWidget(self.head, 1)
        top.addWidget(self.pct)
        lay.addLayout(top)
        lay.addSpacing(4)
        self.file = ElideLabel("", "caption")
        lay.addWidget(self.file)
        lay.addSpacing(12)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        lay.addWidget(self.bar)
        lay.addSpacing(12)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.detail = label("", "caption", True)
        row.addWidget(self.detail, 1)
        self.cancel_btn = button(tr("common.cancel"))
        row.addWidget(self.cancel_btn)
        lay.addLayout(row)
        self.t0 = time.monotonic()
        self.job: Job | None = None
        self.on_cancel = None                    # 업데이트 받기처럼 Job이 아닌 일
        self.cancel_btn.clicked.connect(self._cancel)

    def attach(self, job: Job):
        self.job = job
        job.progress.connect(self.update_progress)
        self.t0 = time.monotonic()

    def _cancel(self):
        if self.job or self.on_cancel:
            if self.job:
                self.job.cancel()
            if self.on_cancel:
                self.on_cancel()
            self.cancel_btn.setEnabled(False)
            self.head.setText(tr("progress.cancelling"))
            self.bar.setProperty("state", "cancel")
            repolish(self.bar)

    def _busy(self) -> bool:
        return bool((self.job and self.job.isRunning()) or self.on_cancel)

    def closeEvent(self, e):
        if self._busy():
            self._cancel()
            e.ignore()
            return
        super().closeEvent(e)

    def reject(self):
        if self._busy():
            self._cancel()
            return
        super().reject()

    def set_stage(self, text: str, cancellable: bool = True):
        self.head.setText(text)
        self.bar.setRange(0, 0)
        self.pct.setText("")
        self.cancel_btn.setVisible(cancellable)

    def update_progress(self, done, total, name=""):
        if total and total > 0:
            if self.bar.maximum() == 0:
                self.bar.setRange(0, 1000)
            frac = min(1.0, done / total)
            self.bar.setValue(int(frac * 1000))
            el = max(time.monotonic() - self.t0, 0.001)
            speed = done / el
            left = (total - done) / speed if speed > 0 else 0
            self.detail.setText(tr("progress.detail", done=human_size(done), total=human_size(total),
                                   speed=human_size(speed), left=_dur(left)))
            pct = int(frac * 100)
            self.pct.setText(f"{pct}%")
            self.setWindowTitle(f"{pct}% · {self.base_title}")
            self.progressed.emit(pct)
        if name:
            self.file.setText(name)


def _elide(s: str, n: int) -> str:
    return s if len(s) <= n else "…" + s[-(n - 1):]


def _dur(sec: float) -> str:
    sec = int(sec + 0.5)
    if sec < 60:
        return tr("time.sec", n=max(sec, 1))
    if sec < 3600:
        return tr("time.min", n=(sec + 30) // 60)
    return tr("time.hour", h=sec // 3600, m=(sec % 3600) // 60)


# ------------------------------------------------------------------ 암호
def _qcolor(hexstr: str):
    return QColor(hexstr)


# ------------------------------------------------------------------ 알림 창 (QMessageBox 대신)
NOTICE_ICON = {"info": ("info", theme.INK2), "success": ("check-circle", theme.ACCENT),
               "warning": ("warning", theme.WARN), "error": ("danger", theme.DANGER)}


class NoticeDialog(QDialog):
    def __init__(self, parent, kind: str, text: str, title: str | None = None, buttons=None, danger: bool = False):
        super().__init__(parent)
        lay = _dialog_base(self, tr("app.brand"))
        self.setMinimumWidth(360)
        self.result_key = None
        row = QHBoxLayout()
        row.setSpacing(12)
        name, col = NOTICE_ICON.get(kind, NOTICE_ICON["info"])
        ic = status_icon(name, col, 20)
        icol = QVBoxLayout()
        icol.setContentsMargins(0, 1, 0, 0)
        icol.addWidget(ic)
        icol.addStretch(1)
        row.addLayout(icol)
        col_l = QVBoxLayout()
        col_l.setSpacing(4)
        if title:
            col_l.addWidget(label(title, "h3", True))
        body = label(text.replace("\n", "<br>") if "<" not in text else text, "", True)
        body.setTextFormat(Qt.RichText)
        body.setOpenExternalLinks(True)
        body.setTextInteractionFlags(Qt.TextBrowserInteraction)
        body.setMaximumWidth(440)
        body.setMinimumWidth(280)
        col_l.addWidget(body)
        row.addLayout(col_l, 1)
        lay.addLayout(row)
        lay.addSpacing(20)
        buttons = buttons or [("ok", tr("common.ok"))]
        btns = []
        for i, (key, text_b) in enumerate(buttons):
            last = i == len(buttons) - 1
            b = button(text_b, ("dangerfill" if danger else "primary") if last else "",
                       lambda _c=False, k=key: self._pick(k))
            if last:
                b.setDefault(True)
            btns.append(b)
        lay.addLayout(_buttons(*btns))
        if kind == "error":
            QApplication.beep()

    def _pick(self, k):
        self.result_key = k
        self.accept()


def notice(parent, kind: str, text: str, title: str | None = None, buttons=None, danger: bool = False) -> str | None:
    """kind: info · success · warning · error. buttons: [(key, 글자), …] — 마지막이 주요 버튼(danger면 빨강 채움)."""
    d = NoticeDialog(parent, kind, text, title, buttons, danger)
    d.exec()
    return d.result_key


class AboutDialog(QDialog):
    def __init__(self, parent, version: str, home: str, repo: str):
        super().__init__(parent)
        lay = _dialog_base(self, tr("menu.about"), 440)
        row = QHBoxLayout()
        row.setSpacing(16)
        logo = QLabel()
        from PySide6.QtGui import QPixmap
        pm = QPixmap(str(resource("assets", "app.png")))
        if not pm.isNull():
            logo.setPixmap(pm.scaled(48, 48, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        logo.setFixedSize(48, 48)
        lc = QVBoxLayout()
        lc.addWidget(logo)
        lc.addStretch(1)
        row.addLayout(lc)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(label(tr("about.name"), "dlgtitle"))
        col.addSpacing(2)
        col.addWidget(label(tr("about.version", version=version), "caption"))
        col.addSpacing(12)
        col.addWidget(label(tr("about.tagline"), "body2", True))
        col.addSpacing(12)
        links = QHBoxLayout()
        links.setSpacing(4)
        for text, url in ((tr("menu.homepage"), home), ("GitHub", repo)):
            links.addWidget(button(text, "link", lambda _c=False, u=url: QDesktopServices.openUrl(QUrl(u))))
        links.addStretch(1)
        col.addLayout(links)
        col.addSpacing(12)
        col.addWidget(label(tr("about.legal"), "caption", True))
        row.addLayout(col, 1)
        lay.addLayout(row)
        lay.addSpacing(20)
        close = button(tr("common.close"), "primary", self.accept)
        close.setDefault(True)
        lay.addLayout(_buttons(close))


# ------------------------------------------------------------------ 메뉴 (OS 그림자·네모 없이)
class ZMenu(QMenu):
    def __init__(self, title: str = "", parent=None):
        super().__init__(title, parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowFlags(self.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setMinimumWidth(260)

    def sub(self, title: str) -> "ZMenu":
        m = ZMenu(title, self)
        self.addMenu(m)
        return m


class Spacer(QWidget):
    pass


# ------------------------------------------------------------------ 목록·빈 상태·상태 점 (design-plan ④ 공통 뼈대)
class Dot(QLabel):
    """상태 점 8px: on=파랑, off=회색."""

    def __init__(self, on: bool = False):
        super().__init__()
        self.setFixedSize(8, 8)
        self.set(on)

    def set(self, on: bool):
        self.setObjectName("dot_on" if on else "dot_off")
        repolish(self)


class RowList(QScrollArea):
    """종이 바탕에 가는 선으로 나눈 행. 행이 적으면 아래는 비어 있는 종이색, 많으면 스크롤."""

    def __init__(self):
        super().__init__()
        self.setObjectName("rows")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("rowsbody")
        self.box = QVBoxLayout(body)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(0)
        self.setWidget(body)
        self._count = 0

    def set_rows(self, rows: list[QWidget]):
        pos = self.verticalScrollBar().value()
        while self.box.count():
            it = self.box.takeAt(0)
            w = it.widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        prev_plain = True
        for r in rows:
            if r.property("plain"):               # 날짜 묶음 머리 등: 선·마우스 올림 없음
                self.box.addWidget(r)
                prev_plain = True
                continue
            if prev_plain and not self.box.count():
                self.box.addWidget(_rowline())
            r.setObjectName("rowitem")
            r.setAttribute(Qt.WA_StyledBackground, True)
            r.setAttribute(Qt.WA_Hover, True)
            self.box.addWidget(r)
            self.box.addWidget(_rowline())
            prev_plain = False
        self.box.addStretch(1)
        self._count = len(rows)
        self.verticalScrollBar().setValue(pos)

    def fit_height(self, max_rows: int | None = None):
        """행 수만큼만 높이를 잡는다(PC 목록처럼 짧은 목록)."""
        h = 0
        for i in range(self.box.count()):
            w = self.box.itemAt(i).widget()
            if w is not None:
                h += max(w.minimumHeight(), 1 if w.objectName() == "rowline" else w.sizeHint().height())
        self.setFixedHeight(max(h, 1))


def _rowline() -> QFrame:
    f = QFrame()
    f.setObjectName("rowline")
    return f


class EmptyState(QWidget):
    """빈 상태: 아이콘 32 → 제목 한 줄 → 설명 → (버튼). 왼쪽 정렬, 제목 바로 아래."""

    def __init__(self):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 24, 0, 0)
        v.setSpacing(0)
        self.icon = QLabel()
        self.icon.setFixedSize(32, 32)
        v.addWidget(self.icon)
        v.addSpacing(12)
        self.title = label("", "h3")
        v.addWidget(self.title)
        v.addSpacing(4)
        self.text = label("", "caption", True)
        v.addWidget(self.text)
        self.btn_gap = QWidget()
        self.btn_gap.setFixedHeight(16)
        v.addWidget(self.btn_gap)
        self.btn = button("", "primary")
        bl = QHBoxLayout()
        bl.setContentsMargins(0, 0, 0, 0)
        bl.addWidget(self.btn)
        bl.addStretch(1)
        v.addLayout(bl)
        self._slot = None
        self.btn.clicked.connect(lambda: self._slot and self._slot())

    def show_state(self, icon: str, title: str, text: str, btn_text: str = "", slot=None, scene: str | None = None):
        if scene:
            from . import art
            self.icon.setFixedSize(96, 64)
            self.icon.setPixmap(art.scene_pixmap(scene, faint=icon == "faint"))
        else:
            self.icon.setFixedSize(32, 32)
            self.icon.setPixmap(icons.pixmap(icon, theme.FAINT, 32))
        self.title.setText(title)
        self.text.setText(text)
        self.text.setVisible(bool(text))
        self._slot = slot
        self.btn.setText(btn_text)
        self.btn.setVisible(bool(btn_text))
        self.btn_gap.setVisible(bool(btn_text))


class OfflineBar(QFrame):
    """폰이 없거나 끊겼을 때 제목 아래 한 줄."""

    def __init__(self, on_connect):
        super().__init__()
        self.setObjectName("offline")
        self.setFixedHeight(40)
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 0, 6, 0)
        h.setSpacing(8)
        h.addWidget(Dot(False))
        self.text = label("", "body2")
        h.addWidget(self.text, 1)
        self.btn = button(tr("offline.connect"), "flat", on_connect)
        h.addWidget(self.btn)

    def show_for(self, paired: bool, connected: bool, phone: str):
        if connected:
            self.hide()
            return
        self.text.setText(tr("offline.lost", phone=phone) if paired else tr("offline.no_phone"))
        self.btn.setVisible(not paired)
        self.show()


class DropArea(QFrame):
    """파일 놓기 영역: 끌어 오는 중에만 색이 바뀐다(움직임 없음)."""

    def __init__(self, pick_slot):
        super().__init__()
        self.setObjectName("drop")
        self.setFixedHeight(theme.DROP_H)
        h = QHBoxLayout(self)
        h.setContentsMargins(16, 0, 16, 0)
        h.setSpacing(12)
        self.ic = QLabel()
        self.ic.setPixmap(icons.pixmap("to-phone", theme.INK2, 24))
        self.ic.setFixedSize(24, 24)
        h.addWidget(self.ic)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.title = label(tr("files.drop_title"), "h3")
        self.sub = label(tr("files.drop_text"), "caption")
        col.addStretch(1)
        col.addWidget(self.title)
        col.addWidget(self.sub)
        col.addStretch(1)
        h.addLayout(col, 1)
        self.pick = button(tr("files.pick"), "primary", pick_slot)
        h.addWidget(self.pick)

    def set_over(self, on: bool):
        self.setProperty("over", bool(on))
        self.title.setText(tr("files.drop_over") if on else tr("files.drop_title"))
        repolish(self)
