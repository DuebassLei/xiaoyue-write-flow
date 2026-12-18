#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""小红书图文卡片：校验 assets/xhs-plan.json → 渲染 dist/xhs/ 的 1080×1440 HTML 卡片。

方案（xhs-plan.json）由 skills/repurpose-xhs/SKILL.md 产出；没有方案时可先 --init
从 article.md 生成一份初稿再改。

    python scripts/xhs_cards.py --dir <workspace> --init            # 生成方案初稿
    python scripts/xhs_cards.py --dir <workspace>                   # 渲染卡片（主题自动匹配）
    python scripts/xhs_cards.py --dir <workspace> --theme techbrief --png  # 指定主题 + 截图 PNG
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import console as console_mod  # noqa: E402
console_mod.setup()
from lib import markdown, repurpose_sim, workspace, xhs_cards  # noqa: E402


def _init_plan(ws: Path, force: bool) -> int:
    """从 article.md 的 blocks 生成 assets/xhs-plan.json 初稿（需按 repurpose-xhs 再编辑）。"""
    path = ws / xhs_cards.PLAN_REL
    if path.exists() and not force:
        print(f"✗ 方案已存在：{path}（要覆盖请加 --force）")
        return 1
    article = ws / "article.md"
    if not article.exists():
        print(f"✗ 缺少文章源文件：{article}")
        return 1
    blocks = markdown.parse(article.read_text(encoding="utf-8"))
    plan = xhs_cards.plan_from_blocks(blocks)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✓ 已生成方案初稿：{path}")
    print("  按 skills/repurpose-xhs/SKILL.md 改写后再运行本脚本渲染卡片")
    return 0


def _load_plan(ws: Path):
    path = ws / xhs_cards.PLAN_REL
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser(description="小红书图文卡片（xhs-plan.json → 1080×1440 HTML）")
    ap.add_argument("--dir", default=None, help="文章工作区目录（默认最新一篇）")
    ap.add_argument("--theme", default="auto",
                    help=f"卡片主题：auto|{'|'.join(xhs_cards.THEMES)}（默认 auto 按 artDirection.genre 匹配）")
    ap.add_argument("--init", action="store_true",
                    help="从 article.md 生成 assets/xhs-plan.json 初稿")
    ap.add_argument("--force", action="store_true", help="配合 --init：覆盖已有方案")
    ap.add_argument("--png", action="store_true", help="用 Playwright 把卡片截成 PNG（可选依赖）")
    ap.add_argument("--scale", type=int, default=2, help="PNG 设备像素比（默认 2）")
    args = ap.parse_args()

    try:
        ws = workspace.resolve_workspace(args.dir)
    except FileNotFoundError as e:
        print(f"✗ {e}")
        raise SystemExit(1)

    if args.init:
        raise SystemExit(_init_plan(ws, args.force))

    plan = _load_plan(ws)
    if plan is None:
        print(f"✗ 缺少 {xhs_cards.PLAN_REL}：先按 skills/repurpose-xhs/SKILL.md 写方案，"
              f"或 --init 生成初稿")
        raise SystemExit(1)

    findings = xhs_cards.check_plan(plan)
    for level, code, msg in findings:
        print(f"[{level}] {code}: {msg}")
    if any(level == "error" for level, _, _ in findings):
        print("✗ 方案有 error，先改 assets/xhs-plan.json 再渲染")
        raise SystemExit(1)

    if args.theme != "auto" and args.theme not in xhs_cards.THEMES:
        print(f"⚠ 未知主题 {args.theme}，已回退 editorial；可选：{', '.join(xhs_cards.THEMES)}")
    theme_key = xhs_cards.resolve_theme(plan, args.theme)
    res = xhs_cards.write_cards(ws, plan, theme_key)
    print(f"✓ 已生成 {len(res['files'])} 张小红书卡片"
          f"（{xhs_cards.THEMES[theme_key]['label']} / {theme_key}）：{res['dir']}")
    print(f"  审阅页：{res['overview']}")
    print(f"  清单：{res['dir'] / 'manifest.json'}")

    for row in repurpose_sim.score_documents(ws):
        if row["name"] != "小红书图文方案":
            continue
        if row["over_limit"]:
            print(f"! 与原文相似度 {row['similarity']:.0%}（≥ {repurpose_sim.SIMILARITY_LIMIT:.0%} 上限）："
                  f"按 skills/repurpose-xhs/SKILL.md 用自己的话重写，别照搬原句")
        else:
            print(f"· 与原文相似度 {row['similarity']:.0%}（< {repurpose_sim.SIMILARITY_LIMIT:.0%} 上限）")

    if args.png:
        try:
            pngs = xhs_cards.export_png(res["dir"], scale=args.scale)
            print(f"✓ 已导出 {len(pngs)} 张 PNG（DPR={args.scale}）")
        except ImportError:
            print("⚠ 未安装 Playwright，跳过 PNG 导出（HTML 卡片不受影响）")
        except Exception as exc:  # 截图失败不影响 HTML 产物
            print(f"⚠ PNG 导出失败：{exc}")


if __name__ == "__main__":
    main()
