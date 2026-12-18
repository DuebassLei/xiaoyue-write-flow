#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""素材入库：选题 / 一段话 / 链接 / 本地文件 → 建工作区 + 抓正文 + 生成 brief.md。

只负责收集与结构化素材，不直接写正文。抓取失败会降级为「请粘贴正文」，
不会硬解析导航、脚本或登录墙内容。支持多链接/多文件；生成 sources/manifest.json
与可逐条核验的 sources/facts.json。能从素材拿到的图片会下载到 assets/source/，
并写入 sources/images.json，供后续配图优先使用。已有工作区只增量保留，不覆盖旧备份。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import console as console_mod  # noqa: E402
console_mod.setup()
from lib import workspace, style as style_mod, theme as theme_mod  # noqa: E402

STYLE_RULES = [
    ("xhs-note", ("小红书", "笔记", "种草", "测评", "好物")),
    ("wechat-info", ("清单", "盘点", "整理", "汇总", "信息", "对比")),
    ("human-voice", ("我", "经历", "感受", "复盘", "随笔", "观察")),
    ("xiaoyue", ("小钥",)),
    ("ai-casual", ("唠嗑", "闲聊", "吐槽", "碎碎念", "说人话", "大白话", "聊聊天")),
]
THEME_HINT = {
    "human-voice": "warm-paper",
    "xiaoyue": "warm-paper",
    "wechat-info": "magazine",
    "xhs-note": "bento",
    "ai-casual": "handbook",
}
BLOCK_TAGS = {"p", "li", "blockquote", "h1", "h2", "h3", "h4", "section", "tr"}
VOID_TAGS = {"br", "img", "hr", "input", "meta", "link", "source", "col", "area", "base", "embed"}
IMG_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
IMG_SKIP = ("icon", "logo", "avatar", "favicon", "sprite", "emoji", "badge")


