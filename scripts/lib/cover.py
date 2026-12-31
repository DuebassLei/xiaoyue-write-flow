# -*- coding: utf-8 -*-
"""封面生成：默认走 skills/cover-templates/editorial-blue 模板（蓝图编辑体），
模板渲染失败时回退到按排版主题配色的纯色版（PIL），全程不依赖生图服务。
"""
from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, Optional, Tuple

from . import fonts, workspace as workspace_mod

TEMPLATE_DIR = Path(__file__).resolve().parents[2] / "skills" / "cover-templates" / "editorial-blue"

PLAYWRIGHT_HINT = (
    "未安装可选依赖 playwright，封面模板无法渲染，已回退纯色版。\n"
    "  安装：pip install -r requirements-optional.txt && python -m playwright install chromium"
)


def _css_value(css: str, key: str) -> str:
    m = re.search(rf"(?:^|;)\s*{re.escape(key)}\s*:\s*([^;]+)", css or "")
    return m.group(1).strip() if m else ""


def _hex_to_rgb(value: str, fallback: Tuple[int, int, int]) -> Tuple[int, int, int]:
    v = (value or "").strip().lstrip("#")
    if len(v) == 3:
        v = "".join(ch * 2 for ch in v)
    if len(v) != 6:
        return fallback
    try:
        return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return fallback


