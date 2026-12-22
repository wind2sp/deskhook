"""앱 전체: 한 번만 켜기, 트레이, 서버(bridge) 연결, 그룹 상태, 클립보드 함께 쓰기, 사용자 활동 알리기, 자동 업데이트."""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QAction, QGuiApplication, QImage
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QWidget

from . import __version__, i18n
from .bridge import Bridge
from .common import APP_ID, LOCAL_DIR, Config, resource
from .i18n import tr
from .state import GroupState
from .ui.update_ui import UpdateController
from .ui.widgets import ZMenu, app_icon, notice

SERVER = "Deskhook-" + (os.environ.get("USERNAME") or os.environ.get("USER") or "user")
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_PRIMARY_MUTEX = None


def become_primary() -> bool:
    global _PRIMARY_MUTEX
    if sys.platform != "win32":
        return True
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.CreateMutexW.restype = ctypes.c_void_p
        h = k.CreateMutexW(None, False, "Local\\Deskhook.Primary")
        already = k.GetLastError() == 183
        if not h:
            return True
        if already:
            k.CloseHandle(ctypes.c_void_p(h))
            return False
        _PRIMARY_MUTEX = h
        return True
    except Exception:
        return True


def send_to_running(argv: list[str]) -> bool:
    s = QLocalSocket()
    s.connectToServer(SERVER)
    if not s.waitForConnected(400):
        return False
    s.write(json.dumps({"argv": argv}).encode("utf-8"))
    s.flush()
    s.waitForBytesWritten(1500)
    s.disconnectFromServer()
    return True


def idle_ms() -> int:
    """마지막 키보드·마우스 입력 뒤 지난 시간(ms)."""
    if sys.platform != "win32":
        return 0
    import ctypes

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
    li = LASTINPUTINFO()
    li.cbSize = ctypes.sizeof(li)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(li)):
        return 0
    return max(0, (ctypes.windll.kernel32.GetTickCount() - li.dwTime) & 0xFFFFFFFF)


def screen_locked() -> bool:
    """잠금 화면이면 입력 데스크톱을 열 수 없다."""
    if sys.platform != "win32":
        return False
    import ctypes
    u = ctypes.windll.user32
    h = u.OpenInputDesktop(0, False, 0x0100)  # DESKTOP_SWITCHDESKTOP
    if not h:
        return True
    ok = u.SwitchDesktop(h)
    u.CloseDesktop(h)
    return not ok


