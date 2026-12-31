#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""编辑审稿辅助：生成 review.md 骨架（带机器体检结果），并在重写前备份 article.md。

编辑判断（判词/6 维评分/问题/处方/标题候选）由模型在对话里填写；
本脚本只负责：
  1) --init（默认）：跑一遍 validate 的机检结果，写入 <workspace>/review.md 骨架
  2) --backup：把 article.md 备份为 article.md.bak（已存在则递增后缀）

不会自动改写 article.md；重写必须等用户在对话里确认后由模型执行。
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from lib import markdown, state as state_mod, style as style_mod, validators, workspace  # noqa: E402

_LEVEL_CN = {"error": "阻断", "warn": "警告", "info": "提示"}


def _load_findings(ws: Path):
    """用与 validate.py 相同的规则跑一遍机检（不推进状态、不写文件）。"""
    meta = workspace.load_meta(ws)
    platform = meta.get("platform") or "wechat"
    try:
        style = style_mod.resolve(meta.get("style"))
    except FileNotFoundError:
        style = style_mod.resolve()
    text = (ws / "article.md").read_text(encoding="utf-8")
    blocks = markdown.parse(text)
    findings = validators.validate(blocks, platform=platform, style=style, workspace=ws)
    title = next((b["text"] for b in blocks if b["type"] == "title"), "")
    return title or meta.get("title") or "未命名文章", findings


def _render_skeleton(title: str, findings) -> str:
    rows = []
    for level, code, msg in findings:
        if code == "ok":
            continue
        rows.append(f"| {_LEVEL_CN.get(level, level)} | `{code}` | {msg} |")
    machine = "\n".join(rows) if rows else "| — | — | 机检未发现明显问题 |"
    return f"""# 编辑审稿：{title}

> 审阅对象：`article.md`。机器体检只能抓套路，下面的判词、评分与处方是**编辑判断**，不替代你自己的阅读感受。
> 重写正文前必须先让用户确认，并备份 `article.md.bak`。

## 一句话判词

（待填：这篇稿子最致命的一个问题，一句话说清，40 字以内）

## 6 维评分（编辑判断）

| 维度 | 分数（1–5） | 依据 |
| :--- | --: | :--- |
| 开篇抓力 |  |  |
| 信息增量 |  |  |
| 论证/可信度 |  |  |
| 结构节奏 |  |  |
| 语言质感 |  |  |
| 行动牵引 |  |  |

## 问题清单（3–8 个，按严重度排序）

### 1. [阻断/严重/一般] 问题标题
- 原文：「…」（摘短句，能定位即可）
- 批评：…
- 读者退出原因：…

## 修改处方（3–6 条）

### 处方 1
- 原句：…
- 改写：…
- 原因：…

## 标题候选（3–6 个）

1. …
2. …
3. …

## 待确认

- [ ] 是否按上述处方重写正文（重写前会备份 `article.md.bak`）
- [ ] 标题是否换成候选 N（同步 `article.md` 一级标题与 `meta.json` 的 `title`）
- [ ] 未采纳的处方：…

---

## 附：机器体检结果（validate 同款规则）

| 级别 | 规则 | 说明 |
| :--- | :--- | :--- |
{machine}
"""


def backup_article(ws: Path) -> Path:
    """备份 article.md；已有 article.md.bak 时用递增后缀，不覆盖旧备份。"""
    article = ws / "article.md"
    raw = article.read_bytes()
    bak = ws / "article.md.bak"
    i = 2
    while bak.exists():
        bak = ws / f"article.md.bak.{i}"
        i += 1
    bak.write_bytes(raw)
    return bak


def init_review(ws: Path, out: Path | None = None, force: bool = False) -> Path:
    target = out or (ws / "review.md")
    if target.exists() and not force:
        raise FileExistsError(f"{target} 已存在；确认要重写骨架请加 --force（会覆盖已填写的审稿）")
    title, findings = _load_findings(ws)
    target.write_text(_render_skeleton(title, findings), encoding="utf-8")
    return target


def main():
    ap = argparse.ArgumentParser(description="生成编辑审稿 review.md 骨架 / 重写前备份 article.md")
    ap.add_argument("--dir", default=None, help="文章工作区（默认最新一篇）")
    ap.add_argument("--out", default=None, help="review.md 输出路径（默认 <workspace>/review.md）")
    ap.add_argument("--force", action="store_true", help="review.md 已存在时覆盖骨架")
    ap.add_argument("--backup", action="store_true", help="只备份 article.md 为 article.md.bak（递增后缀）")
    ap.add_argument("--no-init", action="store_true", help="配合 --backup：只备份，不生成 review.md")
    args = ap.parse_args()

    try:
        ws = workspace.resolve_workspace(args.dir)
    except FileNotFoundError as e:
        print(f"✗ {e}")
        raise SystemExit(1)
    if not (ws / "article.md").exists():
        print(f"✗ 缺少文章源文件：{ws / 'article.md'}")
        raise SystemExit(1)

    if args.backup:
        bak = backup_article(ws)
        print(f"✓ 原稿已备份：{bak}")
        if args.no_init:
            return

    try:
        out = Path(args.out) if args.out else None
        if out and not out.is_absolute():
            out = ws / out
        target = init_review(ws, out=out, force=args.force)
    except FileExistsError as e:
        print(f"! {e}")
        raise SystemExit(1)
    meta = workspace.load_meta(ws)
    stage = state_mod.current(meta) if meta else "-"
    print(f"✓ 审稿骨架：{target}")
    print(f"  当前工作流阶段：{stage}")
    print("  下一步：按 skills/editor-review/SKILL.md 填写判词/评分/问题/处方/标题候选，")
    print("  把 review.md 给用户看并等确认；确认后先 --backup 再重写正文。")


if __name__ == "__main__":
    main()