class _Extractor(HTMLParser):
    """提取标题与正文块，跳过导航/页脚/脚本；优先 article/main/#js_content。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.headings = []
        self.blocks = []
        self.images = []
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
            elif tag == "img" and self._capture and not self._skip_section:
                src = (attrs.get("src") or attrs.get("data-src") or "").strip()
                if src:
                    self.images.append({
                        "src": src,
                        "alt": (attrs.get("alt") or "").strip(),
                        "title": (attrs.get("title") or "").strip(),
                    })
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
    return ex.title.strip(), text, ex.headings, ex.images


def _headers():
    return {
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36")
    }


def _fetch(url: str):
    import requests
    resp = requests.get(url, headers=_headers(), timeout=20)
    resp.raise_for_status()
    if not resp.encoding or resp.encoding.lower() == "iso-8859-1":
        resp.encoding = resp.apparent_encoding
    return _extract_html(resp.text)


def _read_file(path: Path):
    raw = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() in (".html", ".htm"):
        return _extract_html(raw)
    return path.stem, raw, [], []


def _image_urls(html_images, page_url: str, markdown_text: str):
    """收集正文里能解析的图片地址：HTML img 与 Markdown 图片。"""
    found, seen = [], set()

    def add(src, alt="", title=""):
        src = (src or "").strip().strip("<>")
        if not src or src.startswith("data:"):
            return
        absolute = urljoin(page_url, src) if page_url else src
        parsed = urlparse(absolute)
        if parsed.scheme not in ("http", "https"):
            return
        if any(word in parsed.path.lower() for word in IMG_SKIP):
            return
        if absolute in seen:
            return
        seen.add(absolute)
        found.append({"url": absolute, "alt": alt, "title": title})

    for item in html_images or []:
        add(item.get("src"), item.get("alt", ""), item.get("title", ""))
    for alt, src, title in re.findall(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"([^\"]*)\")?\)", markdown_text or ""):
        add(src, alt, title)
    return found


def _image_name(url: str, content: bytes) -> str:
    path = urlparse(url).path
    stem = re.sub(r"[^\w\-]+", "-", Path(path).stem, flags=re.A).strip("-")[:40] or "image"
    suffix = Path(path).suffix.lower()
    if suffix not in IMG_EXT:
        suffix = ".jpg" if content[:3] == b"\xff\xd8\xff" else ".png" if content[:8] == b"\x89PNG\r\n\x1a\n" else ".webp" if content[:4] == b"RIFF" and content[8:12] == b"WEBP" else ".img"
    return f"{stem}-{hashlib.sha1(url.encode()).hexdigest()[:8]}{suffix}"


def _download_images(ws: Path, collected):
    """下载素材正文里能拿到的图片。单张失败不影响入库，结果写入 sources/images.json。"""
    import requests
    session_factory = requests.Session
    target = ws / "assets" / "source"
    target.mkdir(parents=True, exist_ok=True)
    path = ws / "sources" / "images.json"
    existing = _read_json_list(path, "images")
    merged = [item for item in existing if isinstance(item, dict)]
    known = {item.get("url") for item in merged}
    session = session_factory()
    for item in collected:
        for image in item.get("images") or []:
            url = image["url"]
            if url in known:
                continue
            record = {
                "url": url, "alt": image.get("alt", ""), "title": image.get("title", ""),
                "source": item["label"], "file": "", "bytes": 0, "ok": False, "error": "",
            }
            try:
                resp = session.get(url, headers=_headers(), timeout=20)
                resp.raise_for_status()
                content = resp.content
                if len(content) < 1024 or not content[:16]:
                    raise ValueError("图片过小或为空")
                name = _image_name(url, content)
                out = target / name
                if not out.exists():
                    out.write_bytes(content)
                record.update(file=out.relative_to(ws).as_posix(), bytes=out.stat().st_size, ok=True)
            except Exception as exc:  # noqa: BLE001 — 素材图是增强项，失败只记录
                record["error"] = str(exc)[:160]
            merged.append(record)
            known.add(url)
    _backup_if_exists(path)
    path.write_text(json.dumps({"images": merged}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return merged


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


# 事实抽取白名单：数字 / 日期 / 实体主张 / 强判断。每类给触发模式与类型标签。
_FACT_PATTERNS = [
    ("number", re.compile(r"\d")),                                   # 数字：金额/百分比/版本号
    ("date", re.compile(r"\d{4}\s*年|\d{1,2}\s*月\d{1,2}\s*日?|去年|今年|上个月|上周|最近发布")),
    ("claim", re.compile(
        r"(支持|上线|发布|推出|新增|参与|接入|兼容|开源|获奖|合作|合并|收购|融资)")),
    ("judgment", re.compile(
        r"(首次|唯一|最大|最快|第一|领先|翻倍|峰值|里程碑)"
        r"|((超过|突破|达到)[^。！？!?]{0,12}\d)")),
]
_FACT_MAX_PER_TYPE = 6          # 每类最多取几条，防止一类刷屏
_FACT_TOTAL = 18                # 全部事实总数上限（brief 表格取前 20，留余量）


def _facts(material: str):
    """抽取含事实信号的句子，返回 [{"quote", "type"}]。

    不再只抓数字句：实体主张（谁支持/上线/参与了什么）和强判断
    （首次/唯一/超过）同样是需要核验的事实。按类型分桶限量，
    顺序保持原文出现次序。
    """
    sents = [s.strip() for s in re.split(r"(?<=[。！？!?])", material or "") if s.strip()]
    buckets: dict[str, list[str]] = {kind: [] for kind, _ in _FACT_PATTERNS}
    picked: list[dict] = []
    seen = set()
    for sent in sents:
        if len(sent) > 120:      # 超长句截断后难以定位核验，跳过
            continue
        if len(sent) < 8:        # 太短的碎片没有核验价值
            continue
        kinds = [kind for kind, pat in _FACT_PATTERNS if pat.search(sent)]
        if not kinds:
            continue
        key = sent[:40]          # 粗去重：同开头句子视为重复
        if key in seen:
            continue
        if any(all(buckets[k] and buckets[k][-1] == sent for k in kinds) for k in kinds):
            continue
        # 主类型桶满则让位给下一个句子，防止一类信号刷屏
        if len(buckets[kinds[0]]) >= _FACT_MAX_PER_TYPE:
            continue
        seen.add(key)
        picked.append({"quote": sent, "type": kinds[0]})
        for k in kinds:
            buckets[k].append(sent)
        if len(picked) >= _FACT_TOTAL:
            break
    return picked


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
        lines.append("| （素材中未发现明显事实信号句，需外部补充数字/日期/主张） | - | - |")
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
        "## 九、可用素材图",
        "- 能从素材拿到的图已存到 `assets/source/`，清单见 `sources/images.json`",
        "- 配图优先用这些图：封面可裁切，章节图按内容对应；拿不到或对不上的章节才生成插图",
        "- 引用素材图时写清 alt 和来源，不把截图里的未核验数字当事实",
        "",
        "## 十、素材原文",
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

    collected = []  # {"label", "ref", "type", "title", "material", "headings", "images"}
    if args.topic:
        collected.append({"label": "选题", "ref": "", "type": "topic", "title": "",
                          "material": args.topic, "headings": [], "images": []})
    elif args.text:
        collected.append({"label": "对话输入", "ref": "", "type": "text", "title": "",
                          "material": args.text, "headings": [],
                          "images": _image_urls([], "", args.text)})
    elif args.file:
        for file_arg in args.file:
            p = Path(file_arg)
            try:
                page_title, material, page_heads, html_images = _read_file(p)
            except OSError as e:
                print(f"! 读取文件失败：{file_arg}（{e}）")
                page_title, material, page_heads, html_images = "", "", [], []
            collected.append({"label": p.name, "ref": file_arg, "type": "file",
                              "title": page_title, "material": material, "headings": page_heads,
                              "images": _image_urls(html_images, "", material)})
    else:
        for url in args.url:
            try:
                page_title, material, page_heads, html_images = _fetch(url)
            except Exception as e:  # noqa: BLE001
                print(f"! 抓取失败：{url}（{e}）")
                print("  请在浏览器打开后复制正文，改用：--text \"正文\" 或 --file 本地文件")
                page_title, material, page_heads, html_images = "", "", [], []
            collected.append({"label": url, "ref": url, "type": "url",
                              "title": page_title, "material": material, "headings": page_heads,
                              "images": _image_urls(html_images, url, material)})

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
        for fact in _facts(item["material"]):
            sentence = fact["quote"]
            facts_entries.append({
                "statement": sentence[:200], "quote": sentence,
                "type": fact["type"],
                "source": item["label"], "source_url": item["ref"], "file": rel_path,
                "status": "pending", "checked": "",
            })
    _merge_manifest(ws, manifest_entries)
    # 工作流状态：入库即有素材；选题无正文时停在 material_collected，等 brief 补齐
    from lib import state as state_mod
    _meta = workspace.load_meta(ws)
    _meta = state_mod.reach(_meta, "material_collected")
    workspace.update_meta(ws, **_meta)
    all_facts = _merge_facts(ws, facts_entries)
    images = _download_images(ws, collected)

    brief = _brief(title, labels, material or "（尚未获取到正文，请把原文粘贴到 sources/ 下的素材文件）",
                   style, theme, heads, _dedupe(material, ws), platform=args.platform,
                   facts_entries=all_facts)
    brief_backup = _backup_if_exists(ws / "brief.md")
    (ws / "brief.md").write_text(brief, encoding="utf-8")
    # brief.md 已生成 → 工作流进入 brief_ready（只向前，不覆盖已有推进）
    _meta = workspace.load_meta(ws)
    workspace.update_meta(ws, **state_mod.reach(_meta, "brief_ready"))

    refs = [item["ref"] for item in collected if item["ref"]]
    workspace.update_meta(
        ws, source_type=labels, source_ref=refs[0] if len(refs) == 1 else refs,
        style=sid, theme=theme,
    )

    print(f"✓ 工作区：{ws}")
    for rel_path, chars in written:
        print(f"✓ 素材：{rel_path}（{chars} 字）")
    print(f"✓ 简报：brief.md（事实清单：sources/facts.json，{len(all_facts)} 条）")
    ok_images = [item for item in images if item.get("ok")]
    print(f"✓ 素材图：{len(ok_images)}/{len(images)} 张可用（assets/source/，清单 sources/images.json）")
    if brief_backup:
        print(f"  原简报已备份：{brief_backup.name}")
    print(f"√ 建议风格：{sid}（{style.get('label', '')}）　主题：{theme}")
    if not material:
        print("! 没有拿到正文，请把原文粘贴到 sources/ 下的素材文件后重跑，或直接用 --text")
    print("\n下一步：")
    print("  1) 补 brief.md：读者、原创角度；在 sources/facts.json 逐条填 status=verified/dropped")
    print("  2) 写 article.md（独立论点/案例；直接引用用引用块并注明出处）")
    print("  3) 配图优先用 assets/source/ 中已拿到的素材图；缺图再生成")
    print("  4) python scripts/validate.py --fix && python scripts/build.py")


if __name__ == "__main__":
    main()
