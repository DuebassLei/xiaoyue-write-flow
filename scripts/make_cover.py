#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成公众号封面（2.35:1，按当前主题配色）。"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import workspace, theme as theme_mod, cover as cover_mod  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="生成公众号封面")
    ap.add_argument("--dir", default=None, help="文章工作区目录（默认最新一篇）")
    ap.add_argument("--title", default=None, help="封面标题（默认取 meta 标题）")
    ap.add_argument("--theme", default=None, help="排版主题 id（默认取文章 meta）")
    ap.add_argument("--out", default=None, help="输出路径（默认 assets/cover.png）")
    ap.add_argument("--kicker", default=None, help="封面眉标（默认取风格 label）")
    args = ap.parse_args()

    ws = workspace.resolve_workspace(args.dir)
    meta = workspace.load_meta(ws)
    theme_id = args.theme or meta.get("theme") or theme_mod.default_theme_id()
    th = theme_mod.load_theme(theme_id)
    title = args.title or meta.get("title") or "未命名文章"
    kicker = args.kicker
    if kicker is None:
        try:
            from lib import style as style_mod
            kicker = style_mod.resolve(meta.get("style")).get("label", "")
        except FileNotFoundError:
            kicker = ""

    path = cover_mod.generate(ws, title, th, out=args.out, kicker=kicker)
    print(f"✓ 封面已生成：{path}")

    meta = workspace.update_meta(ws, cover=str(path.relative_to(ws)).replace("\\", "/"))
    print(f"  已写入 meta.cover：{meta.get('cover')}")


if __name__ == "__main__":
    main()
