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
    ap.add_argument("--force", action="store_true", help="质检有 error 时仍强制发布")
    args = ap.parse_args()

    ws = workspace.resolve_workspace(args.dir)
    meta = workspace.load_meta(ws)
    platform = args.platform or meta.get("platform") or "wechat"
    adapter = get_adapter(platform)

    if not adapter.publish_ready:
        print(f"[{adapter.display_name}] 通道为预留状态，尚未实现发布能力。")
        print("已可先构建该平台草稿：python scripts/build.py --platform", platform)
        sys.exit(2)

    # 发布门禁：error 阻断，warn/info 放行
    blocks = markdown.parse((ws / "article.md").read_text(encoding="utf-8"))
    try:
        style = style_mod.resolve(meta.get("style"))
    except FileNotFoundError:
        style = style_mod.resolve()
    findings = validators.validate(blocks, platform=platform, style=style)
    if not validators.passed(findings):
        print("✗ 质检未通过，已阻止发布：")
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
            open_comment=not args.no_comment,
        )
    except NotImplementedError as e:
        print(f"✗ {e}")
        sys.exit(2)
    except Exception as e:  # noqa: BLE001
        print(f"✗ 发布失败：{e}")
        print("  提示：常见原因——appid/appsecret 未配置、或公网 IP 未加入白名单（40164）。")
        sys.exit(1)

    workspace.update_meta(
        ws, status="published",
        draft_media_id=result.get("media_id"),
        published_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )
    print(f"✓ 已推送到草稿箱（不会自动群发）。media_id={result.get('media_id')}")
    print(f"  标题：{result.get('title')}  正文长度：{result.get('chars')}")
    print("  请到公众号后台/订阅号助手预览确认后手动发布。")



if __name__ == "__main__":
    main()
