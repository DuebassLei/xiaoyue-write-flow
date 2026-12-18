# -*- coding: utf-8 -*-
"""写作风格包：把「人设 / 节奏 / 结构 / 语气 / 人味基线 / 词表」数据化。

两个来源：
    references/styles/*.json      内置风格（出厂，人工维护，登记在 index.json）
    styles/<id>/style.json        蒸馏风格（skills/style-distiller 产出）

风格包是纯 JSON，新增风格无需改代码；写作时按包里的约束落笔，
validate.py 按同一份数据做风格质检。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[2]
STYLES_DIR = ROOT / "references" / "styles"
DISTILLED_DIR = ROOT / "styles"
INDEX_FILE = STYLES_DIR / "index.json"

REQUIRED_SECTIONS = ["person", "rhythm", "structure", "tone"]

PLATFORM_LABELS = {
    "wechat": "公众号",
    "xiaohongshu": "小红书",
}


def _read_json(path: Path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _index() -> Dict[str, Any]:
    return _read_json(INDEX_FILE, default={}) or {}


def _distilled_paths() -> List[Path]:
    if not DISTILLED_DIR.exists():
        return []
    return sorted(p / "style.json" for p in DISTILLED_DIR.iterdir()
                  if p.is_dir() and (p / "style.json").exists())


def list_styles(platform: str | None = None) -> List[Dict[str, Any]]:
    """内置 + 蒸馏风格合并返回，便于展示与校验；可按平台筛选。"""
    out = []
    for item in _index().get("styles", []):
        sid = item.get("id")
        if not sid:
            continue
        data = _read_json(STYLES_DIR / f"{sid}.json", default={}) or {}
        out.append({**data, **item, "source": "builtin"})
    for path in _distilled_paths():
        data = _read_json(path, default={}) or {}
        if data.get("id"):
            data.setdefault("source", "distilled")
            out.append(data)
    if platform:
        out = [s for s in out if s.get("platform") == platform]
    return out


def default_style_id() -> str:
    idx = _index()
    if idx.get("default"):
        return idx["default"]
    styles = idx.get("styles") or []
    return styles[0]["id"] if styles else "human-voice"


def _find(style_id: str) -> Path | None:
    builtin = STYLES_DIR / f"{style_id}.json"
    if builtin.exists():
        return builtin
    distilled = DISTILLED_DIR / style_id / "style.json"
    if distilled.exists():
        return distilled
    return None


def load_style(style_id: str) -> Dict[str, Any]:
    path = _find(style_id)
    if not path:
        raise FileNotFoundError(
            f"找不到风格包：{style_id}（查过 {STYLES_DIR} 与 {DISTILLED_DIR}）")
    data = _read_json(path, default=None)
    if not data:
        raise FileNotFoundError(f"风格包为空或格式错误：{path}")
    data.setdefault("source", "distilled" if path.parent.name == style_id else "builtin")
    return data


def resolve(style_id: str | None = None) -> Dict[str, Any]:
    """取指定风格；为空时取默认风格。"""
    return load_style(style_id or default_style_id())
