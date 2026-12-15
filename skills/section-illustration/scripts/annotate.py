#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给无字插画叠加节号、标题和小注（本地绘制，中文不会乱码）。

这是回退方案：只有当生图模型中文支持不好（乱码/缺笔）时才用。
默认是文字写进提示词，生图模型连文字一起生成。
"""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BLUE = (11, 79, 216)
INK = (20, 22, 26)
GRAY = (96, 104, 118)

XING = [r"C:/Windows/Fonts/STXINGKA.TTF", r"C:/Windows/Fonts/simkai.ttf"]
BOLD = [r"C:/Windows/Fonts/msyhbd.ttc", r"C:/Windows/Fonts/simhei.ttf"]
REG = [r"C:/Windows/Fonts/msyh.ttc", r"C:/Windows/Fonts/simsun.ttc"]


def _pick(candidates, size):
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def annotate(src: Path, out: Path, number: str, title: str, subtitle: str):
    img = Image.open(src).convert("RGB")
    d = ImageDraw.Draw(img)
    title_font = _pick(BOLD if title.isascii() else XING, 56)
    tx = 86
    if number:
        d.text((84, 86), number, font=_pick(BOLD, 46), fill=BLUE)
        tx = 172
    d.text((tx, 70), title, font=title_font, fill=INK)
    width = d.textlength(title, font=title_font)
    if subtitle:
        d.text((88, 152), subtitle, font=_pick(REG, 27), fill=GRAY)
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
    annotate(Path(args.image), Path(args.out), args.number, args.title, args.subtitle)
    print(f"✓ {args.out}")


if __name__ == "__main__":
    main()
