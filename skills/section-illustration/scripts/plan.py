#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解析文章章节，生成章节插画计划（隐喻、标题、小注、提示词）。

输出 assets/fig-plan.md（另出机读 fig-plan.json），已有配图的章节跳过。
全篇提示词共用 assets/style-lock.json 里的同一段风格锁，保证风格一致。

默认 text_mode=inline：中文标题/小注写进提示词，让生图模型连文字一起生成；
text_mode=overlay 是回退：生图模型中文支持不好时，出无字图再用 annotate.py 本地叠字。
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from lib import visual_style, workspace  # noqa: E402

RECIPES = [
    (("值不值", "判断", "筛选", "要不要"), "FILTER", "A large funnel formed by a curling film strip; many small play-button symbols fall into the funnel from above; two blank note cards slide out at the bottom."),
    (("转写", "文字", "时间戳", "定位"), "TRANSCRIBE", "A long horizontal strip of paper with an audio waveform turning into evenly spaced segments; a fountain pen resting beside it; one segment lightly circled in blue."),
    (("提示词", "AI", "提炼", "分段", "三步"), "PROCESS", "A vintage typewriter feeding a long sheet of paper in, and three short blank cards coming out; a small blue stamp mark on each card."),
    (("证据", "截图", "帧", "画面"), "FRAME", "A long horizontal film strip; a single frame is circled with a rough blue marker loop; a pair of scissors is cutting the strip near the circled frame."),
    (("笔记", "模板", "复用", "归档", "整理"), "TEMPLATE", "A clipboard with a blank grid template; several loose blank note cards being slotted into the grid like puzzle pieces; one hand-drawn arrow shows the flow."),
    (("看点", "清单", "目录"), "INDEX", "Five blank rectangular index cards fanned out on a desk, slightly overlapping, one card lifted by a paper clip, a small blue dot on each card."),
    (("结束", "行动", "END", "下次"), "CLOSING", "A closed notebook with a blue ribbon bookmark and a pen resting on top; a single play-button symbol embossed on the cover, lightly circled in blue."),
    (("变化", "升级", "交付", "成品", "能力", "这一代"), "DELIVERY", "A small cardboard box on a desk, its flaps open, a finished paper model rising out of it; a few loose screws and an instruction sheet pushed aside."),
    (("场景", "上手", "试试", "今天"), "TRYOUT", "Three blank cards standing like small signposts on a desk, each with a paper arrow pointing a different way; a pencil lying across the middle card."),
    (("坑", "风险", "局限", "短板", "幻觉", "问题"), "PITFALL", "A straight paper path with three small holes punched through it; a pencil hovering above one hole, a blue warning triangle drawn on a scrap of paper beside it."),
    (("换", "等", "取舍", "适合", "什么人"), "DECIDE", "Two blank index cards on a scale made of a pencil and a ruler; the scale tilts slightly, a small blue dot marking the heavier side."),
    (("建议", "小任务", "第一步", "验证", "30 分钟"), "FIRST-STEP", "A single blank card pinned to a corkboard with a blue tack, a timer drawn beside it, an arrow pointing to one short starting line."),
    (("小版本", "版本", "更新", "发布", "上新"), "RELEASE", "A freshly opened paper box on a desk, a neat stack of new blank cards sliding out; an old stack tied with string set aside; one small blue tab on the front card."),
    (("基准", "分数", "对比", "评测", "得分", "榜单"), "BENCHMARK", "A ruler lying flat as a baseline, five small columns of stacked paper slips rising above it like a bar chart; a pencil drawing an upward arrow; the tallest column marked with a small blue square."),
    (("效率", "编程", "代码", "开发", "写代码"), "EFFICIENCY", "A winding paper path across a desk; a small paper plane with a blue nose flying over it; a stopwatch drawn in thin blue lines by the starting line."),
    (("3D", "从零", "搭建", "项目"), "BUILD", "Loose blank blocks and a set of small wooden cubes being stacked into a small house model; a blueprint sheet and a pencil beside it, one cube circled in blue."),
]

