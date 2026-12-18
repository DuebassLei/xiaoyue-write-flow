# -*- coding: utf-8 -*-
"""轻量质检：对解析后的 blocks 做结构化检查 + 按风格包做风格质检。

规则集保持聚焦、可维护；每条规则返回 (level, code, message)。
level: error(阻断推送) / warn(建议修改) / info(提示)

风格质检由 references/styles/*.json 驱动：不传 style 时只跑通用规则，
传了则额外检查人称、句长、节奏、结构、语气与风格词表。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import List, Dict, Any, Tuple

from . import figures, repurpose_sim, research, xhs_cards

# 平台违禁/高风险词（可按需扩展）
BANNED_WORDS = ["逼氪", "震惊", "惊呆了", "马上删", "再不看就没了", "永久破解", "100%有效", "全网最全"]
# 常见 AI 八股腔，建议清理
AI_CLICHES = ["赋能", "抓手", "闭环", "颗粒度", "底层逻辑", "综上所述", "总而言之", "众所周知"]
# 人味基线用高危套话：只保留真正有「AI 味」的表达。
# 「此外/然而/因此/首先/其次/最后/事实上」是正常连接词，不再算高危，避免短文本密度失真。
HIGH_RISK_WORDS = [
    "值得注意的是", "值得一提的是", "总而言之", "综上所述", "总的来说",
    "某种程度上", "在一定程度上", "归根结底", "说到底",
    "不仅仅是", "不只是", "更是", "真正的", "所谓的", "与此同时", "除此之外",
    "无论是", "让我们", "我们不妨", "拥抱", "赋能", "抓手", "闭环", "颗粒度", "底层逻辑", "心智",
    "重新定义", "未来已来", "值得我们", "深刻地", "极大地",
]
# 少于该字数时不做「每千字套话密度」判断：样本太短，密度会被放大成噪声
RISK_MIN_CHARS = 200

# 风格包缺省阈值（风格 JSON 可直接覆盖任意一项）
STYLE_DEFAULTS: Dict[str, Dict[str, Any]] = {
    "person": {"perspective": "first", "reader": "", "forbidden_self": []},
    "rhythm": {"max_sentence_chars": 0, "max_para_chars": 0,
               "short_sentence_chars": 20, "min_short_ratio": 0.0},
    "structure": {"h2_min": 0, "h2_max": 0, "opening_max_chars": 0,
                  "require_closing_cta": False},
    "tone": {"max_emoji": -1, "max_exclamation": -1, "max_dashes": -1},
    "texture": {"min_sentence_cv": 0, "digits_per_1000_min": 0, "max_risk_per_1000": 0},
    "lexicon": {"avoid": []},
    "emphasis": {"per_section_min": 1},
}

_SENT_SPLIT_RE = re.compile(r"[。！？!?…]+")
_EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]")
_CTA_WORDS = ["留言", "评论", "收藏", "转发", "关注", "试试", "告诉我", "聊聊", "问我", "回我",
              "先挑", "先试", "先做", "先用", "不妨", "建议你"]


def iter_blocks(blocks: List[Dict[str, Any]]):
    """递归遍历 blocks（callout 内部还有嵌套块）。"""
    for b in blocks:
        yield b
        if b["type"] == "callout":
            yield from iter_blocks(b.get("blocks") or [])


def _plain_text(blocks: List[Dict[str, Any]]) -> str:
    parts = []

    def walk(items):
        for b in items:
            t = b["type"]
            if t in ("title", "h2", "h3"):
                parts.append(b["text"])
            elif t in ("p", "quote", "golden"):
                parts.append("".join(r.get("text", "") for r in b["runs"]))
            elif t in ("ul", "ol"):
                for it in b["items"]:
                    parts.append("".join(r.get("text", "") for r in it))
            elif t == "callout":
                walk(b.get("blocks") or [])

    walk(blocks)
    return "\n".join(parts)


def _cjk_count(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text))


def _body_text(blocks: List[Dict[str, Any]]) -> str:
    """去掉标题/图片/代码后的正文文本，用于判断是否为空。"""
    parts = []

    def walk(items):
        for b in items:
            t = b["type"]
            if t in ("p", "quote", "golden"):
                parts.append("".join(r.get("text", "") for r in b.get("runs") or []))
            elif t in ("ul", "ol"):
                for it in b.get("items") or []:
                    parts.append("".join(r.get("text", "") for r in it))
            elif t == "callout":
                walk(b.get("blocks") or [])

    walk(blocks)
    return "\n".join(parts)


def _latin_words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9]+", text))


def _paragraphs(blocks: List[Dict[str, Any]]) -> List[str]:
    out = []

    def walk(items):
        for b in items:
            t = b["type"]
            if t in ("p", "quote", "golden"):
                seg = "".join(r.get("text", "") for r in b["runs"]).strip()
                if seg:
                    out.append(seg)
            elif t in ("ul", "ol"):
                for it in b["items"]:
                    seg = "".join(r.get("text", "") for r in it).strip()
                    if seg:
                        out.append(seg)
            elif t == "callout":
                walk(b.get("blocks") or [])

    walk(blocks)
    return out


_EMPHASIS_BLOCK_TYPES = ("p", "quote", "callout", "golden", "ul", "ol")


def _iter_runs(block: Dict[str, Any]):
    if block["type"] in ("ul", "ol"):
        for item in block["items"]:
            for run in item:
                yield run
    elif block["type"] == "callout":
        for child in block.get("blocks") or []:
            yield from _iter_runs(child)
    else:
        for run in block.get("runs") or []:
            yield run


def block_text(block: Dict[str, Any]) -> str:
    """取一个块（含 callout 嵌套）的全部纯文本，供句长/收尾等规则复用。"""
    return " ".join(r.get("text", "") for r in _iter_runs(block))


def image_sources(blocks: List[Dict[str, Any]]):
    """产出全部图片源（块级 + 行内 run，含 callout 嵌套）的 {src, alt}。"""
    def from_runs(runs):
        for r in runs or []:
            if r.get("image"):
                yield {"src": r["image"], "alt": r.get("text", "")}

    for b in iter_blocks(blocks):
        if b["type"] == "img":
            yield {"src": b.get("src", ""), "alt": b.get("alt", "")}
        elif b["type"] in ("ul", "ol"):
            for it in b["items"]:
                yield from from_runs(it)
        else:
            yield from from_runs(b.get("runs"))


def _has_emphasis(blocks: List[Dict[str, Any]]) -> bool:
    """块里是否有加粗或高亮的行内 run（代码 run 与 code 块不算强调）。"""
    for b in blocks:
        if b["type"] not in _EMPHASIS_BLOCK_TYPES:
            continue
        for run in _iter_runs(b):
            if run.get("code"):
                continue
            if run.get("bold") or run.get("highlight"):
                return True
    return False


def _emphasis_findings(blocks: List[Dict[str, Any]],
                       emphasis: Dict[str, Any]) -> List[Tuple[str, str, str]]:
    """每个有正文的 h2 节至少 1 处加粗或高亮；没有 h2 时检查整体正文。

    金句卡不参与判定，也不要求出现。
    """
    per_section = int(emphasis.get("per_section_min", 1) or 0)
    if per_section <= 0:
        return []
    sections: List[Dict[str, Any]] = []
    for b in blocks:
        if b["type"] == "h2":
            sections.append({"title": b["text"], "blocks": []})
        elif sections:
            sections[-1]["blocks"].append(b)
    if not sections:
        body = [b for b in blocks if b["type"] in _EMPHASIS_BLOCK_TYPES]
        if body and not _has_emphasis(body):
            return [("info", "emphasis-body",
                     "全文没有 **加粗** 或 ==高亮==，关键判断句建议强调 1 处")]
        return []
    findings: List[Tuple[str, str, str]] = []
    for sect in sections:
        body = [b for b in sect["blocks"] if b["type"] in _EMPHASIS_BLOCK_TYPES]
        if body and not _has_emphasis(body):
            findings.append(("info", "emphasis-section",
                             f"小节『{sect['title'][:16]}』没有 **加粗** 或 ==高亮==，"
                             f"关键句建议强调 {per_section} 处"))
    return findings


def _sentences(paragraphs: List[str]) -> List[str]:
    out = []
    for p in paragraphs:
        for s in _SENT_SPLIT_RE.split(p):
            s = s.strip(" \t，,、；;：:")
            if s:
                out.append(s)
    return out


def _sect(style: Dict[str, Any], name: str) -> Dict[str, Any]:
    merged = dict(STYLE_DEFAULTS.get(name, {}))
    merged.update((style or {}).get(name) or {})
    return merged


def _style_findings(blocks: List[Dict[str, Any]], text: str,
                    style: Dict[str, Any]) -> List[Tuple[str, str, str]]:
    """按风格包检查人设、句式节奏、结构与语气。"""
    findings: List[Tuple[str, str, str]] = []
    person = _sect(style, "person")
    rhythm = _sect(style, "rhythm")
    structure = _sect(style, "structure")
    tone = _sect(style, "tone")
    lexicon = _sect(style, "lexicon")
    paragraphs = _paragraphs(blocks)
    sentences = _sentences(paragraphs)

    # 1. 人称一致性
    perspective = person.get("perspective", "first")
    first_n = text.count("我")
    if perspective == "first" and first_n < 2:
        findings.append(("info", "style-person",
                         f"风格要求第一人称在场，但正文只出现 {first_n} 次『我』"))
    elif perspective == "neutral" and first_n > 5:
        findings.append(("info", "style-person",
                         f"中性视角下正文出现 {first_n} 次『我』，建议改为第三人称叙述"))
    for w in person.get("forbidden_self") or []:
        if w in text:
            findings.append(("warn", "style-self", f"风格禁用自称：『{w}』"))

    # 2. 读者称呼
    reader = person.get("reader") or ""
    if reader and reader not in text:
        findings.append(("info", "style-reader",
                         f"全文未出现读者称呼『{reader}』，像在自说自话"))

    # 3. 长句
    max_sent = int(rhythm.get("max_sentence_chars") or 0)
    if max_sent > 0:
        longs = [s for s in sentences if len(s) > max_sent]
        if longs:
            worst = max(longs, key=len)
            findings.append(("warn", "style-sentence",
                             f"{len(longs)} 句超过 {max_sent} 字（最长 {len(worst)} 字），建议断句：{worst[:24]}…"))

    # 4. 长段
    max_para = int(rhythm.get("max_para_chars") or 0)
    if max_para > 0:
        longs = [p for p in paragraphs if len(p) > max_para]
        if longs:
            worst = max(longs, key=len)
            findings.append(("warn", "style-para",
                             f"{len(longs)} 段超过 {max_para} 字（最长 {len(worst)} 字），建议拆成短段：{worst[:20]}…"))

    # 5. 短句占比（节奏）
    min_ratio = float(rhythm.get("min_short_ratio") or 0.0)
    short_chars = int(rhythm.get("short_sentence_chars") or 20)
    if min_ratio > 0 and len(sentences) >= 6:
        ratio = sum(1 for s in sentences if len(s) <= short_chars) / len(sentences)
        if ratio < min_ratio:
            findings.append(("info", "style-rhythm",
                             f"短句（≤{short_chars} 字）占比 {ratio:.0%}，低于风格要求 {min_ratio:.0%}，读起来偏拖"))

    # 6. 小节结构
    h2 = sum(1 for b in blocks if b["type"] == "h2")
    h2_min = int(structure.get("h2_min") or 0)
    h2_max = int(structure.get("h2_max") or 0)
    if h2_max and not (h2_min <= h2 <= h2_max):
        findings.append(("info", "style-structure",
                         f"小节标题 {h2} 个，风格建议 {h2_min}~{h2_max} 个"))

    # 7. 开头钩子
    open_max = int(structure.get("opening_max_chars") or 0)
    first_p = next((b for b in blocks if b["type"] == "p"), None)
    if open_max > 0 and first_p:
        seg = "".join(r.get("text", "") for r in first_p["runs"]).strip()
        if len(seg) > open_max:
            findings.append(("info", "style-opening",
                             f"开篇 {len(seg)} 字，风格要求 ≤{open_max} 字，钩子出现太慢"))

    # 8. 结尾收束
    if structure.get("require_closing_cta"):
        closers = [b for b in blocks if b["type"] in ("p", "quote", "callout", "golden", "ul", "ol")]
        if closers:
            last = closers[-1]
            seg = block_text(last)
            has_cta = ("？" in seg or "?" in seg) or any(w in seg for w in _CTA_WORDS)
            if not has_cta:
                findings.append(("info", "style-closing",
                                 "结尾没有互动或行动引导，风格要求收束到『下一步/提问』"))

    # 9. emoji 用量
    max_emoji = int(tone.get("max_emoji") if tone.get("max_emoji") is not None else -1)
    if max_emoji >= 0:
        used = len(_EMOJI_RE.findall(text))
        if used > max_emoji:
            findings.append(("warn", "style-emoji",
                             f"正文用了 {used} 个 emoji，风格上限 {max_emoji} 个"))

    # 9.1 标点克制（感叹号 / 破折号）
    max_excl = int(tone.get("max_exclamation") if tone.get("max_exclamation") is not None else -1)
    if max_excl >= 0:
        used = text.count("！") + text.count("!")
        if used > max_excl:
            findings.append(("warn", "style-punctuation",
                             f"正文用了 {used} 个感叹号，风格上限 {max_excl} 个（情绪靠事实，不靠标点）"))
    max_dash = int(tone.get("max_dashes") if tone.get("max_dashes") is not None else -1)
    if max_dash >= 0:
        used = len(re.findall(r"——|—", text))
        if used > max_dash:
            findings.append(("warn", "style-punctuation",
                             f"正文用了 {used} 处破折号，风格上限 {max_dash} 处"))

    # 10. 风格词表（与通用 AI 腔 / 高危套话规则去重，避免同一词报两次）
    for w in lexicon.get("avoid") or []:
        if w in AI_CLICHES or w in HIGH_RISK_WORDS:
            continue
        if w in text:
            findings.append(("warn", "style-lexicon", f"风格禁用表达：『{w}』"))

    # 11. 人味基线（蒸馏 / 内置风格包的 texture 段）
    texture = _sect(style, "texture")
    body_chars = len(re.findall(r"[^\s]", text))
    k = body_chars / 1000.0
    min_cv = float(texture.get("min_sentence_cv") or 0)
    if min_cv > 0 and len(sentences) >= 8:
        lens = [len(s) for s in sentences]
        mean = sum(lens) / len(lens)
        if mean:
            var = sum((x - mean) ** 2 for x in lens) / len(lens)
            cv = (var ** 0.5) / mean
            if cv < min_cv:
                findings.append(("info", "style-cv",
                                 f"句长变异系数 {cv:.2f}，低于风格基线 {min_cv}，句子太整齐"))

    digits_min = float(texture.get("digits_per_1000_min") or 0)
    if digits_min > 0 and k > 0:
        density = len(re.findall(r"\d", text)) / k
        if density < digits_min:
            findings.append(("info", "style-specificity",
                             f"数字密度 {density:.1f}/千字，低于风格基线 {digits_min}，具体度不足"))

    risk_max = float(texture.get("max_risk_per_1000") or 0)
    if risk_max > 0 and k > 0 and body_chars >= RISK_MIN_CHARS:
        # AI_CLICHES 已由通用规则报告，这里不重复计入，避免同一句话两条告警
        hits = [w for w in HIGH_RISK_WORDS if w in text and w not in AI_CLICHES]
        total = sum(text.count(w) for w in hits)
        density = total / k
        if density > risk_max:
            top = "、".join(hits[:5]) if hits else "多为 AI 套话"
            findings.append(("warn", "style-risk",
                             f"高危套话密度 {density:.2f}/千字，超过风格基线上限 {risk_max}（{top}）"))

    return findings


def validate(blocks: List[Dict[str, Any]], platform: str = "wechat",
             style: Dict[str, Any] | None = None,
             workspace=None) -> List[Tuple[str, str, str]]:
    findings: List[Tuple[str, str, str]] = []
    text = _plain_text(blocks)
    title = next((b["text"] for b in blocks if b["type"] == "title"), "")
    cjk = _cjk_count(text)

    # 1. 标题长度
    if not title:
        findings.append(("error", "title-missing", "缺少一级标题（# 标题）"))
    elif platform == "wechat":
        if len(title) > 26:
            findings.append(("warn", "title-long", f"标题 {len(title)} 字，微信列表易折叠，建议 ≤26 字"))
    elif platform == "xiaohongshu":
        if len(title) > 20:
            findings.append(("warn", "title-long-xs", f"小红书标题 {len(title)} 字，建议 ≤20 字"))

    # 2. 正文非空与篇幅（标题/小标题/代码不算正文；英文等非中文正文不误报 empty）
    body_text = _body_text(blocks)
    has_body = bool(re.search(r"[A-Za-z0-9\u4e00-\u9fff]", body_text))
    if not has_body:
        findings.append(("error", "empty", "正文为空（只有标题、图片或代码块不算正文）"))
    elif platform == "wechat":
        if cjk > 1600:
            findings.append(("warn", "too-long", f"正文 {cjk} 汉字，偏长，建议 950~1300 提升完读率"))
        elif 0 < cjk < 300:
            findings.append(("info", "short", f"正文仅 {cjk} 汉字，偏短"))
        elif cjk == 0 and _latin_words(body_text) < 60:
            findings.append(("info", "short", "正文篇幅较短，建议补充论据或案例"))
    elif platform == "xiaohongshu":
        # 小红书笔记正文上限 1000 字，经验区间 300~700 字（不计空白）
        body_len = len(re.sub(r"\s+", "", body_text))
        if body_len > 1000:
            findings.append(("warn", "xhs-body-long",
                             f"小红书正文 {body_len} 字，超过 1000 字上限，建议压到 300~700 字"))
        elif body_len > 700:
            findings.append(("info", "xhs-body-length",
                             f"小红书正文 {body_len} 字，偏长，建议 300~700 字"))
        elif body_len < 150:
            findings.append(("info", "xhs-body-short",
                             f"小红书正文 {body_len} 字，偏短，建议 300~700 字"))

    # 3. 违禁/高风险词
    for w in BANNED_WORDS:
        if w in text:
            findings.append(("error", "banned", f"命中违禁/高风险词：『{w}』"))

    # 4. AI 八股腔
    for w in AI_CLICHES:
        if w in text:
            findings.append(("warn", "ai-cliche", f"出现 AI 腔套话：『{w}』，建议改写"))

    # 5. 图片 alt / 题注 / 文件是否存在（块级与行内图片都检查）
    for item in image_sources(blocks):
        src = item.get("src") or ""
        if not item.get("alt"):
            findings.append(("info", "img-alt", f"图片缺 alt：{src}"))
        if workspace and src and not src.startswith(("http://", "https://", "data:")):
            if not (Path(workspace) / src).exists():
                findings.append(("error", "img-missing",
                                 f"图片文件不存在：{src}（正文会裂图，请补图或改用可访问路径）"))

    # 6. 段落过长（手机端阅读）；有风格包时由 style-para 按风格阈值接管
    style_para_max = int(_sect(style or {}, "rhythm").get("max_para_chars") or 0) if style else 0
    if style_para_max <= 0:
        for b in blocks:
            if b["type"] == "p":
                seg = "".join(r.get("text", "") for r in b["runs"])
                if len(seg) > 120:
                    findings.append(("info", "para-long", f"单段 {len(seg)} 字偏长，建议拆成 2~3 行短段"))

    # 7. 残留 Markdown（粗体可用；这里只提示标记没被解析/未成对）
    if re.search(r"\*\*[^*]+\*\*", text):
        findings.append(("info", "raw-md",
                         "正文出现未解析的 ** 标记：粗体支持，检查是否落在标题/代码里或没成对"))

    # 8. 强调密度（每个有正文的 h2 节至少 1 处加粗或高亮；不要求金句卡）
    findings.extend(_emphasis_findings(blocks, _sect(style or {}, "emphasis")))

    # 9. 风格质检（可选）
    if style:
        findings.extend(_style_findings(blocks, text, style))

    # 10. 素材核验：brief 占位、facts 待核、未标记的长段原文重合
    if workspace:
        findings.extend(research.findings_for_workspace(workspace))
        findings.extend(figures.stale_findings(workspace))
        for hit in research.find_overlaps(blocks, research.source_texts(workspace)):
            findings.append(("warn", "source-overlap",
                             f"与素材《{hit['source']}》连续重合 {research.MIN_OVERLAP_CHARS} 字："
                             f"『{hit['snippet'][:18]}…』；如为直接引用请用引用块并注明出处，否则改写"))

    # 11. 小红书图文方案：workspace 里有 assets/xhs-plan.json 时顺带质检
    if workspace and platform == "xiaohongshu":
        plan_path = Path(workspace) / xhs_cards.PLAN_REL
        if plan_path.exists():
            try:
                plan = json.loads(plan_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as e:
                findings.append(("error", "xhs-plan-json",
                                 f"assets/xhs-plan.json 不是合法 JSON：{e}"))
            else:
                findings.extend(xhs_cards.check_plan(plan))

    # 12. 一稿多平台：派生稿（xhs-plan / 串推）与母稿的相似度，>= 0.6 提示改写
    if workspace:
        findings.extend(repurpose_sim.check(workspace, blocks))

    if not findings:
        findings.append(("info", "ok", "未发现明显问题，可进入预览/推送"))
    return findings


def summarize(findings: List[Tuple[str, str, str]]) -> Dict[str, int]:
    stats = {"error": 0, "warn": 0, "info": 0}
    for level, _, _ in findings:
        stats[level] = stats.get(level, 0) + 1
    return stats


def passed(findings: List[Tuple[str, str, str]]) -> bool:
    return all(level != "error" for level, _, _ in findings)
