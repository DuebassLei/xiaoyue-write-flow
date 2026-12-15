#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""开头横幅（公众号文首 1246×220）· 纯代码 SVG 生成。

用法：
    python skills/opening-banner/scripts/banner_svg.py --dir <workspace>
    python ... --dir <workspace> --title "主标题" --subtitle "副题" --keyword "词1" --keyword "词2"
    python ... --dir <workspace> --spec assets/banner-spec.json

产物：<workspace>/assets/banner.svg · banner.html · banner-spec.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from lib import workspace as workspace_mod  # noqa: E402

WIDTH, HEIGHT = 1246, 220

PALETTES = {
    "olive": {"bg1": "#17382d", "bg2": "#2c5d47", "ink": "#f7f3e8", "muted": "#a9c5b4", "accent": "#e9b44c"},
    "ink": {"bg1": "#111827", "bg2": "#1f2937", "ink": "#f9fafb", "muted": "#9ca3af", "accent": "#60a5fa"},
    "blue": {"bg1": "#0f2a4a", "bg2": "#1d4ed8", "ink": "#eff6ff", "muted": "#bfdbfe", "accent": "#fbbf24"},
    "warm": {"bg1": "#3a2618", "bg2": "#6b4423", "ink": "#fff7ed", "muted": "#e7c9a5", "accent": "#f59e0b"},
}

_HEADING_NUM_RE = re.compile(r"^\s*(?:[0-9]{1,2}|[一二三四五六七八九十]+)\s*[、.．|｜:：]\s*")
_PUNCT_SPLIT_RE = re.compile(r"[，,。.!！?？:：|｜]")


def _split_title(title: str):
    """「主标题：副题」→ (主标题, 副题)；没冒号就整句当主标题。"""
    m = re.search(r"[：:]", title)
    if m:
        return title[:m.start()].strip(), title[m.end():].strip()
    return title.strip(), ""


def auto_spec_from(article: str) -> dict:
    """从 article.md 自动提炼横幅文案（全部来自原文，不编词）。"""
    title_raw = ""
    h2s = []
    for line in article.replace("\r\n", "\n").split("\n"):
        if not title_raw and line.startswith("# "):
            title_raw = line[2:].strip()
        elif line.startswith("## "):
            h = line[3:].strip().split("|")[0].strip()
            h = _HEADING_NUM_RE.sub("", h)
            if h:
                h2s.append(h)
    title, subtitle = _split_title(title_raw)
    keywords = []
    for h in h2s:
        k = _PUNCT_SPLIT_RE.split(h)[0].strip()
        if k and len(k) <= 8 and k not in keywords:
            keywords.append(k)
        if len(keywords) >= 3:
            break
    return {"eyebrow": "小钥写作工作流", "title": title, "subtitle": subtitle,
            "keywords": keywords, "palette": "olive"}


def _fit_font_size(text: str, base: int = 58, max_chars: int = 14) -> int:
    if len(text) <= max_chars:
        return base
    return max(30, int(base * max_chars / max(len(text), 1)))


def render_svg(spec: dict, anim: bool = True) -> str:
    p = PALETTES.get(spec.get("palette") or "olive", PALETTES["olive"])
    title = spec.get("title") or "未命名文章"
    subtitle = spec.get("subtitle") or ""
    eyebrow = spec.get("eyebrow") or "小钥写作工作流"
    keywords = [k for k in (spec.get("keywords") or []) if k][:5]
    ts = _fit_font_size(title)

    def a(attr='opacity', frm='0', to='1', dur='0.6s', begin='0.1s'):
        if not anim:
            return ""
        return (f'<animate attributeName="{attr}" from="{frm}" to="{to}" dur="{dur}" '
                f'begin="{begin}" fill="freeze"/>')

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="{xml_escape(title)}">',
        '<defs>',
        f'<linearGradient id="xyb-bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{p["bg1"]}"/><stop offset="1" stop-color="{p["bg2"]}"/></linearGradient>',
        '</defs>',
        f'<rect width="{WIDTH}" height="{HEIGHT}" rx="18" fill="url(#xyb-bg)"/>',
        f'<circle cx="1150" cy="18" r="120" fill="{p["accent"]}" fill-opacity="0.08"/>',
        f'<rect x="0" y="0" width="10" height="{HEIGHT}" fill="{p["accent"]}"/>',
        f'<g font-family="PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif">',
        f'<text x="64" y="48" font-size="17" letter-spacing="3" fill="{p["muted"]}">'
        f'{xml_escape(eyebrow)}<tspan fill="{p["accent"]}"> · BANNER</tspan></text>',
        f'<text x="64" y="122" font-size="{ts}" font-weight="700" fill="{p["ink"]}">'
        f'{xml_escape(title)}</text>',
    ]
    if subtitle:
        parts.append(f'<text x="64" y="176" font-size="26" fill="{p["muted"]}">{xml_escape(subtitle)}</text>')
    for i, k in enumerate(keywords):
        y = 42 + i * 36
        parts.append(
            f'<g opacity="{1 if not anim else 0}">{a(begin=f"{0.35 + i * 0.12:.2f}s")}'
            f'<rect x="900" y="{y}" width="290" height="30" rx="15" fill="{p["accent"]}" fill-opacity="0.16"/>'
            f'<text x="918" y="{y + 21}" font-size="18" fill="{p["ink"]}">{xml_escape(k)}</text></g>'
        )
    parts.append('</g></svg>')
    return "\n".join(parts)


