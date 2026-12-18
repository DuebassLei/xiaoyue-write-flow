# -*- coding: utf-8 -*-
"""小红书图文卡片：xhs-plan 校验、主题匹配、HTML 渲染与 CLI 冒烟。"""
import json
import os
import subprocess
import sys
from pathlib import Path

from lib import markdown, validators, xhs_cards

ROOT = Path(__file__).resolve().parents[1]


def _plan():
    body = "把一篇长文拆成小红书图文，先定视觉方向，再写分页文案。每一页只讲一件事，句子要短，别堆术语。" * 4
    return {
        "artDirection": {"genre": "实操教程 · 工作流拆解"},
        "title": "把长文拆成小红书的 5 页法",
        "body": body,
        "tags": ["小红书运营", "图文排版", "内容创作"],
        "cards": [
            {"kind": "cover", "heading": "把长文拆成小红书的 5 页法",
             "accent": "5 页法", "lines": ["先定方向 | 再看排版"],
             "callout": "全文要点都在这几张图里", "source": ["b_1"]},
            {"kind": "content", "heading": "先定视觉方向", "lines": ["编辑部画报 | 观点随笔"],
             "source": ["b_2"]},
            {"kind": "content", "heading": "分页只讲一件事", "lines": ["一页一论点 | 句子要短"],
             "source": ["b_3"]},
            {"kind": "content", "heading": "标签怎么写", "lines": ["3–5 个 | 不带 #"],
             "source": ["b_4"]},
            {"kind": "end", "heading": "评论区聊聊", "callout": "你怎么看？来评论区说说", "source": []},
        ],
    }


def _run(script, *args):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(
        [sys.executable, str(ROOT / script), *args],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=120, env=env,
    )


def test_check_plan_passes_for_valid_plan():
    findings = xhs_cards.check_plan(_plan())
    assert all(level != "error" for level, _, _ in findings)
    assert not [f for f in findings if f[0] == "warn"]


def test_check_plan_reports_violations():
    plan = _plan()
    plan["title"] = "标" * 21
    plan["body"] = "字" * 1001
    plan["tags"] = ["a"]
    plan["cards"] = plan["cards"][:4]
    plan["cards"][0] = {**plan["cards"][0], "kind": "content"}
    findings = xhs_cards.check_plan(plan)
    codes = {c for _, c, _ in findings}
    assert "xhs-plan-title-long" in codes
    assert "xhs-plan-body-long" in codes
    assert "xhs-plan-tag-count" in codes
    assert "xhs-plan-card-count" in codes
    assert "xhs-plan-cover-missing" in codes


def test_resolve_theme_explicit_and_auto():
    assert xhs_cards.resolve_theme({"artDirection": {"genre": "实操教程"}}) == "notebook"
    assert xhs_cards.resolve_theme({"artDirection": {"genre": "工程架构评测"}}) == "techbrief"
    assert xhs_cards.resolve_theme({"artDirection": {"genre": "深夜随笔"}}) == "editorial"
    assert xhs_cards.resolve_theme({"artDirection": {"genre": "数据报告"}}) == "infographic"
    assert xhs_cards.resolve_theme({"artDirection": {"genre": "读书笔记"}}) == "paper"
    assert xhs_cards.resolve_theme({"artDirection": {"genre": "数据报告"}}, "paper") == "paper"
    assert xhs_cards.resolve_theme({}, "unknown") == "editorial"


def test_write_cards_outputs_overview_cards_and_manifest(tmp_path):
    res = xhs_cards.write_cards(tmp_path, _plan(), "notebook")
    out = tmp_path / "dist" / "xhs"
    assert (out / "cards.html").exists()
    assert len(res["files"]) == 5
    for name in res["files"]:
        assert (out / name).exists()
    html = (out / "card-01.html").read_text(encoding="utf-8")
    assert "1080px" in html and "1440px" in html
    assert "把长文拆成小红书的 5 页法" in html
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["theme"] == "notebook"
    assert manifest["size"] == [1080, 1440]
    assert manifest["card_count"] == 5
    assert manifest["cards"][0]["kind"] == "cover"
    overview = (out / "cards.html").read_text(encoding="utf-8")
    assert "id=\"card-01\"" in overview and "id=\"card-05\"" in overview


