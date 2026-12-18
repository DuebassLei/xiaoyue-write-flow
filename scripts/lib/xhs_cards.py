# -*- coding: utf-8 -*-
"""小红书图文卡片：把 assets/xhs-plan.json 渲染为 1080×1440 的 HTML 卡片。

开源调研后的落地要点（详见 references/platforms/xiaohongshu.md「开源借鉴」）：
- 画板 1080×1440（3:4 竖版，小红书标准图文比例）；
- 统一卡片结构：主题 token（CSS 变量）+ 内容层，封面 / 内容页 / 尾页三类卡；
- 5 套数据化主题：editorial / notebook / techbrief / infographic / paper；
- 不引外链字体、不写 <script>，单文件 HTML 可直接预览 / 截图。

本模块只负责「方案校验 + HTML 渲染」，方案由 skills/repurpose-xhs/SKILL.md 产出。
可选 --png 走 Playwright 截图（没装则跳过，不影响 HTML 产物）。
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

CARD_WIDTH = 1080
CARD_HEIGHT = 1440
PLAN_REL = "assets/xhs-plan.json"
OUT_REL = "dist/xhs"

THEMES: Dict[str, Dict[str, str]] = {
    "editorial": {
        "label": "编辑部画报",
        "bg": "#f4efe4", "ink": "#1c1a16", "muted": "#6e6557",
        "accent": "#c23b22", "soft": "#efd8ce", "rule": "#d3c7b2",
        "title_font": "'Songti SC', 'Noto Serif SC', 'SimSun', serif",
        "body_font": "'PingFang SC', 'Microsoft YaHei', sans-serif",
    },
    "notebook": {
        "label": "批注手账",
        "bg": "#fbf7ec", "ink": "#2a2823", "muted": "#7c7465",
        "accent": "#2f6b4f", "soft": "#dcebdf", "rule": "#d8d0be",
        "title_font": "'Kaiti SC', 'STKaiti', 'KaiTi', serif",
        "body_font": "'PingFang SC', 'Microsoft YaHei', sans-serif",
    },
    "techbrief": {
        "label": "技术简报",
        "bg": "#0f1418", "ink": "#e8edf2", "muted": "#8b98a5",
        "accent": "#4fd1a5", "soft": "#143127", "rule": "#2a3440",
        "title_font": "'JetBrains Mono', 'SFMono-Regular', Consolas, monospace",
        "body_font": "'PingFang SC', 'Microsoft YaHei', sans-serif",
    },
    "infographic": {
        "label": "信息图表",
        "bg": "#0e2a47", "ink": "#f5f8fb", "muted": "#9db4c8",
        "accent": "#ffc857", "soft": "#1c3f61", "rule": "#2b4a68",
        "title_font": "'PingFang SC', 'Microsoft YaHei', sans-serif",
        "body_font": "'PingFang SC', 'Microsoft YaHei', sans-serif",
    },
    "paper": {
        "label": "日系暖纸",
        "bg": "#f7f1e8", "ink": "#3a332b", "muted": "#8a7f70",
        "accent": "#b06a3b", "soft": "#f0e0cd", "rule": "#e0d5c4",
        "title_font": "'Songti SC', 'Noto Serif SC', serif",
        "body_font": "'PingFang SC', 'Microsoft YaHei', sans-serif",
    },
}

# artDirection.genre 关键词 → 主题 id（按序匹配，先命中先用）
_GENRE_HINTS = (
    ("editorial", ("杂志", "编辑", "复盘", "观察", "随笔")),
    ("notebook", ("手账", "手帐", "手册", "教程", "避坑", "指南")),
    ("techbrief", ("技术", "工业", "工程", "架构", "评测", "工具")),
    ("infographic", ("图表", "信息图", "报告", "数据", "趋势", "商业")),
    ("paper", ("日系", "暖纸", "书页", "读书", "成长", "生活")),
)


def resolve_theme(plan: Any, requested: str | None = None) -> str:
    """确定主题：显式 --theme 优先；auto 时按 artDirection.genre 关键词匹配。"""
    if requested and requested != "auto":
        return requested if requested in THEMES else "editorial"
    genre = ""
    if isinstance(plan, dict):
        art = plan.get("artDirection") or {}
        if isinstance(art, dict):
            genre = str(art.get("genre") or "")
    for theme_id, hints in _GENRE_HINTS:
        if any(h in genre for h in hints):
            return theme_id
    return "editorial"


def _esc(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def _split_line(raw: Any) -> Tuple[str, str]:
    """把『亮点 | 一句话展开』拆成 (lead, desc)；没有分隔符时整句当 desc。"""
    s = str(raw or "").strip()
    for sep in (" | ", "｜", " |", "| "):
        if sep in s:
            lead, desc = s.split(sep, 1)
            return lead.strip(), desc.strip()
    return "", s


def _lines_html(lines: Any) -> str:
    if not lines:
        return ""
    items: List[str] = []
    for raw in lines:
        lead, desc = _split_line(raw)
        if lead:
            items.append(
                f'<li><span class="lead">{_esc(lead)}</span>'
                f'<span class="desc">{_esc(desc)}</span></li>')
        else:
            items.append(f'<li><span class="desc">{_esc(desc)}</span></li>')
    return '<ul class="xhs-lines">' + "".join(items) + "</ul>"


def _sources_text(card: Dict[str, Any]) -> str:
    src = card.get("source") or []
    if isinstance(src, str):
        src = [src]
    if not src:
        return ""
    return "来源 " + " · ".join(str(s) for s in src)


def _theme_vars(theme: Dict[str, str]) -> str:
    return (
        ":root{"
        f"--bg:{theme['bg']};--ink:{theme['ink']};--muted:{theme['muted']};"
        f"--accent:{theme['accent']};--soft:{theme['soft']};--rule:{theme['rule']};"
        f"--title-font:{theme['title_font']};--body-font:{theme['body_font']};"
        "}"
    )


_CARD_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
.xhs-card { width: 1080px; height: 1440px; overflow: hidden; position: relative;
  background: var(--bg); color: var(--ink); font-family: var(--body-font);
  display: flex; flex-direction: column; padding: 64px 72px 56px; }
.xhs-top { display: flex; justify-content: space-between; align-items: center;
  font-size: 20px; letter-spacing: .12em; color: var(--muted); }
.xhs-no { font-variant-numeric: tabular-nums; }
.xhs-main { flex: 1; display: flex; flex-direction: column; justify-content: center; gap: 28px; }
.xhs-foot { display: flex; justify-content: space-between; align-items: flex-end;
  border-top: 2px solid var(--rule); padding-top: 20px; font-size: 20px; color: var(--muted); }
.xhs-lines { list-style: none; display: flex; flex-direction: column; gap: 8px; }
.xhs-lines li { display: flex; gap: 18px; font-size: 30px; line-height: 1.45;
  padding: 14px 0; border-bottom: 1px solid var(--rule); }
.xhs-lines li:last-child { border-bottom: 0; }
.xhs-lines .lead { color: var(--accent); font-weight: 700; flex: 0 0 auto; }
.xhs-callout { font-size: 30px; line-height: 1.4; border-left: 10px solid var(--accent);
  background: var(--soft); padding: 16px 24px; }
.xhs-cover .xhs-kicker { font-size: 22px; letter-spacing: .28em; color: var(--accent); }
.xhs-cover .xhs-h1 { font-family: var(--title-font); font-size: 104px; line-height: 1.14;
  font-weight: 800; letter-spacing: -.01em; }
.xhs-cover .xhs-accent { font-family: var(--title-font); font-size: 56px; font-weight: 700;
  color: var(--accent); line-height: 1.25; }
.xhs-content .xhs-badge { font-family: var(--title-font); font-size: 44px; font-weight: 800;
  color: var(--accent); letter-spacing: 0; }
.xhs-h2 { font-family: var(--title-font); font-size: 60px; line-height: 1.2; font-weight: 800; }
.xhs-end .xhs-h2 { font-size: 84px; }
.xhs-end .xhs-callout { font-size: 38px; }
"""


