#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""热点选题：多平台热榜 → 关键词过滤 + 跨平台合并 + 历史撞题 → 候选列表 / 直接入库。

依赖 DailyHotApi（https://github.com/imsyy/DailyHotApi）。公共实例不可用时，
自建一个（Vercel/Docker 均可），在 config.json 的 hot_topics.base_url 填地址即可。
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import console as console_mod  # noqa: E402
console_mod.setup()
from lib import hot, workspace  # noqa: E402

SHOW_DEFAULT = 20


def load_history():
    root = workspace.WORKSPACE_DIR
    if not root.is_dir():
        return []
    titles = []
    for meta_path in sorted(root.glob("*/meta.json")):
        meta = workspace.read_json(meta_path, default={}) or {}
        title = str(meta.get("title") or "").strip()
        if title:
            titles.append(title)
    return titles


def display(candidates, show):
    print(f"热点候选 {len(candidates[:show])}/{len(candidates)}"
          f"（多平台同现优先，其次热度）")
    for i, c in enumerate(candidates[:show], 1):
        line = f"{i:>2}. [{'×'.join(c['platforms'])}] {c['title']}"
        if c["heat"]:
            line += f"　热 {c['heat']:,}"
        if c.get("keyword_hits"):
            line += f"　关键词:{','.join(c['keyword_hits'])}"
        for sim, t in c.get("collisions") or []:
            line += f"　⚠ 撞题《{t}》{sim:.0%}"
        print(line)


def run_intake(argv):
    import intake
    sys.argv = ["intake.py"] + argv
    intake.main()


def main():
    ap = argparse.ArgumentParser(description="热点选题：热榜聚合 → 过滤/撞题 → 候选/入库")
    ap.add_argument("--platforms", help="逗号分隔的 DailyHotApi 源 id（默认取配置）")
    ap.add_argument("--keywords", help="逗号分隔关键词；配置为空时默认不过滤")
    ap.add_argument("--base-url", help="DailyHotApi 地址（默认公共实例，可自建后覆盖）")
    ap.add_argument("--limit", type=int, default=30, help="每平台最多参与合并的条数")
    ap.add_argument("--show", type=int, default=SHOW_DEFAULT, help="最多展示条数")
    ap.add_argument("--json", action="store_true", help="输出 JSON（便于脚本/智能体消费）")
    ap.add_argument("--offline", action="store_true", help="不联网，只用本地缓存 .cache/hot_topics.json")
    ap.add_argument("--pick", type=int, metavar="N", help="把第 N 条候选送入 intake.py 入库")
    ap.add_argument("--dir", help="--pick 时写入已有工作区（默认新建）")
    args = ap.parse_args()

    cfg = hot.load_config()
    base_url = args.base_url or cfg.get("base_url") or hot.DEFAULT_BASE_URL
    platforms = (args.platforms.split(",") if args.platforms
                 else cfg.get("platforms") or hot.DEFAULT_PLATFORMS)
    keywords = (args.keywords.split(",") if args.keywords
                else cfg.get("keywords") or [])
    platforms = [p.strip() for p in platforms if p.strip()]

    candidates = hot.collect(base_url, platforms, keywords, limit=args.limit,
                             history=load_history(), offline=args.offline)
    if args.json:
        for c in candidates[:args.show]:
            c["collisions"] = [{"similarity": round(sim, 2), "title": t}
                               for sim, t in c.get("collisions") or []]
        print(json.dumps(candidates[:args.show], ensure_ascii=False, indent=2))
        return

    if not candidates:
        print("! 没有拉到任何热点：检查网络，或在 config.json 的 hot_topics.base_url 配置自建实例"
              "（拉取成功一次后会自动缓存，网络不可用时可加 --offline 用缓存）")
        raise SystemExit(1)

    display(candidates, args.show)
    print("\n下一步：")
    print("  python scripts/hot_topics.py --pick <序号>   # 直接入库生成 brief.md")
    print("  或 python scripts/intake.py --topic \"<标题>\"")
    if args.pick is not None:
        shown = min(len(candidates), args.show)
        if args.pick < 1:
            raise SystemExit(f"! 序号从 1 开始，收到 --pick {args.pick}")
        if args.pick > shown:
            raise SystemExit(f"! 序号超出范围：1–{shown}（当前展示 {shown} 条，可用 --show 调整）")
        index = args.pick - 1
        title = candidates[index]["title"]
        print(f"\n入库：{title}")
        argv = ["--topic", title]
        if args.dir:
            argv += ["--dir", args.dir]
        run_intake(argv)


if __name__ == "__main__":
    main()
