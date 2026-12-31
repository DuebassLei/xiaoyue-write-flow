#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""朱雀 AI 味 · 本地句法指纹体检 + 检测纯文本导出。

把 article.md 按「朱雀检测」的统一清洗口径转成纯文本（剥离 markdown 记号、占位、
svg 动画卡；代码块原文保留），再量出最容易被抓的句法指纹（逗句比 / 冒号 / 引号 /
顿号 / 无逗号短句 / 高危套话）。

用法：
    python skills/zhuque-deai-loop/scripts/deai_scan.py --dir <workspace>
    python skills/zhuque-deai-loop/scripts/deai_scan.py --file article.md --json
    python skills/zhuque-deai-loop/scripts/deai_scan.py --dir <workspace> --save \
        --emit-text assets/zhuque-text.txt

输出只是**改写前**的定位参考，不是判定；最终以朱雀检测为准。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from lib import validators  # noqa: E402
from lib import workspace as workspace_mod  # noqa: E402

# 占位行：读者看不到，不该进检测文本
_PLACEHOLDER_RE = re.compile(
    r"^\s*(?:[\[【]\s*(?:图|动图|截图|可补|视频|待补)[^\]]*[\]】])\s*$")
_MEDIA_ESCAPE_RE = re.compile(r"^\s*\\?\[[^\]]+\.(?:mp4|mov|gif|png|jpe?g|webp)\\\]?\s*$", re.I)
_HR_RE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.*)$")
_BULLET_RE = re.compile(r"^\s*(?:[-*+]\s+|\d+\.\s+)")
_QUOTE_RE = re.compile(r"^\s*>\s?")
_INLINE_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_EN_SUBTITLE_RE = re.compile(r"^[A-Za-z0-9 &·,./+\-]+$")

_SENT_END_CHARS = "。！？!?…"
_COMMA_CHARS = "，,"


def _strip_marks(line: str) -> str:
    """去掉行内 Markdown 记号，保留文字。"""
    line = _INLINE_IMAGE_RE.sub("", line)
    line = _LINK_RE.sub(r"\1", line)
    line = line.replace("**", "").replace("==", "").replace("++", "")
    line = line.replace("`", "")
    # 行首的引用 / 列表标记
    line = _QUOTE_RE.sub("", line)
    tag = re.match(r"^\[!(?:QUOTE|TIP|NOTE|WARN|TLDR|SUCCESS)\]\s*", line, re.I)
    if tag:
        line = line[tag.end():]
    line = _BULLET_RE.sub("", line)
    return line.strip()


def _drop_en_subtitle(text: str) -> str:
    """`## 小标题 | ENGLISH KEYWORDS` 只留中文小标题（英文副标题不进检测）。"""
    if "|" not in text:
        return text
    parts = [p.strip() for p in text.split("|")]
    if len(parts) >= 2 and parts[-1] and _EN_SUBTITLE_RE.match(parts[-1]):
        return " | ".join(parts[:-1]).strip()
    return text


def clean_detection_text(md: str) -> str:
    """按统一口径，把 article.md 清洗成「朱雀检测纯文本」。"""
    text = md.replace("\r\n", "\n").replace("\r", "\n")

    # YAML front matter（只认文章最开头的那一段）
    if text.lstrip("\ufeff").startswith("---"):
        m = re.match(r"\A\ufeff?---\s*\n.*?\n---\s*\n?", text, re.S)
        if m:
            text = text[m.end():]

    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)

    out: list[str] = []
    in_fence = False
    fence_lang = ""
    for raw in text.split("\n"):
        s = raw.strip()

        if in_fence:
            if s.startswith("```"):
                in_fence = False
                fence_lang = ""
                continue
            if fence_lang.lower().startswith("svg-"):
                continue  # 动画卡整块不进检测
            out.append(raw)  # 代码块原文（含作者原始 Prompt）保留
            continue

        if s.startswith("```"):
            in_fence = True
            fence_lang = s[3:].strip().split(" ")[0] if len(s) > 3 else ""
            continue

        if not s:
            continue
        if _PLACEHOLDER_RE.match(raw) or _MEDIA_ESCAPE_RE.match(raw) or _HR_RE.match(raw):
            continue

        hm = _HEADING_RE.match(raw)
        if hm:
            out.append(_drop_en_subtitle(hm.group(1).strip()))
            continue

        out.append(_strip_marks(raw))

    return "\n".join(line for line in out if line.strip()).strip()


