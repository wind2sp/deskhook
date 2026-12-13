"""화면 속 그림(QPainter만): 폰, 앱 타일, 파일 타일, 단계 번호, 빈 상태 장면 (docs/design-plan-v2.md ⑦).

그림체: 선 1.5, 먹·회색 + 파랑 한 획. 장식(그라데이션·그림자·빛번짐) 없음.
"""
from __future__ import annotations

import hashlib

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap

from . import icons, theme

TILE_COLORS = ("#4F6D8A", "#6E7F5A", "#8A6A4F", "#5E7A70", "#8C5A4E", "#6B6478", "#7A7466", "#556270")
FILE_KIND = {"photo": "#6E7F5A", "doc": "#4F6D8A", "zip": "#8A6A4F", "media": "#8C5A4E", "other": "#7A7466"}
_EXT = {"photo": {"jpg", "jpeg", "png", "webp", "heic", "gif", "bmp"},
        "doc": {"pdf", "doc", "docx", "hwp", "hwpx", "txt", "xls", "xlsx", "ppt", "pptx", "md"},
        "zip": {"zip", "7z", "rar", "alz", "egg", "tar", "gz"},
        "media": {"mp3", "m4a", "wav", "mp4", "mov", "mkv", "avi"}}


def tile_color(seed: str) -> str:
    """같은 앱·같은 사람은 늘 같은 색."""
    h = int(hashlib.sha1((seed or "?").encode("utf-8")).hexdigest()[:8], 16)
    return TILE_COLORS[h % len(TILE_COLORS)]


def file_kind(name: str) -> str:
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    for k, exts in _EXT.items():
        if ext in exts:
            return k
    return "other"


def _pen(color, w=1.5, style=Qt.SolidLine):
    pen = QPen(QColor(color), w, style)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def _font(px: float, weight=QFont.DemiBold, mono=False):
    f = QFont()
    f.setFamilies(["Cascadia Mono", "Consolas"] if mono else list(theme.FONT_FAMILIES))
    f.setPixelSize(int(px))
    f.setWeight(weight)
    return f


# ------------------------------------------------------------------ 폰
def draw_phone(p: QPainter, r: QRectF, state: str = "on", has_new: bool = False):
    """폰 실루엣. state: on(연결)·off(끊김)·none(폰 없음 — 점선). 새 알림이면 화면 오른쪽 위에 호박색 점."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    rad = r.width() * 0.22
    if state == "none":
        p.setPen(_pen(theme.FAINT, 1.5, Qt.DashLine))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r.adjusted(0.75, 0.75, -0.75, -0.75), rad, rad)
        p.restore()
        return
    body = theme.INK if state == "on" else theme.MUTED
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(body))
    p.drawRoundedRect(r, rad, rad)
    m = r.width() * 0.12
    scr = r.adjusted(m, m * 1.6, -m, -m * 1.6)
    p.setBrush(QColor(theme.ACCENT if state == "on" else theme.FAINT))
    p.drawRoundedRect(scr, rad * 0.35, rad * 0.35)
    # 화면 속 알림 두 줄(무엇을 하는 앱인지)
    p.setBrush(QColor(255, 255, 255, 200))
    lh = max(1.5, scr.height() * 0.08)
    p.drawRoundedRect(QRectF(scr.left() + scr.width() * 0.15, scr.top() + scr.height() * 0.22,
                             scr.width() * 0.7, lh), lh / 2, lh / 2)
    p.setBrush(QColor(255, 255, 255, 120))
    p.drawRoundedRect(QRectF(scr.left() + scr.width() * 0.15, scr.top() + scr.height() * 0.38,
                             scr.width() * 0.45, lh), lh / 2, lh / 2)
    if has_new:
        d = max(6.0, r.width() * 0.32)
        c = QPointF(r.right() - d * 0.15, r.top() + d * 0.15)
        p.setBrush(QColor(theme.PAPER))
        p.drawEllipse(c, d / 2 + 2, d / 2 + 2)
        p.setBrush(QColor(theme.NEW))
        p.setPen(_pen(theme.NEW_EDGE, 1))
        p.drawEllipse(c, d / 2, d / 2)
    p.restore()


def draw_laptop(p: QPainter, r: QRectF, color: str = theme.INK2, w: float = 1.5):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(_pen(color, w))
    p.setBrush(Qt.NoBrush)
    lid = QRectF(r.left() + r.width() * 0.12, r.top(), r.width() * 0.76, r.height() * 0.78)
    p.drawRoundedRect(lid, 3, 3)
    p.drawLine(QPointF(r.left(), r.bottom() - w / 2), QPointF(r.right(), r.bottom() - w / 2))
    p.restore()


# ------------------------------------------------------------------ 타일
def draw_tile(p: QPainter, r: QRectF, seed: str, letter: str = "", color: str | None = None, icon: str | None = None):
    """앱·사람 타일: 차분한 색 바탕 + 흰 첫 글자(또는 흰 아이콘)."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color or tile_color(seed)))
    p.drawRoundedRect(r, 6, 6)
    if icon:
        s = r.width() * 0.5
        icons.paint(p, icon, QRectF(r.center().x() - s / 2, r.center().y() - s / 2, s, s), "#FFFFFF")
    else:
        p.setPen(QColor("#FFFFFF"))
        p.setFont(_font(r.height() * 0.44))
        p.drawText(r, Qt.AlignCenter, (letter or "?")[:1].upper())
    p.restore()


