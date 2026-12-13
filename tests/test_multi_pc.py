"""노트북 두 대(A·B) + 폰 하나 — docs/MULTI_PC.md 2장의 동작을 가짜 폰(허브)으로 확인한다.

python tests/test_multi_pc.py      (pytest로도 돈다)
가짜 폰은 docs/PROTOCOL.md대로 두 PC 서버에 동시에 붙고, PC에서 온 것을 다른 PC로 전달한다.
"""
from __future__ import annotations

import asyncio
import socket
import sys
import tempfile
import time
from pathlib import Path

import aiohttp

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from deskhook_app.bridge import Bridge  # noqa: E402
from deskhook_app.state import GroupState  # noqa: E402


def free_port(kind=socket.SOCK_STREAM):
    s = socket.socket(socket.AF_INET, kind)
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Cfg(dict):
    def save(self):
        pass


class PC:
    """PC 앱의 화면 없는 몸: 서버 + 무리 상태 + 클립보드 흉내."""

    def __init__(self, name, folder):
        self.id = "pc-" + name
        self.cfg = Cfg(pc_id=self.id, devices={}, download_dir=str(folder))
        self.state = GroupState(self.id)
        self.clipboard = ""
        self.toasts = []
        self.b = Bridge(self.cfg, on_event=self.on_event, port=free_port(), udp_port=free_port(socket.SOCK_DGRAM))
        self.b.start()

    def on_event(self, kind, data):
        todo = self.state.apply(kind, data or {})
        if todo == "clip_set":
            self.clipboard = self.state.clip["text"]
        elif todo == "toast":
            self.toasts.append(data.get("key"))

    def copy(self, text):
        """사용자가 이 PC에서 복사함."""
        self.clipboard = text
        if self.state.local_clip_changed(text):
            cid = self.b.send_clip(text)
            self.state.mark_sent_clip(cid, text)


class FakePhone:
    """허브: 모든 PC에 붙고, 상태 원본을 들고, 전달한다."""

    def __init__(self):
        self.id = "phone-1"
        self.pcs = {}        # pc_id → {"ws", "name", "presence"}
        self.notifs = {}
        self.clip = {}
        self.sms_log = []
        self.settings = {"clip_share": True, "toast": True, "dismiss_on_phone": False, "muted_pkgs": []}
        self.ver = 1
        self.active = ""
        self.seq = 0
        self.session = None
        self.sms_queue = []

    async def pair_and_connect(self, pc: PC):
        base = f"http://127.0.0.1:{pc.b.port}"
        r = await self.session.post(base + "/pair", json={"code": pc.b.current_code(), "name": "Galaxy",
                                                           "phone_id": self.id, "group": "g1"})
        tok = (await r.json())["token"]
        ws = await self.session.ws_connect(f"{base}/ws?token={tok}")
        self.pcs[pc.id] = {"ws": ws, "name": pc.id, "presence": None}
        await ws.send_json(self.snapshot())
        await self.broadcast({"t": "peers", "peers": self.peers()})
        asyncio.ensure_future(self.reader(pc.id, ws))

    def peers(self):
        return [{"id": k, "name": v["name"], "online": True} for k, v in self.pcs.items()]

    def snapshot(self):
        return {"t": "snapshot", "notifs": list(self.notifs.values()), "clip": self.clip, "sms_log": self.sms_log,
                "settings": self.settings, "ver": self.ver, "peers": self.peers(), "active_pc": self.active}

    async def broadcast(self, msg, skip=None):
        for pid, p in self.pcs.items():
            if pid != skip and not p["ws"].closed:
                await p["ws"].send_json(msg)

    async def reader(self, pid, ws):
        async for m in ws:
            msg = m.json()
            t = msg["t"]
            if t == "clip":
                self.clip = {"id": msg["id"], "text": msg["text"], "origin": pid}
                await self.broadcast({"t": "clip", **self.clip}, skip=pid)
            elif t == "notif_dismiss":
                self.notifs.pop(msg["key"], None)
                await self.broadcast({"t": "notif_removed", "key": msg["key"]})
            elif t == "sms_send":
                e = {"id": msg["id"], "to": msg["to"], "body": msg["body"], "time": int(time.time() * 1000),
                     "state": "queued", "by": pid}
                self.sms_log.append(e)
                self.sms_queue.append(e["id"])
                await self.broadcast({"t": "sms_log", "entry": e})
                e = dict(e, state="sent")
                self.sms_log[-1] = e
                await self.broadcast({"t": "sms_log", "entry": e})
            elif t == "settings_set":
                self.settings = dict(self.settings, **msg["settings"])
                self.ver += 1
                await self.broadcast({"t": "settings", "settings": self.settings, "ver": self.ver})
            elif t == "presence":
                self.pcs[pid]["presence"] = msg
                cands = [(p["presence"]["idle_ms"], k) for k, p in self.pcs.items()
                         if p["presence"] and not p["presence"]["locked"]]
                best = min(cands)[1] if cands and min(cands)[0] < 120_000 else ""
                if best != self.active:
                    self.active = best
                    await self.broadcast({"t": "active_pc", "id": best})

    async def notify(self, key, title):
        n = {"t": "notif", "key": key, "app": "카카오톡", "title": title, "text": "안녕", "time": int(time.time() * 1000)}
        self.notifs[key] = n
        await self.broadcast(n)

    async def phone_copy(self, text):
        self.seq += 1
        self.clip = {"id": f"{self.id}-{self.seq}", "text": text, "origin": self.id}
        await self.broadcast({"t": "clip", **self.clip})


