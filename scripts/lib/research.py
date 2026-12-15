# -*- coding: utf-8 -*-
"""素材核验与原文重合检查（机器提示，引用是否合理由人判断）。"""
from __future__ import annotations

import json
import re
from pathlib import Path

MIN_OVERLAP_CHARS = 20
_FACTS_FILE = Path("sources") / "facts.json"
_MANIFEST_FILE = Path("sources") / "manifest.json"
_BRIEF_PLACEHOLDERS = ("（待填", "(待填", "（从素材中提炼", "(从素材中提炼",
                       "（至少写", "(至少写", "（尚未获取到正文", "(尚未获取到正文")


def _read_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _strip_source_header(text: str) -> str:
    marker = "\n---\n\n"
    return text.split(marker, 1)[1] if marker in text else text


def source_texts(ws) -> list[tuple[str, str]]:
    """返回 [(素材名, 原始正文)]；优先 manifest，旧工作区回退扫描 sources/。"""
    root = Path(ws)
    manifest = _read_json(root / _MANIFEST_FILE, default=None)
    out: list[tuple[str, str]] = []
    if isinstance(manifest, dict) and isinstance(manifest.get("sources"), list):
        for item in manifest["sources"]:
            if not isinstance(item, dict):
                continue
            rel = item.get("file")
            if not rel:
                continue
            path = (root / rel).resolve()
            try:
                path.relative_to(root.resolve())
            except ValueError:
                continue
            if path.is_file():
                text = _strip_source_header(path.read_text(encoding="utf-8", errors="replace"))
                out.append((str(item.get("label") or path.name), text))
        return out
    sources_dir = root / "sources"
    if sources_dir.is_dir():
        for path in sorted(sources_dir.iterdir()):
            if path.is_file() and path.suffix.lower() in (".md", ".txt"):
                text = _strip_source_header(path.read_text(encoding="utf-8", errors="replace"))
                out.append((path.name, text))
    return out


def normalize_overlap(text: str) -> str:
    return re.sub(r"[^一-鿿A-Za-z0-9]", "", text or "")


def find_overlaps(blocks, sources, min_chars: int = MIN_OVERLAP_CHARS):
    """找出未放在引用块里的、与素材连续重合至少 min_chars 的片段。"""
    if min_chars <= 0:
        return []
    prepared = []
    for name, text in sources or []:
        norm = normalize_overlap(text)
        if len(norm) >= min_chars:
            prepared.append((name, norm, {norm[i:i + min_chars] for i in range(len(norm) - min_chars + 1)}))
    hits = []
    seen = set()

    def check(text: str, kind: str):
        norm = normalize_overlap(text)
        if len(norm) < min_chars:
            return
        for name, _source, windows in prepared:
            for i in range(len(norm) - min_chars + 1):
                snippet = norm[i:i + min_chars]
                if snippet in windows:
                    key = (name, snippet)
                    if key not in seen:
                        seen.add(key)
                        hits.append({"source": name, "block": kind, "snippet": snippet})
                    break

    def walk(items):
        for b in items or []:
            kind = b.get("type")
            if kind in ("p", "golden"):
                check("".join(r.get("text", "") for r in b.get("runs") or []), kind)
            elif kind == "quote":
                # 引用块视为「已标记的直接引用」，留给人工判断出处是否充分。
                continue
            elif kind in ("ul", "ol"):
                for item in b.get("items") or []:
                    check("".join(r.get("text", "") for r in item or []), kind)
            elif kind == "callout":
                walk(b.get("blocks") or [])

    walk(blocks)
    return hits


def findings_for_workspace(ws) -> list[tuple[str, str, str]]:
    root = Path(ws)
    findings: list[tuple[str, str, str]] = []
    brief = root / "brief.md"
    if brief.is_file():
        text = brief.read_text(encoding="utf-8", errors="replace")
        # 只检查研究区；原文素材本身可能含「待填」等字样，不能误判
        text = text.split("## 九、素材原文", 1)[0]
        for marker in _BRIEF_PLACEHOLDERS:
            if marker in text:
                findings.append(("error", "brief-incomplete",
                                 "brief.md 还有未填的研究项（读者/原创角度等）；补齐后再发布"))
                break
    facts_path = root / _FACTS_FILE
    if facts_path.is_file():
        data = _read_json(facts_path, default=None)
        if data is None:
            findings.append(("error", "source-facts-invalid", "sources/facts.json 无法解析，请修正 JSON"))
        else:
            facts = data.get("facts") if isinstance(data, dict) else data
            if not isinstance(facts, list):
                findings.append(("error", "source-facts-invalid",
                                 "sources/facts.json 需为数组或 {\"facts\": [...]}"))
                facts = []
            for i, fact in enumerate(facts, 1):
                if not isinstance(fact, dict):
                    findings.append(("error", "source-facts-invalid",
                                     f"sources/facts.json 第 {i} 条不是对象"))
                    continue
                quote = str(fact.get("quote") or fact.get("statement") or "").strip()
                label = f"第 {i} 条「{quote[:24]}」"
                status = str(fact.get("status") or "pending").strip().lower()
                if status == "dropped":
                    continue
                if status != "verified":
                    findings.append(("error", "source-fact-pending",
                                     f"sources/facts.json {label} 尚未核验；填 status=verified/dropped"))
                    continue
                if not str(fact.get("checked") or "").strip():
                    findings.append(("error", "source-fact-unchecked",
                                     f"sources/facts.json {label} 标为 verified 但缺少 checked 核验依据"))
                if not any(str(fact.get(k) or "").strip()
                           for k in ("source", "source_url", "ref")):
                    findings.append(("error", "source-fact-no-source",
                                     f"sources/facts.json {label} 缺少出处（source/source_url/ref）"))
    return findings
