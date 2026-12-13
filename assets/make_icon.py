"""Deskhook 아이콘 — 가로대에 걸린 h.

이름의 첫 글자 h의 기둥 윗부분이 호박색 고리로 말려 가로대(끝에서 본 봉)에 걸려 있다.
오른쪽 위 호박색 점은 '폰에서 온 알림'. 글자 = 고리 = 이름.

크기별로 획 굵기를 바꿔 그린다(작을수록 굵게, 16·20px은 알림 점을 뺀다).
python assets/make_icon.py → app.ico(16~256) · app.png · app_small.png · app_512.png · app_off.ico · preview.png · android mipmap
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
S = 1024
R = 200                     # 타일 모서리(약 20%)
BG_TOP = (50, 104, 156)     # 대표 색 #2A5B8C 둘레의 아주 옅은 명암
BG_BOT = (36, 80, 125)
FG = (250, 248, 242)        # 종이색 h
FG2 = (214, 220, 226)       # 봉
FG3 = (176, 188, 200)       # 봉 안쪽 그늘·이음 띠
ACC = (232, 178, 76)        # 호박색 고리·알림
ACC_D = (204, 150, 56)      # 고리 안쪽(말린 면) 그늘
OFF_TOP, OFF_BOT = (124, 129, 125), (100, 105, 101)


def tile(top=BG_TOP, bot=BG_BOT):
    grad = Image.new("RGBA", (S, S))
    gd = ImageDraw.Draw(grad)
    for y in range(S):
        t = y / (S - 1)
        gd.line([(0, y), (S, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)) + (255,))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=R, fill=255)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    im.paste(grad, (0, 0), mask)
    return im, mask


def bg_at(y, top=BG_TOP, bot=BG_BOT):
    t = y / (S - 1)
    return tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))


def mark(th, hr, rr, arch, dot, detail=True, top=BG_TOP, bot=BG_BOT):
    """가로대에 걸린 h를 투명 바탕에 그린다.
    th: 획 굵기, hr: 고리 반지름(봉 중심 → 획 중심), rr: 봉 반지름, arch: h 어깨 반지름, dot: 알림 점 반지름(0이면 없음)."""
    lay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    h2 = th / 2
    # 전체 폭: 고리 끝(봉 왼쪽) ~ h 오른쪽 다리. 가운데 정렬.
    width = (hr * 2) + (arch * 2) + th            # 고리 끝 바깥 ~ 다리 바깥
    left = (S - width) / 2 + h2
    rx = left + hr                                # 봉 중심 x
    stem = rx + hr                                # h 기둥 x
    leg = stem + arch * 2                         # h 오른쪽 다리 x
    # 세로: h의 기둥(어센더)이 어깨보다 확실히 높아야 n이 아니라 h로 읽힌다.
    asc = arch * 0.95                              # 이음 아래 ~ 어깨 바깥 꼭대기
    leg_len = arch * 1.25                          # 어깨 중심 ~ 다리 끝
    total = (hr + h2) + th * 0.7 + asc + h2 + arch + leg_len + h2
    ry = (S - total) / 2 + hr + h2
    ay = ry + th * 0.7 + asc + h2 + arch
    base = ay + leg_len

    # 고리(호박색): 글자보다 조금 가는 철사. 봉 위로 넘어가 왼쪽으로 조금 내려온다
    tk = th * 0.8
    k2 = tk / 2
    box = [rx - hr - k2, ry - hr - k2, rx + hr + k2, ry + hr + k2]
    d.arc(box, 180, 360, fill=ACC, width=int(tk))
    tip = rx - hr
    drop = tk * 0.35
    d.rectangle([tip - k2, ry, tip + k2, ry + drop], fill=ACC)
    d.ellipse([tip - k2, ry + drop - k2, tip + k2, ry + drop + k2], fill=ACC)
    if detail:
        inner = tk * 0.2
        d.arc([rx - hr + k2 - inner, ry - hr + k2 - inner, rx + hr - k2 + inner, ry + hr - k2 + inner],
              195, 345, fill=ACC_D, width=int(inner))
    d.rectangle([stem - k2, ry, stem + k2, ry + th * 0.55], fill=ACC)

    # 봉(끝에서 본 단면)
    d.ellipse([rx - rr, ry - rr, rx + rr, ry + rr], fill=FG2)
    if detail:
        d.ellipse([rx - rr * 0.45, ry - rr * 0.45, rx + rr * 0.45, ry + rr * 0.45], fill=FG3)

    # 이음 띠(고리 → 글자)
    join = ry + th * 0.55
    if detail:
        d.rounded_rectangle([stem - h2 - th * 0.04, join - th * 0.06, stem + h2 + th * 0.04, join + th * 0.08],
                            radius=th * 0.06, fill=FG3)
        join += th * 0.08

    # h 몸통(종이색)
    d.rectangle([stem - h2, join, stem + h2, base], fill=FG)
    d.ellipse([stem - h2, base - h2, stem + h2, base + h2], fill=FG)
    ax = stem + arch
    d.arc([ax - arch - h2, ay - arch - h2, ax + arch + h2, ay + arch + h2], 180, 360, fill=FG, width=int(th))
    d.rectangle([leg - h2, ay, leg + h2, base], fill=FG)
    d.ellipse([leg - h2, base - h2, leg + h2, base + h2], fill=FG)

    lay.info["dot"] = (leg + h2 * 0.1, ay - arch - h2 - dot * 1.25, dot) if dot else None
    return lay


def compose(lay, top=BG_TOP, bot=BG_BOT, shadow=True):
    im, mask = tile(top, bot)
    if shadow:
        a = lay.split()[3].filter(ImageFilter.GaussianBlur(22))
        a = a.point(lambda v: int(v * 0.32))
        sh = Image.new("RGBA", (S, S), (10, 26, 46, 255))
        sh.putalpha(Image.composite(a, Image.new("L", (S, S), 0), mask))
        im = Image.alpha_composite(im, sh.transform((S, S), Image.AFFINE, (1, 0, 0, 0, 1, -16)))
    im = Image.alpha_composite(im, lay)
    if lay.info.get("dot"):
        # 알림 점: 어깨 오른쪽 위, 글자에 닿지 않게 띄운다
        cx, cy, r = lay.info["dot"]
        ImageDraw.Draw(im).ellipse([cx - r, cy - r, cx + r, cy + r], fill=ACC)
    return im


def draw_full():           # 48px 이상
    return compose(mark(th=112, hr=104, rr=42, arch=128, dot=52))


def draw_small():          # 24~40px: 더 굵게, 그늘·이음 띠 없음
    return compose(mark(th=140, hr=108, rr=40, arch=124, dot=64, detail=False), shadow=False)


def draw_tiny(top=BG_TOP, bot=BG_BOT):   # 16·20px: 가장 굵게, 알림 점 없음
    return compose(mark(th=168, hr=112, rr=36, arch=122, dot=0, detail=False, top=top, bot=bot), top, bot, shadow=False)


def pick(s, full, small, tiny):
    return tiny if s <= 20 else small if s <= 40 else full


def main():
    full, small, tiny = draw_full(), draw_small(), draw_tiny()
    sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    frames = [pick(s, full, small, tiny).resize((s, s), Image.LANCZOS) for s in sizes]
    frames[-1].save(HERE / "app.ico", format="ICO", sizes=[(s, s) for s in sizes], append_images=frames[:-1])
    full.resize((256, 256), Image.LANCZOS).save(HERE / "app.png")
    small.resize((32, 32), Image.LANCZOS).save(HERE / "app_small.png")
    full.resize((512, 512), Image.LANCZOS).save(HERE / "app_512.png")
    # 끊김 트레이 판(회색 타일)
    off_t = draw_tiny(OFF_TOP, OFF_BOT)
    off = [off_t.resize((s, s), Image.LANCZOS) for s in (16, 20, 24, 32)]
    off[-1].save(HERE / "app_off.ico", format="ICO", sizes=[(s, s) for s in (16, 20, 24, 32)], append_images=off[:-1])

    # 미리보기: 밝은·어두운 바탕 + 작은 크기 2배 확대(끊김 판 포함)
    pad, W = 24, sum(sizes) + 24 * (len(sizes) + 1)
    zh = 48 + 2 * pad
    pv = Image.new("RGB", (W, 2 * (256 + 2 * pad) + 2 * zh), (245, 242, 235))
    pd = ImageDraw.Draw(pv)
    pd.rectangle([0, 256 + 2 * pad, W, 2 * (256 + 2 * pad)], fill=(32, 32, 34))
    pd.rectangle([0, 2 * (256 + 2 * pad) + zh, W, pv.height], fill=(32, 32, 34))
    for row in range(2):
        x = pad
        for f in frames:
            y = row * (256 + 2 * pad) + pad + (256 - f.width) // 2
            pv.paste(f, (x, y), f)
            x += f.width + pad
    for row in range(2):
        x, y0 = pad, 2 * (256 + 2 * pad) + row * zh + pad
        for f in frames[:3] + off[:2]:
            z = f.resize((f.width * 2, f.height * 2), Image.NEAREST)
            pv.paste(z, (x, y0 + (48 - z.height) // 2), z)
            x += 48 + pad
    pv.save(HERE / "preview.png")

    # 안드로이드 mipmap + 알림 아이콘(흰 실루엣: 걸린 h)
    res = HERE.parent / "android" / "app" / "src" / "main" / "res"
    if res.exists():
        for name, px in (("mdpi", 48), ("hdpi", 72), ("xhdpi", 96), ("xxhdpi", 144), ("xxxhdpi", 192)):
            p = res / f"mipmap-{name}"
            p.mkdir(parents=True, exist_ok=True)
            full.resize((px, px), Image.LANCZOS).save(p / "ic_launcher.png")
        sil = mark(th=140, hr=108, rr=40, arch=124, dot=0, detail=False)
        a = sil.split()[3]
        note = Image.new("RGBA", (S, S), (255, 255, 255, 0))
        note.putalpha(a)
        dn = res / "drawable-xxhdpi"
        dn.mkdir(parents=True, exist_ok=True)
        note.resize((96, 96), Image.LANCZOS).save(dn / "ic_stat.png")
    print("ok")


if __name__ == "__main__":
    main()