def test_clean_heading_keeps_leading_numeral_word():
    assert xhs_cards._clean_heading("一条可复用的生产链路") == "一条可复用的生产链路"
    assert xhs_cards._clean_heading("1. 先定方向") == "先定方向"
    assert xhs_cards._clean_heading("二、拆页面") == "拆页面"


def test_plan_from_blocks_builds_draft():
    md = (
        "# 把灵感变成插画的工作流\n\n"
        "第一段讲为什么。第二段讲怎么做。\n\n"
        "## 1. 先定方向\n\n- 视觉方向：编辑部画报\n- 留白要大\n\n"
        "## 2. 再拆页面\n\n一页只讲一件事，句子短。\n\n"
        "## 3. 最后排版\n\n统一字号，别堆样式。\n"
    )
    blocks = markdown.parse(md)
    plan = xhs_cards.plan_from_blocks(blocks)
    assert plan["title"] and len(plan["title"]) <= 20
    assert plan["cards"][0]["kind"] == "cover"
    assert plan["cards"][-1]["kind"] == "end"
    assert sum(1 for c in plan["cards"] if c["kind"] == "content") == 3
    content = [c for c in plan["cards"] if c["kind"] == "content"]
    assert all(c["source"] for c in content)  # --init 自动带 thread_pack 的 b_i id
    assert all(s.startswith("b_") for c in content for s in c["source"])
    assert not [f for f in xhs_cards.check_plan(plan) if f[0] == "error"]


def test_cli_init_then_render(tmp_path):
    ws = tmp_path / "ws"
    (ws / "assets").mkdir(parents=True)
    (ws / "article.md").write_text(
        "# 讲一个小红书写作法\n\n正文第一段。\n\n## 一、定方向\n\n- 要点一\n\n"
        "## 二、拆页面\n\n- 要点二\n\n## 三、收尾\n\n- 要点三\n",
        encoding="utf-8",
    )
    (ws / "meta.json").write_text(json.dumps({"title": "讲一个小红书写作法"}), encoding="utf-8")

    r = _run("scripts/xhs_cards.py", "--dir", str(ws), "--init")
    assert r.returncode == 0, r.stdout + r.stderr
    plan_path = ws / "assets" / "xhs-plan.json"
    assert plan_path.exists()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    assert plan["cards"]
    assert not [f for f in xhs_cards.check_plan(plan) if f[1] == "xhs-plan-source-missing"]

    r = _run("scripts/xhs_cards.py", "--dir", str(ws), "--theme", "notebook")
    assert r.returncode == 0, r.stdout + r.stderr
    assert (ws / "dist" / "xhs" / "cards.html").exists()
    assert (ws / "dist" / "xhs" / "card-01.html").exists()


def test_cli_missing_plan_exits_nonzero(tmp_path):
    ws = tmp_path / "ws"
    ws.mkdir()
    r = _run("scripts/xhs_cards.py", "--dir", str(ws))
    assert r.returncode != 0
    assert "xhs-plan.json" in r.stdout


def test_validators_xiaohongshu_body_length():
    blocks = markdown.parse("# 短标题\n\n" + "字" * 1001 + "\n")
    findings = validators.validate(blocks, platform="xiaohongshu")
    assert any(c == "xhs-body-long" for _, c, _ in findings)

    blocks = markdown.parse("# 短标题\n\n" + "字" * 100 + "\n")
    findings = validators.validate(blocks, platform="xiaohongshu")
    assert any(c == "xhs-body-short" for _, c, _ in findings)


def test_validators_read_xhs_plan_when_workspace_has_one(tmp_path):
    ws = tmp_path / "ws"
    (ws / "assets").mkdir(parents=True)
    (ws / "assets" / "xhs-plan.json").write_text(
        json.dumps({"title": "短标题", "tags": [], "cards": []}, ensure_ascii=False),
        encoding="utf-8")
    blocks = markdown.parse("# 短标题\n\n" + "字" * 200 + "\n")
    findings = validators.validate(blocks, platform="xiaohongshu", workspace=ws)
    codes = {c for _, c, _ in findings}
    assert "xhs-plan-body-missing" in codes
    assert "xhs-plan-cards-missing" in codes

    # 非小红书平台不读 xhs-plan
    codes_wechat = {c for _, c, _ in validators.validate(
        blocks, platform="wechat", workspace=ws)}
    assert not any(c.startswith("xhs-plan-") for c in codes_wechat)
