# -*- coding: utf-8 -*-
"""封面生成：按排版主题的配色，把标题渲染成公众号 2.35:1 封面（PNG）。

纯本地渲染，不依赖生图服务。字体优先用系统中文字体，取不到时退化为默认字体。
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Tuple

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
]


def _css_value(css: str, key: str) -> str:
    m = re.search(rf"(?:^|;)\s*{re.escape(key)}\s*:\s*([^;]+)", css or "")
    return m.group(1).strip() if m else ""


def _hex_to_rgb(value: str, fallback: Tuple[int, int, int]) -> Tuple[int, int, int]:
    v = (value or "").strip().lstrip("#")
    if len(v) == 3:
        v = "".join(ch * 2 for ch in v)
    if len(v) != 6:
        return fallback
    try:
        return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return fallback


def _luminance(rgb: Tuple[int, int, int]) -> float:
    r, g, b = (c / 255 for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _font(size: int):
    from PIL import ImageFont
    for p in FONT_CANDIDATES:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _wrap(title: str, size: int, width: int, margin: int):
    from PIL import ImageDraw, Image
    dummy = Image.new("RGB", (width, 10))
    draw = ImageDraw.Draw(dummy)
    font = _font(size)
    limit = width - margin * 2
    lines, cur = [], ""
    for ch in title:
        trial = cur + ch
        if draw.textlength(trial, font=font) > limit and cur:
            lines.append(cur)
            cur = ch
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines, font


def generate(workspace, title: str, theme: Dict, out=None,
             size=(1080, 460), kicker: str = "") -> Path:
    """生成封面 PNG，返回文件路径。"""
    from PIL import Image, ImageDraw

    ws = Path(workspace)
    width, height = size
    bg = _hex_to_rgb(_css_value(theme.get("page", ""), "background-color"), (255, 255, 255))
    fg = _hex_to_rgb(_css_value(theme.get("page", ""), "color"), (31, 35, 41))
    accent = _hex_to_rgb(_css_value(theme.get("h2num", ""), "background-color"), (192, 57, 43))
    if _luminance(bg) < 0.45:
        fg = (245, 246, 248)
    if _luminance(accent) > 0.82:
        accent = (192, 57, 43)

    img = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(img)
    margin = 84

    # 左侧主题色竖条
    draw.rectangle([0, 0, 14, height], fill=accent)

    if kicker:
        kfont = _font(30)
        draw.text((margin, 64), kicker, font=kfont, fill=accent)

    title = (title or "").strip()
    for fs in range(68, 36, -4):
        lines, font = _wrap(title, fs, width, margin)
        line_h = int(fs * 1.35)
        if len(lines) <= 3 and len(lines) * line_h <= height - 190:
            break

    total_h = len(lines) * line_h
    y = 64 + (56 if kicker else 0) + max(0, (height - 170 - total_h) // 2)
    for line in lines:
        draw.text((margin, y), line, font=font, fill=fg)
        y += line_h

    out_path = Path(out) if out else ws / "assets" / "cover.png"
    out_path = out_path if out_path.is_absolute() else ws / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG")
    return out_path
