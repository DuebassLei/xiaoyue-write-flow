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
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import console as console_mod  # noqa: E402
console_mod.setup()
from lib import workspace, markdown, theme as theme_mod, research  # noqa: E402
from lib.inline_images import inline_images, export_wechat_images  # noqa: E402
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


PROMPT_SOURCES = [
    ("备选标题", "assets/title-candidates.md",
     "未生成：用 `python skills/title-craft/scripts/check_title.py --dir <workspace> --title … --save` 留档"),
    ("封面提示词", "assets/cover-prompt.md",
     "未生成：用 `python skills/handraw-cover/scripts/cover_prompt.py --dir <workspace>` 生成"),
    ("配图提示词", "assets/fig-plan.md",
     "未生成：用 `python skills/section-illustration/scripts/plan.py --dir <workspace>` 生成"),
]


def _demote_headings(text: str) -> str:
    """被汇总的物料自带 H1/H2 标题：去掉开头那个 H1（外层已有小节名），其余整体降一级。"""
    out = []
    in_code = False
    dropped_h1 = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
        elif not in_code and not dropped_h1 and re.match(r"^# ", line):
            dropped_h1 = True
            continue
        elif not in_code and re.match(r"^#{1,5} ", line):
            line = "#" + line
        out.append(line)
    return "\n".join(out).strip()


def _pack_prompts(ws: Path, dist: Path):
    """把备选标题、封面提示词、配图提示词汇总进最终产物 dist/prompts.md。

    这三样是文章的可复用物料：改标题、重出图时都要看。build 时一并归档，
    产物目录里就有，不用回 assets/ 里翻。
    """
    blocks = []
    found = 0
    for label, rel, missing in PROMPT_SOURCES:
        p = ws / rel
        if p.exists() and p.read_text(encoding="utf-8").strip():
            body = _demote_headings(p.read_text(encoding="utf-8").strip())
            found += 1
        else:
            body = missing
        blocks.append(f"## {label}\n\n来源：`{rel}`\n\n{body}\n")
    if not found:
        return None
    out = dist / "prompts.md"
    out.write_text(
        "# 物料留档：标题 / 封面提示词 / 配图提示词\n\n"
        f"> 由 build.py 从 `assets/` 汇总，随文章产物一起归档。\n\n" + "\n---\n\n".join(blocks),
        encoding="utf-8",
    )
    return out


def _write_sources(ws: Path, dist: Path):
    """生成 dist/sources.md（事实来源清单）。没有任何素材/事实文件时返回 None。"""
    has_input = (ws / "sources" / "facts.json").exists() or (ws / "sources" / "manifest.json").exists()
    if not has_input:
        return None
    out = dist / "sources.md"
    out.write_text(research.render_sources(ws), encoding="utf-8")
    return out


def _export_zip(ws: Path, dist: Path, platform: str):
    """导出 article.zip：article.md / article.html / image-prompts.md / sources.md / review.md / 配图。

    - article.html 取目标平台产物（公众号即 dist/wechat.html）
    - image-prompts.md 复用 dist/prompts.md（备选标题 / 封面提示词 / 配图提示词）
    - 配图按工作区相对路径打包，article.md 里的引用可直接对上
    """
    items: list[tuple[Path, str]] = []

    def add(path: Path, arc: str):
        if path.is_file():
            items.append((path, arc))

    add(ws / "article.md", "article.md")
    add(dist / f"{platform}.html", "article.html")
    add(dist / "preview.html", "preview.html")
    add(dist / "blocks.json", "blocks.json")
    add(dist / "prompts.md", "image-prompts.md")
    add(dist / "sources.md", "sources.md")
    add(ws / "review.md", "review.md")
    # 去 AI 味三层流程的产物（有则打包，没有不影响）
    add(ws / "assets" / "deai-tone" / "report.md", "deai-tone-report.md")
    add(ws / "assets" / "deai-tone" / "semantic-summary.md", "deai-tone-semantic-summary.md")
    for rel in ("assets/figs", "assets/sections", "assets/source"):
        folder = ws / rel
        if folder.is_dir():
            for p in sorted(folder.rglob("*")):
                if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"):
                    items.append((p, p.relative_to(ws).as_posix()))
    if not items:
        return None
    out = dist / "article.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for path, arc in items:
            zf.write(path, arc)
    return out


