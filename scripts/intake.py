#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""素材入库：选题 / 一段话 / 链接 / 本地文件 → 建工作区 + 抓正文 + 生成 brief.md。

只负责收集与结构化素材，不直接写正文。抓取失败会降级为「请粘贴正文」，
不会硬解析导航、脚本或登录墙内容。支持多链接/多文件；生成 sources/manifest.json
与可逐条核验的 sources/facts.json，已有工作区只增量保留，不覆盖旧备份。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import workspace, style as style_mod, theme as theme_mod  # noqa: E402

STYLE_RULES = [
    ("tech-tutorial", ("教程", "步骤", "怎么用", "工具", "提示词", "工作流", "AI", "效率")),
    ("xhs-note", ("小红书", "笔记", "种草", "测评", "好物")),
    ("wechat-info", ("清单", "盘点", "整理", "汇总", "信息", "对比")),
    ("human-voice", ("活人感", "人味", "观点", "立场", "判断", "真实", "材料", "评论")),
    ("ai-casual", ("唠嗑", "聊天", "碎碎念", "日常", "吐槽", "口语", "段子", "分享")),
    ("xiaoyue", ("我", "经历", "感受", "复盘", "随笔", "观察")),
]
THEME_HINT = {
    "tech-tutorial": "ink-minimal",
    "xiaoyue": "warm-paper",
    "wechat-info": "magazine",
    "xhs-note": "bento",
    "human-voice": "warm-paper",
    "ai-casual": "handbook",
}
BLOCK_TAGS = {"p", "li", "blockquote", "h1", "h2", "h3", "h4", "section", "tr"}
VOID_TAGS = {"br", "img", "hr", "input", "meta", "link", "source", "col", "area", "base", "embed"}


