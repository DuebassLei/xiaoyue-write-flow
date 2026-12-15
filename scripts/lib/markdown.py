# -*- coding: utf-8 -*-
"""轻量 Markdown 解析：把文章源文件解析为平台无关的『块(block)』结构。

设计目标：解析结果与具体平台/主题解耦，渲染交给 renderer，
便于未来新增平台（公众号 / 小红书 / 其它）时复用同一份内容。

支持语法：
    # 标题              -> title
    ## 小节 / ### 子标题 -> h2 / h3
    普通段落            -> p
    > 引用              -> quote
    - 项 / * 项         -> ul
    1. 项               -> ol
    --- / ***           -> hr
    ![alt](src "题注")  -> img（src 可为相对 assets 的路径）
    **粗体** `代码` *斜体* [文字](链接) 行内混排
    ::: tip ... :::     -> callout（内部支持多段/列表；未闭合时在下一个块边界收束）
"""
from __future__ import annotations

import re
from typing import List, Dict, Any

_IMG_RE = re.compile(r"^!\[(?P<alt>[^\]]*)\]\((?P<src>[^)\s]+)(?:\s+\"(?P<cap>[^\"]*)\")?\)\s*$")
_INLINE_IMG_RE = re.compile(
    r"^!\[(?P<alt>[^\]]*)\]\((?P<src>[^)\s]+)(?:\s+\"(?P<cap>[^\"]*)\")?\)$")
_CALLOUT_RE = re.compile(r"^:::\s*(?P<variant>[A-Za-z]*)\s*$")
# 语言后允许带属性（如 ```js title="a.js"），属性忽略，只保留语言
_FENCE_RE = re.compile(r"^```\s*(?P<lang>[\w+#.-]*)(?P<attrs>.*)$")
_OL_RE = re.compile(r"^\d+\.\s+")
_UL_RE = re.compile(r"^[-*+]\s+")
_HR_RE = re.compile(r"^(?:-{3,}|\*{3,}|_{3,})\s*$")
_INLINE_RE = re.compile(
    r"(?P<image>!\[[^\]]*\]\([^)]*\))"
    r"|(?P<code>`[^`]+`)"
    r"|(?P<bold>\*\*[^*]+\*\*)"
    r"|(?P<highlight>==[^=]+==)"
    r"|(?P<underline>\+\+[^+]+\+\+)"
    r"|(?P<italic>\*[^*]+\*)"
    r"|(?P<link>\[[^\]]+\]\([^)]+\))"
)


def _parse_inline(text: str) -> List[Dict[str, Any]]:
    """把一行文本拆成带格式标记的 run 列表。"""
    runs: List[Dict[str, Any]] = []
    pos = 0
    for m in _INLINE_RE.finditer(text):
        if m.start() > pos:
            runs.append({"text": text[pos:m.start()]})
        if m.group("image"):
            parsed = _INLINE_IMG_RE.match(m.group("image"))
            if parsed:
                runs.append({
                    "text": parsed.group("alt") or "",
                    "image": parsed.group("src"),
                    "caption": parsed.group("cap") or "",
                })
            else:
                # 保底：不吞掉原文，交给渲染器按普通文本展示
                runs.append({"text": m.group("image")})
        elif m.group("code"):
            runs.append({"text": m.group("code")[1:-1], "code": True})
        elif m.group("bold"):
            runs.append({"text": m.group("bold")[2:-2], "bold": True})
        elif m.group("highlight"):
            runs.append({"text": m.group("highlight")[2:-2], "highlight": True})
        elif m.group("underline"):
            runs.append({"text": m.group("underline")[2:-2], "underline": True})
        elif m.group("italic"):
            runs.append({"text": m.group("italic")[1:-1], "italic": True})
        elif m.group("link"):
            label, url = re.match(r"\[([^\]]+)\]\(([^)]+)\)", m.group("link")).groups()
            runs.append({"text": label, "link": url})
        pos = m.end()
    if pos < len(text):
        runs.append({"text": text[pos:]})
    if not runs:
        runs.append({"text": ""})
    return runs


def _is_callout_boundary(line: str) -> bool:
    """未闭合 callout 的收束边界：遇到标题、代码围栏、分隔线或独占一行的图片就停。"""
    s = line.strip()
    if not s:
        return False
    return (
        s.startswith("# ") or s.startswith("## ") or s.startswith("### ")
        or s.startswith("```")
        or bool(_HR_RE.match(s))
        or bool(_IMG_RE.match(s))
    )