def render_html(svg: str, title: str) -> str:
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>开头横幅 · {xml_escape(title)}</title>
<style>
 body {{ margin:0; padding:32px; background:#111; color:#eee; font-family:system-ui,sans-serif; }}
 #banner svg {{ max-width:100%; height:auto; display:block; }}
 button {{ margin-top:16px; padding:8px 16px; cursor:pointer; }}
 p {{ color:#9aa; font-size:13px; }}
</style></head>
<body>
<h2>开头横幅 · 1246×220</h2>
<div id="banner">{svg}</div>
<button id="copy">复制 SVG 源码</button>
<p>复制后可在支持 HTML 的编辑器里粘贴；或直接把 assets/banner.svg 当图片引用。</p>
<script>
document.getElementById('copy').onclick = async () => {{
  const s = document.getElementById('banner').innerHTML;
  try {{ await navigator.clipboard.writeText(s); document.getElementById('copy').textContent = '已复制'; }}
  catch (e) {{ alert('浏览器不允许写剪贴板，请手动选择复制'); }}
}};
</script>
</body></html>
"""


def check_spec(spec: dict) -> list:
    out = []
    t = spec.get("title") or ""
    if not t:
        out.append("标题为空")
    if len(t) > 24:
        out.append(f"标题 {len(t)} 字 > 24 字，横幅会挤，请缩短")
    if len(spec.get("subtitle") or "") > 20:
        out.append("副题超过 20 字，请缩短")
    kws = spec.get("keywords") or []
    if not kws:
        out.append("没有关键词（可从二级标题提炼或 --keyword 传）")
    if len(kws) > 5:
        out.append(f"关键词 {len(kws)} 个 > 5 个，只取前 5 个")
    for k in kws:
        if len(k) > 12:
            out.append(f"关键词「{k}」超过 12 字")
    if spec.get("palette") not in PALETTES:
        out.append(f"未知配色 {spec.get('palette')}，回退 olive")
    return out


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (AttributeError, ValueError):
                pass

    ap = argparse.ArgumentParser(description="开头横幅（公众号文首 1246×220）SVG 生成")
    ap.add_argument("--dir", default=None, help="文章工作区目录（默认最新一篇）")
    ap.add_argument("--spec", default=None, help="spec.json 路径")
    ap.add_argument("--title", default=None, help="横幅主标题")
    ap.add_argument("--subtitle", default=None, help="副题")
    ap.add_argument("--keyword", action="append", default=None, help="关键词，可多次")
    ap.add_argument("--eyebrow", default=None)
    ap.add_argument("--palette", default=None, choices=sorted(PALETTES))
    ap.add_argument("--no-anim", action="store_true", help="不要 SMIL 动画")
    ap.add_argument("--out", default=None, help="输出目录（默认 <workspace>/assets）")
    args = ap.parse_args(argv)

    try:
        ws = workspace_mod.resolve_workspace(args.dir)
    except FileNotFoundError as e:
        print(f"✗ {e}")
        return 1
    article = ws / "article.md"
    if not article.exists():
        print(f"✗ 找不到文章：{article}")
        return 1

    spec = auto_spec_from(article.read_text(encoding="utf-8"))
    if args.spec:
        spec_path = Path(args.spec)
        if not spec_path.is_absolute():
            spec_path = ws / spec_path
        if not spec_path.exists():
            print(f"✗ 找不到 spec：{spec_path}")
            return 1
        spec.update(json.loads(spec_path.read_text(encoding="utf-8")))
    if args.title is not None:
        spec["title"] = args.title
    if args.subtitle is not None:
        spec["subtitle"] = args.subtitle
    if args.keyword:
        spec["keywords"] = args.keyword
    if args.eyebrow is not None:
        spec["eyebrow"] = args.eyebrow
    if args.palette is not None:
        spec["palette"] = args.palette

    for w in check_spec(spec):
        print(f"⚠ {w}")

    out_dir = Path(args.out) if args.out else (ws / "assets")
    out_dir.mkdir(parents=True, exist_ok=True)
    svg = render_svg(spec, anim=not args.no_anim)
    (out_dir / "banner.svg").write_text(svg, encoding="utf-8")
    (out_dir / "banner.html").write_text(render_html(svg, spec.get("title") or ""), encoding="utf-8")
    (out_dir / "banner-spec.json").write_text(
        json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"✓ 开头横幅已生成：{out_dir / 'banner.svg'}")
    print(f"  · 预览：{out_dir / 'banner.html'}")
    print(f"  · 文案：{spec.get('title', '')} / {spec.get('subtitle', '')} / "
          f"{'、'.join(spec.get('keywords') or []) or '（无关键词）'}")
    print(f"  · 尺寸：{WIDTH}×{HEIGHT}，配色：{spec.get('palette', 'olive')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
