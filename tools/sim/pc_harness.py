"""시험용 PC 앱: 진짜 DeskhookApp을 임시 설정으로 띄우고, 127.0.0.1 제어 포트로 상태를 묻고 동작을 시킨다.

python pc_harness.py <이름> <포트> <제어포트>
창은 화면 밖(-4000)에서만 그린다. 트레이 아이콘은 숨긴다.
"""
import json
import os
import queue
import socket
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

name, port, ctrl = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
root = Path(tempfile.gettempdir()) / f"deskhook-sim-{name}"
root.mkdir(exist_ok=True)
os.environ["APPDATA"] = os.environ["LOCALAPPDATA"] = str(root)
os.environ["USERNAME"] = f"sim-{name}"
socket.gethostname = lambda: name
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from deskhook_app.app import DeskhookApp  # noqa: E402
from deskhook_app.ui import theme  # noqa: E402

qapp = QApplication(sys.argv[:1])
qapp.setQuitOnLastWindowClosed(False)
theme.apply(qapp)
app = DeskhookApp(qapp, port=port, udp_port=port + 1)
app.cfg["download_dir"] = str(root / "Downloads")
app.cfg["update_check"] = False
app.tray.hide()
events = []
app.event.connect(lambda k, d: events.append([round(time.time(), 2), k]))
jobs: "queue.Queue" = queue.Queue()


def state():
    st = app.state
    dl = root / "Downloads"
    return {
        "name": name, "pc_id": st.my_id, "paired": app.paired(), "connected": app.connected(),
        "code": app.bridge.current_code(), "phone": st.phone,
        "notifs": st.notif_list(), "sms_in": list(st.sms_in.values()), "sms_log": st.sms_log,
        "file_log": st.file_log, "clip": st.clip, "clip_recent": list(st.clip_recent),
        "peers": st.peers, "active_pc": st.active_pc, "settings": st.settings,
        "clipboard": QGuiApplication.clipboard().text(),
        "downloads": sorted(p.name for p in dl.iterdir()) if dl.is_dir() else [],
        "events": events[-40:],
    }


def run(op, q):
    if op == "state":
        return state()
    if op == "sms":
        return {"id": app.bridge.send_sms(q["to"], q["body"])}
    if op == "clip":
        QGuiApplication.clipboard().setText(q["text"])
        return {"ok": True}
    if op == "file":
        return {"id": app.bridge.offer_file(q["path"])}
    if op == "dismiss":
        app.dismiss(q["key"])
        return {"ok": True}
    if op == "setting":
        app.set_group_setting(q["key"], q["value"] == "1")
        return {"ok": True}
    if op == "presence":
        # 사용 중 흉내: idle 0 → 이 PC가 '지금 쓰는 PC'
        return {"ok": app.bridge.presence(int(q.get("idle", 0)), False)}
    if op == "shot":
        w = app.main_window()
        w.move(-4000, 60)
        w.show()
        w.go(q["page"])
        w.refresh()
        qapp.processEvents()
        w.grab().save(q["out"])
        return {"ok": True}
    if op == "quit":
        QTimer.singleShot(100, qapp.quit)
        return {"ok": True}
    return {"error": "op"}


def pump():
    while not jobs.empty():
        op, q, box, ev = jobs.get()
        try:
            box.append(run(op, q))
        except Exception as e:  # noqa: BLE001
            box.append({"error": repr(e)})
        ev.set()


t = QTimer()
t.timeout.connect(pump)
t.start(50)


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        box, ev = [], threading.Event()
        jobs.put((u.path.strip("/"), q, box, ev))
        ev.wait(10)
        body = json.dumps(box[0] if box else {"error": "timeout"}, ensure_ascii=False, default=str).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", ctrl), H).serve_forever, daemon=True).start()
print(f"ready {name} port={port} ctrl={ctrl} err={app.start_error}", flush=True)
qapp.exec()