def _card_fragment(card: Dict[str, Any], index: int, total: int,
                   kicker: str = "") -> str:
    """渲染单张卡片（不含 <html> 外壳）。index 从 1 开始。"""
    kind = str(card.get("kind") or "content").lower()
    heading = _esc(card.get("heading"))
    accent = _esc(card.get("accent"))
    callout = _esc(card.get("callout"))
    lines = _lines_html(card.get("lines"))
    src = _esc(_sources_text(card))
    no = f"{index:02d} / {total:02d}"

    if kind == "cover":
        accent_html = f'<div class="xhs-accent">{accent}</div>' if accent else ""
        callout_html = f'<div class="xhs-callout">{callout}</div>' if callout else ""
        return (
            '<section class="xhs-card xhs-cover">'
            f'<div class="xhs-top"><span class="xhs-kicker">{_esc(kicker)}</span>'
            f'<span class="xhs-no">{no}</span></div>'
            '<div class="xhs-main">'
            f'<h1 class="xhs-h1">{heading}</h1>{accent_html}{lines}{callout_html}'
            '</div>'
            f'<div class="xhs-foot"><span>{src}</span><span></span></div>'
            '</section>'
        )

    if kind == "end":
        callout_html = f'<div class="xhs-callout">{callout}</div>' if callout else ""
        return (
            '<section class="xhs-card xhs-end">'
            f'<div class="xhs-top"><span class="xhs-kicker">{_esc(kicker)}</span>'
            f'<span class="xhs-no">{no}</span></div>'
            f'<div class="xhs-main"><h2 class="xhs-h2">{heading}</h2>{lines}{callout_html}</div>'
            f'<div class="xhs-foot"><span>{src}</span><span></span></div>'
            '</section>'
        )

    badge = f"{index - 1:02d}" if kind == "content" else f"{index:02d}"
    return (
        '<section class="xhs-card xhs-content">'
        f'<div class="xhs-top"><span class="xhs-badge">{badge}</span>'
        f'<span class="xhs-no">{no}</span></div>'
        f'<div class="xhs-main"><h2 class="xhs-h2">{heading}</h2>{lines}</div>'
        f'<div class="xhs-foot"><span>{src}</span><span></span></div>'
        '</section>'
    )


