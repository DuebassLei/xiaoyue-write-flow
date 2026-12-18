#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""主题管理：列出 / 查看 / 校验排版主题。"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import console as console_mod  # noqa: E402
console_mod.setup()
from lib import theme as theme_mod  # noqa: E402

REQUIRED_KEYS = ["page", "title", "h2", "p", "strong", "quote", "img"]

# 微信公众号移动端字号基线（见 references/platforms/wechat.md）
# key: (最小, 最大, 说明)
FONT_RANGES = {
    "page": (15, 17, "正文基准"),
    "p": (15, 17, "正文"),
    "li": (15, 17, "列表"),
    "lead": (15, 17, "导语"),
    "title": (20, 24, "文章大标题"),
    "h2": (17, 20, "小节标题"),
    "h3": (15, 18, "三级标题"),
    "quote": (14, 17, "引用"),
    "caption": (13, 14, "图注"),
    "goldenText": (17, 22, "金句"),
    "codeblock": (12, 15, "代码块"),
    "code": (12, 15, "行内代码"),
    "promptbody": (14, 15, "提示词正文"),
    "promptlabel": (11, 14, "提示词标签"),
    "h2num": (11, 36, "标题编号（装饰）"),
    "callout.label": (12, 14, "卡片标签"),
    "callout.text": (14, 17, "卡片正文"),
}

_FONT_RE = re.compile(r"font-size:([\d.]+)(px|em|rem|pt)?")


def _iter_styles(theme):
    for k, v in theme.items():
        if isinstance(v, str) and "font-size" in v:
            yield k, v
    callouts = theme.get("callouts") or {}
    blocks = callouts.values() if isinstance(callouts, dict) else callouts
    for c in blocks:
        if not isinstance(c, dict):
            continue
        for sub in ("label", "text"):
            if isinstance(c.get(sub), str) and "font-size" in c[sub]:
                yield f"callout.{sub}", c[sub]


def _font_issues(theme):
    issues = []
    for key, css in _iter_styles(theme):
        m = _FONT_RE.search(css)
        if not m:
            continue
        size, unit = float(m.group(1)), m.group(2) or "px"
        if unit != "px":
            issues.append(f"{key} 用了 {unit}，公众号内可能随层级缩放，建议改 px")
            continue
        lo, hi, label = FONT_RANGES.get(key, (0, 999, ""))
        if size < lo or size > hi:
            issues.append(f"{key} {size:g}px 越界（{label}建议 {lo}~{hi}px）")
    return issues


def _list():
    themes = theme_mod.list_themes()
    if not themes:
        print("暂无主题，请在 references/themes/ 下新增并登记 index.json")
        return
    print(f"共 {len(themes)} 套主题：\n")
    print(f"{'ID':<16}{'名称':<20}{'说明'}")
    print("-" * 70)
    for t in themes:
        print(f"{t.get('id', ''):<16}{t.get('label', ''):<20}{t.get('description', '')}")


def _show(tid: str):
    th = theme_mod.load_theme(tid)
    print(f"主题：{th.get('id')}  {th.get('label', '')}")
    for k, v in th.items():
        if isinstance(v, str):
            print(f"  {k}: {v}")


def _validate():
    bad = 0
    for t in theme_mod.list_themes():
        missing = [k for k in REQUIRED_KEYS if not t.get(k)]
        font_issues = _font_issues(t)
        if missing or font_issues:
            bad += 1
            print(f"  ✗ {t.get('id', '?'):<14}{('缺少 ' + str(missing)) if missing else '字号不合规'}")
            for issue in font_issues:
                print(f"      · {issue}")
        else:
            print(f"  ✓ {t.get('id', '?'):<14}结构完整 · 字号合规")
    print("-" * 52)
    if bad:
        print(f"有 {bad} 个主题需要处理（字号基线见 references/platforms/wechat.md）")
    else:
        print("全部主题结构完整、字号符合公众号移动端基线")
    sys.exit(0 if bad == 0 else 1)


def main():
    ap = argparse.ArgumentParser(description="主题管理")
    ap.add_argument("--list", action="store_true", help="列出所有主题（默认）")
    ap.add_argument("--show", default=None, help="查看某主题完整样式")
    ap.add_argument("--validate", action="store_true", help="校验必需样式键与字号基线")
    args = ap.parse_args()

    if args.show:
        try:
            _show(args.show)
        except (FileNotFoundError, ValueError) as e:
            print(f"✗ {e}")
            sys.exit(1)
    elif args.validate:
        _validate()
    else:
        _list()


if __name__ == "__main__":
    main()