def _count(text: str, chars: str) -> int:
    return sum(text.count(c) for c in chars)


def compute_metrics(text: str) -> dict:
    """量句法指纹；text 应是 clean_detection_text 的输出。"""
    compact = re.sub(r"\s", "", text)
    chars = len(compact)
    ends = _count(compact, _SENT_END_CHARS)
    commas = _count(compact, _COMMA_CHARS)
    sentences = [s.strip() for s in re.split(r"[。！？!?…]+", text) if s.strip()]
    chop = [s for s in sentences
            if 5 <= len(s) <= 20 and "，" not in s and "," not in s]

    hi_words: dict[str, int] = {}
    for w in list(validators.HIGH_RISK_WORDS) + list(validators.AI_CLICHES):
        n = text.count(w)
        if n:
            hi_words[w] = n

    per = (lambda n: round(n * 1000 / chars, 1)) if chars else (lambda n: 0.0)
    return {
        "chars": chars,
        "sentences": len(sentences),
        "comma_ratio": round(commas / ends, 2) if ends else 0.0,
        "colon_per_1000": per(_count(compact, "：:")),
        "quote_per_1000": per(compact.count("「")),
        "dunhao_per_1000": per(compact.count("、")),
        "dash_per_1000": per(compact.count("——")),
        "short_chop_sentences": len(chop),
        "short_chop_examples": chop[:5],
        "high_risk_words": hi_words,
        "dunhao_lines": [line[:60] for line in text.split("\n") if line.count("、") >= 2][:5],
    }


def build_findings(m: dict) -> list:
    """把指标翻成可读的提示（level: warn/info）。不阻断，只是改写定位参考。"""
    f = []
    if m["chars"] >= 200:
        if m["comma_ratio"] < 2.0:
            f.append({"code": "deai-comma-ratio", "level": "warn",
                      "message": f"逗句比 {m['comma_ratio']} < 2.0：碎短句急停，合并成 2–4 个逗号的口语呼吸链"})
        if m["colon_per_1000"] > 1.5:
            f.append({"code": "deai-colon", "level": "warn",
                      "message": f"冒号 {m['colon_per_1000']}/千字 > 1.5：正文叙述冒号扎堆，改口语顺接"})
        if m["quote_per_1000"] > 0.8:
            f.append({"code": "deai-quote", "level": "warn",
                      "message": f"「」{m['quote_per_1000']}/千字 > 0.8：直角引号泛滥，日常词裸写"})
    # 一行里至少 3 个顿号才算「A、B、C、D」清单；两个顿号的「备稿、稿面和视觉」是正常口语
    heavy = [line for line in m["dunhao_lines"] if line.count("、") >= 3]
    if heavy:
        f.append({"code": "deai-dunhao", "level": "warn",
                  "message": f"有 {len(heavy)} 行三连以上顿号清单：改用和/还有/跟，或拆成动作句"})
    if m["short_chop_sentences"] >= 3:
        f.append({"code": "deai-short-chop", "level": "info",
                  "message": f"{m['short_chop_sentences']} 句 ≤20 字无逗号短句（示例：{m['short_chop_examples'][:2]}）"})
    if m["high_risk_words"]:
        top = sorted(m["high_risk_words"].items(), key=lambda x: -x[1])[:8]
        f.append({"code": "deai-high-risk-words", "level": "warn",
                  "message": "高危套话：" + "、".join(f"{w}×{n}" for w, n in top)})
    return f


