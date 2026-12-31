#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成手绘风封面提示词（参考 handraw-style，作者 yang0）。

默认只写提示词文件，不调用生图服务。
"""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from lib import workspace, style as style_mod, visual_style  # noqa: E402

PRESETS = {
    "xiaoyue": {
        "id": "#FC-029", "name": "当代水墨",
        "features": "当代水墨、手写感、纸面肌理、低饱和",
        "en": "Contemporary ink wash, handwritten feel, paper texture, muted palette",
        "color": "C-26 柿子橙", "color_en": "Persimmon Orange",
    },
    "wechat-info": {
        "id": "#FA-018", "name": "Minimal Deadpan Dialogue Cartoon",
        "features": "极简线条、大面积留白、信息层次清楚",
        "en": "Minimal line art, generous white space, clear hierarchy",
        "color": "C-01 克莱因蓝", "color_en": "Klein Blue",
    },
    "xhs-note": {
        "id": "#FA-018", "name": "Minimal Deadpan Dialogue Cartoon",
        "features": "极简、留白、轻快、低饱和",
        "en": "Minimal line art, white space, light tone, low saturation",
        "color": "C-26 柿子橙", "color_en": "Persimmon Orange",
    },
}
DEFAULT = PRESETS["wechat-info"]


def _summary(text: str, limit: int = 180) -> str:
    paras = []
    for line in text.splitlines():
        s = line.strip()
        s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s).strip()
        if not s or s.startswith("#") or s.startswith("```") or s.startswith(">"):
            continue
        if re.match(r"^[-*+]\s|^\d+[.)]\s|^\|", s):
            continue
        paras.append(re.sub(r"[*_`\[\]]", "", s))
        if len("".join(paras)) >= limit:
            break
    joined = "".join(paras)
    return joined[:limit] + ("…" if len(joined) > limit else "")


def _choose_style(base, style_id, style_name, color):
    preset = dict(base)
    if style_id:
        preset["id"] = style_id
    if style_name:
        preset["name"] = style_name
    if color:
        preset["color"] = color
        preset["color_en"] = color
    return preset


def _preset_from_lock(preset, lock):
    """统一风格锁优先：封面与章节插画共用同一套画风。"""
    p = dict(preset)
    p["id"] = lock.get("style_code") or p.get("id", "")
    p["name"] = lock.get("style_name") or p.get("name", "")
    p["features"] = lock.get("features") or p.get("features", "")
    p["color"] = lock.get("palette") or p.get("color", "")
    p["color_en"] = lock.get("palette_en") or p.get("color_en", "")
    return p


def _build(title, summary, audience, tone, preset, ratio, mode, lock=None, kicker=""):
    p = preset
    checklist = [
        "主标题是否准确，有没有缺笔或乱码",
        "缩到手机尺寸，标题是否仍可读",
        "主体与主标题是否落在中央 1:1 安全区（居中裁成方形不丢内容）",
        "是否只有一个主色和一个视觉焦点",
        "遮住标题，画面是否仍能猜到主题",
        "有没有多余小字、水印或 logo",
    ]
    if mode == "image":
        zh = f"""主题：{title} · 公众号文章配图
用途：微信公众号首图，{ratio} 横版
受众：{audience}
情感基调：{tone}
内容背景：{summary}
画风：{p['id']} · {p['name']}。核心特征：{p['features']}
主题色：{p['color']}，单色统领画面，最多一个点缀色
构图要求：
1. 先设计一个视觉隐喻，再出图，不要直接堆叠文章里的名词
2. 画面主体明确，留白充足，缩到手机列表尺寸仍能辨认
3. 主体与视觉焦点必须落在画面正中的 1:1 安全区内（以短边为边长的居中正方形），
   两侧只放可被裁掉的背景/装饰，居中裁成方形后主体仍完整
4. 画面中不要出现任何文字（封面短文案由后期本地叠加，不写进画面）
禁止：文字、错别字、水印、二维码、logo、密集元素、多人合影"""
        en = f"""Editorial cover illustration for a WeChat article.
Topic: {title}
Audience: {audience}
Mood: {tone}
Context: {summary}
Visual style: {p['name']} ({p['id']}); {p['en']}
Color: {p['color_en']}, one dominant color, at most one accent.
Aspect ratio: {ratio}.
Composition: design a visual metaphor first, then render. One clear subject,
generous negative space, readable at mobile thumbnail size.
Keep the main subject inside the centered 1:1 safe area (a centered square as
wide as the image height); side margins may only hold croppable background or
decoration, so a center-square crop keeps the subject complete.
No text in the image.
Negative: text, gibberish, watermark, QR code, logo, crowded collage."""
    else:
        zh = f"""主题：{title} · 公众号文章封面
用途：微信公众号首图，{ratio} 横版
受众：{audience}
情感基调：{tone}
内容背景：{summary}
画风：{p['id']} · {p['name']}。核心特征：{p['features']}
主题色：{p['color']}，单色统领画面，最多一个点缀色
构图要求：
1. 先设计一个视觉隐喻，再出图，不要直接堆叠文章里的名词
2. 画面主体明确，留白充足，缩到手机列表尺寸仍能辨认
3. 主标题与主体必须落在画面正中的 1:1 安全区内（以短边为边长的居中正方形），
   两侧只放可被裁掉的背景/装饰，居中裁成方形后标题与主体仍完整
