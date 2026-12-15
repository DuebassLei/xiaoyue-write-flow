# -*- coding: utf-8 -*-
"""文章级配图风格锁：封面与章节插画的路由（生图模型）共用同一套画风。

风格锁存在 <workspace>/assets/style-lock.json。AI 生图模式下，封面提示词和
每一节插画提示词都追加同一段 prompt_suffix，从源头保证全篇风格一致；
要改画风只改这一处，不要逐条提示词各写各的。
"""
from __future__ import annotations

import json
from pathlib import Path

STYLE_LOCK_REL = "assets/style-lock.json"

DEFAULT_STYLE_LOCK = {
    "id": "blue-handdraw",
    "label": "蓝线手绘 · 极简编辑插画",
    "style_code": "#FA-018",
    "style_name": "Minimal Deadpan Dialogue Cartoon",
    "features": "极简线条、大面积留白、冷幽默、低饱和",
    "palette": "克莱因蓝 #0B4FD8 + 黑色细线，白纸底",
    "palette_en": "Klein blue #0B4FD8 + black ink lines on white paper",
    "aspect": "16:9",
    "prompt_suffix": (
        "Minimal hand-drawn editorial illustration, white paper background, thin Klein blue "
        "and black ink lines, flat, generous negative space, subtle paper texture, deadpan."
    ),
    "negative": "watermark, logo, color fill, gradient, 3D render, photorealistic, crowded composition",
}


def path_of(ws) -> Path:
    return Path(ws) / STYLE_LOCK_REL


def load(ws) -> dict:
    p = path_of(ws)
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                lock = dict(DEFAULT_STYLE_LOCK)
                lock.update({k: v for k, v in data.items() if v})
                return lock
        except (OSError, ValueError):
            pass
    return dict(DEFAULT_STYLE_LOCK)


def ensure(ws) -> dict:
    """读取风格锁；没有就在 assets/ 下落一份默认的，保证全篇用同一把锁。"""
    p = path_of(ws)
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(DEFAULT_STYLE_LOCK, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return load(ws)


def prompt_suffix(lock: dict) -> str:
    return str(lock.get("prompt_suffix") or DEFAULT_STYLE_LOCK["prompt_suffix"]).strip()


def markdown_block(lock: dict) -> str:
    """fig-plan.md 顶部的统一风格锁说明。"""
    return "\n".join([
        "## 统一风格锁（封面与全部章节插画共用，每条提示词已自动追加）",
        "",
        f"- 风格：`{lock.get('style_code', '')}` · {lock.get('style_name', '')}",
        f"- 特征：{lock.get('features', '')}",
        f"- 配色：{lock.get('palette', '')}",
        f"- 画幅：章节插画 {lock.get('aspect', '16:9')}（封面按封面提示词里的比例）",
        f"- 负向词：{lock.get('negative', '')}",
        "",
        "```text",
        prompt_suffix(lock),
        "```",
        "",
    ])
