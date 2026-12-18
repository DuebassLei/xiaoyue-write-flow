# -*- coding: utf-8 -*-
"""一稿多平台相似度治理：母稿（article.md）vs 一稿多发的派生稿。

派生稿来源：
  - assets/xhs-plan.json      小红书图文方案（title / body / cards）
  - assets/repurpose-thread.json 串推 JSON 数组（[{text, source}]）
  - assets/repurpose-*.json / assets/repurpose-*.md / .txt  其它一稿多发稿

用字符 2-gram Dice 系数度量，阈值 0.6：达到/超过就提示改写成自己的话。
只比正文文字，忽略 source、artDirection 等元数据。
"""
from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, List, Tuple

SIMILARITY_LIMIT = 0.6
XHS_PLAN_REL = "assets/xhs-plan.json"
THREAD_JSON_REL = "assets/repurpose-thread.json"
GENERIC_GLOBS = ("assets/repurpose-*.json", "assets/repurpose-*.md", "assets/repurpose-*.txt")

_NORM_RE = re.compile(r"[^\da-zA-Z\u4e00-\u9fff]+")


def normalize(text: str) -> str:
    """去掉标点/空白并转小写，只留中文、字母、数字。"""
    return _NORM_RE.sub("", str(text or "")).lower()


def _bigrams(text: str) -> set:
    s = normalize(text)
    if len(s) < 2:
        return set(s)
    return {s[i:i + 2] for i in range(len(s) - 1)}


def similarity(a: str, b: str) -> float:
    """字符 2-gram Dice 系数（0–1）：越像越接近 1。"""
    sa, sb = _bigrams(a), _bigrams(b)
    if not sa or not sb:
        return 0.0
    return 2.0 * len(sa & sb) / (len(sa) + len(sb))


def longest_overlap(a: str, b: str) -> str:
    """归一化后的最长公共片段，用来提示「这句该改写」。"""
    na, nb = normalize(a), normalize(b)
    if not na or not nb:
        return ""
    m = SequenceMatcher(None, na, nb).find_longest_match(0, len(na), 0, len(nb))
    return na[m.a:m.a + m.size]


def blocks_text(blocks: List[Dict[str, Any]]) -> str:
    """母稿 blocks 的纯文本（与 validators._plain_text 同口径）。"""
    parts: List[str] = []

    def walk(items):
        for b in items:
            t = b.get("type")
            if t in ("title", "h2", "h3"):
                parts.append(b.get("text", ""))
            elif t in ("p", "quote", "golden"):
                parts.append("".join(r.get("text", "") for r in b.get("runs") or []))
            elif t in ("ul", "ol"):
                for it in b.get("items") or []:
                    parts.append("".join(r.get("text", "") for r in it))
            elif t == "callout":
                walk(b.get("blocks") or [])

    walk(blocks)
    return "\n".join(parts)


def xhs_plan_text(plan: Dict[str, Any]) -> str:
    """从 xhs-plan.json 里挑出真正给读者看的文字（不含 source / 视觉说明）。"""
    parts: List[str] = [str(plan.get("title") or ""), str(plan.get("body") or "")]
    parts += [str(t) for t in (plan.get("tags") or [])]
    for card in plan.get("cards") or []:
        if not isinstance(card, dict):
            continue
        for key in ("heading", "accent", "callout"):
            if card.get(key):
                parts.append(str(card[key]))
        for line in card.get("lines") or []:
            parts.append(str(line))
    return "\n".join(p for p in parts if p)


def thread_text(items: Any) -> str:
    """从 repurpose-thread.json（[{text, source}]）里取 text。"""
    if not isinstance(items, list):
        return ""
    out = []
    for it in items:
        if isinstance(it, dict) and it.get("text"):
            out.append(str(it["text"]))
    return "\n".join(out)


_TEXT_KEYS = ("title", "body", "text", "content", "heading", "accent", "callout", "lines", "tags")


def generic_text(data: Any) -> str:
    """通用派生稿文字提取：递归取 title/body/text 等正文字段，跳过后台元数据。"""
    parts: List[str] = []

    def walk(node):
        if isinstance(node, str):
            parts.append(node)
        elif isinstance(node, list):
            for x in node:
                walk(x)
        elif isinstance(node, dict):
            for k, v in node.items():
                if str(k).lower() in _TEXT_KEYS and isinstance(v, (str, list)):
                    walk(v)

    walk(data)
    return "\n".join(p for p in parts if p)


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def derived_documents(workspace) -> List[Tuple[str, str]]:
    """返回 [(名称, 文本)]：workspace 里存在的派生稿。"""
    ws = Path(workspace)
    docs: List[Tuple[str, str]] = []

    p = ws / XHS_PLAN_REL
    if p.exists():
        try:
            plan = _load_json(p)
        except (OSError, json.JSONDecodeError):
            plan = None
        if isinstance(plan, dict):
            docs.append(("小红书图文方案", xhs_plan_text(plan)))

    p = ws / THREAD_JSON_REL
    if p.exists():
        try:
            items = _load_json(p)
        except (OSError, json.JSONDecodeError):
            items = None
        if items is not None:
            docs.append(("串推", thread_text(items)))

    # 其它一稿多发派生稿：assets/repurpose-*.json / .md / .txt（排除上面已认识的）
    known = {Path(XHS_PLAN_REL).name, Path(THREAD_JSON_REL).name}
    for pattern in GENERIC_GLOBS:
        for gp in sorted(ws.glob(pattern)):
            if gp.name in known or not gp.is_file():
                continue
            try:
                raw = gp.read_text(encoding="utf-8")
            except OSError:
                continue
            text = raw
            if gp.suffix.lower() == ".json":
                try:
                    text = generic_text(json.loads(raw))
                except json.JSONDecodeError:
                    continue
            text = str(text).strip()
            if text:
                docs.append((gp.name, text))

    return docs


def score_documents(workspace, blocks: List[Dict[str, Any]] | None = None,
                    limit: float = SIMILARITY_LIMIT) -> List[Dict[str, Any]]:
    """逐份派生稿打分：[{name, similarity, over_limit, longest_overlap}]。"""
    ws = Path(workspace)
    if blocks is None:
        article = ws / "article.md"
        if not article.exists():
            return []
        from . import markdown
        blocks = markdown.parse(article.read_text(encoding="utf-8"))
    src = blocks_text(blocks)
    rows: List[Dict[str, Any]] = []
    for name, text in derived_documents(ws):
        sim = similarity(src, text)
        rows.append({
            "name": name,
            "similarity": round(sim, 3),
            "over_limit": sim >= limit,
            "longest_overlap": longest_overlap(src, text)[:40],
        })
    return rows


def check(workspace, blocks: List[Dict[str, Any]] | None = None,
          limit: float = SIMILARITY_LIMIT) -> List[Tuple[str, str, str]]:
    """给 validators 用的 findings：超过阈值 warn，否则 info。"""
    out: List[Tuple[str, str, str]] = []
    for row in score_documents(workspace, blocks, limit):
        pct = f"{row['similarity']:.0%}"
        if row["over_limit"]:
            overlap = row["longest_overlap"]
            hint = f"；最长重合「{overlap[:20]}」" if overlap else ""
            out.append(("warn", "repurpose-similarity",
                        f"{row['name']}与原文相似度 {pct}，达到 {limit:.0%} 上限："
                        f"换角度、换案例，用自己的话重写{hint}"))
        else:
            out.append(("info", "repurpose-similarity-ok",
                        f"{row['name']}与原文相似度 {pct}（< {limit:.0%}）"))
    return out
