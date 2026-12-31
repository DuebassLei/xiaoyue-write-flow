# -*- coding: utf-8 -*-
"""P0–P2 收尾回归：editor-review、editor-* 机检、fig-plan 契约、封面 1:1、sources.md、article.zip、标题联动、篇幅口径。"""
import importlib.util
import json
import sys
import zipfile
from pathlib import Path

from PIL import Image

import build
import make_cover
from lib import cover as cover_mod, markdown, research, validators, workspace

ROOT = Path(__file__).resolve().parents[1]


def _load(name, rel):
    path = ROOT / rel
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


review_mod = _load("editor_review_scripts", "skills/editor-review/scripts/review.py")
plan_mod = _load("section_illustration_plan_p1", "skills/section-illustration/scripts/plan.py")
title_mod = _load("title_craft_check_title_p2", "skills/title-craft/scripts/check_title.py")


def _codes(findings):
    return [code for _level, code, _msg in findings]


# ---------- P0-1 editor-review ----------

def test_editor_review_init_refuses_overwrite_and_never_rewrites_article(article_workspace):
    ws = article_workspace("# 原标题\n\n在这个时代，大家都想写点东西。\n\n正文还有一句。\n")
    before = (ws / "article.md").read_bytes()

    target = review_mod.init_review(ws)
    assert target == ws / "review.md"
    text = target.read_text(encoding="utf-8")
    assert "# 编辑审稿：原标题" in text
    assert "一句话判词" in text and "6 维评分（编辑判断）" in text
    assert "修改处方" in text and "标题候选" in text and "待确认" in text
    # 机器体检结果表带入 validate 同款规则
    assert "editor-opening-cliche" in text
    assert (ws / "article.md").read_bytes() == before

    try:
        review_mod.init_review(ws)
    except FileExistsError:
        pass
    else:
        raise AssertionError("review.md 已存在时应拒绝覆盖")

    review_mod.init_review(ws, force=True)
    assert (ws / "article.md").read_bytes() == before


def test_editor_review_backup_increments_without_overwrite(article_workspace):
    ws = article_workspace("# 标题\n\n正文一。\n")
    first = review_mod.backup_article(ws)
    assert first == ws / "article.md.bak"
    assert first.read_text(encoding="utf-8") == "# 标题\n\n正文一。\n"

    (ws / "article.md").write_text("# 标题\n\n正文二。\n", encoding="utf-8")
    second = review_mod.backup_article(ws)
    assert second == ws / "article.md.bak.2"
    assert first.read_text(encoding="utf-8") == "# 标题\n\n正文一。\n"
    assert second.read_text(encoding="utf-8") == "# 标题\n\n正文二。\n"


# ---------- P0-2 editor-* 机检 ----------

def test_editor_rules_cover_cliche_cta_test_meta_tutorial_bold():
    opening = validators.validate(markdown.parse(
        "# 标题\n\n在这个时代，写作变得越来越容易。\n\n第二段补充内容。\n"))
    assert "editor-opening-cliche" in _codes(opening)

    cta = validators.validate(markdown.parse(
        "# 标题\n\n正文第一段。\n\n觉得有用就点赞、收藏、转发、关注吧。\n"))
    assert "editor-forced-cta" in _codes(cta)

    tested = validators.validate(markdown.parse(
        "# 标题\n\n我亲测了这个工具，确实好用。\n"))
    assert "editor-unsupported-test" in _codes(tested)

    leak = validators.validate(markdown.parse(
        "# 标题\n\n正文正常。\n\n编辑说明：这一段是给编辑看的。\n"))
    assert "editor-meta-leak" in _codes(leak)

    tutorial = validators.validate(markdown.parse(
        "# 新手教程：怎么用这个工具\n\n正文讲怎么用，按步骤操作即可。\n"))
    assert "editor-tutorial-missing" in _codes(tutorial)

    bold = validators.validate(markdown.parse(
        "# 标题\n\n**" + "加粗" * 20 + "** 普通\n"))
    assert "editor-bold-overload" in _codes(bold)


def test_editor_rules_quiet_on_normal_article():
    normal = (
        "# 写稿流程复盘\n\n"
        "上周把整个流程拆成三步，先跑机检再人工审稿。\n\n"
        "## 一｜先做机检\n\n"
        "机检只抓明显套路，比如套话开头和硬求互动。\n"
    )
    findings = validators.validate(markdown.parse(normal))
    assert not [c for c in _codes(findings) if c.startswith("editor-")]


