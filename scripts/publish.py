#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""发布文章到目标平台（当前：微信公众号草稿箱）。

推送前会先跑一次质检：存在 error 则拒绝发布，除非显式 --force。
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import workspace, markdown, validators, style as style_mod  # noqa: E402
from lib.platforms import get_adapter, list_platforms  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="发布到平台（默认微信草稿箱）")
    ap.add_argument("--dir", default=None, help="文章工作区目录（默认最新一篇）")
    ap.add_argument("--platform", default=None, help="目标平台")
    ap.add_argument("--digest", default="", help="摘要（留空自动取首段）")
    ap.add_argument("--cover", default="", help="封面图路径（默认自动生成 assets/cover.png）")
    ap.add_argument("--appid", default=None)
    ap.add_argument("--appsecret", default=None)
    ap.add_argument("--no-comment", action="store_true", help="关闭留言")
    ap.add_argument("--force", action="store_true", help="质检有 error 时仍强制推送")
    ap.add_argument("--new-draft", action="store_true", help="即使已有草稿，也另建一份")
    args = ap.parse_args()

    try:
        ws = workspace.resolve_workspace(args.dir)
    except FileNotFoundError as e:
        print(f"✗ {e}")
        raise SystemExit(1)
    meta = workspace.load_meta(ws)
    platform = args.platform or meta.get("platform") or "wechat"
    try:
        adapter = get_adapter(platform)
    except KeyError as e:
        print(f"✗ {e.args[0] if e.args else e}")
        raise SystemExit(1)
    article = ws / "article.md"
    if not article.exists():
        print(f"✗ 缺少文章源文件：{article}\n  请先写作，或运行 python scripts/new_article.py --title \"...\"")
        raise SystemExit(1)

    if not adapter.publish_ready:
        print(f"[{adapter.display_name}] 通道为预留状态，尚未实现发布能力。")
        print("已可先构建该平台草稿：python scripts/build.py --platform", platform)
        sys.exit(2)

    # 发布门禁：error 阻断，warn/info 放行
    blocks = markdown.parse(article.read_text(encoding="utf-8"))
    try:
        style = style_mod.resolve(meta.get("style"))
    except FileNotFoundError:
        style = style_mod.resolve()
    findings = validators.validate(blocks, platform=platform, style=style, workspace=ws)
    has_errors = not validators.passed(findings)
    forced = has_errors and args.force
    if has_errors:
        print("✗ 质检未通过：")
        for level, _code, msg in findings:
            if level == "error":
                print(f"  · {msg}")
        if not args.force:
            print("  修复后重试，或加 --force 跳过质检")
            sys.exit(1)
        print("  （已指定 --force，继续发布）")

    print(f"→ 目标平台：{adapter.display_name}（{platform}）")
    try:
        result = adapter.publish(
            ws, meta,
            appid=args.appid, appsecret=args.appsecret,
            digest=args.digest, cover=args.cover,
            open_comment=not args.no_comment, new_draft=args.new_draft,
        )
    except NotImplementedError as e:
        print(f"✗ {e}")
        sys.exit(2)
    except ValueError as e:
        print(f"✗ 发布前检查未通过：{e}")
        sys.exit(1)
    except Exception as e:  # noqa: BLE001
        print(f"✗ 发布失败：{e}")
        print("  提示：常见原因——appid/appsecret 未配置、或公网 IP 未加入白名单（40164）。")
        sys.exit(1)

    workspace.update_meta(
        ws, status="draft_pushed", title=result["title"],
        draft_media_id=result["media_id"],
        draft_pushed_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        draft_push_forced=forced,
    )
    action = "已更新草稿" if result["action"] == "updated" else "已新建草稿"
    force_note = "（强制推送）" if forced else ""
    print(f"✓ {action}{force_note}，不会自动群发。media_id={result['media_id']}")
    print(f"  标题：{result.get('title')}  正文长度：{result.get('chars')}")
    print("  请到公众号后台/订阅号助手预览确认后手动发布。")



if __name__ == "__main__":
    main()
