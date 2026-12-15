"""자체 점검 (--selftest): 빌드 끝과 자동 업데이트(받은 새 exe)에서 돌린다. 0 = 통과."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import traceback
from pathlib import Path


def run() -> int:
    ok = True
    log = []

    def step(name, fn):
        nonlocal ok
        try:
            fn()
            log.append(f"ok   {name}")
        except Exception:
            ok = False
            log.append(f"FAIL {name}\n{traceback.format_exc()}")

    from .common import resource

    def assets():
        for n in ("app.ico", "app.png", "app_small.png"):
            assert resource("assets", n).is_file(), n
        for n in ("ko", "en", "ja", "zh"):
            assert resource("deskhook_app", "locales", f"{n}.json").is_file(), n

    def locales():
        keys = None
        for n in ("ko", "en", "ja", "zh"):
            d = json.loads(resource("deskhook_app", "locales", f"{n}.json").read_text("utf-8"))
            if keys is None:
                keys = set(d)
            assert set(d) == keys, (n, sorted(set(d) ^ keys)[:10])

    def server_roundtrip():
        """임시 포트에 서버를 띄우고 짝짓기 → WebSocket → 알림·클립보드 → 파일 올리기까지."""
        import asyncio
        import socket
        import aiohttp
        from .bridge import Bridge

        def free_port(kind=socket.SOCK_STREAM):
            s = socket.socket(socket.AF_INET, kind)
            s.bind(("127.0.0.1", 0))
            p = s.getsockname()[1]
            s.close()
            return p

        with tempfile.TemporaryDirectory() as d:
            class Cfg(dict):
                def save(self):
                    pass
            cfg = Cfg(pc_id="pc-test", devices={}, download_dir=d)
            events = []
            b = Bridge(cfg, on_event=lambda k, m: events.append((k, m)), port=free_port(), udp_port=free_port(socket.SOCK_DGRAM))
            b.start()
            try:
                async def go():
                    base = f"http://127.0.0.1:{b.port}"
                    async with aiohttp.ClientSession() as s:
                        r = await s.post(base + "/pair", json={"code": "000000" if b.code != "000000" else "111111"})
                        assert r.status == 403
                        r = await s.post(base + "/pair", json={"code": b.current_code(), "name": "test"})
                        tok = (await r.json())["token"]
                        async with s.ws_connect(f"{base}/ws?token={tok}") as ws:
                            await ws.send_json({"t": "notif", "key": "k1", "title": "t"})
                            await ws.send_json({"t": "ping"})
                            assert (await ws.receive_json(timeout=5))["t"] == "pong"
                            r = await s.post(f"{base}/upload?token={tok}&name=../a.txt", data=b"hello")
                            assert r.status == 200
                        r = await s.get(base + "/ws?token=bad")
                        assert r.status == 401
                asyncio.run(go())
            finally:
                b.stop()
            assert (Path(d) / "a.txt").read_bytes() == b"hello"
            kinds = [k for k, _ in events]
            assert "paired" in kinds and "notif" in kinds and "file_received" in kinds, kinds

    def state_logic():
        from .state import GroupState
        a = GroupState("pc-a")
        assert a.apply("snapshot", {"notifs": [{"key": "1", "title": "x"}], "active_pc": "pc-b"}) is None
        assert a.apply("notif", {"key": "2", "title": "y"}) is None          # 다른 PC를 쓰는 중이면 팝업 없음
        a.apply("active_pc", {"id": ""})
        assert a.apply("notif", {"key": "3"}) == "toast"
        assert a.apply("clip", {"id": "pc-b-1", "text": "hi", "origin": "pc-b"}) == "clip_set"
        assert a.apply("clip", {"id": "pc-b-1", "text": "hi", "origin": "pc-b"}) is None   # 같은 것 다시
        assert a.local_clip_changed("hi") is False                                   # 받은 것을 되돌려 보내지 않음

    def download_folder():
        import tempfile
        from pathlib import Path
        from .common import default_download_dir, overlaps_app
        with tempfile.TemporaryDirectory() as d:
            app = Path(d) / "Downloads" / "Deskhook"
            assert overlaps_app(app, app)                       # zip을 받는 폴더에 푼 경우
            assert overlaps_app(app / "_internal", app)
            assert not overlaps_app(app.parent, app)            # 위쪽 폴더는 섞이지 않는다
            assert not overlaps_app(Path(d) / "Downloads" / "Deskhook 받은 파일", app)
        assert default_download_dir("ko").endswith("Deskhook 받은 파일")
        assert default_download_dir("en").endswith("Deskhook Received")

    def gui():
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication(sys.argv[:1])
        from .ui import theme
        theme.apply(app)
        assert app.styleSheet() and "QMenu" in app.styleSheet()
        from .ui import icons
        for n in icons.NAMES:
            assert not icons.pixmap(n, theme.INK2, 16).isNull(), n
        from .ui.widgets import app_icon
        assert not app_icon().isNull()
        if sys.platform == "win32" and getattr(sys, "frozen", False):   # 작업 표시줄 아이콘 경로(exe)
            from . import taskbar
            t = taskbar._targets()
            assert t is not None, "taskbar targets"
            assert Path(t[1].rsplit(",", 1)[0]).is_file(), t[1]

    step("assets", assets)
    step("locales", locales)
    step("state", state_logic)
    step("download_folder", download_folder)
    step("server", server_roundtrip)
    if "--no-gui" not in sys.argv:
        step("gui", gui)
    try:
        from .common import LOCAL_DIR
        LOCAL_DIR.mkdir(parents=True, exist_ok=True)
        (LOCAL_DIR / "selftest.log").write_text("\n".join(log), "utf-8")
    except OSError:
        pass
    if not getattr(sys, "frozen", False):
        print("\n".join(log))
    return 0 if ok else 1