def parse(markdown_text: str) -> List[Dict[str, Any]]:
    """解析 Markdown 文本为 block 列表。"""
    lines = markdown_text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    blocks: List[Dict[str, Any]] = []
    para_buf: List[str] = []

    def flush_para():
        if para_buf:
            text = "".join(s.strip() for s in para_buf).strip()
            if text:
                blocks.append({"type": "p", "runs": _parse_inline(text)})
            para_buf.clear()

    i = 0
    n = len(lines)
    while i < n:
        raw = lines[i]
        line = raw.strip()

        if not line:
            flush_para()
            i += 1
            continue

        m_cl = _CALLOUT_RE.match(line)
        if m_cl:
            flush_para()
            variant = (m_cl.group("variant") or "tip").lower()
            i += 1
            body: List[str] = []
            while i < n:
                cur = lines[i]
                s = cur.strip()
                if s == ":::":  # 正常闭合
                    i += 1
                    break
                # 未闭合：遇到下一个 callout 或块级结构，就地收束，不吞掉后面的正文
                if _CALLOUT_RE.match(s) or _is_callout_boundary(cur):
                    break
                body.append(cur)
                i += 1
            blocks.append({
                "type": "callout",
                "variant": variant,
                "blocks": parse("\n".join(body)),
            })
            continue

        m_fence = _FENCE_RE.match(line)
        if m_fence:
            flush_para()
            lang = m_fence.group("lang") or ""
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            if i < n:  # 跳过闭合的 ```
                i += 1
            blocks.append({
                "type": "code",
                "lang": lang,
                "text": "\n".join(buf).rstrip("\n"),
            })
            continue

        if line.startswith("### "):
            flush_para()
            blocks.append({"type": "h3", "text": line[4:].strip()})
            i += 1
            continue
        if line.startswith("## "):
            flush_para()
            blocks.append({"type": "h2", "text": line[3:].strip()})
            i += 1
            continue
        if line.startswith("# "):
            flush_para()
            blocks.append({"type": "title", "text": line[2:].strip()})
            i += 1
            continue
        if _HR_RE.match(line):
            flush_para()
            blocks.append({"type": "hr"})
            i += 1
            continue

        m_img = _IMG_RE.match(line)
        if m_img:
            flush_para()
            blocks.append({
                "type": "img",
                "src": m_img.group("src"),
                "alt": m_img.group("alt") or "",
                "caption": m_img.group("cap") or "",
            })
            i += 1
            continue

        if line.startswith(">"):
            flush_para()
            quote_lines = []
            while i < n and lines[i].strip().startswith(">"):
                quote_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            first = quote_lines[0] if quote_lines else ""
            mq = re.match(r"^\[!(QUOTE|TIP|NOTE|WARN|TLDR|SUCCESS)\]\s*(.*)$", first, re.I)
            if mq:
                tag = mq.group(1).upper()
                inline_rest = mq.group(2).strip()
                rest = quote_lines[1:]
                body = " ".join(([inline_rest] if inline_rest else []) + rest).strip()
                if tag == "QUOTE":
                    blocks.append({"type": "golden", "runs": _parse_inline(body)})
                else:
                    blocks.append({
                        "type": "callout",
                        "variant": tag.lower(),
                        "blocks": [{"type": "p", "runs": _parse_inline(body)}],
                    })
            else:
                blocks.append({"type": "quote", "runs": _parse_inline(" ".join(quote_lines))})
            continue

        if _UL_RE.match(line):
            flush_para()
            items = []
            while i < n and _UL_RE.match(lines[i].strip()):
                items.append(_parse_inline(_UL_RE.sub("", lines[i].strip(), count=1)))
                i += 1
            blocks.append({"type": "ul", "items": items})
            continue

        if _OL_RE.match(line):
            flush_para()
            items = []
            while i < n and _OL_RE.match(lines[i].strip()):
                items.append(_parse_inline(_OL_RE.sub("", lines[i].strip(), count=1)))
                i += 1
            blocks.append({"type": "ol", "items": items})
            continue

        # 普通段落累积
        para_buf.append(raw)
        i += 1

    flush_para()
    return blocks


def extract_title(blocks: List[Dict[str, Any]], fallback: str = "未命名文章") -> str:
    for b in blocks:
        if b["type"] == "title":
            return b["text"]
    return fallback


def to_markdown(blocks: List[Dict[str, Any]]) -> str:
    """把 blocks 还原为 Markdown（供多平台改稿时使用）。"""
    out = []
    for b in blocks:
        t = b["type"]
        if t in ("title", "h2", "h3"):
            prefix = {"title": "# ", "h2": "## ", "h3": "### "}[t]
            out.append(prefix + b["text"])
        elif t == "p":
            out.append(_runs_to_text(b["runs"]))
        elif t == "quote":
            out.append("> " + _runs_to_text(b["runs"]))
        elif t == "golden":
            out.append("> [!QUOTE] " + _runs_to_text(b["runs"]))
        elif t == "callout":
            out.append("::: " + b.get("variant", "tip"))
            inner = to_markdown(b.get("blocks") or []).strip("\n")
            if inner:
                out.append("")
                out.append(inner)
            out.append(":::")
        elif t == "code":
            out.append("```" + b.get("lang", ""))
            out.append(b.get("text", ""))
            out.append("```")
        elif t == "ul":
            out.append("\n".join("- " + _runs_to_text(it) for it in b["items"]))
        elif t == "ol":
            out.append("\n".join(f"{k}. " + _runs_to_text(it) for k, it in enumerate(b["items"], 1)))
        elif t == "hr":
            out.append("---")
        elif t == "img":
            cap = f' "{b["caption"]}"' if b.get("caption") else ""
            out.append(f'![{b.get("alt", "")}]({b["src"]}{cap})')
        out.append("")
    return "\n".join(out)


def _runs_to_text(runs: List[Dict[str, Any]]) -> str:
    parts = []
    for r in runs:
        if r.get("image"):
            cap = f' "{r["caption"]}"' if r.get("caption") else ""
            parts.append(f'![{r.get("text", "")}]({r["image"]}{cap})')
            continue
        s = r["text"]
        if r.get("code"):
            s = f"`{s}`"
        elif r.get("bold"):
            s = f"**{s}**"
        elif r.get("highlight"):
            s = f"=={s}=="
        elif r.get("underline"):
            s = f"++{s}++"
        elif r.get("italic"):
            s = f"*{s}*"
        elif r.get("link"):
            s = f"[{s}]({r['link']})"
        parts.append(s)
    return "".join(parts)