class DeskhookApp(QObject):
    event = Signal(str, object)          # 서버 스레드 → 화면 스레드

    def __init__(self, qapp: QApplication, port: int | None = None, udp_port: int | None = None):
        super().__init__()
        self.qapp = qapp
        self.cfg = Config()
        i18n.set_lang(self.cfg.get("lang") or None)
        self.state = GroupState(self.cfg["pc_id"])
        self._hidden = QWidget()
        self._hidden.setWindowIcon(app_icon())
        self.window = None
        self.server = QLocalServer(self)
        QLocalServer.removeServer(SERVER)
        self.server.listen(SERVER)
        self.server.newConnection.connect(self._on_connection)

        apk = resource("android", "Deskhook.apk")
        if not apk.is_file():                       # 소스에서 실행: 빌드한 APK 자리
            apk = resource("android", "dist", "Deskhook.apk")
        kw = {}
        if port:
            kw["port"] = port
        if udp_port:
            kw["udp_port"] = udp_port
        self.bridge = Bridge(self.cfg, on_event=lambda k, d: self.event.emit(k, d), apk_path=apk, **kw)
        self.event.connect(self._on_event)
        self.start_error = None
        try:
            self.bridge.start()
        except OSError as e:
            self.start_error = e

        self._make_tray()
        self.updates = UpdateController(self)

        cb = QGuiApplication.clipboard()
        cb.dataChanged.connect(self._clipboard_changed)
        self._presence = QTimer(self)
        self._presence.setInterval(5000)
        self._presence.timeout.connect(self._send_presence)
        self._presence.start()
        self._last_presence = None
        self.set_autostart(bool(self.cfg.get("autostart", True)), save=False)

    # ------------------------------------------------------------ 상태 묻기
    def phone(self) -> dict | None:
        devs = self.cfg.get("devices") or {}
        return next(iter(devs.values()), None)

    def paired(self) -> bool:
        return bool(self.phone())

    def connected(self) -> bool:
        return self.bridge.connected()

    def pc_name(self, pc_id) -> str:
        if not pc_id:
            return ""
        for p in self.state.peers:
            if p.get("id") == pc_id:
                return p.get("name") or ""
        return ""

    # ------------------------------------------------------------ 서버 → 화면
    def _on_event(self, kind: str, data):
        data = data or {}
        if kind in ("connected", "disconnected", "paired"):
            if kind == "paired":
                self.notify(tr("link.paired", name=data.get("name", "")), target=("link",))
            self._send_presence(force=True)
        elif kind == "unpaired":
            self.cfg["devices"] = {}
            self.cfg.save()
            self.state = GroupState(self.cfg["pc_id"])
            self.notify(tr("link.unpaired"), target=("link",))
        elif kind == "file_received":
            from pathlib import Path
            self.notify(tr("files.received", name=Path(data.get("path", "")).name), target=("files",))
        elif kind == "clip_image":
            self._take_clip_image(data.get("path", ""))
        elif kind == "pair_fail":
            pass
        else:
            todo = self.state.apply(kind, data)
            if todo == "clip_set" and self.cfg.get("clip_share_this_pc", True):
                self.set_clipboard(self.state.clip.get("text") or "")
            elif todo == "toast":
                n = self.state.notifs.get(data.get("key"), {})
                title, icon = self._toast_head(n)
                self.notify(n.get("text") or "", title, icon=icon,
                            target=("sms", n["sms_from"]) if n.get("sms_from") else ("notifs",))
        self.refresh()

    def refresh(self):
        if self.window is not None:
            self.window.refresh()
        on = self.connected()
        self.tray.setToolTip(f"{tr('app.brand')} {__version__} · " +
                             (tr("status.online") if on else tr("status.offline") if self.paired() else tr("status.no_phone")))

    # ------------------------------------------------------------ 화면 → 폰
    def dismiss(self, key: str):
        if not self.bridge.dismiss(key):
            self.state.notifs.pop(key, None)       # 연결이 없으면 이 PC에서만 지움(다음 연결 때 스냅숏으로 다시 맞춤)
            self.refresh()

    def set_group_setting(self, key: str, value):
        s = dict(self.state.settings)
        s[key] = value
        if not self.bridge.set_settings(s, self.state.settings_ver):
            notice(self.widget(), "warning", tr("common.not_connected"))
        self.refresh()

    def forget_phone(self):
        for tok in list((self.cfg.get("devices") or {}).keys()):
            self.bridge.forget_device(tok)
        self.state = GroupState(self.cfg["pc_id"])
        self.bridge.new_code()
        self.refresh()
        if self.window is not None:
            self.window.go("link")

    # ------------------------------------------------------------ 클립보드
    def set_clipboard(self, text: str):
        from .state import text_hash
        self.state._last_clip_hash = text_hash(text)
        QGuiApplication.clipboard().setText(text)

    def _clipboard_changed(self):
        if not self.cfg.get("clip_share_this_pc", True) or not self.connected():
            return
        md = QGuiApplication.clipboard().mimeData()
        if md is None:
            return
        # 비밀번호 관리자 등이 '기록·공유하지 말 것'으로 표시한 클립보드는 보내지 않는다
        if md.hasFormat("ExcludeClipboardContentFromMonitorProcessing") or \
                md.hasFormat('application/x-qt-windows-mime;value="ExcludeClipboardContentFromMonitorProcessing"'):
            return
        if not md.hasText():
            if md.hasImage():
                self._send_clip_image(QImage(md.imageData()))
            return
        text = md.text()
        if self.state.local_clip_changed(text):
            cid = self.bridge.send_clip(text)
            if cid:
                self.state.mark_sent_clip(cid, text)
                self.refresh()

    # ------------------------------------------------------------ 사진 클립보드
    CLIP_IMAGE_MAX = 30 * 1024 * 1024
    _last_img_sig = ""
    _img_set_at = 0.0

    @staticmethod
    def _img_sig(img: QImage) -> str:
        c = img.convertToFormat(QImage.Format_RGB32)
        return f"{c.width()}x{c.height()}:" + hashlib.sha1(bytes(c.constBits())).hexdigest()

    def _take_clip_image(self, path: str):
        """폰에서 복사해 보낸 사진: 이 PC 클립보드에 넣는다. 파일은 받은 파일 폴더에도 남는다."""
        from pathlib import Path
        img = QImage(path)
        share = self.cfg.get("clip_share_this_pc", True) and self.state.settings.get("clip_share", True)
        if img.isNull() or not share:
            self.notify(tr("files.received", name=Path(path).name))
            return
        self._last_img_sig = self._img_sig(img)
        self._img_set_at = time.monotonic()
        QGuiApplication.clipboard().setImage(img)
        self.notify(tr("clip.image_from_phone"))

    def _send_clip_image(self, img: QImage):
        """이 PC에서 복사한 사진을 폰 클립보드로(폰이 받아 넣는다)."""
        if img.isNull() or not self.state.settings.get("clip_share", True):
            return
        if time.monotonic() - self._img_set_at < 3:      # 방금 폰에서 받아 넣은 것
            return
        sig = self._img_sig(img)
        if sig == self._last_img_sig:
            return
        self._last_img_sig = sig
        d = LOCAL_DIR / "clip"
        try:
            d.mkdir(parents=True, exist_ok=True)
            for old in sorted(d.glob("pc-*.png"), key=lambda p: p.stat().st_mtime, reverse=True)[3:]:
                old.unlink(missing_ok=True)
            path = d / f"pc-{int(time.time() * 1000)}.png"
            if not img.save(str(path), "PNG"):
                return
            if path.stat().st_size > self.CLIP_IMAGE_MAX:
                path.unlink(missing_ok=True)
                self.notify(tr("clip.image_too_big"))
                return
        except OSError:
            return
        self.bridge.offer_file(path, clip=True)

    # ------------------------------------------------------------ 사용자 활동 (지금 쓰는 PC 정하기)
    def _send_presence(self, force: bool = False):
        if not self.connected():
            return
        idle, locked = idle_ms(), screen_locked()
        bucket = (locked, idle < 10_000, idle // 60_000)
        if force or bucket != self._last_presence or idle < 10_000:
            self._last_presence = bucket
            self.bridge.presence(idle, locked)

    # ------------------------------------------------------------ 트레이
    def _make_tray(self):
        self.tray = QSystemTrayIcon(app_icon(), self)
        m = ZMenu()
        m.addAction(tr("tray.open"), self.bring_to_front)
        self.tray_update = QAction(tr("menu.check_update"), m)
        self.tray_update.triggered.connect(lambda: self.updates.ask() if self.updates.pending else
                                           self.updates.check(manual=True))
        m.addAction(self.tray_update)
        m.addAction(tr("menu.about"), lambda: self.main_window()._about())
        m.addSeparator()
        m.addAction(tr("tray.quit"), self.quit_app)
        self.tray.setContextMenu(m)
        self._tray_menu = m
        self._toast_target = None
        self.tray.messageClicked.connect(self._toast_clicked)
        self.tray.activated.connect(lambda r: self.bring_to_front() if r == QSystemTrayIcon.Trigger else None)
        self.tray.show()
        self.refresh()
        if getattr(self.cfg, "download_moved", ""):
            self.notify(tr("files.folder_moved", path=self.cfg["download_dir"]))

    @staticmethod
    def _toast_head(n: dict):
        """폰 알림의 PC 알림 제목과 그림: 어느 앱에서 왔는지 보이게 '앱 · 제목', 그림은 알림 목록과 같은 앱 타일."""
        from .ui import art, theme
        from PySide6.QtGui import QIcon
        app = (n.get("app") or n.get("pkg") or "").strip()
        title = (n.get("title") or "").strip()
        head = f"{app} · {title}" if app and title and title != app else (title or app or tr("app.brand"))
        if n.get("sms_from"):
            pm = art.tile_pixmap("sms", px=64, color=theme.ACCENT, icon="message")
        else:
            pm = art.tile_pixmap(n.get("pkg") or app or "?", app or "?", px=64)
        return head, QIcon(pm)

    def notify(self, msg: str, title: str | None = None, target: tuple | None = None, icon=None):
        """오른쪽 아래 알림. target은 알림을 눌렀을 때 열 곳: ("sms", 번호) · ("notifs",) · ("files",) · ("link",)."""
        if QSystemTrayIcon.supportsMessages():
            self._toast_target = target    # Windows는 마지막 알림만 보이므로 마지막 것만 기억한다
            self.tray.showMessage(title or tr("app.brand"), msg, icon or app_icon(), 5000)

    def _toast_clicked(self):
        target, self._toast_target = self._toast_target, None
        w = self.main_window()
        w.bring_to_front()
        w.open_target(target)

    # update_ui가 쓰는 것
    def widget(self):
        return self.window if self.window is not None and self.window.isVisible() else self._hidden

    def isVisible(self) -> bool:
        return self.window is not None and self.window.isVisible()

    def update_found(self, version: str):
        self.tray_update.setText(tr("upd.menu_install", new=version))
        if self.window is not None:
            self.window.set_update(version, bool((self.updates.pending or {}).get("important")))

    def _notify(self, msg: str):
        self.notify(msg)

    def save_all(self):
        self.cfg.save()

    # ------------------------------------------------------------ 창
    def main_window(self):
        if self.window is None:
            from .ui.main_window import MainWindow
            self.window = MainWindow(self)
        return self.window

    def bring_to_front(self):
        self.main_window().bring_to_front()

    def window_hidden(self):
        if not self.cfg.get("_tray_told"):
            self.cfg["_tray_told"] = True
            self.cfg.save()
            self.notify(tr("tray.still_running"))

    def set_language(self, code: str):
        self.cfg["lang"] = code
        self.cfg.save()
        i18n.set_lang(code)
        geo = None
        if self.window is not None:
            geo = self.window.saveGeometry()
            self.window.deleteLater()
            self.window = None
        self._make_tray_texts()
        w = self.main_window()
        if geo is not None:
            w.restoreGeometry(geo)
        w.bring_to_front()

    def _make_tray_texts(self):
        self.tray.hide()
        self._make_tray()

    def set_autostart(self, on: bool, save: bool = True):
        if save:
            self.cfg["autostart"] = bool(on)
            self.cfg.save()
        if sys.platform != "win32" or not getattr(sys, "frozen", False):
            return
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
                if on:
                    winreg.SetValueEx(k, "Deskhook", 0, winreg.REG_SZ, f'"{sys.executable}" --tray')
                else:
                    try:
                        winreg.DeleteValue(k, "Deskhook")
                    except FileNotFoundError:
                        pass
        except OSError:
            pass

    def quit_app(self):
        self.cfg.save()
        self.bridge.stop()
        self.tray.hide()
        self.qapp.quit()

    # ------------------------------------------------------------ 두 번째 실행
    def _on_connection(self):
        sock = self.server.nextPendingConnection()
        if sock is None:
            return
        buf = bytearray()

        def read():
            buf.extend(bytes(sock.readAll()))

        def done():
            try:
                argv = json.loads(bytes(buf).decode("utf-8")).get("argv", [])
            except ValueError:
                argv = []
            self.handle(argv)
        sock.readyRead.connect(read)
        sock.disconnected.connect(done)

    def handle(self, argv: list[str]):
        if "--tray" in argv:
            return
        self.bring_to_front()


def run_gui(argv: list[str]) -> int:
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except Exception:
            pass
    qapp = QApplication(sys.argv[:1])
    qapp.setApplicationName("Deskhook")
    qapp.setOrganizationName("NINEROW partners")
    qapp.setApplicationVersion(__version__)
    if send_to_running(argv):
        return 0
    if not become_primary():
        import time
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if send_to_running(argv):
                return 0
            time.sleep(0.1)
    from .ui import theme
    theme.apply(qapp)
    qapp.setWindowIcon(app_icon())
    qapp.setQuitOnLastWindowClosed(False)
    app = DeskhookApp(qapp)
    if app.start_error is not None:
        notice(app.widget(), "error", tr("err.port_in_use", port=app.bridge.port))
    if "--tray" not in argv:
        app.bring_to_front()
    return qapp.exec()
