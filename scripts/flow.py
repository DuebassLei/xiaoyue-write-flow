#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""写作流程状态与编排：查看一篇文章走到哪一步，并给出下一步命令。

默认只读：gen_index 展示 素材/核验/正文/质检/物料/构建/发布 各阶段状态。
--run：在本地依次执行 validate.py 与 build.py（不推送、不 --fix、不改正文），
       质检有阻断项时停下。
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import markdown, research, style as style_mod, validators, workspace  # noqa: E402

SYMBOL = {"done": "✓", "warn": "!", "todo": "·", "blocked": "✗"}


def _facts_summary(ws: Path):
    path = ws / "sources" / "facts.json"
    if not path.is_file():
        return None
    data = workspace.read_json(path, default=None)
    if data is None:
        return {"invalid": True}
    facts = data.get("facts") if isinstance(data, dict) else data
    if not isinstance(facts, list):
        return {"invalid": True}
    counts = {"pending": 0, "verified": 0, "dropped": 0, "invalid": 0, "total": len(facts)}
    for fact in facts:
        if not isinstance(fact, dict):
            counts["invalid"] += 1
            continue
        status = str(fact.get("status") or "pending").strip().lower()
        if status in ("pending", "verified", "dropped"):
            counts[status] += 1
        else:
            counts["invalid"] += 1
    return counts


def _stage(key, label, state, detail, command=""):
    return {"key": key, "label": label, "state": state, "detail": detail, "command": command}


def collect(ws: Path) -> dict:
    meta = workspace.load_meta(ws)
    platform = meta.get("platform") or "wechat"
    theme_id = meta.get("theme") or ""
    style_id = meta.get("style") or style_mod.default_style_id()
    try:
        style = style_mod.resolve(style_id)
    except FileNotFoundError:
        style = style_mod.resolve()

    article_path = ws / "article.md"
    article_text = article_path.read_text(encoding="utf-8") if article_path.is_file() else ""
    blocks = markdown.parse(article_text)
    title = markdown.extract_title(blocks, meta.get("title") or ws.name)

    research_findings = research.findings_for_workspace(ws)
    research_codes = {code for _level, code, _msg in research_findings}
    sources = research.source_texts(ws)
    brief_path = ws / "brief.md"
    brief_done = brief_path.is_file() and "brief-incomplete" not in research_codes

    # 1) 选题与素材
    if brief_done:
        detail = f"{len(sources)} 份素材 · brief 已补齐" if sources else "brief 已补齐（无外部素材）"
        material = _stage("material", "选题与素材", "done", detail)
    elif brief_path.is_file():
        material = _stage("material", "选题与素材", "blocked", "brief.md 还有未填项（读者/角度等）", "补全 brief.md")
    else:
        material = _stage("material", "选题与素材", "todo", "尚无 brief.md",
                          f'python scripts/intake.py --topic "{title}" --dir "{ws}"')

    # 2) 事实核验
    facts = _facts_summary(ws)
    fact_codes = sorted(c for c in research_codes if c.startswith("source-fact"))
    if facts is None:
        state = "todo"
        detail = "无 sources/facts.json（纯选题无素材时可跳过）"
    elif facts.get("invalid"):
        state, detail = "blocked", "sources/facts.json 格式无效"
    elif fact_codes:
        state = "blocked"
        detail = (f"{facts['total']} 条：pending {facts['pending']} / verified {facts['verified']} "
                  f"/ dropped {facts['dropped']}，仍有未处理项")
    elif facts["pending"] or facts["invalid"] or facts["total"] == 0:
        state, detail = ("blocked" if facts["invalid"] or facts["pending"] else "todo",
                         f"{facts['total']} 条：pending {facts['pending']} / verified {facts['verified']} "
                         f"/ dropped {facts['dropped']}")
    else:
        state = "done"
        detail = f"{facts['total']} 条：verified {facts['verified']} / dropped {facts['dropped']}"
    facts_stage = _stage("facts", "事实核验", state, detail,
                         "编辑 sources/facts.json（verified 填 checked 与出处）")

    # 3) 正文
    cjk = len(re.findall(r"[\u4e00-\u9fff]", validators._plain_text(blocks)))
    h2 = sum(1 for b in blocks if b["type"] == "h2")
    body = validators._body_text(blocks)
    has_body = bool(re.search(r"[A-Za-z0-9\u4e00-\u9fff]", body))
    has_title = any(b["type"] == "title" and b["text"].strip() for b in blocks)
    if has_body and has_title:
        draft_state = "done"
        draft_detail = f"{cjk} 字 · {h2} 小节 · 标题《{title[:20]}》"
    elif has_body:
        draft_state, draft_detail = "blocked", "缺少一级标题（# 标题）"
    else:
        draft_state, draft_detail = "blocked", "正文为空（只有标题/图片/代码不算正文）"
    draft_stage = _stage("draft", "正文", draft_state, draft_detail,
                         "编辑 article.md（按 brief.md 与 style.json 写）")

    # 4) 质检
    findings = validators.validate(blocks, platform=platform, style=style, workspace=ws)
    stats = validators.summarize(findings)
    if stats["error"]:
        quality_state = "blocked"
        detail = f"error={stats['error']} warn={stats['warn']} info={stats['info']}"
    elif stats["warn"]:
        quality_state = "warn"
        detail = f"error=0 warn={stats['warn']} info={stats['info']}"
    else:
        quality_state = "done"
        detail = f"error=0 warn=0 info={stats['info']}"
    quality = _stage("quality", "质检", quality_state, detail,
                     f'python scripts/validate.py --dir "{ws}"')

    # 5) 物料（可选）
    assets = ws / "assets"
    cover = next((p.name for p in sorted(assets.glob("cover.*")) if p.is_file()), "")
    section_manifest = assets / "sections" / "manifest.json"
    section_count = 0
    if section_manifest.is_file():
        data = workspace.read_json(section_manifest, default={}) or {}
        section_count = len(data.get("sections") or []) if isinstance(data, dict) else 0
    banner = (assets / "banner.svg").is_file()
    titles = (assets / "title-candidates.md").is_file()
    parts = [p for p, ok in (
        ("封面", bool(cover)), ("章节配图", section_count > 0),
        ("开头横幅", banner), ("标题候选", titles),
    ) if ok]
    if parts:
        material_detail = "、".join(parts)
        if section_count:
            material_detail += f"（{section_count} 张）"
        assets_stage = _stage("assets", "物料", "done", material_detail)
    else:
        assets_stage = _stage("assets", "物料", "todo", "封面/配图/横幅/标题候选均未生成（按需）",
                              f'python scripts/make_assets.py --dir "{ws}"')

    # 6) 构建
    preview = ws / "dist" / "preview.html"
    if preview.is_file():
        stale = article_path.is_file() and preview.stat().st_mtime < article_path.stat().st_mtime
        if stale:
            build_stage = _stage("build", "构建", "todo", "dist/preview.html 早于 article.md，已过期",
                                 f'python scripts/build.py --dir "{ws}"')
        else:
            build_stage = _stage("build", "构建", "done", "dist/preview.html 已生成且为最新",
                                 f'python scripts/build.py --dir "{ws}"')
    else:
        build_stage = _stage("build", "构建", "todo", "尚未构建 dist/preview.html",
                             f'python scripts/build.py --dir "{ws}"')

    # 7) 发布
    draft_id = meta.get("draft_media_id") or ""
    if draft_id:
        forced = "（强制推送）" if meta.get("draft_push_forced") else ""
        publish_stage = _stage("publish", "发布", "done",
                               f"已推送草稿 {draft_id}{forced}",
                               f'python scripts/publish.py --dir "{ws}"')
    else:
        publish_stage = _stage("publish", "发布", "todo", "尚未推送微信草稿箱",
                               f'python scripts/publish.py --dir "{ws}"')

    stages = [material, facts_stage, draft_stage, quality, assets_stage, build_stage, publish_stage]

    # 下一步：按最靠前的未完成/阻断项给出
    next_actions = []
    for st in (material, facts_stage, draft_stage, quality, build_stage):
        if st["state"] == "blocked":
            next_actions.append(st["command"])
            break
    if not next_actions:
        if build_stage["state"] != "done":
            next_actions.append(build_stage["command"])
        elif not draft_id:
            next_actions.append(publish_stage["command"])
    next_actions = [c for c in next_actions if c]

    return {
        "workspace": str(ws),
        "title": title,
        "platform": platform,
        "style": style_id,
        "theme": theme_id,
        "status": meta.get("status") or "",
        "stages": stages,
        "next_actions": next_actions,
    }


