# -*- coding: utf-8 -*-
"""命令行友好报错与周边开关的回归测试。"""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import build
import intake
import new_article
import publish
import validate
from lib import workspace

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("module", [build, validate, publish])
def test_missing_workspace_prints_friendly_error(module, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", [module.__name__ + ".py", "--dir", str(tmp_path / "nope")])
    with pytest.raises(SystemExit) as exc:
        module.main()
    assert exc.value.code == 1
    assert "找不到工作区" in capsys.readouterr().out


@pytest.mark.parametrize("module", [build, validate, publish])
def test_missing_article_prints_friendly_error(module, tmp_path, monkeypatch, capsys):
    ws = tmp_path / "空工作区"
    ws.mkdir()
    monkeypatch.setattr(sys, "argv", [module.__name__ + ".py", "--dir", str(ws)])
    with pytest.raises(SystemExit) as exc:
        module.main()
    assert exc.value.code == 1
    assert "缺少文章源文件" in capsys.readouterr().out


def test_intake_brief_uses_selected_platform(tmp_path, monkeypatch):
    monkeypatch.setattr(workspace, "WORKSPACE_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", [
        "intake.py", "--topic", "测试选题", "--platform", "xiaohongshu",
    ])
    intake.main()
    brief = next(tmp_path.glob("*/brief.md")).read_text(encoding="utf-8")
    assert "目标平台：小红书" in brief


def test_new_article_next_step_uses_png_cover(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(workspace, "WORKSPACE_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", ["new_article.py", "--title", "测试标题"])
    new_article.main()
    assert "--cover assets/cover.png" in capsys.readouterr().out


def test_cli_doctor_finds_python3():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is needed for the npm installer")
    result = subprocess.run(
        [node, "bin/cli.js", "doctor"], cwd=ROOT, capture_output=True,
        text=True, encoding="utf-8", timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "环境正常" in result.stdout
