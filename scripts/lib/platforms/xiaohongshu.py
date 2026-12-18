# -*- coding: utf-8 -*-
"""小红书平台适配器（文本草稿通道）。

当前实现『格式化为小红书文本草稿』：标题截断提示、正文文本、图片仅保留占位、
话题标签待填。图文卡片走 scripts/xhs_cards.py（assets/xhs-plan.json →
dist/xhs/cards.html）；发布能力待后续接入（保持接口不变）。
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List, Any

from .base import PlatformAdapter
from .. import markdown


def _runs_text(runs) -> str:
    return "".join(r.get("text", "") for r in runs or []).strip()


def _block_text(block: Dict[str, Any]) -> str:
    t = block.get("type")
    if t in ("p", "quote", "golden"):
        return _runs_text(block.get("runs"))
    if t in ("ul", "ol"):
        return "；".join(_runs_text(it) for it in block.get("items") or [])
    if t == "callout":
        parts = [_block_text(child) for child in block.get("blocks") or []]
        return " ".join(p for p in parts if p)
    if t == "code":
        return block.get("text", "")
    return block.get("text", "")


class XiaohongshuAdapter(PlatformAdapter):
    name = "xiaohongshu"
    display_name = "小红书"
    publish_ready = False  # 发布通道预留

    def format(self, blocks: List[Dict[str, Any]], theme: Dict, image_map: Dict[str, str] | None = None) -> str:
        """产出适合小红书笔记的纯文本草稿（标题 ≤20 字 + 正文 + 话题标签位）。

        图片、callout、金句、代码块不再丢弃；标题被截断时会打印提示。
        """
        full_title = next((b["text"] for b in blocks if b["type"] == "title"), "未命名")
        title = full_title
        if len(title) > 20:
            print(f"[小红书] 标题 {len(title)} 字，超过 20 字上限，草稿中已截断为前 20 字；"
                  f"完整标题见 meta.json：{full_title}", file=sys.stderr)
            title = title[:20]
        lines = [f"【{title}】", ""]

        def emit(items):
            for b in items:
                t = b["type"]
                if t == "title":
                    continue
                if t in ("h2", "h3"):
                    lines.append(f"◆ {b['text']}")
                elif t == "p":
                    seg = _runs_text(b["runs"])
                    if seg:
                        lines.append(seg)
                elif t in ("ul", "ol"):
                    for it in b["items"]:
                        seg = _runs_text(it)
                        if seg:
                            lines.append(f"· {seg}")
                elif t == "quote":
                    seg = _runs_text(b["runs"])
                    if seg:
                        lines.append(f"“{seg}”")
                elif t == "golden":
                    seg = _runs_text(b["runs"])
                    if seg:
                        lines.append(f"「{seg}」")
                elif t == "callout":
                    seg = _block_text(b)
                    if seg:
                        variant = b.get("variant") or "tip"
                        callouts = theme.get("callouts") or {}
                        label = (callouts.get(variant) or callouts.get("tip") or {}).get("tag")
                        lines.append(f"【{label or '提示'}】{seg}")
                elif t == "code":
                    lang = (b.get("lang") or "").strip()
                    lines.append(f"```{lang}")
                    lines.append(b.get("text", ""))
                    lines.append("```")
                elif t == "img":
                    alt = b.get("alt") or "配图"
                    lines.append(f"[配图] {alt}（{b.get('src', '')}）")
                elif t == "hr":
                    lines.append("———")

        emit(blocks)
        lines.append("")
        lines.append("#话题标签1 #话题标签2 #话题标签3  （待填写）")
        return "\n".join(lines)

    def build_assets(self, workspace: Path, theme: Dict, inline: bool = True) -> Dict[str, str]:
        blocks = markdown.parse((Path(workspace) / "article.md").read_text(encoding="utf-8"))
        note = self.format(blocks, theme)
        out = Path(workspace) / "dist" / "xiaohongshu.txt"
        out.write_text(note, encoding="utf-8")
        return {out.name: "小红书文本草稿（图片仅占位、话题待填）；图文卡片走 scripts/xhs_cards.py，不发布"}

    def publish(self, workspace: Path, meta: Dict, **kwargs) -> Dict[str, Any]:
        raise NotImplementedError(
            "小红书发布通道为预留接口：已完成格式化草稿，发布能力待后续接入。"
        )
