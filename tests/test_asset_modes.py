import importlib.util
import json
import sys
from pathlib import Path

from PIL import Image

import illustrate
import make_assets
from lib import workspace

ROOT = Path(__file__).resolve().parents[1]


def _load(name, rel):
    path = ROOT / rel
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


plan_mod = _load("section_illustration_plan", "skills/section-illustration/scripts/plan.py")
apply_mod = _load("section_illustration_apply", "skills/section-illustration/scripts/apply.py")
cover_mod = _load("handraw_cover_prompt", "skills/handraw-cover/scripts/cover_prompt.py")
title_mod = _load("title_craft_check_title", "skills/title-craft/scripts/check_title.py")

SAMPLE = """# 标题

## 一｜这次更新把力气押在 Agent 和长程任务上

这一版主打效率和编程，发布之后就能用。

## 二｜这一节什么都没提

正文第二句，随便写点。

## 三｜这一节也什么都没提

正文第三句，随便写点。

## 四｜这一节还是什么都没提

正文第四句，随便写点。

## 五｜最后一节

正文第五句，随便写点。
"""


def test_resolve_mode_priority():
    assert make_assets.resolve_mode(None, {}) == "code"
    assert make_assets.resolve_mode(None, {"asset_mode": "ai"}) == "ai"
    assert make_assets.resolve_mode("code", {"asset_mode": "ai"}) == "code"
    assert make_assets.resolve_mode("ai", {}) == "ai"


def test_make_assets_defaults_to_code_and_remembers_mode(article_workspace, monkeypatch):
    ws = article_workspace("# 标题\n\n## 一｜小节\n\n正文。\n")
    calls = []
    monkeypatch.setattr(make_assets, "_run", lambda script, args: calls.append(Path(script).name))

    monkeypatch.setattr(sys, "argv", ["make_assets.py", "--dir", str(ws)])
    make_assets.main()
    assert calls == ["make_cover.py", "illustrate.py"]
    assert json.loads((ws / "meta.json").read_text(encoding="utf-8"))["asset_mode"] == "code"

    calls.clear()
    monkeypatch.setattr(sys, "argv", ["make_assets.py", "--dir", str(ws), "--mode", "ai"])
    make_assets.main()
    assert calls == ["cover_prompt.py", "plan.py"]
    assert json.loads((ws / "meta.json").read_text(encoding="utf-8"))["asset_mode"] == "ai"

    calls.clear()
    monkeypatch.setattr(sys, "argv", ["make_assets.py", "--dir", str(ws)])
    make_assets.main()
    assert calls == ["cover_prompt.py", "plan.py"]


def test_clip_does_not_cut_an_english_word():
    assert plan_mod._clip("这次更新把力气押在 Agent 和长程任务上", 12) == "这次更新把力气押在…"
    assert plan_mod._clip("短句", 12) == "短句"


def test_plan_appends_the_same_style_lock_to_every_prompt(article_workspace):
    ws = article_workspace(SAMPLE)
    sections = plan_mod.plan(ws)

    lock_file = ws / "assets" / "style-lock.json"
    assert lock_file.exists()
    suffix = json.loads(lock_file.read_text(encoding="utf-8"))["prompt_suffix"]
    assert len(sections) == 5
    assert all(suffix in s["prompt"] for s in sections)
    assert all(s["prompt"].endswith("Aspect ratio: 16:9.") for s in sections)
    assert len({s["prompt"] for s in sections}) == 5
    assert all("…" not in s["subtitle"] or not s["subtitle"].endswith(" Ag") for s in sections)


def test_plan_defaults_to_overlay_no_text_prompts(article_workspace):
    ws = article_workspace(SAMPLE)
    sections = plan_mod.plan(ws)
    assert all(s["text_mode"] == "overlay" for s in sections)
    assert all(plan_mod.NO_TEXT_HINT in s["prompt"] for s in sections)
    assert all("Hand-lettered Chinese text" not in s["prompt"] for s in sections)


def test_plan_inline_text_is_opt_in(article_workspace):
    ws = article_workspace(SAMPLE)
    sections = plan_mod.plan(ws, text_mode="inline")
    assert all(s["text_mode"] == "inline" for s in sections)
    assert all("Hand-lettered Chinese text" in s["prompt"] for s in sections)
    assert all(f'"{s["title"]}"' in s["prompt"] for s in sections)
    assert all(plan_mod.NO_TEXT_HINT not in s["prompt"] for s in sections)