def draw_file_tile(p: QPainter, r: QRectF, name: str):
    """파일 종류 타일: 귀 접힌 문서 모양 + 확장자 3글자."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    col = QColor(FILE_KIND[file_kind(name)])
    ear = r.width() * 0.32
    path = QPainterPath()
    path.moveTo(r.left() + 3, r.top())
    path.lineTo(r.right() - ear, r.top())
    path.lineTo(r.right(), r.top() + ear)
    path.lineTo(r.right(), r.bottom() - 3)
    path.quadTo(r.right(), r.bottom(), r.right() - 3, r.bottom())
    path.lineTo(r.left() + 3, r.bottom())
    path.quadTo(r.left(), r.bottom(), r.left(), r.bottom() - 3)
    path.lineTo(r.left(), r.top() + 3)
    path.quadTo(r.left(), r.top(), r.left() + 3, r.top())
    p.setPen(Qt.NoPen)
    p.setBrush(col)
    p.drawPath(path)
    p.setBrush(col.lighter(135))
    fold = QPainterPath()
    fold.moveTo(r.right() - ear, r.top())
    fold.lineTo(r.right() - ear, r.top() + ear)
    fold.lineTo(r.right(), r.top() + ear)
    fold.closeSubpath()
    p.drawPath(fold)
    ext = (name.rsplit(".", 1)[-1] if "." in name else "").upper()[:3]
    p.setPen(QColor("#FFFFFF"))
    p.setFont(_font(r.width() * 0.3))
    p.drawText(QRectF(r.left(), r.top() + r.height() * 0.42, r.width(), r.height() * 0.5), Qt.AlignHCenter | Qt.AlignTop, ext)
    p.restore()


def draw_step_badge(p: QPainter, r: QRectF, n: int, done: bool = False):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(_pen(theme.LINE_STRONG, 1))
    p.setBrush(QColor(theme.SURFACE))
    p.drawEllipse(r.adjusted(0.5, 0.5, -0.5, -0.5))
    p.setPen(QColor(theme.INK2))
    p.setFont(_font(r.height() * 0.55))
    p.drawText(r, Qt.AlignCenter, str(n))
    p.restore()


# ------------------------------------------------------------------ 장면(빈 상태·처음 연결)
def _scene_base(p: QPainter, r: QRectF, faint: bool):
    p.setRenderHint(QPainter.Antialiasing)
    return theme.FAINT if faint else theme.INK2, theme.FAINT if faint else theme.ACCENT


def scene(p: QPainter, r: QRectF, kind: str, faint: bool = False):
    """96×64 기준 장면. kind: notifs·sms·files·clip·pair·nophone."""
    p.save()
    ink, acc = _scene_base(p, r, faint)
    sx, sy = r.width() / 96, r.height() / 64

    def R(x, y, w, h):
        return QRectF(r.left() + x * sx, r.top() + y * sy, w * sx, h * sy)

    def P(x, y):
        return QPointF(r.left() + x * sx, r.top() + y * sy)

    p.setBrush(Qt.NoBrush)
    p.setPen(_pen(ink))
    if kind in ("notifs", "nophone"):
        p.drawRoundedRect(R(8, 6, 26, 50), 5, 5)                    # 폰
        p.drawLine(P(17, 51), P(25, 51))
        for i, y in enumerate((14, 30)):                             # 알림 카드 두 장이 PC 쪽으로
            p.setPen(_pen(acc if i == 0 else ink))
            p.drawRoundedRect(R(44, y, 44, 12), 3, 3)
            p.drawLine(P(49, y + 6), P(70 if i else 78, y + 6))
        p.setPen(_pen(ink, 1.5, Qt.DotLine))
        p.drawLine(P(36, 20), P(42, 20))
        if kind == "nophone":
            p.setPen(_pen(ink, 1.5, Qt.DashLine))
            p.drawLine(P(8, 58), P(88, 58))
    elif kind == "sms":
        p.drawRoundedRect(R(8, 10, 46, 18), 8, 8)                    # 받은 말풍선
        p.drawLine(P(16, 19), P(44, 19))
        p.setPen(_pen(acc))
        p.drawRoundedRect(R(40, 34, 48, 18), 8, 8)                   # 보낸 말풍선
        p.drawLine(P(48, 43), P(78, 43))
    elif kind == "files":
        p.drawRoundedRect(R(10, 8, 22, 46), 4, 4)                    # 폰
        p.drawRoundedRect(R(56, 12, 32, 24), 3, 3)                   # 노트북
        p.drawLine(P(52, 40), P(92, 40))
        p.setPen(_pen(acc))
        doc = QPainterPath(P(38, 24))
        doc.lineTo(P(46, 24))
        doc.lineTo(P(50, 28))
        doc.lineTo(P(50, 40))
        doc.lineTo(P(38, 40))
        doc.closeSubpath()
        p.drawPath(doc)
        p.drawLine(P(34, 46), P(54, 46))
        p.drawLine(P(50, 43), P(54, 46))
        p.drawLine(P(50, 49), P(54, 46))
    elif kind == "clip":
        p.drawRoundedRect(R(30, 8, 36, 48), 4, 4)                    # 클립보드
        p.drawRoundedRect(R(40, 4, 16, 8), 2, 2)
        p.setPen(_pen(acc))
        p.drawLine(P(37, 24), P(59, 24))
        p.setPen(_pen(ink))
        p.drawLine(P(37, 33), P(55, 33))
        p.drawLine(P(37, 42), P(50, 42))
    elif kind == "pair":
        p.drawRoundedRect(R(8, 8, 24, 46), 5, 5)                     # 폰
        p.drawLine(P(16, 49), P(24, 49))
        for i in range(3):                                           # 폰 화면 속 코드 칸
            p.drawRect(R(11 + i * 6.2, 24, 4.6, 7))
        p.drawRoundedRect(R(60, 14, 30, 22), 3, 3)                   # 노트북
        p.drawLine(P(56, 40), P(94, 40))
        p.setPen(_pen(acc, 1.5, Qt.DotLine))                         # 같은 Wi-Fi
        path = QPainterPath(P(34, 22))
        path.quadTo(P(46, 6), P(58, 20))
        p.drawPath(path)
    p.restore()


def scene_pixmap(kind: str, w: int = 96, h: int = 64, faint: bool = False, dpr: float = 2.0) -> QPixmap:
    pm = QPixmap(int(w * dpr), int(h * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    scene(p, QRectF(0, 0, w, h), kind, faint)
    p.end()
    return pm


def tile_pixmap(seed: str, letter: str = "", px: int = 32, color: str | None = None, icon: str | None = None,
                dpr: float = 2.0) -> QPixmap:
    pm = QPixmap(int(px * dpr), int(px * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    draw_tile(p, QRectF(0, 0, px, px), seed, letter, color, icon)
    p.end()
    return pm


def file_tile_pixmap(name: str, w: int = 28, h: int = 32, dpr: float = 2.0) -> QPixmap:
    pm = QPixmap(int(w * dpr), int(h * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    draw_file_tile(p, QRectF(0.5, 0.5, w - 1, h - 1), name)
    p.end()
    return pm