def _kicker_for(plan: Dict[str, Any], theme_key: str) -> str:
    art = plan.get("artDirection") or {}
    genre = str(art.get("genre") or "").strip() if isinstance(art, dict) else ""
    return genre or THEMES[theme_key]["label"]


def render_card_document(plan: Dict[str, Any], index: int, theme_key: str) -> str:
    """单张卡片独立 HTML（1080×1440，供截图 / 单独查看）。index 从 1 开始。"""
    cards = plan.get("cards") or []
    theme = THEMES.get(theme_key, THEMES["editorial"])
    frag = _card_fragment(cards[index - 1], index, len(cards), _kicker_for(plan, theme_key))
    return (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        f'<title>{_esc(plan.get("title"))} · {index:02d}</title>'
        f'<style>{_theme_vars(theme)}{_CARD_CSS}'
        'html,body{margin:0;padding:0;background:var(--bg);}</style></head>'
        f'<body>{frag}</body></html>'
    )


def render_overview(plan: Dict[str, Any], theme_key: str) -> str:
    """审阅页：全部卡片竖排，附主题 / 尺寸 / 张数信息。"""
    theme = THEMES.get(theme_key, THEMES["editorial"])
    cards = plan.get("cards") or []
    total = len(cards)
    blocks = "\n".join(
        f'<div class="xhs-slide" id="card-{i:02d}">'
        f'{_card_fragment(c, i, total, _kicker_for(plan, theme_key))}</div>'
        for i, c in enumerate(cards, 1)
    )
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>小红书图文卡片 · {_esc(plan.get("title"))}</title>
<style>{_theme_vars(theme)}{_CARD_CSS}
html,body{{margin:0;padding:0;background:#dcd8d0;}}
.xhs-review{{padding:40px 0 80px;display:flex;flex-direction:column;align-items:center;gap:32px;}}
.xhs-review-head{{width:1080px;font-family:var(--body-font);color:#333;}}
.xhs-review-head h1{{font-size:28px;margin:0 0 8px;}}
.xhs-review-head p{{font-size:15px;color:#666;margin:0;}}
.xhs-slide{{box-shadow:0 10px 30px rgba(0,0,0,.18);}}
</style></head>
<body><div class="xhs-review">
<header class="xhs-review-head"><h1>小红书图文卡片 · 审阅</h1>
<p>主题 {theme['label']}（{theme_key}） · 共 {total} 张 · 1080×1440（3:4） · 方案 assets/xhs-plan.json</p></header>
{blocks}
</div></body></html>"""


def check_plan(plan: Any) -> List[Tuple[str, str, str]]:
    """按小红书图文规范检查 xhs-plan.json，返回 (level, code, message) 列表。"""
    out: List[Tuple[str, str, str]] = []
    if not isinstance(plan, dict):
        return [("error", "xhs-plan-format", "xhs-plan.json 必须是 JSON 对象")]

    title = str(plan.get("title") or "").strip()
    body = str(plan.get("body") or "").strip()
    tags = plan.get("tags") or []
    cards = plan.get("cards") or []

    if not title:
        out.append(("error", "xhs-plan-title-missing", "方案缺 title（1–20 字，不带 #）"))
    elif len(title) > 20:
        out.append(("error", "xhs-plan-title-long",
                    f"标题 {len(title)} 字，超过小红书 20 字上限"))

    if not body:
        out.append(("error", "xhs-plan-body-missing", "方案缺 body（小红书笔记正文）"))
    elif len(body) > 1000:
        out.append(("error", "xhs-plan-body-long",
                    f"正文 {len(body)} 字，超过小红书 1000 字上限（发布会被截断）"))
    elif len(body) < 150:
        out.append(("info", "xhs-plan-body-short", f"正文 {len(body)} 字，偏短（建议 300–700 字）"))

    if not isinstance(tags, list) or not (3 <= len(tags) <= 5):
        out.append(("warn", "xhs-plan-tag-count",
                    f"tags 共 {len(tags) if isinstance(tags, list) else 0} 个，建议 3–5 个"))
    elif any(str(t).strip().startswith("#") for t in tags):
        out.append(("warn", "xhs-plan-tag-hash", "tags 不要带 #，输出时统一加"))

    if not isinstance(cards, list) or not cards:
        out.append(("error", "xhs-plan-cards-missing", "方案缺 cards 分页数组"))
        return out

    if not (5 <= len(cards) <= 8):
        out.append(("warn", "xhs-plan-card-count",
                    f"共 {len(cards)} 页，建议 5–8 页（1 封面 + 3–6 内容 + 1 尾页）"))
    if str((cards[0] or {}).get("kind") or "") != "cover":
        out.append(("warn", "xhs-plan-cover-missing", "第一页应是 cover 封面卡"))
    if str((cards[-1] or {}).get("kind") or "") != "end":
        out.append(("warn", "xhs-plan-end-missing", "最后一页应是 end 尾页卡"))
    if not any(str((c or {}).get("kind") or "") == "content" for c in cards):
        out.append(("warn", "xhs-plan-content-missing", "缺少 content 内容页"))

    for i, card in enumerate(cards, 1):
        if not isinstance(card, dict):
            out.append(("error", "xhs-plan-card-format", f"第 {i} 页不是对象"))
            continue
        kind = str(card.get("kind") or "")
        if kind not in ("cover", "content", "end"):
            out.append(("warn", "xhs-plan-kind", f"第 {i} 页 kind={kind!r}，应为 cover/content/end"))
        if not str(card.get("heading") or "").strip():
            out.append(("error", "xhs-plan-heading-missing", f"第 {i} 页缺 heading"))
        if kind == "content" and not (card.get("source") or []):
            out.append(("warn", "xhs-plan-source-missing", f"第 {i} 页是内容页但没写 source"))
    return out


def build_manifest(plan: Dict[str, Any], theme_key: str) -> Dict[str, Any]:
    cards = plan.get("cards") or []
    theme = THEMES.get(theme_key, THEMES["editorial"])
    return {
        "generator": "scripts/xhs_cards.py",
        "theme": theme_key,
        "theme_label": theme["label"],
        "size": [CARD_WIDTH, CARD_HEIGHT],
        "card_count": len(cards),
        "overview": "cards.html",
        "cards": [
            {
                "index": i,
                "kind": str(c.get("kind") or ""),
                "heading": str(c.get("heading") or ""),
                "file": f"card-{i:02d}.html",
            }
            for i, c in enumerate(cards, 1)
        ],
    }


def write_cards(workspace: Path, plan: Dict[str, Any], theme_key: str) -> Dict[str, Any]:
    """写 dist/xhs/：cards.html 审阅页 + card-NN.html 单页 + manifest.json。"""
    outdir = Path(workspace) / OUT_REL
    outdir.mkdir(parents=True, exist_ok=True)
    cards = plan.get("cards") or []

    files: List[str] = []
    for i in range(1, len(cards) + 1):
        name = f"card-{i:02d}.html"
        (outdir / name).write_text(
            render_card_document(plan, i, theme_key), encoding="utf-8")
        files.append(name)

    (outdir / "cards.html").write_text(render_overview(plan, theme_key), encoding="utf-8")
    manifest = build_manifest(plan, theme_key)
    manifest["card_files"] = files
    (outdir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"dir": outdir, "overview": outdir / "cards.html", "files": files,
            "manifest": manifest}


def export_png(cards_dir: Path, scale: int = 2) -> List[Path]:
    """可选：用 Playwright 把 card-NN.html 截成 PNG（1080×1440，DPR=scale）。"""
    from playwright.sync_api import sync_playwright  # 可选依赖

    out: List[Path] = []
    card_files = sorted(Path(cards_dir).glob("card-*.html"))
    if not card_files:
        return out
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": CARD_WIDTH, "height": CARD_HEIGHT},
                                device_scale_factor=scale)
        for f in card_files:
            png = f.with_suffix(".png")
            page.goto(f.resolve().as_uri())
            page.screenshot(path=str(png), full_page=False)
            out.append(png)
        browser.close()
    return out


# ---------------------------------------------------------------------------
# --init：从 article.md 的 blocks 生成一份方案初稿（供再编辑，不是最终稿）
# ---------------------------------------------------------------------------

def _runs_text(runs: Any) -> str:
    return "".join(str(r.get("text") or "") for r in (runs or []))


def _one_line(text: str, limit: int = 44) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    return s if len(s) <= limit else s[:limit].rstrip("，。；、,.; ") + "…"


def _clean_heading(text: str) -> str:
    s = str(text or "").strip()
    if "｜" in s:
        s = s.split("｜")[-1].strip()
    # 只剥「1. / 1、/ 1 / 一、」这类编号前缀，别把「一条可复用的…」的「一」当序号
    s = re.sub(
        r"^(?:\d{1,2}\s*[、.．)）:：\-—]\s*|\d{1,2}\s+|[一二三四五六七八九十]+\s*[、.．)）:：\-—]\s*)",
        "", s)
    return _one_line(s, 16)


def _section_snippets(blocks: List[Dict[str, Any]]) -> List[str]:
    out: List[str] = []
    for b in blocks:
        t = b.get("type")
        if t in ("ul", "ol"):
            for item in b.get("items") or []:
                out.append(_one_line(_runs_text(item), 40))
        elif t == "p":
            out.append(_one_line(_runs_text(b.get("runs")), 40))
        elif t == "callout":
            for inner in b.get("blocks") or []:
                if inner.get("type") == "p":
                    out.append(_one_line(_runs_text(inner.get("runs")), 40))
        if len(out) >= 3:
            break
    return [x for x in out if x]


def _section_sources(section: List[Tuple[int, Dict[str, Any]]]) -> List[str]:
    """取该节前两个可引用的 b_i id（编号方式与 thread_pack.py 一致）。"""
    ids: List[str] = []
    for i, b in section:
        if b.get("type") in ("p", "ul", "ol", "quote", "golden", "callout"):
            ids.append(f"b_{i}")
        if len(ids) >= 2:
            break
    return ids


def _to_line(text: str) -> str:
    """把一句短文尽量整理成『要点 | 说明』的卡片行。"""
    s = str(text or "").strip()
    for sep in ("：", ":"):
        if sep in s:
            lead, desc = s.split(sep, 1)
            if 0 < len(lead) <= 12 and desc.strip():
                return f"{lead.strip()} | {desc.strip()}"
    return s


def plan_from_blocks(blocks: List[Dict[str, Any]], fallback_title: str = "") -> Dict[str, Any]:
    """从文章 blocks 生成一份 xhs-plan 初稿（需要人工 / AI 按 repurpose-xhs 再编辑）。"""
    title = next((b.get("text", "") for b in blocks if b.get("type") == "title"), "")
    title = (title or fallback_title or "未命名笔记").strip()
    title = title[:20]

    # 按 h2 拆节（带原始序号，给 source 的 b_i id 用）
    sections: List[Tuple[str, List[Tuple[int, Dict[str, Any]]]]] = []
    cur_heading = ""
    cur: List[Tuple[int, Dict[str, Any]]] = []
    for i, b in enumerate(blocks, 1):
        if b.get("type") == "h2":
            if cur_heading:
                sections.append((cur_heading, cur))
            cur_heading = b.get("text", "")
            cur = []
        elif b.get("type") in ("h1", "title") or cur_heading:
            cur.append((i, b))
    if cur_heading:
        sections.append((cur_heading, cur))

    # 正文：取前 2 段正文
    paras = [_one_line(_runs_text(b.get("runs")), 400) for b in blocks if b.get("type") == "p"]
    body = " ".join(p for p in paras[:2] if p)[:1000]
    if not body:
        body = "".join(
            s for _, sec in sections for s in _section_snippets([b for _, b in sec]))[:1000]

    title_idx = next((i for i, b in enumerate(blocks, 1) if b.get("type") == "title"), None)
    cards: List[Dict[str, Any]] = [
        {"kind": "cover", "heading": title, "accent": "", "lines": [],
         "callout": "全文要点都在这几张图里",
         "source": [f"b_{title_idx}"] if title_idx else []},
    ]
    for heading, sec in sections[:6]:
        lines = [_to_line(s) for s in _section_snippets([b for _, b in sec])]
        cards.append({"kind": "content", "heading": _clean_heading(heading),
                      "lines": lines, "source": _section_sources(sec)})
    cards.append({"kind": "end", "heading": "评论区聊聊",
                  "callout": "你怎么看？来评论区说说", "source": []})

    tags: List[str] = []
    for heading, _ in sections:
        t = _clean_heading(heading).strip("《》 ")
        if t and t not in tags:
            tags.append(t)
    tags = tags[:3]

    return {
        "artDirection": {
            "genre": "编辑部画报",
            "visualLanguage": "衬线大标题 + 开放式细线 + 非对称留白",
            "continuity": "自动初稿：主题由 --theme 控制",
            "rhythm": "封面主视觉 → 编号拆解 → 尾页",
            "endMood": "light",
        },
        "title": title,
        "body": body,
        "tags": tags,
        "cards": cards,
    }