def test_apply_inserts_the_image_and_annotates_by_default(article_workspace):
    ws = article_workspace(SAMPLE)
    sections = plan_mod.plan(ws)
    figs = ws / "assets" / "figs"
    for sec in sections:
        if sec["skip"]:
            continue
        raw = figs / f"s{sec['order']:02d}-raw.png"
        raw.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (400, 225), "white").save(raw)

    assert apply_mod.run(ws) == 0
    text = (ws / "article.md").read_text(encoding="utf-8")
    assert "![这次更新把力气押在 Agent 和长程任务上 插画](assets/figs/s01.png)" in text
    out = ws / "assets" / "figs" / "s01.png"
    assert out.exists()
    # 默认本地叠字：输出与无字 raw 不同
    assert out.read_bytes() != (figs / "s01-raw.png").read_bytes()
    # 图片行后要留空行，再接下一个 ## 小节
    assert "(assets/figs/s01.png)\n\n## 二" in text
    assert (ws / "article.md.bak").exists()
    assert workspace.load_meta(ws)["asset_status"] == "ai_applied"


def test_ai_plan_marks_workspace_as_planned_not_applied(article_workspace, monkeypatch):
    ws = article_workspace(SAMPLE)
    monkeypatch.setattr(sys, "argv", ["plan.py", "--dir", str(ws)])
    plan_mod.main()
    assert workspace.load_meta(ws)["asset_status"] == "ai_planned"


def test_apply_no_annotate_keeps_the_inline_generated_text(article_workspace):
    ws = article_workspace(SAMPLE)
    sections = plan_mod.plan(ws, text_mode="inline")
    figs = ws / "assets" / "figs"
    for sec in sections:
        if sec["skip"]:
            continue
        raw = figs / f"s{sec['order']:02d}-raw.png"
        raw.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (400, 225), "white").save(raw)

    assert apply_mod.run(ws, annotate_text=False) == 0
    out = ws / "assets" / "figs" / "s01.png"
    raw = ws / "assets" / "figs" / "s01-raw.png"
    assert out.exists() and out.read_bytes() == raw.read_bytes()



def test_cover_prompt_uses_the_same_style_lock(article_workspace, monkeypatch):
    ws = article_workspace(SAMPLE, style="xiaoyue")
    monkeypatch.setattr(sys, "argv", ["cover_prompt.py", "--dir", str(ws)])
    cover_mod.main()

    text = (ws / "assets" / "cover-prompt.md").read_text(encoding="utf-8")
    suffix = json.loads((ws / "assets" / "style-lock.json").read_text(encoding="utf-8"))["prompt_suffix"]
    assert "统一风格锁" in text
    assert suffix in text
    # 统一风格锁优先：覆盖文章风格带来的「当代水墨 / 柿子橙」预设
    assert "Minimal Deadpan Dialogue Cartoon" in text
    assert "柿子橙" not in text


def test_title_candidates_can_be_saved_into_the_workspace(article_workspace, monkeypatch):
    ws = article_workspace(SAMPLE)
    argv = ["check_title.py", "--dir", str(ws), "--save",
            "--title", "DeepSeek V4.1 Flash 发布：四个升级重点值得切吗",
            "--title", "太短"]
    monkeypatch.setattr(sys, "argv", argv)
    try:
        title_mod.main()
    except SystemExit:
        pass

    saved = (ws / "assets" / "title-candidates.md").read_text(encoding="utf-8")
    assert "# 备选标题" in saved
    assert "DeepSeek V4.1 Flash 发布：四个升级重点值得切吗" in saved
    assert "太短" in saved
    assert "| # | 标题 | 字数 | 得分 | 提示 |" in saved


def test_title_save_with_relative_dir_does_not_duplicate_path(tmp_path, monkeypatch):
    ws = tmp_path / "文章"
    (ws / "assets").mkdir(parents=True)
    (ws / "article.md").write_text("# 原标题\n\n正文。\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", [
        "check_title.py", "--dir", "文章", "--save",
        "--title", "DeepSeek V4.1 Flash 发布：四个升级重点值得切吗",
    ])
    try:
        title_mod.main()
    except SystemExit:
        pass
    assert (ws / "assets" / "title-candidates.md").exists()
    assert not (ws / "文章").exists()  # 旧 bug 会写到 文章/文章/assets/…


def test_illustrate_force_keeps_manual_image(article_workspace):
    ws = article_workspace(
        "# 标题\n\n## 一｜人工图\n\n正文一句。\n\n![人工图](assets/manual.png)\n\n"
        "## 二｜待生成\n\n正文一句。\n")
    made = illustrate.run(ws, force=True)
    text = (ws / "article.md").read_text(encoding="utf-8")
    assert "assets/manual.png" in text
    assert "assets/sections/s01.png" not in text
    assert "assets/sections/s02.png" in text
    assert (ws / "assets" / "sections" / "s02.png").exists()
    assert made == [2]
