#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""构建产物：生成平台格式 HTML + 可交互预览页（多主题实时切换 + 复制排版/复制 Markdown）。

产物写入 <workspace>/dist/：
    <platform>.html   目标平台格式（全内联样式，可直接粘贴）
    preview.html      交互预览页（浏览器打开，切换主题、明暗、复制）
    blocks.json       解析后的结构化内容（供二次加工/多平台复用）
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import workspace, markdown, theme as theme_mod  # noqa: E402
from lib.inline_images import inline_images  # noqa: E402
from lib.platforms import get_adapter  # noqa: E402


def _rewrite_img_prefix(blocks, prefix):
    """预览页位于 dist/ 子目录，把相对图片路径前置 ../ 保证可显示。"""
    out = []
    for b in blocks:
        if b["type"] == "img":
            src = b["src"]
            if not (src.startswith("http://") or src.startswith("https://") or src.startswith("data:")):
                src = prefix + src
            out.append({**b, "src": src})
        else:
            out.append(b)
    return out


def main():
    ap = argparse.ArgumentParser(description="构建平台 HTML 与交互预览页")
    ap.add_argument("--dir", default=None, help="文章工作区目录（默认最新一篇）")
    ap.add_argument("--theme", default=None, help="覆盖排版主题 id")
    ap.add_argument("--platform", default=None, help="覆盖目标平台")
    ap.add_argument("--no-inline-images", action="store_true",
                    help="不把图片转成 data URI（默认内联，保证 file:// 可看图、复制排版带图）")
    args = ap.parse_args()

    ws = workspace.resolve_workspace(args.dir)
    meta = workspace.load_meta(ws)
    platform = args.platform or meta.get("platform") or "wechat"
    theme_id = args.theme or meta.get("theme") or theme_mod.default_theme_id()
    th = theme_mod.load_theme(theme_id)

    source_md = (ws / "article.md").read_text(encoding="utf-8")
    blocks = markdown.parse(source_md)
    adapter = get_adapter(platform)

    dist = ws / "dist"
    dist.mkdir(exist_ok=True)

    # 1) 平台产物（由适配器自行决定文件类型：公众号 html / 小红书 txt 等）
    assets = adapter.build_assets(ws, th, inline=not args.no_inline_images)

    # 2) blocks.json（保留源路径，供二次加工）
    (dist / "blocks.json").write_text(
        json.dumps(blocks, ensure_ascii=False, indent=2), encoding="utf-8")

    # 3) 交互预览页：图片默认内联成 data URI，
    #    这样 file:// 直接打开也能看图，复制排版时图片跟着内容一起过去
    if args.no_inline_images:
        preview_blocks = _rewrite_img_prefix(blocks, "../")
    else:
        preview_blocks = inline_images(blocks, ws)
    themes = theme_mod.list_themes()
    tpl_path = workspace.TEMPLATES_DIR / "preview_template.html"
    if not tpl_path.exists():
        raise FileNotFoundError(f"缺少预览模板：{tpl_path}")
    tpl = tpl_path.read_text(encoding="utf-8")

    def j(obj):
        return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")

    title = markdown.extract_title(blocks, meta.get("title") or "未命名文章")
    markdown_js = (workspace.ROOT / "site" / "assets" / "markdown.js").read_text(encoding="utf-8")
    values = {
        "TITLE": j(title), "THEMES": j(themes), "BLOCKS": j(preview_blocks),
        "DEFAULT_THEME": j(theme_id), "PLATFORM": j(platform),
        "MARKDOWN": j(source_md), "MARKDOWN_JS": markdown_js,
    }
    preview = re.sub(r"__XY_([A-Z_]+)__", lambda m: values[m[1]], tpl)
    (dist / "preview.html").write_text(preview, encoding="utf-8")

    status = "draft_pushed" if meta.get("draft_media_id") else "preview"
    workspace.update_meta(ws, title=title, theme=theme_id, platform=platform, status=status)

    print(f"✓ 构建完成：{ws}")
    for name, desc in (assets or {}).items():
        print(f"  · 平台产物：{dist / name}   （{desc}）")
    print(f"  · 预览页面：{dist / 'preview.html'}   （用浏览器打开）")
    print(f"  · 内容结构：{dist / 'blocks.json'}")
    print(f"  当前主题：{theme_id} / 平台：{platform}")


if __name__ == "__main__":
    main()