class _Extractor(HTMLParser):
    """提取标题与正文块，跳过导航/页脚/脚本；优先 article/main/#js_content。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.headings = []
        self.blocks = []
        self._in_title = False
        self._skip = 0
        self._skip_section = 0
        self._capture = False
        self._depth = 0
        self._buf = []
        self._heading_tag = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("script", "style", "noscript"):
            self._skip += 1
            return
        if tag == "title":
            self._in_title = True
            return
        if tag in ("nav", "footer", "header", "aside"):
            self._skip_section += 1
            return
        if tag in VOID_TAGS:
            if tag == "br":
                self._flush()
            return
        if not self._capture:
            if attrs.get("id") == "js_content" or tag in ("article", "main"):
                self._capture, self._depth = True, 1
            return
        self._depth += 1
        if tag in BLOCK_TAGS:
            self._flush()
        if tag in ("h1", "h2", "h3", "h4"):
            self._heading_tag = tag

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self._skip = max(0, self._skip - 1)
            return
        if tag == "title":
            self._in_title = False
            return
        if tag in ("nav", "footer", "header", "aside"):
            self._skip_section = max(0, self._skip_section - 1)
            return
        if not self._capture or tag in VOID_TAGS:
            return
        if tag in BLOCK_TAGS:
            self._flush()
        if tag in ("h1", "h2", "h3", "h4"):
            self._heading_tag = None
        self._depth -= 1
        if self._depth <= 0:
            self._capture = False

    def handle_data(self, data):
        if self._skip or self._skip_section:
            return
        if self._in_title:
            self.title += data
            return
        if self._capture and data.strip():
            self._buf.append(data)

    def _flush(self):
        text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
        self._buf = []
        if not text:
            return
        if self._heading_tag:
            self.headings.append(text)
        self.blocks.append(text)


def _extract_html(html: str):
    ex = _Extractor()
    ex.feed(html)
    ex.close()
    text = "\n\n".join(ex.blocks)
    if len(text) < 200:
        # 没有 article/main/#js_content 时，退化为全部 <p> 文本
        paras = re.findall(r"<p[^>]*>(.*?)</p>", html, re.S | re.I)
        cleaned = [re.sub(r"<[^>]+>", "", p).strip() for p in paras]
        alt = "\n\n".join(p for p in cleaned if p)
        if len(alt) > len(text):
            text = alt
    return ex.title.strip(), text, ex.headings


def _fetch(url: str):
    import requests
    headers = {
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36")
    }
    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()
    if not resp.encoding or resp.encoding.lower() == "iso-8859-1":
        resp.encoding = resp.apparent_encoding
    return _extract_html(resp.text)


def _read_file(path: Path):
    raw = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() in (".html", ".htm"):
        return _extract_html(raw)
    return path.stem, raw, []


def _suggest_style(text: str):
    scores = {}
    strong = {"教程", "步骤", "工具", "提示词", "工作流", "AI"}
    for sid, kws in STYLE_RULES:
        hits = sum(2 if k in strong else 1 for k in kws if k in text)
        if hits:
            scores[sid] = scores.get(sid, 0) + hits
    valid = {s.get("id") for s in style_mod.list_styles()}
    order = {sid: i for i, (sid, _) in enumerate(STYLE_RULES)}
    ranked = sorted(((v, -order[k], k) for k, v in scores.items() if k in valid), reverse=True)
    return ranked[0][2] if ranked else style_mod.default_style_id()


def _shingles(text: str):
    chars = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", text)
    return {chars[i:i + 2] for i in range(len(chars) - 1)}


def _dedupe(material: str, exclude=None):
    if len(material) < 100:
        return []
    A = _shingles(material[:1500])
    hits = []
    for d in workspace.WORKSPACE_DIR.glob("*/article.md"):
        if exclude and d.parent.resolve() == Path(exclude).resolve():
            continue
        try:
            body = d.read_text(encoding="utf-8", errors="replace")[:1200]
        except OSError:
            continue
        B = _shingles(body)
        if not B:
            continue
        sim = len(A & B) / max(1, len(A | B))
        if sim >= 0.06:
            meta = workspace.read_json(d.parent / "meta.json", default={}) or {}
            hits.append((sim, meta.get("title") or d.parent.name))
    return sorted(hits, reverse=True)[:3]


def _facts(material: str):
    sents = re.split(r"(?<=[。！？!?])", material)
    return [s.strip() for s in sents if re.search(r"\d", s)][:8]


PLATFORM_LABELS = {"wechat": "微信", "xiaohongshu": "小红书"}


def _brief(title, source_label, material, style, theme, headings, dedupe_hits,
           platform="wechat", facts_entries=None):
    sid = style.get("id")
    st = style.get("structure") or {}
    chars = len(re.sub(r"\s", "", material))
    platform_label = PLATFORM_LABELS.get(platform, platform)
    lines = [
        f"# 素材简报：{title}",
        "",
        f"> 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}　"
        f"输入：{source_label}　正文字数：{chars}",
        f"> 目标平台：{platform_label}　建议风格：{style.get('label', sid)}（{sid}）　主题：{theme}",
        "",
        "## 一、选题与读者",
        f"- 选题：{title}",
        "- 目标读者：（待填：具体到职业/场景）",
        "- 读完能做什么：（待填：一个可执行动作）",
        "",
        "## 二、原文主张（待核）",
        "- （从素材中提炼 3–5 条，不照抄原句）",
        "",
        "## 三、可用事实与数据（必须标出处）",
        "| 事实 | 出处 | 核验 |",
        "| :--- | :--- | :--- |",
    ]
    if facts_entries is None:
        facts_entries = [{"quote": f, "source": source_label} for f in _facts(material)]
    if facts_entries:
        for f in facts_entries[:20]:
            quote = str(f.get("quote") or "")
            src = str(f.get("source") or source_label)
            lines.append(f"| {quote[:60]} | {src} | 待核 |")
    else:
        lines.append("| （素材中未发现含数字的表述，需外部补充） | - | - |")
    lines += [
        "",
        "## 四、原创角度（与原文的差异）",
        "- （至少写 2 条：原文没讲的场景 / 相反结论 / 更细的步骤 / 更近的案例）",
        "",
        f"## 五、结构草案（{st.get('h2_min', 3)}–{st.get('h2_max', 8)} 节）",
    ]
    if headings:
        for i, h in enumerate(headings[:8], 1):
            lines.append(f"{i}. {h}")
        if len(headings) > 8:
            lines.append(f"（原素材另有 {len(headings) - 8} 个小标题，可合并）")
    else:
        lines += ["1. 场景与问题", "2. 做法（分步）", "3. 示例 / 提示词", "4. 边界与提醒", "5. 收束"]
    lines += ["", "## 六、去重检查"]
    if dedupe_hits:
        for sim, t in dedupe_hits:
            lines.append(f"- 与已写文章《{t}》相似度 {sim:.0%}，注意换角度、换案例")
    else:
        lines.append("- 未发现与历史文章明显重复")
    lines += [
        "",
        "## 七、写作红线",
        "- 先核验 `sources/facts.json`：逐条填写 status=verified/dropped；verified 要写 checked 核验依据",
        "- 不逐句替换原文：文章要有自己的论点和案例；未放入引用块的连续 20 字重合会被 `source-overlap` 提示",
        "- 直接引用请放进 `> ` 引用块并注明出处，是否合理由人判断；其余内容改写",
        "- 至少补充 3 条素材里没有的事实、例子或步骤",
        "- 所有数字与结论标注出处；查不到就删，不编",
        "- 按 style.json 的句长/段长/结构约束写作",
        "",
    ]
    emph = style.get("emphasis") or {}
    per_section = int(emph.get("per_section_min", 1) or 0)
    allow = "、".join({"bold": "`**加粗**`", "highlight": "`==高亮==`"}.get(a, a)
                      for a in (emph.get("allow") or ["bold", "highlight"]))
    lines += [
        "## 八、强调配方（每节至少 1 处）",
        f"- 配方：{emph.get('note') or '加粗或高亮落在关键判断句和数字上，不整段加粗'}",
        f"- 密度：每个有正文的 `##` 小节至少 {per_section} 处，允许 {allow}（列表项内也算）",
        "- 金句卡 `> [!QUOTE]` 可选：没有值得单独成卡的判断就不写，不算漏项",
        "",
        "## 九、素材原文",
        "",
        material.strip(),
        "",
    ]
    return "\n".join(lines)


def _backup_if_exists(path: Path) -> Path | None:
    """已有文件先备份，不直接覆盖用户内容。"""
    if not path.exists():
        return None
    bak = path.with_name(path.name + ".bak")
    i = 2
    while bak.exists():
        bak = path.with_name(f"{path.name}.bak.{i}")
        i += 1
    bak.write_bytes(path.read_bytes())
    return bak


def _read_json_list(path: Path, key: str):
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    data = raw.get(key) if isinstance(raw, dict) else raw
    return data if isinstance(data, list) else []


def _merge_manifest(ws: Path, entries):
    path = ws / "sources" / "manifest.json"
    old = _read_json_list(path, "sources")
    known = {item.get("file") for item in old if isinstance(item, dict)}
    merged = [item for item in old if isinstance(item, dict)] + [e for e in entries if e.get("file") not in known]
    _backup_if_exists(path)
    path.write_text(json.dumps({"sources": merged}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _merge_facts(ws: Path, new_entries):
    """保留已有人工核验结果，只追加新素材里的事实。"""
    path = ws / "sources" / "facts.json"
    existing = _read_json_list(path, "facts")
    merged, seen = [], set()
    for item in [*existing, *new_entries]:
        if not isinstance(item, dict):
            continue
        key = (str(item.get("quote") or item.get("statement") or ""), str(item.get("source") or ""))
        if key in seen:
            continue
        seen.add(key)
        merged.append(item)
    _backup_if_exists(path)
    path.write_text(json.dumps({"facts": merged}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return merged


def _unique_source_path(sources: Path, idx: int, kind: str) -> Path:
    path = sources / f"{idx:02d}-{kind}.md"
    i = 2
    while path.exists():
        path = sources / f"{idx:02d}-{kind}-{i}.md"
        i += 1
    return path


def main():
    ap = argparse.ArgumentParser(description="素材入库：选题/文本/链接/文件 → 工作区 + 简报")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--topic", help="只有选题，无原文")
    src.add_argument("--text", help="一段话或已有草稿")
    src.add_argument("--url", action="append", help="文章链接，可重复传多个（抓取失败会提示粘贴）")
    src.add_argument("--file", action="append", help="本地 md/txt/html 文件，可重复传多个")
    ap.add_argument("--dir", default=None, help="写入已有工作区（默认新建；已有素材/核验会保留）")
    ap.add_argument("--title", default=None, help="文章标题（默认取素材标题/选题）")
    ap.add_argument("--style", default=None, help="指定风格 id（默认按内容推荐）")
    ap.add_argument("--platform", default="wechat")
    ap.add_argument("--theme", default=None, help="排版主题（默认按风格推荐）")
    args = ap.parse_args()

    collected = []  # {"label", "ref", "type", "title", "material", "headings"}
    if args.topic:
        collected.append({"label": "选题", "ref": "", "type": "topic", "title": "",
                          "material": args.topic, "headings": []})
    elif args.text:
        collected.append({"label": "对话输入", "ref": "", "type": "text", "title": "",
                          "material": args.text, "headings": []})
    elif args.file:
        for file_arg in args.file:
            p = Path(file_arg)
            try:
                page_title, material, page_heads = _read_file(p)
            except OSError as e:
                print(f"! 读取文件失败：{file_arg}（{e}）")
                page_title, material, page_heads = "", "", []
            collected.append({"label": p.name, "ref": file_arg, "type": "file",
                              "title": page_title, "material": material, "headings": page_heads})
    else:
        for url in args.url:
            try:
                page_title, material, page_heads = _fetch(url)
            except Exception as e:  # noqa: BLE001
                print(f"! 抓取失败：{url}（{e}）")
                print("  请在浏览器打开后复制正文，改用：--text \"正文\" 或 --file 本地文件")
                page_title, material, page_heads = "", "", []
            collected.append({"label": url, "ref": url, "type": "url",
                              "title": page_title, "material": material, "headings": page_heads})

    for item in collected:
        if item["type"] in ("url", "file") and item["material"] and len(re.sub(r"\s", "", item["material"])) < 80:
            print(f"! 抓到的正文过短（{item['label']}，可能是登录墙/动态渲染），建议改为粘贴正文")

    material = "\n\n".join(item["material"] for item in collected if item["material"]).strip()
    page_title = next((item["title"] for item in collected if item["title"]), "")
    heads = []
    for item in collected:
        for h in item["headings"]:
            if h not in heads:
                heads.append(h)
    labels = "、".join(item["label"] for item in collected) or "素材"
    title = args.title or page_title or args.topic or "未命名选题"
    sid = args.style or _suggest_style(material or title)
    style = style_mod.resolve(sid)
    theme = args.theme or THEME_HINT.get(sid) or theme_mod.default_theme_id()

    if args.dir:
        ws = workspace.resolve_workspace(args.dir)
        workspace.update_meta(ws, platform=args.platform, theme=theme, style=sid)
    else:
        ws = workspace.create_workspace(title, platform=args.platform, theme=theme, style=sid)

    sources = ws / "sources"
    sources.mkdir(exist_ok=True)
    manifest_entries = []
    facts_entries = []
    written = []
    for idx, item in enumerate(collected, 1):
        kind = {"topic": "选题", "url": "链接正文", "file": "原文", "text": "原文"}[item["type"]]
        source_path = _unique_source_path(sources, idx, kind)
        rel_path = source_path.relative_to(ws).as_posix()
        body = item["material"] or "（尚未获取到正文，请把原文粘贴到本文件）"
        source_path.write_text(
            f"# 素材来源\n\n- 类型：{item['label']}\n- 原始标题：{item['title'] or '-'}\n"
            f"- 抓取时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n---\n\n{body.strip()}\n",
            encoding="utf-8")
        chars = len(re.sub(r"\s", "", item["material"]))
        manifest_entries.append({
            "label": item["label"], "type": item["type"], "ref": item["ref"],
            "file": rel_path, "title": item["title"], "chars": chars, "ok": bool(item["material"]),
        })
        written.append((rel_path, chars))
        for sentence in _facts(item["material"]):
            facts_entries.append({
                "statement": sentence[:200], "quote": sentence,
                "source": item["label"], "source_url": item["ref"], "file": rel_path,
                "status": "pending", "checked": "",
            })
    _merge_manifest(ws, manifest_entries)
    all_facts = _merge_facts(ws, facts_entries)

    brief = _brief(title, labels, material or "（尚未获取到正文，请把原文粘贴到 sources/ 下的素材文件）",
                   style, theme, heads, _dedupe(material, ws), platform=args.platform,
                   facts_entries=all_facts)
    brief_backup = _backup_if_exists(ws / "brief.md")
    (ws / "brief.md").write_text(brief, encoding="utf-8")

    refs = [item["ref"] for item in collected if item["ref"]]
    workspace.update_meta(
        ws, source_type=labels, source_ref=refs[0] if len(refs) == 1 else refs,
        style=sid, theme=theme,
    )

    print(f"✓ 工作区：{ws}")
    for rel_path, chars in written:
        print(f"✓ 素材：{rel_path}（{chars} 字）")
    print(f"✓ 简报：brief.md（事实清单：sources/facts.json，{len(all_facts)} 条）")
    if brief_backup:
        print(f"  原简报已备份：{brief_backup.name}")
    print(f"√ 建议风格：{sid}（{style.get('label', '')}）　主题：{theme}")
    if not material:
        print("! 没有拿到正文，请把原文粘贴到 sources/ 下的素材文件后重跑，或直接用 --text")
    print("\n下一步：")
    print("  1) 补 brief.md：读者、原创角度；在 sources/facts.json 逐条填 status=verified/dropped")
    print("  2) 写 article.md（独立论点/案例；直接引用用引用块并注明出处）")
    print("  3) python scripts/validate.py --fix && python scripts/build.py")


if __name__ == "__main__":
    main()
