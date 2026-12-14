"""경로·설정·작은 도우미."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

APP_ID = "NINEROW.Deskhook"           # 작업 표시줄 묶음·알림 이름
HOMEPAGE = "https://gdra.mycafe24.com/deskhook/"
REPO = "https://github.com/wind2sp/deskhook"
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)

if sys.platform == "win32":
    LOCAL_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Deskhook"
    CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home())) / "Deskhook"
else:
    LOCAL_DIR = Path.home() / ".cache" / "deskhook"
    CONFIG_DIR = Path.home() / ".config" / "deskhook"


def resource(*parts: str) -> Path:
    """빌드한 exe 안(_internal) 또는 소스 폴더의 자원 파일."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    return base.joinpath(*parts)


DEFAULTS = {
    "lang": "",                 # 비면 시스템 언어
    "update_check": True,
    "skip_version": "",
    "pc_id": "",                # 처음 실행 때 만든다 (그룹 안에서 이 PC를 가리킴)
    "devices": {},              # 짝지은 폰 {token: {...}} — 폰은 하나
    "download_dir": "",         # 비면 내려받기\Deskhook 받은 파일 (언어별 이름)
    "clip_share_this_pc": True, # 이 PC 클립보드를 무리와 함께 쓰기 (PC별 설정)
    "autostart": True,          # Windows 시작 때 트레이로 켜기
    "start_hidden": False,
    "sms_list_w": 240,          # 문자 화면 대화 목록 폭(끌어서 바꿈)
}


RECV_FOLDER = {"ko": "Deskhook 받은 파일", "en": "Deskhook Received", "ja": "Deskhook 受信ファイル",
               "zh": "Deskhook 接收文件"}


def app_dir() -> Path | None:
    """빌드한 exe가 있는 폴더(소스로 돌 때는 None)."""
    return Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else None


def default_download_dir(lang: str = "") -> str:
    if lang not in RECV_FOLDER:
        from .i18n import system_lang
        lang = system_lang()
    return str(Path.home() / "Downloads" / RECV_FOLDER.get(lang, RECV_FOLDER["en"]))


def overlaps_app(path, app: Path | None = None) -> bool:
    """받은 파일이 프로그램 파일과 섞이는 폴더인가: 프로그램 폴더 자신이나 그 안쪽.
    (zip을 내려받기\\Deskhook에 풀면 예전 기본 받는 폴더와 겹쳤다.)"""
    app = app or app_dir()
    if app is None or not path:
        return False
    try:
        p = Path(path).resolve()
        app = Path(app).resolve()
    except OSError:
        return False
    return p == app or app in p.parents


class Config(dict):
    def __init__(self, path: Path | None = None):
        super().__init__({k: (v.copy() if isinstance(v, (dict, list)) else v) for k, v in DEFAULTS.items()})
        self.path = path or CONFIG_DIR / "settings.json"
        try:
            data = json.loads(self.path.read_text("utf-8"))
            if isinstance(data, dict):
                self.update({k: v for k, v in data.items() if k in DEFAULTS})
        except (OSError, ValueError):
            pass
        if not self.get("pc_id"):
            import uuid
            self["pc_id"] = "pc-" + uuid.uuid4().hex[:10]
            self.save()
        self.download_moved = ""        # 프로그램 폴더와 겹쳐 옮긴 경우, 예전 폴더
        if not self.get("download_dir"):
            self["download_dir"] = default_download_dir(self.get("lang") or "")
        elif overlaps_app(self["download_dir"]):
            self.download_moved = self["download_dir"]
            self["download_dir"] = default_download_dir(self.get("lang") or "")
            self.save()

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(self), ensure_ascii=False, indent=2), "utf-8")
            os.replace(tmp, self.path)
        except OSError:
            pass


def human_time(ms) -> str:
    import time as _t
    try:
        t = float(ms) / 1000
    except (TypeError, ValueError):
        return ""
    lt = _t.localtime(t)
    return _t.strftime("%H:%M" if _t.localtime()[:3] == lt[:3] else "%m-%d %H:%M", lt)


def human_size(n: int | float) -> str:
    if n is None or n < 0:
        return "-"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def open_folder(path: Path, select: Path | None = None):
    try:
        if sys.platform == "win32":
            if select is not None and select.exists():
                subprocess.Popen(["explorer.exe", "/select,", str(select)], creationflags=NOWIN)
            else:
                os.startfile(str(path))          # noqa: S606 — 사용자 폴더 열기
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except OSError:
        pass