def main():
    ap = argparse.ArgumentParser(description="构建平台 HTML 与交互预览页")
    ap.add_argument("--dir", default=None, help="文章工作区目录（默认最新一篇）")
    ap.add_argument("--theme", default=None, help="覆盖排版主题 id")
    ap.add_argument("--platform", default=None, help="覆盖目标平台")
    ap.add_argument("--no-inline-images", action="store_true",
                    help="不把图片转成 data URI（默认内联，保证 file:// 可看图、复制排版带图）")
    ap.add_argument("--force", action="store_true", help="跳过工作流状态前置提示")
    args = ap.parse_args()

    try:
        ws = workspace.resolve_workspace(args.dir)
    except FileNotFoundError as e:
        print(f"✗ {e}")
        raise SystemExit(1)
    meta = workspace.load_meta(ws)
    # --platform/--theme 只是本次构建的一次性覆盖，不写回 meta，避免改变后续发布目标
    platform = args.platform or meta.get("platform") or "wechat"
    theme_id = args.theme or meta.get("theme") or theme_mod.default_theme_id()
    try:
        th = theme_mod.load_theme(theme_id)
    except (FileNotFoundError, ValueError) as e:
        print(f"✗ {e}")
        raise SystemExit(1)

    article = ws / "article.md"
    if not article.exists():
        print(f"✗ 缺少文章源文件：{article}\n  请先写作，或运行 python scripts/new_article.py --title \"...\"")
        raise SystemExit(1)
    from lib import state as state_mod
    state_mod.warn_unready(meta, ["draft_written"], "build", force=args.force)
    source_md = article.read_text(encoding="utf-8")
    blocks = markdown.parse(source_md)
    try:
        adapter = get_adapter(platform)
    except KeyError as e:
        print(f"✗ {e.args[0] if e.args else e}")
        raise SystemExit(1)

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
    wechat_images = []
    if platform == "wechat":
        wechat_images = export_wechat_images(ws, dist / "wechat-images")
    themes = theme_mod.list_themes()
    tpl_path = workspace.TEMPLATES_DIR / "preview_template.html"
    if not tpl_path.exists():
        print(f"✗ 缺少预览模板：{tpl_path}（安装不完整，请重新安装技能包）")
        raise SystemExit(1)
    tpl = tpl_path.read_text(encoding="utf-8")

    def j(obj):
        return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")

    title = markdown.extract_title(blocks, meta.get("title") or "未命名文章")
    markdown_js_path = workspace.ROOT / "site" / "assets" / "markdown.js"
    if not markdown_js_path.exists():
        print(f"✗ 缺少预览脚本：{markdown_js_path}（安装不完整，请重新安装技能包）")
        raise SystemExit(1)
    markdown_js = markdown_js_path.read_text(encoding="utf-8")
    values = {
        "TITLE": j(title), "THEMES": j(themes), "BLOCKS": j(preview_blocks),
        "DEFAULT_THEME": j(theme_id), "PLATFORM": j(platform),
        "MARKDOWN": j(source_md), "MARKDOWN_JS": markdown_js,
        "WECHAT_IMAGES": j(wechat_images),
    }
    preview = re.sub(r"__XY_([A-Z_]+)__", lambda m: values[m[1]], tpl)
    (dist / "preview.html").write_text(preview, encoding="utf-8")

    status = "draft_pushed" if meta.get("draft_media_id") else "preview"
    # 只同步标题与状态；本次 --theme/--platform 覆盖不落盘
    workspace.update_meta(ws, title=title, status=status)
    workspace.update_meta(ws, **state_mod.reach(workspace.load_meta(ws), "built"))

    prompts = _pack_prompts(ws, dist)
    sources = _write_sources(ws, dist)
    bundle = _export_zip(ws, dist, platform)

    print(f"✓ 构建完成：{ws}")
    for name, desc in (assets or {}).items():
        print(f"  · 平台产物：{dist / name}   （{desc}）")
    print(f"  · 预览页面：{dist / 'preview.html'}   （用浏览器打开）")
    print(f"  · 内容结构：{dist / 'blocks.json'}")
    if prompts:
        print(f"  · 物料留档：{prompts}   （备选标题 / 封面提示词 / 配图提示词）")
    else:
        print("  · 物料留档：无（先跑 make_assets.py --mode ai 与 check_title.py --save）")
    if sources:
        print(f"  · 来源清单：{sources}   （事实原文 / 出处 / 核验依据 / 查询日期）")
    if bundle:
        print(f"  · 打包下载：{bundle}   （article.md / article.html / image-prompts.md / sources.md / review.md / 配图；有去 AI 味对比报告时附 deai-tone-report.md / deai-tone-semantic-summary.md）")
    print(f"  当前主题：{theme_id} / 平台：{platform}")


if __name__ == "__main__":
    main()
