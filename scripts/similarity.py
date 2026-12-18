#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一稿多平台相似度：母稿 article.md vs 派生稿（xhs-plan / 串推）。

派生稿是「一稿多发」的改写结果，不是复制粘贴。相似度用字符 2-gram Dice 系数，
默认上限 0.6：达到或超过就提示换角度、用自己的话重写。

    python scripts/similarity.py --dir <workspace>
    python scripts/similarity.py --dir <workspace> --limit 0.6 --json
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import console as console_mod  # noqa: E402
console_mod.setup()
from lib import repurpose_sim, workspace  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="一稿多平台相似度（母稿 vs 派生稿）")
    ap.add_argument("--dir", default=None, help="文章工作区目录（默认最新一篇）")
    ap.add_argument("--limit", type=float, default=repurpose_sim.SIMILARITY_LIMIT,
                    help=f"相似度上限（默认 {repurpose_sim.SIMILARITY_LIMIT}）")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    try:
        ws = workspace.resolve_workspace(args.dir)
    except FileNotFoundError as e:
        print(f"✗ {e}")
        raise SystemExit(1)

    if not (ws / "article.md").exists():
        print(f"✗ 缺少文章源文件：{ws / 'article.md'}")
        raise SystemExit(1)

    rows = repurpose_sim.score_documents(ws, limit=args.limit)
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    elif not rows:
        print("没有可对比的派生稿：assets/xhs-plan.json、assets/repurpose-thread.json、"
              "assets/repurpose-*.{json,md,txt} 都不存在")
    else:
        for row in rows:
            mark = "✗" if row["over_limit"] else "✓"
            print(f"{mark} {row['name']}：相似度 {row['similarity']:.3f}（上限 {args.limit:.2f}）")
            if row["longest_overlap"]:
                print(f"    最长重合：{row['longest_overlap']}")

    over = [r for r in rows if r["over_limit"]]
    if over:
        if not args.json:
            print("✗ 有派生稿与母稿太像：换角度、换案例，用自己的话重写（见 skills/repurpose-*）")
        raise SystemExit(1)
    if rows and not args.json:
        print("✓ 派生稿与母稿相似度达标")


if __name__ == "__main__":
    main()
