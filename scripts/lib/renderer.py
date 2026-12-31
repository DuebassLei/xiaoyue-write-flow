# -*- coding: utf-8 -*-
"""渲染器：把 block 列表按主题样式渲染为『全内联样式』的 HTML。

关键点：所有样式直接写在元素 style 属性上（不依赖 class/<style>），
这样复制到公众号编辑器、或经微信接口推送时都能原样保留格式。
该渲染逻辑与 site/assets/markdown.js 中的 JS 渲染器保持一致。
"""
from __future__ import annotations

import html
import re
from typing import List, Dict, Any

# 主题启用自动编号时，识别作者手写的「一｜标题 / 1｜标题」，避免输出「01 一｜标题」
_H2_MANUAL_NUM_RE = re.compile(r"^\s*(\d{1,2}|[一二三四五六七八九十]+)\s*[｜|]\s*(.+)$")


def _s(theme: Dict, key: str) -> str:
    return theme.get(key, "") or ""


def _escape(text: str) -> str:
    return html.escape(text, quote=False)


def _render_runs(runs: List[Dict[str, Any]], theme: Dict,
                 image_map: Dict[str, str] | None = None) -> str:
    image_map = image_map or {}
    out = []
    for r in runs:
        if r.get("image"):
            raw = r.get("image", "")
            src = html.escape(image_map.get(raw, raw), quote=True)
            alt = html.escape(r.get("text", ""), quote=True)
            out.append(f'<img src="{src}" alt="{alt}" style="{_s(theme, "img")}" />')
            continue
        text = _escape(r.get("text", ""))
        if not text:
            continue
        if r.get("code"):
            out.append(f'<code style="{_s(theme, "code")}">{text}</code>')
        elif r.get("bold"):
            out.append(f'<strong style="{_s(theme, "strong")}">{text}</strong>')
        elif r.get("highlight"):
            out.append(f'<span style="{_s(theme, "highlight")}">{text}</span>')
        elif r.get("underline"):
            out.append(f'<span style="{_s(theme, "underline")}">{text}</span>')
        elif r.get("italic"):
            out.append(f'<em style="{_s(theme, "em")}">{text}</em>')
        elif r.get("link"):
            out.append(f'<span style="{_s(theme, "a")}">{text}</span>')
        else:
            out.append(f'<span style="{_s(theme, "span")}">{text}</span>')
    return "".join(out)


def _render_callout_children(children: List[Dict[str, Any]], theme: Dict,
                             text_style: str,
                             image_map: Dict[str, str] | None = None) -> str:
    """渲染 callout 内部结构：保留多段、列表、引用与代码块，而不是压成一段。"""
    parts: List[str] = []
    for idx, child in enumerate(children):
        extra = "" if idx == 0 else "margin-top:.6em;"
        t = child.get("type")
        if t == "p":
            parts.append(
                f'<div style="{text_style}{extra}">{_render_runs(child["runs"], theme, image_map)}</div>')
        elif t in ("ul", "ol"):
            items = "".join(
                f'<li style="{_s(theme, "li")}">{_render_runs(it, theme, image_map)}</li>'
                for it in child.get("items") or []
            )
            parts.append(f'<{t} style="{_s(theme, t)}{extra}">{items}</{t}>')
        elif t == "quote":
            parts.append(
                f'<blockquote style="{_s(theme, "quote")}{extra}">'
                f'{_render_runs(child["runs"], theme, image_map)}</blockquote>')
        elif t == "code":
            parts.append(
                f'<pre style="{_s(theme, "codeblock")}{extra}">'
                f'<code style="{_s(theme, "codetext")}">{_escape(child.get("text", ""))}</code></pre>')
        elif t == "hr":
            parts.append(f'<hr style="{_s(theme, "hr")}{extra}" />')
        else:
            text = child.get("text") or "".join(
                r.get("text", "") for r in child.get("runs") or [])
            if text:
                parts.append(f'<div style="{text_style}{extra}">{_escape(text)}</div>')
    return "".join(parts)


