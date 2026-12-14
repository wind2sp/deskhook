"""홈페이지 website/config.json 만들기 — GitHub 최신 릴리스의 version.json과 APK를 읽어 버전·날짜·파일 크기·SHA-256을 채운다.

    python tools/make_site_config.py            # 최신 릴리스 기준
    python tools/make_site_config.py --check    # 지금 config.json이 최신 릴리스와 같은지만 확인

새 버전을 배포한 뒤 이걸 돌리고 website/config.json 하나만 /www/deskhook/ 에 다시 올리면 된다.
APK는 version.json에 없어서 릴리스에서 받아 크기·SHA-256을 직접 잰다(약 4MB).
"""
from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

REPO = "https://github.com/wind2sp/deskhook"
LATEST = REPO + "/releases/latest/download/"
OUT = Path(__file__).resolve().parents[1] / "website" / "config.json"
FILES = {"setup": "Deskhook-win64-setup.exe", "win": "Deskhook-win64.zip"}
APK = "Deskhook-android.apk"
UA = {"User-Agent": "deskhook-site"}


def mb(n: int) -> str:
    return f"{n / 1024 / 1024:.1f} MB"


def get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def build() -> dict:
    v = json.loads(get(LATEST + "version.json").decode("utf-8"))
    files = v.get("files") or {}
    downloads = {}
    for key, name in FILES.items():
        f = files.get(key) or {}
        downloads[key] = {
            "url": LATEST + name,
            "fileName": name,
            "size": mb(f["size"]) if f.get("size") else "",
            "sha256": f.get("sha256", ""),
        }
    apk = get(LATEST + APK)
    downloads["apk"] = {"url": LATEST + APK, "fileName": APK, "size": mb(len(apk)),
                        "sha256": hashlib.sha256(apk).hexdigest()}
    return {
        "version": v["version"],
        "releaseDate": v.get("date", ""),
        "public": True,
        "repoUrl": REPO,
        "releaseUrl": REPO + "/releases/latest",
        "copyright": "© 2026 NINEROW partners Co., Ltd. (나인로우파트너스(주)) and Deskhook contributors · wind2sp@9rowpar.com",
        "downloads": downloads,
    }


def main() -> int:
    cfg = build()
    text = json.dumps(cfg, ensure_ascii=False, indent=2) + "\n"
    if "--check" in sys.argv:
        same = OUT.is_file() and OUT.read_text("utf-8") == text
        print("same" if same else "differs")
        return 0 if same else 1
    OUT.write_text(text, "utf-8")
    print(f"wrote {OUT} · {cfg['version']} · {cfg['releaseDate']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
