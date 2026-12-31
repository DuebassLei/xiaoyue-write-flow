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


_GITHUB_KEYS = ("github.com", "github", "gitlab.com")
_GITHUB_FIELDS = (
    ("stars", "Star"),
    ("last_commit", "最近提交"),
    ("license", "许可证"),
    ("commercial", "可商用"),
)


def _manifest_dates(ws) -> dict[str, str]:
    """从 manifest 指向的素材文件头部「抓取时间」读取查询日期。"""
    root = Path(ws)
    manifest = _read_json(root / _MANIFEST_FILE, default=None)
    dates: dict[str, str] = {}
    items = manifest.get("sources") if isinstance(manifest, dict) else None
    for item in items or []:
        if not isinstance(item, dict):
            continue
        rel = item.get("file")
        if not rel:
            continue
        path = root / rel
        try:
            head = path.read_text(encoding="utf-8", errors="replace").split("\n---\n", 1)[0]
        except OSError:
            continue
        m = re.search(r"抓取时间[：:]\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", head)
        if m:
            for key in (item.get("label"), item.get("ref"), rel):
                if key:
                    dates[str(key)] = m.group(1)
    return dates


def _is_github(fact: dict) -> bool:
    hay = " ".join(str(fact.get(k) or "") for k in ("source", "source_url", "ref", "quote", "statement", "file"))
    return any(k in hay.lower() for k in _GITHUB_KEYS)


def _fact_date(fact: dict, dates: dict[str, str]) -> str:
    for k in ("date", "queried", "checked_at"):
        if str(fact.get(k) or "").strip():
            return str(fact[k]).strip()
    for k in ("source_url", "ref", "source", "file"):
        v = str(fact.get(k) or "").strip()
        if v and v in dates:
            return dates[v]
    return "未核实"


def _fact_source(fact: dict) -> str:
    parts = []
    for k in ("source", "source_url", "ref"):
        v = str(fact.get(k) or "").strip()
        if v and v not in parts:
            parts.append(v)
    return " / ".join(parts) or "未核实"


def render_sources(ws) -> str:
    """生成 dist/sources.md：逐条事实的原文/出处/核验依据/查询日期 + 未核实与 dropped 单列。"""
    root = Path(ws)
    dates = _manifest_dates(root)
    data = _read_json(root / _FACTS_FILE, default=None)
    facts = data.get("facts") if isinstance(data, dict) else data
    facts = [f for f in (facts or []) if isinstance(f, dict)]
    manifest = _read_json(root / _MANIFEST_FILE, default=None)
    manifest_items = manifest.get("sources") if isinstance(manifest, dict) else []

    verified = [f for f in facts if str(f.get("status") or "pending").strip().lower() == "verified"]
    unverified = [f for f in facts if str(f.get("status") or "pending").strip().lower() == "pending"]
    dropped = [f for f in facts if str(f.get("status") or "pending").strip().lower() == "dropped"]

    lines = [
        "# 事实来源清单",
        "",
        "> 由 build.py 从 `sources/facts.json` 与 `sources/manifest.json` 自动汇总。",
        f"> 共 {len(facts)} 条：已核实 {len(verified)} · 待核实/未核实 {len(unverified)} · 不采用 {len(dropped)}。",
        "",
        "## 已核实事实",
        "",
    ]
    if verified:
        lines += [
            "| # | 原文/事实 | 出处 | 核验依据 | 查询日期 |",
            "| --: | :--- | :--- | :--- | :--- |",
        ]
        for i, f in enumerate(verified, 1):
            quote = str(f.get("quote") or f.get("statement") or "").replace("|", "｜").replace("\n", " ")
            checked = str(f.get("checked") or "未核实").replace("|", "｜").replace("\n", " ")
            lines.append(f"| {i} | {quote} | {_fact_source(f)} | {checked} | {_fact_date(f, dates)} |")
    else:
        lines.append("（无）")
    lines.append("")

    if unverified:
        lines += [
            "## 未核实事实（禁止直接当结论使用）",
            "",
            "| # | 原文/事实 | 出处 | 查询日期 |",
            "| --: | :--- | :--- | :--- |",
        ]
        for i, f in enumerate(unverified, 1):
            quote = str(f.get("quote") or f.get("statement") or "").replace("|", "｜").replace("\n", " ")
            lines.append(f"| {i} | {quote} | {_fact_source(f)} | {_fact_date(f, dates)} |")
        lines.append("")

    if dropped:
        lines += [
            "## 已丢弃（不采用）",
            "",
            "| # | 原文/事实 | 出处 | 原因 |",
            "| --: | :--- | :--- | :--- |",
        ]
        for i, f in enumerate(dropped, 1):
            quote = str(f.get("quote") or f.get("statement") or "").replace("|", "｜").replace("\n", " ")
            reason = str(f.get("reason") or f.get("note") or "未填写").replace("|", "｜").replace("\n", " ")
            lines.append(f"| {i} | {quote} | {_fact_source(f)} | {reason} |")
        lines.append("")

    github_facts = [f for f in facts if _is_github(f) and str(f.get("status") or "pending").strip().lower() != "dropped"]
    if github_facts:
        lines += [
            "## GitHub / 开源项目字段",
            "",
            "> 缺失的字段一律写「未核实」，不得在正文里臆测。",
            "",
            "| # | 项目/事实 | Star | 最近提交 | 许可证 | 可商用 |",
            "| --: | :--- | :--- | :--- | :--- | :--- |",
        ]
        for i, f in enumerate(github_facts, 1):
            label = str(f.get("quote") or f.get("statement") or f.get("source") or "").replace("|", "｜").replace("\n", " ")
            cells = [str(f.get(k) or "").strip() or "未核实" for k, _ in _GITHUB_FIELDS]
            lines.append(f"| {i} | {label} | " + " | ".join(cells) + " |")
        lines.append("")

    if manifest_items:
        lines += [
            "## 素材清单",
            "",
            "| # | 素材 | 类型 | 来源 | 文件 | 字数 | 抓取日期 |",
            "| --: | :--- | :--- | :--- | :--- | --: | :--- |",
        ]
        for i, item in enumerate(manifest_items, 1):
            if not isinstance(item, dict):
                continue
            label = str(item.get("label") or "").replace("|", "｜")
            ref = str(item.get("ref") or "-").replace("|", "｜")
            rel = str(item.get("file") or "-")
            date = dates.get(str(item.get("label") or ""), "未核实")
            lines.append(
                f"| {i} | {item.get('title') or label} | {item.get('type') or '-'} | {ref} | `{rel}` | {item.get('chars', 0)} | {date} |"
            )
        lines.append("")
    if not facts and not manifest_items:
        lines.append("（本工作区没有 sources/facts.json 或 sources/manifest.json）")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