FALLBACK_PROMPTS = [
    "A desk with a few blank cards, a pencil and a paper clip, one card slightly lifted.",
    "A small potted plant on a desk beside a stack of blank cards, one leaf turned toward the light.",
    "An open notebook on a desk with a paper bookmark, a magnifying glass resting across its blank pages.",
    "A stack of blank paper sheets with a folded paper boat on top, a blue paper clip beside it.",
    "A wooden signpost with three blank arrow signs pointing different ways, a pencil leaning on it.",
]


def _clean(text: str) -> str:
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"[*_`=+#>]", "", text)
    return text.strip()


def _first_line(body):
    in_code = False
    for raw in body:
        s = raw.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code or not s or s.startswith("![") or s.startswith(":::"):
            continue
        m = re.match(r"^[-*]\s+(.+)$", s) or re.match(r"^\d+[.)、]\s*(.+)$", s)
        text = _clean(m.group(1) if m else s)
        for sent in re.split(r"[。！？；]", text):
            sent = _clean(sent)
            if "：" in sent:
                sent = sent.split("：", 1)[1].strip()
            if sent:
                return sent
    return ""


def _clip(text: str, limit: int) -> str:
    """截到 limit 字以内：不切断英文单词/数字，多余部分补 …。"""
    text = text.strip().strip("，。！？；：、 ")
    if len(text) <= limit:
        return text
    cut = text[: limit - 1]
    while cut and cut[-1].isascii() and cut[-1].isalnum():
        cut = cut[:-1]
    return cut.rstrip(" ，。！？；：、") + "…"


TEXT_MODES = ("inline", "overlay")
NO_TEXT_HINT = "No text, no letters, no numbers, no watermark in the image."


def _inline_text(num: str, title: str, subtitle: str) -> str:
    """默认路径：把要显示的中文文字直接写进提示词，让生图模型连文字一起画。"""
    bits = []
    if num:
        bits.append(f'small section number "{num}"')
    bits.append(f'main title "{title}"')
    bits.append(f'small caption "{subtitle}"')
    return (
        "Hand-lettered Chinese text inside the illustration, drawn in the same ink and "
        "spelled exactly as given: " + ", ".join(bits) + ". No other text or watermark."
    )


