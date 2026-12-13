"""화면 캡처: 모든 페이지를 PNG로 (화면 밖에서 그려 사용자 화면을 가리지 않음).

python tools/screens.py <lang> <출력 폴더> [--empty]
임시 APPDATA·LOCALAPPDATA를 써서 실제 설정과 섞지 않는다. 폰 연결 상태는 가짜 무리 상태로 채운다.
"""
import os
import sys
import tempfile
import time
from pathlib import Path

lang = sys.argv[1] if len(sys.argv) > 1 else "ko"
out = Path(sys.argv[2] if len(sys.argv) > 2 else "shots")
empty = "--empty" in sys.argv
tmp = tempfile.mkdtemp()
os.environ["APPDATA"] = os.environ["LOCALAPPDATA"] = tmp
os.environ["USERNAME"] = "screens"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtWidgets import QApplication  # noqa: E402

from deskhook_app import i18n  # noqa: E402
from deskhook_app.app import DeskhookApp  # noqa: E402
from deskhook_app.ui import theme  # noqa: E402

qapp = QApplication(sys.argv[:1])
theme.apply(qapp)
import socket  # noqa: E402


def free(kind=socket.SOCK_STREAM):
    s = socket.socket(socket.AF_INET, kind)
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


app = DeskhookApp(qapp, port=free(), udp_port=free(socket.SOCK_DGRAM))
app.cfg["lang"] = lang
i18n.set_lang(lang)
app.tray.hide()
now = int(time.time() * 1000)
if not empty:
    app.cfg["devices"] = {"t": {"token": "t", "name": "Galaxy S25"}}
    app.bridge.connected = lambda: True
    me = app.state.my_id
    app.state.apply("snapshot", {
        "notifs": [
            {"key": "1", "app": "카카오톡", "pkg": "com.kakao.talk", "title": "김지수", "text": "내일 회의 자료 보내 주실 수 있어요?", "time": now - 60_000},
            {"key": "2", "app": "메시지", "title": "010-2345-6789", "text": "[택배] 오늘 18시 사이 도착 예정입니다.",
             "time": now - 600_000, "sms_from": "010-2345-6789"},
            {"key": "3", "app": "캘린더", "pkg": "com.calendar", "title": "주간 회의", "text": "오후 2:00 · 3층 회의실", "time": now - 3_600_000},
            {"key": "4", "app": "메시지", "title": "엄마", "text": "저녁 먹고 와?", "time": now - 90_000_000,
             "sms_from": "010-5555-1234"},
            {"key": "5", "app": "은행", "pkg": "com.bank", "title": "입금 알림", "text": "급여 입금 · 잔액 확인하기", "time": now - 95_000_000},
        ],
        "clip": {"id": "pc-x-1", "text": "서울시 중구 세종대로 110", "origin": "pc-x"},
        "sms_log": [
            {"id": "s1", "to": "010-2345-6789", "body": "네, 문 앞에 두세요.", "time": now - 500_000, "state": "sent", "by": "pc-x"},
            {"id": "s2", "to": "010-9876-5432", "body": "10분 늦어요.", "time": now - 30_000, "state": "queued", "by": me},
            {"id": "s3", "to": "010-5555-1234", "body": "응, 7시쯤 도착해요.", "time": now - 89_000_000, "state": "sent", "by": me},
        ],
        "file_log": [
            {"id": "f1", "name": "IMG_20261213_101500.jpg", "size": 3_200_000, "dir": "to_pc", "pc": me, "time": now - 200_000},
            {"id": "f2", "name": "견적서_2026-12.pdf", "size": 420_000, "dir": "to_phone", "pc": me, "time": now - 900_000},
        ],
        "settings": {"clip_share": True, "toast": True, "dismiss_on_phone": False},
        "peers": [{"id": me, "name": "NINEROW-MAIN", "online": True}, {"id": "pc-x", "name": "노트북 (거실)", "online": True}],
        "active_pc": me,
    })
    app.state.phone = {"name": "Galaxy S25", "model": "SM-S931N", "app_version": "0.1.0"}
    from collections import deque
    app.state.clip_recent = deque([
        {"text": "서울시 중구 세종대로 110", "origin": "pc-x", "time": now - 120_000},
        {"text": "https://github.com/wind2sp/deskhook", "origin": "", "time": now - 1_800_000},
        {"text": "회의실 와이파이: NINEROW-5G", "origin": me, "time": now - 7_200_000}], maxlen=5)
w = app.main_window()
w.move(-4000, 60)
w.show()
out.mkdir(parents=True, exist_ok=True)
for key in ("notifs", "sms", "files", "clip", "link"):
    w.go(key)
    w.refresh()
    for _ in range(5):
        qapp.processEvents()
    w.grab().save(str(out / f"{lang}{'-empty' if empty else ''}-{key}.png"))
print("saved", out)
app.bridge.stop()
