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
from lib import console as console_mod  # noqa: E402
console_mod.setup()
from lib import workspace, theme as theme_mod, cover as cover_mod  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="生成公众号封面")
    ap.add_argument("--dir", default=None, help="文章工作区目录（默认最新一篇）")
    ap.add_argument("--title", default=None, help="封面标题（默认取 meta 标题）")
    ap.add_argument("--theme", default=None, help="排版主题 id（纯色版时使用，默认取文章 meta）")
    ap.add_argument("--out", default=None, help="输出路径（默认 assets/cover.png）")
    ap.add_argument("--sub", default=None,
                    help="封面副信息（默认从文章小标题提取关键词；传空串隐藏）")
    ap.add_argument("--kicker", default=None,
                    help="底部英文眉标（默认隐藏；传空串隐藏；非空时写入 meta.cover_kicker）")
    ap.add_argument("--badge", default=None,
                    help='右上角标文案（默认不显示；传 "none" 或空串隐藏）')
    ap.add_argument("--wm", default=None, help="右下角水印（默认不显示；传空串隐藏）")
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
    # 副信息默认取文章内容关键词（或 meta.cover_sub），不再回退到风格 label。
    sub = args.sub if args.sub is not None else cover_mod.default_subtitle(ws)
    kicker = args.kicker or ""
    badge = args.badge or ""
    wm = args.wm or ""
    brand = args.brand if args.brand is not None else (meta.get("author") or "")

    path = None
    if not args.plain:
        path = cover_mod.generate_template(ws, title, out=args.out, sub=sub,
                                           kicker=kicker, brand=brand, art=args.art,
                                           badge=badge, wm=wm)
    if path is None:
        try:
            path = cover_mod.generate_plain(ws, title, th, out=args.out, kicker=sub)
        except cover_mod.fonts.FontNotFoundError as exc:
            print(f"✗ {exc}")
            raise SystemExit(1)
    square = cover_mod.export_square(path)
    print(f"✓ 封面已生成：{path}")
    print(f"  1:1 安全区已导出：{square}（中央方形裁切，供分享卡/列表页使用）")

    meta = workspace.update_meta(
        ws,
        cover=str(path.relative_to(ws)).replace("\\", "/"),
        cover_square=str(square.relative_to(ws)).replace("\\", "/"),
        **({"cover_kicker": kicker} if kicker else {}),
    )
    print(f"  已写入 meta.cover：{meta.get('cover')} / meta.cover_square：{meta.get('cover_square')}")


if __name__ == "__main__":
    main()
