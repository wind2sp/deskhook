"""서버 핵심 — 짝짓기·WebSocket·파일 주고받기·자동 찾기(UDP). 화면과 분리해 시험할 수 있게 둔다.

통신 (같은 Wi-Fi 안, 포트 47800 TCP / 47801 UDP)
  UDP  "PB?"                    → {"pb":1,"name":PC이름,"port":47800,"id":pc_id}
  POST /pair   {"code","name"}  → {"token","pc_name","pc_id"}      (6자리 코드, 5번 틀리면 60초 잠금)
  GET  /ws?token=               WebSocket, JSON 한 줄씩 {"t": ...}
  POST /upload?token=&name=     본문 = 파일 그대로 → 받은 파일 폴더에 저장
  GET  /files/<id>?token=       PC가 보낸 파일 내려받기 (file_offer 뒤)
  GET  /app.apk                 폰 앱 설치 파일 (있을 때)

메시지 전체는 docs/PROTOCOL.md. 폰이 그룹(여러 PC)의 중심이고, 이 서버는 폰 하나만 받는다.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import secrets
import socket
import threading
import time
import uuid
from pathlib import Path

from aiohttp import WSMsgType, web

log = logging.getLogger("Deskhook")

PORT = 47800
UDP_PORT = 47801
CODE_TTL = 300
PHONE_MESSAGES = ("snapshot", "notif", "notif_removed", "clip", "sms_log", "settings", "peers", "active_pc",
                  "file_log", "unpaired", "sms_history", "sms_new", "contacts")


def safe_name(name) -> str:
    name = os.path.basename(str(name or "").replace("\\", "/")).strip().replace("\x00", "")
    for ch in '<>:"/\\|?*':
        name = name.replace(ch, "_")
    name = name.strip(". ")
    return name[:180] or "file"


def unique_path(folder: Path, name: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / name
    stem, ext = p.stem, p.suffix
    i = 1
    while p.exists() or p.with_name(p.name + ".part").exists():
        p = folder / f"{stem} ({i}){ext}"
        i += 1
    return p


class Bridge:
    """서버를 자기 스레드의 asyncio 루프에서 돌린다. 화면에는 on_event(kind, data)로 알린다(그 스레드에서 불림).

    cfg는 dict처럼 쓰는 설정: pc_id, devices{token: {...}}, download_dir. 바꾼 뒤 cfg.save()가 있으면 부른다.
    """

    def __init__(self, cfg, on_event=None, port: int = PORT, udp_port: int = UDP_PORT, apk_path=None):
        self.cfg = cfg
        self.on_event = on_event or (lambda kind, data: None)
        self.port, self.udp_port = port, udp_port
        self.apk_path = apk_path
        self.loop: asyncio.AbstractEventLoop | None = None
        self.ws = None
        self.device = None
        self.offers: dict[str, Path] = {}
        self.code = ""
        self.code_time = 0.0
        self.fails = 0
        self.lock_until = 0.0
        self._ready = threading.Event()
        self._runner = None
        self.error: Exception | None = None
        self.new_code()

    # ---- 설정
    def _save(self):
        save = getattr(self.cfg, "save", None)
        if save:
            save()

    def devices(self) -> dict:
        return dict(self.cfg.get("devices") or {})

    # ---- 짝짓기 코드
    def new_code(self) -> str:
        self.code = f"{secrets.randbelow(1000000):06d}"
        self.code_time = time.time()
        return self.code

    def current_code(self) -> str:
        if time.time() - self.code_time > CODE_TTL:
            self.new_code()
        return self.code

    def code_left(self) -> int:
        return max(0, int(CODE_TTL - (time.time() - self.code_time)))

    # ---- 스레드
    def start(self):
        threading.Thread(target=self._run, name="bridge", daemon=True).start()
        self._ready.wait(10)
        if self.error:
            raise self.error

    def _run(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self._start())
        except Exception as e:  # 포트 사용 중 등
            self.error = e
            self._ready.set()
            return
        self._ready.set()
        self.loop.run_forever()

    async def _start(self):
        app = web.Application(client_max_size=1024 ** 2)
        app.router.add_post("/pair", self.h_pair)
        app.router.add_get("/ws", self.h_ws)
        app.router.add_post("/upload", self.h_upload)
        app.router.add_get("/files/{fid}", self.h_file)
        app.router.add_get("/app.apk", self.h_apk)
        app.router.add_get("/", self.h_root)
        self._runner = web.AppRunner(app, access_log=None)
        await self._runner.setup()
        await web.TCPSite(self._runner, "0.0.0.0", self.port).start()
        await self.loop.create_datagram_endpoint(lambda: _Discovery(self), local_addr=("0.0.0.0", self.udp_port),
                                                 allow_broadcast=True)
        log.info("bridge listening on %d/%d", self.port, self.udp_port)

    def stop(self):
        if not self.loop or not self.loop.is_running():
            return

        async def _stop():
            if self.ws is not None:
                await self.ws.close()
            if self._runner:
                await self._runner.cleanup()
        try:
            asyncio.run_coroutine_threadsafe(_stop(), self.loop).result(5)
        except Exception:
            pass
        self.loop.call_soon_threadsafe(self.loop.stop)

    # ---- 화면 → 폰 (어느 스레드에서 불러도 됨)
    def connected(self) -> bool:
        return self.ws is not None and not self.ws.closed

    def send(self, msg: dict) -> bool:
        if not self.loop or not self.connected():
            return False
        asyncio.run_coroutine_threadsafe(self._send(msg), self.loop)
        return True

    async def _send(self, msg):
        ws = self.ws
        if ws is not None and not ws.closed:
            try:
                await ws.send_str(json.dumps(msg, ensure_ascii=False))
            except Exception as e:
                log.info("send failed: %s", e)

    def next_id(self) -> str:
        self._seq = getattr(self, "_seq", 0) + 1
        return f"{self.cfg['pc_id']}-{int(time.time())}-{self._seq}"

    def send_clip(self, text: str) -> str | None:
        cid = self.next_id()
        return cid if self.send({"t": "clip", "id": cid, "text": text}) else None

    def dismiss(self, key: str) -> bool:
        return self.send({"t": "notif_dismiss", "key": key})

    def set_settings(self, settings: dict, base_ver: int) -> bool:
        return self.send({"t": "settings_set", "settings": settings, "base_ver": base_ver})

    def presence(self, idle_ms: int, locked: bool) -> bool:
        return self.send({"t": "presence", "idle_ms": int(idle_ms), "locked": bool(locked)})

    def unpair_pc(self, pc_id: str) -> bool:
        return self.send({"t": "unpair_pc", "id": pc_id})

    def send_sms(self, to: str, body: str) -> str | None:
        sid = uuid.uuid4().hex[:8]
        return sid if self.send({"t": "sms_send", "id": sid, "to": to, "body": body}) else None

    def offer_file(self, path, clip: bool = False) -> str | None:
        """폰에 파일을 내놓는다. clip=True면 폰이 받아 클립보드에 넣는 사진(다운로드 폴더에 남기지 않음)."""
        p = Path(path)
        if not p.is_file():
            return None
        fid = uuid.uuid4().hex
        self.offers[fid] = p
        m = {"t": "file_offer", "id": fid, "name": p.name, "size": p.stat().st_size}
        if clip:
            m["clip"] = True
        ok = self.send(m)
        return fid if ok else None

    def forget_device(self, token: str):
        devs = self.devices()
        devs.pop(token, None)
        self.cfg["devices"] = devs
        self._save()
        if self.device and self.device.get("token") == token and self.ws is not None and self.loop:
            asyncio.run_coroutine_threadsafe(self.ws.close(), self.loop)

    # ---- HTTP
    def _auth(self, request):
        tok = request.query.get("token") or request.headers.get("X-PB-Token", "")
        dev = self.devices().get(tok) if tok else None
        if not dev:
            raise web.HTTPUnauthorized(text="token")
        return tok, dev

    async def h_root(self, request):
        info = {"pb": 1, "name": socket.gethostname(), "id": self.cfg["pc_id"]}
        if self.apk_path and Path(self.apk_path).is_file():
            from . import __version__
            info["apk"] = __version__        # 이 PC가 품은 폰 앱 버전(폰 앱 자동 업데이트)
        return web.json_response(info)

    async def h_pair(self, request):
        now = time.time()
        if now < self.lock_until:
            return web.json_response({"error": "locked", "wait": int(self.lock_until - now)}, status=429)
        try:
            body = await request.json()
        except ValueError:
            raise web.HTTPBadRequest()
        code = str(body.get("code", "")).strip()
        if not secrets.compare_digest(code.encode(), self.current_code().encode()):
            self.fails += 1
            if self.fails >= 5:
                self.fails, self.lock_until = 0, now + 60
            self.on_event("pair_fail", {"ip": request.remote})
            return web.json_response({"error": "code"}, status=403)
        self.fails = 0
        tok = secrets.token_urlsafe(24)
        name = str(body.get("name") or "Android")[:60]
        devs = {}   # 폰은 하나 — 새로 짝지으면 예전 폰 토큰은 버린다
        devs[tok] = {"token": tok, "name": name, "phone_id": str(body.get("phone_id") or "")[:64],
                     "group": str(body.get("group") or "")[:64], "paired": time.strftime("%Y-%m-%d %H:%M")}
        self.cfg["devices"] = devs
        self._save()
        self.new_code()
        self.on_event("paired", {"name": name})
        return web.json_response({"token": tok, "pc_name": socket.gethostname(), "pc_id": self.cfg["pc_id"]})

    async def h_ws(self, request):
        tok, dev = self._auth(request)
        ws = web.WebSocketResponse(heartbeat=25, max_msg_size=4 * 1024 ** 2)
        await ws.prepare(request)
        old = self.ws
        self.ws, self.device = ws, dev
        if old is not None and not old.closed:
            await old.close()
        self.on_event("connected", {"name": dev["name"], "ip": request.remote})
        try:
            async for m in ws:
                if m.type != WSMsgType.TEXT:
                    continue
                try:
                    msg = json.loads(m.data)
                except ValueError:
                    continue
                if not isinstance(msg, dict):
                    continue
                t = msg.get("t")
                if t == "ping":
                    await ws.send_str('{"t":"pong"}')
                elif t == "hello":
                    name = str(msg.get("name") or dev["name"])[:60]
                    devs = self.devices()
                    if tok in devs and devs[tok].get("name") != name:
                        devs[tok] = dict(devs[tok], name=name)
                        self.cfg["devices"] = devs
                        self._save()
                    self.on_event("hello", dict(msg, name=name))
                elif t in PHONE_MESSAGES:
                    self.on_event(t, msg)
        finally:
            if self.ws is ws:
                self.ws, self.device = None, None
                self.on_event("disconnected", {"name": dev["name"]})
        return ws

    async def h_upload(self, request):
        self._auth(request)
        name = safe_name(request.query.get("name"))
        folder = Path(self.cfg["download_dir"])
        dest = unique_path(folder, name)
        part = dest.with_name(dest.name + ".part")
        got = 0
        try:
            with open(part, "wb") as f:
                async for chunk in request.content.iter_chunked(256 * 1024):
                    f.write(chunk)
                    got += len(chunk)
            os.replace(part, dest)
        except BaseException:
            part.unlink(missing_ok=True)
            raise
        # clip=1: 폰에서 복사한 사진(타일·알림 버튼) → 화면이 이 PC 클립보드에 넣는다
        kind = "clip_image" if request.query.get("clip") == "1" else "file_received"
        self.on_event(kind, {"path": str(dest), "size": got})
        return web.json_response({"ok": True, "name": dest.name, "size": got})

    async def h_file(self, request):
        self._auth(request)
        p = self.offers.get(request.match_info["fid"])
        if not p or not p.is_file():
            raise web.HTTPNotFound()
        self.on_event("file_sent", {"path": str(p)})
        return web.FileResponse(p, headers={"Content-Disposition": "attachment"})

    async def h_apk(self, request):
        if not self.apk_path or not Path(self.apk_path).is_file():
            raise web.HTTPNotFound(text="no apk")
        return web.FileResponse(self.apk_path, headers={
            "Content-Type": "application/vnd.android.package-archive",
            "Content-Disposition": 'attachment; filename="Deskhook.apk"'})


class _Discovery(asyncio.DatagramProtocol):
    def __init__(self, bridge: Bridge):
        self.b = bridge
        self.tr = None

    def connection_made(self, transport):
        self.tr = transport

    def datagram_received(self, data, addr):
        if data.strip() == b"PB?" and self.tr is not None:
            reply = {"pb": 1, "name": socket.gethostname(), "port": self.b.port, "id": self.b.cfg["pc_id"]}
            self.tr.sendto(json.dumps(reply).encode(), addr)


def lan_ips() -> list[str]:
    """이 PC의 사설 IP들 (화면 안내용)."""
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    return sorted(i for i in ips if not i.startswith("127.") and not i.startswith("169.254."))


def primary_ip() -> str:
    """기본 경로로 나가는 주소(보통 Wi-Fi·유선 랜)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return ""


def lan_ips_ranked(ips: list[str] | None = None, primary: str | None = None) -> list[tuple[str, bool]]:
    """화면용 주소 순서: 기본 경로의 사설 주소 → 다른 사설 주소 → VPN(100.64.0.0/10)·그 밖. (주소, VPN인가)"""
    import ipaddress
    ips = lan_ips() if ips is None else list(ips)
    primary = primary_ip() if primary is None else primary
    cgnat = ipaddress.ip_network("100.64.0.0/10")

    def key(ip):
        a = ipaddress.ip_address(ip)
        if a.is_private and ip == primary:
            return 0
        if a.is_private and a not in cgnat:
            return 1
        return 2
    out = sorted(ips, key=key)
    return [(ip, ipaddress.ip_address(ip) in cgnat) for ip in out]
