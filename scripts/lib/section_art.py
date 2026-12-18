# -*- coding: utf-8 -*-
"""纯代码章节配图：蓝图编辑风线稿插图 + 少量文字。

与封面 editorial-blue 同一套视觉语言：白纸底、克莱因蓝 + 黑色细线、大留白。
右侧按章节关键词画主题线稿（音视频、持续模式、任务交付、人格、权限……），
左侧只保留节号、标题与不超过 3 条短要点，避免整张图都是文字。
"""
from __future__ import annotations

import math
import re
from pathlib import Path

from PIL import Image, ImageDraw

from . import fonts

W, H = 1600, 900
SCALE = 2

BG = (252, 253, 255)
INK = (20, 22, 26)
BLUE = (27, 44, 214)
BLUE_SOFT = (55, 72, 150)
GRAY = (108, 116, 128)
PALE = (239, 243, 255)
LINE = (203, 214, 243)
DOT = (222, 229, 248)
WHITE = (255, 255, 255)

# 主题顺序即优先级：标题命中权重 4，要点命中权重 1。
THEMES = [
    ("media", "声音与画面", (
        "声音", "画面", "视频", "音频", "音视频", "视频帧", "帧", "Token", "转成文字", "波形")),
    ("loop", "持续模式", (
        "持续", "持久", "试错", "跑几小时", "几个小时", "超过一天", "长程", "自己跑", "循环")),
    ("permission", "权限与边界", (
        "权限", "许可", "边界", "安全", "风险", "漏洞", "动手", "自主", "不问你", "留神")),
    ("person", "人格与协作", (
        "脾气", "人格", "温暖", "想象", "协作", "情绪", "表达", "上下文", "懂你")),
    ("audio_note", "录音转待办", (
        "转写", "转录", "录音", "会议", "待办", "纪要", "待办清单")),
    ("deliver", "任务交付", (
        "交付", "成品", "接走", "一整摊", "报告", "完整任务", "专业工作", "干活")),
    ("pitfall", "避坑提醒", (
        "坑", "躲开", "误区", "短板", "注意", "别急", "翻车")),
    ("benchmark", "数据与评测", (
        "评测", "基准", "分数", "榜单", "对比", "百分位", "得分", "Vals", "Terminal", "KernelGen", "LVBench", "90.6%", "71.7%")),
    ("compare", "成本与取舍", (
        "成本", "价格", "美元", "额度", "便宜", "贵", "取舍", "换", "等", "适合", "什么人")),
    ("code", "代码与工程", (
        "代码", "编程", "开发", "内核", "迁移", "3D", "建模", "电路", "工程", "Shader")),
    ("idea", "灵感与工作流", (
        "灵感", "插画", "漫图", "工作流", "提示词", "风格", "生产链路", "笔记", "模板")),
    ("steps", "步骤拆解", (
        "步骤", "先", "再", "然后", "上手", "试试", "场景", "第一步", "三件事", "判断", "筛选", "值不值", "要不要", "入口")),
    ("release", "版本与升级", (
        "发布", "更新", "版本", "升级", "新特点", "新变化", "这代", "上新", "1214")),
    ("generic", "图解", ()),
]

_ART = {
    "media": "_art_media",
    "loop": "_art_loop",
    "permission": "_art_permission",
    "person": "_art_person",
    "audio_note": "_art_audio_note",
    "deliver": "_art_deliver",
    "pitfall": "_art_pitfall",
    "benchmark": "_art_benchmark",
    "compare": "_art_compare",
    "code": "_art_code",
    "idea": "_art_idea",
    "steps": "_art_steps",
    "release": "_art_release",
    "generic": "_art_generic",
}


