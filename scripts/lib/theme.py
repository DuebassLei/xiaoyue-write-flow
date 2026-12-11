# -*- coding: utf-8 -*-
"""主题加载器：主题是纯数据（CSS 声明字符串），与渲染逻辑解耦。

主题文件位于 references/themes/*.json，index.json 维护清单。
新增主题 = 新增一个 json + 在 index.json 登记，无需改代码。
"""
from __future__ import annotations

from pathlib import Path
from typing import List, Dict

from .workspace import THEMES_DIR, read_json


def _load_index() -> List[Dict]:
    idx = read_json(THEMES_DIR / "index.json", default=None)
    if isinstance(idx, dict):
        return idx.get("themes", [])
    if isinstance(idx, list):
        return idx
    return []


def list_themes() -> List[Dict]:
    """列出所有可用主题（合并 index.json 与磁盘实际文件）。"""
    result = []
    seen = set()
    for item in _load_index():
        tid = item.get("id")
        if not tid:
            continue
        f = THEMES_DIR / f"{tid}.json"
        if f.exists():
            data = read_json(f, default={}) or {}
            merged = {**data, **{k: v for k, v in item.items() if k not in data}}
            result.append(merged)
            seen.add(tid)
    # 兜底：扫描未被 index 收录的主题文件
    for f in sorted(THEMES_DIR.glob("*.json")):
        if f.stem in ("index",) or f.stem in seen:
            continue
        data = read_json(f, default={}) or {}
        if data.get("id") or data.get("label"):
            data.setdefault("id", f.stem)
            result.append(data)
    return result


def load_theme(name_or_path: str) -> Dict:
    """按 id 或绝对路径加载主题样式字典。"""
    p = Path(name_or_path)
    if p.is_file():
        data = read_json(p, default=None)
        if data is None:
            raise ValueError(f"主题文件无法解析：{name_or_path}")
        return data
    f = THEMES_DIR / f"{name_or_path}.json"
    if not f.exists():
        raise FileNotFoundError(f"主题不存在：{name_or_path}（可用 theme_manager.py --list 查看）")
    return read_json(f, default={}) or {}


def default_theme_id() -> str:
    idx = _load_index()
    if idx:
        return idx[0].get("id", "olive-green")
    return "olive-green"
