#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为每个章节生成默认配图，并插入 article.md（代码绘制，蓝线手绘风）。

已有人工配图的章节会跳过；assets/sections/ 下由本脚本生成的图可用 --force 重建。
"""
import argparse
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import workspace  # noqa: E402

W, H = 1600, 900
BG = (252, 253, 255)
INK = (20, 22, 26)
BLUE = (11, 79, 216)
GRAY = (108, 116, 128)
ASSETS_SUBDIR = "assets/sections"

BOLD_CANDIDATES = [r"C:/Windows/Fonts/msyhbd.ttc", r"C:/Windows/Fonts/simhei.ttf"]
REG_CANDIDATES = [r"C:/Windows/Fonts/msyh.ttc", r"C:/Windows/Fonts/simsun.ttc"]


def _font(size: int, bold: bool = False):
    for path in (BOLD_CANDIDATES if bold else REG_CANDIDATES):
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _clean(text: str) -> str:
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[*_`=+]{1,2}", "", text)
    return text.strip(" -—·")


def _wrap(draw, text: str, font, max_width: int):
    lines, cur = [], ""
    for ch in text:
        if draw.textlength(cur + ch, font=font) <= max_width:
            cur += ch
        else:
            lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines


def _sketch(draw, pts, color=BLUE, width=5):
    draw.line(pts, fill=color, width=width, joint="curve")
    draw.line([(x + 1, y + 1) for x, y in pts], fill=color, width=1, joint="curve")


def _points(lines):
    bullets, paras, in_code = [], [], False
    for raw in lines:
        s = raw.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code or not s or s.startswith("![") or s.startswith(":::"):
            continue
        if s.startswith(">"):
            continue
        m = re.match(r"^[-*]\s+(.+)$", s) or re.match(r"^\d+[.)、]\s*(.+)$", s)
        if m:
            bullets.append(_clean(m.group(1)))
        else:
            paras.append(s)
    pts = [p for p in bullets if p]
    if len(pts) < 2:
        for para in paras:
            for sent in re.split(r"[。！？；]", para):
                sent = _clean(sent)
                if 8 <= len(sent) <= 48:
                    pts.append(sent)
    seen, result = set(), []
    for p in pts:
        if p and p not in seen:
            seen.add(p)
            result.append(p)
        if len(result) >= 3:
            break
    return result


def _render(path: Path, title: str, points, order: int, total: int):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    m = re.match(r"^(\d{1,2}|∞)\s*[｜|]\s*(.+)$", title)
    num, name = (m.group(1), m.group(2)) if m else ("", title)
    if num:
        d.text((80, 66), num, font=_font(78, True), fill=BLUE)
        d.text((222, 84), name, font=_font(50, True), fill=INK)
    else:
        d.text((80, 84), name, font=_font(50, True), fill=INK)

    _sketch(d, [(80, 206), (W - 80, 206)], BLUE, 4)

    blocks = []
    for point in points or ["这一节没有可提炼的短句，保留原文即可。"]:
        lines = _wrap(d, point, _font(31), 1260)
        if len(lines) > 2:
            lines = lines[:2]
            lines[-1] = lines[-1][:-1] + "…"
        blocks.append(lines)

    content_h = sum(len(lines) * 47 for lines in blocks) + max(0, len(blocks) - 1) * 58
    y = 250 + max(0, (500 - content_h) // 2)
    for lines in blocks:
        d.ellipse((88, y + 12, 108, y + 32), fill=BLUE)
        for i, line in enumerate(lines):
            d.text((136, y + i * 47), line, font=_font(31), fill=INK)
        y += len(lines) * 47 + 58

    d.text((W - 190, H - 82), f"{order:02d} / {total:02d}", font=_font(24), fill=GRAY)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "PNG", optimize=True)


def split_sections(text: str):
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith("## ")]
    if not starts:
        return lines, []
    prefix = lines[: starts[0]]
    sections = []
    for pos, start in enumerate(starts):
        end = starts[pos + 1] if pos + 1 < len(starts) else len(lines)
        sections.append({"heading": lines[start], "title": lines[start][3:].strip(), "body": lines[start + 1:end]})
    return prefix, sections


def compose(prefix, sections, tags, force):
    out = list(prefix)
    for sec, tag in zip(sections, tags):
        out.append(sec["heading"])
        body = list(sec["body"])
        while body and not body[-1].strip():
            body.pop()
        generated = [i for i, line in enumerate(body) if f"]({ASSETS_SUBDIR}/" in line]
        has_any = any(re.match(r"^\s*!\[", line) for line in body)
        if generated and force:
            idx = generated[0]
            body[idx] = tag
        elif not has_any:
            body.extend(["", tag])
        out.extend(body)
        out.append("")
    while out and not out[-1].strip():
        out.pop()
    return "\n".join(out) + "\n"


def run(ws: Path, force: bool = False):
    article = ws / "article.md"
    text = article.read_text(encoding="utf-8")
    prefix, sections = split_sections(text)
    if not sections:
        print("! 没有二级标题，未生成章节配图")
        return []

    tags, made = [], []
    for order, sec in enumerate(sections, 1):
        title = sec["title"]
        tag = f"![{title} 配图]({ASSETS_SUBDIR}/s{order:02d}.png)"
        tags.append(tag)
        body_has_image = any(re.match(r"^\s*!\[", line) for line in sec["body"])
        generated = any(f"]({ASSETS_SUBDIR}/" in line for line in sec["body"])
        if body_has_image and not (generated and force):
            continue
        points = _points(sec["body"])
        _render(ws / ASSETS_SUBDIR / f"s{order:02d}.png", title, points, order, len(sections))
        made.append(order)

    article.write_text(compose(prefix, sections, tags, force), encoding="utf-8")
    print(f"✓ 章节配图：生成 {len(made)} 张，插入 {len(sections)} 个章节（已有人工配图的跳过）")
    if made:
        print("  目录：" + ", ".join(f"s{o:02d}" for o in made))
    return made


def main():
    ap = argparse.ArgumentParser(description="生成章节默认配图并插入文章")
    ap.add_argument("--dir", default=None, help="文章工作区（默认最新一篇）")
    ap.add_argument("--force", action="store_true", help="重建由本脚本生成的配图并替换图片引用")
    args = ap.parse_args()
    run(workspace.resolve_workspace(args.dir), args.force)


if __name__ == "__main__":
    main()
