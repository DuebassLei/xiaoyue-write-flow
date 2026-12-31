# -*- coding: utf-8 -*-
"""去 AI 味（三层：脚本检测 → 语义候选 → 复测对比）的工作区适配层。

规则与统计逻辑来自 skills/lieflat-less-ai-tone/scripts/detect.py、report.py
（上游 larashero3-dotcom/lieflat-less-ai-tone，CC BY-NC 4.0，见该目录 LICENSE），
本模块只做三件事：
    1. 对 article.md 做检测前的轻清洗（独立图片行 / 分隔线 / ::: 提示框标记 / 单行注释置空，行号不变）；
    2. 把改前快照（原文 + detect JSON）、语义候选、语义汇总、前后对比报告落到 <workspace>/assets/deai-tone/；
    3. 给 validate.py 一个只读的 A 级命中提示（quick_hint），不改质检结论。

产物约定（<workspace>/assets/deai-tone/）：
    before.md / before.json   改前原文快照 + 改前检测结果（下次普通检测会覆盖）
    after.json                复测检测结果（--report 生成）
    candidates.json           语义层候选（--candidates 生成；label/confidence/reason 待模型写回）
    semantic-summary.md       语义判读汇总口径（--summary 生成）
    report.md / report.html   前后对比报告（--report 生成）
"""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "lieflat-less-ai-tone"
SCRIPTS_DIR = SKILL_DIR / "scripts"

ASSET_REL = "assets/deai-tone"
BEFORE_MD = "before.md"
BEFORE_JSON = "before.json"
AFTER_JSON = "after.json"
CANDIDATES_JSON = "candidates.json"
SEMANTIC_JSON = "semantic.json"
SUMMARY_MD = "semantic-summary.md"
REPORT_MD = "report.md"
REPORT_HTML = "report.html"

# 检测前轻清洗：这些行是排版/占位语法，不是正文段落（置空而非删除，行号与原文对齐）
_IMG_LINE = re.compile(r"^\s*!\[[^\]]*\]\([^)]*\)\s*$")
_RULE_LINE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
_CALLOUT_LINE = re.compile(r"^\s*:::\s*[A-Za-z_-]*\s*$")
_COMMENT_LINE = re.compile(r"^\s*<!--.*-->\s*$")

_MODULES: dict[str, object] = {}


def _load(name: str, filename: str):
    if name not in _MODULES:
        path = SCRIPTS_DIR / filename
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _MODULES[name] = mod
    return _MODULES[name]


def detect_module():
    return _load("_xiaoyue_lieflat_detect", "detect.py")


def report_module():
    return _load("_xiaoyue_lieflat_report", "report.py")


def clean_for_detection(text: str) -> str:
    """把 Markdown 排版行置空，返回供 detect.py 统计的正文（行号不变）。"""
    lines = []
    for line in text.splitlines():
        if (_IMG_LINE.match(line) or _RULE_LINE.match(line)
                or _CALLOUT_LINE.match(line) or _COMMENT_LINE.match(line)):
            lines.append("")
        else:
            lines.append(line)
    out = "\n".join(lines)
    # 保留原文末尾换行，行数与原文一致（detect 的逐行命中行号才能直接对照 article.md）
    if text.endswith("\n") or text.endswith("\r"):
        out += "\n"
    return out


def measure(text: str, name: str = "article.md") -> dict:
    """跑上游 detect 的脚本层度量（单篇）。text 为原始 Markdown。"""
    return detect_module().measure_docs([(name, clean_for_detection(text))])


def too_short(result: dict) -> bool:
    """与上游 detect.py 一致：不足 500 汉字检测无意义。"""
    return result["meta"]["万汉字"] < 0.05


def asset_dir(ws: Path) -> Path:
    return Path(ws) / ASSET_REL


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def save_detect_snapshot(ws: Path, text: str, result: dict) -> Path:
    """保存改前快照：before.md 为原文（供对比报告做 diff），before.json 为检测结果。"""
    ws = Path(ws)
    folder = asset_dir(ws)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / BEFORE_MD).write_text(text, encoding="utf-8")
    _write_json(folder / BEFORE_JSON, result)
    return folder


