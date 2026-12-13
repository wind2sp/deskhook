"""주 창: 왼쪽 메뉴(알림·문자·파일·클립보드·연결) + 오른쪽 내용. 상태는 app.state(그룹 상태)를 그대로 그린다.

배치 규칙은 docs/design-plan.md: 페이지 끝은 늘 빈칸(stretch), 목록은 선으로 나눈 행(RowList),
빈 상태는 제목 바로 아래(EmptyState), 연결이 없으면 제목 아래 한 줄(OfflineBar).
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPoint, Qt, QTimer, QUrl
from PySide6.QtGui import QActionGroup, QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QMainWindow,
                               QPlainTextEdit, QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from .. import __version__, i18n
from ..bridge import PORT, lan_ips_ranked, primary_ip
from ..common import HOMEPAGE, REPO, human_size, human_time, open_folder
from ..i18n import tr
from . import icons, theme
from .widgets import (AboutDialog, DropArea, Dot, ElideLabel, EmptyState, OfflineBar, RowList, ZMenu, app_icon,
                      button, field, label, notice, repolish)

PAGES = ("notifs", "sms", "files", "clip", "link")
NAV_ICON = {"notifs": "bell", "sms": "message", "files": "file", "clip": "clipboard", "link": "phone"}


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


class Page(QWidget):
    """제목 줄(제목 + 오른쪽 동작) → 설명 한 줄 → (연결 안 됨 줄) → 내용."""

    def __init__(self, title_key: str, on_connect=None):
        super().__init__()
        self.setObjectName("page")
        v = QVBoxLayout(self)
        v.setContentsMargins(32, 24, 32, 24)
        v.setSpacing(0)
        self.head = QHBoxLayout()
        self.head.setSpacing(8)
        self.head.addWidget(label(tr(title_key), "title"))
        self.head.addStretch(1)
        v.addLayout(self.head)
        v.addSpacing(2)
        self.sub = ElideLabel()
        self.sub.setObjectName("caption")
        v.addWidget(self.sub)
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


def _row_widget(margins=(16, 12, 12, 12)) -> tuple[QWidget, QHBoxLayout]:
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(*margins)
    h.setSpacing(12)
    return w, h


def _col_width(widget: QWidget, keys: list[str], extra: int = 8) -> int:
    """네 언어 문구 중 가장 긴 것 기준 열 폭."""
    import json
    from ..common import resource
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


class MainWindow(QMainWindow):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.cfg = app.cfg
        self.setWindowIcon(app_icon())
        self.resize(940, 640)
        self.setMinimumSize(760, 520)
        self.setAcceptDrops(True)
        self._add_pc_open = False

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
        self.refresh()
        self.go("link" if not self.app.paired() else "notifs")

    # ------------------------------------------------------------ 왼쪽 메뉴
    def _sidebar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("sidebar")
        bar.setFixedWidth(208)
        v = QVBoxLayout(bar)
        v.setContentsMargins(12, 18, 12, 14)
        v.setSpacing(2)
        self.nav, self.nav_count = {}, {}
        group = QButtonGroup(self)
        group.setExclusive(True)
        for key in PAGES:
            b = button(tr(f"nav.{key}"), "nav", lambda _c=False, k=key: self.go(k), icon=NAV_ICON[key])
            b.setCheckable(True)
            b.setFixedHeight(theme.H_NAV)
            bl = QHBoxLayout(b)
            bl.setContentsMargins(0, 0, 12, 0)
            bl.addStretch(1)
            cnt = label("", "navcount")
            cnt.setAttribute(Qt.WA_TransparentForMouseEvents)
            bl.addWidget(cnt)
            self.nav_count[key] = cnt
            group.addButton(b)
            self.nav[key] = b
            v.addWidget(b)
        v.addStretch(1)
        self.update_btn = button("", "badge", lambda: self.app.updates.ask(), icon="update", icon_px=14)
        self.update_btn.setVisible(False)
        v.addWidget(self.update_btn)
        v.addSpacing(8)
        line = QFrame()
        line.setObjectName("line")
        v.addWidget(line)
        v.addSpacing(8)
        # 폰 블록 — 누르면 연결 화면
        self.phone_btn = QPushButton()
        self.phone_btn.setObjectName("phoneblock")
        self.phone_btn.setCursor(Qt.PointingHandCursor)
        self.phone_btn.setFixedHeight(52)
        self.phone_btn.clicked.connect(lambda: self.go("link"))
        pv = QVBoxLayout(self.phone_btn)
        pv.setContentsMargins(12, 7, 12, 7)
        pv.setSpacing(2)
        self.phone_name = ElideLabel()
        self.phone_name.setObjectName("h3")
        self.phone_dot = Dot(False)
        self.phone_state = label("", "caption")
        pv.addWidget(self.phone_name)
        pv.addLayout(_hbox(self.phone_dot, self.phone_state, None, spacing=6))
        for w in (self.phone_name, self.phone_state, self.phone_dot):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        v.addWidget(self.phone_btn)
        v.addSpacing(4)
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
        if key == "link":
            self._refresh_code()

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
        if not getattr(self.app.updates, "pending", None):      # 새 버전이 있으면 왼쪽 배지가 대신한다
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
        w, h = _row_widget()
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(label(f"{n.get('app') or n.get('pkg') or ''}  ·  {human_time(n.get('time'))}", "caption"))
        if n.get("title"):
            col.addWidget(label(n["title"], "h3"))
        if n.get("text"):
            text = n["text"]
            lines = text.splitlines()
            if len(lines) > 3:
                text = "\n".join(lines[:3]) + "…"
            t = label(text, "body2", True)
            t.setTextInteractionFlags(Qt.TextSelectableByMouse)
            col.addWidget(t)
        h.addLayout(col, 1)
        acts = QHBoxLayout()
        acts.setSpacing(4)
        if n.get("sms_from"):
            acts.addWidget(button(tr("notif.reply"), "rowlink", lambda _c=False, to=n["sms_from"]: self.reply_to(to)))
        x = button("", "icon", lambda _c=False, k=n["key"]: self.app.dismiss(k), icon="close", icon_px=14)
        x.setToolTip(tr("notif.dismiss"))
        acts.addWidget(x)
        h.addLayout(acts)
        h.setAlignment(acts, Qt.AlignTop)
        return w

    def _fill_notifs(self, phone: str):
        items = self.app.state.notif_list()
        p = self.pages["notifs"]
        p.sub.setText(tr("page.notifs_sub", phone=phone, n=len(items)) if self.app.paired() else "")
        self.notif_rows.set_rows([self._notif_row(n) for n in items])
        if not self.app.paired():
            self.notif_empty.show_state("phone", tr("empty.nophone_title"), tr("notif.need_pair"),
                                        tr("empty.connect_btn"), lambda: self.go("link"))
        else:
            self.notif_empty.show_state("bell", tr("empty.notifs_title"), tr("empty.notifs_text"))
        self.notif_empty.setVisible(not items)
        self.notif_spacer.setVisible(not items)
        self.notif_rows.setVisible(bool(items))
        self.clear_btn.setVisible(bool(items))
        self.nav_count["notifs"].setText(str(len(items)) if items else "")

    def _dismiss_all(self):
        for n in self.app.state.notif_list():
            self.app.dismiss(n["key"])

    # ------------------------------------------------------------ 문자
    def _sms_page(self) -> QWidget:
        p = Page("nav.sms", on_connect=lambda: self.go("link"))
        p.v.addWidget(label(tr("sms.to"), "h3"))
        p.v.addSpacing(8)
        self.sms_to = field(tr("sms.to_hint"))
        p.v.addWidget(self.sms_to)
        p.v.addSpacing(12)
        p.v.addWidget(label(tr("sms.body"), "h3"))
        p.v.addSpacing(8)
        self.sms_body = QPlainTextEdit()
        self.sms_body.setObjectName("compose")
        self.sms_body.setFixedHeight(96)
        self.sms_body.textChanged.connect(self._sms_count)
        p.v.addWidget(self.sms_body)
        p.v.addSpacing(8)
        self.sms_len = label(tr("sms.chars", n=0), "caption")
        self.sms_send = button(tr("sms.send"), "primary", self._send_sms, icon="send")
        p.v.addLayout(_hbox(self.sms_len, None, self.sms_send))
        p.v.addSpacing(24)
        p.v.addWidget(label(tr("sms.log"), "h2"))
        p.v.addSpacing(8)
        self.sms_empty = EmptyState()
        self.sms_rows = RowList()
        p.v.addWidget(self.sms_empty)
        p.v.addWidget(self.sms_rows, 1)
        self.sms_spacer = QWidget()
        p.v.addWidget(self.sms_spacer, 1)
        return p

    def reply_to(self, number: str):
        self.sms_to.setText(number)
        self.go("sms")
        self.sms_body.setFocus()

    def _sms_count(self):
        self.sms_len.setText(tr("sms.chars", n=len(self.sms_body.toPlainText())))

    def _send_sms(self):
        to, body = self.sms_to.text().strip(), self.sms_body.toPlainText().strip()
        if not to or not body:
            notice(self, "warning", tr("sms.need_both"))
            return
        if not self.app.bridge.send_sms(to, body):
            notice(self, "warning", tr("common.not_connected"))
            return
        self.sms_body.clear()

    def _retry_sms(self, e: dict):
        self.sms_to.setText(e.get("to", ""))
        self.sms_body.setPlainText(e.get("body", ""))
        self.sms_body.setFocus()

    def _sms_row(self, e: dict, state_w: int) -> QWidget:
        w, h = _row_widget()
        col = QVBoxLayout()
        col.setSpacing(2)
        by = self.app.pc_name(e.get("by"))
        meta = ElideLabel()
        meta.setObjectName("caption")
        meta.setText(f"{e.get('to', '')}  ·  {human_time(e.get('time'))}" + (f"  ·  {tr('sms.by', pc=by)}" if by else ""))
        col.addWidget(meta)
        col.addWidget(label(e.get("body", ""), "", True))
        h.addLayout(col, 1)
        st = e.get("state", "")
        right = QVBoxLayout()
        right.setSpacing(2)
        if st == "failed":
            right.addWidget(label(tr("sms.state.failed"), "fail"), 0, Qt.AlignRight)
            right.addWidget(button(tr("sms.retry"), "rowlink", lambda _c=False, x=e: self._retry_sms(x)), 0, Qt.AlignRight)
        else:
            right.addLayout(_hbox(None, Dot(st == "sent"), label(tr(f"sms.state.{st}") if st else "", "caption"), spacing=6))
        right.addStretch(1)
        box = QWidget()
        box.setFixedWidth(state_w)
        box.setLayout(right)
        h.addWidget(box)
        return w

    def _fill_sms(self, phone: str):
        p = self.pages["sms"]
        p.sub.setText(tr("page.sms_sub", phone=phone) if self.app.paired() else "")
        log = list(reversed(self.app.state.sms_log))
        sw = max(88, _col_width(self, ["sms.state.queued", "sms.state.sent", "sms.state.failed", "sms.retry"], 22))
        self.sms_rows.set_rows([self._sms_row(e, sw) for e in log])
        self.sms_empty.show_state("message", tr("empty.sms_title"), tr("empty.sms_text"))
        self.sms_empty.setVisible(not log)
        self.sms_spacer.setVisible(not log)
        self.sms_rows.setVisible(bool(log))
        self.sms_send.setEnabled(self.app.connected())

    # ------------------------------------------------------------ 파일
    def _files_page(self) -> QWidget:
        p = Page("nav.files", on_connect=lambda: self.go("link"))
        self.drop = DropArea(self._pick_files)
        p.v.addWidget(self.drop)
        p.v.addSpacing(24)
        p.v.addWidget(label(tr("files.folder"), "h3"))
        p.v.addSpacing(8)
        ic = QLabel()
        ic.setPixmap(icons.pixmap("folder", theme.INK2, 16))
        self.folder_label = ElideLabel(kind="body2", mode=Qt.ElideMiddle)
        p.v.addLayout(_hbox(ic, self.folder_label, button(tr("files.open_folder"), "", self._open_folder),
                            button(tr("files.change_folder"), "", self._change_folder)))
        p.v.itemAt(p.v.count() - 1).layout().setStretch(1, 1)
        p.v.addSpacing(24)
        p.v.addWidget(label(tr("files.log"), "h2"))
        p.v.addSpacing(8)
        self.file_empty = EmptyState()
        self.file_rows = RowList()
        p.v.addWidget(self.file_empty)
        p.v.addWidget(self.file_rows, 1)
        self.file_spacer = QWidget()
        p.v.addWidget(self.file_spacer, 1)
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
        if d:
            self._set_cfg("download_dir", d)
            self.refresh()

    def _file_row(self, e: dict) -> QWidget:
        w, h = _row_widget()
        to_phone = e.get("dir") == "to_phone"
        ic = QLabel()
        ic.setPixmap(icons.pixmap("to-phone" if to_phone else "to-pc", theme.INK2, 16))
        ic.setFixedSize(16, 16)
        h.addWidget(ic, 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(2)
        name = ElideLabel()
        name.setText(e.get("name", ""))
        col.addWidget(name)
        direction = tr("files.to_phone") if to_phone else tr("files.to_pc", pc=self.app.pc_name(e.get("pc")) or "PC")
        col.addWidget(label(f"{direction}  ·  {human_time(e.get('time'))}  ·  {human_size(int(e.get('size') or 0))}",
                            "caption"))
        h.addLayout(col, 1)
        if not to_phone and e.get("pc") == self.app.state.my_id:
            path = Path(self.cfg["download_dir"]) / e.get("name", "")
            h.addWidget(button(tr("files.show"), "rowlink",
                               lambda _c=False, f=path: open_folder(f.parent, f)), 0, Qt.AlignTop)
        return w

    def _fill_files(self):
        p = self.pages["files"]
        folder = Path(self.cfg["download_dir"])
        p.sub.setText(tr("page.files_sub", folder=folder.name))
        self.folder_label.setText(str(folder))
        log = list(reversed(self.app.state.file_log))
        self.file_rows.set_rows([self._file_row(e) for e in log])
        self.file_empty.show_state("file", tr("empty.files_title"), tr("empty.files_text"))
        self.file_empty.setVisible(not log)
        self.file_spacer.setVisible(not log)
        self.file_rows.setVisible(bool(log))
        on = self.app.connected()
        self.drop.setEnabled(on)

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
        p.v.addWidget(label(tr("clip.hint"), "body2", True))
        p.v.addSpacing(16)
        self.clip_group = QCheckBox(tr("clip.share_group"))
        self.clip_group.clicked.connect(lambda c: self.app.set_group_setting("clip_share", c))
        p.v.addWidget(self.clip_group)
        p.v.addSpacing(2)
        p.v.addLayout(_hbox(24, label(tr("clip.share_group_hint"), "caption"), None, spacing=0))
        p.v.addSpacing(8)
        self.clip_here = QCheckBox(tr("clip.share_here"))
        self.clip_here.clicked.connect(lambda c: self._set_cfg("clip_share_this_pc", c))
        p.v.addLayout(_hbox(24, self.clip_here, None, spacing=0))
        p.v.addSpacing(24)
        p.v.addWidget(label(tr("clip.latest"), "h2"))
        p.v.addSpacing(4)
        self.clip_meta = label("", "caption")
        p.v.addWidget(self.clip_meta)
        p.v.addSpacing(8)
        self.clip_text = QPlainTextEdit()
        self.clip_text.setObjectName("preview")
        self.clip_text.setReadOnly(True)
        p.v.addWidget(self.clip_text)
        p.v.addSpacing(8)
        self.clip_copy = button(tr("clip.copy"), "", self._copy_clip, icon="copy")
        self.clip_copy_row = QWidget()
        self.clip_copy_row.setLayout(_hbox(None, self.clip_copy))
        p.v.addWidget(self.clip_copy_row)
        self.clip_empty = EmptyState()
        p.v.addWidget(self.clip_empty)
        p.v.addStretch(1)
        return p

    def _copy_clip(self):
        t = self.app.state.clip.get("text") or ""
        if t:
            self.app.set_clipboard(t)
            self.refresh()

    def _fill_clip(self):
        st = self.app.state
        on = self.app.connected()
        share = bool(st.settings.get("clip_share", True))
        p = self.pages["clip"]
        if self.app.paired():
            n = sum(1 for x in st.peers if x.get("online")) or 1
            p.sub.setText(tr("page.clip_on", n=n) if share else tr("page.clip_off"))
        else:
            p.sub.setText("")
        self.clip_group.setChecked(share)
        self.clip_group.setEnabled(on)
        self.clip_here.setChecked(bool(self.cfg.get("clip_share_this_pc", True)))
        self.clip_here.setEnabled(on and share)
        c = st.clip
        text = c.get("text") or ""
        has = bool(text)
        for w in (self.clip_meta, self.clip_text, self.clip_copy_row):
            w.setVisible(has)
        self.clip_empty.setVisible(not has)
        self.clip_empty.show_state("clipboard", tr("empty.clip_title"), tr("empty.clip_text"))
        if has:
            origin = c.get("origin")
            who = self.app.pc_name(origin) or (tr("clip.from_phone") if origin else "")
            self.clip_meta.setText(tr("clip.from", who=who, time=human_time(c.get("time"))).rstrip(" ·") if who else "")
            if self.clip_text.toPlainText() != text:
                self.clip_text.setPlainText(text)
            doc_h = int(self.clip_text.document().size().height() * self.clip_text.fontMetrics().lineSpacing()) + 20
            self.clip_text.setFixedHeight(max(64, min(200, doc_h)))
            same = QGuiApplication.clipboard().text() == text
            self.clip_copy.setEnabled(not same)
            self.clip_copy.setToolTip(tr("clip.same") if same else "")

    # ------------------------------------------------------------ 연결
    def _link_page(self) -> QWidget:
        p = Page("nav.link")
        # 연결 전: 번호 붙은 3단계
        self.pair_box = QWidget()
        pv = QVBoxLayout(self.pair_box)
        pv.setContentsMargins(0, 0, 0, 0)
        pv.setSpacing(0)

        def step(num: int, title_key: str) -> QVBoxLayout:
            row = QHBoxLayout()
            row.setSpacing(0)
            n = label(str(num), "stepnum")
            n.setFixedWidth(28)
            row.addWidget(n, 0, Qt.AlignTop)
            col = QVBoxLayout()
            col.setSpacing(4)
            col.addWidget(label(tr(title_key), "h3"))
            row.addLayout(col, 1)
            pv.addLayout(row)
            return col

        c1 = step(1, "link.step_install")
        c1.addWidget(label(tr("link.step_install_text"), "body2", True))
        c1.addSpacing(4)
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
        for _ in range(1):
            pv.addSpacing(16)
            ln = QFrame()
            ln.setObjectName("line")
            pv.addWidget(ln)
            pv.addSpacing(16)
        c2 = step(2, "link.step_wifi")
        self.wifi_text = label("", "body2", True)
        c2.addWidget(self.wifi_text)
        pv.addSpacing(16)
        ln = QFrame()
        ln.setObjectName("line")
        pv.addWidget(ln)
        pv.addSpacing(16)
        c3 = step(3, "link.step_code")
        self.code_text = label("", "body2", True)
        c3.addWidget(self.code_text)
        c3.addSpacing(8)
        self.code_label = label("", "code")
        c3.addWidget(self.code_label)
        self.code_left = label("", "caption")
        c3.addWidget(self.code_left)
        p.v.addWidget(self.pair_box)

        # 연결 후: 폰 행 → 함께 쓰는 PC → 모든 PC 공통 설정
        self.group_box = QWidget()
        gv = QVBoxLayout(self.group_box)
        gv.setContentsMargins(0, 0, 0, 0)
        gv.setSpacing(0)
        self.phone_rows = RowList()
        gv.addWidget(self.phone_rows)
        gv.addSpacing(24)
        add = button(tr("link.add_pc"), "flat", self._toggle_add_pc, icon="plus", icon_px=14)
        gv.addLayout(_hbox(label(tr("link.group"), "h2"), None, add))
        gv.addSpacing(4)
        gv.addWidget(label(tr("link.group_hint"), "caption", True))
        gv.addSpacing(8)
        self.peer_rows = RowList()
        gv.addWidget(self.peer_rows)
        self.add_pc_help = label(tr("link.add_pc_steps"), "caption", True)
        self.add_pc_help.setContentsMargins(0, 8, 0, 0)
        self.add_pc_help.hide()
        gv.addWidget(self.add_pc_help)
        gv.addSpacing(24)
        gv.addWidget(label(tr("link.group_settings"), "h2"))
        gv.addSpacing(8)
        self.opt_toast = QCheckBox(tr("link.opt_toast"))
        self.opt_toast.clicked.connect(lambda c: self.app.set_group_setting("toast", c))
        self.opt_dismiss = QCheckBox(tr("link.opt_dismiss_phone"))
        self.opt_dismiss.clicked.connect(lambda c: self.app.set_group_setting("dismiss_on_phone", c))
        gv.addWidget(self.opt_toast)
        gv.addSpacing(8)
        gv.addWidget(self.opt_dismiss)
        self.settings_off = label(tr("link.settings_offline"), "caption")
        self.settings_off.setContentsMargins(0, 8, 0, 0)
        gv.addWidget(self.settings_off)
        p.v.addWidget(self.group_box)
        p.v.addStretch(1)
        return p

    def _copy_url(self):
        QGuiApplication.clipboard().setText(self.url_label.text())
        self.url_copy.setText(tr("link.copied"))
        QTimer.singleShot(1500, lambda: self.url_copy.setText(tr("link.copy")))

    def _toggle_ips(self):
        self.more_ips.setVisible(not self.more_ips.isVisible())

    def _toggle_add_pc(self):
        self._add_pc_open = not self._add_pc_open
        self.add_pc_help.setVisible(self._add_pc_open)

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
        self.code_left.setText(tr("link.code_left", m=left // 60, s=f"{left % 60:02d}"))

    def _peer_row(self, peer: dict, widths: tuple[int, int, int]) -> QWidget:
        st = self.app.state
        w, h = _row_widget((16, 0, 8, 0))
        w.setFixedHeight(theme.ROW_MIN)
        ic = QLabel()
        ic.setPixmap(icons.pixmap("laptop", theme.INK2, 16))
        h.addWidget(ic)
        me = peer.get("id") == st.my_id
        name = ElideLabel()
        name.setText(peer.get("name") or "PC")
        h.addWidget(name, 1)
        if me:
            h.addWidget(label(tr("link.this_pc"), "caption"))
        on = bool(peer.get("online"))
        use = label(tr("link.in_use") if on and peer.get("id") == st.active_pc else "", "body2")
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
            import socket
            self.wifi_text.setText(tr("link.step_wifi_text", ip=primary_ip() or "-"))
            self.code_text.setText(tr("link.step_code_text", pc=socket.gethostname()))
            self._refresh_code()
            return
        n_pc = len(st.peers) or 1
        p.sub.setText(tr("page.link_sub", phone=phone, n=n_pc))
        # 폰 행
        w, h = _row_widget((16, 0, 8, 0))
        w.setFixedHeight(56)
        ic = QLabel()
        ic.setPixmap(icons.pixmap("phone", theme.INK2, 16))
        h.addWidget(ic)
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addStretch(1)
        col.addWidget(label(phone, "h3"))
        col.addLayout(_hbox(Dot(on), label(tr("status.online") if on else tr("status.offline"), "caption"), None, spacing=6))
        col.addStretch(1)
        h.addLayout(col, 1)
        h.addWidget(button(tr("link.forget"), "danger", self._forget))
        self.phone_rows.set_rows([w])
        self.phone_rows.fit_height()
        # PC 목록
        widths = (_col_width(self, ["link.in_use"]),
                  _col_width(self, ["status.online", "status.offline"], 22),
                  max(56, _col_width(self, ["link.remove"], 20)))
        self.peer_rows.set_rows([self._peer_row(x, widths) for x in st.peers])
        self.peer_rows.fit_height()
        self.opt_toast.setChecked(bool(st.settings.get("toast", True)))
        self.opt_dismiss.setChecked(bool(st.settings.get("dismiss_on_phone", False)))
        for wdg in (self.opt_toast, self.opt_dismiss):
            wdg.setEnabled(on)
        self.settings_off.setVisible(not on)

    # ------------------------------------------------------------ 전체 새로 그리기
    def refresh(self):
        dev = self.app.phone()
        paired, on = bool(dev), self.app.connected()
        phone = (self.app.state.phone.get("name") or (dev or {}).get("name") or "Android") if dev else ""
        self.setWindowTitle(tr("app.window_title_phone", phone=phone) if paired else tr("app.window_title"))
        self.phone_name.setText(phone if paired else tr("status.no_phone"))
        self.phone_dot.set(on)
        self.phone_state.setText(tr("status.online") if on else tr("status.offline") if paired else tr("status.pair_hint"))
        for key in ("sms", "files", "clip"):
            self.pages[key].set_offline(paired, on, phone)
        self._fill_notifs(phone)
        self._fill_sms(phone)
        self._fill_files()
        self._fill_clip()
        self._fill_link(phone)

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

