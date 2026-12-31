#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI 生图路径的回填：把生图模型产出的章节插画插入正文。

默认：用 plan.py 的无字提示词出图后，这里调用 annotate.py 本地叠字（节号/标题/小注），
再把 assets/figs/sNN-raw.(png|jpg|jpeg|webp) 拷成 assets/figs/sNN.png，并在该章节
末尾插入 ![标题 插画](assets/figs/sNN.png)。中文由本地绘制，不会乱码。

仅当显式用 plan.py --text-mode inline 让生图模型连文字一起生成时，才加 --no-annotate：
    python skills/section-illustration/scripts/apply.py --dir <workspace> --no-annotate
"""
import argparse
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "scripts"))

import annotate  # noqa: E402
import plan as plan_mod  # noqa: E402
from lib import workspace  # noqa: E402

RAW_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")
IMAGE_LINE = re.compile(r"^\s*!\[")


def _find_raw(ws: Path, order: int):
    for ext in RAW_SUFFIXES:
        cand = ws / "assets" / "figs" / f"s{order:02d}-raw{ext}"
        if cand.exists():
            return cand
    return None


def _add_tag(text: str, order: int, tag: str) -> str:
    """在第 order 个 ## 小节正文末尾插入图片行（已有图就不动）。"""
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith("## ")]
    if order < 1 or order > len(starts):
        return text
    start = starts[order - 1]
    end = starts[order] if order < len(starts) else len(lines)
    body = lines[start + 1:end]
    if any(IMAGE_LINE.match(line) for line in body):
        return text
    while body and not body[-1].strip():
        body.pop()
    body.extend(["", tag])
    if end < len(lines):
        body.append("")
    lines[start + 1:end] = body
    return "\n".join(lines) + ("\n" if text.endswith("\n") else "")


def _backup_article(ws: Path, raw: bytes) -> Path:
    """备份原稿；已有 article.md.bak 时用递增后缀，不覆盖旧备份。"""
    bak = ws / "article.md.bak"
    i = 2
    while bak.exists():
        bak = ws / f"article.md.bak.{i}"
        i += 1
    bak.write_bytes(raw)
    return bak


def run(ws: Path, annotate_text: bool = True) -> int:
    sections = plan_mod.plan(ws)
    article_path = ws / "article.md"
    text = article_path.read_text(encoding="utf-8")
    todo = [s for s in sections if not s["skip"]]
    done, missing = [], []
    for sec in todo:
        raw = _find_raw(ws, sec["order"])
        if not raw:
            missing.append(sec["order"])
            continue
        out = ws / sec["out"]
        if annotate_text:
            annotate.annotate(raw, out, sec["num"], sec["title"], sec["subtitle"])
        else:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(raw.read_bytes())
        text = _add_tag(text, sec["order"], f"![{sec['title']} 插画]({sec['out']})")
        done.append(sec["order"])

    backup = None
    if done:
        original = article_path.read_bytes()
        backup = _backup_article(ws, original)
        article_path.write_text(text, encoding="utf-8")
    workspace.update_meta(ws, asset_status="ai_applied" if not missing else "ai_partial")
    print(f"✓ 完成 {len(done)} 张：{done or '—'}；缺 raw 图 {len(missing)} 个：{missing or '—'}")
    if backup:
        print(f"  原稿备份在 {backup}")
    if missing:
        print("  计划尚未全部完成：缺图的小节请按 assets/fig-plan.md 的提示词出图，"
              "存到 assets/figs/sNN-raw.png 后重跑本脚本。")
    if annotate_text:
        print("  已本地叠字（节号/标题/小注）；若图本身已带字，请改用 --no-annotate。")
    return 0 if not missing else 1


def main():
    ap = argparse.ArgumentParser(description="生图回填：把 sNN-raw 图叠字后插入文章（默认本地叠字）")
    ap.add_argument("--dir", default=None)
    ap.add_argument("--annotate", action="store_true",
                    help="对无字图用 annotate.py 叠字后再插入（默认行为，保留兼容）")
    ap.add_argument("--no-annotate", action="store_true",
                    help="仅当用 plan.py --text-mode inline 让生图模型连文字一起生成时：直接插入不叠字")
    args = ap.parse_args()
    ws = workspace.resolve_workspace(args.dir)
    raise SystemExit(run(ws, annotate_text=not args.no_annotate))


if __name__ == "__main__":
    main()
