# -*- coding: utf-8 -*-
"""history.py：工作流列、筛选选项与老工作区兼容。"""
import json
import sys

import history
from lib import workspace


def _make_ws(root, name, **meta):
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    return d


def test_history_shows_workflow_and_filters(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(workspace, "WORKSPACE_DIR", tmp_path)
    _make_ws(tmp_path, "20260101-0101-a", title="已构建文章", platform="wechat",
             style="human-voice", workflow_state="built")
    _make_ws(tmp_path, "20260102-0101-b", title="刚写完的文章", platform="xiaohongshu",
             style="xhs-note", workflow_state="draft_written")

    monkeypatch.setattr(sys, "argv", ["history.py"])
    history.main()
    out = capsys.readouterr().out
    assert "已构建文章" in out and "刚写完的文章" in out
    assert "built" in out and "draft_written" in out

    monkeypatch.setattr(sys, "argv", ["history.py", "--state", "built"])
    history.main()
    out = capsys.readouterr().out
    assert "已构建文章" in out and "刚写完的文章" not in out

    monkeypatch.setattr(sys, "argv", ["history.py", "--style", "xhs-note", "--platform", "xiaohongshu"])
    history.main()
    out = capsys.readouterr().out
    assert "刚写完的文章" in out and "已构建文章" not in out

    monkeypatch.setattr(sys, "argv", ["history.py", "--state", "published"])
    history.main()
    assert "没有符合条件的文章工作区" in capsys.readouterr().out


def test_history_tolerates_legacy_workspace_without_workflow_state(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(workspace, "WORKSPACE_DIR", tmp_path)
    _make_ws(tmp_path, "20250101-0101-old", title="老文章", status="draft_pushed")
    monkeypatch.setattr(sys, "argv", ["history.py"])
    history.main()
    out = capsys.readouterr().out
    row = next(line for line in out.splitlines() if "老文章" in line)
    assert "draft_pushed" in row and "-" in row


def test_history_limit(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(workspace, "WORKSPACE_DIR", tmp_path)
    for i in range(3):
        _make_ws(tmp_path, f"2026010{i}-0101-x{i}", title=f"文章{i}", workflow_state="built")
    monkeypatch.setattr(sys, "argv", ["history.py", "--limit", "1"])
    history.main()
    out = capsys.readouterr().out
    assert "共 1 篇" in out
