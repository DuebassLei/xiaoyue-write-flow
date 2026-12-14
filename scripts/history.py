#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""列出历史文章及其状态（草稿/预览/已推送）。"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import workspace  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="查看历史文章")
    ap.add_argument("--limit", type=int, default=20, help="最多显示条数")
    args = ap.parse_args()

    root = workspace.WORKSPACE_DIR
    if not root.exists():
        print("还没有文章工作区")
        return

    rows = []
    for d in sorted(root.iterdir(), reverse=True):
        meta_path = d / "meta.json"
        if not d.is_dir() or not meta_path.exists():
            continue
        meta = workspace.read_json(meta_path, default={}) or {}
        rows.append({
            "dir": d.name,
            "title": meta.get("title", ""),
            "platform": meta.get("platform", ""),
            "theme": meta.get("theme", ""),
            "style": meta.get("style", "-"),
            "status": "draft_pushed" if meta.get("draft_media_id") else meta.get("status", ""),
            "time": meta.get("draft_pushed_at") or meta.get("published_at", ""),
            "forced": meta.get("draft_push_forced", False),
        })
        if len(rows) >= args.limit:
            break

    if not rows:
        print("还没有文章工作区")
        return

    print(f"{'时间':<20}{'状态':<14}{'平台':<8}{'风格':<16}{'标题'}")
    print("-" * 92)
    for r in rows:
        stamp = r["time"] or r["dir"][:13]
        title = r["title"] if len(r["title"]) <= 24 else r["title"][:23] + "…"
        forced = " [强制推送]" if r["forced"] else ""
        print(f"{stamp:<20}{r['status']:<14}{r['platform']:<8}{r['style']:<16}{title}{forced}")
    print("-" * 92)
    print(f"共 {len(rows)} 篇（按目录时间倒序）")


if __name__ == "__main__":
    main()
