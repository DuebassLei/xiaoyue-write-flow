#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""质检文章：标题/字数/违禁词/AI 腔/图片/段落等结构化检查。

--fix 会对「规则确定」的问题做自动修复（超出风格上限的标点、行尾空格、空 alt、超长段拆分），
写入前备份 article.md.bak，并打印 diff；长句不建议自动断，只给清单。
"""
import argparse
import difflib
import hashlib
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import console as console_mod  # noqa: E402
console_mod.setup()
from lib import workspace, markdown, validators, style as style_mod, state as state_mod, deai_tone  # noqa: E402

_SYMBOL = {"error": "✗", "warn": "!", "info": "·"}
_FENCE = re.compile(r"^[ \t]*(?:>[ \t]*)*(`{3,}|~{3,})(.*)")
_SPECIAL = re.compile(r"^\s*(#{1,6}\s|>|\||[-*+]\s|\d+[.)]\s|!\[)")
_PUNCTUATION = re.compile(
    r"(?P<protected>"
    r"^(?: {4}|\t)[^\r\n]*"                      # 缩进代码
    r"|(?<!`)(?P<ticks>`+)(?!`)[\s\S]*?(?<!`)(?P=ticks)(?!`)"
    r"|\\[^\r\n]|<!--[\s\S]*?(?:-->|\Z)|<[^<>\r\n]+>"
    r"|^[ \t]*(?:>[ \t]*)*\[[^\]\r\n]+\]:[^\r\n]*"  # 引用式链接定义
    r"|!\[[^\]\r\n]*\](?=\()|\[![A-Za-z]+\]|!(?=\[)"
    r"|\[[^\]\r\n]*\]\[[^\]\r\n]*\]"              # 引用式链接标记
    r"|(?<=\])\((?:\\.|[^()\\\r\n]|\([^()\r\n]*\))*\)"
    r"|(?i:[a-z][a-z0-9+.-]*://|www\.)[^\s<>\"'`\]}，。！？、；：]+"
    r")|(?P<max_exclamation>[！!])|(?P<max_dashes>——|—)",
    re.M,
)
_PUNCTUATION_FIXES = {
    "max_exclamation": ("感叹号→句号", "。"),
    "max_dashes": ("破折号→逗号", "，"),
}


def _split_fenced(text):
    """按代码围栏切分，返回 [(是否代码块, 文本)]。"""
    parts, buf, fence = [], [], None
    for line in text.splitlines(keepends=True):
        match = _FENCE.match(line)
        if fence:
            buf.append(line)
            if match and match[1].startswith(fence) and not match[2].strip():
                parts.append((True, "".join(buf)))
                buf, fence = [], None
        else:
            if match:
                if buf:
                    parts.append((False, "".join(buf)))
                    buf = []
                fence = match[1]
            buf.append(line)
    if buf:
        parts.append((fence is not None, "".join(buf)))
    return parts


def _plain_len(text):
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    t = re.sub(r"[`*_>\-|#]", "", t)
    return len(re.sub(r"\s", "", t))


def _split_long_paragraphs(chunk, max_para, changes):
    """把超长段落按句切分成多个 <= max_para 的段落（只插空行，不改字）。"""
    parts = re.split(r"(\n\s*\n)", chunk)
    out = []
    for part in parts:
        if not part:
            continue
        if re.fullmatch(r"\n\s*\n", part):
            out.append(part)
            continue
        p = part.strip("\n")
        if not p:
            out.append(part)
            continue
        lead = part[:len(part) - len(part.lstrip("\n"))]
        trail = part[len(part.rstrip("\n")):]
        if _SPECIAL.match(p) or _plain_len(p) <= max_para:
            out.append(part)
            continue
        sents = re.findall(r".+?[。！？…]+|.+$", p, re.S)
        groups, cur = [], ""
        for s in sents:
            if cur and _plain_len(cur + s) > max_para:
                groups.append(cur.strip())
                cur = s
            else:
                cur += s
        if cur.strip():
            groups.append(cur.strip())
        if len(groups) > 1:
            changes["拆分超长段"] += 1
            out.append(lead + "\n\n".join(groups) + trail)
        else:
            out.append(part)
    return "".join(out)


def _fix_punctuation(chunk, remaining, changes):
    def replace(match):
        rule = match.lastgroup
        if rule in remaining:
            if remaining[rule] == 0:
                label, replacement = _PUNCTUATION_FIXES[rule]
                changes[label] += 1
                return replacement
            remaining[rule] -= 1
        return match[0]

    return _PUNCTUATION.sub(replace, chunk)


def _fix_prose(chunk, style, changes):
    max_para = int((style.get("rhythm") or {}).get("max_para_chars") or 0)
    out_lines = []
    for line in chunk.splitlines(keepends=True):
        raw = line.rstrip("\r\n")
        ending = line[len(raw):]
        new = raw.rstrip()
        if new != raw:
            changes["清理行尾空格"] += 1

        def _alt(m):
            name = Path(m.group(1)).stem.replace("_", " ").strip() or "配图"
            changes["补齐图片 alt"] += 1
            return f"![{name}]({m.group(1)})"

        new = re.sub(r"!\[\]\(([^)]+)\)", _alt, new)
        out_lines.append(new + ending)
    chunk = "".join(out_lines)
    if max_para > 0 and chunk.strip():
        chunk = _split_long_paragraphs(chunk, max_para, changes)
    return chunk


def _apply_fixes(text, style):
    changes = Counter()
    tone = style.get("tone") or {}
    remaining = {}
    for rule in _PUNCTUATION_FIXES:
        limit = tone.get(rule)
        if limit is not None:
            limit = int(limit)
            if limit >= 0:
                remaining[rule] = limit

    out = []
    for is_code, chunk in _split_fenced(text):
        if not is_code:
            if remaining:
                chunk = _fix_punctuation(chunk, remaining, changes)
            chunk = _fix_prose(chunk, style, changes)
        out.append(chunk)
    return "".join(out), changes


def _report(findings):
    stats = validators.summarize(findings)
    for level, code, msg in findings:
        print(f"  {_SYMBOL.get(level, '·')} [{level}] {code}: {msg}")
    return stats


def main():
    ap = argparse.ArgumentParser(description="文章质检")
    ap.add_argument("--dir", default=None, help="文章工作区目录（默认最新一篇）")
    ap.add_argument("--platform", default=None, help="目标平台")
    ap.add_argument("--style", default=None, help="写作风格 id（默认取文章 meta，缺省用默认风格）")
    ap.add_argument("--fix", action="store_true", help="自动修复标点/行尾空格/空 alt/超长段")
    ap.add_argument("--dry-run", action="store_true", help="配合 --fix：只打印 diff，不写文件")
    args = ap.parse_args()

    try:
        ws = workspace.resolve_workspace(args.dir)
    except FileNotFoundError as e:
        print(f"✗ {e}")
        raise SystemExit(1)
    meta = workspace.load_meta(ws)
    platform = args.platform or meta.get("platform") or "wechat"
    style_warn = None
    try:
        style = style_mod.resolve(args.style or meta.get("style"))
    except FileNotFoundError as e:
        # 不再静默回退：明确记录「请求风格 → 实际风格」，并注入 warn 发现项
        print(f"[警告] {e}，改用默认风格")
        style_warn = str(e)
        style = style_mod.resolve()

    article = ws / "article.md"
    if not article.exists():
        print(f"✗ 缺少文章源文件：{article}\n  请先写作，或运行 python scripts/new_article.py --title \"...\"")
        raise SystemExit(1)
    old_text = article.read_text(encoding="utf-8")

    if args.fix:
        new_text, changes = _apply_fixes(old_text, style)
        if new_text == old_text:
            print("✓ 没有可自动修复的问题")
        else:
            diff = difflib.unified_diff(
                old_text.splitlines(), new_text.splitlines(),
                fromfile="article.md", tofile="article.md（自动修复后）", lineterm="")
            print("\n".join(diff))
            print("-" * 52)
            print("修复统计：" + "，".join(f"{k} {v} 处" for k, v in changes.items()))
            if args.dry_run:
                print("（--dry-run：未写入文件）")
            else:
                (ws / "article.md.bak").write_text(old_text, encoding="utf-8")
                article.write_text(new_text, encoding="utf-8")
                print(f"已写入 article.md，原稿备份在 {ws / 'article.md.bak'}")
            old_text = new_text

    # 正文在上一轮质检后被改过 → 回退到 draft_written，提醒重新走流程
    _meta_pre = workspace.load_meta(ws)
    _sha = hashlib.sha256(old_text.encode("utf-8")).hexdigest()
    if (_meta_pre.get("workflow_article_sha")
            and _meta_pre["workflow_article_sha"] != _sha
            and state_mod.rank(state_mod.current(_meta_pre)) > state_mod.rank("draft_written")):
        workspace.update_meta(ws, **state_mod.advance(_meta_pre, "draft_written"))
        print("[提示] 正文在上次质检后被改动，工作流状态回到 draft_written")

    blocks = markdown.parse(old_text)
    findings = validators.validate(blocks, platform=platform, style=style, workspace=ws)
    if style_warn:
        findings.append(("warn", "style-missing",
                         f"{style_warn}；本次实际使用默认风格「{style.get('label', style.get('id'))}」，"
                         f"请用 python scripts/new_article.py 指定有效风格或修正 meta.json 的 style 字段"))
    stats = _report(findings)

    # 去 AI 味轻量预检（只提示，不计入 findings、不影响通过与否）：
    # 三层去 AI 味（skills/lieflat-less-ai-tone）的脚本层 A 级命中，真正的流程按需走 deai_tone.py
    hint = deai_tone.quick_hint(old_text, ws)
    if hint:
        print(f"  · [提示] {hint}")

    # 长句只给建议，不自动断句（自动断句容易把节奏改平）
    max_sent = int((style.get("rhythm") or {}).get("max_sentence_chars") or 0)
    if max_sent > 0:
        longs = []
        for b in blocks:
            if b["type"] in ("p", "quote", "golden", "callout"):
                seg = validators.block_text(b)
                for s in re.split(r"[。！？!?…]+", seg):
                    if len(s.strip()) > max_sent:
                        longs.append(s.strip())
        if longs:
            print(f"  · [建议] {len(longs)} 句超过 {max_sent} 字，需手动断句（不自动改）：")
            for s in longs[:3]:
                print(f"      {s[:32]}…")

    style_label = style.get("label") or style.get("id")
    print("-" * 52)
    print(f"质检：{ws.name}  （平台：{platform} / 风格：{style_label}）")
    ok = validators.passed(findings)
    print(f"结果：{'通过（无阻断项）' if ok else '存在阻断项，请先修复'}  "
          f"| error={stats['error']} warn={stats['warn']} info={stats['info']}")
    if ok:
        _meta = workspace.load_meta(ws)
        if state_mod.rank(state_mod.current(_meta)) < state_mod.rank("draft_written"):
            _meta = state_mod.advance(_meta, "draft_written")
        _meta = state_mod.reach(_meta, "validated")
        _meta["workflow_article_sha"] = hashlib.sha256(old_text.encode("utf-8")).hexdigest()
        workspace.update_meta(ws, **_meta)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
