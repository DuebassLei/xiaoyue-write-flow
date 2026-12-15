#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给无字插画叠加节号、标题和小注（本地绘制，中文不会乱码）。

这是回退方案：只有当生图模型中文支持不好（乱码/缺笔）时才用。
默认是文字写进提示词，生图模型连文字一起生成。
"""
import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "scripts"))
from lib import fonts  # noqa: E402

BLUE = (11, 79, 216)
INK = (20, 22, 26)
GRAY = (96, 104, 118)


def annotate(src: Path, out: Path, number: str, title: str, subtitle: str):
    img = Image.open(src).convert("RGB")
    d = ImageDraw.Draw(img)
    # 中文标题优先衬线/手写感；英文标题用粗体。跨平台解析，找不到字体就报错。
    if title.isascii():
        title_font = fonts.load_font(56, bold=True)
    else:
        title_font = fonts.load_font(56, decorative=True)
    tx = 86
    if number:
        d.text((84, 86), number, font=fonts.load_font(46, bold=True), fill=BLUE)
        tx = 172
    d.text((tx, 70), title, font=title_font, fill=INK)
    width = d.textlength(title, font=title_font)
    if subtitle:
        d.text((88, 152), subtitle, font=fonts.load_font(27), fill=GRAY)
    d.line([(86, 202), (int(tx + width + 10), 202)], fill=BLUE, width=4)
    d.line([(87, 203), (int(tx + width + 11), 203)], fill=BLUE, width=1)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG", optimize=True)


def main():
    ap = argparse.ArgumentParser(description="给插画叠加中文标题")
    ap.add_argument("--image", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--number", default="")
    ap.add_argument("--title", required=True)
    ap.add_argument("--subtitle", default="")
    args = ap.parse_args()
    try:
        annotate(Path(args.image), Path(args.out), args.number, args.title, args.subtitle)
    except fonts.FontNotFoundError as exc:
        print(f"✗ {exc}")
        raise SystemExit(1)
    print(f"✓ {args.out}")


if __name__ == "__main__":
    main()
