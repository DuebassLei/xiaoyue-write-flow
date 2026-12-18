#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""监听 article.md：一保存就自动质检 + 构建，省掉手动跑两条命令。"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import console as console_mod  # noqa: E402
console_mod.setup()
from lib import workspace  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent


def _run(script, ws):
    cmd = [sys.executable, str(SCRIPTS / script), "--dir", str(ws)]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env)


def main():
    ap = argparse.ArgumentParser(description="监听文章变化并自动质检/构建")
    ap.add_argument("--dir", default=None, help="文章工作区目录（默认最新一篇）")
    ap.add_argument("--interval", type=float, default=1.2, help="轮询间隔秒数")
    args = ap.parse_args()

    ws = workspace.resolve_workspace(args.dir)
    article = ws / "article.md"
    print(f"监听：{article}")
    print("修改并保存后自动质检 + 构建，Ctrl+C 退出\n")

    last = None
    try:
        while True:
            try:
                mtime = article.stat().st_mtime
            except FileNotFoundError:
                time.sleep(args.interval)
                continue
            if mtime != last:
                last = mtime
                stamp = time.strftime("%H:%M:%S")
                res = _run("validate.py", ws)
                lines = res.stdout.splitlines()
                summary = [x for x in lines if x.startswith("结果：") or "[error]" in x]
                print(f"[{stamp}] 质检 {'通过' if res.returncode == 0 else '未通过'}")
                for x in summary[-6:]:
                    print("  " + x.strip())
                if res.returncode == 0:
                    b = _run("build.py", ws)
                    print("  " + ("构建完成 → dist/preview.html" if b.returncode == 0
                                  else "构建失败，详见 build.py 输出"))
                else:
                    print("  存在阻断项，跳过构建")
                print()
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\n已停止监听")


if __name__ == "__main__":
    main()
