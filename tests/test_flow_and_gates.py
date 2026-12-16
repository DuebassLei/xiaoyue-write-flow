# -*- coding: utf-8 -*-
"""写作流程优化回归：流程状态、备份递增、风格门禁、近似改写、facts 字段校验。"""
import json
import sys

import pytest

import flow
import intake
import validate
from lib import markdown, research, style as style_mod, validators, workspace


def _codes(findings):
    return [(level, code) for level, code, _msg in findings]


def test_flow_collect_reports_stages_and_next_action(article_workspace, monkeypatch, capsys):
    ws = article_workspace("# 流程标题\n\n这是一段足够完整的正文内容。\n")
    state = flow.collect(ws)
    stages = {s["key"]: s for s in state["stages"]}
    assert stages["draft"]["state"] == "done"
    assert stages["build"]["state"] == "todo"
    assert any("build.py" in c for c in state["next_actions"])

    (ws / "brief.md").write_text("# 素材简报\n\n- 目标读者：（待填：职业）\n", encoding="utf-8")
    state = flow.collect(ws)
    stages = {s["key"]: s for s in state["stages"]}
    assert stages["material"]["state"] == "blocked"
    assert any("brief.md" in c for c in state["next_actions"])

    monkeypatch.setattr(sys, "argv", ["flow.py", "--dir", str(ws), "--json"])
    flow.main()
    payload = json.loads(capsys.readouterr().out)
    assert payload["title"] == "流程标题"
    assert payload["stages"]


def test_flow_run_validates_and_builds(article_workspace, monkeypatch, capsys):
    ws = article_workspace("# 流程标题\n\n这是一段足够完整的正文内容。\n")
    monkeypatch.setattr(sys, "argv", ["flow.py", "--dir", str(ws), "--run"])
    flow.main()
    out = capsys.readouterr().out
    assert "validate.py" in out and "build.py" in out
    assert (ws / "dist" / "preview.html").is_file()


def test_flow_missing_article_prints_friendly_error(tmp_path, monkeypatch, capsys):
    ws = tmp_path / "空工作区"
    ws.mkdir()
    monkeypatch.setattr(sys, "argv", ["flow.py", "--dir", str(ws)])
    with pytest.raises(SystemExit) as exc:
        flow.main()
    assert exc.value.code == 1
    assert "缺少文章源文件" in capsys.readouterr().out


def test_validate_fix_backups_increment_without_overwriting(article_workspace, monkeypatch, capsys):
    ws = article_workspace("# 标题\n\n正文第一版。  \n")
    article = ws / "article.md"
    monkeypatch.setattr(sys, "argv", ["validate.py", "--dir", str(ws), "--fix"])
    with pytest.raises(SystemExit):
        validate.main()

    second = "# 标题\n\n正文第二版。  \n"
    article.write_text(second, encoding="utf-8")
    with pytest.raises(SystemExit):
        validate.main()

    assert (ws / "article.md.bak").read_text(encoding="utf-8") == "# 标题\n\n正文第一版。  \n"
    assert (ws / "article.md.bak.2").read_text(encoding="utf-8") == second
    assert article.read_text(encoding="utf-8") == "# 标题\n\n正文第二版。\n"


def test_intake_style_rules_cover_all_builtin_styles_and_playbook_lists_them():
    builtin = {s["id"] for s in style_mod.list_styles() if s.get("source") == "builtin"}
    assert builtin == {sid for sid, _ in intake.STYLE_RULES}
    assert intake._suggest_style("想写一段活人感的观点和判断") == "human-voice"
    assert intake._suggest_style("今天来唠嗑聊聊日常吐槽") == "ai-casual"
    playbook = (workspace.ROOT / "references" / "writing_playbook.md").read_text(encoding="utf-8")
    for sid in builtin:
        assert f"`{sid}`" in playbook


def test_similar_sentence_detection_warns_and_skips_quotes(tmp_path):
    ws = tmp_path
    (ws / "sources").mkdir()
    (ws / "sources" / "01.md").write_text(
        "很多团队在做增长时忽略了定价策略的重要性。\n", encoding="utf-8")
    article = "# 标题\n\n很多团队在做增长时都忽略了定价策略的重要性。\n"
    findings = validators.validate(markdown.parse(article), workspace=ws)
    assert ("warn", "source-similarity") in _codes(findings)
    assert ("warn", "source-overlap") not in _codes(findings)

    quoted = "# 标题\n\n> 很多团队在做增长时都忽略了定价策略的重要性。\n"
    assert ("warn", "source-similarity") not in _codes(
        validators.validate(markdown.parse(quoted), workspace=ws))


def test_exact_overlap_is_not_reported_twice_as_similarity(tmp_path):
    ws = tmp_path
    (ws / "sources").mkdir()
    source = "这是一段来自原素材的连续文字内容需要至少二十个字才能触发重合提示并且保留原样"
    (ws / "sources" / "01.md").write_text(source, encoding="utf-8")
    findings = validators.validate(markdown.parse(f"# 标题\n\n{source}\n"), workspace=ws)
    codes = [c for _level, c in _codes(findings)]
    assert "source-overlap" in codes and "source-similarity" not in codes


def test_style_gate_promotes_selected_findings_to_error():
    body = "值得注意的是" + "这是一段用于凑长度的普通正文内容。" * 15
    blocks = markdown.parse(f"# 标题\n\n{body}\n")
    style = {"texture": {"max_risk_per_1000": 0.01}}
    assert any(code == "style-risk" and level == "warn"
               for level, code, _msg in validators.validate(blocks, style=style))
    gated = {**style, "gate": {"block": ["style-risk"]}}
    assert any(code == "style-risk" and level == "error"
               for level, code, _msg in validators.validate(blocks, style=gated))
    assert "style-risk" in style_mod.resolve("xiaoyue")["gate"]["block"]


def test_facts_validation_rejects_bad_fields_and_accepts_valid_sources(tmp_path):
    ws = tmp_path
    facts_path = ws / "sources" / "facts.json"
    facts_path.parent.mkdir()
    blocks = markdown.parse("# 标题\n\n有效正文。\n")

    def check(facts):
        facts_path.write_text(json.dumps({"facts": facts}, ensure_ascii=False), encoding="utf-8")
        return _codes(validators.validate(blocks, workspace=ws))

    assert ("error", "source-fact-invalid") in check([{"status": "verified"}])
    assert ("error", "source-fact-invalid") in check(
        [{"quote": "某条事实", "status": "done"}])
    assert ("error", "source-fact-unchecked") in check(
        [{"quote": "某条事实", "status": "verified", "checked": "待核", "source": "A"}])
    assert ("error", "source-fact-invalid") in check(
        [{"quote": "某条事实", "status": "verified", "checked": "核对原文第 3 行",
          "source": "A", "source_url": "not-a-url"}])
    assert not any(code.startswith("source-fact") for _level, code in check(
        [{"quote": "某条事实", "status": "verified", "checked": "核对原文第 3 行",
          "source": "A", "source_url": "https://example.com/report"}]))
