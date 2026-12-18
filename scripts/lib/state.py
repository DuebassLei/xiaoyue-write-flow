# -*- coding: utf-8 -*-
"""工作流状态机：记录文章所处的流水线阶段，给命令加前置条件。

状态按流水线顺序单向推进（重写正文会回退到 draft_written）：
    created → material_collected → brief_ready → draft_written
    → validated → assets_planned → assets_applied → built
    → reviewed → published

原则：
- 状态是「提示」不是「锁」：不满足前置时给明确提示，但 --force 可过；
  这与发布门禁的严谨度区分开——发布有两段式审阅快照兜底，其他命令只提示。
- 状态流转记录进 meta.state_history（保留最近 20 条），可追溯。
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

ORDER = [
    "created", "material_collected", "brief_ready", "draft_written",
    "validated", "assets_planned", "assets_applied", "built",
    "reviewed", "published",
]

def rank(state: str) -> int:
    """未知状态按 0 处理（老工作区没有该字段时视为 created 前的原始态）。"""
    return ORDER.index(state) if state in ORDER else -1


def current(meta: dict) -> str:
    return str(meta.get("workflow_state") or "created")


def advance(meta: dict, new_state: str) -> dict:
    """推进状态并记录历史；回退（rank 变小）也记录，用于追踪重写。"""
    old = current(meta)
    if new_state not in ORDER:
        raise ValueError(f"未知工作流状态：{new_state}（可选：{', '.join(ORDER)}）")
    meta["workflow_state"] = new_state
    if old == new_state:
        return meta
    history = meta.get("state_history") or []
    history.append({"from": old, "to": new_state, "at": datetime.now().isoformat(timespec="minutes")})
    meta["state_history"] = history[-20:]
    return meta


def reach(meta: dict, new_state: str) -> dict:
    """只向前推进：已在更后阶段时原样返回（脚本可重复执行，不会把进度写回去）。"""
    if rank(new_state) > rank(current(meta)):
        return advance(meta, new_state)
    return meta


def check_ready(meta: dict, requires: list[str], action: str) -> list[str]:
    """返回不满足的前置状态提示；空列表 = 可以执行。"""
    cur = current(meta)
    cur_r = rank(cur)
    problems = []
    for req in requires:
        if rank(req) > cur_r:
            problems.append(f"{action} 建议先完成 {req} 阶段（当前：{cur}）")
    return problems


def warn_unready(meta: dict, requires: list[str], action: str, force: bool = False) -> bool:
    """打印前置提示；返回是否建议继续。--force 时静默通过。"""
    problems = check_ready(meta, requires, action)
    if not problems:
        return True
    if force:
        return True
    for p in problems:
        print(f"[提示] {p}（确认无遗漏可加 --force 跳过此提示）")
    return False