def test_banned_words_include_absolute_promises():
    for word in ("必爆", "保证过审", "绕过检测", "100%通过", "百分百通过"):
        assert word in validators.BANNED_WORDS
        findings = validators.validate(markdown.parse(f"# 标题\n\n正文提到{word}这四个字。\n"))
        assert ("error", "banned") in [(lv, c) for lv, c, _ in findings]


def test_wechat_length_uses_single_800_to_1500_rubric():
    long_text = "写作练习" * 425  # 1700 汉字
    findings = validators.validate(markdown.parse(f"# 标题\n\n{long_text}\n"))
    msg = next(m for _lv, c, m in findings if c == "too-long")
    assert "1600" in msg and "800~1500" in msg

    short = validators.validate(markdown.parse("# 标题\n\n短正文。\n"))
    msg = next(m for _lv, c, m in short if c == "short")
    assert "800~1500" in msg


# ---------- P1-1 fig-plan 契约字段与配图上限 ----------

SECTIONS = """# 标题

## 一｜背景介绍

随便说说背景。

## 二｜对比评测

两款工具的实际表现对比。

## 三｜普通段落

再补一段普通内容。

## 四｜上手步骤

按步骤操作即可。

## 五｜最后收尾

正文收尾。
"""


def test_fig_plan_has_contract_fields_and_ratio(article_workspace):
    ws = article_workspace(SECTIONS)
    sections = plan_mod.plan(ws)
    out = plan_mod.render(ws, sections)
    text = out.read_text(encoding="utf-8")
    for key in ("insert_after", "purpose", "material", "ratio", "caption", "screenshot_hint"):
        assert all(s[key] for s in sections), key
    for label in ("正文插入位置", "用途", "素材类型", "建议比例", "图注建议", "真实截图获取建议"):
        assert label in text
    bench = next(s for s in sections if "对比评测" in s["title"])
    assert bench["ratio"] == "4:3" and bench["material"] == "真实截图"
    plain = next(s for s in sections if "背景介绍" in s["title"])
    assert plain["ratio"] == "16:9"
    assert "Aspect ratio: 4:3." in bench["prompt"]

    data = json.loads((ws / "assets" / "fig-plan.json").read_text(encoding="utf-8"))
    assert {"insert_after", "purpose", "material", "ratio", "caption", "screenshot_hint"} <= set(data[0])


def test_fig_plan_max_figures_keeps_priority_sections(article_workspace):
    ws = article_workspace(SECTIONS)
    sections = plan_mod.plan(ws, max_figures=1)
    kept = [s for s in sections if not s["skip"]]
    assert len(kept) == 1
    assert "对比评测" in kept[0]["title"]
    skipped = [s for s in sections if s["skip"]]
    assert all("上限" in s["skip_reason"] for s in skipped)


# ---------- P1-2 封面 1:1 安全区 ----------

def test_export_square_crops_center_square(tmp_path):
    src = tmp_path / "cover.png"
    Image.new("RGB", (1080, 460), "white").save(src)
    out = cover_mod.export_square(src)
    assert out == tmp_path / "cover-square.png"
    with Image.open(out) as im:
        assert im.size == (460, 460)


def test_make_cover_writes_cover_square_and_kicker(article_workspace, monkeypatch):
    ws = article_workspace("# 标题\n\n## 一｜小节\n\n正文。\n")

    def fake_template(workspace_dir, title, out=None, **kwargs):
        target = Path(out) if out else Path(workspace_dir) / "assets" / "cover.png"
        if not target.is_absolute():
            target = Path(workspace_dir) / target
        target.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (1080, 460), "white").save(target)
        return target

    monkeypatch.setattr(cover_mod, "generate_template", fake_template)
    monkeypatch.setattr(sys, "argv", ["make_cover.py", "--dir", str(ws), "--kicker", "AI NOTES"])
    make_cover.main()

    meta = workspace.load_meta(ws)
    assert meta["cover"] == "assets/cover.png"
    assert meta["cover_square"] == "assets/cover-square.png"
    assert meta["cover_kicker"] == "AI NOTES"
    with Image.open(ws / "assets" / "cover-square.png") as im:
        assert im.size == (460, 460)


