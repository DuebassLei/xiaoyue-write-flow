# -*- coding: utf-8 -*-
"""代码章节配图的方案指纹、清单与过期检测。"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

IMAGE_LINE = re.compile(r"^\s*!\[")
MANIFEST_REL = Path("assets") / "sections" / "manifest.json"


def sha_json(obj) -> str:
    text = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def split_sections(text: str):
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith("## ")]
    if not starts:
        return lines, []
    prefix = lines[: starts[0]]
    sections = []
    for pos, start in enumerate(starts):
        end = starts[pos + 1] if pos + 1 < len(starts) else len(lines)
        sections.append({"heading": lines[start], "title": lines[start][3:].strip(),
                         "body": lines[start + 1:end]})
    return prefix, sections


def section_fingerprint(title: str, body_lines) -> str:
    prose = []
    for raw in body_lines or []:
        if IMAGE_LINE.match(raw):
            continue
        line = raw.strip()
        if line:
            prose.append(line)
    payload = title.strip() + "\n" + "\n".join(prose)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_manifest(ws) -> list:
    path = Path(ws) / MANIFEST_REL
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    entries = raw.get("sections") if isinstance(raw, dict) else raw
    return [e for e in entries if isinstance(e, dict)] if isinstance(entries, list) else []


def save_manifest(ws, entries: list) -> None:
    path = Path(ws) / MANIFEST_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"version": 1, "sections": entries}, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


def stale_findings(ws) -> list[tuple[str, str, str]]:
    """正文改动后，manifest 中的章节指纹不一致 -> 提示配图可能过期。"""
    entries = load_manifest(ws)
    if not entries:
        return []
    article = Path(ws) / "article.md"
    try:
        text = article.read_text(encoding="utf-8")
    except OSError:
        return []
    _prefix, sections = split_sections(text)
    findings = []
    for entry in entries:
        order = entry.get("order")
        output = entry.get("output") or f"assets/sections/s{order:02d}.png"
        if not isinstance(order, int) or order < 1:
            continue
        if order > len(sections):
            findings.append(("warn", "img-stale",
                             f"第 {order} 节已不存在，配图 {output} 可能过期（重新生成配图方案）"))
            continue
        sec = sections[order - 1]
        current = section_fingerprint(sec["title"], sec["body"])
        if current != entry.get("fingerprint"):
            findings.append(("warn", "img-stale",
                             f"第 {order} 节内容已变更，配图 {output} 可能过期；运行配图方案确认后重建"))
    return findings
