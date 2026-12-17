"""PC가 들고 있는 그룹 상태 — 폰이 원본이고 PC는 받은 것을 그대로 비춘다(docs/MULTI_PC.md 4장).

연결될 때마다 snapshot으로 통째로 덮어쓰므로 그룹 안 PC들의 화면이 서로 달라질 수 없다.
화면(Qt)과 떨어져 있어 시험하기 쉽다.
"""
from __future__ import annotations

import hashlib
import re
import time
from collections import OrderedDict, deque

DEFAULT_SETTINGS = {"clip_share": True, "toast": True, "dismiss_on_phone": False, "show_sensitive": False, "muted_pkgs": [], "sms_log_days": 30}
CLIP_MAX = 1024 * 1024


def norm_num(num: str) -> str:
    """전화번호 비교용: 숫자만, +82 → 0."""
    d = re.sub(r"\D", "", num or "")
    if d.startswith("82") and len(d) > 9:
        d = "0" + d[2:]
    return d


def text_hash(s: str) -> str:
    return hashlib.sha1((s or "").encode("utf-8", "surrogatepass")).hexdigest()


class GroupState:
    def __init__(self, my_id: str):
        self.my_id = my_id
        self.notifs: "OrderedDict[str, dict]" = OrderedDict()   # key → 알림 (최근 것이 뒤)
        self.clip: dict = {}
        self.sms_log: list[dict] = []
        self.file_log: list[dict] = []
        self.settings: dict = dict(DEFAULT_SETTINGS)
        self.settings_ver = 0
        self.peers: list[dict] = []
        self.active_pc = ""
        self.phone: dict = {}
        self.sms_in: "OrderedDict[str, dict]" = OrderedDict()   # 받은 문자(문자 앱 알림에서). 이 PC 메모리에만
        self.clip_recent: deque = deque(maxlen=5)
        self.sms_hist: "OrderedDict[str, dict]" = OrderedDict()  # 폰 문자함(READ_SMS 있을 때). 메모리에만
        self.has_hist = False                                   # 폰이 문자함을 보내 줬나
        self.contacts: dict[str, str] = {}                      # 정규화 번호 → 이름
        self.contact_list: list[tuple[str, str]] = []           # (이름, 번호) 찾기용               # 최근 함께 쓴 클립보드. 디스크에 저장하지 않는다
        self._seen_clips: deque = deque(maxlen=50)
        self._last_clip_hash = ""          # 마지막으로 이 PC 클립보드에 넣었거나 보낸 내용

    # ---------------------------------------------------------------- 폰 → PC
    def apply(self, t: str, m: dict) -> str | None:
        """메시지를 상태에 반영. 화면이 할 일을 돌려준다: 'clip_set'(클립보드에 넣기), 'toast'(알림 띄우기), None."""
        if t == "snapshot":
            self.notifs = OrderedDict((n["key"], n) for n in (m.get("notifs") or []) if n.get("key"))
            for n in self.notifs.values():
                self._keep_sms(n)
            self.sms_log = list(m.get("sms_log") or [])
            self.file_log = list(m.get("file_log") or [])
            self.peers = list(m.get("peers") or [])
            self.active_pc = str(m.get("active_pc") or "")
            if isinstance(m.get("settings"), dict):
                self.settings = dict(DEFAULT_SETTINGS, **m["settings"])
                self.settings_ver = int(m.get("ver") or m["settings"].get("ver") or 0)
            clip = m.get("clip") or {}
            if clip.get("text") and clip.get("id") not in self._seen_clips:
                return self._take_clip(clip)
            return None
        if t == "hello":
            self.phone = {k: m.get(k) for k in ("name", "model", "app_version")}
        elif t == "notif":
            key = m.get("key")
            if not key or m.get("pkg") in (self.settings.get("muted_pkgs") or []):
                return None
            new = key not in self.notifs
            self.notifs.pop(key, None)
            self.notifs[key] = {k: m.get(k) for k in ("key", "app", "pkg", "title", "text", "time", "sms_from")}
            self._keep_sms(self.notifs[key])
            return "toast" if new and self.should_toast() else None
        elif t == "sms_history":
            if m.get("first"):
                self.sms_hist.clear()
            self.has_hist = True
            self._add_hist(m.get("items"))
        elif t == "sms_new":
            self.has_hist = True
            self._add_hist(m.get("items"))
        elif t == "contacts":
            self.contacts, self.contact_list = {}, []
            for c in m.get("items") or []:
                name = str(c.get("n") or "").strip()
                for num in c.get("p") or []:
                    k = norm_num(str(num))
                    if name and k:
                        self.contacts.setdefault(k, name)
                        self.contact_list.append((name, str(num)))
        elif t == "notif_removed":
            self.notifs.pop(m.get("key"), None)
        elif t == "clip":
            return self._take_clip(m)
        elif t == "sms_log":
            e = m.get("entry") or {}
            if e.get("id"):
                self.sms_log = [x for x in self.sms_log if x.get("id") != e["id"]] + [e]
                self.sms_log = self.sms_log[-200:]
        elif t == "file_log":
            e = m.get("entry") or {}
            if e.get("id"):
                self.file_log = [x for x in self.file_log if x.get("id") != e["id"]] + [e]
                self.file_log = self.file_log[-100:]
        elif t == "settings":
            ver = int(m.get("ver") or 0)
            if ver >= self.settings_ver and isinstance(m.get("settings"), dict):
                self.settings = dict(DEFAULT_SETTINGS, **m["settings"])
                self.settings_ver = ver
        elif t == "peers":
            self.peers = list(m.get("peers") or [])
        elif t == "active_pc":
            self.active_pc = str(m.get("id") or "")
        return None

    def _take_clip(self, m: dict) -> str | None:
        cid, text = m.get("id"), m.get("text") or ""
        if cid in self._seen_clips or m.get("origin") == self.my_id:
            return None
        if cid:
            self._seen_clips.append(cid)
        self.clip = {"id": cid, "text": text, "origin": m.get("origin"), "time": m.get("time") or int(time.time() * 1000)}
        self._remember_clip()
        if not self.settings.get("clip_share", True) or text_hash(text) == self._last_clip_hash:
            return None
        self._last_clip_hash = text_hash(text)
        return "clip_set"

    # ---------------------------------------------------------------- PC → 폰
    def local_clip_changed(self, text: str) -> bool:
        """이 PC에서 복사가 일어남 → 보내야 하면 True. 폰에서 받아 넣은 직후의 '변경'은 되돌려 보내지 않는다."""
        if not text or len(text.encode("utf-8", "surrogatepass")) > CLIP_MAX:
            return False
        if not self.settings.get("clip_share", True):
            return False
        h = text_hash(text)
        if h == self._last_clip_hash:
            return False
        self._last_clip_hash = h
        return True

    def mark_sent_clip(self, cid: str, text: str):
        self._seen_clips.append(cid)
        self.clip = {"id": cid, "text": text, "origin": self.my_id, "time": int(time.time() * 1000)}
        self._remember_clip()

    # ---------------------------------------------------------------- 판단
    def _add_hist(self, items):
        for it in items or []:
            if it.get("id") and it.get("addr"):
                self.sms_hist[str(it["id"])] = {"addr": str(it["addr"]), "body": str(it.get("body") or ""),
                                                "time": int(it.get("time") or 0), "dir": "out" if it.get("dir") == "out" else "in"}
        while len(self.sms_hist) > 5000:
            self.sms_hist.popitem(last=False)

    def name_for(self, num: str) -> str:
        return self.contacts.get(norm_num(num), "")

    def _keep_sms(self, n: dict):
        """문자 앱 알림을 받은 문자로 남긴다(알림을 지워도 대화에는 남게). 최근 200개."""
        if not n.get("sms_from") or not n.get("text"):
            return
        self.sms_in.pop(n["key"], None)
        self.sms_in[n["key"]] = {"from": n["sms_from"], "name": n.get("title") or "", "body": n["text"],
                                 "time": n.get("time") or int(time.time() * 1000)}
        while len(self.sms_in) > 200:
            self.sms_in.popitem(last=False)

    def _remember_clip(self):
        if self.clip.get("text"):
            for x in list(self.clip_recent):
                if x.get("text") == self.clip["text"]:
                    self.clip_recent.remove(x)
            self.clip_recent.appendleft(dict(self.clip))

    def should_toast(self) -> bool:
        """소리·팝업은 '지금 쓰는 PC'에서만. 아무도 안 쓰면(빈 값) 모든 PC."""
        return bool(self.settings.get("toast", True)) and self.active_pc in ("", self.my_id)

    def notif_list(self) -> list[dict]:
        return list(reversed(self.notifs.values()))