def extract_candidates(text: str) -> dict:
    """抽取语义层四类候选（rename / cohesion / colon / iso3）。"""
    return detect_module().extract_candidates([("article.md", clean_for_detection(text))])


def save_candidates(ws: Path, cand: dict) -> Path:
    folder = asset_dir(ws)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / CANDIDATES_JSON
    _write_json(path, cand)
    return path


# ---------------- 语义层汇总口径（references/semantic-criteria.md 末尾） ----------------

_RENAME_WEIGHT = {"0组": 0, "1组": 1, "2组": 2, "3组及以上": 3}


def summarize_semantic(sem: dict) -> dict:
    """按判据文件的汇总口径算四个数：重命名 次/段、最长连环、结论冒号占比、高度同构三连数。"""
    rename = [c for c in sem.get("rename", []) if c.get("label") in _RENAME_WEIGHT]
    groups = sum(_RENAME_WEIGHT[c["label"]] for c in rename)
    severe = [c for c in rename if _RENAME_WEIGHT[c["label"]] >= 2]
    per_para = groups / len(rename) if rename else 0.0
    severe_ratio = len(severe) / len(rename) if rename else 0.0
    # 「3组及以上」按 3 计，次/段是下界
    rename_flag = bool(rename) and (per_para >= 0.7 or severe_ratio > 0.15)

    cohesion = [c for c in sem.get("cohesion", []) if c.get("label")]
    best = cur = 0
    best_items: list = []
    cur_items: list = []
    for c in cohesion:
        if c["label"] == "明确承接":
            cur += 1
            cur_items.append(c)
            if cur > best:
                best, best_items = cur, list(cur_items)
        else:
            cur, cur_items = 0, []

    colon = [c for c in sem.get("colon", []) if c.get("label")]
    body_colons = [c for c in colon if c["label"] not in (
        "引语或人物发言", "标题时间比例元数据或版式用途", "无法判断")]
    conclusion = [c for c in colon if c["label"] == "结论提示"]
    ratio = len(conclusion) / len(body_colons) if body_colons else 0.0

    iso3 = [c for c in sem.get("iso3", []) if c.get("label")]
    iso_high = [c for c in iso3 if c["label"] == "高度同构"]

    def lines(items):
        out = []
        for c in items:
            ln = c.get("line")
            if isinstance(ln, int) and ln not in out:
                out.append(ln)
        return out

    return {
        "rename": {
            "labeled": len(rename), "groups": groups, "per_para": round(per_para, 3),
            "g3_plus": sum(1 for c in rename if c["label"] == "3组及以上"),
            "severe": len(severe), "severe_ratio": round(severe_ratio, 3),
            "flag": rename_flag, "lines": lines(severe),
        },
        "cohesion": {
            "labeled": len(cohesion), "longest": best, "flag": best >= 6,
            "lines": lines(best_items),
        },
        "colon": {
            "labeled": len(colon), "body_colons": len(body_colons),
            "conclusion": len(conclusion), "ratio": round(ratio, 3),
            "flag": bool(conclusion), "lines": lines(conclusion),
        },
        "iso3": {
            "labeled": len(iso3), "high": len(iso_high), "flag": len(iso_high) >= 2,
            "lines": lines(iso_high),
        },
    }


def _line_text(nums) -> str:
    return "、".join(f"第 {n} 行" for n in nums) if nums else "—"