def _luminance(rgb: Tuple[int, int, int]) -> float:
    r, g, b = (c / 255 for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _font(size: int, bold: bool = True):
    # 找不到中文字体时会抛 FontNotFoundError，由调用方报错退出，绝不静默画方块。
    return fonts.load_font(size, bold=bold)


def _wrap(title: str, size: int, width: int, margin: int):
    from PIL import ImageDraw, Image
    dummy = Image.new("RGB", (width, 10))
    draw = ImageDraw.Draw(dummy)
    font = _font(size)
    limit = width - margin * 2
    lines, cur = [], ""
    for ch in title:
        trial = cur + ch
        if draw.textlength(trial, font=font) > limit and cur:
            lines.append(cur)
            cur = ch
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines, font


def _split_title(title: str) -> Tuple[str, str]:
    """把标题拆成封面两行主标题：优先按分隔符，其次在中间附近断行。"""
    title = (title or "").strip()
    for sep in ("：", ":", "｜", "|", "——"):
        if sep in title:
            left, right = title.split(sep, 1)
            left, right = left.strip(), right.strip()
            if left and right:
                return left, right
    if len(title) <= 15:
        return title, ""
    mid = len(title) // 2
    for i in range(min(len(title) - 1, mid + 4), max(1, mid - 4), -1):
        if title[i - 1] in " 　-—·、，,：":
            return title[:i].strip(), title[i:].strip()
    return title[:mid].strip(), title[mid:].strip()


# 封面副信息的关键词提取：只从文章的小标题里取内容短语，绝不使用风格 label。
_HEAD_PREFIX = re.compile(
    r"^\s*(?:∞|[（(]?(?:[一二三四五六七八九十百]+|\d{1,2})[）)]?)\s*[、.．:：｜|\-—]\s*")
_QUANT_PREFIX = re.compile(
    r"^(?:一个|一种|一件|一条|一套|一张|一份|一场|一段|三个|两个|四个|五个|几个|"
    r"这代|这次|这份|这张|这些|那些)")
_HARD_WORDS = ("另外", "最后", "其实", "当然", "不过", "但是", "而且", "还有", "以及",
               "同时", "首先", "其次", "然后", "接着", "再说", "再看", "先说",
               "从", "到", "把", "让", "给", "对", "向", "在", "是", "用", "它")
_HARD_RE = re.compile(r"^(?:" + "|".join(map(re.escape, sorted(_HARD_WORDS, key=len, reverse=True))) + ")")
_CHAIN_RE = re.compile(r"^(?:(?:更|也|还|就)?(?:敢|会|能|要|想|开始|继续))+")
_SOFT_WORDS = ("更", "也", "还", "就", "才", "又", "再", "先", "别", "不要", "不再",
               "只", "仅", "不", "没", "没有", "可", "可以", "能", "会", "要", "想",
               "敢", "开始", "继续")
_SOFT_RE = re.compile(r"^(?:" + "|".join(map(re.escape, sorted(_SOFT_WORDS, key=len, reverse=True))) + ")")
_GENERIC_WORDS = {
    "新特点", "特点", "变化", "东西", "事情", "问题", "方法", "建议", "场景", "清单",
    "工具", "能力", "重点", "总结", "收尾", "看点", "小节", "部分", "这里", "这个",
    "那个", "地方", "时候", "文字", "我们", "你们", "他们", "三个", "两个", "一个",
    "一件", "一下", "今天", "现在", "之前", "之后", "什么", "怎么", "为什么", "要不要",
    "是不是", "有没有", "能不能", "值不值", "干货", "实测", "亲测", "入口", "定位",
    "做法", "用法", "玩法", "思路", "经验", "记录", "分享", "盘点", "合集", "往前冲",
    "给建议", "先定风格",
}
_IGNORE_HEADINGS = {
    "看点", "写在最后", "说两句收尾", "收尾", "结尾", "总结", "写在前面", "前言",
    "我的建议", "后记", "尾声", "the end", "theend", "∞",
}
_DOMAIN_SUFFIX = re.compile(
    r"(模式|边界|权限|视频|音频|画面|声音|交付|工作流|清单|报告|代码|模型|评测|成本|"
    r"能力|功能|风险|安全|隐私|提示词|插画|漫图|笔记|转写|转录|记忆|任务|场景|工具|"
    r"效率|价格|升级|变化|搜索|写作|编程|电脑|文档|数据|产品|系统|平台|标准|指标|"
    r"流程|步骤|结构|定位|框架|链路|风格|成品|自动化|智能体|动画|游戏|法律|电路|"
    r"建模|整理|待办|会议|录音)$")


def _clean_heading(text: str) -> str:
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[*_`=+~]", "", text)
    return _HEAD_PREFIX.sub("", text).strip()


def _strip_hard_lead(text: str):
    """去掉「从/到/把/是它……」等引导词，返回 (结果, 是否改动)。"""
    changed = False
    for _ in range(4):
        m = _HARD_RE.match(text)
        if not m:
            break
        rest = text[m.end():].strip(" -—·/")
        if not rest:
            break
        text, changed = rest, True
    if changed:
        m = _CHAIN_RE.match(text)
        if m and len(text) - m.end() >= 2:
            text = text[m.end():].strip()
    return text, changed


def _heading_candidates(clause: str, index: int):
    text = re.sub(r"[「」『』“”\"'《》【】]", "", clause).strip(" -—·/")
    text = _QUANT_PREFIX.sub("", text).strip()
    if not text or len(text) > 12:
        return []
    found = []
    if "的" in text:
        suffix = text.rsplit("的", 1)[-1].strip()
        if 2 <= len(suffix) <= 6:
            found.append((suffix, 2))
    if _HARD_RE.match(text):
        stripped, changed = _strip_hard_lead(text)
        if changed and stripped != text and 2 <= len(stripped) <= 7:
            found.append((stripped, 0))
    else:
        if 2 <= len(text) <= 7:
            found.append((text, 0 if not _SOFT_RE.match(text) else -2))
        if len(text) > 6 and _SOFT_RE.match(text):
            m = _SOFT_RE.match(text)
            stripped = text[m.end():].strip(" -—·/")
            if 2 <= len(stripped) <= 7:
                found.append((stripped, -1))

    result, seen = [], set()
    for word, bonus in found:
        word = word.strip(" -—·/")
        if not word or word in seen or word in _GENERIC_WORDS:
            continue
        seen.add(word)
        if word[0] in "的地得" or word[-1] in "的地得吗呢吧啊":
            continue
        if re.search(r"(?:什么|怎么|为什么|哪些|哪里|多少)$", word):
            continue
        if len(re.findall(r"[\u4e00-\u9fffA-Za-z]", word)) < 2:
            continue
        if re.fullmatch(r"\d+(?:\.\d+)?[a-zA-Z%]*", word):
            continue
        result.append((word, bonus, index))
    return result


def _keyword_score(word: str, bonus: int, index: int) -> int:
    n = len(re.sub(r"\s+", "", word))
    score = bonus + (5 if 3 <= n <= 5 else 3 if n in (2, 6) else 1)
    if index == 0:
        score += 1
    if _DOMAIN_SUFFIX.search(word):
        score += 2
    return score


def extract_keywords(text: str, limit: int = 4, budget: int = 18) -> str:
    """从文章的二级标题提炼封面副信息（3–4 个内容短语，用 · 分隔）。

    纯规则、无模型依赖：去掉序号与「从/把/是」等引导词，优先保留 3–6 字、
    带内容指向的短语；总字数受预算约束，避免副信息在封面上折行。
    """
    headings = []
    for level in ("## ", "### "):
        for line in (text or "").splitlines():
            m = re.match(r"^" + re.escape(level) + r"(.+?)\s*$", line)
            if not m:
                continue
            heading = _clean_heading(m.group(1))
            if heading and heading.lower() not in _IGNORE_HEADINGS:
                headings.append(heading)
        if headings:
            break

    picked = []
    for heading in headings:
        clauses = [c.strip() for c in re.split(r"[，,。；;：:！!？?｜|]", heading) if c.strip()]
        for index, clause in enumerate(clauses):
            if clause.lower() in _IGNORE_HEADINGS:
                continue
            candidates = _heading_candidates(clause, index)
            if not candidates:
                continue
            best = max(candidates, key=lambda item: (
                _keyword_score(*item),
                -abs(len(re.sub(r"\s+", "", item[0])) - 4.5),
                -item[2],
            ))[0]
            if best in picked or any(best in old or old in best for old in picked):
                break
            size = len(re.sub(r"\s+", "", best))
            if picked and sum(len(re.sub(r"\s+", "", old)) for old in picked) + size > budget:
                break
            picked.append(best)
            break
        if len(picked) >= limit:
            break
    return " · ".join(picked)


def default_subtitle(workspace) -> str:
    """封面默认副信息：meta.cover_sub 显式指定优先，否则取文章小标题关键词。

    不再回退到风格 label ——「人味写作风格」这类风格名不是文章内容。
    """
    ws = Path(workspace)
    meta = workspace_mod.load_meta(ws)
    if "cover_sub" in meta and isinstance(meta.get("cover_sub"), str):
        return meta["cover_sub"].strip()
    try:
        text = (ws / "article.md").read_text(encoding="utf-8")
    except OSError:
        return ""
    return extract_keywords(text)


def generate_template(workspace, title: str, out=None, sub: str = "",
                      kicker: str = "", brand: str = "", art: str = "docs",
                      badge: str = "", wm: str = "", scale: float = 2) -> Optional[Path]:
    """用 editorial-blue 模板渲染封面（Playwright + 本机 Chrome）。

    模板已按中央 1:1 安全区排版：主标题与线稿主体落在居中 460×460 区域内，
    两侧只放可被裁掉的背景/辅助元素。返回 PNG 路径；模板缺失或渲染失败时
    返回 None，并由这里打印回退原因，由调用方回退纯色版——不再静默降级。
    """
    render = TEMPLATE_DIR / "render.py"
    if not render.exists():
        print(f"[提示] 封面模板不存在：{render}，回退纯色版", file=sys.stderr)
        return None
    if importlib.util.find_spec("playwright") is None:
        print(f"[提示] {PLAYWRIGHT_HINT}", file=sys.stderr)
        return None
    ws = Path(workspace)
    if out:
        out_path = Path(out)
        if not out_path.is_absolute():
            out_path = ws / out_path
    else:
        out_path = ws / "assets" / "cover.png"

    blue, black = _split_title(title)
    # badge / wm / kicker 始终显式传参：空串即隐藏，绝不落到模板残留的通用文案。
    cmd = [sys.executable, str(render), "--blue", blue, "--black", black,
           "--sub", sub, "--kicker", kicker, "--badge", badge or "",
           "--art", art, "--wm", wm or "",
           "--out", str(Path(out_path).resolve()), "--scale", str(scale)]
    if brand:
        cmd += ["--brand", brand]
    # 子进程显式用 UTF-8 输出，父进程按 UTF-8 解码；避免 Windows 控制台 GBK/UTF-8
    # 混用时读取管道抛 UnicodeDecodeError（会让渲染结果变成空输出）。
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=180, cwd=str(TEMPLATE_DIR), env=env)
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"[提示] 封面模板渲染调用失败（{exc}），回退纯色版", file=sys.stderr)
        return None
    if result.returncode != 0 or not out_path.exists():
        detail = (result.stderr or result.stdout or "").strip().splitlines()
        reason = detail[-1] if detail else f"退出码 {result.returncode}"
        print(f"[提示] 封面模板渲染失败（{reason}），回退纯色版", file=sys.stderr)
        return None
    return out_path


def export_square(cover_path, out=None) -> Path:
    """从封面中央裁出 1:1 安全区（短边为边长居中裁切），默认输出同目录 cover-square.png。

    1:1 分享卡/部分列表页会按中心方形裁切，主体与主标题都应在中央安全区内。
    """
    from PIL import Image

    src = Path(cover_path)
    with Image.open(src) as im:
        w, h = im.size
        side = min(w, h)
        left = (w - side) // 2
        top = (h - side) // 2
        square = im.crop((left, top, left + side, top + side))
        target = Path(out) if out else src.with_name("cover-square.png")
        if not target.is_absolute():
            target = src.parent / target
        target.parent.mkdir(parents=True, exist_ok=True)
        square.save(target, "PNG")
    return target


def generate(workspace, title: str, theme: Dict, out=None,
             size=(1080, 460), kicker: str = "", use_template: bool = True) -> Path:
    """生成封面 PNG（同时导出中央 1:1 的 cover-square.png）。

    默认走 editorial-blue 模板，失败回退纯色版。
    kicker 参数沿用旧名，实际作为封面副信息；未传时从文章内容提取关键词。
    """
    sub = kicker or default_subtitle(workspace)
    path = None
    if use_template:
        try:
            path = generate_template(workspace, title, out=out, sub=sub)
        except Exception as exc:  # noqa: BLE001 - 模板是可选能力，任何异常都回退
            print(f"[提示] 封面模板渲染异常（{exc}），回退纯色版", file=sys.stderr)
            path = None
    if not path:
        path = generate_plain(workspace, title, theme, out=out, size=size, kicker=sub)
    export_square(path)
    return path


def generate_plain(workspace, title: str, theme: Dict, out=None,
                   size=(1080, 460), kicker: str = "") -> Path:
    """纯色版封面：按排版主题配色，PIL 直接绘制。"""
    from PIL import Image, ImageDraw

    ws = Path(workspace)
    width, height = size
    bg = _hex_to_rgb(_css_value(theme.get("page", ""), "background-color"), (255, 255, 255))
    fg = _hex_to_rgb(_css_value(theme.get("page", ""), "color"), (31, 35, 41))
    accent = _hex_to_rgb(_css_value(theme.get("h2num", ""), "background-color"), (192, 57, 43))
    if _luminance(bg) < 0.45:
        fg = (245, 246, 248)
    if _luminance(accent) > 0.82:
        accent = (192, 57, 43)

    img = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(img)
    margin = 84

    # 左侧主题色竖条
    draw.rectangle([0, 0, 14, height], fill=accent)

    if kicker:
        kfont = _font(30, bold=False)
        draw.text((margin, 64), kicker, font=kfont, fill=accent)

    title = (title or "").strip()
    for fs in range(68, 36, -4):
        lines, font = _wrap(title, fs, width, margin)
        line_h = int(fs * 1.35)
        if len(lines) <= 3 and len(lines) * line_h <= height - 190:
            break

    total_h = len(lines) * line_h
    y = 64 + (56 if kicker else 0) + max(0, (height - 170 - total_h) // 2)
    for line in lines:
        draw.text((margin, y), line, font=font, fill=fg)
        y += line_h

    if out:
        out_path = Path(out)
        if not out_path.is_absolute():
            out_path = ws / out_path
    else:
        out_path = ws / "assets" / "cover.png"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG")
    return out_path
