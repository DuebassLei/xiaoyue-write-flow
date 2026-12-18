#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为每个章节生成默认配图，并插入 article.md（代码绘制：蓝图线稿插画 + ≤3 条短要点）。

默认只生成配图方案与本地审阅预览，不改写 article.md：
    python scripts/illustrate.py --dir <workspace>
确认后应用方案（应用前先备份原稿，备份不覆盖旧备份）：
    python scripts/illustrate.py --dir <workspace> --apply <REVISION>

已有人工配图的章节会跳过，且 --force 只重建本脚本生成的 `assets/sections/` 图，
不会覆盖人工配图。正文变更后，清单指纹不一致的旧图会在 validate 里提示 img-stale。
找不到中文字体时报错退出，不会静默画出一堆方块。
"""
import argparse
import hashlib
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import console as console_mod  # noqa: E402
console_mod.setup()
from lib import figures, fonts, section_art, workspace, state as state_mod  # noqa: E402

ASSETS_SUBDIR = "assets/sections"


def _clean(text: str) -> str:
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[*_`=+]{1,2}", "", text)
    return text.strip(" -—·")


def _shorten_point(text: str) -> str:
    """把超长要点缩成放得下的一句：按标点取最长的可容纳前缀/后缀，不输出省略号。"""
    text = (text or "").strip(" ，,；;、")
    if not text:
        return ""
    if section_art.point_fits(text):
        return text
    if "：" in text:
        tail = text.split("：", 1)[1].strip()
        if section_art.point_fits(tail):
            return tail
    parts = [p for p in re.split(r"(?<=[，,；;、])", text) if p.strip()]
    best = ""
    for i in range(1, len(parts) + 1):
        cand = "".join(parts[:i]).rstrip("，,；;、 ")
        if section_art.point_fits(cand):
            best = cand
        else:
            break
    if len(best) >= 10:
        return best
    for i in range(1, len(parts)):
        cand = "".join(parts[i:]).strip("，,；;、 ")
        if section_art.point_fits(cand):
            return cand
    return ""


def _points(lines):
    bullets, paras, in_code = [], [], False
    for raw in lines:
        s = raw.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code or not s or s.startswith("![") or s.startswith(":::"):
            continue
        if s.startswith(">"):
            continue
        m = re.match(r"^[-*]\s+(.+)$", s) or re.match(r"^\d+[.)、]\s*(.+)$", s)
        if m:
            bullets.append(_clean(m.group(1)))
        else:
            paras.append(s)
    pts = [p for p in bullets if p]
    if len(pts) < 2:
        for para in paras:
            for sent in re.split(r"[。！？；]", para):
                sent = _clean(sent)
                if 8 <= len(sent) <= 48:
                    pts.append(sent)
    seen, result = set(), []
    for p in pts:
        p = _shorten_point(p)
        if p and p not in seen:
            seen.add(p)
            result.append(p)
        if len(result) >= 3:
            break
    return result


def _render(path: Path, title: str, points, order: int, total: int):
    """渲染章节配图：蓝图线稿插画 + 少量要点（视觉实现见 lib/section_art.py）。"""
    return section_art.render(path, title, points, order, total)


def split_sections(text: str):
    return figures.split_sections(text)


def _generated_indexes(body):
    return [i for i, line in enumerate(body) if re.search(r"!\[[^\]]*\]\(assets/sections/", line)]


def _has_any_image(body):
    return any(re.match(r"^\s*!\[", line) for line in body)


def _backup_article(ws: Path, raw: bytes) -> Path:
    """备份原稿；已存在 article.md.bak 时用递增后缀，绝不覆盖既有备份。"""
    bak = ws / "article.md.bak"
    i = 2
    while bak.exists():
        bak = ws / f"article.md.bak.{i}"
        i += 1
    bak.write_bytes(raw)
    return bak


def _apply_to_text(text: str, items) -> str:
    prefix, sections = split_sections(text)
    if len(sections) != len(items):
        raise ValueError("配图方案与当前文章章节不一致，请重新生成配图方案")
    out = list(prefix)
    for sec, item in zip(sections, items):
        out.append(sec["heading"])
        body = list(sec["body"])
        status = item["status"]
        if status == "new":
            while body and not body[-1].strip():
                body.pop()
            body.extend(["", item["tag"]])
        elif status == "replace":
            generated = _generated_indexes(body)
            if generated:
                body[generated[0]] = item["tag"]
                for idx in reversed(generated[1:]):
                    del body[idx]
                # 重应用时去掉旧的尾部空行，避免每次重建都多垫一行
                while body and not body[-1].strip():
                    body.pop()
            else:
                while body and not body[-1].strip():
                    body.pop()
                body.extend(["", item["tag"]])
        out.extend(body)
        out.append("")
    while out and not out[-1].strip():
        out.pop()
    return "\n".join(out) + "\n"


def _write_review(ws: Path, plan, review_dir: Path):
    rows = []
    labels = {"new": "新增配图（待应用）", "replace": "重建/替换（待应用）",
              "current": "已有配图，无需改动", "manual": "人工配图，跳过"}
    for item in plan["items"]:
        rows.append(f'<section><h2>{item["order"]:02d} {html.escape(item["title"])}</h2>'
                    f'<p>状态：{labels.get(item["status"], item["status"])}</p>')
        if item.get("staged"):
            rows.append(f'<img alt="预览" style="max-width:100%" src="{item["staged"].split("assets/figure-review/", 1)[-1]}">')
        rows.append(f'<p>目标：<code>{html.escape(item["output"])}</code></p>')
        rows.append(f'<pre>{html.escape(item["tag"])}</pre></section>')
    preview = review_dir / "review.html"
    preview.write_text(
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>章节配图审阅</title>'
        '<body style="max-width:820px;margin:24px auto;padding:0 16px">'
        '<h1>章节配图审阅</h1>'
        '<p style="color:#b45309">此页仅为审阅，尚未改写 article.md。'
        '确认后运行带 --apply 的命令。</p>'
        + "\n".join(rows) + "</body></html>", encoding="utf-8")
    return preview


def prepare(ws: Path, force: bool = False):
    """生成配图方案、暂存图片和本地预览，不改写 article.md。"""
    ws = Path(ws)
    article = ws / "article.md"
    raw = article.read_bytes()
    text = article.read_text(encoding="utf-8")
    _prefix, sections = split_sections(text)
    review_dir = ws / "assets" / "figure-review"
    staged_dir = review_dir / "sections"
    staged_dir.mkdir(parents=True, exist_ok=True)
    manifest_by_order = {e.get("order"): e for e in figures.load_manifest(ws)}
    items = []
    for order, sec in enumerate(sections, 1):
        title = sec["title"]
        output = f"assets/sections/s{order:02d}.png"
        staged = f"assets/figure-review/sections/s{order:02d}.png"
        tag = f"![{title} 配图]({output})"
        fingerprint = figures.section_fingerprint(title, sec["body"])
        generated = _generated_indexes(sec["body"])
        manual = _has_any_image(sec["body"]) and not generated
        entry = manifest_by_order.get(order)
        status = "manual"
        staged_sha = None
        if manual:
            status = "manual"
        elif generated:
            valid = (not force and entry is not None
                     and entry.get("fingerprint") == fingerprint
                     and entry.get("output") == output
                     and (ws / output).is_file())
            status = "current" if valid else "replace"
        else:
            status = "new"
        if status in ("new", "replace"):
            _render(ws / staged, title, _points(sec["body"]), order, len(sections))
            staged_sha = hashlib.sha256((ws / staged).read_bytes()).hexdigest()
        items.append({
            "order": order, "title": title, "output": output, "tag": tag,
            "fingerprint": fingerprint, "status": status,
            "staged": staged if status in ("new", "replace") else None,
            "staged_sha256": staged_sha,
        })
    plan = {"version": 1, "article_sha256": hashlib.sha256(raw).hexdigest(), "items": items}
    revision = figures.sha_json(plan)
    plan["revision"] = revision
    review_dir.mkdir(parents=True, exist_ok=True)
    (review_dir / "plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    preview = _write_review(ws, plan, review_dir)
    workspace.update_meta(ws, asset_status="code_planned", figure_review_revision=revision)
    workspace.update_meta(ws, **state_mod.reach(workspace.load_meta(ws), "assets_planned"))
    counts = {key: sum(1 for i in items if i["status"] == key) for key in ("new", "replace", "current", "manual")}
    print(f"✓ 配图方案已生成（尚未改写 article.md）：新增 {counts['new']}，重建 {counts['replace']}，"
          f"保持 {counts['current']}，人工跳过 {counts['manual']}")
    if not sections:
        print("! 没有二级标题，未生成章节配图")
    print(f"  审阅预览：{preview}")
    print("确认后应用同一版本（写入前备份原稿）：")
    print(f'  python scripts/illustrate.py --dir "{ws}" --apply {revision}')
    return plan


def apply_plan(ws: Path, revision: str, quiet: bool = False):
    """应用已审阅的配图方案；文章变化、快照损坏或版本不匹配都会拒绝。"""
    ws = Path(ws)
    plan_path = ws / "assets" / "figure-review" / "plan.json"
    try:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ValueError("找不到可用的配图方案，请先运行：python scripts/illustrate.py --dir <workspace>")
    if plan.get("revision") != revision:
        raise ValueError("配图方案版本不存在或已过期，请重新生成方案")
    if figures.sha_json({k: v for k, v in plan.items() if k != "revision"}) != revision:
        raise ValueError("配图方案校验失败（文件可能被修改），请重新生成方案")
    article = ws / "article.md"
    current_raw = article.read_bytes()
    if hashlib.sha256(current_raw).hexdigest() != plan["article_sha256"]:
        raise ValueError("article.md 在生成方案后已修改，请重新生成配图方案后再应用")
    items = plan.get("items") or []
    for item in items:
        if item.get("status") in ("new", "replace"):
            staged = ws / item["staged"]
            if not staged.is_file() or hashlib.sha256(staged.read_bytes()).hexdigest() != item.get("staged_sha256"):
                raise ValueError(f"暂存配图不存在或已损坏：{item['staged']}；请重新生成方案")
    text = current_raw.decode("utf-8")
    if any(item.get("status") in ("new", "replace") for item in items):
        new_text = _apply_to_text(text, items)
    else:
        new_text = text
    made = []
    for item in items:
        if item.get("status") in ("new", "replace"):
            staged = ws / item["staged"]
            out = ws / item["output"]
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(staged.read_bytes())
            made.append(item["order"])
    backup = None
    if new_text != text:
        backup = _backup_article(ws, current_raw)
        article.write_text(new_text, encoding="utf-8")
    old_by_order = {e.get("order"): e for e in figures.load_manifest(ws)}
    new_entries = []
    for item in items:
        if item["status"] == "manual":
            continue
        if item["status"] == "current":
            if old_by_order.get(item["order"]):
                new_entries.append(old_by_order[item["order"]])
        else:
            new_entries.append({"order": item["order"], "title": item["title"],
                                "output": item["output"], "fingerprint": item["fingerprint"]})
    figures.save_manifest(ws, new_entries)
    workspace.update_meta(ws, asset_status="code_applied", figure_review_revision=revision)
    workspace.update_meta(ws, **state_mod.reach(workspace.load_meta(ws), "assets_applied"))
    if not quiet:
        print(f"✓ 已应用配图方案：生成/替换 {len(made)} 张（{made or '—'}）")
        if backup:
            print(f"  已更新 {article}，原稿备份在 {backup}")
        else:
            print("  正文无需改写")
    return made


def run(ws: Path, force: bool = False):
    """兼容旧调用：生成方案后立即应用（仍会先备份原稿）。"""
    plan = prepare(ws, force=force)
    return apply_plan(ws, plan["revision"], quiet=True)


def main():
    ap = argparse.ArgumentParser(description="生成章节默认配图方案；确认后用 --apply 写入文章（会改写 article.md）")
    ap.add_argument("--dir", default=None, help="文章工作区（默认最新一篇）")
    ap.add_argument("--force", action="store_true",
                    help="生成方案时重建本脚本生成的 assets/sections/ 配图；人工配图不会被覆盖")
    ap.add_argument("--apply", metavar="REVISION", default=None,
                    help="应用已审阅的配图方案版本（不带则只生成方案与预览，不改写 article.md）")
    args = ap.parse_args()
    try:
        ws = workspace.resolve_workspace(args.dir)
        if args.apply:
            apply_plan(ws, args.apply)
        else:
            prepare(ws, force=args.force)
    except (FileNotFoundError, ValueError, fonts.FontNotFoundError) as exc:
        print(f"✗ {exc}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