def format_summary(s: dict) -> str:
    """把 summarize_semantic 的结果排成可直接贴进改前报告的 Markdown 小表。"""
    r, c, k, i = s["rename"], s["cohesion"], s["colon"], s["iso3"]
    mark = lambda flag: "⚠ 达到报告门槛" if flag else "未达门槛"
    rows = [
        "| 指标 | 本篇 | 门槛 / 参照 | 判读 | 涉及位置 |",
        "| :--- | :--- | :--- | :--- | :--- |",
        f"| 同义重命名（段级） | {r['per_para']} 次/段（下界）；重灾段 {r['severe']}/{r['labeled']} = {r['severe_ratio']:.0%} | ≥0.7 次/段或重灾段 >15%（人类 0.49 次/段、重灾段 8.4%） | {mark(r['flag'])} | {_line_text(r['lines'])} |",
        f"| 衔接连环 | 最长 {c['longest']} 个「明确承接」接口（共判 {c['labeled']} 个接口） | ≥6 连环（人类中位 2，AI 中位 7） | {mark(c['flag'])} | {_line_text(c['lines'])} |",
        f"| 结论提示冒号 | {k['conclusion']} / {k['body_colons']} 个正文冒号 = {k['ratio']:.0%} | 任一「结论提示」即列 B 级（AI 2.1–2.2×） | {mark(k['flag'])} | {_line_text(k['lines'])} |",
        f"| 高度同构三连 | {i['high']} 组（共判 {i['labeled']} 组） | ≥2 组（AI 29.4% vs 人类 10.7%） | {mark(i['flag'])} | {_line_text(i['lines'])} |",
    ]
    return "\n".join(rows) + "\n"


# ---------------- 前后对比报告 ----------------

def build_report(ws: Path, fmt: str = "md", semantic: dict | None = None,
                 out: Path | None = None) -> Path:
    """复测当前 article.md 并生成前后对比报告；返回报告路径。"""
    ws = Path(ws)
    folder = asset_dir(ws)
    before_json = folder / BEFORE_JSON
    before_md = folder / BEFORE_MD
    if not before_json.exists() or not before_md.exists():
        raise FileNotFoundError(
            f"还没有改前检测快照：{before_json}（先运行 python scripts/deai_tone.py --dir <workspace>）")
    article = ws / "article.md"
    if not article.exists():
        raise FileNotFoundError(f"缺少文章源文件：{article}")
    text0 = before_md.read_text(encoding="utf-8")
    text1 = article.read_text(encoding="utf-8")
    text1_clean = clean_for_detection(text1)
    d1 = detect_module().measure_docs([("article.md", text1_clean)])
    if too_short(d1):
        raise ValueError("改写后汉字过少（<500），复测无意义")
    _write_json(folder / AFTER_JSON, d1)
    d0 = json.loads(before_json.read_text(encoding="utf-8"))
    rep = report_module()
    name0, name1 = "article.md（改前）", "article.md（改后）"
    if fmt == "html":
        page = rep.build_report(text0, text1, d0, d1, semantic, name0, name1)
    else:
        page = rep.build_report_md(text0, text1, d0, d1, semantic, name0, name1)
    target = out or (folder / (REPORT_HTML if fmt == "html" else REPORT_MD))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(page, encoding="utf-8")
    return target


def level_counts(result: dict) -> dict:
    """按 A/B 级统计检测命中总数（改前/改后对比用）。"""
    det = detect_module()
    counts = {"A": 0, "B": 0}
    for lv, name, *_ in det.REGEX_HITS:
        if lv in counts:
            counts[lv] += len(result["hits"].get(name, []))
    return counts


# ---------------- 给 validate.py 的轻提示 ----------------

def quick_hint(text: str, ws=None) -> str | None:
    """只读提示：A 级机械改候选的命中概览；不足 500 汉字或无命中返回 None。"""
    try:
        r = measure(text)
    except Exception:  # 提示是增值信息，任何异常都不应打断质检
        return None
    if too_short(r):
        return None
    det = detect_module()
    parts = []
    for lv, name, *_ in det.REGEX_HITS:
        if lv != "A":
            continue
        hits = r["hits"].get(name) or []
        if not hits:
            continue
        lines = "、".join(str(h["line"]) for h in hits[:3])
        more = " 等" if len(hits) > 3 else ""
        parts.append(f"{name} {len(hits)} 处（第 {lines}{more} 行）")
    if not parts:
        return None
    tail = f"python scripts/deai_tone.py --dir {ws}" if ws else "python scripts/deai_tone.py --dir <workspace>"
    return "去 AI 味 A 级候选：" + "；".join(parts) + f"；完整分级 / 语义层候选 / 改写后复测用 {tail}"


def title(result: dict, limit: int = 5) -> str:
    """按上游 fmt_report 的口径打印分级检测报告。"""
    return detect_module().fmt_report(result, limit)
