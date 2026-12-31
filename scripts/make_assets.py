#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成封面与章节配图：两条路径，默认走纯代码。

  默认 --mode code：不调用生图模型，纯代码绘制
      封面 make_cover.py → assets/cover.png
      章节配图 illustrate.py → assets/sections/sNN.png（蓝图线稿插画 + ≤3 条短要点）

  --mode ai：用生图模型按提示词出图，全篇共用统一风格锁
      封面提示词 → assets/cover-prompt.md
      章节插画计划 → assets/fig-plan.md（统一风格锁 + 无字提示词，默认 text_mode=overlay）
      按提示词出无字插画存为 assets/figs/sNN-raw.png 后，运行
      skills/section-illustration/scripts/apply.py 本地叠字（中文由本地绘制，不会乱码）并插入正文
      可选：显式 plan.py --text-mode inline 让生图模型连文字一起生成 → apply.py --no-annotate

模式会记入 meta.json 的 asset_mode，下次省略 --mode 时沿用；都没写过时默认 code。
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from lib import console as console_mod  # noqa: E402
console_mod.setup()
from lib import workspace  # noqa: E402

PLAN_SCRIPT = ROOT.parent / "skills" / "section-illustration" / "scripts" / "plan.py"
COVER_PROMPT_SCRIPT = ROOT.parent / "skills" / "handraw-cover" / "scripts" / "cover_prompt.py"


def _run(script: Path, args):
    subprocess.run([sys.executable, str(script), *args], check=True)


def resolve_mode(cli_mode, meta):
    """优先级：命令行 --mode > meta.asset_mode > 默认 code。"""
    return cli_mode or (meta or {}).get("asset_mode") or "code"


def main():
    ap = argparse.ArgumentParser(description="生成封面与章节配图（两条路径）")
    ap.add_argument("--dir", default=None, help="文章工作区（默认最新一篇）")
    ap.add_argument("--mode", choices=["code", "ai"], default=None,
                    help="配图路径：code=纯代码绘制（默认，不调用生图模型）；ai=生图模型按提示词出图")
    ap.add_argument("--force-cover", action="store_true", help="覆盖已有封面")
    ap.add_argument("--placeholder-sections", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--force-sections", action="store_true",
                    help="配合 --mode code 重建代码配图（仅覆盖本脚本生成的 assets/sections/，人工配图保留）")
    ap.add_argument("--no-cover", action="store_true", help="跳过封面")
    ap.add_argument("--no-sections", action="store_true", help="跳过章节配图")
    ap.add_argument("--force", action="store_true", help="跳过工作流状态前置提示")
    args = ap.parse_args()

    try:
        ws = workspace.resolve_workspace(args.dir)
    except FileNotFoundError as e:
        print(f"✗ {e}")
        raise SystemExit(1)
    if not (ws / "article.md").exists():
        print(f"✗ 缺少文章源文件：{ws / 'article.md'}")
        raise SystemExit(1)
    ws_arg = str(ws.resolve())
    meta = workspace.load_meta(ws)

    from lib import state as state_mod
    state_mod.warn_unready(meta, ["draft_written"], "make_assets", force=args.force)
    mode = resolve_mode(args.mode, meta)
    if args.placeholder_sections:  # 兼容旧参数：等价于 --mode code
        mode = "code"
    if meta.get("asset_mode") != mode:
        workspace.update_meta(ws, asset_mode=mode)
    mode_label = "纯代码绘制，不调用生图模型" if mode == "code" else "生图模型按提示词出图，全篇统一风格锁"
    print(f"· 配图路径：{mode}（{mode_label}）")
    source_dir = ws / "assets" / "source"
    source_images = sorted(p for p in source_dir.glob("*") if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif"}) if source_dir.is_dir() else []
    if source_images:
        print(f"· 已有素材图 {len(source_images)} 张（assets/source/）：优先直接引用，下面只补缺图")
        print("  封面可从素材图裁切为 assets/cover.png；章节图用 ![说明](assets/source/文件名 \"来源\")")

    cover = ws / "assets" / "cover.png"

    if mode == "code":
        if not args.no_cover:
            if cover.exists() and not args.force_cover:
                print(f"· 封面已存在，跳过：{cover}（--force-cover 可重建）")
            else:
                _run(ROOT / "make_cover.py", ["--dir", ws_arg])
        if not args.no_sections:
            extra = ["--force"] if args.force_sections else []
            _run(ROOT / "illustrate.py", ["--dir", ws_arg, *extra])
            plan_path = ws / "assets" / "figure-review" / "plan.json"
            if plan_path.exists():
                import json
                try:
                    revision = json.loads(plan_path.read_text(encoding="utf-8")).get("revision", "")
                except (OSError, ValueError):
                    revision = ""
                print("  → 配图方案已生成，尚未改写 article.md；审阅 assets/figure-review/review.html")
                if revision:
                    print(f"    确认后应用：python scripts/illustrate.py --dir \"{ws}\" --apply {revision}")
    else:  # ai
        if not args.no_cover:
            _run(COVER_PROMPT_SCRIPT, ["--dir", ws_arg])
            print("  → 按 assets/cover-prompt.md 用生图模型出图，存为 assets/cover.png")
        if not args.no_sections:
            _run(PLAN_SCRIPT, ["--dir", ws_arg])
            print("  → 仅生成提示词计划（尚未出图、尚未插入正文）。按 assets/fig-plan.md 逐节出无字插画"
                  "（默认 text_mode=overlay），存为 assets/figs/sNN-raw.png，"
                  "再运行 skills/section-illustration/scripts/apply.py 本地叠字并插入正文（写入前备份原稿）")
            print("    （可选：显式 plan.py --text-mode inline 让模型连文字一起生成 → apply.py --no-annotate）")

    # 素材计划/成品已产出 → 工作流标记 assets_planned（只向前，不回退）
    if not (args.no_cover and args.no_sections):
        workspace.update_meta(ws, **state_mod.reach(workspace.load_meta(ws), "assets_planned"))


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        script = Path(exc.cmd[1]).name if len(exc.cmd) > 1 else "子步骤"
        print(f"✗ {script} 失败（退出码 {exc.returncode}），详见上方输出")
        raise SystemExit(1)