# ---------- P1-3 sources.md ----------

def test_render_sources_lists_verified_unverified_dropped_and_github(tmp_path):
    ws = tmp_path
    (ws / "sources").mkdir()
    src_file = ws / "sources" / "01-github.md"
    src_file.write_text("# 素材\n\n抓取时间：2026-01-02\n\n---\n\n正文内容\n", encoding="utf-8")
    manifest = {"sources": [{
        "label": "01-github.md", "type": "url", "ref": "https://github.com/foo/bar",
        "file": "sources/01-github.md", "title": "示例仓库", "chars": 120,
    }]}
    (ws / "sources" / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    facts = [
        {"quote": "仓库 2025 年有 1.2 万 Star", "source": "https://github.com/foo/bar",
         "status": "verified", "checked": "核对仓库主页", "stars": "1.2万"},
        {"quote": "下周会发布 2.0", "source": "https://example.com/post", "status": "pending"},
        {"quote": "据说支持离线", "source": "某群聊", "status": "dropped", "reason": "无出处"},
    ]
    (ws / "sources" / "facts.json").write_text(json.dumps({"facts": facts}, ensure_ascii=False), encoding="utf-8")

    text = research.render_sources(ws)
    assert "已核实事实" in text and "核对仓库主页" in text
    assert "未核实事实" in text and "下周会发布 2.0" in text
    assert "已丢弃" in text and "无出处" in text
    assert "GitHub / 开源项目字段" in text
    assert "1.2万" in text and "未核实" in text  # 缺失字段写未核实
    assert "2026-01-02" in text


# ---------- P2-2 build 产出 sources.md + article.zip ----------

def test_build_writes_sources_md_and_article_zip(article_workspace, monkeypatch):
    ws = article_workspace("# 标题\n\n正文一段。\n")
    (ws / "sources").mkdir()
    (ws / "sources" / "facts.json").write_text(json.dumps({"facts": [
        {"quote": "增长 30%", "source": "来源 A", "status": "verified", "checked": "核对原文"},
    ]}, ensure_ascii=False), encoding="utf-8")
    (ws / "review.md").write_text("# 编辑审稿：标题\n\n判词。\n", encoding="utf-8")
    (ws / "assets" / "cover-prompt.md").write_text("# 封面提示词\n\n封面正文\n", encoding="utf-8")
    (ws / "assets" / "figs").mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (4, 4), "white").save(ws / "assets" / "figs" / "fig.png")

    monkeypatch.setattr(sys, "argv", ["build.py", "--dir", str(ws)])
    build.main()

    dist = ws / "dist"
    assert "增长 30%" in (dist / "sources.md").read_text(encoding="utf-8")
    zpath = dist / "article.zip"
    assert zpath.exists()
    with zipfile.ZipFile(zpath) as zf:
        names = set(zf.namelist())
    assert {"article.md", "article.html", "preview.html", "image-prompts.md",
            "sources.md", "review.md"} <= names
    assert "assets/figs/fig.png" in names


# ---------- P2-1 check_title --dir 联动 ----------

def test_check_title_bans_absolute_words():
    for word in ("最强", "第一", "100%", "必爆", "保证"):
        result = title_mod.check(f"DeepSeek 发布 3 个新功能{word}")
        assert any("禁用词" in msg for lv, msg in result["issues"] if lv == "error"), word


def test_check_title_dir_checks_claims_against_article(article_workspace, monkeypatch):
    ws = article_workspace("# 原标题\n\n正文只提到通义千问，没有别的产品。\n")
    monkeypatch.setattr(sys, "argv", [
        "check_title.py", "--dir", str(ws), "--json",
        "--title", "DeepSeek V4 发布：3 步搞定",
    ])
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            title_mod.main()
        except SystemExit:
            pass
    result = json.loads(buf.getvalue())[0]
    msgs = " ".join(msg for _lv, msg in result["issues"])
    assert "DeepSeek" in msgs and "未在正文出现" in msgs
    assert "3" in msgs and "未在正文出现" in msgs

    ok = title_mod.check("通义千问 3 个新功能", article_text="# 标题\n\n通义千问发布了 3 个新功能。\n")
    assert not any("未在正文出现" in msg for _lv, msg in ok["issues"])