4. 主标题文字必须准确呈现：「{title}」，字号最大，最多两行
5. 最多一行副标题，其他小字尽量没有
6. 文字参与构图，图文一体，不要做成后期贴上的横条
禁止：错别字、乱码、水印、二维码、logo、密集小字、多人合影、无关装饰"""
        en = f"""Editorial cover illustration for a WeChat article.
Topic: {title}
Audience: {audience}
Mood: {tone}
Context: {summary}
Visual style: {p['name']} ({p['id']}); {p['en']}
Color: {p['color_en']}, one dominant color, at most one accent.
Aspect ratio: {ratio}.
Composition: design a visual metaphor first, then render. One clear subject,
generous negative space, readable at mobile thumbnail size.
Keep the title and main subject inside the centered 1:1 safe area (a centered
square as wide as the image height); side margins may only hold croppable
background or decoration, so a center-square crop keeps them complete.
Main title text (render exactly, largest element, max two lines): "{title}".
At most one short subtitle; avoid other small text. Text must be part of the
composition, not a pasted banner.
Negative: gibberish text, typos, watermark, QR code, logo, dense small text,
crowded collage, unrelated decoration."""

    if lock:
        suffix = visual_style.prompt_suffix(lock)
        zh += f"\n统一风格锁（同篇所有图片共用）：{suffix}"
        en += f"\nUnified style lock (same for every image in this article): {suffix}"

    lines = [
        f"# 封面提示词：{title}",
        "",
        "## 推荐组合",
        f"- 风格：`{p['id']}` · {p['name']}",
        f"- 主题色：{p['color']}",
        f"- 比例：{ratio}",
        f"- 模式：{'纯图' if mode == 'image' else '图文一体'}",
        "- 1:1 安全区：主体与主标题落在画面正中的居中正方形（短边为边长），导出 `assets/cover-square.png` 时按中央裁切",
        "",
        "## 中文提示词",
        "",
        "```text",
        zh,
        "```",
        "",
        "## English Prompt",
        "",
        "```text",
        en,
        "```",
        "",
    ]
    if mode == "image":
        lines += [
            "## 封面短文案（后期叠加，不写进提示词）",
            "",
            "> 纯图模式提示词禁止任何文字；封面标题/短文案单独留在这里，出图后本地叠字或交给排版使用。",
            "",
            f"- 主标题：{title}",
            f"- 短文案（`meta.cover_kicker`）：{kicker or '（未设置；可用 --kicker 或在 meta.json 写 cover_kicker）'}",
            "",
        ]
    if lock:
        lines += [
            "## 统一风格锁（与章节插画共用）",
            "",
            f"- 风格：`{lock.get('style_code', '')}` · {lock.get('style_name', '')}",
            f"- 特征：{lock.get('features', '')}",
            f"- 配色：{lock.get('palette', '')}",
            f"- 画幅：章节插画 {lock.get('aspect', '16:9')}（封面按上文比例）",
            f"- 负向词：{lock.get('negative', '')}",
            "- 锁文件：`assets/style-lock.json`（全篇同一把锁，别逐条改）",
            "",
        ]
    lines += ["## 出图后检查", ""]
    lines += [f"- [ ] {c}" for c in checklist]
    lines += ["", "> 提示词改编自 handraw-style（作者 yang0，https://github.com/yang0/handraw-style）。"]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="生成手绘风封面提示词")
    ap.add_argument("--dir", default=None, help="文章工作区（默认最新一篇）")
    ap.add_argument("--title", default=None)
    ap.add_argument("--summary", default=None, help="覆盖自动摘要（约 200 字）")
    ap.add_argument("--audience", default=None)
    ap.add_argument("--tone", default=None, help="情绪基调，如克制 / 松弛 / 紧迫")
    ap.add_argument("--style-id", default=None, help="风格编号，如 #FE-053")
    ap.add_argument("--style-name", default=None)
    ap.add_argument("--color", default=None, help="主题色，如 C-26 柿子橙")
    ap.add_argument("--ratio", default="2.35:1")
    ap.add_argument("--mode", choices=["text", "image"], default="text")
    ap.add_argument("--kicker", default=None, help="封面短文案（默认读 meta.cover_kicker；仅纯图模式留档，不混入提示词）")
    ap.add_argument("--out", default=None, help="默认 assets/cover-prompt.md")
    args = ap.parse_args()

    ws = workspace.resolve_workspace(args.dir)
    meta = workspace.load_meta(ws)
    article = (ws / "article.md").read_text(encoding="utf-8")
    title = args.title or meta.get("title") or "未命名文章"
    style_id = meta.get("style") or "xiaoyue"
    preset = PRESETS.get(style_id, DEFAULT)
    preset = _choose_style(preset, args.style_id, args.style_name, args.color)

    summary = args.summary or _summary(article)
    audience = args.audience or f"关注{style_mod.resolve(style_id).get('label', '内容')}的读者"
    tone = args.tone or "克制、实用"

    lock = visual_style.ensure(ws)
    preset = _preset_from_lock(preset, lock)
    kicker = args.kicker if args.kicker is not None else (meta.get("cover_kicker") or "")
    md = _build(title, summary, audience, tone, preset, args.ratio, args.mode, lock=lock, kicker=kicker)
    if args.out:
        out = Path(args.out)
        out = out if out.is_absolute() else ws / out
    else:
        out = ws / "assets" / "cover-prompt.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")

    print(f"✓ 封面提示词：{out}")
    print(f"  组合：{preset['id']} · {preset['name']} ／ {preset['color']} ／ {args.ratio}")
    print("  默认只出提示词，不调用生图；出图后存为 assets/cover.png 即可被 build/publish 使用。")


if __name__ == "__main__":
    main()
