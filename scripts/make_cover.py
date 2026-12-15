#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成公众号封面（2.35:1）。

默认走 skills/cover-templates/editorial-blue 模板（蓝图编辑体，Playwright 渲染）；
模板渲染失败时自动回退按主题配色的纯色版（PIL）。--plain 可强制用纯色版。
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import workspace, theme as theme_mod, cover as cover_mod  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="生成公众号封面")
    ap.add_argument("--dir", default=None, help="文章工作区目录（默认最新一篇）")
    ap.add_argument("--title", default=None, help="封面标题（默认取 meta 标题）")
    ap.add_argument("--theme", default=None, help="排版主题 id（纯色版时使用，默认取文章 meta）")
    ap.add_argument("--out", default=None, help="输出路径（默认 assets/cover.png）")
    ap.add_argument("--sub", default=None, help="封面副信息（默认取风格 label）")
    ap.add_argument("--kicker", default=None, help="底部英文眉标（默认留空只画装饰线）")
    ap.add_argument("--brand", default=None, help="品牌名（默认取 meta.author，可为空不显示）")
    ap.add_argument("--art", default="docs", choices=["docs", "portrait", "map"],
                    help="右侧线稿插画")
    ap.add_argument("--plain", action="store_true",
                    help="强制用旧版纯色封面（PIL，按主题配色），不走 editorial-blue 模板")
    args = ap.parse_args()

    try:
        ws = workspace.resolve_workspace(args.dir)
    except FileNotFoundError as e:
        print(f"✗ {e}")
        raise SystemExit(1)
    meta = workspace.load_meta(ws)
    theme_id = args.theme or meta.get("theme") or theme_mod.default_theme_id()
    th = theme_mod.load_theme(theme_id)
    title = args.title or meta.get("title") or "未命名文章"
    sub = args.sub
    if sub is None:
        try:
            from lib import style as style_mod
            sub = style_mod.resolve(meta.get("style")).get("label", "")
        except FileNotFoundError:
            sub = ""
    kicker = args.kicker or ""
    brand = args.brand if args.brand is not None else (meta.get("author") or "")

    path = None
    if not args.plain:
        path = cover_mod.generate_template(ws, title, out=args.out, sub=sub,
                                           kicker=kicker, brand=brand, art=args.art)
    if path is None:
        try:
            path = cover_mod.generate_plain(ws, title, th, out=args.out, kicker=sub)
        except cover_mod.fonts.FontNotFoundError as exc:
            print(f"✗ {exc}")
            raise SystemExit(1)
    print(f"✓ 封面已生成：{path}")

    meta = workspace.update_meta(ws, cover=str(path.relative_to(ws)).replace("\\", "/"))
    print(f"  已写入 meta.cover：{meta.get('cover')}")


if __name__ == "__main__":
    main()
