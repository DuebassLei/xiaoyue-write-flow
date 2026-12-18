#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""新建一篇文章工作区：按『时间戳-标题』建立独立目录，隔离素材与产物。"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import console as console_mod  # noqa: E402
console_mod.setup()
from lib import workspace, theme as theme_mod, style as style_mod  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="新建文章工作区")
    ap.add_argument("--title", required=True, help="文章标题")
    ap.add_argument("--platform", default="wechat", choices=["wechat", "xiaohongshu"], help="目标平台")
    ap.add_argument("--theme", default=None, help="排版主题 id（默认取主题清单首个）")
    ap.add_argument("--style", default=None, help="写作风格 id（默认取风格清单 default）")
    ap.add_argument("--content-file", default=None, help="可选：用已有 Markdown 内容初始化 article.md")
    args = ap.parse_args()

    theme_id = args.theme or theme_mod.default_theme_id()
    style_id = args.style or style_mod.default_style_id()
    try:
        style_mod.load_style(style_id)
    except FileNotFoundError:
        fallback = style_mod.default_style_id()
        print(f"[警告] 风格 {style_id} 不存在，回退默认风格 {fallback}")
        style_id = fallback
    ws = workspace.create_workspace(args.title, platform=args.platform, theme=theme_id, style=style_id)
    from lib import state as state_mod
    workspace.update_meta(ws, **state_mod.advance(workspace.load_meta(ws), "created"))

    if args.content_file:
        src = Path(args.content_file)
        if not src.exists():
            print(f"[警告] 内容文件不存在：{src}")
        else:
            (ws / "article.md").write_text(src.read_text(encoding="utf-8"), encoding="utf-8")

    print(f"✓ 已创建文章工作区：{ws}")
    print(f"  平台：{args.platform} / 主题：{theme_id} / 风格：{style_id}")
    print(f"  ├─ article.md   （在此写作，支持 #/##/###、> 引用、列表、![图](assets/x.jpg \"题注\")）")
    print(f"  ├─ assets/      （把配图放这里，正文用相对路径引用）")
    print(f"  └─ dist/        （构建产物：预览页 / 平台 HTML 将生成于此）")
    print()
    print("下一步：")
    print(f"  1) 编辑 {ws / 'article.md'}")
    print(f"  2) 构建预览：python scripts/build.py --dir \"{ws}\"")
    print(f"  3) 生成推送审阅：python scripts/publish.py --dir \"{ws}\" --cover assets/cover.png")
    print("     查看 dist/publish-review.html 后，用 --confirm <revision> 推送同一版本")


if __name__ == "__main__":
    main()