def render_report(m: dict, findings: list) -> str:
    lines = [
        "# 朱雀 AI 味 · 句法指纹体检",
        "",
        f"检测文本：{m['chars']} 字（已按统一口径清洗：剥离 markdown 记号/占位/svg 卡，代码块原文保留）",
        "",
        "| 指标 | 实测 | 参考线 | 判定 |",
        "| :--- | ---: | ---: | :--- |",
    ]

    def verdict(ok, bad, good="通过"):
        return good if ok else bad

    lines.append(f"| 逗句比 | {m['comma_ratio']} | ≥ 2.0 | "
                 f"{verdict(m['comma_ratio'] >= 2.0, '⚠ 偏低')} |")
    lines.append(f"| 冒号 / 千字 | {m['colon_per_1000']} | ≤ 1.5 | "
                 f"{verdict(m['colon_per_1000'] <= 1.5, '⚠ 偏高')} |")
    lines.append(f"| 直角引号「」 / 千字 | {m['quote_per_1000']} | ≤ 0.8 | "
                 f"{verdict(m['quote_per_1000'] <= 0.8, '⚠ 偏高')} |")
    lines.append(f"| 顿号 / 千字 | {m['dunhao_per_1000']} | — | 见下 |")
    lines.append(f"| 无逗号短句（≤20 字） | {m['short_chop_sentences']} | — | 见下 |")
    lines.append("")
    if findings:
        lines.append("## 提示")
        lines.append("")
        for x in findings:
            lines.append(f"- `{x['code']}`（{x['level']}）：{x['message']}")
    else:
        lines.append("没有命中句法指纹提示。")
    if m["short_chop_examples"]:
        lines.append("")
        lines.append("短句示例：" + " / ".join(f"「{s}」" for s in m["short_chop_examples"][:3]))
    lines.append("")
    lines.append("> 体检只是改写前的定位参考，不是判定；最终以朱雀检测为准。")
    return "\n".join(lines).strip() + "\n"


def main(argv=None) -> int:
    # Windows 控制台默认 GBK/cp1252，直接打印中文或符号会 UnicodeEncodeError
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (AttributeError, ValueError):
                pass

    ap = argparse.ArgumentParser(description="朱雀 AI 味 · 本地句法指纹体检")
    ap.add_argument("--dir", default=None, help="文章工作区目录（默认最新一篇）")
    ap.add_argument("--file", default=None, help="直接给 article.md 路径")
    ap.add_argument("--json", action="store_true", help="输出机读 JSON")
    ap.add_argument("--save", action="store_true", help="写 <workspace>/assets/deai-report.md")
    ap.add_argument("--emit-text", default=None,
                    help="把清洗后的检测纯文本写到该路径（相对 workspace 或绝对路径）")
    args = ap.parse_args(argv)

    ws = None
    if args.file:
        md_path = Path(args.file)
        ws = md_path.parent if (md_path.parent / "meta.json").exists() else None
    else:
        try:
            ws = workspace_mod.resolve_workspace(args.dir)
        except FileNotFoundError as e:
            print(f"✗ {e}")
            return 1
        md_path = ws / "article.md"

    if not md_path.exists():
        print(f"✗ 找不到文章：{md_path}")
        return 1

    raw = md_path.read_text(encoding="utf-8")
    text = clean_detection_text(raw)
    m = compute_metrics(text)
    findings = build_findings(m)

    if args.emit_text:
        out = Path(args.emit_text)
        if not out.is_absolute() and ws is not None:
            out = ws / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"✓ 检测纯文本已写出：{out}（{len(text)} 字）")

    if args.json:
        print(json.dumps({"metrics": m, "findings": findings}, ensure_ascii=False, indent=2))
    else:
        report = render_report(m, findings)
        print(report)
        if args.save and ws is not None:
            out = ws / "assets" / "deai-report.md"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(report, encoding="utf-8")
            print(f"✓ 已保存：{out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