async def settle():
    await asyncio.sleep(0.4)


async def scenario(tmp: Path):
    a, b = PC("a", tmp / "a"), PC("b", tmp / "b")
    phone = FakePhone()
    try:
        async with aiohttp.ClientSession() as s:
            phone.session = s
            await phone.pair_and_connect(a)
            await phone.pair_and_connect(b)
            await settle()
            assert {p["id"] for p in a.state.peers} == {"pc-a", "pc-b"} == {p["id"] for p in b.state.peers}

            # 1) A를 쓰는 중 → 알림은 둘 다 목록에, 팝업은 A만
            a.b.presence(500, False)
            b.b.presence(600_000, False)
            await settle()
            assert a.state.active_pc == b.state.active_pc == "pc-a"
            await phone.notify("k1", "회의 10분 전")
            await settle()
            assert "k1" in a.state.notifs and "k1" in b.state.notifs
            assert a.toasts == ["k1"] and b.toasts == []

            # 2) A에서 닫으면 B에서도 사라짐
            a.b.dismiss("k1")
            await settle()
            assert "k1" not in a.state.notifs and "k1" not in b.state.notifs

            # 3) A에서 복사 → B 클립보드, 되돌아오지 않음
            a.copy("주소: 서울시 중구")
            await settle()
            assert b.clipboard == "주소: 서울시 중구"
            assert phone.clip["origin"] == "pc-a"
            b.copy(b.clipboard)               # B의 클립보드 '변경' 이벤트가 다시 와도
            await settle()
            assert phone.clip["origin"] == "pc-a", "클립보드가 되돌아감"

            # 4) 폰에서 복사 → 두 PC 모두
            await phone.phone_copy("123456")
            await settle()
            assert a.clipboard == b.clipboard == "123456"

            # 5) A와 B가 거의 동시에 문자 → 둘 다 같은 기록
            a.b.send_sms("010-0000-0000", "A에서")
            b.b.send_sms("010-1111-1111", "B에서")
            await settle()
            assert len(phone.sms_queue) == 2
            for pc in (a, b):
                assert sorted(e["body"] for e in pc.state.sms_log) == ["A에서", "B에서"]
                assert all(e["state"] == "sent" for e in pc.state.sms_log)

            # 6) 설정은 어느 PC에서 바꿔도 모두 같음
            b.b.set_settings(dict(b.state.settings, dismiss_on_phone=True), b.state.settings_ver)
            await settle()
            assert a.state.settings["dismiss_on_phone"] is True and b.state.settings_ver == a.state.settings_ver

            # 7) 늦게 켠 PC C도 연결되자마자 같아짐
            c = PC("c", tmp / "c")
            await phone.notify("k2", "택배 도착")
            await phone.pair_and_connect(c)
            await settle()
            assert list(c.state.notifs) == list(a.state.notifs) == list(b.state.notifs) == ["k2"]
            assert c.state.settings == a.state.settings and len(c.state.sms_log) == 2
            assert c.clipboard == "123456"
            for p in phone.pcs.values():
                await p["ws"].close()
            c.b.stop()
    finally:
        a.b.stop()
        b.b.stop()


def test_multi_pc():
    with tempfile.TemporaryDirectory() as d:
        asyncio.run(scenario(Path(d)))


if __name__ == "__main__":
    test_multi_pc()
    print("multi-PC scenario: PASS")