class Board:
    """按 2x 超采样画布绘制，坐标和线宽仍按 1600x900 逻辑像素传入。"""

    def __init__(self, draw: ImageDraw.ImageDraw, scale: int = SCALE):
        self.d = draw
        self.s = scale

    def _w(self, width: float) -> int:
        return max(1, int(round(width * self.s)))

    def _pts(self, pts):
        return [(int(round(x * self.s)), int(round(y * self.s))) for x, y in pts]

    def line(self, pts, fill=BLUE, width=5):
        self.d.line(self._pts(pts), fill=fill, width=self._w(width), joint="curve")

    def ellipse(self, cx, cy, rx, ry=None, outline=BLUE, width=4, fill=None):
        ry = rx if ry is None else ry
        box = [(cx - rx) * self.s, (cy - ry) * self.s,
               (cx + rx) * self.s, (cy + ry) * self.s]
        self.d.ellipse(box, outline=outline, width=self._w(width) if outline else 0, fill=fill)

    def rect(self, x1, y1, x2, y2, radius=0, outline=BLUE, width=4, fill=None):
        box = [x1 * self.s, y1 * self.s, x2 * self.s, y2 * self.s]
        w = self._w(width) if outline else 0
        if radius:
            self.d.rounded_rectangle(box, radius=radius * self.s, outline=outline, width=w, fill=fill)
        else:
            self.d.rectangle(box, outline=outline, width=w, fill=fill)

    def polygon(self, pts, outline=BLUE, width=5, fill=None):
        scaled = self._pts(pts)
        if fill is not None:
            self.d.polygon(scaled, fill=fill)
        if outline is not None:
            self.d.line(scaled + [scaled[0]], fill=outline, width=self._w(width), joint="curve")

    def arc(self, cx, cy, rx, ry=None, start=0, end=180, fill=BLUE, width=5):
        ry = rx if ry is None else ry
        box = [(cx - rx) * self.s, (cy - ry) * self.s,
               (cx + rx) * self.s, (cy + ry) * self.s]
        self.d.arc(box, start=start, end=end, fill=fill, width=self._w(width))

    def dot(self, cx, cy, r, fill=BLUE):
        self.ellipse(cx, cy, r, outline=None, fill=fill)

    def text(self, x, y, text, font, fill=INK, anchor="la"):
        self.d.text((x * self.s, y * self.s), text, font=font, fill=fill, anchor=anchor)

    def width(self, text, font):
        return self.d.textlength(text, font=font) / self.s

    def arrow(self, x1, y1, x2, y2, fill=BLUE, width=5, head=18):
        self.line([(x1, y1), (x2, y2)], fill=fill, width=width)
        angle = math.atan2(y2 - y1, x2 - x1)
        left = (x2 - head * math.cos(angle - 0.55), y2 - head * math.sin(angle - 0.55))
        right = (x2 - head * math.cos(angle + 0.55), y2 - head * math.sin(angle + 0.55))
        self.line([(x2, y2), left], fill=fill, width=width)
        self.line([(x2, y2), right], fill=fill, width=width)

    def arc_arrow(self, cx, cy, r, start, end, fill=BLUE, width=5, head=18):
        self.arc(cx, cy, r, start=start, end=end, fill=fill, width=width)
        rad = math.radians(end)
        x, y = cx + r * math.cos(rad), cy + r * math.sin(rad)
        angle = math.atan2(math.cos(rad), -math.sin(rad))
        for delta in (-0.5, 0.5):
            hx = x - head * math.cos(angle + delta)
            hy = y - head * math.sin(angle + delta)
            self.line([(x, y), (hx, hy)], fill=fill, width=width)


def _font(size: int, bold: bool = False):
    return fonts.load_font(int(round(size * SCALE)), bold=bold)


POINT_FONT_SIZE = 26
POINT_MAX_WIDTH = 704
POINT_MAX_CHARS = 44


def point_fits(text: str) -> bool:
    """要点在 26px 字号下能否单行放进左侧栏（不截断、不加省略号）。"""
    if not text or len(text) > POINT_MAX_CHARS:
        return False
    img = Image.new("RGB", (1, 1))
    board = Board(ImageDraw.Draw(img), SCALE)
    return board.width(text, _font(POINT_FONT_SIZE)) <= POINT_MAX_WIDTH


def _wrap(board: Board, text: str, font, max_width: float):
    tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9.%+\-]*|.", text)
    lines, current = [], ""
    for token in tokens:
        trial = current + token
        if current and token not in "，。！？；：、）》」』”’…" and board.width(trial, font) > max_width:
            lines.append(current.rstrip())
            current = token.lstrip()
        else:
            current = trial
    if current.strip():
        lines.append(current.strip())
    return lines or [""]


