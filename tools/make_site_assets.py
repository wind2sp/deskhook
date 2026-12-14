"""홈페이지 그림 만들기 — 앱 아이콘(assets/)과 화면 캡처(tools/screens.py 결과)로 website/ 아래 그림을 채운다.

    python tools/screens.py ko <캡처 폴더>   (en·ja·zh도, 화면에 그리는 방식이라 offscreen으로 돌리면 글자가 안 나온다)
    python tools/make_site_assets.py <캡처 폴더>

만드는 것: favicon.ico · favicon-32.png · apple-touch-icon.png · assets/img/icon-64·256.png ·
assets/img/og-image.png(1200×630) · assets/img/{notifs,sms,clip,files,link}[-en|-ja|-zh].png
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "website"
IMG = WEB / "assets" / "img"
PAPER, INK, MUTED, ACCENT, LINE = (250, 248, 242), (31, 36, 33), (108, 113, 109), (42, 91, 140), (226, 224, 216)
PAGES = ["notifs", "sms", "clip", "files", "link"]
FONTS = Path("C:/Windows/Fonts")


def icon(size: int) -> Image.Image:
    if size <= 48:                       # 작은 크기는 단순한 그림이 든 ico에서 꺼낸다
        im = Image.open(ROOT / "assets" / "app.ico")
        sizes = sorted(s for s in im.info.get("sizes", []) if s[0] >= size)
        if sizes:
            im.size = sizes[0]
            return im.convert("RGBA").resize((size, size), Image.LANCZOS)
    return Image.open(ROOT / "assets" / "app_512.png").convert("RGBA").resize((size, size), Image.LANCZOS)


def font(bold: bool, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / ("malgunbd.ttf" if bold else "malgun.ttf")), size)


def og(shots: Path) -> None:
    W, H = 1200, 630
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    im.paste(icon(96), (64, 70), icon(96))
    d.text((64, 196), "Deskhook", font=font(True, 64), fill=INK)
    d.text((64, 290), "폰 알림·문자·클립보드·파일을", font=font(False, 30), fill=INK)
    d.text((64, 334), "같은 Wi-Fi의 PC에서", font=font(False, 30), fill=INK)
    d.text((64, 410), "Windows + Android · 계정·서버 없음", font=font(False, 21), fill=MUTED)
    d.line((64, 470, 470, 470), fill=LINE, width=2)
    d.text((64, 490), "NINEROW partners", font=font(True, 20), fill=ACCENT)
    shot = Image.open(shots / "ko-sms.png").convert("RGB")
    shot = shot.resize((int(shot.width * 0.62), int(shot.height * 0.62)), Image.LANCZOS)
    x, y = 540, 84
    d.rectangle((x - 1, y - 1, x + shot.width, y + shot.height), outline=LINE)
    im.paste(shot.crop((0, 0, min(shot.width, W - x), min(shot.height, H - y))), (x, y))
    im.save(IMG / "og-image.png", optimize=True)


def main() -> int:
    shots = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build" / "site-shots"
    IMG.mkdir(parents=True, exist_ok=True)
    icon(256).save(IMG / "icon-256.png", optimize=True)
    icon(64).save(IMG / "icon-64.png", optimize=True)
    icon(32).save(WEB / "favicon-32.png", optimize=True)
    icon(180).convert("RGBA").save(WEB / "apple-touch-icon.png", optimize=True)
    big = icon(256)
    big.save(WEB / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    for lang in ("ko", "en", "ja", "zh"):
        suf = "" if lang == "ko" else f"-{lang}"
        for p in PAGES:
            src = shots / f"{lang}-{p}.png"
            if src.is_file():
                Image.open(src).convert("RGB").save(IMG / f"{p}{suf}.png", optimize=True)
    og(shots)
    print("ok", sorted(f.name for f in IMG.iterdir()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
