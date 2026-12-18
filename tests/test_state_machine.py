# -*- coding: utf-8 -*-
"""工作流状态机：推进、历史、前置检查、CLI 集成。"""
import json
import sys
from unittest.mock import Mock

import pytest

from lib import state, workspace


# ---------- 单元 ----------

def test_state_order_and_rank():
    assert state.rank("created") == 0
    assert state.rank("published") == len(state.ORDER) - 1
    assert state.rank("未知状态") == -1


def test_advance_records_history_and_falls_back():
    meta = {}
    meta = state.advance(meta, "material_collected")
    meta = state.advance(meta, "brief_ready")
    assert meta["workflow_state"] == "brief_ready"
    assert [h["to"] for h in meta["state_history"]] == ["material_collected", "brief_ready"]
    # 回退也允许（重写场景）
    meta = state.advance(meta, "draft_written")
    assert meta["workflow_state"] == "draft_written"


def test_advance_rejects_unknown_state():
    with pytest.raises(ValueError, match="未知工作流状态"):
        state.advance({}, "不存在的状态")


def test_state_history_capped_at_20():
    meta = {}
    for i in range(30):
        meta = state.advance(meta, state.ORDER[i % len(state.ORDER)])
    assert len(meta["state_history"]) == 20


def test_check_ready_reports_missing_stages():
    meta = state.advance({}, "draft_written")
    problems = state.check_ready(meta, ["validated", "draft_written"], "publish")
    assert len(problems) == 1
    assert "validated" in problems[0]
    assert state.check_ready(meta, ["draft_written"], "assets") == []


def test_warn_unready_respects_force(capsys):
    meta = state.advance({}, "created")
    assert state.warn_unready(meta, ["draft_written"], "build") is False
    assert "建议先完成" in capsys.readouterr().out
    assert state.warn_unready(meta, ["draft_written"], "build", force=True) is True
    assert capsys.readouterr().out == ""


# ---------- CLI 集成 ----------

def test_intake_advances_state(tmp_path, monkeypatch):
    import intake
    monkeypatch.setattr(workspace, "WORKSPACE_DIR", tmp_path / "workspaces")
    f = tmp_path / "src.md"
    f.write_text("模型A于2025年发布，用户超过100万。", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["intake.py", "--file", str(f)])
    intake.main()
    ws = next((tmp_path / "workspaces").iterdir())
    meta = workspace.load_meta(ws)
    assert meta["workflow_state"] == "brief_ready"
    assert [h["to"] for h in meta["state_history"]][-2:] == ["material_collected", "brief_ready"]


def test_build_warns_on_unready_workspace(tmp_path, article_workspace, capsys, monkeypatch):
    """article.md 存在但状态为 created 时，build 打印状态提示后继续构建。"""
    import build as build_mod
    ws = article_workspace("# 标题\n\n" + "这是一段足够长的正文内容。" * 30, style="human-voice")
    monkeypatch.setattr(sys, "argv", ["build.py", "--dir", str(ws)])
    try:
        build_mod.main()
    except SystemExit:
        pass
    out = capsys.readouterr().out
    assert "建议先完成 draft_written" in out


def test_assets_warns_then_proceeds(tmp_path, article_workspace, capsys, monkeypatch):
    ws = article_workspace("# 标题\n\n" + "正文足够长。" * 50, style="human-voice")
    import make_assets
    monkeypatch.setattr(sys, "argv", ["make_assets.py", "--dir", str(ws)])
    try:
        make_assets.main()
    except SystemExit:
        pass
    out = capsys.readouterr().out
    # 状态提示出现但不阻断（脚本继续跑出了配图输出）
    assert "make_assets 建议先完成 draft_written" in out
    assert workspace.load_meta(ws)["workflow_state"] == "assets_planned"


# ---------- reach 只向前 + 各脚本推进 ----------

def test_reach_never_moves_state_backward():
    meta = state.advance({}, "built")
    assert state.reach(meta, "draft_written") is meta
    assert state.reach(meta, "published")["workflow_state"] == "published"


def test_validate_advances_to_validated_and_rolls_back_after_edit(article_workspace, monkeypatch, capsys):
    import validate as validate_mod
    ws = article_workspace("# 标题\n\n正文一句话。\n")
    monkeypatch.setattr(validate_mod.validators, "validate", lambda *a, **k: [])
    monkeypatch.setattr(sys, "argv", ["validate.py", "--dir", str(ws)])
    with pytest.raises(SystemExit) as exc:
        validate_mod.main()
    assert exc.value.code == 0
    meta = workspace.load_meta(ws)
    assert meta["workflow_state"] == "validated"
    assert meta["workflow_article_sha"]

    # 质检后改正文：提示回退 draft_written（本次质检不通过时停在 draft_written）
    (ws / "article.md").write_text("# 标题\n\n改过的正文。\n", encoding="utf-8")
    monkeypatch.setattr(validate_mod.validators, "validate", lambda *a, **k: [("error", "x", "模拟阻断")])
    with pytest.raises(SystemExit) as exc2:
        validate_mod.main()
    assert exc2.value.code == 1
    assert "回到 draft_written" in capsys.readouterr().out
    assert workspace.load_meta(ws)["workflow_state"] == "draft_written"


def test_build_force_skips_hint_and_advances_to_built(article_workspace, monkeypatch, capsys):
    import build as build_mod
    ws = article_workspace("# 标题\n\n" + "这是一段足够长的正文内容。" * 30, style="human-voice")
    monkeypatch.setattr(sys, "argv", ["build.py", "--dir", str(ws), "--force"])
    try:
        build_mod.main()
    except SystemExit:
        pass
    assert "建议先完成" not in capsys.readouterr().out
    assert workspace.load_meta(ws)["workflow_state"] == "built"


# ---------- ai-casual 风格接入 ----------

def test_ai_casual_style_rules_and_theme_hint():
    import intake
    assert intake.THEME_HINT["ai-casual"] == "handbook"
    assert intake._suggest_style("碎碎念：说人话聊聊今天的事") == "ai-casual"


def test_intake_ai_casual_sets_handbook_theme(tmp_path, monkeypatch):
    import intake
    monkeypatch.setattr(workspace, "WORKSPACE_DIR", tmp_path / "workspaces")
    monkeypatch.setattr(sys, "argv", ["intake.py", "--text", "碎碎念：说人话聊聊这份清单。"])
    intake.main()
    ws = next((tmp_path / "workspaces").iterdir())
    meta = workspace.load_meta(ws)
    assert meta["style"] == "ai-casual"
    assert meta["theme"] == "handbook"