def plan(ws: Path, text_mode: str = "inline"):
    if text_mode not in TEXT_MODES:
        raise ValueError(f"text_mode must be one of {TEXT_MODES}: {text_mode!r}")
    text = (ws / "article.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith("## ")]
    lock = visual_style.ensure(ws)
    suffix = visual_style.prompt_suffix(lock)
    sections = []
    for pos, start in enumerate(starts):
        end = starts[pos + 1] if pos + 1 < len(starts) else len(lines)
        title = lines[start][3:].strip()
        body = lines[start + 1:end]
        has_image = any(re.match(r"^\s*!\[", line) for line in body)
        m = re.match(r"^([0-9]{1,2}|[一二三四五六七八九十]+|∞)\s*[、.．｜|]\s*(.+)$", title)
        num, name = (m.group(1), m.group(2)) if m else ("", title)
        sub = _first_line(body)
        sub = re.sub(r"^[\d一二三四五六七八九十]+[、.．]\s*", "", sub)
        # 关键词既看小节标题，也看首句，避免标题太抽象时全落到通用图
        haystack = name + " " + sub
        prompt = next((p for keys, _, p in RECIPES if any(k in haystack for k in keys)), None)
        if not prompt:
            prompt = FALLBACK_PROMPTS[pos % len(FALLBACK_PROMPTS)]
        subtitle = _clip(sub, 12)
        if text_mode == "overlay":
            full_prompt = f"{prompt} {NO_TEXT_HINT} {suffix} Aspect ratio: 16:9."
        else:
            full_prompt = f"{prompt} {_inline_text(num, name, subtitle)} {suffix} Aspect ratio: 16:9."
        sections.append({
            "order": pos + 1,
            "num": num,
            "title": name,
            "subtitle": subtitle,
            "out": f"assets/figs/s{pos + 1:02d}.png",
            "skip": has_image,
            "text_mode": text_mode,
            "prompt": full_prompt,
        })
    return sections


def render(ws: Path, sections):
    lock = visual_style.load(ws)
    rows = []
    for sec in sections:
        status = "已有配图，跳过" if sec["skip"] else "待生成"
        rows.append(f"### {sec['order']:02d} {sec['title']}\n")
        rows.append(f"- 状态：{status}")
        rows.append(f"- 输出：`{sec['out']}`")
        if sec.get("text_mode") == "overlay":
            rows.append(f"- 叠字（本地 annotate 回退）：节号 `{sec['num'] or '无'}` · 标题 `{sec['title']}` · 小注 `{sec['subtitle']}`")
        else:
            rows.append(f"- 画面文字（提示词直接生成）：节号 `{sec['num'] or '无'}` · 标题 `{sec['title']}` · 小注 `{sec['subtitle']}`")
        rows.append(f"- 提示词：\n\n```text\n{sec['prompt']}\n```\n")
    tail = (
        "---\n\n"
        "出图：按每条「提示词」用生图模型出图（整组共用上面的风格锁，不要改风格段）；"
        "文字已写进提示词，让生图模型连文字一起生成。存为 `assets/figs/sNN-raw.png`，再运行\n"
        "`python skills/section-illustration/scripts/apply.py --dir <workspace>` 插入正文。\n\n"
        "回退（只在生图模型中文支持不好、乱码/缺笔时用）：\n"
        "`python skills/section-illustration/scripts/plan.py --dir <workspace> --text-mode overlay` "
        "生成无字提示词 → 出图存 `assets/figs/sNN-raw.png` → "
        "`python skills/section-illustration/scripts/apply.py --dir <workspace> --annotate` 本地叠字。\n\n"
        "> 状态说明：本文件只是提示词计划（asset_status=ai_planned），尚未出图、尚未插入正文；"
        "`apply.py` 成功回填后才算配图完成（asset_status=ai_applied）。\n"
    )
    content = (
        "# 章节插画计划\n\n"
        + visual_style.markdown_block(lock)
        + "\n---\n\n"
        + "\n".join(rows)
        + "\n"
        + tail
    )
    out = ws / "assets" / "fig-plan.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(content, encoding="utf-8")
    (ws / "assets" / "fig-plan.json").write_text(
        json.dumps(
            [
                {k: sec[k] for k in ("order", "num", "title", "subtitle", "out", "skip", "text_mode", "prompt")}
                for sec in sections
            ],
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return out


def main():
    ap = argparse.ArgumentParser(description="生成章节插画计划")
    ap.add_argument("--dir", default=None)
    ap.add_argument("--text-mode", choices=list(TEXT_MODES), default="inline",
                    help="inline=文字写进提示词由生图模型直接生成（默认）；"
                         "overlay=无字图+本地 annotate 叠字（仅生图模型中文支持不好时用）")
    args = ap.parse_args()
    ws = workspace.resolve_workspace(args.dir)
    sections = plan(ws, text_mode=args.text_mode)
    out = render(ws, sections)
    workspace.update_meta(ws, asset_status="ai_planned")
    todo = [s for s in sections if not s["skip"]]
    print(f"✓ 计划已写入：{out}")
    print(f"  章节 {len(sections)} 个，待生成 {len(todo)} 张，跳过 {len(sections) - len(todo)} 个")
    if args.text_mode == "overlay":
        print("  回退模式：提示词是无字图；出图后记得 apply.py --annotate 叠字")


if __name__ == "__main__":
    main()
