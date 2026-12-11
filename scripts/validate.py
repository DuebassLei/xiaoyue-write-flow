#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""质检文章：标题/字数/违禁词/AI 腔/图片/段落等结构化检查。"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import workspace, markdown, validators, style as style_mod  # noqa: E402

_SYMBOL = {"error": "✗", "warn": "!", "info": "·"}


def main():
    ap = argparse.ArgumentParser(description="文章质检")
    ap.add_argument("--dir", default=None, help="文章工作区目录（默认最新一篇）")
    ap.add_argument("--platform", default=None, help="目标平台")
    ap.add_argument("--style", default=None, help="写作风格 id（默认取文章 meta，缺省用默认风格）")
    args = ap.parse_args()

    ws = workspace.resolve_workspace(args.dir)
    meta = workspace.load_meta(ws)
    platform = args.platform or meta.get("platform") or "wechat"
    try:
        style = style_mod.resolve(args.style or meta.get("style"))
    except FileNotFoundError as e:
        print(f"[警告] {e}，改用默认风格")
        style = style_mod.resolve()
    blocks = markdown.parse((ws / "article.md").read_text(encoding="utf-8"))
    findings = validators.validate(blocks, platform=platform, style=style)
    stats = validators.summarize(findings)

    style_label = style.get("label") or style.get("id")
    print(f"质检：{ws.name}  （平台：{platform} / 风格：{style_label}）")
    print("-" * 52)
    for level, code, msg in findings:
        print(f"  {_SYMBOL.get(level, '·')} [{level}] {msg}")
    print("-" * 52)
    ok = validators.passed(findings)
    print(f"结果：{'通过（无阻断项）' if ok else '存在阻断项，请先修复'}  "
          f"| error={stats['error']} warn={stats['warn']} info={stats['info']}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