def render_blocks(blocks: List[Dict[str, Any]], theme: Dict, image_map: Dict[str, str] | None = None,
                  interactive: bool = True) -> str:
    """渲染为内联样式 HTML 片段（不含外层 section）。

    interactive=False 用于公众号等不支持 JS 的渠道：不输出预览专用的交互控件。
    """
    image_map = image_map or {}
    parts: List[str] = []
    # 可选增强样式（主题未提供时自动回退到朴素渲染，保证向后兼容）
    has_h2num = bool(_s(theme, "h2num"))
    has_lead = bool(_s(theme, "lead"))
    hr_orn = _s(theme, "hrOrn")
    callouts = theme.get("callouts") or {}
    h2_idx = 0
    lead_done = False

    for b in blocks:
        t = b.get("type")
        if t == "title":
            parts.append(f'<h1 style="{_s(theme, "title")}">{_escape(b["text"])}</h1>')
        elif t == "h2":
            h2_idx += 1
            if has_h2num:
                manual = _H2_MANUAL_NUM_RE.match(b["text"])
                if manual:
                    num, text = manual.group(1), manual.group(2).strip()
                else:
                    num, text = f"{h2_idx:02d}", b["text"]
                parts.append(
                    f'<h2 style="{_s(theme, "h2")}">'
                    f'<span style="{_s(theme, "h2num")}">{_escape(num)}</span>'
                    f'<span style="{_s(theme, "h2text")}">{_escape(text)}</span>'
                    f'</h2>'
                )
            else:
                parts.append(f'<h2 style="{_s(theme, "h2")}">{_escape(b["text"])}</h2>')
        elif t == "h3":
            parts.append(f'<h3 style="{_s(theme, "h3")}">{_escape(b["text"])}</h3>')
        elif t == "p":
            # 首段作为『导语』强调（仅在主题提供 lead 样式时启用）
            if has_lead and not lead_done:
                parts.append(f'<p style="{_s(theme, "lead")}">{_render_runs(b["runs"], theme, image_map)}</p>')
                lead_done = True
            else:
                parts.append(f'<p style="{_s(theme, "p")}">{_render_runs(b["runs"], theme, image_map)}</p>')
        elif t == "quote":
            parts.append(f'<blockquote style="{_s(theme, "quote")}">{_render_runs(b["runs"], theme, image_map)}</blockquote>')
        elif t == "callout":
            variant = b.get("variant") or "tip"
            cv = callouts.get(variant) or callouts.get("tip") or {}
            tag = cv.get("tag", "提示")
            body = _render_callout_children(
                b.get("blocks") or [], theme, cv.get("text", ""), image_map)
            parts.append(
                f'<div style="{cv.get("wrap", "")}">'
                f'<div style="{cv.get("label", "")}">{_escape(tag)}</div>'
                f'{body}'
                f'</div>'
            )
        elif t == "code":
            lang = (b.get("lang") or "").strip()
            code_text = b.get("text", "")
            if lang.lower() in ("prompt", "提示词"):
                # 提示词卡片：白底标题栏（标签 + 复制按钮）+ 深色正文面板
                # 「复制提示词」依赖预览页 JS，非交互渠道（公众号）不输出
                copy_btn = (
                    f'<span class="xy-copy" style="{_s(theme, "promptbtn")}">复制提示词</span>'
                    if interactive else ""
                )
                parts.append(
                    f'<div style="{_s(theme, "promptcard")}">'
                    f'<div style="{_s(theme, "prompthead")}">'
                    f'<div style="{_s(theme, "promptlabel")}">提示词</div>'
                    f'{copy_btn}'
                    f'</div>'
                    f'<pre class="xy-prompt-body" style="{_s(theme, "promptbody")}">{_escape(code_text)}</pre>'
                    f'</div>'
                )
            else:
                # 代码块：深色圆角面板，横向滚动、不换行、无语言标签
                parts.append(
                    f'<pre style="{_s(theme, "codeblock")}"><code style="{_s(theme, "codetext")}">{_escape(code_text)}</code></pre>'
                )
        elif t == "golden":
            parts.append(
                f'<div style="{_s(theme, "golden")}">'
                f'<div style="{_s(theme, "goldenText")}">{_render_runs(b["runs"], theme, image_map)}</div>'
                f'</div>'
            )
        elif t == "ul":
            items = "".join(
                f'<li style="{_s(theme, "li")}">{_render_runs(it, theme, image_map)}</li>' for it in b["items"]
            )
            parts.append(f'<ul style="{_s(theme, "ul")}">{items}</ul>')
        elif t == "ol":
            items = "".join(
                f'<li style="{_s(theme, "li")}">{_render_runs(it, theme, image_map)}</li>' for it in b["items"]
            )
            parts.append(f'<ol style="{_s(theme, "ol")}">{items}</ol>')
        elif t == "hr":
            if hr_orn:
                parts.append(f'<div style="{hr_orn}">· · ·</div>')
            else:
                parts.append(f'<hr style="{_s(theme, "hr")}" />')
        elif t == "img":
            src = image_map.get(b["src"], b["src"])
            dims = f' width="{int(b["w"])}" height="{int(b["h"])}"' if b.get("w") and b.get("h") else ""
            img = f'<img src="{html.escape(src, quote=True)}"{dims} alt="{html.escape(b.get("alt", ""), quote=True)}" style="{_s(theme, "img")}" />'
            if b.get("caption"):
                img += f'<span style="{_s(theme, "caption")}">{_escape(b["caption"])}</span>'
            parts.append(img)
    return "\n".join(parts)


def render_article(blocks: List[Dict[str, Any]], theme: Dict, image_map: Dict[str, str] | None = None,
                   interactive: bool = True) -> str:
    """渲染完整文章：外层 section 承载页面底色与留白，便于整段复制/推送。"""
    inner = render_blocks(blocks, theme, image_map, interactive)
    return f'<section style="{_s(theme, "page")}">\n{inner}\n</section>'