def _clip(text: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", (text or "").strip())
    if len(text) <= limit:
        return text
    cut = text[: limit - 1].rstrip("，。！？；：、 ")
    cut = re.sub(r"[A-Za-z0-9.%+\-]+$", "", cut).rstrip() if cut and cut[-1].isascii() and cut[-1].isalnum() else cut
    return (cut or text[: limit - 1]) + "…"


def _fit_width(board: Board, text: str, font, max_width: float, limit: int) -> str:
    """先按字数上限截断，再按实际像素宽度收窄；优先停在标点处，避免悬空的半个引号。"""
    text = _clip(text, limit)
    if board.width(text, font) <= max_width:
        return text
    base = text[:-1] if text.endswith("…") else text
    lo, hi = 0, len(base)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if board.width(base[:mid] + "…", font) <= max_width:
            lo = mid
        else:
            hi = mid - 1
    cut = base[:lo]
    floor = max(0, len(cut) - 5)
    for i in range(len(cut) - 1, floor - 1, -1):
        if cut[i] in "，。；：":
            cut = cut[: i + 1]
            break
    cut = cut.rstrip("，。！？；：、 “\"")
    return (cut or base[:1]) + "…"


def _display_title(title: str) -> str:
    text = (title or "").strip()
    m = re.match(r"^(?:[0-9]{1,2}|[一二三四五六七八九十]+|∞)\s*[、.．｜|]\s*(.+)$", text)
    return (m.group(1) if m else text).strip()


def pick_theme(title: str, points=()):
    """按标题 + 要点关键词选线稿主题，返回 (theme_id, 中文标签)。"""
    title = title or ""
    haystack = title + " " + " ".join(points or ())
    best_score, best = 0, ("generic", "图解")
    for theme_id, label, keys in THEMES:
        score = 0
        for key in keys:
            if key in title:
                score += 4
            elif key in haystack:
                score += 1
        if score > best_score:
            best_score, best = score, (theme_id, label)
    return best


# ============ 右侧线稿插画 ============

def _art_media(b: Board, cx: float, cy: float):
    heights = (70, 120, 180, 95, 145, 65)
    for i, h in enumerate(heights):
        x = cx - 235 + i * 27
        b.rect(x - 7, cy - 20 - h / 2, x + 7, cy - 20 + h / 2, radius=7, outline=None, fill=BLUE)
    b.arrow(cx - 72, cy - 20, cx - 14, cy - 20, width=4, head=15)
    b.rect(cx + 8, cy - 112, cx + 215, cy + 80, radius=20, outline=BLUE, width=5, fill=WHITE)
    b.polygon([(cx + 82, cy - 62), (cx + 82, cy + 30), (cx + 152, cy - 16)], outline=None, fill=BLUE)
    for i in range(5):
        b.dot(cx + 30 + i * 36, cy - 88, 3.5, BLUE)
        b.dot(cx + 30 + i * 36, cy + 56, 3.5, BLUE)


def _art_loop(b: Board, cx: float, cy: float):
    x, y = cx - 18, cy
    b.ellipse(x, y, 116, outline=BLUE, width=6, fill=WHITE)
    for deg in range(0, 360, 30):
        rad = math.radians(deg)
        r1, r2 = (90, 103) if deg % 90 == 0 else (95, 103)
        b.line([(x + r1 * math.cos(rad), y + r1 * math.sin(rad)),
                (x + r2 * math.cos(rad), y + r2 * math.sin(rad))],
               fill=BLUE_SOFT, width=4)
    b.line([(x, y), (x, y - 72)], fill=INK, width=7)
    b.line([(x, y), (x + 50, y + 28)], fill=INK, width=5)
    b.dot(x, y, 9, BLUE)
    b.arc_arrow(x, y, 176, start=-52, end=212, width=6, head=22)
    b.dot(x - 150, y + 92, 5, BLUE_SOFT)
    b.dot(x + 166, y - 76, 5, BLUE_SOFT)


def _art_deliver(b: Board, cx: float, cy: float):
    for i, (dx, dy, color) in enumerate(((34, -30, LINE), (18, -16, LINE), (0, 0, BLUE))):
        b.rect(cx - 168 + dx, cy - 160 + dy, cx + 78 + dx, cy + 104 + dy,
               radius=16, outline=color, width=4 if i < 2 else 5, fill=WHITE)
    for i, y in enumerate((cy - 104, cy - 72, cy - 40)):
        b.line([(cx - 132, y), (cx + 6, y)], fill=BLUE_SOFT, width=6)
    b.line([(cx - 132, cy - 4), (cx - 46, cy - 4)], fill=LINE, width=6)
    b.ellipse(cx + 112, cy + 92, 62, outline=WHITE, width=7, fill=BLUE)
    b.line([(cx + 80, cy + 92), (cx + 104, cy + 116), (cx + 146, cy + 66)],
           fill=WHITE, width=9)


def _art_person(b: Board, cx: float, cy: float):
    gx, gy, r = cx - 16, cy + 104, 168
    b.arc(gx, gy, r, start=180, end=360, fill=BLUE, width=6)
    b.arc(gx, gy, r - 34, start=180, end=360, fill=LINE, width=3)
    for deg in (180, 210, 240, 270, 300, 330, 360):
        rad = math.radians(deg)
        r1 = r - 20 if deg in (180, 270, 360) else r - 14
        b.line([(gx + r1 * math.cos(rad), gy + r1 * math.sin(rad)),
                (gx + (r - 2) * math.cos(rad), gy + (r - 2) * math.sin(rad))],
               fill=BLUE, width=5)
    b.line([(gx, gy), (gx + 128, gy - 104)], fill=INK, width=7)
    b.dot(gx, gy, 12, BLUE)
    # 右上角的表达气泡
    b.rect(cx + 62, cy - 180, cx + 208, cy - 100, radius=24, outline=BLUE, width=4, fill=WHITE)
    b.polygon([(cx + 100, cy - 102), (cx + 138, cy - 102), (cx + 108, cy - 74)],
              outline=BLUE, width=4, fill=WHITE)
    for i in range(3):
        b.dot(cx + 104 + i * 30, cy - 140, 5.5, BLUE_SOFT)
    b.arrow(cx + 160, cy - 70, cx + 190, cy - 128, width=4, head=15)


def _art_permission(b: Board, cx: float, cy: float):
    pts = [(cx, cy - 188), (cx + 150, cy - 138), (cx + 150, cy + 6), (cx + 112, cy + 108),
           (cx, cy + 186), (cx - 112, cy + 108), (cx - 150, cy + 6), (cx - 150, cy - 138)]
    b.polygon(pts, outline=BLUE, width=6, fill=WHITE)
    b.arc(cx, cy - 22, 40, 40, start=180, end=360, fill=BLUE, width=6)
    b.rect(cx - 58, cy - 22, cx + 58, cy + 78, radius=14, outline=BLUE, width=5, fill=PALE)
    b.dot(cx, cy + 16, 10, BLUE)
    b.line([(cx, cy + 24), (cx, cy + 48)], fill=BLUE, width=8)
    b.ellipse(cx + 174, cy + 136, 28, outline=BLUE, width=4, fill=WHITE)
    b.line([(cx + 174, cy + 120), (cx + 174, cy + 138)], fill=BLUE, width=5)
    b.dot(cx + 174, cy + 150, 3.5, BLUE)


def _art_audio_note(b: Board, cx: float, cy: float):
    mx = cx - 160
    b.rect(mx - 42, cy - 156, mx + 42, cy - 4, radius=40, outline=BLUE, width=5, fill=PALE)
    for y in (cy - 118, cy - 92, cy - 66):
        b.line([(mx - 20, y), (mx + 20, y)], fill=BLUE_SOFT, width=4)
    b.arc(mx, cy - 18, 74, 74, start=0, end=180, fill=BLUE, width=5)
    b.line([(mx, cy + 56), (mx, cy + 112)], fill=BLUE, width=5)
    b.line([(mx - 52, cy + 112), (mx + 52, cy + 112)], fill=BLUE, width=5)
    b.arrow(cx - 44, cy - 40, cx + 44, cy - 40, width=5, head=17)
    b.rect(cx + 62, cy - 162, cx + 228, cy + 148, radius=16, outline=BLUE, width=5, fill=WHITE)
    for i, y in enumerate((cy - 112, cy - 62, cy - 12, cy + 38)):
        b.rect(cx + 92, y - 10, cx + 112, y + 10, radius=4, outline=BLUE, width=3, fill=PALE)
        b.line([(cx + 128, y), (cx + 194 if i == 1 else cx + 180, y)], fill=BLUE_SOFT, width=7)


def _art_idea(b: Board, cx: float, cy: float):
    lx, ly = cx - 152, cy - 24
    b.ellipse(lx, ly, 92, outline=BLUE, width=5, fill=WHITE)
    for deg in range(0, 360, 45):
        if deg == 90:
            continue
        rad = math.radians(deg)
        b.line([(lx + 118 * math.cos(rad), ly + 118 * math.sin(rad)),
                (lx + 144 * math.cos(rad), ly + 144 * math.sin(rad))], fill=BLUE, width=5)
    b.rect(lx - 42, ly + 72, lx + 42, ly + 138, radius=10, outline=BLUE, width=5, fill=PALE)
    b.line([(lx - 22, ly + 98), (lx + 22, ly + 98)], fill=BLUE_SOFT, width=4)
    b.line([(lx - 22, ly + 118), (lx + 22, ly + 118)], fill=BLUE_SOFT, width=4)
    b.arrow(lx + 94, ly + 24, lx + 160, ly + 24, width=5, head=17)
    fx, fy = cx + 38, cy - 108
    b.rect(fx, fy, fx + 210, fy + 210, radius=18, outline=BLUE, width=5, fill=WHITE)
    b.polygon([(fx + 22, fy + 176), (fx + 80, fy + 100), (fx + 116, fy + 142),
               (fx + 148, fy + 98), (fx + 188, fy + 176)], outline=None, fill=PALE)
    b.line([(fx + 24, fy + 176), (fx + 78, fy + 104), (fx + 116, fy + 146),
            (fx + 148, fy + 102), (fx + 186, fy + 176)], fill=BLUE, width=4)
    b.ellipse(fx + 158, fy + 54, 18, outline=BLUE, width=4, fill=WHITE)


def _art_steps(b: Board, cx: float, cy: float):
    cards = [(-224, -72, 0), (-84, -100, 1), (56, -128, 2)]
    for x, y, idx in cards:
        b.rect(cx + x, cy + y, cx + x + 150, cy + y + 202, radius=18,
               outline=BLUE, width=4, fill=WHITE)
        b.ellipse(cx + x + 75, cy + y + 54, 24, outline=None, fill=BLUE)
        b.text(cx + x + 75, cy + y + 54, str(idx + 1), _font(26, True), fill=WHITE, anchor="mm")
        for j in range(3):
            w = 82 if j < 2 else 56
            b.line([(cx + x + 34, cy + y + 104 + j * 26),
                    (cx + x + 34 + w, cy + y + 104 + j * 26)], fill=BLUE_SOFT, width=5)
        if idx < 2:
            b.arrow(cx + x + 158, cy + y + 112, cx + x + 202, cy + y + 100,
                    fill=BLUE, width=4, head=14)


def _art_pitfall(b: Board, cx: float, cy: float):
    pts = [(cx, cy - 188), (cx + 190, cy + 140), (cx - 190, cy + 140)]
    b.polygon(pts, outline=BLUE, width=6, fill=WHITE)
    b.line([(cx, cy - 92), (cx, cy + 34)], fill=BLUE, width=14)
    b.dot(cx, cy + 84, 14, BLUE)
    for i in range(3):
        b.line([(cx - 240 + i * 40, cy + 188), (cx - 218 + i * 40, cy + 188)],
               fill=LINE, width=5)


def _art_benchmark(b: Board, cx: float, cy: float):
    base = cy + 152
    b.line([(cx - 246, base), (cx + 246, base)], fill=BLUE, width=5)
    heights = (128, 176, 224, 278)
    for i, h in enumerate(heights):
        x = cx - 218 + i * 108
        fill = PALE if i == 3 else WHITE
        b.rect(x, base - h, x + 66, base, radius=9, outline=BLUE, width=4, fill=fill)
    b.arrow(cx - 196, base - 152, cx + 178, base - 322, fill=BLUE, width=5, head=20)
    b.dot(cx - 185, base - 128, 7, BLUE)
    b.dot(cx - 77, base - 176, 7, BLUE)
    b.dot(cx + 31, base - 224, 7, BLUE)
    b.dot(cx + 139, base - 278, 7, BLUE)


def _art_compare(b: Board, cx: float, cy: float):
    bx, by = cx, cy + 142
    b.line([(bx, by), (bx, cy - 170)], fill=BLUE, width=6)
    b.polygon([(bx, by + 8), (bx - 42, by + 72), (bx + 42, by + 72)],
              outline=BLUE, width=5, fill=PALE)
    tx1, ty1, tx2, ty2 = bx - 186, cy - 124, bx + 186, cy - 82
    b.line([(tx1, ty1), (tx2, ty2)], fill=INK, width=6)
    for px, py in ((tx1, ty1), (tx2, ty2)):
        b.line([(px, py - 16), (px, py), (px, py + 86)], fill=BLUE, width=4)
        b.arc(px, py + 92, 74, 62, start=0, end=180, fill=BLUE, width=4)
        b.line([(px - 74, py + 92), (px + 74, py + 92)], fill=BLUE, width=4)
    for i in range(3):
        b.ellipse(tx1 + (i - 1) * 26, ty1 + 58, 18, outline=BLUE, width=4, fill=WHITE)
    b.ellipse(tx2, ty2 + 66, 22, outline=BLUE, width=4, fill=PALE)
    b.dot(bx, cy - 170, 11, BLUE)


def _art_code(b: Board, cx: float, cy: float):
    x1, y1, x2, y2 = cx - 204, cy - 144, cx + 204, cy + 154
    b.rect(x1, y1, x2, y2, radius=18, outline=BLUE, width=5, fill=WHITE)
    b.line([(x1, y1 + 54), (x2, y1 + 54)], fill=BLUE, width=4)
    for i in range(3):
        b.dot(x1 + 30 + i * 24, y1 + 27, 5, BLUE_SOFT)
    b.line([(x1 + 58, y1 + 100), (x1 + 96, y1 + 136), (x1 + 58, y1 + 172)], fill=BLUE, width=6)
    b.line([(x2 - 58, y1 + 100), (x2 - 96, y1 + 136), (x2 - 58, y1 + 172)], fill=BLUE, width=6)
    for i, y in enumerate((y1 + 104, y1 + 138, y1 + 172)):
        b.line([(x1 + 124, y), (x2 - (122 if i == 1 else 180), y)], fill=BLUE_SOFT, width=6)
    b.rect(x1 + 142, y1 + 194, x1 + 154, y1 + 224, radius=2, outline=None, fill=BLUE)


def _art_release(b: Board, cx: float, cy: float):
    b.rect(cx - 154, cy - 160, cx + 34, cy + 24, radius=16, outline=BLUE, width=5, fill=WHITE)
    b.rect(cx - 98, cy - 196, cx + 98, cy - 16, radius=16, outline=BLUE, width=5, fill=PALE)
    b.rect(cx - 180, cy - 14, cx + 180, cy + 164, radius=14, outline=BLUE, width=5, fill=WHITE)
    b.polygon([(cx - 180, cy - 14), (cx - 242, cy - 78), (cx - 74, cy - 78), (cx - 40, cy - 14)],
              outline=BLUE, width=4, fill=PALE)
    b.polygon([(cx + 180, cy - 14), (cx + 242, cy - 78), (cx + 74, cy - 78), (cx + 40, cy - 14)],
              outline=BLUE, width=4, fill=PALE)
    for dx, dy in ((-220, -150), (212, -156), (-188, 14)):
        b.line([(cx + dx - 14, cy + dy), (cx + dx + 14, cy + dy)], fill=BLUE, width=4)
        b.line([(cx + dx, cy + dy - 14), (cx + dx, cy + dy + 14)], fill=BLUE, width=4)


def _art_generic(b: Board, cx: float, cy: float):
    for dx, dy, color in ((40, -34, LINE), (20, -17, LINE), (0, 0, BLUE)):
        b.rect(cx - 148 + dx, cy - 162 + dy, cx + 86 + dx, cy + 116 + dy,
               radius=18, outline=color, width=4 if color == LINE else 5, fill=WHITE)
    for i, y in enumerate((cy - 108, cy - 70, cy - 32)):
        b.line([(cx - 110, y), (cx + 24, y)], fill=BLUE_SOFT, width=6)
    b.line([(cx - 110, y + 38), (cx - 12, y + 38)], fill=LINE, width=6)
    b.line([(cx + 70, cy + 160), (cx + 210, cy + 20)], fill=BLUE, width=6)
    b.polygon([(cx + 210, cy + 20), (cx + 232, cy - 2), (cx + 216, cy + 36)], outline=None, fill=BLUE)


# ============ 页面与文字排版 ============

def _draw_frame(b: Board):
    x1, y1, x2, y2 = 880, 100, 1530, 820
    for x, y, dx, dy in ((x1, y1, 1, 1), (x2, y1, -1, 1), (x1, y2, 1, -1), (x2, y2, -1, -1)):
        b.line([(x, y + 34 * dy), (x, y), (x + 34 * dx, y)], fill=BLUE, width=4)


def _draw_backdrop(b: Board):
    for gx in range(930, 1510, 46):
        for gy in range(150, 790, 46):
            b.dot(gx, gy, 1.2, DOT)
    b.ellipse(1205, 458, 264, outline=None, fill=PALE)
    _draw_frame(b)


def _draw_text(b: Board, title: str, points, order: int, total: int, label: str):
    x = 88
    b.rect(x, 66, x + 88, 122, radius=16, outline=None, fill=BLUE)
    b.text(x + 44, 94, f"{order:02d}", _font(33, True), fill=WHITE, anchor="mm")
    f_label = _font(22, True)
    label_w = b.width(label, f_label)
    b.rect(x + 102, 68, x + 102 + label_w + 30, 120, radius=16, outline=None, fill=PALE)
    b.text(x + 117, 94, label, f_label, fill=BLUE_SOFT, anchor="lm")

    name = _display_title(title)
    # 优先在 44–50px 里找能单行放下的字号；放不下再用两行，避免最后一行只剩两三个字。
    f_title, lines, size = None, [name], 50
    for size in (50, 48, 46, 44):
        f = _font(size, True)
        if b.width(name, f) <= 726:
            f_title, lines = f, [name]
            break
    if f_title is None:
        for size in (46, 44, 42, 40, 38, 36):
            f = _font(size, True)
            wrapped = _wrap(b, name, f, 726)
            if len(wrapped) <= 2:
                f_title, lines = f, wrapped
                break
    if f_title is None:
        size = 36
        f_title = _font(size, True)
        lines = _wrap(b, name, f_title, 726)[:2]
        lines[-1] = _clip(lines[-1] + "…", 24)
    y = 154
    for line in lines:
        b.text(x, y, line, f_title, fill=INK, anchor="la")
        y += int(size * 1.28)
    rule_y = max(y + 8, 246)
    b.line([(x, rule_y), (x + 726, rule_y)], fill=BLUE, width=4)

    fy = rule_y + 46
    f_body = _font(POINT_FONT_SIZE, False)
    for point in (points or [])[:3]:
        text = _fit_width(b, point, f_body, POINT_MAX_WIDTH, POINT_MAX_CHARS)
        if not text:
            continue
        b.dot(x + 8, fy + 16, 7, BLUE)
        b.text(x + 32, fy + 16, text, f_body, fill=INK, anchor="lm")
        fy += 62

    b.text(1530, 852, f"{order:02d} / {total:02d}", _font(22, False), fill=GRAY, anchor="ra")


def render(path, title: str, points, order: int, total: int) -> Path:
    """渲染一张 1600x900 的章节配图（2x 超采样后缩回，线条更干净）。"""
    path = Path(path)
    img = Image.new("RGB", (W * SCALE, H * SCALE), BG)
    b = Board(ImageDraw.Draw(img), SCALE)
    theme_id, label = pick_theme(title, points)
    _draw_backdrop(b)
    art = globals().get(_ART.get(theme_id, "_art_generic"), _art_generic)
    art(b, 1205, 458)
    _draw_text(b, title, points, order, total, label)
    img = img.resize((W, H), Image.Resampling.LANCZOS)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "PNG", optimize=True)
    return path
