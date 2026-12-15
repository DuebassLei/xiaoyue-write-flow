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


def registered_ids() -> List[str]:
    """index.json 登记的主题 id（唯一合法主题清单）。"""
    return [item["id"] for item in _load_index() if item.get("id")]


def list_themes() -> List[Dict]:
    """列出所有可用主题：只返回 index.json 已登记且文件存在的主题。"""
    result = []
    for item in _load_index():
        tid = item.get("id")
        if not tid:
            continue
        f = THEMES_DIR / f"{tid}.json"
        if not f.exists():
            continue
        data = read_json(f, default={}) or {}
        merged = {**data, **{k: v for k, v in item.items() if k not in data}}
        result.append(merged)
    return result


def load_theme(name_or_path: str) -> Dict:
    """按 id 或已登记主题的文件路径加载样式字典。

    只允许加载 index.json 已登记的主题（按文件名匹配 id），
    防止用绝对路径绕过主题规范门禁。
    """
    ids = registered_ids()
    p = Path(name_or_path)
    if p.is_file():
        if p.stem not in ids:
            raise ValueError(
                f"主题未在 index.json 登记：{p.stem}（先登记并通过 "
                f"skills/wechat-theme-spec/scripts/check_theme_spec.py 门禁）")
        data = read_json(p, default=None)
        if data is None:
            raise ValueError(f"主题文件无法解析：{name_or_path}")
        return data
    if name_or_path not in ids:
        f = THEMES_DIR / f"{name_or_path}.json"
        if f.exists():
            raise ValueError(
                f"主题未在 index.json 登记：{name_or_path}（先登记并通过 "
                f"skills/wechat-theme-spec/scripts/check_theme_spec.py 门禁）")
        raise FileNotFoundError(f"主题不存在：{name_or_path}（可用 theme_manager.py --list 查看）")
    f = THEMES_DIR / f"{name_or_path}.json"
    if not f.exists():
        raise FileNotFoundError(f"主题文件缺失：{f}")
    return read_json(f, default={}) or {}


def default_theme_id() -> str:
    idx = _load_index()
    if idx:
        return idx[0].get("id", "olive-green")
    return "olive-green"
