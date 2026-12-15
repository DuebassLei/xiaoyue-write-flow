#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""串推 / 小红书派生素材包：把 article.md 的块编号成 b_1…b_N，给「一稿多发」引用 source。

用法：
    python skills/repurpose-thread/scripts/thread_pack.py --dir <workspace>
    python ... --dir <workspace> --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from lib import markdown as mdlib  # noqa: E402
from lib import workspace as workspace_mod  # noqa: E402


def _runs_text(runs) -> str:
    return "".join(r.get("text", "") for r in (runs or [])).strip()


def _block_text(b: dict) -> str:
    t = b.get("type")
    if t in ("title", "h2", "h3"):
        return b.get("text", "")
    if t in ("p", "quote", "golden"):
        return _runs_text(b.get("runs"))
    if t in ("ul", "ol"):
        return " / ".join(_runs_text(it) for it in b.get("items") or [])
    if t == "callout":
        return " ".join(_block_text(c) for c in b.get("blocks") or [])
    if t == "code":
        return b.get("text", "")
    if t == "img":
        return b.get("alt", "")
    return ""


def build_pack(article_text: str):
    blocks = mdlib.parse(article_text)
    items = []
    for i, b in enumerate(blocks, 1):
        text = _block_text(b).strip()
        if b.get("type") == "hr" or not text:
            continue
        items.append({"id": f"b_{i}", "type": b.get("type"), "text": text})
    return items


def render_pack(items) -> str:
    lines = ["# 串推 / 小红书素材包（blocks）", "",
             f"共 {len(items)} 块，source 数组引用的 id 就是这里的 id。", ""]
    for it in items:
        lines.append(f"## {it['id']} · {it['type']}")
        lines.append("")
        lines.append(it["text"])
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (AttributeError, ValueError):
                pass

    ap = argparse.ArgumentParser(description="一稿多发素材包（blocks 编号）")
    ap.add_argument("--dir", default=None, help="文章工作区目录（默认最新一篇）")
    ap.add_argument("--out", default=None, help="输出路径（默认 <workspace>/assets/thread-pack.md）")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args(argv)

    try:
        ws = workspace_mod.resolve_workspace(args.dir)
    except FileNotFoundError as e:
        print(f"✗ {e}")
        return 1
    article = ws / "article.md"
    if not article.exists():
        print(f"✗ 找不到文章：{article}")
        return 1

    items = build_pack(article.read_text(encoding="utf-8"))
    if args.json:
        print(json.dumps(items, ensure_ascii=False, indent=2))
        return 0

    out = Path(args.out) if args.out else (ws / "assets" / "thread-pack.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_pack(items), encoding="utf-8")
    print(f"✓ 素材包已写出：{out}（{len(items)} 块）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
