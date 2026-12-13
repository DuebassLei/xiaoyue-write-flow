# -*- coding: utf-8 -*-
"""小红书平台适配器（预留通道）。

当前仅实现『格式化为小红书笔记草稿』的文本产出，方便先把内容链路跑通；
真正的小红书图文卡片生成与发布能力，待后续接入（保持接口不变）。
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Any

from .base import PlatformAdapter
from .. import markdown


class XiaohongshuAdapter(PlatformAdapter):
    name = "xiaohongshu"
    display_name = "小红书"
    publish_ready = False  # 发布通道预留

    def format(self, blocks: List[Dict[str, Any]], theme: Dict, image_map: Dict[str, str] | None = None) -> str:
        """产出适合小红书笔记的纯文本草稿（标题 ≤20 字 + 正文 + 话题标签位）。"""
        title = next((b["text"] for b in blocks if b["type"] == "title"), "未命名")
        title = title[:20]
        lines = [f"【{title}】", ""]
        for b in blocks:
            t = b["type"]
            if t in ("title",):
                continue
            if t in ("h2", "h3"):
                lines.append(f"◆ {b['text']}")
            elif t == "p":
                seg = "".join(r.get("text", "") for r in b["runs"]).strip()
                if seg:
                    lines.append(seg)
            elif t in ("ul", "ol"):
                for it in b["items"]:
                    seg = "".join(r.get("text", "") for r in it).strip()
                    if seg:
                        lines.append(f"· {seg}")
            elif t == "quote":
                seg = "".join(r.get("text", "") for r in b["runs"]).strip()
                if seg:
                    lines.append(f"“{seg}”")
        lines.append("")
        lines.append("#话题标签1 #话题标签2 #话题标签3  （待填写）")
        return "\n".join(lines)

    def build_assets(self, workspace: Path, theme: Dict, inline: bool = True) -> Dict[str, str]:
        blocks = markdown.parse((Path(workspace) / "article.md").read_text(encoding="utf-8"))
        note = self.format(blocks, theme)
        out = Path(workspace) / "dist" / "xiaohongshu.txt"
        out.write_text(note, encoding="utf-8")
        return {out.name: "小红书笔记草稿（预留通道）"}

    def publish(self, workspace: Path, meta: Dict, **kwargs) -> Dict[str, Any]:
        raise NotImplementedError(
            "小红书发布通道为预留接口：已完成格式化草稿，发布能力待后续接入。"
        )
