#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解析文章章节，生成章节插画计划（隐喻、标题、小注、提示词）。

输出 assets/fig-plan.md，已有配图的章节跳过。
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from lib import workspace  # noqa: E402

STYLE_SUFFIX = (
    "Minimal hand-drawn editorial illustration, white paper background, thin Klein blue "
    "and black ink lines, flat, generous negative space, subtle paper texture, deadpan, "
    "no text, no letters, no numbers, no watermark, 16:9."
)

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


def plan(ws: Path):
    text = (ws / "article.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith("## ")]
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
            prompt = "A desk with a few blank cards, a pencil and a paper clip, one card slightly lifted."
        sections.append({
            "order": pos + 1,
            "num": num,
            "title": name,
            "subtitle": sub[:12],
            "out": f"assets/figs/s{pos + 1:02d}.png",
            "skip": has_image,
            "prompt": prompt + " " + STYLE_SUFFIX,
        })
    return sections


def render(ws: Path, sections):
    rows = []
    for sec in sections:
        status = "已有配图，跳过" if sec["skip"] else "待生成"
        rows.append(f"### {sec['order']:02d} {sec['title']}\n")
        rows.append(f"- 状态：{status}")
        rows.append(f"- 输出：`{sec['out']}`")
        rows.append(f"- 叠字：节号 `{sec['num'] or '无'}` · 标题 `{sec['title']}` · 小注 `{sec['subtitle']}`")
        rows.append(f"- 提示词：\n\n```text\n{sec['prompt']}\n```\n")
    content = "# 章节插画计划\n\n" + "\n".join(rows)
    out = ws / "assets" / "fig-plan.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(content, encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser(description="生成章节插画计划")
    ap.add_argument("--dir", default=None)
    args = ap.parse_args()
    ws = workspace.resolve_workspace(args.dir)
    sections = plan(ws)
    out = render(ws, sections)
    todo = [s for s in sections if not s["skip"]]
    print(f"✓ 计划已写入：{out}")
    print(f"  章节 {len(sections)} 个，待生成 {len(todo)} 张，跳过 {len(sections) - len(todo)} 个")


if __name__ == "__main__":
    main()
