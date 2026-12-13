#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成封面与章节插画计划。

默认：封面（已存在不覆盖）+ assets/fig-plan.md 章节插画计划。
按计划用 AI 生成无字插画后，再用 skills/section-illustration/scripts/annotate.py 叠字。
没有生图能力时，用 --placeholder-sections 生成离线文字卡兜底。
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from lib import workspace  # noqa: E402

PLAN_SCRIPT = ROOT.parent / "skills" / "section-illustration" / "scripts" / "plan.py"


def _run(script: Path, args):
    subprocess.run([sys.executable, str(script), *args], check=True)


def main():
    ap = argparse.ArgumentParser(description="生成封面与章节插画计划")
    ap.add_argument("--dir", default=None, help="文章工作区（默认最新一篇）")
    ap.add_argument("--force-cover", action="store_true", help="覆盖已有封面")
    ap.add_argument("--placeholder-sections", action="store_true", help="改用离线文字卡（illustrate.py）")
    ap.add_argument("--force-sections", action="store_true", help="配合 --placeholder-sections 重建文字卡")
    ap.add_argument("--no-cover", action="store_true", help="跳过封面")
    ap.add_argument("--no-sections", action="store_true", help="跳过章节插画计划")
    args = ap.parse_args()

    ws = workspace.resolve_workspace(args.dir)
    ws_arg = str(ws.resolve())
    cover = ws / "assets" / "cover.png"

    if not args.no_cover:
        if cover.exists() and not args.force_cover:
            print(f"· 封面已存在，跳过：{cover}（--force-cover 可重建）")
        else:
            _run(ROOT / "make_cover.py", ["--dir", ws_arg])

    if not args.no_sections:
        if args.placeholder_sections:
            extra = ["--force"] if args.force_sections else []
            _run(ROOT / "illustrate.py", ["--dir", ws_arg, *extra])
        else:
            _run(PLAN_SCRIPT, ["--dir", ws_arg])


if __name__ == "__main__":
    main()
