#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""标题体检：字数、前 15 字、点名、数字、标点、禁用词。

规则来自 skills/title-craft（改编自 lengyi-title，MIT），并按本项目
微信公众号标题上限 26 字做了收紧。
"""
import argparse
import json
import re
import sys
from pathlib import Path

BANNED = [
    "震惊", "惊呆了", "天塌了", "封神了", "逆天了", "真牛逼", "不看后悔",
    "细思极恐", "颠覆认知", "速看", "必看", "必转", "终极指南", "深度好文",
    "干货满满", "万万没想到", "竟然", "居然", "彻底", "赋能", "助力",
    "新纪元", "新范式", "全方位", "多维度",
    "最强", "第一", "100%", "必爆", "保证",
]
GENERIC = ["某大模型", "这个AI工具", "一款新产品", "某大厂"]
PROPER = re.compile(r"[A-Za-z][A-Za-z0-9.\-+]*")
CN_BRANDS = (
    "豆包", "千问", "通义", "文心", "元宝", "即梦", "可灵", "剪映", "飞书",
    "扣子", "智谱", "讯飞", "腾讯", "阿里", "字节", "百度", "华为", "小米",
)
HOOKS = ("免费", "零门槛", "教程", "实测", "玩法", "清单", "指南", "复盘", "方法", "步骤", "我")


def char_count(title: str) -> int:
    return len(re.sub(r"\s", "", title))


def check(title: str, article_text: str | None = None):
    title = title.strip()
    issues = []  # (level, message)
    n = char_count(title)

    if n > 30:
        issues.append(("error", f"共 {n} 字，超过 30 字硬上限"))
    elif n > 27:
        issues.append(("warn", f"共 {n} 字，超过微信建议上限 26，也超过 22–27 目标区间"))
    elif n > 26:
        issues.append(("warn", f"共 {n} 字，超出微信 26 字上限"))
    elif n < 15:
        issues.append(("info", f"共 {n} 字，偏短，可能缺信息量"))

    has_digit = bool(re.search(r"\d", title))
    if not has_digit:
        issues.append(("warn", "没有数字，缺量化锚点（时间/数量/价格都算）"))

    has_proper = bool(PROPER.search(title)) or any(b in title for b in CN_BRANDS)
    if not has_proper:
        issues.append(("warn", "没有具体产品/模型名，泛指会丢搜索与圈层"))

    if title.count("！") + title.count("!") > 1:
        issues.append(("error", "感叹号超过 1 个"))
    comma = ("，" in title) or ("," in title)
    if not comma:
        issues.append(("info", "没有逗号分段，双段式更易读"))
    if "|" not in title and "｜" not in title:
        issues.append(("info", "可考虑挂「| 附教程 / 附实测」类后缀"))

    for w in BANNED:
        if w in title:
            issues.append(("error", f"含禁用词「{w}」"))
    for w in GENERIC:
        if w in title:
            issues.append(("error", f"泛指表达「{w}」"))

    head = title[:15]
    if not re.search(r"[A-Za-z0-9]", head) and not any(k in head for k in HOOKS):
        issues.append(("warn", "前 15 字没有点名、数字或强钩子，列表页截断后可能不成立"))

    # 与正文联动（--dir）：标题承诺的数字/产品名必须能在正文找到，避免标题党
    if article_text:
        body = article_text
        body_low = body.lower()
        missing_nums = []
        for num in re.findall(r"\d+(?:\.\d+)?%?", title):
            if num not in body and num.rstrip("%") not in body:
                missing_nums.append(num)
        if missing_nums:
            issues.append(("warn", f"标题数字 {'、'.join(missing_nums)} 未在正文出现，标题承诺没兑现"))
        missing_names = []
        for name in re.findall(r"[A-Za-z][A-Za-z0-9.\-+]*", title):
            if name.lower() not in body_low:
                missing_names.append(name)
        for brand in CN_BRANDS:
            if brand in title and brand not in body:
                missing_names.append(brand)
        if missing_names:
            issues.append(("warn", f"标题产品/专名 {'、'.join(dict.fromkeys(missing_names))} 未在正文出现"))

    score = 55
    score += 10 if has_digit else 0
    score += 15 if has_proper else 0
    if 22 <= n <= 26:
        score += 10
    elif 15 <= n <= 30:
        score += 5
    score += 5 if comma else 0
    score += 5 if ("|" in title or "｜" in title) else 0
    score -= 15 * sum(1 for lv, _ in issues if lv == "error")
    score -= 5 * sum(1 for lv, _ in issues if lv == "warn")
    score = max(0, min(100, score))

    return {"title": title, "chars": n, "score": score, "issues": issues}


def _print(result):
    flag = {"error": "✗", "warn": "!", "info": "·"}
    print(f"\n{result['title']}")
    print(f"  {result['chars']} 字 · 得分 {result['score']}")
    if not result["issues"]:
        print("  ✓ 全部通过")
    for level, msg in result["issues"]:
        print(f"  {flag[level]} [{level}] {msg}")


def _from_dir(path: Path):
    meta_path = path / "meta.json"
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if meta.get("title"):
                return meta["title"]
        except (OSError, json.JSONDecodeError):
            pass
    article = path / "article.md"
    if article.exists():
        m = re.search(r"^#\s+(.+)$", article.read_text(encoding="utf-8"), re.M)
        if m:
            return m.group(1).strip()
    return ""


def _article_text(path: Path) -> str:
    article = path / "article.md"
    if not article.exists():
        return ""
    try:
        return article.read_text(encoding="utf-8")
    except OSError:
        return ""


def _render_candidates(results, current=""):
    """把本次体检的候选标题写成留档文件（备选标题 + 字数 + 得分 + 问题）。"""
    lines = [
        "# 备选标题",
        "",
        f"> 由 `skills/title-craft/scripts/check_title.py --save` 生成，共 {len(results)} 条候选。",
        f"> 正文当前标题：{current or '（未读到）'}",
        "",
        "## 全部候选",
        "",
        "| # | 标题 | 字数 | 得分 | 提示 |",
        "| :-- | :--- | --: | --: | :--- |",
    ]
    for i, r in enumerate(results, 1):
        issues = "；".join(msg for lv, msg in r["issues"] if lv in ("error", "warn")) or "全部通过"
        mark = "（当前在用）" if current and r["title"] == current else ""
        lines.append(f"| {i} | {r['title']}{mark} | {r['chars']} | {r['score']} | {issues} |")
    lines += [
        "",
        "## 规则",
        "",
        "- 目标 22–26 字（微信上限），前 15 字独立成立，含具体产品名与数字，感叹号 ≤1。",
        "- 选定后同步 `article.md` 的一级标题与 `meta.json` 的 `title`。",
        "",
    ]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="按 title-craft 规则体检标题")
    ap.add_argument("--title", action="append", default=[], help="待检标题，可重复")
    ap.add_argument("--dir", default=None, help="读取该文章目录的标题")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--save", action="store_true",
                    help="把本次候选写入文章工作区（默认 assets/title-candidates.md）")
    ap.add_argument("--out", default=None, help="配合 --save 指定输出文件")
    args = ap.parse_args()

    titles = list(args.title)
    if args.dir:
        t = _from_dir(Path(args.dir))
        if t:
            titles.append(t)
        else:
            print(f"! 没在 {args.dir} 读到标题")
    if not titles:
        ap.error("至少给一个 --title 或 --dir")

    body = _article_text(Path(args.dir)) if args.dir else ""
    results = [check(t, article_text=body) for t in titles]
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            _print(r)
        errors = sum(1 for r in results for lv, _ in r["issues"] if lv == "error")
        print(f"\n共检 {len(results)} 条，error={errors}")
        print("目标：22–26 字（微信上限），前 15 字独立成立，含点名与数字，感叹号 ≤1。")

    if args.save:
        if not args.dir:
            ap.error("--save 需要配合 --dir 指定文章工作区")
        ws = Path(args.dir)
        if args.out:
            out = Path(args.out)
            if not out.is_absolute():
                out = ws / out
        else:
            out = ws / "assets" / "title-candidates.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(_render_candidates(results, _from_dir(ws)), encoding="utf-8")
        print(f"\n✓ 备选标题已留档：{out}")

    sys.exit(1 if any(lv == "error" for r in results for lv, _ in r["issues"]) else 0)


if __name__ == "__main__":
    main()
