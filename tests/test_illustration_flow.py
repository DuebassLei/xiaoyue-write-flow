# -*- coding: utf-8 -*-
import json

import pytest

import illustrate
from lib import figures, markdown, validators, workspace


SAMPLE = """# 标题

## 一｜第一节

这是第一节的正文，有第一句话。还有第二句话。

## 二｜第二节

这是第二节的正文，有第三句话。还有第四句话。
"""


def _codes(findings):
    return [code for _level, code, _msg in findings]


def test_prepare_does_not_rewrite_then_apply_backs_up_and_manifest(article_workspace):
    ws = article_workspace(SAMPLE)
    plan = illustrate.prepare(ws)
    assert (ws / "article.md").read_text(encoding="utf-8") == SAMPLE
    assert [item["status"] for item in plan["items"]] == ["new", "new"]
    assert (ws / "assets" / "figure-review" / "review.html").exists()
    assert (ws / "assets" / "figure-review" / "sections" / "s01.png").exists()
    assert workspace.load_meta(ws)["asset_status"] == "code_planned"

    made = illustrate.apply_plan(ws, plan["revision"])
    assert made == [1, 2]
    text = (ws / "article.md").read_text(encoding="utf-8")
    assert "(assets/sections/s01.png)" in text and "(assets/sections/s02.png)" in text
    assert (ws / "article.md.bak").read_text(encoding="utf-8") == SAMPLE
    assert len(figures.load_manifest(ws)) == 2
    assert workspace.load_meta(ws)["asset_status"] == "code_applied"
    assert "img-stale" not in _codes(validators.validate(markdown.parse(text), workspace=ws))


def test_stale_image_is_reported_and_rebuilt_with_unique_backup(article_workspace):
    ws = article_workspace(SAMPLE)
    first = illustrate.prepare(ws)
    illustrate.apply_plan(ws, first["revision"])
    applied = (ws / "article.md").read_text(encoding="utf-8")

    changed = applied.replace("这是第一节的正文，有第一句话。", "第一节内容后来改写过。")
    (ws / "article.md").write_text(changed, encoding="utf-8")
    findings = validators.validate(markdown.parse(changed), workspace=ws)
    assert "img-stale" in _codes(findings)

    second = illustrate.prepare(ws)
    assert [i["status"] for i in second["items"]] == ["replace", "current"]
    assert illustrate.apply_plan(ws, second["revision"]) == [1]
    assert (ws / "article.md.bak").read_text(encoding="utf-8") == SAMPLE
    assert (ws / "article.md.bak.2").read_text(encoding="utf-8") == changed
    assert "img-stale" not in _codes(validators.validate(
        markdown.parse((ws / "article.md").read_text(encoding="utf-8")), workspace=ws))

    third = illustrate.prepare(ws)
    assert [i["status"] for i in third["items"]] == ["current", "current"]
    before = (ws / "article.md").read_bytes()
    assert illustrate.apply_plan(ws, third["revision"]) == []
    assert (ws / "article.md").read_bytes() == before
    assert not (ws / "article.md.bak.3").exists()


def test_apply_rejects_changed_article_and_wrong_revision(article_workspace):
    ws = article_workspace(SAMPLE)
    plan = illustrate.prepare(ws)
    with (ws / "article.md").open("a", encoding="utf-8") as f:
        f.write("\n新增内容。\n")
    with pytest.raises(ValueError, match="已修改"):
        illustrate.apply_plan(ws, plan["revision"])
    with pytest.raises(ValueError, match="过期|不存在"):
        illustrate.apply_plan(ws, "not-a-real-revision")


def test_apply_rejects_tampered_plan(article_workspace):
    ws = article_workspace(SAMPLE)
    plan = illustrate.prepare(ws)
    plan_file = ws / "assets" / "figure-review" / "plan.json"
    data = json.loads(plan_file.read_text(encoding="utf-8"))
    data["items"][0]["tag"] = "![篡改](assets/sections/s01.png)"
    plan_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError, match="校验失败"):
        illustrate.apply_plan(ws, plan["revision"])


def test_force_rebuild_is_byte_identical_without_extra_blank_lines(article_workspace):
    ws = article_workspace(SAMPLE)
    first = illustrate.prepare(ws)
    illustrate.apply_plan(ws, first["revision"])
    after_first = (ws / "article.md").read_text(encoding="utf-8")
    second = illustrate.prepare(ws, force=True)
    assert [i["status"] for i in second["items"]] == ["replace", "replace"]
    illustrate.apply_plan(ws, second["revision"])
    assert (ws / "article.md").read_text(encoding="utf-8") == after_first