def print_status(state: dict):
    print(f"文章：{state['title']}（{Path(state['workspace']).name}）")
    print(f"平台：{state['platform']}　风格：{state['style']}　主题：{state['theme'] or '-'}　"
          f"状态：{state['status'] or '-'}")
    print("-" * 56)
    for i, st in enumerate(state["stages"], 1):
        mark = SYMBOL.get(st["state"], "·")
        print(f"[{i}] {st['label']:<8} {mark} {st['detail']}")
    print("-" * 56)
    if state["next_actions"]:
        print("下一步：")
        for action in state["next_actions"]:
            print(f"  {action}")
    else:
        print("流程已到可发布状态：先审阅，再按提示 --confirm 推送。")


def run_steps(ws: Path) -> int:
    scripts = workspace.ROOT / "scripts"
    for name in ("validate.py", "build.py"):
        cmd = [sys.executable, str(scripts / name), "--dir", str(ws)]
        print(f"\n$ python scripts/{name} --dir \"{ws}\"")
        result = subprocess.run(cmd)
        if result.returncode != 0:
            print(f"✗ {name} 未通过（exit {result.returncode}），已停止后续步骤")
            return result.returncode
    return 0


def main():
    ap = argparse.ArgumentParser(description="写作流程状态与编排")
    ap.add_argument("--dir", default=None, help="文章工作区目录（默认最新一篇）")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--run", action="store_true", help="依次执行 validate.py 与 build.py（不推送）")
    args = ap.parse_args()

    try:
        ws = workspace.resolve_workspace(args.dir)
    except FileNotFoundError as e:
        print(f"✗ {e}")
        raise SystemExit(1)
    if not (ws / "article.md").is_file():
        print(f"✗ 缺少文章源文件：{ws / 'article.md'}\n"
              "  请先运行 python scripts/new_article.py --title \"...\" 或 intake.py")
        raise SystemExit(1)

    state = collect(ws)
    if args.json:
        print(json.dumps(state, ensure_ascii=False, indent=2))
    else:
        print_status(state)

    if args.run:
        code = run_steps(ws)
        if code:
            raise SystemExit(code)
        print("\n✓ 已完成质检与构建；需要发布请运行审阅命令：" + f'python scripts/publish.py --dir "{ws}"')


if __name__ == "__main__":
    main()
