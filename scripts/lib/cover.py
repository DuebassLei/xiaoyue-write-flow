# -*- coding: utf-8 -*-
"""封面生成：默认走 skills/cover-templates/editorial-blue 模板（蓝图编辑体），
模板渲染失败时回退到按排版主题配色的纯色版（PIL），全程不依赖生图服务。
"""
from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, Optional, Tuple

from . import fonts

TEMPLATE_DIR = Path(__file__).resolve().parents[2] / "skills" / "cover-templates" / "editorial-blue"

PLAYWRIGHT_HINT = (
    "未安装可选依赖 playwright，封面模板无法渲染，已回退纯色版。\n"
    "  安装：pip install -r requirements-optional.txt && python -m playwright install chromium"
)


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


def _font(size: int, bold: bool = True):
    # 找不到中文字体时会抛 FontNotFoundError，由调用方报错退出，绝不静默画方块。
    return fonts.load_font(size, bold=bold)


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


def _split_title(title: str) -> Tuple[str, str]:
    """把标题拆成封面两行主标题：优先按分隔符，其次在中间附近断行。"""
    title = (title or "").strip()
    for sep in ("：", ":", "｜", "|", "——"):
        if sep in title:
            left, right = title.split(sep, 1)
            left, right = left.strip(), right.strip()
            if left and right:
                return left, right
    if len(title) <= 15:
        return title, ""
    mid = len(title) // 2
    for i in range(min(len(title) - 1, mid + 4), max(1, mid - 4), -1):
        if title[i - 1] in " 　-—·、，,：":
            return title[:i].strip(), title[i:].strip()
    return title[:mid].strip(), title[mid:].strip()


def generate_template(workspace, title: str, out=None, sub: str = "",
                      kicker: str = "", brand: str = "", art: str = "docs",
                      badge: str = "", wm: str = "", scale: float = 2) -> Optional[Path]:
    """用 editorial-blue 模板渲染封面（Playwright + 本机 Chrome）。

    返回 PNG 路径；模板缺失或渲染失败时返回 None，并由这里打印回退原因，
    由调用方回退纯色版——不再静默降级。
    """
    render = TEMPLATE_DIR / "render.py"
    if not render.exists():
        print(f"[提示] 封面模板不存在：{render}，回退纯色版", file=sys.stderr)
        return None
    if importlib.util.find_spec("playwright") is None:
        print(f"[提示] {PLAYWRIGHT_HINT}", file=sys.stderr)
        return None
    ws = Path(workspace)
    if out:
        out_path = Path(out)
        if not out_path.is_absolute():
            out_path = ws / out_path
    else:
        out_path = ws / "assets" / "cover.png"

    blue, black = _split_title(title)
    cmd = [sys.executable, str(render), "--blue", blue, "--black", black,
           "--sub", sub, "--kicker", kicker, "--art", art, "--wm", wm,
           "--out", str(Path(out_path).resolve()), "--scale", str(scale)]
    if brand:
        cmd += ["--brand", brand]
    if badge:
        cmd += ["--badge", badge]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=180,
                                cwd=str(TEMPLATE_DIR))
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"[提示] 封面模板渲染调用失败（{exc}），回退纯色版", file=sys.stderr)
        return None
    if result.returncode != 0 or not out_path.exists():
        detail = (result.stderr or result.stdout or "").strip().splitlines()
        reason = detail[-1] if detail else f"退出码 {result.returncode}"
        print(f"[提示] 封面模板渲染失败（{reason}），回退纯色版", file=sys.stderr)
        return None
    return out_path


def generate(workspace, title: str, theme: Dict, out=None,
             size=(1080, 460), kicker: str = "", use_template: bool = True) -> Path:
    """生成封面 PNG：默认走 editorial-blue 模板，失败回退纯色版。"""
    if use_template:
        try:
            path = generate_template(workspace, title, out=out, sub=kicker)
        except Exception as exc:  # noqa: BLE001 - 模板是可选能力，任何异常都回退
            print(f"[提示] 封面模板渲染异常（{exc}），回退纯色版", file=sys.stderr)
            path = None
        if path:
            return path
    return generate_plain(workspace, title, theme, out=out, size=size, kicker=kicker)


def generate_plain(workspace, title: str, theme: Dict, out=None,
                   size=(1080, 460), kicker: str = "") -> Path:
    """纯色版封面：按排版主题配色，PIL 直接绘制。"""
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
        kfont = _font(30, bold=False)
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

    if out:
        out_path = Path(out)
        if not out_path.is_absolute():
            out_path = ws / out_path
    else:
        out_path = ws / "assets" / "cover.png"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG")
    return out_path
